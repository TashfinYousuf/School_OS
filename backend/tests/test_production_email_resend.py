# backend/tests/test_production_email_resend.py
"""
Comprehensive Verification Suite for EducationOS Production Resend Email System.

All tests execute against isolated in-memory SQLite + mocked HTTP transport (zero
modification to production database schema, zero real payment mutations, zero real
bulk promotional campaigns).
"""
from __future__ import annotations

import base64
import datetime
import hashlib
import hmac
import json
import time
import uuid

import httpx
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.config import settings
from app.core.database import get_db as core_get_db
from app.core.security import create_access_token
from app.main import app
from app.models.audit import AuditLog
from app.models.base import Base
from app.models.billing import BillingInvoice, BillingInvoiceLineItem, BillingWebhookEvent
from app.models.finance import FeePayment, Invoice
from app.models.notification import NotificationOutbox
from app.models.storage import UploadedAsset
from app.models.student import Student
from app.models.subscription_payment import SubscriptionPayment
from app.models.tenant import SchoolProfile, Tenant, User
from app.services import email_providers, email_service
from app.services.email_providers import (
    EmailCategory,
    EmailMessage,
    ResendEmailProvider,
    prevent_header_injection,
    validate_sender_identity,
    verify_resend_webhook_signature,
)
from app.services.email_service import (
    DEFAULT_OFFERS_TOPIC_ID,
    ConsentRequiredError,
    EmailComplianceService,
    SuppressedRecipientError,
    build_unsubscribe_url,
    dispatch_email_outbox_item,
    enqueue_templated_email,
)
from app.services.email_templates import render_email_template
from app.services.invoice_pdf import InvoicePDFService, UnconfirmedPaymentError


@pytest.fixture()
def isolated_db():
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    tables = [
        Tenant.__table__,
        SchoolProfile.__table__,
        User.__table__,
        Student.__table__,
        Invoice.__table__,
        FeePayment.__table__,
        SubscriptionPayment.__table__,
        BillingInvoice.__table__,
        BillingInvoiceLineItem.__table__,
        BillingWebhookEvent.__table__,
        UploadedAsset.__table__,
        NotificationOutbox.__table__,
        AuditLog.__table__,
    ]
    Base.metadata.create_all(engine, tables=tables)
    Session = sessionmaker(bind=engine)
    db = Session()
    try:
        yield db
    finally:
        db.close()


def _sign_svix(secret: str, svix_id: str, ts: int, body_bytes: bytes) -> str:
    raw_secret = secret[len("whsec_"):] if secret.startswith("whsec_") else secret
    key = base64.b64decode(raw_secret)
    signed = f"{svix_id}.{ts}.".encode("utf-8") + body_bytes
    sig_b64 = base64.b64encode(hmac.new(key, signed, hashlib.sha256).digest()).decode("utf-8")
    return f"v1,{sig_b64}"


def test_templates_categories_sanitization_and_sender_identities():
    """
    Verifies category classification, approved educationosbd.com sender mapping,
    HTML escaping (XSS protection), and header injection defense.
    """
    reg = render_email_template(
        "school_registration_confirmation",
        {
            "school_name": "<script>alert(1)</script>Dhaka Model School",
            "admin_name": "Rahim & Co",
            "school_code": "DMS-2026",
        },
    )
    assert reg.category == EmailCategory.TRANSACTIONAL
    assert "noreply@educationosbd.com" in reg.from_email
    assert "<script>" not in reg.html_body
    assert "&lt;script&gt;alert(1)&lt;/script&gt;" in reg.html_body

    sec = render_email_template("security_alert", {"event_title": "MFA Activated"})
    assert sec.category == EmailCategory.SECURITY
    assert "security@educationosbd.com" in sec.from_email

    bill = render_email_template("payment_receipt", {"invoice_number": "INV-1", "amount": "990.00"})
    assert bill.category == EmailCategory.BILLING
    assert "billing@educationosbd.com" in bill.from_email

    promo = render_email_template("promotional_offer", {"headline": "Back to School"})
    assert promo.category == EmailCategory.PROMOTIONAL
    assert "offers@educationosbd.com" in promo.from_email

    # Header injection & unapproved sender checks
    with pytest.raises(ValueError):
        prevent_header_injection("Normal Subject\r\nBcc: attacker@evil.com", "subject")
    with pytest.raises(ValueError):
        validate_sender_identity("Spoof <attacker@gmail.com>")
    assert "billing@educationosbd.com" in validate_sender_identity("EducationOS Billing <billing@educationosbd.com>")


def test_registration_and_invitation_idempotency(isolated_db, monkeypatch):
    """
    Verifies school registration & invitation enqueueing, idempotency deduplication,
    and mock/owner test delivery via NotificationOutbox.
    """
    monkeypatch.setenv("EMAIL_PROVIDER", "mock")
    monkeypatch.setenv("ALLOW_MOCK_EMAIL", "true")

    tid = str(uuid.uuid4())
    item1 = enqueue_templated_email(
        isolated_db,
        tenant_id=tid,
        to_email="owner-test@educationosbd.com",
        template_key="school_registration_confirmation",
        context={"school_name": "KSIS Dhaka", "admin_name": "Principal", "school_code": "KSIS01"},
        idempotency_key=f"school_reg:{tid}",
        commit=True,
    )
    item2 = enqueue_templated_email(
        isolated_db,
        tenant_id=tid,
        to_email="owner-test@educationosbd.com",
        template_key="school_registration_confirmation",
        context={"school_name": "KSIS Dhaka", "admin_name": "Principal", "school_code": "KSIS01"},
        idempotency_key=f"school_reg:{tid}",
        commit=True,
    )
    assert item1 is not None and item2 is not None
    assert item1.id == item2.id
    assert isolated_db.query(NotificationOutbox).count() == 1

    res = dispatch_email_outbox_item(isolated_db, item1.id)
    assert res.delivered is True
    assert res.status == "SENT"

    inv_item = enqueue_templated_email(
        isolated_db,
        tenant_id=tid,
        to_email="teacher-test@educationosbd.com",
        template_key="teacher_invitation",
        context={"recipient_name": "Karim Sir", "school_name": "KSIS", "activation_url": "/activate?token=abc12345"},
        idempotency_key="teacher_invite:t1",
        commit=True,
    )
    assert inv_item is not None
    inv_res = dispatch_email_outbox_item(isolated_db, inv_item.id)
    assert inv_res.delivered is True


def test_authoritative_invoice_pdf_verification_and_attachment(isolated_db, monkeypatch):
    """
    Verifies:
    1. Unconfirmed PENDING payment raises UnconfirmedPaymentError (never sends invoice PDF).
    2. Confirmed PAID SaaS invoice generates valid %PDF- attachment with immutable invoice_number
       and transaction reference, persists metadata in UploadedAsset, and attaches base64 PDF to Resend.
    """
    tid = str(uuid.uuid4())
    tenant_uuid = uuid.UUID(tid)
    isolated_db.add(Tenant(id=tenant_uuid, school_name="KSIS Banani", domain="ksis.bd"))
    isolated_db.add(SchoolProfile(tenant_id=tid, school_name="KSIS Banani", contact_email="billing-test@educationosbd.com", academic_year="2026"))

    pending_pay = SubscriptionPayment(
        tenant_id=tid,
        payment_reference="PAY-UNCONFIRMED-01",
        plan_key="school_growth",
        billing_cycle="monthly",
        gateway="BKASH",
        amount=2490,
        status="PENDING",
    )
    isolated_db.add(pending_pay)
    pending_inv = BillingInvoice(
        tenant_id=tid,
        invoice_number="INV-SAAS-2026-PEND",
        amount=2490,
        currency="BDT",
        status="ISSUED",
        billing_cycle="monthly",
        period_start=datetime.datetime.now(datetime.timezone.utc),
        period_end=datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(days=30),
        due_date=datetime.datetime.now(datetime.timezone.utc),
    )
    isolated_db.add(pending_inv)
    isolated_db.commit()

    with pytest.raises(UnconfirmedPaymentError):
        InvoicePDFService.generate_for_billing_invoice(isolated_db, tid, pending_inv.id, "PAY-UNCONFIRMED-01")

    # Now confirm a real PAID invoice & payment
    paid_pay = SubscriptionPayment(
        tenant_id=tid,
        payment_reference="PAY-CONFIRMED-02",
        plan_key="school_growth",
        billing_cycle="monthly",
        gateway="BKASH",
        amount=2490,
        status="PAID",
        transaction_id="TRX-BKASH-998877",
        paid_at=datetime.datetime.now(datetime.timezone.utc),
    )
    isolated_db.add(paid_pay)
    paid_inv = BillingInvoice(
        tenant_id=tid,
        invoice_number="INV-SAAS-2026-PAID01",
        amount=2490,
        currency="BDT",
        status="PAID",
        billing_cycle="monthly",
        period_start=datetime.datetime.now(datetime.timezone.utc),
        period_end=datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(days=30),
        due_date=datetime.datetime.now(datetime.timezone.utc),
        paid_at=datetime.datetime.now(datetime.timezone.utc),
    )
    isolated_db.add(paid_inv)
    isolated_db.flush()
    isolated_db.add(
        BillingInvoiceLineItem(
            billing_invoice_id=paid_inv.id,
            description="Subscription License: SchoolOS Growth (monthly)",
            quantity=1,
            unit_price=2490,
            total_price=2490,
        )
    )
    isolated_db.commit()

    pdf_bytes, filename, meta = InvoicePDFService.generate_for_billing_invoice(
        isolated_db, tid, paid_inv.id, "PAY-CONFIRMED-02"
    )
    assert pdf_bytes.startswith(b"%PDF-")
    assert filename.endswith(".pdf")
    assert meta["invoice_number"] == "INV-SAAS-2026-PAID01"
    assert meta["transaction_reference"] == "TRX-BKASH-998877"
    assert isolated_db.query(UploadedAsset).count() == 1

    # Dispatch via mocked Resend HTTP transport and verify attachment payload
    captured_requests = []

    def handler(request: httpx.Request) -> httpx.Response:
        captured_requests.append(json.loads(request.content.decode("utf-8")))
        return httpx.Response(200, json={"id": "re_msg_invoice_123"})

    monkeypatch.setenv("EMAIL_PROVIDER", "resend")
    monkeypatch.setenv("RESEND_API_KEY", "re_test_dummy_key_12345")
    real_client = httpx.Client

    class MockClient(httpx.Client):
        def __init__(self, *args, **kwargs):
            kwargs["transport"] = httpx.MockTransport(handler)
            super().__init__(*args, **kwargs)

    monkeypatch.setattr(email_providers.httpx, "Client", MockClient)
    try:
        outbox_item = enqueue_templated_email(
            isolated_db,
            tenant_id=tid,
            to_email="billing-test@educationosbd.com",
            template_key="subscription_confirmation",
            context={
                "school_name": "KSIS Banani",
                "plan_name": "SchoolOS Growth",
                "invoice_number": paid_inv.invoice_number,
                "transaction_reference": "TRX-BKASH-998877",
                "amount": "2,490.00",
                "valid_until": "29 Dec 2026",
            },
            idempotency_key=f"saas_sub_paid:{paid_inv.invoice_number}",
            attachment_spec={
                "kind": "saas_billing_invoice",
                "invoice_id": str(paid_inv.id),
                "payment_reference": "PAY-CONFIRMED-02",
            },
            commit=True,
        )
        res = dispatch_email_outbox_item(isolated_db, outbox_item.id)
        assert res.delivered is True
        assert res.message_id == "re_msg_invoice_123"
        assert len(captured_requests) == 1
        sent_payload = captured_requests[0]
        assert "billing@educationosbd.com" in sent_payload["from"]
        assert len(sent_payload["attachments"]) == 1
        decoded_pdf = base64.b64decode(sent_payload["attachments"][0]["content"])
        assert decoded_pdf.startswith(b"%PDF-")
    finally:
        monkeypatch.setattr(email_providers.httpx, "Client", real_client)


def test_transient_retry_backoff_and_permanent_failure(isolated_db, monkeypatch):
    """
    Verifies:
    - HTTP 503 transient failure schedules retry with exponential backoff + jitter and succeeds on retry.
    - HTTP 422 permanent validation error transitions straight to DEAD_LETTER without infinite retries.
    """
    tid = str(uuid.uuid4())
    monkeypatch.setenv("EMAIL_PROVIDER", "resend")
    monkeypatch.setenv("RESEND_API_KEY", "re_test_dummy_key_12345")

    real_client = httpx.Client
    attempts = {"count": 0}

    def transient_then_ok_handler(request: httpx.Request) -> httpx.Response:
        attempts["count"] += 1
        if attempts["count"] == 1:
            return httpx.Response(503, json={"name": "service_unavailable", "message": "Temporary outage"})
        return httpx.Response(200, json={"id": "re_recovered_456"})

    class TransientMockClient(real_client):
        def __init__(self, *args, **kwargs):
            kwargs["transport"] = httpx.MockTransport(transient_then_ok_handler)
            super().__init__(*args, **kwargs)

    monkeypatch.setattr(email_providers.httpx, "Client", TransientMockClient)

    item = enqueue_templated_email(
        isolated_db,
        tenant_id=tid,
        to_email="retry-test@educationosbd.com",
        template_key="security_alert",
        context={"event_title": "Password Changed"},
        idempotency_key="retry_case_1",
        max_retries=4,
        commit=True,
    )
    res1 = dispatch_email_outbox_item(isolated_db, item.id)
    isolated_db.refresh(item)
    assert res1.delivered is False
    assert item.status == "FAILED"
    assert item.retry_count == 1
    assert item.next_retry_at is not None

    # Second attempt succeeds
    res2 = dispatch_email_outbox_item(isolated_db, item.id)
    isolated_db.refresh(item)
    assert res2.delivered is True
    assert item.status == "SENT"
    assert item.provider_message_id == "re_recovered_456"

    # Now test permanent 422 error -> DEAD_LETTER immediately
    def permanent_err_handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(422, json={"name": "validation_error", "message": "Invalid recipient domain"})

    class PermMockClient(real_client):
        def __init__(self, *args, **kwargs):
            kwargs["transport"] = httpx.MockTransport(permanent_err_handler)
            super().__init__(*args, **kwargs)

    monkeypatch.setattr(email_providers.httpx, "Client", PermMockClient)
    perm_item = enqueue_templated_email(
        isolated_db,
        tenant_id=tid,
        to_email="bad-recipient@educationosbd.com",
        template_key="security_alert",
        context={"event_title": "Login Alert"},
        idempotency_key="perm_case_1",
        max_retries=4,
        commit=True,
    )
    res_perm = dispatch_email_outbox_item(isolated_db, perm_item.id)
    isolated_db.refresh(perm_item)
    assert res_perm.delivered is False
    assert res_perm.is_permanent is True
    assert perm_item.status == "DEAD_LETTER"
    assert perm_item.next_retry_at is None
    assert perm_item.retry_count == 1


def test_webhook_signature_idempotency_and_suppression(isolated_db, monkeypatch):
    """
    Verifies:
    - Invalid Resend webhook signature is rejected with HTTP 401.
    - Valid delivered webhook updates NotificationOutbox status to DELIVERED and deduplicates duplicate svix-id.
    - Hard bounce & complaint webhooks suppress future sends to the recipient.
    """
    secret_bytes = b"resend_test_webhook_secret_32byt"
    secret = "whsec_" + base64.b64encode(secret_bytes).decode("utf-8")
    monkeypatch.setenv("RESEND_WEBHOOK_SECRET", secret)
    monkeypatch.setenv("EMAIL_PROVIDER", "mock")
    monkeypatch.setenv("ALLOW_MOCK_EMAIL", "true")

    tid = str(uuid.uuid4())
    outbox = NotificationOutbox(
        tenant_id=tid,
        channel="EMAIL",
        recipient="bounce-victim@educationosbd.com",
        subject="Notification",
        body="<p>Hi</p>",
        status="SENT",
        provider="resend",
        provider_message_id="re_msg_999",
        metadata_payload={"delivery_events": []},
    )
    isolated_db.add(outbox)
    isolated_db.commit()

    def override_global_db():
        yield isolated_db

    app.dependency_overrides[core_get_db] = override_global_db
    client = TestClient(app)
    try:
        # 1. Invalid signature rejected with 401
        raw_evt = json.dumps({
            "type": "email.delivered",
            "created_at": "2026-11-29T06:00:00Z",
            "data": {"email_id": "re_msg_999", "to": ["bounce-victim@educationosbd.com"]},
        }).encode("utf-8")
        ts = int(time.time())
        bad_resp = client.post(
            "/api/v1/webhooks/resend",
            content=raw_evt,
            headers={
                "svix-id": "msg_bad_1",
                "svix-timestamp": str(ts),
                "svix-signature": "v1,invalidSignatureBase64==",
                "Content-Type": "application/json",
            },
        )
        assert bad_resp.status_code == 401

        # 2. Valid delivered event
        sig_ok = _sign_svix(secret, "msg_deliv_1", ts, raw_evt)
        ok_resp = client.post(
            "/api/v1/webhooks/resend",
            content=raw_evt,
            headers={
                "svix-id": "msg_deliv_1",
                "svix-timestamp": str(ts),
                "svix-signature": sig_ok,
                "Content-Type": "application/json",
            },
        )
        assert ok_resp.status_code == 200
        assert ok_resp.json()["status"] == "PROCESSED"
        isolated_db.refresh(outbox)
        assert outbox.status == "DELIVERED"

        # 3. Duplicate svix-id replay -> ALREADY_PROCESSED
        dup_resp = client.post(
            "/api/v1/webhooks/resend",
            content=raw_evt,
            headers={
                "svix-id": "msg_deliv_1",
                "svix-timestamp": str(ts),
                "svix-signature": sig_ok,
                "Content-Type": "application/json",
            },
        )
        assert dup_resp.status_code == 200
        assert dup_resp.json()["status"] == "ALREADY_PROCESSED"

        # 4. Hard bounce webhook -> status BOUNCED + suppressed
        bounce_raw = json.dumps({
            "type": "email.bounced",
            "created_at": "2026-11-29T06:01:00Z",
            "data": {
                "email_id": "re_msg_999",
                "to": ["bounce-victim@educationosbd.com"],
                "bounce": {"type": "Permanent", "subType": "General", "message": "Mailbox does not exist"},
            },
        }).encode("utf-8")
        sig_bounce = _sign_svix(secret, "msg_bounce_1", ts, bounce_raw)
        bounce_resp = client.post(
            "/api/v1/webhooks/resend",
            content=bounce_raw,
            headers={
                "svix-id": "msg_bounce_1",
                "svix-timestamp": str(ts),
                "svix-signature": sig_bounce,
                "Content-Type": "application/json",
            },
        )
        assert bounce_resp.status_code == 200
        assert bounce_resp.json()["suppressed"] is True

        # Subsequent sends to bounce-victim@educationosbd.com must be suppressed
        sup, reason = EmailComplianceService.is_suppressed(isolated_db, "bounce-victim@educationosbd.com")
        assert sup is True
        assert "hard_bounce" in (reason or "")
        with pytest.raises(SuppressedRecipientError):
            enqueue_templated_email(
                isolated_db,
                tenant_id=tid,
                to_email="bounce-victim@educationosbd.com",
                template_key="security_alert",
                context={"event_title": "Alert"},
                commit=True,
            )
    finally:
        app.dependency_overrides.clear()


def test_promotional_opt_in_and_one_click_unsubscribe(isolated_db, monkeypatch):
    """
    Verifies promotional Topic 0c0c35df-f976-4b17-b3ff-0f13138fcd83 enforces
    explicit opt-in, emits List-Unsubscribe headers, and blocks sends after one-click unsubscribe.
    """
    monkeypatch.setenv("EMAIL_PROVIDER", "mock")
    monkeypatch.setenv("ALLOW_MOCK_EMAIL", "true")
    tid = str(uuid.uuid4())
    recipient = "promo-owner@educationosbd.com"

    # 1. Without consent -> ConsentRequiredError
    with pytest.raises(ConsentRequiredError):
        enqueue_templated_email(
            isolated_db,
            tenant_id=tid,
            to_email=recipient,
            template_key="promotional_offer",
            context={"headline": "Annual Plan Offer", "message": "Save 2 months on annual billing."},
            topic_id=DEFAULT_OFFERS_TOPIC_ID,
            commit=True,
        )

    # 2. Explicit opt-in with timestamp and source
    opt_res = EmailComplianceService.record_marketing_opt_in(
        isolated_db,
        email=recipient,
        source="pricing_page_checkbox",
        tenant_id=tid,
        actor_id="owner-user-1",
        topic_id=DEFAULT_OFFERS_TOPIC_ID,
        sync_provider=False,
    )
    assert opt_res["status"] == "OPTED_IN"
    assert opt_res["topic_id"] == DEFAULT_OFFERS_TOPIC_ID

    # 3. Enqueue succeeds with List-Unsubscribe headers
    promo_item = enqueue_templated_email(
        isolated_db,
        tenant_id=tid,
        to_email=recipient,
        template_key="promotional_offer",
        context={"headline": "Annual Plan Offer", "message": "Save 2 months on annual billing."},
        topic_id=DEFAULT_OFFERS_TOPIC_ID,
        idempotency_key="promo_camp_1",
        commit=True,
    )
    assert promo_item is not None
    headers = promo_item.metadata_payload["headers"]
    assert headers["List-Unsubscribe-Post"] == "List-Unsubscribe=One-Click"
    assert "/api/v1/email/unsubscribe?token=" in headers["List-Unsubscribe"]

    # 4. Trigger one-click unsubscribe endpoint
    unsub_url = build_unsubscribe_url(recipient, DEFAULT_OFFERS_TOPIC_ID)
    token = unsub_url.split("token=")[1]

    def override_global_db():
        yield isolated_db

    app.dependency_overrides[core_get_db] = override_global_db
    client = TestClient(app)
    try:
        resp = client.post(f"/api/v1/email/unsubscribe?token={token}")
        assert resp.status_code == 200
        assert resp.json()["status"] == "UNSUBSCRIBED"
    finally:
        app.dependency_overrides.clear()

    # 5. Subsequent promotional send blocked!
    with pytest.raises(ConsentRequiredError):
        enqueue_templated_email(
            isolated_db,
            tenant_id=tid,
            to_email=recipient,
            template_key="promotional_offer",
            context={"headline": "Second Offer", "message": "Follow-up campaign."},
            topic_id=DEFAULT_OFFERS_TOPIC_ID,
            idempotency_key="promo_camp_2",
            commit=True,
        )


def test_supabase_auth_ownership_guard(isolated_db, monkeypatch):
    """
    Verifies that when SUPABASE_AUTH_MANAGED_EMAILS=True, FastAPI does not duplicate
    password recovery or email verification emails into NotificationOutbox.
    """
    monkeypatch.setattr(settings, "SUPABASE_AUTH_MANAGED_EMAILS", True)

    def override_db():
        yield isolated_db

    from app.api.deps import get_db as deps_get_db
    app.dependency_overrides[core_get_db] = override_db
    app.dependency_overrides[deps_get_db] = override_db
    client = TestClient(app)
    try:
        tid = uuid.uuid4()
        uid = uuid.uuid4()
        isolated_db.add(Tenant(id=tid, school_name="SupaTest", domain="supa.bd"))
        isolated_db.add(
            User(
                id=uid,
                tenant_id=tid,
                email="supa-user@educationosbd.com",
                role="admin",
                is_active=True,
                password_hash="x",
            )
        )
        isolated_db.commit()

        token = create_access_token(data={"sub": str(uid), "tenant_id": str(tid), "role": "admin", "email": "supa-user@educationosbd.com"})
        r_pw = client.post("/api/v1/auth/forgot-password", json={"email": "supa-user@educationosbd.com"})
        assert r_pw.status_code == 200
        r_ev = client.post(
            "/api/v1/auth/email-verification/request",
            headers={"Authorization": f"Bearer {token}", "X-Tenant-ID": str(tid)},
        )
        assert r_ev.status_code == 200
        assert isolated_db.query(NotificationOutbox).count() == 0
    finally:
        app.dependency_overrides.clear()


def test_fee_payment_receipt_pdf_and_reversed_guard(isolated_db):
    """Verifies student fee receipt PDF generation succeeds for COMPLETED payments and rejects REVERSED/PENDING."""
    tid = str(uuid.uuid4())
    tenant_uuid = uuid.UUID(tid)
    isolated_db.add(Tenant(id=tenant_uuid, school_name="KSIS Fee Test", domain="ksis-fee.bd"))
    isolated_db.add(SchoolProfile(tenant_id=tid, school_name="KSIS Fee Test", academic_year="2026"))

    student = Student(
        id=uuid.uuid4(),
        tenant_id=tid,
        first_name="Ayaan",
        last_name="Rahman",
        admission_number="KSIS-2026-001",
        class_name="Class 5",
        status="Active",
    )
    isolated_db.add(student)
    isolated_db.flush()

    reversed_pay = FeePayment(
        id=uuid.uuid4(),
        tenant_id=tid,
        student_id=student.id,
        amount=1500,
        currency="BDT",
        payment_method="BKASH",
        payment_status="COMPLETED",
        is_reversed=True,
        receipt_number="REC-REV-001",
        idempotency_key="rev-1",
    )
    valid_pay = FeePayment(
        id=uuid.uuid4(),
        tenant_id=tid,
        student_id=student.id,
        amount=1500,
        currency="BDT",
        payment_method="BKASH",
        payment_status="COMPLETED",
        is_reversed=False,
        provider_transaction_id="BKASH-TRX-777",
        receipt_number="REC-OK-002",
        idempotency_key="ok-2",
    )
    isolated_db.add(reversed_pay)
    isolated_db.add(valid_pay)
    isolated_db.commit()

    with pytest.raises(UnconfirmedPaymentError):
        InvoicePDFService.generate_for_fee_payment(isolated_db, tid, reversed_pay.id)

    pdf_bytes, filename, meta = InvoicePDFService.generate_for_fee_payment(isolated_db, tid, valid_pay.id)
    assert pdf_bytes.startswith(b"%PDF-")
    assert "REC-OK-002" in filename
    assert meta["transaction_reference"] == "BKASH-TRX-777"


def test_complaint_webhook_triggers_suppression_and_marketing_opt_out(isolated_db, monkeypatch):
    """Verifies email.complained webhook records global suppression and opts out promotional topic."""
    secret_bytes = b"resend_test_webhook_secret_32byt"
    secret = "whsec_" + base64.b64encode(secret_bytes).decode("utf-8")
    monkeypatch.setenv("RESEND_WEBHOOK_SECRET", secret)

    tid = str(uuid.uuid4())
    victim = "complainer-test@educationosbd.com"
    EmailComplianceService.record_marketing_opt_in(
        isolated_db,
        email=victim,
        source="settings",
        tenant_id=tid,
        actor_id="u1",
        topic_id=DEFAULT_OFFERS_TOPIC_ID,
        sync_provider=False,
    )
    assert EmailComplianceService.has_marketing_consent(isolated_db, victim) is True

    outbox = NotificationOutbox(
        tenant_id=tid,
        channel="EMAIL",
        recipient=victim,
        subject="Promo",
        body="<p>Offer</p>",
        status="SENT",
        provider="resend",
        provider_message_id="re_complaint_777",
        metadata_payload={"delivery_events": []},
    )
    isolated_db.add(outbox)
    isolated_db.commit()

    def override_global_db():
        yield isolated_db

    app.dependency_overrides[core_get_db] = override_global_db
    client = TestClient(app)
    try:
        ts = int(time.time())
        raw_evt = json.dumps({
            "type": "email.complained",
            "created_at": "2026-11-29T06:05:00Z",
            "data": {"email_id": "re_complaint_777", "to": [victim]},
        }).encode("utf-8")
        sig = _sign_svix(secret, "msg_comp_1", ts, raw_evt)
        resp = client.post(
            "/api/v1/webhooks/resend",
            content=raw_evt,
            headers={
                "svix-id": "msg_comp_1",
                "svix-timestamp": str(ts),
                "svix-signature": sig,
                "Content-Type": "application/json",
            },
        )
        assert resp.status_code == 200
        assert resp.json()["suppressed"] is True
        isolated_db.refresh(outbox)
        assert outbox.status == "COMPLAINED"
        sup, reason = EmailComplianceService.is_suppressed(isolated_db, victim)
        assert sup is True
        assert reason == "complaint"
        assert EmailComplianceService.has_marketing_consent(isolated_db, victim) is False
    finally:
        app.dependency_overrides.clear()


def test_liveness_readiness_and_educationosbd_cors(monkeypatch):
    """
    Verifies:
    - /livez returns 200 alive without hitting DB.
    - /readyz returns 503 not_ready when DB connect raises an exception.
    - CORS preflight succeeds for both https://www.educationosbd.com and https://educationosbd.com.
    """
    client = TestClient(app)

    live_resp = client.get("/livez")
    assert live_resp.status_code == 200
    assert live_resp.json()["status"] == "alive"

    for origin in ("https://www.educationosbd.com", "https://educationosbd.com"):
        preflight = client.options(
            "/api/v1/auth/staff",
            headers={
                "Origin": origin,
                "Access-Control-Request-Method": "POST",
                "Access-Control-Request-Headers": "content-type,x-tenant-id",
            },
        )
        assert preflight.status_code == 200
        assert preflight.headers.get("access-control-allow-origin") == origin

    import app.main as main_mod

    class FailingEngine:
        def connect(self):
            raise RuntimeError("Simulated DB pool outage")

    monkeypatch.setattr(main_mod, "engine", FailingEngine())
    ready_fail = client.get("/readyz")
    assert ready_fail.status_code == 503
    assert ready_fail.json()["status"] == "not_ready"
    assert ready_fail.json()["checks"]["database"] == "unhealthy"


def test_resend_published_template_payload_and_fallback(isolated_db, monkeypatch):
    """
    Verifies Resend published template alias + variables payload is sent without html/text
    when RESEND_USE_PUBLISHED_TEMPLATES=true, and safely falls back to sanitized HTML if template is missing.
    """
    tid = str(uuid.uuid4())
    monkeypatch.setenv("EMAIL_PROVIDER", "resend")
    monkeypatch.setenv("RESEND_API_KEY", "re_test_dummy_key_12345")
    monkeypatch.setenv("RESEND_USE_PUBLISHED_TEMPLATES", "true")
    monkeypatch.setenv("RESEND_TEMPLATE_HTML_FALLBACK", "true")

    real_client = httpx.Client
    sent_payloads = []

    def template_ok_handler(request: httpx.Request) -> httpx.Response:
        sent_payloads.append(json.loads(request.content.decode("utf-8")))
        return httpx.Response(200, json={"id": "re_tmpl_ok_001"})

    class OkTemplateClient(real_client):
        def __init__(self, *args, **kwargs):
            kwargs["transport"] = httpx.MockTransport(template_ok_handler)
            super().__init__(*args, **kwargs)

    monkeypatch.setattr(email_providers.httpx, "Client", OkTemplateClient)

    item = enqueue_templated_email(
        isolated_db,
        tenant_id=tid,
        to_email="admin@educationosbd.com",
        template_key="school_registration_confirmation",
        context={"school_name": "KSIS Dhaka", "admin_name": "Principal", "school_code": "KSIS01"},
        idempotency_key="tmpl_test_1",
        commit=True,
    )
    assert item.metadata_payload["resend_alias"] == "school-registration-confirmation"
    res = dispatch_email_outbox_item(isolated_db, item.id)
    assert res.delivered is True
    assert len(sent_payloads) == 1
    p = sent_payloads[0]
    assert p["template"]["id"] == "school-registration-confirmation"
    assert p["template"]["variables"]["school_name"] == "KSIS Dhaka"
    assert "html" not in p and "text" not in p

    # Verify fallback when published template returns 404
    fallback_payloads = []

    def fallback_handler(request: httpx.Request) -> httpx.Response:
        body = json.loads(request.content.decode("utf-8"))
        fallback_payloads.append(body)
        if "template" in body:
            return httpx.Response(404, json={"name": "not_found", "message": "Template not found"})
        return httpx.Response(200, json={"id": "re_fallback_002"})

    class FallbackClient(real_client):
        def __init__(self, *args, **kwargs):
            kwargs["transport"] = httpx.MockTransport(fallback_handler)
            super().__init__(*args, **kwargs)

    monkeypatch.setattr(email_providers.httpx, "Client", FallbackClient)
    item_fb = enqueue_templated_email(
        isolated_db,
        tenant_id=tid,
        to_email="admin@educationosbd.com",
        template_key="security_alert",
        context={"event_title": "Security Check"},
        idempotency_key="tmpl_fallback_1",
        commit=True,
    )
    res_fb = dispatch_email_outbox_item(isolated_db, item_fb.id)
    assert res_fb.delivered is True
    assert res_fb.message_id == "re_fallback_002"
    assert len(fallback_payloads) == 2
    assert "template" in fallback_payloads[0]
    assert "html" in fallback_payloads[1]


def test_production_environment_defaults_to_supabase_auth_ownership(monkeypatch):
    """Verifies supabase_owns_auth_emails automatically evaluates True in production."""
    from app.core.config import Settings
    monkeypatch.delenv("SUPABASE_AUTH_MANAGED_EMAILS", raising=False)
    prod_settings = Settings(
        DATABASE_URL="sqlite:///:memory:",
        SECRET_KEY="x" * 40,
        ENVIRONMENT="production",
        SUPABASE_AUTH_MANAGED_EMAILS=None,
    )
    assert prod_settings.supabase_owns_auth_emails is True


