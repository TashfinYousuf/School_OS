# backend/app/models/domain.py
import uuid
from sqlalchemy import (
    Boolean,
    Column,
    DateTime,
    ForeignKey,
    Index,
    String,
    UniqueConstraint,
    text,
)
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.sql import func

from app.models.base import Base


class TenantDomain(Base):
    """
    Canonical domain and platform-subdomain mapping for multi-tenant schools.

    Strict separation invariant:
    - Hostname resolution provides public school branding, portal configuration, and
      canonical redirects ONLY.
    - Hostname / Host headers MUST NEVER bypass JWT authentication or authorize
      authenticated tenant data access.
    """

    __tablename__ = "tenant_domains"
    __table_args__ = (
        UniqueConstraint("domain", name="uq_tenant_domains_domain"),
        Index(
            "uq_tenant_domains_subdomain_slug",
            "subdomain_slug",
            unique=True,
            postgresql_where=text("subdomain_slug IS NOT NULL AND trim(subdomain_slug) <> ''"),
        ),
        Index("ix_tenant_domains_tenant_status", "tenant_id", "status"),
        {"extend_existing": True},
    )

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    tenant_id = Column(
        UUID(as_uuid=True),
        ForeignKey("tenants.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    domain = Column(String(255), nullable=False, unique=True, index=True)
    subdomain_slug = Column(String(100), nullable=True, index=True)
    # "platform_subdomain" | "custom_domain"
    domain_type = Column(String(32), nullable=False, default="custom_domain")
    is_primary = Column(Boolean, nullable=False, default=False)

    verification_token = Column(String(128), nullable=True)
    # "DNS_TXT" | "CNAME" | "PLATFORM_MANAGED"
    verification_method = Column(String(32), nullable=False, default="DNS_TXT")
    # "pending" | "verified" | "failed" | "expired"
    verification_status = Column(String(32), nullable=False, default="pending")
    verification_expires_at = Column(DateTime(timezone=True), nullable=True)
    verified_at = Column(DateTime(timezone=True), nullable=True)

    # "pending" | "provisioning" | "active" | "failed"
    ssl_status = Column(String(32), nullable=False, default="pending")
    # "pending" | "verified" | "active" | "suspended" | "failed"
    status = Column(String(32), nullable=False, default="pending")

    last_checked_at = Column(DateTime(timezone=True), nullable=True)
    last_error = Column(String(500), nullable=True)
    created_by_user_id = Column(String(64), nullable=True)

    created_at = Column(DateTime(timezone=True), nullable=False, server_default=func.now())
    updated_at = Column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
        onupdate=func.now(),
    )

