# backend/tests/test_security_forensic_remediation.py
"""
Regression test suite verifying closure of critical/high security vulnerabilities
identified during the Commercial SaaS Forensic Audit.
"""
from __future__ import annotations

import datetime
import io
import uuid

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.dialects.sqlite.base import SQLiteTypeCompiler
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

if not hasattr(SQLiteTypeCompiler, "visit_JSONB"):
    SQLiteTypeCompiler.visit_JSONB = lambda self, type_, **kw: "JSON"

import app.models  # noqa: F401
from app.api.deps import get_db as deps_get_db
from app.core import database as core_db
from app.core.database import get_db as core_get_db
from app.core.security import create_access_token, get_password_hash
from app.main import app
from app.models.admission import AdmissionApplication
from app.models.attendance import AttendanceEvent
from app.models.audit import AuditLog
from app.models.auth import EmailVerificationToken
from app.models.base import Base
from app.models.finance import FeePayment, PaymentMethod, PaymentStatus
from app.models.student import Student
from app.models.tenant import SchoolProfile, Tenant, User
from app.models.users import Teacher
from app.services.communication_providers import SmsProvider


@pytest.fixture()
def sec_db():
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(bind=engine)
    SessionTesting = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    db = SessionTesting()
    def _override():
        yield db
    app.dependency_overrides[deps_get_db] = _override
    app.dependency_overrides[core_get_db] = _override
    try:
        yield db
    finally:
        app.dependency_overrides.clear()
        db.close()
        Base.metadata.drop_all(bind=engine)


def _seed_tenant_users(db):
    tid = uuid.uuid4()
    db.add(Tenant(id=tid, school_name="Audit Academy", domain=f"audit-{str(tid)[:6]}"))
    db.add(SchoolProfile(tenant_id=str(tid), school_name="Audit Academy", academic_year="2026"))

    admin_id = uuid.uuid4()
    teacher_id = uuid.uuid4()
    guardian_id = uuid.uuid4()
    student_uid = uuid.uuid4()
    student_id = uuid.uuid4()

    for uid, email, role in [
        (admin_id, "admin@audit.example", "admin"),
        (teacher_id, "teacher@audit.example", "teacher"),
        (guardian_id, "parent@audit.example", "guardian"),
        (student_uid, "stu@audit.example", "student"),
    ]:
        db.add(
            User(
                id=uid,
                tenant_id=tid,
                email=email,
                password_hash=get_password_hash("CorrectPass123!"),
                role=role,
                is_active=True,
                first_name=role.title(),
                last_name="User",
            )
        )
    db.add(Teacher(tenant_id=tid, user_id=teacher_id, first_name="Class", last_name="Teacher", assigned_class="Class 5"))
    db.add(Student(id=student_id, tenant_id=str(tid), user_id=student_uid, first_name="<script>alert(1)</script>", last_name="Khan", admission_number="ADM-901", class_name="Class 5", status="Active"))
    db.commit()
    return str(tid), str(admin_id), str(teacher_id), str(guardian_id), str(student_uid), str(student_id)


def test_guardian_login_rejects_email_wildcard_bypass(sec_db):
    tid, _, _, gid, _, _ = _seed_tenant_users(sec_db)
    other_gid = uuid.uuid4()
    sec_db.add(
        User(
            id=other_gid,
            tenant_id=uuid.UUID(tid),
            email="victim@audit.example",
            password_hash=get_password_hash("VictimSecret123!"),
            role="guardian",
            is_active=True,
        )
    )
    sec_db.commit()

    client = TestClient(app)
    # Submitting an arbitrary non-matching email with Victim's password must NOT match via ilike("%%")!
    res = client.post(
        "/api/v1/auth/guardian/login",
        json={"identifier": "attacker-no-digits@example.com", "password": "VictimSecret123!", "tenant_id": tid},
    )
    assert res.status_code == 401


def test_mfa_verify_rejects_raw_email_bypass_and_email_otp_blocks_cross_user(sec_db):
    tid, admin_id, _, gid, _, _ = _seed_tenant_users(sec_db)
    client = TestClient(app)

    # 1. Raw email in mfa_token must be rejected cleanly with 401
    r_mfa = client.post("/api/v1/auth/mfa/verify", json={"mfa_token": "admin@audit.example", "code": "123456"})
    assert r_mfa.status_code == 401

    # 2. Guardian cannot consume Admin's email verification OTP
    now = datetime.datetime.now(datetime.timezone.utc)
    sec_db.add(
        EmailVerificationToken(
            tenant_id=tid,
            user_id=uuid.UUID(admin_id),
            token_hash="hash-admin-otp",
            otp_code="778899",
            is_consumed=False,
            expires_at=now + datetime.timedelta(minutes=10),
        )
    )
    sec_db.commit()

    g_headers = {"Authorization": f"Bearer {create_access_token({'sub': gid, 'user_id': gid, 'tenant_id': tid, 'role': 'guardian'})}"}
    r_cross_otp = client.post("/api/v1/auth/email-verification/verify", json={"otp_code": "778899"}, headers=g_headers)
    assert r_cross_otp.status_code == 400


def test_admissions_teacher_scoping_and_rbac_gates(sec_db):
    tid, admin_id, teacher_id, _, student_uid, _ = _seed_tenant_users(sec_db)
    app_c5 = AdmissionApplication(
        tenant_id=tid, application_number="ADM-2026-0001", first_name="A", last_name="One",
        class_name="Class 5", academic_year="2026", guardian_name="G1", guardian_phone="01711111111", status="SUBMITTED"
    )
    app_c8 = AdmissionApplication(
        tenant_id=tid, application_number="ADM-2026-0002", first_name="B", last_name="Two",
        class_name="Class 8", academic_year="2026", guardian_name="G2", guardian_phone="01822222222", status="SUBMITTED"
    )
    sec_db.add_all([app_c5, app_c8])
    sec_db.commit()

    client = TestClient(app)
    t_headers = {"Authorization": f"Bearer {create_access_token({'sub': teacher_id, 'user_id': teacher_id, 'tenant_id': tid, 'role': 'teacher'})}"}
    s_headers = {"Authorization": f"Bearer {create_access_token({'sub': student_uid, 'user_id': student_uid, 'tenant_id': tid, 'role': 'student'})}"}

    # Teacher assigned to Class 5 sees only Class 5, blocked from Class 8
    r_list = client.get("/api/v1/admissions/", headers=t_headers)
    assert r_list.status_code == 200
    assert [a["class_name"] for a in r_list.json()] == ["Class 5"]
    assert client.get(f"/api/v1/admissions/{app_c8.id}", headers=t_headers).status_code == 403

    # Student blocked from initiating admission payment or reading receipts
    assert client.post(f"/api/v1/admissions/{app_c5.id}/payments/initiate", headers=s_headers).status_code == 403
    assert client.get(f"/api/v1/admissions/{app_c5.id}/receipt", headers=s_headers).status_code == 403

    # Audit & Approvals block unauthorized students
    assert client.get("/api/v1/audit/", headers=s_headers).status_code == 403
    assert client.post("/api/v1/audit/", json={"action_type": "x", "target_entity": "y"}, headers=s_headers).status_code == 403
    assert client.get("/api/v1/approvals/", headers=s_headers).status_code == 403


def test_xss_escaping_auditlog_fix_finance_search_teacher_isolation_and_upload_validation(sec_db):
    tid, admin_id, teacher_id, _, student_uid, student_id = _seed_tenant_users(sec_db)
    sec_db.add(
        AttendanceEvent(
            tenant_id=tid, student_id=uuid.UUID(student_id), date=datetime.date(2026, 11, 1), status="Present", remarks="<b>bad</b>"
        )
    )
    pay = FeePayment(
        tenant_id=tid, student_id=uuid.UUID(student_id), amount=1500, payment_method=PaymentMethod.CASH,
        payment_status=PaymentStatus.COMPLETED, receipt_number="RCP-SEC-01", provider_transaction_id="TRX-999",
        idempotency_key="idem-sec-01",
    )
    sec_db.add(pay)
    sec_db.commit()

    client = TestClient(app)
    a_headers = {"Authorization": f"Bearer {create_access_token({'sub': admin_id, 'user_id': admin_id, 'tenant_id': tid, 'role': 'admin'})}"}
    t_headers = {"Authorization": f"Bearer {create_access_token({'sub': teacher_id, 'user_id': teacher_id, 'tenant_id': tid, 'role': 'teacher'})}"}
    s_headers = {"Authorization": f"Bearer {create_access_token({'sub': student_uid, 'user_id': student_uid, 'tenant_id': tid, 'role': 'student'})}"}

    # 1. Attendance HTML export escapes both reflected query params & stored DB fields
    r_att_ref = client.get("/api/v1/attendance/export?format=html&class_name=%3Cimg%20onerror=1%3E", headers=a_headers)
    assert r_att_ref.status_code == 200
    assert "<img onerror=1>" not in r_att_ref.text
    assert "&lt;img onerror=1&gt;" in r_att_ref.text

    r_att = client.get("/api/v1/attendance/export?format=html", headers=a_headers)
    assert r_att.status_code == 200
    assert "<script>alert(1)</script>" not in r_att.text
    assert "&lt;script&gt;alert(1)&lt;/script&gt;" in r_att.text
    assert "<b>bad</b>" not in r_att.text
    assert "&lt;b&gt;bad&lt;/b&gt;" in r_att.text

    # 2. Student PATCH creates valid AuditLog without TypeError crash
    r_patch = client.patch(f"/api/v1/students/{student_id}", json={"roll_number": "12"}, headers=a_headers)
    assert r_patch.status_code == 200
    assert sec_db.query(AuditLog).filter(AuditLog.action_type == "UPDATE_STUDENT").count() == 1

    # 3. Finance /ledger?search= works without AttributeError & teacher blocked from fee portal/receipts
    r_ledger = client.get("/api/v1/finance/ledger?search=RCP-SEC-01", headers=a_headers)
    assert r_ledger.status_code == 200
    assert client.get(f"/api/v1/finance/portal/fee-summary?student_id={student_id}", headers=t_headers).status_code == 403
    assert client.get(f"/api/v1/finance/receipts/{pay.id}", headers=t_headers).status_code == 403

    # 4. Learning studio upload rejects disguised/invalid payloads
    r_up = client.post(
        "/api/v1/learning-os/upload-attachment",
        files={"file": ("malware.exe", b"MZ\x90\x00", "application/octet-stream")},
        headers=s_headers,
    )
    assert r_up.status_code == 400
    r_fake_png = client.post(
        "/api/v1/learning-os/upload-attachment",
        files={"file": ("fake.png", b"not-a-real-png", "image/png")},
        headers=s_headers,
    )
    assert r_fake_png.status_code == 400


def test_sms_provider_requires_actual_api_key_for_configured_status(monkeypatch):
    monkeypatch.setenv("SMS_GATEWAY_PROVIDER", "greenweb")
    monkeypatch.delenv("GREENWEB_API_KEY", raising=False)
    monkeypatch.delenv("ALLOW_MOCK_SMS", raising=False)
    p = SmsProvider()
    assert p.is_configured() is False
    monkeypatch.setenv("GREENWEB_API_KEY", "dummy-key-for-test")
    p2 = SmsProvider()
    assert p2.is_configured() is True

