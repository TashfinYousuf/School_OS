"""add_tenant_domains_table

Revision ID: a9b0c1d2e3f4
Revises: f8a9b0c1d2e3
Create Date: 2026-11-29 17:35:00.000000

"""
from typing import Sequence, Union
import datetime
import uuid

from alembic import op
import sqlalchemy as sa


revision: str = "a9b0c1d2e3f4"
down_revision: Union[str, Sequence[str], None] = "f8a9b0c1d2e3"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

KSIS_TENANT_ID = "1dcd99ff-0c62-4a45-a6d9-a06a6b5b3b31"


def upgrade() -> None:
    bind = op.get_bind()
    is_pg = bind.dialect.name == "postgresql"
    existing_tables = set()
    try:
        insp = sa.inspect(bind)
        if insp:
            existing_tables = set(insp.get_table_names())
    except Exception:
        pass

    if "tenant_domains" not in existing_tables:
        op.create_table(
            "tenant_domains",
            sa.Column("id", sa.UUID(), nullable=False),
            sa.Column("tenant_id", sa.UUID(), nullable=False),
            sa.Column("domain", sa.String(length=255), nullable=False),
            sa.Column("subdomain_slug", sa.String(length=100), nullable=True),
            sa.Column("domain_type", sa.String(length=32), server_default="custom_domain", nullable=False),
            sa.Column("is_primary", sa.Boolean(), server_default=sa.text("false"), nullable=False),
            sa.Column("verification_token", sa.String(length=128), nullable=True),
            sa.Column("verification_method", sa.String(length=32), server_default="DNS_TXT", nullable=False),
            sa.Column("verification_status", sa.String(length=32), server_default="pending", nullable=False),
            sa.Column("verification_expires_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("verified_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("ssl_status", sa.String(length=32), server_default="pending", nullable=False),
            sa.Column("status", sa.String(length=32), server_default="pending", nullable=False),
            sa.Column("last_checked_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("last_error", sa.String(length=500), nullable=True),
            sa.Column("created_by_user_id", sa.String(length=64), nullable=True),
            sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()") if is_pg else sa.func.now(), nullable=False),
            sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()") if is_pg else sa.func.now(), nullable=False),
            sa.ForeignKeyConstraint(["tenant_id"], ["tenants.id"], ondelete="CASCADE"),
            sa.PrimaryKeyConstraint("id"),
            sa.UniqueConstraint("domain", name="uq_tenant_domains_domain"),
        )
        op.create_index(op.f("ix_tenant_domains_tenant_id"), "tenant_domains", ["tenant_id"], unique=False)
        op.create_index(op.f("ix_tenant_domains_domain"), "tenant_domains", ["domain"], unique=True)
        op.create_index(op.f("ix_tenant_domains_subdomain_slug"), "tenant_domains", ["subdomain_slug"], unique=False)
        op.create_index("ix_tenant_domains_tenant_status", "tenant_domains", ["tenant_id", "status"], unique=False)
        if is_pg:
            op.execute(
                "CREATE UNIQUE INDEX IF NOT EXISTS uq_tenant_domains_subdomain_slug "
                "ON tenant_domains (subdomain_slug) "
                "WHERE subdomain_slug IS NOT NULL AND trim(subdomain_slug) <> '';"
            )

    if is_pg:
        op.execute("ALTER TABLE tenant_domains ENABLE ROW LEVEL SECURITY;")
        op.execute("ALTER TABLE tenant_domains FORCE ROW LEVEL SECURITY;")
        op.execute("DROP POLICY IF EXISTS tenant_domains_select_policy ON tenant_domains;")
        op.execute("DROP POLICY IF EXISTS tenant_domains_write_policy ON tenant_domains;")
        op.execute("DROP POLICY IF EXISTS tenant_domains_update_policy ON tenant_domains;")
        op.execute("DROP POLICY IF EXISTS tenant_domains_delete_policy ON tenant_domains;")
        op.execute(
            """
            CREATE POLICY tenant_domains_select_policy ON tenant_domains
            AS PERMISSIVE
            FOR SELECT
            USING (
                tenant_id::text = NULLIF(current_setting('app.current_tenant_id', true), '')
                OR (verification_status = 'verified' AND status IN ('verified', 'active'))
            );
            """
        )
        op.execute(
            """
            CREATE POLICY tenant_domains_write_policy ON tenant_domains
            AS PERMISSIVE
            FOR INSERT
            WITH CHECK (
                tenant_id::text = NULLIF(current_setting('app.current_tenant_id', true), '')
            );
            """
        )
        op.execute(
            """
            CREATE POLICY tenant_domains_update_policy ON tenant_domains
            AS PERMISSIVE
            FOR UPDATE
            USING (
                tenant_id::text = NULLIF(current_setting('app.current_tenant_id', true), '')
            )
            WITH CHECK (
                tenant_id::text = NULLIF(current_setting('app.current_tenant_id', true), '')
            );
            """
        )
        op.execute(
            """
            CREATE POLICY tenant_domains_delete_policy ON tenant_domains
            AS PERMISSIVE
            FOR DELETE
            USING (
                tenant_id::text = NULLIF(current_setting('app.current_tenant_id', true), '')
            );
            """
        )

    # Idempotent pilot platform subdomain seed if KSIS tenant exists
    if "tenants" in existing_tables:
        ksis_row = bind.execute(
            sa.text("SELECT id FROM tenants WHERE CAST(id AS TEXT) = :tid LIMIT 1"),
            {"tid": KSIS_TENANT_ID},
        ).fetchone()
        existing_ksis_domain = bind.execute(
            sa.text("SELECT id FROM tenant_domains WHERE domain = 'kids-shine.educationosbd.com' LIMIT 1")
        ).fetchone()
        if ksis_row and not existing_ksis_domain:
            bind.execute(
                sa.text(
                    "INSERT INTO tenant_domains "
                    "(id, tenant_id, domain, subdomain_slug, domain_type, is_primary, "
                    "verification_method, verification_status, verified_at, ssl_status, status) "
                    "VALUES (:id, :tid, 'kids-shine.educationosbd.com', 'kids-shine', "
                    "'platform_subdomain', true, 'PLATFORM_MANAGED', 'verified', :now, 'active', 'active')"
                ),
                {
                    "id": str(uuid.uuid4()) if not is_pg else uuid.uuid4(),
                    "tid": str(KSIS_TENANT_ID) if not is_pg else uuid.UUID(KSIS_TENANT_ID),
                    "now": datetime.datetime.now(datetime.timezone.utc),
                },
            )


def downgrade() -> None:
    bind = op.get_bind()
    is_pg = bind.dialect.name == "postgresql"
    if is_pg:
        op.execute("DROP POLICY IF EXISTS tenant_domains_delete_policy ON tenant_domains;")
        op.execute("DROP POLICY IF EXISTS tenant_domains_update_policy ON tenant_domains;")
        op.execute("DROP POLICY IF EXISTS tenant_domains_write_policy ON tenant_domains;")
        op.execute("DROP POLICY IF EXISTS tenant_domains_select_policy ON tenant_domains;")
        op.execute("DROP INDEX IF EXISTS uq_tenant_domains_subdomain_slug;")
    op.drop_index("ix_tenant_domains_tenant_status", table_name="tenant_domains")
    op.drop_index(op.f("ix_tenant_domains_subdomain_slug"), table_name="tenant_domains")
    op.drop_index(op.f("ix_tenant_domains_domain"), table_name="tenant_domains")
    op.drop_index(op.f("ix_tenant_domains_tenant_id"), table_name="tenant_domains")
    op.drop_table("tenant_domains")
