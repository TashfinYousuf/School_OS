# backend/app/api/endpoints/email.py
"""
EducationOS Resend Email, Compliance, Invoice Email & Webhook API Endpoints.
"""
from __future__ import annotations

import hashlib
import json
import logging
import os
import uuid
from typing import Any, Dict, List, Literal, Optional

from fastapi import (
    APIRouter,
    BackgroundTasks,
    Depends,
    Header,
    HTTPException,
    Query,
    Request,
    status,
)
from pydantic import BaseModel, EmailStr, Field
from sqlalchemy.orm import Session

from app.api.deps import (
    get_current_tenant_id,
    get_current_user_claims,
    get_db,
    require_roles,
)
from app.core.config import settings
from app.core.database import get_db as get_global_db
from app.models.finance import FeePayment, Invoice
from app.models.guardian import Guardian, GuardianStudentLink
from app.models.notification import NotificationOutbox
from app.models.student import Student
from app.models.subscription_payment import SubscriptionPayment
from app.models.billing import BillingInvoice
from app.services.email_providers import (
    sanitize_recipient_email,
    verify_resend_webhook_signature,
)
from app.services.email_service import (
    DEFAULT_OFFERS_TOPIC_ID,
    DEFAULT_OFFERS_TOPIC_NAME,
    ConsentRequiredError,
    EmailComplianceService,
    SuppressedRecipientError,
    dispatch_email_outbox_item,
    enqueue_templated_email,
    get_offers_topic_id,
    process_resend_webhook_event,
    schedule_background_dispatch,
    verify_unsubscribe_token,
)
from app.services.email_templates import list_registered_templates
from app.services.institution import get_institution_profile
from app.services.invoice_pdf import (
    InvoicePDFService,
    InvoiceRecordNotFoundError,
    UnconfirmedPaymentError,
)
from app.services.rate_limiter import RateLimiterService

logger = logging.getLogger("educationos.api.email")

router = APIRouter()
webhook_router = APIRouter()


class MarketingOptInPayload(BaseModel):
    email: EmailStr
    source: str = Field(..., min_length=2, max_length=100)
    topic_id: Optional[str] = Field(default=None, max_length=64)


class MarketingUnsubscribePayload(BaseModel):
    email: Optional[EmailStr] = None
    token: Optional[str] = None
    source: str = Field(default="preference_center", min_length=2, max_length=100)
    topic_id: Optional[str] = Field(default=None, max_length=64)


class PromotionalSendPayload(BaseModel):
    recipients: List[EmailStr] = Field(..., min_length=1, max_length=100)
    subject: str = Field(..., min_length=3, max_length=180)
    headline: str = Field(..., min_length=3, max_length=180)
    message: str = Field(..., min_length=5, max_length=4000)
    cta_label: str = Field(default="Explore Plans", min_length=2, max_length=60)
    cta_url: str = Field(default="/pricing", max_length=300)
    campaign_key: Optional[str] = Field(default=None, max_length=64)


class SendInvoiceEmailPayload(BaseModel):
    invoice_type: Literal["saas_billing", "student_fee"] = "saas_billing"
    recipient_email: Optional[EmailStr] = None
    payment_id: Optional[uuid.UUID] = None
    payment_reference: Optional[str] = None


class SendReminderEmailPayload(BaseModel):
    recipient_email: EmailStr
    invoice_number: str = Field(..., min_length=3, max_length=64)
    amount: Optional[str] = Field(default=None, max_length=32)
    currency: str = Field(default="BDT", max_length=8)
    due_info: str = Field(default="Payment is pending. Please settle to avoid service interruption.", max_length=300)
    reminder_key: Optional[str] = Field(default=None, max_length=64)


def _client_ip(request: Request) -> str:
    return request.client.host if request.client else "unknown"


# -----------------------------------------------------------------------------
# 1. Resend Webhook Endpoint (Svix Raw Body Signature Verification)
# -----------------------------------------------------------------------------
@webhook_router.post("/resend", status_code=status.HTTP_200_OK)
async def handle_resend_webhook(
    request: Request,
    svix_id: Optional[str] = Header(None, alias="svix-id"),
    svix_timestamp: Optional[str] = Header(None, alias="svix-timestamp"),
    svix_signature: Optional[str] = Header(None, alias="svix-signature"),
    db: Session = Depends(get_global_db),
):
    """
    Receives signed Resend delivery lifecycle webhooks:
    email.sent, email.delivered, email.delivery_delayed, email.bounced,
    email.complained, email.failed.
    """
    raw_body = await request.body()
    secret = (
        os.getenv("RESEND_WEBHOOK_SECRET")
        or getattr(settings, "RESEND_WEBHOOK_SECRET", None)
        or ""
    ).strip()

    if not secret:
        logger.warning("Resend webhook rejected: RESEND_WEBHOOK_SECRET is not configured.")
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Resend webhook signing secret is not configured.",
        )

    if not verify_resend_webhook_signature(
        raw_body=raw_body,
        svix_id=svix_id,
        svix_timestamp=svix_timestamp,
        svix_signature=svix_signature,
        webhook_secret=secret,
    ):
        logger.warning("Resend webhook signature verification failed svix_id=%s", svix_id or "missing")
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid Resend webhook cryptographic signature.",
        )

    try:
        payload = json.loads(raw_body.decode("utf-8"))
    except Exception:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Malformed JSON payload.")

    if not isinstance(payload, dict):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Webhook payload must be a JSON object.")

    sig_hash = hashlib.sha256((svix_signature or "").encode("utf-8")).hexdigest()
    return process_resend_webhook_event(
        db,
        svix_id=svix_id or f"resend_{hashlib.sha256(raw_body).hexdigest()[:24]}",
        signature_hash=sig_hash,
        event_payload=payload,
    )


# -----------------------------------------------------------------------------
# 2. Promotional Opt-In, One-Click Unsubscribe & Topic Dispatch
# -----------------------------------------------------------------------------
@router.post("/marketing/opt-in", status_code=status.HTTP_200_OK)
def opt_in_marketing_topic(
    payload: MarketingOptInPayload,
    request: Request,
    db: Session = Depends(get_db),
    claims: dict = Depends(get_current_user_claims),
):
    """
    Records explicit promotional email opt-in with timestamp and consent source
    for topic 'EducationOS Offers & Updates' (0c0c35df-f976-4b17-b3ff-0f13138fcd83).
    """
    RateLimiterService.check_key_rate_limit(
        f"email_optin:{claims.get('user_id')}:{_client_ip(request)}",
        max_requests=10,
        window_seconds=60,
    )
    target_topic = (payload.topic_id or get_offers_topic_id()).strip()
    if target_topic != DEFAULT_OFFERS_TOPIC_ID and target_topic != get_offers_topic_id():
        raise HTTPException(status_code=400, detail="Unsupported promotional topic ID.")

    caller_role = (claims.get("role") or "").lower()
    caller_email = (claims.get("email") or "").strip().lower()
    req_email = sanitize_recipient_email(str(payload.email))
    if caller_role not in ("admin", "superadmin") and req_email != caller_email:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Users may only opt in their own verified email address.",
        )

    return EmailComplianceService.record_marketing_opt_in(
        db=db,
        email=req_email,
        source=payload.source,
        tenant_id=str(claims.get("tenant_id") or "global"),
        actor_id=str(claims.get("user_id") or "user"),
        topic_id=target_topic,
    )


@router.post("/marketing/unsubscribe", status_code=status.HTTP_200_OK)
def unsubscribe_marketing_topic(
    payload: MarketingUnsubscribePayload,
    request: Request,
    db: Session = Depends(get_global_db),
):
    """Unsubscribes an email from promotional offers via signed token or explicit request."""
    RateLimiterService.check_key_rate_limit(
        f"email_unsub:{_client_ip(request)}",
        max_requests=20,
        window_seconds=60,
    )
    if payload.token:
        try:
            email, topic_id = verify_unsubscribe_token(payload.token)
        except ValueError as err:
            raise HTTPException(status_code=400, detail=str(err))
    elif payload.email:
        email = sanitize_recipient_email(str(payload.email))
        topic_id = (payload.topic_id or get_offers_topic_id()).strip()
    else:
        raise HTTPException(status_code=400, detail="Provide either a signed unsubscribe token or email.")

    return EmailComplianceService.unsubscribe_marketing(
        db=db,
        email=email,
        source=payload.source,
        tenant_id="global",
        actor_id="recipient",
        topic_id=topic_id,
    )


@router.get("/unsubscribe", status_code=status.HTTP_200_OK)
@router.post("/unsubscribe", status_code=status.HTTP_200_OK)
def one_click_unsubscribe(
    request: Request,
    token: str = Query(..., min_length=16),
    db: Session = Depends(get_global_db),
):
    """
    RFC 8058 One-Click List-Unsubscribe endpoint.
    Verifies cryptographic HMAC token and persists opt-out immediately.
    """
    RateLimiterService.check_key_rate_limit(
        f"email_oneclick_unsub:{_client_ip(request)}",
        max_requests=30,
        window_seconds=60,
    )
    try:
        email, topic_id = verify_unsubscribe_token(token)
    except ValueError as err:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(err))

    res = EmailComplianceService.unsubscribe_marketing(
        db=db,
        email=email,
        source="one_click_list_unsubscribe",
        tenant_id="global",
        actor_id="one_click_unsubscribe",
        topic_id=topic_id,
    )
    return {
        "status": "UNSUBSCRIBED",
        "topic_id": res["topic_id"],
        "topic_name": DEFAULT_OFFERS_TOPIC_NAME,
        "message": "You have been unsubscribed from EducationOS Offers & Updates.",
    }


@router.post("/promotional/send", status_code=status.HTTP_202_ACCEPTED)
def send_promotional_campaign_email(
    payload: PromotionalSendPayload,
    request: Request,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
    tenant_id: str = Depends(get_current_tenant_id),
    claims: dict = Depends(require_roles(["admin", "superadmin"])),
):
    """
    Queues promotional emails strictly for recipients who explicitly opted in
    to 'EducationOS Offers & Updates' (0c0c35df-f976-4b17-b3ff-0f13138fcd83).
    Never imports or sends to unconsented addresses.
    """
    RateLimiterService.check_key_rate_limit(
        f"promo_send:{claims.get('user_id')}:{_client_ip(request)}",
        max_requests=5,
        window_seconds=60,
    )
    tid = str(tenant_id)
    topic_id = get_offers_topic_id()
    campaign_ref = payload.campaign_key or uuid.uuid4().hex[:12]

    queued: List[Dict[str, str]] = []
    skipped: List[Dict[str, str]] = []

    for raw_addr in payload.recipients:
        clean_addr = sanitize_recipient_email(str(raw_addr))
        idemp = f"promo:{topic_id}:{campaign_ref}:{hashlib.sha256(clean_addr.encode()).hexdigest()[:16]}"
        try:
            item = enqueue_templated_email(
                db,
                tenant_id=tid,
                to_email=clean_addr,
                template_key="promotional_offer",
                context={
                    "subject": payload.subject,
                    "headline": payload.headline,
                    "message": payload.message,
                    "cta_label": payload.cta_label,
                    "cta_url": payload.cta_url,
                },
                idempotency_key=idemp,
                topic_id=topic_id,
                commit=False,
            )
            if item:
                queued.append({"outbox_id": str(item.id), "status": item.status})
        except ConsentRequiredError:
            skipped.append({"reason": "no_explicit_opt_in"})
        except SuppressedRecipientError:
            skipped.append({"reason": "suppressed"})

    db.commit()
    for q_item in queued:
        schedule_background_dispatch(
            background_tasks,
            db,
            db.query(NotificationOutbox).filter(NotificationOutbox.id == uuid.UUID(q_item["outbox_id"])).first(),
        )

    return {
        "status": "PROCESSED",
        "topic_id": topic_id,
        "topic_name": DEFAULT_OFFERS_TOPIC_NAME,
        "queued_count": len(queued),
        "skipped_count": len(skipped),
        "queued": queued,
        "skipped": skipped,
    }


# -----------------------------------------------------------------------------
# 3. Authoritative Invoice PDF & Payment Reminder Endpoints
# -----------------------------------------------------------------------------
@router.post("/invoices/{invoice_id}/send", status_code=status.HTTP_200_OK)
def send_verified_invoice_email(
    invoice_id: uuid.UUID,
    payload: SendInvoiceEmailPayload,
    request: Request,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
    tenant_id: str = Depends(get_current_tenant_id),
    claims: dict = Depends(require_roles(["admin", "superadmin", "finance_officer", "accountant"])),
):
    """
    Verifies authoritative payment confirmation (PAID/COMPLETED), generates/stores
    the PDF invoice, and dispatches an idempotent billing receipt email with PDF attached.
    """
    RateLimiterService.check_key_rate_limit(
        f"invoice_email:{claims.get('user_id')}:{_client_ip(request)}",
        max_requests=15,
        window_seconds=60,
    )
    tid = str(tenant_id)
    inst = get_institution_profile(db, tid)

    if payload.invoice_type == "saas_billing":
        invoice = (
            db.query(BillingInvoice)
            .filter(BillingInvoice.id == invoice_id, BillingInvoice.tenant_id == tid)
            .first()
        )
        if not invoice:
            raise HTTPException(status_code=404, detail="SaaS billing invoice not found.")

        try:
            _, _, asset_meta = InvoicePDFService.generate_for_billing_invoice(
                db=db,
                tenant_id=tid,
                invoice_id=invoice.id,
                payment_reference=payload.payment_reference,
            )
        except UnconfirmedPaymentError as err:
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(err))
        except InvoiceRecordNotFoundError as err:
            raise HTTPException(status_code=404, detail=str(err))

        target_email = str(payload.recipient_email or inst.email or claims.get("email") or "").strip().lower()
        if not target_email:
            raise HTTPException(status_code=400, detail="No deliverable recipient email resolved for billing invoice.")

        idemp = f"invoice_paid:{invoice.invoice_number}:{hashlib.sha256(target_email.encode()).hexdigest()[:16]}"
        try:
            item = enqueue_templated_email(
                db,
                tenant_id=tid,
                to_email=target_email,
                template_key="payment_receipt",
                context={
                    "school_name": inst.name,
                    "invoice_number": invoice.invoice_number,
                    "transaction_reference": asset_meta.get("transaction_reference") or invoice.invoice_number,
                    "amount": f"{float(invoice.amount):,.2f}",
                    "currency": invoice.currency or "BDT",
                    "payment_method": "VERIFIED",
                    "paid_at": invoice.paid_at.isoformat() if invoice.paid_at else "Confirmed",
                },
                idempotency_key=idemp,
                attachment_spec={
                    "kind": "saas_billing_invoice",
                    "invoice_id": str(invoice.id),
                    "payment_reference": asset_meta.get("payment_reference"),
                },
                commit=True,
            )
        except SuppressedRecipientError as err:
            raise HTTPException(status_code=422, detail=str(err))

        schedule_background_dispatch(background_tasks, db, item)
        return {
            "status": "QUEUED" if item else "SKIPPED",
            "outbox_id": str(item.id) if item else None,
            "invoice_number": invoice.invoice_number,
            "transaction_reference": asset_meta.get("transaction_reference"),
            "pdf_sha256": asset_meta.get("sha256_checksum"),
        }

    # Student Fee Payment Receipt / Invoice PDF
    pay_id = payload.payment_id
    payment: Optional[FeePayment] = None
    if pay_id:
        payment = (
            db.query(FeePayment)
            .filter(FeePayment.id == pay_id, FeePayment.tenant_id == tid)
            .first()
        )
    else:
        payment = (
            db.query(FeePayment)
            .filter(
                FeePayment.invoice_id == invoice_id,
                FeePayment.tenant_id == tid,
                FeePayment.payment_status == "COMPLETED",
                FeePayment.is_reversed == False,
            )
            .order_by(FeePayment.created_at.desc())
            .first()
        )

    if not payment:
        # Check if invoice exists to differentiate 404 vs unconfirmed payment
        inv = db.query(Invoice).filter(Invoice.id == invoice_id, Invoice.tenant_id == tid).first()
        if inv:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"Invoice {inv.invoice_number} has no confirmed COMPLETED payment.",
            )
        raise HTTPException(status_code=404, detail="Fee payment / invoice record not found.")

    try:
        _, _, asset_meta = InvoicePDFService.generate_for_fee_payment(
            db=db,
            tenant_id=tid,
            payment_id=payment.id,
        )
    except UnconfirmedPaymentError as err:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(err))

    # Resolve guardian or provided email
    resolved_email = str(payload.recipient_email or "").strip().lower()
    if not resolved_email:
        link = (
            db.query(GuardianStudentLink)
            .filter(
                GuardianStudentLink.student_id == payment.student_id,
                GuardianStudentLink.tenant_id == tid,
            )
            .first()
        )
        if link:
            g = db.query(Guardian).filter(Guardian.id == link.guardian_id, Guardian.tenant_id == tid).first()
            if g and g.email:
                resolved_email = g.email.strip().lower()

    if not resolved_email:
        raise HTTPException(status_code=400, detail="No recipient email found for student/guardian.")

    inv_no = str(asset_meta.get("invoice_number") or payment.receipt_number)
    idemp = f"fee_receipt:{payment.id}:{hashlib.sha256(resolved_email.encode()).hexdigest()[:16]}"
    try:
        item = enqueue_templated_email(
            db,
            tenant_id=tid,
            to_email=resolved_email,
            template_key="payment_receipt",
            context={
                "school_name": inst.name,
                "invoice_number": inv_no,
                "transaction_reference": asset_meta.get("transaction_reference") or payment.receipt_number,
                "amount": f"{float(payment.amount):,.2f}",
                "currency": payment.currency or "BDT",
                "payment_method": payment.payment_method,
                "paid_at": (payment.reconciled_at or payment.created_at).isoformat(),
            },
            idempotency_key=idemp,
            attachment_spec={
                "kind": "student_fee_receipt",
                "payment_id": str(payment.id),
            },
            commit=True,
        )
    except SuppressedRecipientError as err:
        raise HTTPException(status_code=422, detail=str(err))

    schedule_background_dispatch(background_tasks, db, item)
    return {
        "status": "QUEUED" if item else "SKIPPED",
        "outbox_id": str(item.id) if item else None,
        "invoice_number": inv_no,
        "transaction_reference": asset_meta.get("transaction_reference"),
        "pdf_sha256": asset_meta.get("sha256_checksum"),
    }


@router.post("/payment-reminders/send", status_code=status.HTTP_202_ACCEPTED)
def send_payment_reminder_email(
    payload: SendReminderEmailPayload,
    request: Request,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
    tenant_id: str = Depends(get_current_tenant_id),
    claims: dict = Depends(require_roles(["admin", "superadmin", "finance_officer", "accountant"])),
):
    """Queues an idempotent billing payment reminder email."""
    RateLimiterService.check_key_rate_limit(
        f"payment_reminder:{claims.get('user_id')}:{_client_ip(request)}",
        max_requests=20,
        window_seconds=60,
    )
    tid = str(tenant_id)
    inst = get_institution_profile(db, tid)
    rkey = payload.reminder_key or uuid.uuid4().hex[:10]
    idemp = f"payment_reminder:{payload.invoice_number}:{rkey}"
    try:
        item = enqueue_templated_email(
            db,
            tenant_id=tid,
            to_email=str(payload.recipient_email),
            template_key="payment_reminder",
            context={
                "school_name": inst.name,
                "invoice_number": payload.invoice_number,
                "amount": payload.amount,
                "currency": payload.currency,
                "due_info": payload.due_info,
            },
            idempotency_key=idemp,
            commit=True,
        )
    except SuppressedRecipientError as err:
        raise HTTPException(status_code=422, detail=str(err))

    schedule_background_dispatch(background_tasks, db, item)
    return {
        "status": "QUEUED" if item else "SKIPPED",
        "outbox_id": str(item.id) if item else None,
    }


# -----------------------------------------------------------------------------
# 4. Operational Visibility & Template Catalog
# -----------------------------------------------------------------------------
@router.get("/templates", status_code=status.HTTP_200_OK)
def get_email_templates_catalog(
    include_resend_remote: bool = Query(default=False),
    _=Depends(require_roles(["admin", "superadmin"])),
):
    """Lists registered email templates, Resend published aliases, and sender categories."""
    from app.services.email_providers import ResendEmailProvider
    out: Dict[str, Any] = {
        "domain": "educationosbd.com",
        "support_email": "support@educationosbd.com",
        "admin_email": "admin@educationosbd.com",
        "offers_topic": {
            "id": get_offers_topic_id(),
            "name": DEFAULT_OFFERS_TOPIC_NAME,
        },
        "templates": list_registered_templates(),
    }
    if include_resend_remote:
        out["resend_published"] = ResendEmailProvider().list_published_templates()
    return out


@router.get("/delivery-logs", status_code=status.HTTP_200_OK)
def list_email_delivery_logs(
    limit: int = Query(default=25, ge=1, le=100),
    db: Session = Depends(get_db),
    tenant_id: str = Depends(get_current_tenant_id),
    _=Depends(require_roles(["admin", "superadmin"])),
):
    """
    Lists sanitized email delivery statuses, provider message IDs, and webhook events
    for the verified tenant (excludes raw HTML bodies, tokens, OTPs, and secrets).
    """
    tid = str(tenant_id)
    rows = (
        db.query(NotificationOutbox)
        .filter(
            NotificationOutbox.tenant_id == tid,
            NotificationOutbox.channel == "EMAIL",
        )
        .order_by(NotificationOutbox.created_at.desc())
        .limit(limit)
        .all()
    )
    items = []
    for r in rows:
        meta = r.metadata_payload if isinstance(r.metadata_payload, dict) else {}
        items.append({
            "id": str(r.id),
            "recipient_hash": hashlib.sha256(r.recipient.lower().encode()).hexdigest()[:16],
            "recipient_domain": r.recipient.split("@", 1)[1] if "@" in r.recipient else None,
            "template_key": meta.get("template_key"),
            "category": meta.get("category"),
            "from_email": meta.get("from_email"),
            "status": r.status,
            "provider": r.provider,
            "provider_message_id": r.provider_message_id,
            "retry_count": r.retry_count,
            "delivery_events": meta.get("delivery_events") or [],
            "created_at": r.created_at.isoformat() if r.created_at else None,
            "sent_at": r.sent_at.isoformat() if r.sent_at else None,
        })
    return {"total": len(items), "items": items}


@router.get("/suppressions/check", status_code=status.HTTP_200_OK)
def check_recipient_suppression_status(
    email: EmailStr = Query(...),
    db: Session = Depends(get_db),
    _=Depends(require_roles(["admin", "superadmin"])),
):
    """Checks whether a specific email address is currently suppressed or opted into offers."""
    clean = sanitize_recipient_email(str(email))
    suppressed, reason = EmailComplianceService.is_suppressed(db, clean)
    opted_in = EmailComplianceService.has_marketing_consent(db, clean)
    return {
        "email_hash": hashlib.sha256(clean.encode()).hexdigest()[:16],
        "suppressed": suppressed,
        "suppression_reason": reason,
        "offers_opted_in": opted_in,
        "offers_topic_id": get_offers_topic_id(),
    }

