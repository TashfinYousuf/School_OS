# backend/app/models/website.py
import uuid
import datetime
from sqlalchemy import (
    Boolean,
    Column,
    Date,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    JSON,
    Numeric,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.sql import func

from app.models.base import Base, SafeUUID

JSONType = JSON().with_variant(JSONB(astext_type=Text()), "postgresql")


class WebsiteConfig(Base):
    """
    Authoritative per-tenant institutional website configuration and CMS workspace.
    Supports DRAFT -> REVIEW -> APPROVED -> PUBLISHED -> ARCHIVED lifecycle,
    scheduled publishing, and revision snapshots while remaining strictly scoped to tenant_id.
    """

    __tablename__ = "website_configs"
    __table_args__ = (
        UniqueConstraint("tenant_id", name="uq_website_configs_tenant_id"),
        UniqueConstraint("slug", name="uq_website_configs_slug"),
        Index("ix_website_configs_slug", "slug"),
        Index("ix_website_configs_tenant_status", "tenant_id", "workflow_status"),
    )

    id = Column(SafeUUID(), primary_key=True, default=uuid.uuid4)
    tenant_id = Column(String(64), nullable=False, index=True)
    slug = Column(String(80), nullable=False)

    is_published = Column(Boolean, nullable=False, default=False)
    # DRAFT | REVIEW | APPROVED | PUBLISHED | ARCHIVED
    workflow_status = Column(String(32), nullable=False, default="DRAFT")
    revision_number = Column(Integer, nullable=False, default=1)
    scheduled_publish_at = Column(DateTime(timezone=True), nullable=True)

    # Structured CMS JSON sections (draft working copy)
    theme_config = Column(JSONType, nullable=False, default=dict)
    brand_identity = Column(JSONType, nullable=False, default=dict)
    home_sections = Column(JSONType, nullable=False, default=dict)
    about_sections = Column(JSONType, nullable=False, default=dict)
    academics_sections = Column(JSONType, nullable=False, default=dict)
    admission_sections = Column(JSONType, nullable=False, default=dict)
    seo_settings = Column(JSONType, nullable=False, default=dict)

    # Authoritative live public snapshot (updated only on explicit publish/rollback)
    published_snapshot = Column(JSONType, nullable=True)

    updated_by_user_id = Column(String(64), nullable=True)
    approved_by_user_id = Column(String(64), nullable=True)
    published_by_user_id = Column(String(64), nullable=True)
    published_at = Column(DateTime(timezone=True), nullable=True)
    created_at = Column(
        DateTime(timezone=True),
        default=lambda: datetime.datetime.now(datetime.timezone.utc),
        server_default=func.now(),
        nullable=False,
    )
    updated_at = Column(
        DateTime(timezone=True),
        default=lambda: datetime.datetime.now(datetime.timezone.utc),
        onupdate=lambda: datetime.datetime.now(datetime.timezone.utc),
        server_default=func.now(),
        nullable=False,
    )


class WebsiteContentRevision(Base):
    """
    Immutable revision ledger for institutional website CMS content.
    Enables full author/publisher tracking and 1-click content rollback.
    """

    __tablename__ = "website_content_revisions"
    __table_args__ = (
        Index("ix_website_revisions_tenant_cfg", "tenant_id", "website_config_id"),
    )

    id = Column(SafeUUID(), primary_key=True, default=uuid.uuid4)
    tenant_id = Column(String(64), nullable=False, index=True)
    website_config_id = Column(
        SafeUUID(),
        ForeignKey("website_configs.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    revision_number = Column(Integer, nullable=False)
    workflow_status = Column(String(32), nullable=False, default="DRAFT")
    change_summary = Column(String(255), nullable=True)
    snapshot = Column(JSONType, nullable=False, default=dict)

    author_user_id = Column(String(64), nullable=True)
    publisher_user_id = Column(String(64), nullable=True)
    created_at = Column(
        DateTime(timezone=True),
        default=lambda: datetime.datetime.now(datetime.timezone.utc),
        server_default=func.now(),
        nullable=False,
    )


class WebsiteGalleryAlbum(Base):
    """
    Categorized institutional photo & video albums with explicit minor-privacy clearance.
    """

    __tablename__ = "website_gallery_albums"
    __table_args__ = (
        Index("ix_gallery_albums_tenant_pub", "tenant_id", "is_public", "sort_order"),
    )

    id = Column(SafeUUID(), primary_key=True, default=uuid.uuid4)
    tenant_id = Column(String(64), nullable=False, index=True)

    title = Column(String(200), nullable=False)
    title_bn = Column(String(200), nullable=True)
    # CLASSROOM | CAMPUS | SCHOOL_EVENTS | CULTURAL_ACTIVITIES | ACADEMIC_ACTIVITIES | CELEBRATIONS | VIDEO_GALLERY
    category = Column(String(50), nullable=False, default="CAMPUS", index=True)
    description = Column(Text, nullable=True)
    description_bn = Column(Text, nullable=True)
    cover_image_url = Column(String(500), nullable=True)

    sort_order = Column(Integer, nullable=False, default=0)
    is_featured = Column(Boolean, nullable=False, default=False)
    # DRAFT | REVIEW | APPROVED | PUBLISHED | ARCHIVED
    workflow_status = Column(String(32), nullable=False, default="DRAFT")
    is_public = Column(Boolean, nullable=False, default=False)
    # Minor-privacy guardrail: admin must confirm student photo consent before public visibility
    student_privacy_cleared = Column(Boolean, nullable=False, default=False)

    created_by_user_id = Column(String(64), nullable=True)
    published_at = Column(DateTime(timezone=True), nullable=True)
    created_at = Column(
        DateTime(timezone=True),
        default=lambda: datetime.datetime.now(datetime.timezone.utc),
        server_default=func.now(),
        nullable=False,
    )
    updated_at = Column(
        DateTime(timezone=True),
        default=lambda: datetime.datetime.now(datetime.timezone.utc),
        onupdate=lambda: datetime.datetime.now(datetime.timezone.utc),
        server_default=func.now(),
        nullable=False,
    )


class WebsiteGalleryItem(Base):
    """
    Individual photograph or video link within a WebsiteGalleryAlbum.
    """

    __tablename__ = "website_gallery_items"
    __table_args__ = (
        Index("ix_gallery_items_album_sort", "album_id", "sort_order"),
    )

    id = Column(SafeUUID(), primary_key=True, default=uuid.uuid4)
    tenant_id = Column(String(64), nullable=False, index=True)
    album_id = Column(
        SafeUUID(),
        ForeignKey("website_gallery_albums.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    asset_id = Column(
        SafeUUID(),
        ForeignKey("uploaded_assets.id", ondelete="SET NULL"),
        nullable=True,
    )
    media_type = Column(String(16), nullable=False, default="IMAGE")  # IMAGE | VIDEO
    media_url = Column(String(500), nullable=False)
    thumbnail_url = Column(String(500), nullable=True)
    caption = Column(String(300), nullable=True)
    caption_bn = Column(String(300), nullable=True)
    alt_text = Column(String(300), nullable=True)
    sort_order = Column(Integer, nullable=False, default=0)
    is_featured = Column(Boolean, nullable=False, default=False)
    student_privacy_cleared = Column(Boolean, nullable=False, default=False)
    created_at = Column(
        DateTime(timezone=True),
        default=lambda: datetime.datetime.now(datetime.timezone.utc),
        server_default=func.now(),
        nullable=False,
    )


class AdmissionLead(Base):
    """
    Prospective parent/guardian admission inquiry CRM entity.
    Strictly separated from formal AdmissionApplication records: an inquiry is NEVER an admission.
    NEVER exposed via public read endpoints.
    Lifecycle: NEW -> CONTACTED -> INTERESTED -> APPLICATION_STARTED -> DOCUMENTS_PENDING -> ADMITTED | CLOSED
    """

    __tablename__ = "admission_leads"
    __table_args__ = (
        UniqueConstraint("tenant_id", "lead_reference", name="uq_admission_leads_ref"),
        Index("ix_admission_leads_tenant_status", "tenant_id", "status"),
        Index("ix_admission_leads_dedupe", "tenant_id", "dedupe_fingerprint"),
    )

    id = Column(SafeUUID(), primary_key=True, default=uuid.uuid4)
    tenant_id = Column(String(64), nullable=False, index=True)
    lead_reference = Column(String(64), nullable=False, index=True)

    guardian_name = Column(String(150), nullable=False)
    contact_number = Column(String(32), nullable=False, index=True)
    whatsapp_number = Column(String(32), nullable=True)
    student_name = Column(String(150), nullable=False)
    intended_class = Column(String(50), nullable=False, index=True)
    previous_school = Column(String(150), nullable=True)
    inquiry_message = Column(Text, nullable=True)
    consent_to_contact = Column(Boolean, nullable=False, default=False)

    # NEW | CONTACTED | INTERESTED | APPLICATION_STARTED | DOCUMENTS_PENDING | ADMITTED | CLOSED
    status = Column(String(32), nullable=False, default="NEW", index=True)
    source = Column(String(32), nullable=False, default="PUBLIC_WEBSITE")
    assigned_to_user_id = Column(String(64), nullable=True)
    follow_up_notes = Column(Text, nullable=True)
    follow_up_date = Column(Date, nullable=True)
    linked_application_id = Column(
        SafeUUID(),
        ForeignKey("admission_applications.id", ondelete="SET NULL"),
        nullable=True,
    )

    dedupe_fingerprint = Column(String(64), nullable=False)
    submitted_ip_hash = Column(String(64), nullable=True)
    created_at = Column(
        DateTime(timezone=True),
        default=lambda: datetime.datetime.now(datetime.timezone.utc),
        server_default=func.now(),
        nullable=False,
    )
    updated_at = Column(
        DateTime(timezone=True),
        default=lambda: datetime.datetime.now(datetime.timezone.utc),
        onupdate=lambda: datetime.datetime.now(datetime.timezone.utc),
        server_default=func.now(),
        nullable=False,
    )


class WebsiteSyncEvent(Base):
    """
    Transactional Outbox for authoritative Education OS -> Public Website synchronization
    and cache invalidation.
    """

    __tablename__ = "website_sync_events"
    __table_args__ = (
        Index("ix_website_sync_tenant_status", "tenant_id", "status"),
    )

    id = Column(SafeUUID(), primary_key=True, default=uuid.uuid4)
    tenant_id = Column(String(64), nullable=False, index=True)
    # WEBSITE_PUBLISHED | WEBSITE_ROLLED_BACK | NOTICE_UPDATED | GALLERY_UPDATED | PROFILE_UPDATED | TEACHER_UPDATED
    event_type = Column(String(64), nullable=False, index=True)
    entity_type = Column(String(64), nullable=False)
    entity_id = Column(String(64), nullable=False)
    payload = Column(JSONType, nullable=False, default=dict)

    # PENDING | PROCESSED | FAILED | DEAD_LETTER
    status = Column(String(32), nullable=False, default="PENDING", index=True)
    retry_count = Column(Integer, nullable=False, default=0)
    max_retries = Column(Integer, nullable=False, default=3)
    next_retry_at = Column(DateTime(timezone=True), nullable=True)
    last_error = Column(Text, nullable=True)
    processed_at = Column(DateTime(timezone=True), nullable=True)
    created_at = Column(
        DateTime(timezone=True),
        default=lambda: datetime.datetime.now(datetime.timezone.utc),
        server_default=func.now(),
        nullable=False,
    )


class WebsiteFeeStructure(Base):
    """
    Normalized class-wise fee schedule published on the institutional website.
    Strictly separated from private student invoices/payments.
    """

    __tablename__ = "website_fee_structures"
    __table_args__ = (
        Index("ix_website_fees_tenant_pub_sort", "tenant_id", "is_public", "sort_order"),
    )

    id = Column(SafeUUID(), primary_key=True, default=uuid.uuid4)
    tenant_id = Column(String(64), nullable=False, index=True)
    academic_year = Column(String(32), nullable=False, default="2026-27")
    class_name = Column(String(80), nullable=False)
    class_name_bn = Column(String(120), nullable=True)

    admission_fee = Column(Numeric(12, 2), nullable=False, default=0)
    tuition_fee_monthly = Column(Numeric(12, 2), nullable=False, default=0)
    session_fee = Column(Numeric(12, 2), nullable=True)
    exam_fee = Column(Numeric(12, 2), nullable=True)

    waiver_summary = Column(String(255), nullable=True)
    waiver_summary_bn = Column(String(255), nullable=True)
    notes = Column(Text, nullable=True)
    notes_bn = Column(Text, nullable=True)
    sort_order = Column(Integer, nullable=False, default=0)
    is_public = Column(Boolean, nullable=False, default=True)

    created_at = Column(
        DateTime(timezone=True),
        default=lambda: datetime.datetime.now(datetime.timezone.utc),
        server_default=func.now(),
        nullable=False,
    )
    updated_at = Column(
        DateTime(timezone=True),
        default=lambda: datetime.datetime.now(datetime.timezone.utc),
        onupdate=lambda: datetime.datetime.now(datetime.timezone.utc),
        server_default=func.now(),
        nullable=False,
    )


class SchoolEvent(Base):
    """
    Institutional calendar events, celebrations, sports days, and academic milestones.
    """

    __tablename__ = "school_events"
    __table_args__ = (
        Index("ix_school_events_tenant_pub_date", "tenant_id", "is_public", "event_date"),
    )

    id = Column(SafeUUID(), primary_key=True, default=uuid.uuid4)
    tenant_id = Column(String(64), nullable=False, index=True)
    title = Column(String(200), nullable=False)
    title_bn = Column(String(200), nullable=True)
    # ACADEMIC | CULTURAL | SPORTS | HOLIDAY | ADMISSION | CELEBRATION
    category = Column(String(50), nullable=False, default="ACADEMIC", index=True)
    event_date = Column(Date, nullable=True, index=True)
    end_date = Column(Date, nullable=True)
    time_label = Column(String(100), nullable=True)
    venue = Column(String(200), nullable=True)
    venue_bn = Column(String(200), nullable=True)
    description = Column(Text, nullable=True)
    description_bn = Column(Text, nullable=True)
    cover_image_url = Column(String(500), nullable=True)
    is_featured = Column(Boolean, nullable=False, default=False)
    is_public = Column(Boolean, nullable=False, default=True)

    created_at = Column(
        DateTime(timezone=True),
        default=lambda: datetime.datetime.now(datetime.timezone.utc),
        server_default=func.now(),
        nullable=False,
    )
    updated_at = Column(
        DateTime(timezone=True),
        default=lambda: datetime.datetime.now(datetime.timezone.utc),
        onupdate=lambda: datetime.datetime.now(datetime.timezone.utc),
        server_default=func.now(),
        nullable=False,
    )


class MarksDistribution(Base):
    """
    Normalized class & subject-wise marks distribution and pass criteria for public academic reference.
    """

    __tablename__ = "marks_distributions"
    __table_args__ = (
        Index("ix_marks_dist_tenant_cls_sort", "tenant_id", "class_name", "sort_order"),
    )

    id = Column(SafeUUID(), primary_key=True, default=uuid.uuid4)
    tenant_id = Column(String(64), nullable=False, index=True)
    class_name = Column(String(80), nullable=False, index=True)
    subject_name = Column(String(120), nullable=False)
    subject_name_bn = Column(String(120), nullable=True)
    written_marks = Column(Integer, nullable=False, default=70)
    mcq_or_oral_marks = Column(Integer, nullable=False, default=20)
    practical_or_ca_marks = Column(Integer, nullable=False, default=10)
    total_marks = Column(Integer, nullable=False, default=100)
    pass_marks = Column(Integer, nullable=False, default=33)
    grading_notes = Column(String(255), nullable=True)
    sort_order = Column(Integer, nullable=False, default=0)
    is_public = Column(Boolean, nullable=False, default=True)

    created_at = Column(
        DateTime(timezone=True),
        default=lambda: datetime.datetime.now(datetime.timezone.utc),
        server_default=func.now(),
        nullable=False,
    )
    updated_at = Column(
        DateTime(timezone=True),
        default=lambda: datetime.datetime.now(datetime.timezone.utc),
        onupdate=lambda: datetime.datetime.now(datetime.timezone.utc),
        server_default=func.now(),
        nullable=False,
    )


class WebsiteExamSchedule(Base):
    """
    Public examination timetable managed through Website CMS / Examination Schedule editor.
    """

    __tablename__ = "website_exam_schedules"
    __table_args__ = (
        Index("ix_website_exam_sched_tenant_pub_date", "tenant_id", "is_public", "exam_date"),
    )

    id = Column(SafeUUID(), primary_key=True, default=uuid.uuid4)
    tenant_id = Column(String(64), nullable=False, index=True)
    exam_name = Column(String(150), nullable=False)
    exam_name_bn = Column(String(150), nullable=True)
    term = Column(String(64), nullable=True)
    academic_year = Column(String(32), nullable=False, default="2026-27")
    class_name = Column(String(80), nullable=False, index=True)
    subject_name = Column(String(120), nullable=False)
    subject_name_bn = Column(String(120), nullable=True)
    exam_date = Column(Date, nullable=True, index=True)
    start_time = Column(String(32), nullable=True)
    end_time = Column(String(32), nullable=True)
    room_number = Column(String(64), nullable=True)
    syllabus_note = Column(Text, nullable=True)
    is_public = Column(Boolean, nullable=False, default=True)

    created_at = Column(
        DateTime(timezone=True),
        default=lambda: datetime.datetime.now(datetime.timezone.utc),
        server_default=func.now(),
        nullable=False,
    )
    updated_at = Column(
        DateTime(timezone=True),
        default=lambda: datetime.datetime.now(datetime.timezone.utc),
        onupdate=lambda: datetime.datetime.now(datetime.timezone.utc),
        server_default=func.now(),
        nullable=False,
    )


class WebsiteLeadershipMember(Base):
    """
    Public institutional leadership, Principal message, governing body, and administration directory.
    """

    __tablename__ = "website_leadership_members"
    __table_args__ = (
        Index("ix_website_leadership_tenant_pub_sort", "tenant_id", "is_public", "sort_order"),
    )

    id = Column(SafeUUID(), primary_key=True, default=uuid.uuid4)
    tenant_id = Column(String(64), nullable=False, index=True)
    full_name = Column(String(150), nullable=False)
    full_name_bn = Column(String(150), nullable=True)
    role_title = Column(String(120), nullable=False)
    role_title_bn = Column(String(120), nullable=True)
    # PRINCIPAL | VICE_PRINCIPAL | GOVERNING_BODY | ADMINISTRATION
    category = Column(String(40), nullable=False, default="ADMINISTRATION", index=True)
    qualification = Column(String(200), nullable=True)
    photo_url = Column(String(500), nullable=True)
    message = Column(Text, nullable=True)
    message_bn = Column(Text, nullable=True)
    email_public = Column(String(150), nullable=True)
    sort_order = Column(Integer, nullable=False, default=0)
    is_featured_principal = Column(Boolean, nullable=False, default=False)
    is_public = Column(Boolean, nullable=False, default=True)

    created_at = Column(
        DateTime(timezone=True),
        default=lambda: datetime.datetime.now(datetime.timezone.utc),
        server_default=func.now(),
        nullable=False,
    )
    updated_at = Column(
        DateTime(timezone=True),
        default=lambda: datetime.datetime.now(datetime.timezone.utc),
        onupdate=lambda: datetime.datetime.now(datetime.timezone.utc),
        server_default=func.now(),
        nullable=False,
    )
