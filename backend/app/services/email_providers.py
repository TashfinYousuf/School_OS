# backend/app/services/email_providers.py
"""
Modular Email Provider Abstraction & Resend Integration for EducationOS.

Security & Reliability Invariants:
1. Approved Sender Identity Allowlist: Restricts From addresses to verified
   educationosbd.com identities (security@, billing@, noreply@, offers@).
2. Header Injection Protection: Rejects CR/LF/NUL bytes in subject, addresses,
   header keys/values, and attachment filenames.
3. Recipient Validation & Synthetic Domain Quarantine: Validates email syntax and
   prevents internal/synthetic addresses (.internal, .local, .invalid) from hitting Resend.
4. Permanent vs Transient Failure Classification: HTTP 4xx validation/suppression
   errors are flagged permanent (no infinite retries); 429/5xx/network errors are transient.
5. Resend Svix Webhook Signature Verification: Constant-time HMAC-SHA256 verification
   against raw request bytes with replay timestamp window enforcement.
"""
from __future__ import annotations

import base64
import datetime
import enum
import hashlib
import hmac
import logging
import os
import re
import smtplib
import time
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from email.mime.application import MIMEApplication
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from email.utils import parseaddr
from typing import Any, Dict, List, Optional

import httpx

logger = logging.getLogger("educationos.email.providers")

APPROVED_SENDER_DOMAIN = "educationosbd.com"
APPROVED_SENDER_EMAILS = frozenset({
    "security@educationosbd.com",
    "billing@educationosbd.com",
    "noreply@educationosbd.com",
    "offers@educationosbd.com",
    "support@educationosbd.com",
    "admin@educationosbd.com",
})
SYNTHETIC_TLDS = (".internal", ".local", ".invalid", ".localhost", ".example")
MAX_TOTAL_ATTACHMENT_BYTES = 10 * 1024 * 1024  # 10 MB safety cap (Resend cap is 40MB)
_EMAIL_RE = re.compile(r"^[A-Za-z0-9.!#$%&'*+/=?^_`{|}~-]+@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)+$")
_HEADER_INJECTION_RE = re.compile(r"[\r\n\x00]")


class EmailCategory(str, enum.Enum):
    SECURITY = "SECURITY"
    BILLING = "BILLING"
    TRANSACTIONAL = "TRANSACTIONAL"
    PROMOTIONAL = "PROMOTIONAL"


@dataclass
class EmailAttachment:
    filename: str
    content_bytes: bytes
    content_type: str = "application/pdf"


@dataclass
class EmailMessage:
    to_email: str
    from_email: str
    subject: str
    html_body: str
    text_body: Optional[str] = None
    category: EmailCategory = EmailCategory.TRANSACTIONAL
    template_alias: Optional[str] = None
    template_variables: Dict[str, Any] = field(default_factory=dict)
    idempotency_key: Optional[str] = None
    reply_to: Optional[str] = None
    headers: Dict[str, str] = field(default_factory=dict)
    attachments: List[EmailAttachment] = field(default_factory=list)
    tags: Dict[str, str] = field(default_factory=dict)


@dataclass
class EmailSendResult:
    delivered: bool
    status: str  # SENT, FAILED, NOT_CONFIGURED, SUPPRESSED, PERMANENT_FAILURE
    provider: str
    recipient: str
    message_id: Optional[str] = None
    error: Optional[str] = None
    is_permanent: bool = False
    http_status: Optional[int] = None
    dispatched_at: Optional[str] = None


def prevent_header_injection(value: str, field_name: str = "header") -> str:
    """Rejects CR, LF, and NUL bytes to prevent SMTP/HTTP email header injection."""
    if value is None:
        return ""
    if _HEADER_INJECTION_RE.search(value):
        raise ValueError(f"Header injection detected in {field_name}.")
    return value.strip()


def sanitize_recipient_email(raw_email: str) -> str:
    """Validates and normalizes recipient email address."""
    clean = prevent_header_injection(raw_email, "recipient").lower()
    if len(clean) > 254 or not _EMAIL_RE.match(clean):
        raise ValueError("Invalid recipient email format.")
    return clean


def is_synthetic_internal_email(email: str) -> bool:
    """Returns True for internal/synthetic student/guardian placeholder addresses."""
    clean = (email or "").strip().lower()
    if "@" not in clean:
        return True
    domain = clean.split("@", 1)[1]
    return any(domain.endswith(sfx) or domain == sfx.lstrip(".") for sfx in SYNTHETIC_TLDS)


def resolve_sender_for_category(category: EmailCategory) -> str:
    """Resolves the configured sender identity for an email category."""
    mapping = {
        EmailCategory.SECURITY: os.getenv(
            "RESEND_FROM_SECURITY", "EducationOS Security <security@educationosbd.com>"
        ),
        EmailCategory.BILLING: os.getenv(
            "RESEND_FROM_BILLING", "EducationOS Billing <billing@educationosbd.com>"
        ),
        EmailCategory.TRANSACTIONAL: os.getenv(
            "RESEND_FROM_NOREPLY", "EducationOS <noreply@educationosbd.com>"
        ),
        EmailCategory.PROMOTIONAL: os.getenv(
            "RESEND_FROM_OFFERS", "EducationOS Offers <offers@educationosbd.com>"
        ),
    }
    return mapping.get(category, mapping[EmailCategory.TRANSACTIONAL]).strip()


def resolve_reply_to_for_category(category: EmailCategory) -> str:
    """Resolves the appropriate Reply-To inbox for each email category."""
    mapping = {
        EmailCategory.SECURITY: "security@educationosbd.com",
        EmailCategory.BILLING: "billing@educationosbd.com",
        EmailCategory.TRANSACTIONAL: "support@educationosbd.com",
        EmailCategory.PROMOTIONAL: "support@educationosbd.com",
    }
    return mapping.get(category, "support@educationosbd.com")


def validate_sender_identity(from_header: str, allow_legacy_smtp: bool = False) -> str:
    """
    Validates that the sender address is an approved EducationOS identity
    and contains zero header injection characters.
    """
    clean_header = prevent_header_injection(from_header, "from")
    _, addr = parseaddr(clean_header)
    addr_lower = (addr or "").strip().lower()
    if not addr_lower or not _EMAIL_RE.match(addr_lower):
        raise ValueError("Invalid sender email identity.")

    env = os.getenv("ENVIRONMENT", "development").strip().lower()
    if addr_lower in APPROVED_SENDER_EMAILS:
        return clean_header

    domain = addr_lower.split("@", 1)[1]
    if domain == APPROVED_SENDER_DOMAIN:
        return clean_header

    # In non-production testing, onboarding@resend.dev may be configured via env
    if env in ("development", "test", "testing") and addr_lower == "onboarding@resend.dev":
        return clean_header

    # Legacy SMTP fallback when Resend is not active
    if allow_legacy_smtp and addr_lower == os.getenv("SMTP_FROM_EMAIL", "").strip().lower():
        return clean_header

    raise ValueError(f"Unapproved sender identity '{addr_lower}'. Restricted to @{APPROVED_SENDER_DOMAIN}.")


def validate_attachments(attachments: List[EmailAttachment]) -> None:
    """Enforces attachment filename sanitization, magic-byte PDF verification, and size caps."""
    total_size = 0
    for att in attachments:
        clean_name = prevent_header_injection(att.filename, "attachment.filename")
        if "/" in clean_name or "\\" in clean_name or ".." in clean_name:
            raise ValueError("Invalid attachment filename: path traversal characters rejected.")
        if not att.content_bytes:
            raise ValueError(f"Attachment '{clean_name}' is empty.")
        total_size += len(att.content_bytes)
        if total_size > MAX_TOTAL_ATTACHMENT_BYTES:
            raise ValueError("Total email attachments exceed maximum permitted 10 MB cap.")
        if (att.content_type == "application/pdf" or clean_name.lower().endswith(".pdf")) and not att.content_bytes.startswith(b"%PDF-"):
            raise ValueError(f"Attachment '{clean_name}' failed PDF magic-byte verification.")


def verify_resend_webhook_signature(
    raw_body: bytes,
    svix_id: Optional[str],
    svix_timestamp: Optional[str],
    svix_signature: Optional[str],
    webhook_secret: str,
    tolerance_seconds: int = 300,
) -> bool:
    """
    Verifies a Resend (Svix) webhook signature against the exact raw request bytes.
    Format: signedContent = f"{svix_id}.{svix_timestamp}.{raw_body_utf8}"
    Secret: base64-decoded bytes after stripping optional 'whsec_' prefix.
    Signature header: space-delimited tokens like "v1,<base64_sig>".
    """
    if not webhook_secret or not svix_id or not svix_timestamp or not svix_signature:
        return False

    try:
        ts_int = int(svix_timestamp.strip())
    except (ValueError, TypeError):
        return False

    now_sec = int(time.time())
    if abs(now_sec - ts_int) > tolerance_seconds:
        logger.warning("Resend webhook rejected: timestamp outside tolerance window (%ss).", tolerance_seconds)
        return False

    secret_part = webhook_secret.strip()
    if secret_part.startswith("whsec_"):
        secret_part = secret_part[len("whsec_"):]

    try:
        key_bytes = base64.b64decode(secret_part)
    except Exception:
        return False

    signed_content = f"{svix_id.strip()}.{svix_timestamp.strip()}.".encode("utf-8") + raw_body
    digest = hmac.new(key_bytes, signed_content, hashlib.sha256).digest()
    expected_b64 = base64.b64encode(digest).decode("utf-8")

    for token in svix_signature.strip().split():
        parts = token.split(",", 1)
        if len(parts) == 2 and parts[0] == "v1":
            if hmac.compare_digest(expected_b64, parts[1]):
                return True
    return False


class BaseEmailProvider(ABC):
    name: str = "base"

    @abstractmethod
    def is_configured(self) -> bool:
        ...

    @abstractmethod
    def send(self, message: EmailMessage) -> EmailSendResult:
        ...


class ResendEmailProvider(BaseEmailProvider):
    name = "resend"
    BASE_URL = "https://api.resend.com"

    def __init__(self, api_key: Optional[str] = None, timeout: float = 10.0):
        self.api_key = (api_key if api_key is not None else os.getenv("RESEND_API_KEY", "")).strip()
        self.timeout = timeout

    def is_configured(self) -> bool:
        return bool(self.api_key)

    def send(self, message: EmailMessage) -> EmailSendResult:
        now_iso = datetime.datetime.now(datetime.timezone.utc).isoformat()
        if not self.is_configured():
            return EmailSendResult(
                delivered=False,
                status="NOT_CONFIGURED",
                provider=self.name,
                recipient=message.to_email,
                error="RESEND_API_KEY is not configured.",
                is_permanent=False,
                dispatched_at=now_iso,
            )

        try:
            clean_to = sanitize_recipient_email(message.to_email)
            clean_from = validate_sender_identity(message.from_email)
            clean_subject = prevent_header_injection(message.subject, "subject")
            validate_attachments(message.attachments)
            clean_headers: Dict[str, str] = {}
            for k, v in (message.headers or {}).items():
                clean_k = prevent_header_injection(str(k), "header_key")
                clean_v = prevent_header_injection(str(v), f"header[{clean_k}]")
                clean_headers[clean_k] = clean_v
            clean_reply_to = sanitize_recipient_email(message.reply_to) if message.reply_to else None
        except ValueError as val_err:
            return EmailSendResult(
                delivered=False,
                status="PERMANENT_FAILURE",
                provider=self.name,
                recipient=message.to_email,
                error=str(val_err),
                is_permanent=True,
                dispatched_at=now_iso,
            )

        if is_synthetic_internal_email(clean_to):
            return EmailSendResult(
                delivered=False,
                status="PERMANENT_FAILURE",
                provider=self.name,
                recipient=clean_to,
                error="Synthetic internal domain is non-routable for external Resend delivery.",
                is_permanent=True,
                dispatched_at=now_iso,
            )

        base_payload: Dict[str, Any] = {
            "from": clean_from,
            "to": [clean_to],
            "subject": clean_subject,
        }
        if clean_reply_to:
            base_payload["reply_to"] = clean_reply_to
        if clean_headers:
            base_payload["headers"] = clean_headers
        if message.attachments:
            base_payload["attachments"] = [
                {
                    "filename": prevent_header_injection(att.filename, "attachment.filename"),
                    "content": base64.b64encode(att.content_bytes).decode("ascii"),
                    "content_type": att.content_type,
                }
                for att in message.attachments
            ]
        if message.tags:
            base_payload["tags"] = [
                {
                    "name": re.sub(r"[^A-Za-z0-9_-]", "_", str(k))[:64],
                    "value": re.sub(r"[^A-Za-z0-9_-]", "_", str(v))[:64],
                }
                for k, v in message.tags.items()
            ]

        use_published_templates = os.getenv("RESEND_USE_PUBLISHED_TEMPLATES", "true").lower() in ("true", "1", "yes")
        allow_html_fallback = os.getenv("RESEND_TEMPLATE_HTML_FALLBACK", "true").lower() in ("true", "1", "yes")
        using_template = bool(use_published_templates and message.template_alias)

        payload = dict(base_payload)
        if using_template:
            # Resend API rule: 'template' is mutually exclusive with 'html' and 'text'
            safe_vars = {
                str(k): (v if isinstance(v, (int, float)) else str(v))
                for k, v in (message.template_variables or {}).items()
                if v is not None
            }
            payload["template"] = {
                "id": message.template_alias,
                "variables": safe_vars,
            }
        else:
            payload["html"] = message.html_body
            if message.text_body:
                payload["text"] = message.text_body

        req_headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }
        if message.idempotency_key:
            req_headers["Idempotency-Key"] = prevent_header_injection(message.idempotency_key, "Idempotency-Key")[:256]

        def _post_resend(send_payload: Dict[str, Any], hdrs: Dict[str, str]):
            with httpx.Client(timeout=self.timeout) as client:
                return client.post(f"{self.BASE_URL}/emails", json=send_payload, headers=hdrs)

        try:
            resp = _post_resend(payload, req_headers)
            if using_template and allow_html_fallback and resp.status_code in (400, 404, 422):
                err_text = (resp.text or "").lower()
                if "template" in err_text or "variable" in err_text:
                    logger.warning(
                        "Resend published template '%s' returned HTTP %s; falling back to sanitized HTML.",
                        message.template_alias,
                        resp.status_code,
                    )
                    fallback_payload = dict(base_payload)
                    fallback_payload["html"] = message.html_body
                    if message.text_body:
                        fallback_payload["text"] = message.text_body
                    fallback_headers = dict(req_headers)
                    if message.idempotency_key:
                        fallback_headers["Idempotency-Key"] = f"{req_headers['Idempotency-Key'][:240]}-html"
                    resp = _post_resend(fallback_payload, fallback_headers)
        except (httpx.TimeoutException, httpx.NetworkError, OSError) as net_err:
            logger.warning("Resend transient network failure: %s", type(net_err).__name__)
            return EmailSendResult(
                delivered=False,
                status="FAILED",
                provider=self.name,
                recipient=clean_to,
                error=f"Transient provider connection error: {type(net_err).__name__}",
                is_permanent=False,
                dispatched_at=now_iso,
            )
        except Exception as exc:
            logger.error("Resend unexpected dispatch exception: %s", type(exc).__name__)
            return EmailSendResult(
                delivered=False,
                status="FAILED",
                provider=self.name,
                recipient=clean_to,
                error=f"Provider dispatch exception: {type(exc).__name__}",
                is_permanent=False,
                dispatched_at=now_iso,
            )

        if 200 <= resp.status_code < 300:
            try:
                body = resp.json()
            except Exception:
                body = {}
            msg_id = body.get("id") or f"resend_{int(datetime.datetime.now(datetime.timezone.utc).timestamp())}"
            return EmailSendResult(
                delivered=True,
                status="SENT",
                provider=self.name,
                recipient=clean_to,
                message_id=str(msg_id),
                http_status=resp.status_code,
                dispatched_at=now_iso,
            )

        # Classify permanent 4xx errors (except 429 rate limit & 408 timeout) vs transient errors
        is_permanent = resp.status_code in (400, 401, 403, 404, 422)
        err_msg = f"Resend API error HTTP {resp.status_code}"
        try:
            err_json = resp.json()
            if isinstance(err_json, dict) and err_json.get("message"):
                # Keep safe error summary only
                err_msg = f"Resend HTTP {resp.status_code}: {str(err_json.get('name', 'error'))} - {str(err_json.get('message'))[:180]}"
        except Exception:
            pass

        logger.warning("Resend send failed http=%s permanent=%s", resp.status_code, is_permanent)
        return EmailSendResult(
            delivered=False,
            status="PERMANENT_FAILURE" if is_permanent else "FAILED",
            provider=self.name,
            recipient=clean_to,
            error=err_msg,
            is_permanent=is_permanent,
            http_status=resp.status_code,
            dispatched_at=now_iso,
        )

    def sync_contact_topic(
        self,
        email: str,
        topic_id: str,
        opt_in: bool,
        first_name: Optional[str] = None,
        last_name: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        Synchronizes contact and topic preference with Resend Contacts/Topics API.
        Never leaks API key in returned data or logs.
        """
        if not self.is_configured():
            return {"synced": False, "reason": "RESEND_API_KEY not configured"}

        clean_email = sanitize_recipient_email(email)
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }
        try:
            with httpx.Client(timeout=self.timeout) as client:
                contact_payload: Dict[str, Any] = {
                    "email": clean_email,
                    "unsubscribed": False if opt_in else False,  # Topic-level opt-out preserves transactional eligibility
                }
                if first_name:
                    contact_payload["first_name"] = first_name[:64]
                if last_name:
                    contact_payload["last_name"] = last_name[:64]
                client.post(f"{self.BASE_URL}/contacts", json=contact_payload, headers=headers)

                topic_resp = client.patch(
                    f"{self.BASE_URL}/contacts/{clean_email}/topics",
                    json={
                        "topics": [
                            {
                                "id": topic_id,
                                "subscription": "opt_in" if opt_in else "opt_out",
                            }
                        ]
                    },
                    headers=headers,
                )
                return {
                    "synced": 200 <= topic_resp.status_code < 300,
                    "http_status": topic_resp.status_code,
                }
        except Exception as exc:
            logger.warning("Resend contact topic sync skipped: %s", type(exc).__name__)
            return {"synced": False, "reason": type(exc).__name__}

    def list_published_templates(self) -> Dict[str, Any]:
        """Inspects published Resend templates without exposing credentials."""
        if not self.is_configured():
            return {"configured": False, "templates": []}
        try:
            with httpx.Client(timeout=self.timeout) as client:
                resp = client.get(
                    f"{self.BASE_URL}/templates?limit=50",
                    headers={"Authorization": f"Bearer {self.api_key}"},
                )
            if 200 <= resp.status_code < 300:
                body = resp.json()
                data = body.get("data") if isinstance(body, dict) else []
                return {
                    "configured": True,
                    "templates": [
                        {
                            "id": t.get("id"),
                            "alias": t.get("alias"),
                            "name": t.get("name"),
                            "status": t.get("status"),
                        }
                        for t in (data or [])
                    ],
                }
            return {"configured": True, "error": f"HTTP {resp.status_code}", "templates": []}
        except Exception as exc:
            return {"configured": True, "error": type(exc).__name__, "templates": []}


class MockEmailProvider(BaseEmailProvider):
    name = "mock"

    def is_configured(self) -> bool:
        return True

    def send(self, message: EmailMessage) -> EmailSendResult:
        now_iso = datetime.datetime.now(datetime.timezone.utc).isoformat()
        try:
            clean_to = sanitize_recipient_email(message.to_email)
            validate_sender_identity(message.from_email, allow_legacy_smtp=True)
            prevent_header_injection(message.subject, "subject")
            validate_attachments(message.attachments)
        except ValueError as val_err:
            return EmailSendResult(
                delivered=False,
                status="PERMANENT_FAILURE",
                provider=self.name,
                recipient=message.to_email,
                error=str(val_err),
                is_permanent=True,
                dispatched_at=now_iso,
            )

        logger.info(
            "[MOCK EMAIL] category=%s recipient_domain=%s attachments=%d",
            message.category.value,
            clean_to.split("@", 1)[1],
            len(message.attachments),
        )
        return EmailSendResult(
            delivered=True,
            status="SENT",
            provider=self.name,
            recipient=clean_to,
            message_id=f"mock_email_{int(datetime.datetime.now(datetime.timezone.utc).timestamp() * 1000)}",
            dispatched_at=now_iso,
        )


class SmtpEmailProvider(BaseEmailProvider):
    name = "smtp"

    def __init__(self):
        self.host = os.getenv("SMTP_HOST", "").strip()
        self.port = int(os.getenv("SMTP_PORT", "587").strip() or "587")
        self.user = os.getenv("SMTP_USER", "").strip()
        self.password = os.getenv("SMTP_PASSWORD", "").strip()
        self.use_tls = os.getenv("SMTP_USE_TLS", "true").lower() in ("true", "1", "yes")

    def is_configured(self) -> bool:
        return bool(self.host and self.user and self.password)

    def send(self, message: EmailMessage) -> EmailSendResult:
        now_iso = datetime.datetime.now(datetime.timezone.utc).isoformat()
        if not self.is_configured():
            return EmailSendResult(
                delivered=False,
                status="NOT_CONFIGURED",
                provider=self.name,
                recipient=message.to_email,
                error="SMTP credentials missing.",
                dispatched_at=now_iso,
            )
        try:
            clean_to = sanitize_recipient_email(message.to_email)
            clean_from = validate_sender_identity(message.from_email, allow_legacy_smtp=True)
            clean_subject = prevent_header_injection(message.subject, "subject")
            validate_attachments(message.attachments)
        except ValueError as val_err:
            return EmailSendResult(
                delivered=False,
                status="PERMANENT_FAILURE",
                provider=self.name,
                recipient=message.to_email,
                error=str(val_err),
                is_permanent=True,
                dispatched_at=now_iso,
            )

        try:
            msg = MIMEMultipart("mixed")
            msg["Subject"] = clean_subject
            msg["From"] = clean_from
            msg["To"] = clean_to
            for k, v in (message.headers or {}).items():
                msg[prevent_header_injection(str(k), "header_key")] = prevent_header_injection(str(v), "header_val")

            alt = MIMEMultipart("alternative")
            if message.text_body:
                alt.attach(MIMEText(message.text_body, "plain", "utf-8"))
            alt.attach(MIMEText(message.html_body, "html", "utf-8"))
            msg.attach(alt)

            for att in message.attachments:
                part = MIMEApplication(att.content_bytes, _subtype="pdf")
                part.add_header("Content-Disposition", "attachment", filename=att.filename)
                msg.attach(part)

            _, from_addr = parseaddr(clean_from)
            if self.port == 465:
                with smtplib.SMTP_SSL(self.host, self.port, timeout=10) as server:
                    server.login(self.user, self.password)
                    server.sendmail(from_addr, [clean_to], msg.as_string())
            else:
                with smtplib.SMTP(self.host, self.port, timeout=10) as server:
                    if self.use_tls:
                        server.starttls()
                    server.login(self.user, self.password)
                    server.sendmail(from_addr, [clean_to], msg.as_string())

            return EmailSendResult(
                delivered=True,
                status="SENT",
                provider=self.name,
                recipient=clean_to,
                message_id=f"smtp_{datetime.datetime.now(datetime.timezone.utc).strftime('%Y%m%d%H%M%S')}",
                dispatched_at=now_iso,
            )
        except Exception as exc:
            logger.error("SMTP dispatch error: %s", type(exc).__name__)
            return EmailSendResult(
                delivered=False,
                status="FAILED",
                provider=self.name,
                recipient=clean_to,
                error=str(exc)[:200],
                dispatched_at=now_iso,
            )

