# backend/app/services/invoice_pdf.py
"""
Authoritative Invoice & Receipt PDF Generator for EducationOS.

Invariants:
1. Authoritative Payment Verification: Queries persisted database records and strictly
   requires confirmed payment status (PAID / COMPLETED, non-reversed) before generating
   or allowing invoice PDF dispatch.
2. Immutable Identifiers: Embeds the immutable invoice number and verified transaction
   reference directly into the generated PDF and metadata ledger.
3. Secure Attachment & Metadata Persistence: Stores PDF metadata and checksums in
   UploadedAsset (category='receipts', is_public=False) via StorageService and never
   accepts raw client-supplied file paths or arbitrary unverified amounts.
"""
from __future__ import annotations

import datetime
import hashlib
import io
import logging
import re
import uuid
from decimal import Decimal
from typing import Any, Dict, List, Optional, Tuple
from zoneinfo import ZoneInfo

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import mm
from reportlab.pdfgen import canvas
from sqlalchemy import inspect as sa_inspect
from sqlalchemy.orm import Session

from app.models.billing import BillingInvoice
from app.models.finance import FeePayment, Invoice
from app.models.storage import UploadedAsset
from app.models.student import Student
from app.models.subscription_payment import SubscriptionPayment
from app.services.institution import get_institution_profile
from app.services.storage_service import StorageService

logger = logging.getLogger("educationos.email.invoice_pdf")

DHAKA_TZ = ZoneInfo("Asia/Dhaka")


class UnconfirmedPaymentError(ValueError):
    """Raised when attempting to generate or send a paid invoice for an unconfirmed payment."""


class InvoiceRecordNotFoundError(LookupError):
    """Raised when the authoritative invoice or payment record cannot be found in tenant scope."""


def _sanitize_pdf_filename(invoice_number: str) -> str:
    safe = re.sub(r"[^A-Za-z0-9_.-]+", "_", (invoice_number or "invoice").strip())[:80]
    if not safe.lower().endswith(".pdf"):
        safe = f"{safe}.pdf"
    return safe


def _format_dhaka_time(dt: Optional[datetime.datetime]) -> str:
    if dt is None:
        return datetime.datetime.now(DHAKA_TZ).strftime("%d %b %Y, %I:%M %p %Z")
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=datetime.timezone.utc)
    return dt.astimezone(DHAKA_TZ).strftime("%d %b %Y, %I:%M %p %Z")


def _render_invoice_pdf_bytes(
    *,
    issuer_name: str,
    issuer_subline: str,
    title: str,
    invoice_number: str,
    transaction_reference: str,
    payment_status: str,
    issued_at_str: str,
    bill_to_label: str,
    line_items: List[Dict[str, Any]],
    total_amount: Decimal,
    currency: str,
    payment_method: str,
    extra_notes: Optional[str] = None,
) -> bytes:
    """Renders a clean, structured A4 PDF document using ReportLab."""
    buf = io.BytesIO()
    c = canvas.Canvas(buf, pagesize=A4)
    width, height = A4

    # Header bar
    c.setFillColor(colors.HexColor("#0F172A"))
    c.rect(0, height - 34 * mm, width, 34 * mm, stroke=0, fill=1)

    c.setFillColor(colors.white)
    c.setFont("Helvetica-Bold", 18)
    c.drawString(20 * mm, height - 16 * mm, issuer_name[:60])
    c.setFont("Helvetica", 9.5)
    c.drawString(20 * mm, height - 23 * mm, issuer_subline[:95])

    # Status badge
    c.setFillColor(colors.HexColor("#059669"))
    c.roundRect(width - 55 * mm, height - 22 * mm, 35 * mm, 9 * mm, 3 * mm, stroke=0, fill=1)
    c.setFillColor(colors.white)
    c.setFont("Helvetica-Bold", 9)
    c.drawCentredString(width - 37.5 * mm, height - 19 * mm, payment_status[:16])

    # Document title & metadata block
    y = height - 48 * mm
    c.setFillColor(colors.HexColor("#0F172A"))
    c.setFont("Helvetica-Bold", 15)
    c.drawString(20 * mm, y, title[:64])

    y -= 10 * mm
    c.setFont("Helvetica-Bold", 9.5)
    c.setFillColor(colors.HexColor("#475569"))
    c.drawString(20 * mm, y, "INVOICE NUMBER:")
    c.drawString(110 * mm, y, "TRANSACTION REFERENCE:")

    y -= 5 * mm
    c.setFont("Courier-Bold", 10.5)
    c.setFillColor(colors.HexColor("#0F172A"))
    c.drawString(20 * mm, y, invoice_number[:48])
    c.drawString(110 * mm, y, transaction_reference[:48])

    y -= 9 * mm
    c.setFont("Helvetica-Bold", 9.5)
    c.setFillColor(colors.HexColor("#475569"))
    c.drawString(20 * mm, y, "CONFIRMED AT (ASIA/DHAKA):")
    c.drawString(110 * mm, y, "PAYMENT METHOD:")

    y -= 5 * mm
    c.setFont("Helvetica", 10)
    c.setFillColor(colors.HexColor("#0F172A"))
    c.drawString(20 * mm, y, issued_at_str[:48])
    c.drawString(110 * mm, y, payment_method[:32])

    y -= 9 * mm
    c.setFont("Helvetica-Bold", 9.5)
    c.setFillColor(colors.HexColor("#475569"))
    c.drawString(20 * mm, y, "BILL TO:")
    y -= 5 * mm
    c.setFont("Helvetica", 10)
    c.setFillColor(colors.HexColor("#0F172A"))
    c.drawString(20 * mm, y, bill_to_label[:85])

    # Line items table header
    y -= 14 * mm
    c.setFillColor(colors.HexColor("#F1F5F9"))
    c.rect(20 * mm, y - 2 * mm, width - 40 * mm, 8 * mm, stroke=0, fill=1)
    c.setFillColor(colors.HexColor("#334155"))
    c.setFont("Helvetica-Bold", 9)
    c.drawString(23 * mm, y + 1 * mm, "DESCRIPTION")
    c.drawRightString(width - 62 * mm, y + 1 * mm, "QTY")
    c.drawRightString(width - 42 * mm, y + 1 * mm, "UNIT")
    c.drawRightString(width - 23 * mm, y + 1 * mm, f"TOTAL ({currency})")

    y -= 8 * mm
    c.setFont("Helvetica", 9.5)
    c.setFillColor(colors.HexColor("#0F172A"))
    for item in line_items[:20]:
        desc = str(item.get("description") or "Line Item")[:62]
        qty = str(item.get("quantity") or 1)
        unit = f"{Decimal(str(item.get('unit_price', 0))):.2f}"
        total = f"{Decimal(str(item.get('total_price', 0))):.2f}"
        c.drawString(23 * mm, y, desc)
        c.drawRightString(width - 62 * mm, y, qty)
        c.drawRightString(width - 42 * mm, y, unit)
        c.drawRightString(width - 23 * mm, y, total)
        y -= 7 * mm

    # Divider and grand total
    y -= 3 * mm
    c.setStrokeColor(colors.HexColor("#CBD5E1"))
    c.line(20 * mm, y, width - 20 * mm, y)
    y -= 8 * mm
    c.setFont("Helvetica-Bold", 12)
    c.drawRightString(width - 52 * mm, y, "TOTAL PAID:")
    c.setFillColor(colors.HexColor("#059669"))
    c.drawRightString(width - 23 * mm, y, f"{currency} {total_amount:,.2f}")

    if extra_notes:
        y -= 12 * mm
        c.setFont("Helvetica", 8.5)
        c.setFillColor(colors.HexColor("#475569"))
        c.drawString(20 * mm, y, extra_notes[:100])

    # Verification footer
    digest_seed = f"{invoice_number}|{transaction_reference}|{total_amount:.2f}|{currency}"
    verification_hash = hashlib.sha256(digest_seed.encode("utf-8")).hexdigest()[:24].upper()
    c.setStrokeColor(colors.HexColor("#E2E8F0"))
    c.line(20 * mm, 24 * mm, width - 20 * mm, 24 * mm)
    c.setFont("Helvetica", 8)
    c.setFillColor(colors.HexColor("#64748B"))
    c.drawString(20 * mm, 18 * mm, "Authoritative system-generated receipt. EducationOS (educationosbd.com).")
    c.drawRightString(width - 20 * mm, 18 * mm, f"Verify Digest: {verification_hash}")

    c.showPage()
    c.save()
    pdf_bytes = buf.getvalue()
    if not pdf_bytes.startswith(b"%PDF-"):
        raise RuntimeError("Generated PDF failed %PDF- magic-byte check.")
    return pdf_bytes


def _has_uploaded_assets_table(db: Session) -> bool:
    try:
        bind = db.get_bind()
        if not bind:
            return False
        return "uploaded_assets" in sa_inspect(bind).get_table_names()
    except Exception:
        return False


def _find_or_store_invoice_asset(
    db: Session,
    tenant_id: str,
    pdf_bytes: bytes,
    filename: str,
    metadata: Dict[str, Any],
) -> Optional[Dict[str, Any]]:
    """
    Idempotently records generated invoice PDF metadata in UploadedAsset when the
    table is available, reusing existing assets for the same immutable invoice_number.
    """
    checksum = hashlib.sha256(pdf_bytes).hexdigest()
    base_meta = dict(metadata)
    base_meta["sha256_checksum"] = checksum
    base_meta["file_name"] = filename
    base_meta["file_size_bytes"] = len(pdf_bytes)

    if not _has_uploaded_assets_table(db):
        return base_meta

    inv_number = str(metadata.get("invoice_number") or "")
    try:
        existing_assets = (
            db.query(UploadedAsset)
            .filter(
                UploadedAsset.tenant_id == str(tenant_id),
                UploadedAsset.category == "receipts",
                UploadedAsset.file_type == "pdf",
            )
            .order_by(UploadedAsset.created_at.desc())
            .limit(25)
            .all()
        )
        for asset in existing_assets:
            meta = asset.metadata_payload or {}
            if meta.get("invoice_number") == inv_number and meta.get("transaction_reference") == metadata.get("transaction_reference"):
                base_meta["asset_id"] = str(asset.id)
                base_meta["storage_key"] = asset.storage_key
                return base_meta

        stored = StorageService.upload_file(
            db=db,
            tenant_id=str(tenant_id),
            category="receipts",
            file_name=filename,
            file_bytes=pdf_bytes,
            is_public=False,
            uploaded_by_user_id="system_email_invoice",
            custom_metadata=base_meta,
        )
        base_meta["asset_id"] = str(stored.id)
        base_meta["storage_key"] = stored.storage_key
        return base_meta
    except Exception as exc:
        logger.warning("Could not persist invoice PDF metadata to uploaded_assets: %s", type(exc).__name__)
        return base_meta


class InvoicePDFService:
    """
    Generates and stores verified PDF invoices/receipts exclusively from confirmed
    database payment records.
    """

    @classmethod
    def generate_for_billing_invoice(
        cls,
        db: Session,
        tenant_id: str,
        invoice_id: uuid.UUID,
        payment_reference: Optional[str] = None,
    ) -> Tuple[bytes, str, Dict[str, Any]]:
        tid = str(tenant_id)
        invoice = (
            db.query(BillingInvoice)
            .filter(BillingInvoice.id == invoice_id, BillingInvoice.tenant_id == tid)
            .first()
        )
        if not invoice:
            raise InvoiceRecordNotFoundError("SaaS billing invoice not found.")

        if (invoice.status or "").upper() != "PAID":
            raise UnconfirmedPaymentError(
                f"Cannot generate paid invoice PDF for status '{invoice.status}'. Payment confirmation required."
            )

        payment_q = db.query(SubscriptionPayment).filter(
            SubscriptionPayment.tenant_id == tid,
            SubscriptionPayment.status == "PAID",
        )
        if payment_reference:
            payment_q = payment_q.filter(SubscriptionPayment.payment_reference == payment_reference)
        payment = payment_q.order_by(SubscriptionPayment.paid_at.desc()).first()
        if not payment:
            raise UnconfirmedPaymentError("No confirmed PAID subscription payment record matched this invoice.")

        trx_ref = payment.transaction_id or payment.payment_reference
        inst_name = "School Institution"
        try:
            inst = get_institution_profile(db, tid)
            inst_name = inst.name
        except Exception:
            pass

        items = [
            {
                "description": li.description,
                "quantity": li.quantity,
                "unit_price": li.unit_price,
                "total_price": li.total_price,
            }
            for li in (invoice.line_items or [])
        ] or [
            {
                "description": f"EducationOS Subscription ({invoice.billing_cycle})",
                "quantity": 1,
                "unit_price": invoice.amount,
                "total_price": invoice.amount,
            }
        ]

        pdf_bytes = _render_invoice_pdf_bytes(
            issuer_name="EducationOS",
            issuer_subline="AI-Powered Intelligent Education Ecosystem • educationosbd.com",
            title="OFFICIAL SUBSCRIPTION INVOICE",
            invoice_number=invoice.invoice_number,
            transaction_reference=trx_ref,
            payment_status="PAID",
            issued_at_str=_format_dhaka_time(invoice.paid_at or payment.paid_at),
            bill_to_label=f"{inst_name} (Tenant ID: {tid[:8]}...)",
            line_items=items,
            total_amount=Decimal(str(invoice.amount)),
            currency=invoice.currency or "BDT",
            payment_method=payment.gateway or "VERIFIED",
            extra_notes=f"Service period: {_format_dhaka_time(invoice.period_start)} to {_format_dhaka_time(invoice.period_end)}",
        )
        filename = _sanitize_pdf_filename(f"EducationOS_{invoice.invoice_number}")
        meta = _find_or_store_invoice_asset(
            db=db,
            tenant_id=tid,
            pdf_bytes=pdf_bytes,
            filename=filename,
            metadata={
                "invoice_type": "saas_billing",
                "invoice_id": str(invoice.id),
                "invoice_number": invoice.invoice_number,
                "payment_id": str(payment.id),
                "payment_reference": payment.payment_reference,
                "transaction_reference": trx_ref,
                "payment_status": "PAID",
                "amount": str(invoice.amount),
                "currency": invoice.currency or "BDT",
                "generated_at": datetime.datetime.now(datetime.timezone.utc).isoformat(),
            },
        )
        return pdf_bytes, filename, meta or {}

    @classmethod
    def generate_for_fee_payment(
        cls,
        db: Session,
        tenant_id: str,
        payment_id: uuid.UUID,
    ) -> Tuple[bytes, str, Dict[str, Any]]:
        tid = str(tenant_id)
        payment = (
            db.query(FeePayment)
            .filter(FeePayment.id == payment_id, FeePayment.tenant_id == tid)
            .first()
        )
        if not payment:
            raise InvoiceRecordNotFoundError("Fee payment record not found.")

        if (payment.payment_status or "").upper() != "COMPLETED" or getattr(payment, "is_reversed", False):
            raise UnconfirmedPaymentError(
                f"Cannot issue receipt PDF for payment status '{payment.payment_status}' (reversed={getattr(payment, 'is_reversed', False)})."
            )

        linked_inv = None
        if payment.invoice_id:
            linked_inv = (
                db.query(Invoice)
                .filter(Invoice.id == payment.invoice_id, Invoice.tenant_id == tid)
                .first()
            )

        student = (
            db.query(Student)
            .filter(Student.id == payment.student_id, Student.tenant_id == tid)
            .first()
        )

        inst_name = "EducationOS Institution"
        inst_sub = "educationosbd.com"
        try:
            inst = get_institution_profile(db, tid)
            inst_name = inst.name
            parts = [p for p in (inst.address, f"Phone: {inst.phone}" if inst.phone else None) if p]
            if parts:
                inst_sub = " • ".join(parts)
        except Exception:
            pass

        inv_number = linked_inv.invoice_number if linked_inv else payment.receipt_number
        trx_ref = payment.provider_transaction_id or payment.bank_reference or payment.receipt_number
        student_label = (
            f"{student.first_name} {student.last_name} (ID: {student.admission_number})"
            if student else f"Student ({str(payment.student_id)[:8]})"
        )

        line_items: List[Dict[str, Any]] = []
        if linked_inv and getattr(linked_inv, "items", None):
            for li in linked_inv.items:
                line_items.append({
                    "description": li.description,
                    "quantity": li.quantity,
                    "unit_price": li.unit_price,
                    "total_price": li.amount,
                })
        else:
            line_items.append({
                "description": payment.notes or "Institutional Tuition & Fee Payment",
                "quantity": 1,
                "unit_price": payment.amount,
                "total_price": payment.amount,
            })

        pdf_bytes = _render_invoice_pdf_bytes(
            issuer_name=inst_name,
            issuer_subline=inst_sub,
            title="OFFICIAL FEE PAYMENT RECEIPT",
            invoice_number=inv_number,
            transaction_reference=trx_ref,
            payment_status="COMPLETED",
            issued_at_str=_format_dhaka_time(payment.reconciled_at or payment.created_at),
            bill_to_label=student_label,
            line_items=line_items,
            total_amount=Decimal(str(payment.amount)),
            currency=payment.currency or "BDT",
            payment_method=payment.payment_method or "VERIFIED",
            extra_notes=f"Receipt No: {payment.receipt_number}",
        )
        filename = _sanitize_pdf_filename(f"Receipt_{inv_number}")
        meta = _find_or_store_invoice_asset(
            db=db,
            tenant_id=tid,
            pdf_bytes=pdf_bytes,
            filename=filename,
            metadata={
                "invoice_type": "student_fee",
                "invoice_id": str(linked_inv.id) if linked_inv else None,
                "invoice_number": inv_number,
                "payment_id": str(payment.id),
                "receipt_number": payment.receipt_number,
                "transaction_reference": trx_ref,
                "payment_status": "COMPLETED",
                "amount": str(payment.amount),
                "currency": payment.currency or "BDT",
                "generated_at": datetime.datetime.now(datetime.timezone.utc).isoformat(),
            },
        )
        return pdf_bytes, filename, meta or {}

