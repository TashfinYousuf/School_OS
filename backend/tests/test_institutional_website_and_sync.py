# backend/tests/test_institutional_website_and_sync.py
"""
End-to-End Integration, Security, RBAC, Tenant Isolation, and Single-Source-of-Truth
Synchronization Tests for the Institutional Website & Unified Education OS CMS.

Uses an isolated SQLite in-memory/file test database via FastAPI dependency overrides
so zero test garbage is ever written to Supabase.
"""
import os
import shutil
import uuid
import httpx
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.main import app
from app.api.deps import get_db as deps_get_db
from app.core.database import get_db as core_get_db
from app.core.security import create_access_token
from app.models.base import Base
from app.models.notification import NotificationOutbox
from app.models.tenant import SchoolProfile, Tenant, User
from app.models.users import Teacher
from app.models.website import WebsiteConfig, WebsiteSyncEvent
from app.services import email_providers
from app.services.website_service import reset_inquiry_rate_limits


@pytest.fixture()
def website_test_env(tmp_path):
    db_file = tmp_path / "website_cms_test.db"
    engine = create_engine(
        f"sqlite:///{db_file}",
        connect_args={"check_same_thread": False},
    )
    Base.metadata.create_all(bind=engine)
    TestingSession = sessionmaker(autocommit=False, autoflush=False, bind=engine)

    def _override_db():
        db = TestingSession()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[deps_get_db] = _override_db
    app.dependency_overrides[core_get_db] = _override_db
    reset_inquiry_rate_limits()

    # Seed two isolated tenants (School A and School B)
    db = TestingSession()
    t_a_id = uuid.uuid4()
    t_b_id = uuid.uuid4()
    admin_a_id = uuid.uuid4()
    cm_a_id = uuid.uuid4()
    student_a_id = uuid.uuid4()
    teacher_user_a_id = uuid.uuid4()
    admin_b_id = uuid.uuid4()

    db.add_all([
        Tenant(id=t_a_id, school_name="Alpha International School", domain="alpha.edu.bd", is_active=True),
        Tenant(id=t_b_id, school_name="Beta Model Academy", domain="beta.edu.bd", is_active=True),
        SchoolProfile(
            tenant_id=str(t_a_id),
            school_name="Alpha International School",
            address="Cumilla, Bangladesh",
            contact_phone="01971122084",
            contact_email="alpha@school.test",
            academic_year="2026-27",
        ),
        SchoolProfile(
            tenant_id=str(t_b_id),
            school_name="Beta Model Academy",
            address="Dhaka, Bangladesh",
            contact_phone="01711000000",
            contact_email="beta@school.test",
            academic_year="2026-27",
        ),
        User(id=admin_a_id, tenant_id=t_a_id, email="admin@alpha.test", password_hash="x", role="admin", is_active=True),
        User(id=cm_a_id, tenant_id=t_a_id, email="cm@alpha.test", password_hash="x", role="content_manager", is_active=True),
        User(id=student_a_id, tenant_id=t_a_id, email="student@alpha.test", password_hash="x", role="student", is_active=True),
        User(id=teacher_user_a_id, tenant_id=t_a_id, email="teacher@alpha.test", password_hash="x", role="teacher", is_active=True),
        User(id=admin_b_id, tenant_id=t_b_id, email="admin@beta.test", password_hash="x", role="admin", is_active=True),
    ])
    db.flush()

    teacher_a = Teacher(
        tenant_id=t_a_id,
        user_id=teacher_user_a_id,
        first_name="Nusrat",
        last_name="Jahan",
        designation="Senior Teacher",
        subjects_taught="English",
        phone_number="01799998888",
        address="Private Home Address 123",
        emergency_contact="01800001111",
        status="Active",
        is_public_directory=False,
    )
    db.add(teacher_a)
    db.commit()
    teacher_a_id = str(teacher_a.id)
    db.close()

    def _headers(uid, tid, role):
        tok = create_access_token({"sub": str(uid), "user_id": str(uid), "tenant_id": str(tid), "role": role})
        return {"Authorization": f"Bearer {tok}", "X-Tenant-ID": str(tid)}

    client = TestClient(app)
    yield {
        "client": client,
        "Session": TestingSession,
        "tenant_a": str(t_a_id),
        "tenant_b": str(t_b_id),
        "teacher_a_id": teacher_a_id,
        "admin_a": _headers(admin_a_id, t_a_id, "admin"),
        "cm_a": _headers(cm_a_id, t_a_id, "content_manager"),
        "student_a": _headers(student_a_id, t_a_id, "student"),
        "admin_b": _headers(admin_b_id, t_b_id, "admin"),
    }

    app.dependency_overrides.pop(deps_get_db, None)
    app.dependency_overrides.pop(core_get_db, None)
    engine.dispose()
    uploads_tenant_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "uploads", "tenant"))
    for tid in (str(t_a_id), str(t_b_id)):
        shutil.rmtree(os.path.join(uploads_tenant_dir, tid), ignore_errors=True)


def _publish_site(env, headers, slug):
    r_cfg = env["client"].patch(
        "/api/v1/website/admin/config",
        headers=headers,
        json={
            "slug": slug,
            "brand_identity": {"school_name": f"School {slug}", "academic_session": "2026-27"},
            "home_sections": {"hero_headline_en": f"Welcome to {slug}"},
            "change_summary": "Initial draft",
        },
    )
    assert r_cfg.status_code == 200, r_cfg.text
    r_pub = env["client"].post(
        "/api/v1/website/admin/workflow/publish",
        headers=headers,
        json={"change_summary": "Go live"},
    )
    assert r_pub.status_code == 200, r_pub.text
    return r_pub.json()["config"]


def test_single_source_of_truth_notice_update_propagates_to_public_website(website_test_env):
    """
    PRIMARY SUCCESS CRITERION:
    Updating a Notice in the Education OS admin (/api/v1/notices/) immediately updates
    the public website (/api/v1/public/site/notices), emits a transactional WebsiteSyncEvent,
    and invalidates the HTTP ETag without manually updating a second CMS.
    """
    client = website_test_env["client"]
    admin_a = website_test_env["admin_a"]
    _publish_site(website_test_env, admin_a, "alpha-school")

    # 1. Create an INTERNAL notice (is_public=False) -> MUST NOT appear publicly
    r_priv = client.post(
        "/api/v1/notices/",
        headers=admin_a,
        json={
            "title": "Internal Staff Meeting Only",
            "content": "Confidential HR schedule",
            "target_audience": "TEACHERS",
            "category": "GENERAL",
            "is_public": False,
        },
    )
    assert r_priv.status_code == 201, r_priv.text

    # 2. Create a PUBLIC notice via standard Education OS /api/v1/notices/
    r_pub = client.post(
        "/api/v1/notices/",
        headers=admin_a,
        json={
            "title": "Admission 2026-27 Open",
            "content": "Play Group to Class 5 admission inquiry open.",
            "target_audience": "ALL",
            "category": "ADMISSION",
            "is_public": True,
            "is_pinned": True,
        },
    )
    assert r_pub.status_code == 201, r_pub.text
    notice_id = r_pub.json()["id"]

    # 3. Verify public website sees ONLY the public notice and records ETag v1
    pub_res_1 = client.get("/api/v1/public/site/notices?slug=alpha-school")
    assert pub_res_1.status_code == 200
    etag_1 = pub_res_1.headers.get("etag")
    titles_1 = [n["title"] for n in pub_res_1.json()["notices"]]
    assert "Admission 2026-27 Open" in titles_1
    assert "Internal Staff Meeting Only" not in titles_1

    # 4. Update the Notice in Education OS Admin -> public website reflects immediately & ETag changes!
    r_patch = client.patch(
        f"/api/v1/notices/{notice_id}",
        headers=admin_a,
        json={
            "title": "Admission 2026-27 Extended Notice",
            "content": "Updated circular body from Education OS.",
            "target_audience": "ALL",
            "category": "ADMISSION",
            "is_public": True,
            "is_pinned": True,
        },
    )
    assert r_patch.status_code == 200, r_patch.text

    pub_res_2 = client.get("/api/v1/public/site/notices?slug=alpha-school")
    assert pub_res_2.status_code == 200
    etag_2 = pub_res_2.headers.get("etag")
    assert etag_2 != etag_1
    titles_2 = [n["title"] for n in pub_res_2.json()["notices"]]
    assert "Admission 2026-27 Extended Notice" in titles_2
    assert "Admission 2026-27 Open" not in titles_2

    # 5. Verify transactional outbox recorded PROCESSED NOTICE_UPDATED sync events
    sync_res = client.get("/api/v1/website/admin/sync-health", headers=admin_a)
    assert sync_res.status_code == 200
    events = sync_res.json()["recent_events"]
    assert any(e["event_type"] == "NOTICE_UPDATED" and e["status"] == "PROCESSED" for e in events)


def test_admission_lead_validation_dedupe_privacy_and_tenant_isolation(website_test_env, monkeypatch):
    client = website_test_env["client"]
    admin_a = website_test_env["admin_a"]
    admin_b = website_test_env["admin_b"]
    student_a = website_test_env["student_a"]

    _publish_site(website_test_env, admin_a, "alpha-leads")
    _publish_site(website_test_env, admin_b, "beta-leads")

    # Configure notification recipients for Tenant A and publish
    cfg_noti = client.patch(
        "/api/v1/website/admin/config",
        headers=admin_a,
        json={
            "admission_sections": {
                "notification_emails": ["kidsshineschool@gmail.com", "yousufaltashfin@gmail.com"]
            },
            "change_summary": "Add admission alert recipients",
        },
    )
    assert cfg_noti.status_code == 200
    assert client.post("/api/v1/website/admin/workflow/publish", headers=admin_a, json={}).status_code == 200

    # 1. Invalid BD phone rejected
    bad_phone = client.post(
        "/api/v1/public/site/inquiries",
        json={
            "slug": "alpha-leads",
            "guardian_name": "Karim Uddin",
            "contact_number": "1234567890",
            "student_name": "Ayesha",
            "intended_class": "Play Group",
            "consent_to_contact": True,
        },
    )
    assert bad_phone.status_code == 422

    # 2. Missing consent rejected
    no_consent = client.post(
        "/api/v1/public/site/inquiries",
        json={
            "slug": "alpha-leads",
            "guardian_name": "Karim Uddin",
            "contact_number": "01705587837",
            "student_name": "Ayesha",
            "intended_class": "Play Group",
            "consent_to_contact": False,
        },
    )
    assert no_consent.status_code == 422

    # 3. Honeypot bot rejected
    bot_req = client.post(
        "/api/v1/public/site/inquiries",
        json={
            "slug": "alpha-leads",
            "guardian_name": "Spam Bot",
            "contact_number": "01705587837",
            "student_name": "Bot",
            "intended_class": "Class 1",
            "consent_to_contact": True,
            "website_hp": "http://spam.example",
        },
    )
    assert bot_req.status_code == 400

    # 4. Valid Bangladeshi inquiry succeeds & returns lead_reference
    valid_payload = {
        "slug": "alpha-leads",
        "guardian_name": "Md. Rafiqul Islam",
        "contact_number": "+8801705587837",
        "whatsapp_number": "01705587837",
        "student_name": "Nadia Islam",
        "intended_class": "Play Group",
        "inquiry_message": "Looking for 2026-27 admission details",
        "consent_to_contact": True,
    }
    ok_res = client.post("/api/v1/public/site/inquiries", json=valid_payload)
    assert ok_res.status_code == 201, ok_res.text
    ref = ok_res.json()["lead_reference"]
    assert ok_res.json()["is_duplicate"] is False

    # 5. Duplicate submission within 24h returns existing ref without duplicating rows
    dup_res = client.post("/api/v1/public/site/inquiries", json=valid_payload)
    assert dup_res.status_code == 201
    assert dup_res.json()["is_duplicate"] is True
    assert dup_res.json()["lead_reference"] == ref

    # 6. Privacy-safe tracking requires BOTH reference AND matching phone_last4
    bad_track = client.get(f"/api/v1/public/site/admissions/track?slug=alpha-leads&application_number={ref}&phone_last4=0000")
    assert bad_track.status_code == 404
    ok_track = client.get(f"/api/v1/public/site/admissions/track?slug=alpha-leads&application_number={ref}&phone_last4=7837")
    assert ok_track.status_code == 200
    assert ok_track.json()["status"] == "NEW"
    assert "contact_number" not in ok_track.json()
    assert "guardian_name" not in ok_track.json()

    # 7. RBAC & Cross-tenant isolation on Lead CRM
    assert client.get("/api/v1/website/admin/leads", headers=student_a).status_code == 403
    b_leads = client.get("/api/v1/website/admin/leads", headers=admin_b)
    assert b_leads.status_code == 200
    assert b_leads.json()["total"] == 0

    a_leads = client.get("/api/v1/website/admin/leads", headers=admin_a)
    assert a_leads.status_code == 200
    assert a_leads.json()["total"] == 1
    lead_id = a_leads.json()["leads"][0]["id"]

    # Tenant B cannot update Tenant A's lead
    cross_patch = client.patch(
        f"/api/v1/website/admin/leads/{lead_id}",
        headers=admin_b,
        json={"status": "CONTACTED"},
    )
    assert cross_patch.status_code == 404

    # Tenant A transitions lead through CRM pipeline
    own_patch = client.patch(
        f"/api/v1/website/admin/leads/{lead_id}",
        headers=admin_a,
        json={"status": "INTERESTED", "follow_up_notes": "=CMD('calc') Parent visiting Kandirpar office"},
    )
    assert own_patch.status_code == 200
    assert own_patch.json()["status"] == "INTERESTED"

    # 8. NotificationOutbox received transactional alerts for both configured recipients
    db = website_test_env["Session"]()
    try:
        outbox_rows = (
            db.query(NotificationOutbox)
            .filter(NotificationOutbox.tenant_id == website_test_env["tenant_a"])
            .all()
        )
        recipients = {r.recipient for r in outbox_rows}
        assert "kidsshineschool@gmail.com" in recipients
        assert "yousufaltashfin@gmail.com" in recipients
    finally:
        db.close()

    # 9. Admin Lead Notification pipeline dispatch works end-to-end with Resend transport
    captured_emails = []

    def _resend_handler(request: httpx.Request) -> httpx.Response:
        import json as _json
        captured_emails.append(_json.loads(request.content.decode("utf-8")))
        return httpx.Response(200, json={"id": "re_test_lead_001"})

    class _MockClient(httpx.Client):
        def __init__(self, *args, **kwargs):
            kwargs["transport"] = httpx.MockTransport(_resend_handler)
            super().__init__(*args, **kwargs)

    monkeypatch.setenv("EMAIL_PROVIDER", "resend")
    monkeypatch.setenv("RESEND_API_KEY", "re_test_dummy_key_12345")
    monkeypatch.setattr(email_providers.httpx, "Client", _MockClient)

    test_noti = client.post("/api/v1/website/admin/leads/test-notification", headers=admin_a)
    assert test_noti.status_code == 200, test_noti.text
    noti_data = test_noti.json()
    assert len(noti_data["results"]) == 2
    assert all(r["delivered"] is True and r["delivery_status"] == "SENT" for r in noti_data["results"])
    assert len(captured_emails) == 2
    assert {e["to"][0] for e in captured_emails} == {"kidsshineschool@gmail.com", "yousufaltashfin@gmail.com"}

    # 10. CSV Export is strictly authorized & sanitizes spreadsheet formulas
    assert client.get("/api/v1/website/admin/leads/export", headers=student_a).status_code == 403
    csv_b = client.get("/api/v1/website/admin/leads/export", headers=admin_b)
    assert csv_b.status_code == 200
    assert ref not in csv_b.text

    csv_a = client.get("/api/v1/website/admin/leads/export", headers=admin_a)
    assert csv_a.status_code == 200
    assert "text/csv" in csv_a.headers.get("content-type", "")
    assert ref in csv_a.text
    assert "'=CMD('calc')" in csv_a.text

    # 11. Conversion metrics reflect pipeline progression accurately
    leads_after = client.get("/api/v1/website/admin/leads", headers=admin_a).json()
    assert leads_after["conversion_metrics"]["total"] == 1
    assert leads_after["conversion_metrics"]["contacted_or_further"] == 1
    assert leads_after["conversion_metrics"]["admitted"] == 0


def test_gallery_privacy_guard_media_validation_and_teacher_directory_allowlist(website_test_env):
    client = website_test_env["client"]
    admin_a = website_test_env["admin_a"]
    cm_a = website_test_env["cm_a"]
    teacher_id = website_test_env["teacher_a_id"]

    _publish_site(website_test_env, admin_a, "alpha-media")

    # 1. Spoofed PNG magic bytes rejected
    spoof_res = client.post(
        "/api/v1/website/admin/media",
        headers=admin_a,
        files={"file": ("fake.png", b"NOT_A_REAL_PNG_SCRIPT", "image/png")},
        data={"category": "website_media", "is_public": "true"},
    )
    assert spoof_res.status_code == 422

    # 2. Valid PNG uploaded & served via public media route
    png_bytes = b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01"
    up_res = client.post(
        "/api/v1/website/admin/media",
        headers=admin_a,
        files={"file": ("campus.png", png_bytes, "image/png")},
        data={"category": "website_media", "is_public": "true"},
    )
    assert up_res.status_code == 201, up_res.text
    pub_url = up_res.json()["public_url"]
    fetch_media = client.get(pub_url)
    assert fetch_media.status_code == 200
    assert fetch_media.content == png_bytes

    # 3. Gallery album cannot be published without minor-privacy clearance
    unclean_alb = client.post(
        "/api/v1/website/admin/gallery/albums",
        headers=admin_a,
        json={
            "title": "Classroom Moments",
            "category": "CLASSROOM",
            "is_public": True,
            "student_privacy_cleared": False,
        },
    )
    assert unclean_alb.status_code == 400

    # 4. Privacy-cleared album publishes cleanly & appears in public gallery
    clean_alb = client.post(
        "/api/v1/website/admin/gallery/albums",
        headers=admin_a,
        json={
            "title": "Campus Building",
            "category": "CAMPUS",
            "cover_image_url": pub_url,
            "is_public": True,
            "student_privacy_cleared": True,
        },
    )
    assert clean_alb.status_code == 201
    alb_id = clean_alb.json()["id"]
    item_res = client.post(
        f"/api/v1/website/admin/gallery/albums/{alb_id}/items",
        headers=admin_a,
        json={
            "media_type": "IMAGE",
            "media_url": pub_url,
            "caption": "Main Campus Entrance",
            "student_privacy_cleared": True,
        },
    )
    assert item_res.status_code == 201

    gal_pub = client.get("/api/v1/public/site/gallery?slug=alpha-media")
    assert gal_pub.status_code == 200
    assert len(gal_pub.json()["albums"]) == 1
    assert gal_pub.json()["albums"][0]["items"][0]["caption"] == "Main Campus Entrance"

    # 5. Teacher directory strictly hides unapproved teachers AND excludes private HR fields
    tea_pub_0 = client.get("/api/v1/public/site/teachers?slug=alpha-media")
    assert tea_pub_0.status_code == 200
    assert tea_pub_0.json()["teachers"] == []

    approve_t = client.patch(
        f"/api/v1/website/admin/teachers/{teacher_id}",
        headers=admin_a,
        json={"is_public_directory": True, "public_bio": "Primary English specialist."},
    )
    assert approve_t.status_code == 200

    tea_pub_1 = client.get("/api/v1/public/site/teachers?slug=alpha-media")
    assert tea_pub_1.status_code == 200
    assert len(tea_pub_1.json()["teachers"]) == 1
    t_dto = tea_pub_1.json()["teachers"][0]
    assert t_dto["full_name"] == "Nusrat Jahan"
    assert "phone_number" not in t_dto
    assert "email" not in t_dto
    assert "address" not in t_dto
    assert "emergency_contact" not in t_dto

    # 6. Content lifecycle & rollback: Content Manager can edit draft + submit_review, but CANNOT publish
    cm_draft = client.patch(
        "/api/v1/website/admin/config",
        headers=cm_a,
        json={"home_sections": {"hero_headline_en": "Updated Headline V2"}, "change_summary": "Draft v2"},
    )
    assert cm_draft.status_code == 200
    assert client.post("/api/v1/website/admin/workflow/submit_review", headers=cm_a, json={}).status_code == 200
    assert client.post("/api/v1/website/admin/workflow/publish", headers=cm_a, json={}).status_code == 403

    # Admin publishes v2, then rolls back to Rev #2 (original published snapshot)
    assert client.post("/api/v1/website/admin/workflow/publish", headers=admin_a, json={"change_summary": "Pub v2"}).status_code == 200
    boot_v2 = client.get("/api/v1/public/site/bootstrap?slug=alpha-media").json()
    assert boot_v2["home_sections"]["hero_headline_en"] == "Updated Headline V2"

    revs = client.get("/api/v1/website/admin/revisions", headers=admin_a).json()["revisions"]
    first_pub = [r for r in revs if r["workflow_status"] == "PUBLISHED"][-1]
    rb = client.post(
        "/api/v1/website/admin/workflow/rollback",
        headers=admin_a,
        json={"rollback_revision_id": first_pub["id"]},
    )
    assert rb.status_code == 200
    boot_rb = client.get("/api/v1/public/site/bootstrap?slug=alpha-media").json()
    assert boot_rb["home_sections"]["hero_headline_en"] == "Welcome to alpha-media"

    # Manual reconciliation endpoint succeeds
    rec = client.post("/api/v1/website/admin/reconcile", headers=admin_a)
    assert rec.status_code == 200
    assert rec.json()["cache_version"] >= 1


def test_two_tenant_fees_events_exams_marks_leadership_crud_and_isolation(website_test_env):
    client = website_test_env["client"]
    admin_a = website_test_env["admin_a"]
    admin_b = website_test_env["admin_b"]
    student_a = website_test_env["student_a"]

    _publish_site(website_test_env, admin_a, "alpha-academy")
    _publish_site(website_test_env, admin_b, "beta-academy")

    # Student cannot manage fees/events/exams/marks/leadership
    assert client.post(
        "/api/v1/website/admin/fees",
        headers=student_a,
        json={"class_name": "Play", "admission_fee": 5000, "tuition_fee_monthly": 2000},
    ).status_code == 403

    # Create normalized records for Tenant A
    f_res = client.post(
        "/api/v1/website/admin/fees",
        headers=admin_a,
        json={
            "academic_year": "2026-27",
            "class_name": "Grade 1",
            "admission_fee": 12000,
            "tuition_fee_monthly": 3200,
            "session_fee": 4000,
            "exam_fee": 1500,
            "waiver_summary": "10% sibling waiver",
            "is_public": True,
        },
    )
    assert f_res.status_code == 201, f_res.text
    fee_id = f_res.json()["id"]

    # Hidden draft fee should not appear publicly
    assert client.post(
        "/api/v1/website/admin/fees",
        headers=admin_a,
        json={"class_name": "Internal Only", "admission_fee": 1, "tuition_fee_monthly": 1, "is_public": False},
    ).status_code == 201

    e_res = client.post(
        "/api/v1/website/admin/events",
        headers=admin_a,
        json={
            "title": "Annual Science Fair",
            "category": "SCIENCE",
            "event_date": "2026-12-20",
            "venue": "Main Auditorium",
            "is_featured": True,
            "is_public": True,
        },
    )
    assert e_res.status_code == 201, e_res.text
    event_id = e_res.json()["id"]

    ex_res = client.post(
        "/api/v1/website/admin/exams",
        headers=admin_a,
        json={
            "exam_name": "Mid-Term Assessment",
            "term": "Mid-Term",
            "academic_year": "2026-27",
            "class_name": "Grade 1",
            "subject_name": "Mathematics",
            "exam_date": "2026-12-22",
            "start_time": "09:30 AM",
            "end_time": "11:30 AM",
            "room_number": "Room 201",
            "is_public": True,
        },
    )
    assert ex_res.status_code == 201, ex_res.text
    exam_id = ex_res.json()["id"]

    m_res = client.post(
        "/api/v1/website/admin/marks-distribution",
        headers=admin_a,
        json={
            "class_name": "Grade 1",
            "subject_name": "Mathematics",
            "written_marks": 70,
            "mcq_or_oral_marks": 20,
            "practical_or_ca_marks": 10,
            "total_marks": 100,
            "pass_marks": 40,
            "is_public": True,
        },
    )
    assert m_res.status_code == 201, m_res.text
    marks_id = m_res.json()["id"]

    l_res = client.post(
        "/api/v1/website/admin/leadership",
        headers=admin_a,
        json={
            "full_name": "Dr. Ayesha Rahman",
            "role_title": "Principal",
            "category": "PRINCIPAL",
            "qualification": "PhD in Education",
            "message": "Welcome to Alpha Academy.",
            "is_featured_principal": True,
            "is_public": True,
        },
    )
    assert l_res.status_code == 201, l_res.text
    leader_id = l_res.json()["id"]

    # Public DTO endpoints return Tenant A data cleanly
    pub_fees = client.get("/api/v1/public/site/fees?slug=alpha-academy")
    assert pub_fees.status_code == 200
    assert len(pub_fees.json()["fees"]) == 1
    assert pub_fees.json()["fees"][0]["class_name"] == "Grade 1"

    pub_events = client.get("/api/v1/public/site/events?slug=alpha-academy")
    assert pub_events.status_code == 200
    assert pub_events.json()["events"][0]["title"] == "Annual Science Fair"

    pub_exams = client.get("/api/v1/public/site/exams?slug=alpha-academy")
    assert pub_exams.status_code == 200
    assert pub_exams.json()["schedules"][0]["subject_name"] == "Mathematics"

    pub_marks = client.get("/api/v1/public/site/marks-distribution?slug=alpha-academy")
    assert pub_marks.status_code == 200
    assert pub_marks.json()["distributions"][0]["total_marks"] == 100

    pub_lead = client.get("/api/v1/public/site/leadership?slug=alpha-academy")
    assert pub_lead.status_code == 200
    assert pub_lead.json()["members"][0]["full_name"] == "Dr. Ayesha Rahman"
    assert pub_lead.json()["members"][0]["is_featured_principal"] is True

    # Tenant B public endpoints & admin endpoints NEVER see or mutate Tenant A records
    assert client.get("/api/v1/public/site/fees?slug=beta-academy").json()["fees"] == []
    assert client.get("/api/v1/public/site/events?slug=beta-academy").json()["events"] == []
    assert client.get("/api/v1/public/site/exams?slug=beta-academy").json()["schedules"] == []
    assert client.get("/api/v1/public/site/marks-distribution?slug=beta-academy").json()["distributions"] == []
    assert client.get("/api/v1/public/site/leadership?slug=beta-academy").json()["members"] == []

    assert client.patch(f"/api/v1/website/admin/fees/{fee_id}", headers=admin_b, json={"tuition_fee_monthly": 999}).status_code == 404
    assert client.delete(f"/api/v1/website/admin/events/{event_id}", headers=admin_b).status_code == 404
    assert client.delete(f"/api/v1/website/admin/exams/{exam_id}", headers=admin_b).status_code == 404
    assert client.delete(f"/api/v1/website/admin/marks-distribution/{marks_id}", headers=admin_b).status_code == 404
    assert client.delete(f"/api/v1/website/admin/leadership/{leader_id}", headers=admin_b).status_code == 404

    # Cache invalidation: cache_version bumps on fee update
    v_before = client.get("/api/v1/public/site/bootstrap?slug=alpha-academy").json()["cache_version"]
    assert client.patch(f"/api/v1/website/admin/fees/{fee_id}", headers=admin_a, json={"tuition_fee_monthly": 3500}).status_code == 200
    v_after = client.get("/api/v1/public/site/bootstrap?slug=alpha-academy").json()["cache_version"]
    assert v_after > v_before


def test_signed_preview_token_security_and_media_tenant_scoping(website_test_env):
    client = website_test_env["client"]
    admin_a = website_test_env["admin_a"]
    admin_b = website_test_env["admin_b"]

    # Configure Tenant A WITHOUT publishing (DRAFT only)
    r_cfg_a = client.patch(
        "/api/v1/website/admin/config",
        headers=admin_a,
        json={
            "slug": "draft-alpha",
            "brand_identity": {"school_name": "Draft Alpha School"},
            "home_sections": {"hero_headline_en": "Secret Unpublished Draft Headline"},
            "change_summary": "Draft setup",
        },
    )
    assert r_cfg_a.status_code == 200

    # Raw ?preview=true MUST NOT expose an unpublished website!
    assert client.get("/api/v1/public/site/bootstrap?slug=draft-alpha&preview=true").status_code == 404

    # Signed preview token for Tenant A succeeds on draft-alpha
    tok_a_res = client.post("/api/v1/website/admin/preview-token", headers=admin_a)
    assert tok_a_res.status_code == 200, tok_a_res.text
    tok_a = tok_a_res.json()["preview_token"]

    preview_ok = client.get(f"/api/v1/public/site/bootstrap?slug=draft-alpha&preview_token={tok_a}")
    assert preview_ok.status_code == 200
    assert preview_ok.json()["is_preview"] is True
    assert preview_ok.json()["home_sections"]["hero_headline_en"] == "Secret Unpublished Draft Headline"

    # Tampered preview token fails with 403
    assert client.get(f"/api/v1/public/site/bootstrap?slug=draft-alpha&preview_token={tok_a}tamper").status_code == 403

    # Tenant B's preview token MUST NOT preview Tenant A's site
    _publish_site(website_test_env, admin_b, "beta-live")
    tok_b = client.post("/api/v1/website/admin/preview-token", headers=admin_b).json()["preview_token"]
    assert client.get(f"/api/v1/public/site/bootstrap?slug=draft-alpha&preview_token={tok_b}").status_code == 403

    # Public media tenant scoping: upload an asset under Tenant A
    png_bytes = b"\x89PNG\r\n\x1a\n" + b"\x00" * 64
    up_res = client.post(
        "/api/v1/website/admin/media",
        headers=admin_a,
        data={"category": "hero"},
        files={"file": ("campus.png", png_bytes, "image/png")},
    )
    assert up_res.status_code == 201, up_res.text
    asset_id = up_res.json()["id"]

    # Unpublished Tenant A blocks public media fetch unless valid preview_token is supplied (even without slug)
    assert client.get(f"/api/v1/public/site/media/{asset_id}").status_code == 404
    assert client.get(f"/api/v1/public/site/media/{asset_id}?preview_token={tok_a}").status_code == 200
    assert client.get(f"/api/v1/public/site/media/{asset_id}?preview_token={tok_a}bad").status_code == 403
    assert client.get(f"/api/v1/public/site/media/{asset_id}?slug=draft-alpha&preview_token={tok_a}").status_code == 200

    # Once Tenant A is published, Tenant A can fetch it, but Tenant B's slug CANNOT fetch Tenant A's asset!
    assert client.post("/api/v1/website/admin/workflow/publish", headers=admin_a, json={}).status_code == 200
    assert client.get(f"/api/v1/public/site/media/{asset_id}?slug=draft-alpha").status_code == 200
    assert client.get(f"/api/v1/public/site/media/{asset_id}?slug=beta-live").status_code == 404
