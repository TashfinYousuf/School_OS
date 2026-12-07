"""institutional_website_cms_and_leads

Revision ID: b1c2d3e4f5a6
Revises: a9b0c1d2e3f4
Create Date: 2026-12-05 01:22:00.000000

"""
from typing import Sequence, Union

from alembic import context, op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision: str = "b1c2d3e4f5a6"
down_revision: Union[str, Sequence[str], None] = "a9b0c1d2e3f4"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def _json_type(is_pg: bool):
    return postgresql.JSONB(astext_type=sa.Text()) if is_pg else sa.JSON()


def _now_default(is_pg: bool):
    return sa.text("now()") if is_pg else sa.func.now()


def upgrade() -> None:
    bind = op.get_bind()
    is_pg = bind.dialect.name == "postgresql"
    offline = context.is_offline_mode()
    existing_tables: set[str] = set()
    insp = None
    if not offline:
        insp = sa.inspect(bind)
        existing_tables = set(insp.get_table_names())

    # 1. Additive columns on notices (unified internal + public website notice board)
    if offline or "notices" in existing_tables:
        notice_cols = set() if offline or insp is None else {c["name"] for c in insp.get_columns("notices")}
        with op.batch_alter_table("notices") as batch_op:
            if "category" not in notice_cols:
                batch_op.add_column(
                    sa.Column("category", sa.String(length=50), nullable=False, server_default="GENERAL")
                )
            if "is_public" not in notice_cols:
                batch_op.add_column(
                    sa.Column("is_public", sa.Boolean(), nullable=False, server_default=sa.text("false"))
                )
            if "is_pinned" not in notice_cols:
                batch_op.add_column(
                    sa.Column("is_pinned", sa.Boolean(), nullable=False, server_default=sa.text("false"))
                )
            if "attachment_url" not in notice_cols:
                batch_op.add_column(sa.Column("attachment_url", sa.String(length=500), nullable=True))
            if "scheduled_publish_at" not in notice_cols:
                batch_op.add_column(sa.Column("scheduled_publish_at", sa.DateTime(timezone=True), nullable=True))
            if "workflow_status" not in notice_cols:
                batch_op.add_column(
                    sa.Column("workflow_status", sa.String(length=32), nullable=False, server_default="PUBLISHED")
                )
            if "reviewed_by_user_id" not in notice_cols:
                batch_op.add_column(sa.Column("reviewed_by_user_id", sa.String(length=64), nullable=True))
            if "reviewed_at" not in notice_cols:
                batch_op.add_column(sa.Column("reviewed_at", sa.DateTime(timezone=True), nullable=True))

    # 2. Additive public directory columns on teachers (explicit admin opt-in)
    if offline or "teachers" in existing_tables:
        teacher_cols = set() if offline or insp is None else {c["name"] for c in insp.get_columns("teachers")}
        with op.batch_alter_table("teachers") as batch_op:
            if "is_public_directory" not in teacher_cols:
                batch_op.add_column(
                    sa.Column("is_public_directory", sa.Boolean(), nullable=False, server_default=sa.text("false"))
                )
            if "public_display_order" not in teacher_cols:
                batch_op.add_column(
                    sa.Column("public_display_order", sa.Integer(), nullable=False, server_default="0")
                )
            if "public_photo_url" not in teacher_cols:
                batch_op.add_column(sa.Column("public_photo_url", sa.String(length=500), nullable=True))
            if "public_bio" not in teacher_cols:
                batch_op.add_column(sa.Column("public_bio", sa.Text(), nullable=True))

    # 3. website_configs
    if "website_configs" not in existing_tables:
        op.create_table(
            "website_configs",
            sa.Column("id", sa.UUID(), nullable=False),
            sa.Column("tenant_id", sa.String(length=64), nullable=False),
            sa.Column("slug", sa.String(length=80), nullable=False),
            sa.Column("is_published", sa.Boolean(), nullable=False, server_default=sa.text("false")),
            sa.Column("workflow_status", sa.String(length=32), nullable=False, server_default="DRAFT"),
            sa.Column("revision_number", sa.Integer(), nullable=False, server_default="1"),
            sa.Column("scheduled_publish_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("theme_config", _json_type(is_pg), nullable=False, server_default=sa.text("'{}'")),
            sa.Column("brand_identity", _json_type(is_pg), nullable=False, server_default=sa.text("'{}'")),
            sa.Column("home_sections", _json_type(is_pg), nullable=False, server_default=sa.text("'{}'")),
            sa.Column("about_sections", _json_type(is_pg), nullable=False, server_default=sa.text("'{}'")),
            sa.Column("academics_sections", _json_type(is_pg), nullable=False, server_default=sa.text("'{}'")),
            sa.Column("admission_sections", _json_type(is_pg), nullable=False, server_default=sa.text("'{}'")),
            sa.Column("seo_settings", _json_type(is_pg), nullable=False, server_default=sa.text("'{}'")),
            sa.Column("published_snapshot", _json_type(is_pg), nullable=True),
            sa.Column("updated_by_user_id", sa.String(length=64), nullable=True),
            sa.Column("approved_by_user_id", sa.String(length=64), nullable=True),
            sa.Column("published_by_user_id", sa.String(length=64), nullable=True),
            sa.Column("published_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("created_at", sa.DateTime(timezone=True), server_default=_now_default(is_pg), nullable=False),
            sa.Column("updated_at", sa.DateTime(timezone=True), server_default=_now_default(is_pg), nullable=False),
            sa.PrimaryKeyConstraint("id"),
            sa.UniqueConstraint("tenant_id", name="uq_website_configs_tenant_id"),
            sa.UniqueConstraint("slug", name="uq_website_configs_slug"),
        )
        op.create_index("ix_website_configs_tenant_id", "website_configs", ["tenant_id"], unique=False)
        op.create_index("ix_website_configs_slug", "website_configs", ["slug"], unique=False)
        op.create_index("ix_website_configs_tenant_status", "website_configs", ["tenant_id", "workflow_status"], unique=False)

    # 4. website_content_revisions
    if "website_content_revisions" not in existing_tables:
        op.create_table(
            "website_content_revisions",
            sa.Column("id", sa.UUID(), nullable=False),
            sa.Column("tenant_id", sa.String(length=64), nullable=False),
            sa.Column("website_config_id", sa.UUID(), nullable=False),
            sa.Column("revision_number", sa.Integer(), nullable=False),
            sa.Column("workflow_status", sa.String(length=32), nullable=False, server_default="DRAFT"),
            sa.Column("change_summary", sa.String(length=255), nullable=True),
            sa.Column("snapshot", _json_type(is_pg), nullable=False, server_default=sa.text("'{}'")),
            sa.Column("author_user_id", sa.String(length=64), nullable=True),
            sa.Column("publisher_user_id", sa.String(length=64), nullable=True),
            sa.Column("created_at", sa.DateTime(timezone=True), server_default=_now_default(is_pg), nullable=False),
            sa.ForeignKeyConstraint(["website_config_id"], ["website_configs.id"], ondelete="CASCADE"),
            sa.PrimaryKeyConstraint("id"),
        )
        op.create_index("ix_website_content_revisions_tenant_id", "website_content_revisions", ["tenant_id"], unique=False)
        op.create_index("ix_website_content_revisions_website_config_id", "website_content_revisions", ["website_config_id"], unique=False)
        op.create_index("ix_website_revisions_tenant_cfg", "website_content_revisions", ["tenant_id", "website_config_id"], unique=False)

    # 5. website_gallery_albums
    if "website_gallery_albums" not in existing_tables:
        op.create_table(
            "website_gallery_albums",
            sa.Column("id", sa.UUID(), nullable=False),
            sa.Column("tenant_id", sa.String(length=64), nullable=False),
            sa.Column("title", sa.String(length=200), nullable=False),
            sa.Column("title_bn", sa.String(length=200), nullable=True),
            sa.Column("category", sa.String(length=50), nullable=False, server_default="CAMPUS"),
            sa.Column("description", sa.Text(), nullable=True),
            sa.Column("description_bn", sa.Text(), nullable=True),
            sa.Column("cover_image_url", sa.String(length=500), nullable=True),
            sa.Column("sort_order", sa.Integer(), nullable=False, server_default="0"),
            sa.Column("is_featured", sa.Boolean(), nullable=False, server_default=sa.text("false")),
            sa.Column("workflow_status", sa.String(length=32), nullable=False, server_default="DRAFT"),
            sa.Column("is_public", sa.Boolean(), nullable=False, server_default=sa.text("false")),
            sa.Column("student_privacy_cleared", sa.Boolean(), nullable=False, server_default=sa.text("false")),
            sa.Column("created_by_user_id", sa.String(length=64), nullable=True),
            sa.Column("published_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("created_at", sa.DateTime(timezone=True), server_default=_now_default(is_pg), nullable=False),
            sa.Column("updated_at", sa.DateTime(timezone=True), server_default=_now_default(is_pg), nullable=False),
            sa.PrimaryKeyConstraint("id"),
        )
        op.create_index("ix_website_gallery_albums_tenant_id", "website_gallery_albums", ["tenant_id"], unique=False)
        op.create_index("ix_website_gallery_albums_category", "website_gallery_albums", ["category"], unique=False)
        op.create_index("ix_gallery_albums_tenant_pub", "website_gallery_albums", ["tenant_id", "is_public", "sort_order"], unique=False)

    # 6. website_gallery_items
    if "website_gallery_items" not in existing_tables:
        op.create_table(
            "website_gallery_items",
            sa.Column("id", sa.UUID(), nullable=False),
            sa.Column("tenant_id", sa.String(length=64), nullable=False),
            sa.Column("album_id", sa.UUID(), nullable=False),
            sa.Column("asset_id", sa.UUID(), nullable=True),
            sa.Column("media_type", sa.String(length=16), nullable=False, server_default="IMAGE"),
            sa.Column("media_url", sa.String(length=500), nullable=False),
            sa.Column("thumbnail_url", sa.String(length=500), nullable=True),
            sa.Column("caption", sa.String(length=300), nullable=True),
            sa.Column("caption_bn", sa.String(length=300), nullable=True),
            sa.Column("alt_text", sa.String(length=300), nullable=True),
            sa.Column("sort_order", sa.Integer(), nullable=False, server_default="0"),
            sa.Column("is_featured", sa.Boolean(), nullable=False, server_default=sa.text("false")),
            sa.Column("student_privacy_cleared", sa.Boolean(), nullable=False, server_default=sa.text("false")),
            sa.Column("created_at", sa.DateTime(timezone=True), server_default=_now_default(is_pg), nullable=False),
            sa.ForeignKeyConstraint(["album_id"], ["website_gallery_albums.id"], ondelete="CASCADE"),
            sa.ForeignKeyConstraint(["asset_id"], ["uploaded_assets.id"], ondelete="SET NULL"),
            sa.PrimaryKeyConstraint("id"),
        )
        op.create_index("ix_website_gallery_items_tenant_id", "website_gallery_items", ["tenant_id"], unique=False)
        op.create_index("ix_website_gallery_items_album_id", "website_gallery_items", ["album_id"], unique=False)
        op.create_index("ix_gallery_items_album_sort", "website_gallery_items", ["album_id", "sort_order"], unique=False)

    # 7. admission_leads (strictly separated CRM inquiry table)
    if "admission_leads" not in existing_tables:
        op.create_table(
            "admission_leads",
            sa.Column("id", sa.UUID(), nullable=False),
            sa.Column("tenant_id", sa.String(length=64), nullable=False),
            sa.Column("lead_reference", sa.String(length=64), nullable=False),
            sa.Column("guardian_name", sa.String(length=150), nullable=False),
            sa.Column("contact_number", sa.String(length=32), nullable=False),
            sa.Column("whatsapp_number", sa.String(length=32), nullable=True),
            sa.Column("student_name", sa.String(length=150), nullable=False),
            sa.Column("intended_class", sa.String(length=50), nullable=False),
            sa.Column("previous_school", sa.String(length=150), nullable=True),
            sa.Column("inquiry_message", sa.Text(), nullable=True),
            sa.Column("consent_to_contact", sa.Boolean(), nullable=False, server_default=sa.text("false")),
            sa.Column("status", sa.String(length=32), nullable=False, server_default="NEW"),
            sa.Column("source", sa.String(length=32), nullable=False, server_default="PUBLIC_WEBSITE"),
            sa.Column("assigned_to_user_id", sa.String(length=64), nullable=True),
            sa.Column("follow_up_notes", sa.Text(), nullable=True),
            sa.Column("follow_up_date", sa.Date(), nullable=True),
            sa.Column("linked_application_id", sa.UUID(), nullable=True),
            sa.Column("dedupe_fingerprint", sa.String(length=64), nullable=False),
            sa.Column("submitted_ip_hash", sa.String(length=64), nullable=True),
            sa.Column("created_at", sa.DateTime(timezone=True), server_default=_now_default(is_pg), nullable=False),
            sa.Column("updated_at", sa.DateTime(timezone=True), server_default=_now_default(is_pg), nullable=False),
            sa.ForeignKeyConstraint(["linked_application_id"], ["admission_applications.id"], ondelete="SET NULL"),
            sa.PrimaryKeyConstraint("id"),
            sa.UniqueConstraint("tenant_id", "lead_reference", name="uq_admission_leads_ref"),
        )
        op.create_index("ix_admission_leads_tenant_id", "admission_leads", ["tenant_id"], unique=False)
        op.create_index("ix_admission_leads_lead_reference", "admission_leads", ["lead_reference"], unique=False)
        op.create_index("ix_admission_leads_contact_number", "admission_leads", ["contact_number"], unique=False)
        op.create_index("ix_admission_leads_intended_class", "admission_leads", ["intended_class"], unique=False)
        op.create_index("ix_admission_leads_status", "admission_leads", ["status"], unique=False)
        op.create_index("ix_admission_leads_tenant_status", "admission_leads", ["tenant_id", "status"], unique=False)
        op.create_index("ix_admission_leads_dedupe", "admission_leads", ["tenant_id", "dedupe_fingerprint"], unique=False)

    # 8. website_sync_events (Transactional Outbox)
    if "website_sync_events" not in existing_tables:
        op.create_table(
            "website_sync_events",
            sa.Column("id", sa.UUID(), nullable=False),
            sa.Column("tenant_id", sa.String(length=64), nullable=False),
            sa.Column("event_type", sa.String(length=64), nullable=False),
            sa.Column("entity_type", sa.String(length=64), nullable=False),
            sa.Column("entity_id", sa.String(length=64), nullable=False),
            sa.Column("payload", _json_type(is_pg), nullable=False, server_default=sa.text("'{}'")),
            sa.Column("status", sa.String(length=32), nullable=False, server_default="PENDING"),
            sa.Column("retry_count", sa.Integer(), nullable=False, server_default="0"),
            sa.Column("max_retries", sa.Integer(), nullable=False, server_default="3"),
            sa.Column("next_retry_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("last_error", sa.Text(), nullable=True),
            sa.Column("processed_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("created_at", sa.DateTime(timezone=True), server_default=_now_default(is_pg), nullable=False),
            sa.PrimaryKeyConstraint("id"),
        )
        op.create_index("ix_website_sync_events_tenant_id", "website_sync_events", ["tenant_id"], unique=False)
        op.create_index("ix_website_sync_events_event_type", "website_sync_events", ["event_type"], unique=False)
        op.create_index("ix_website_sync_events_status", "website_sync_events", ["status"], unique=False)
        op.create_index("ix_website_sync_tenant_status", "website_sync_events", ["tenant_id", "status"], unique=False)

    # 9. Native PostgreSQL RLS policies for all new tables
    if is_pg:
        strict_tenant_tables = [
            "website_content_revisions",
            "admission_leads",
            "website_sync_events",
        ]
        for tbl in strict_tenant_tables:
            op.execute(f"ALTER TABLE {tbl} ENABLE ROW LEVEL SECURITY;")
            op.execute(f"ALTER TABLE {tbl} FORCE ROW LEVEL SECURITY;")
            op.execute(f"DROP POLICY IF EXISTS tenant_isolation_{tbl} ON {tbl};")
            op.execute(
                f"""
                CREATE POLICY tenant_isolation_{tbl} ON {tbl}
                AS PERMISSIVE FOR ALL
                TO authenticated
                USING (tenant_id::text = NULLIF(current_setting('app.current_tenant_id', true), ''))
                WITH CHECK (tenant_id::text = NULLIF(current_setting('app.current_tenant_id', true), ''));
                """
            )
            op.execute(f"GRANT ALL ON {tbl} TO authenticated;")

        public_readable_tables = [
            ("website_configs", "is_published = true"),
            ("website_gallery_albums", "is_public = true AND workflow_status = 'PUBLISHED' AND student_privacy_cleared = true"),
            ("website_gallery_items", "student_privacy_cleared = true"),
        ]
        for tbl, pub_cond in public_readable_tables:
            op.execute(f"ALTER TABLE {tbl} ENABLE ROW LEVEL SECURITY;")
            op.execute(f"ALTER TABLE {tbl} FORCE ROW LEVEL SECURITY;")
            op.execute(f"DROP POLICY IF EXISTS {tbl}_select_policy ON {tbl};")
            op.execute(f"DROP POLICY IF EXISTS {tbl}_write_policy ON {tbl};")
            op.execute(f"DROP POLICY IF EXISTS {tbl}_update_policy ON {tbl};")
            op.execute(f"DROP POLICY IF EXISTS {tbl}_delete_policy ON {tbl};")
            op.execute(
                f"""
                CREATE POLICY {tbl}_select_policy ON {tbl}
                AS PERMISSIVE FOR SELECT
                USING (
                    tenant_id::text = NULLIF(current_setting('app.current_tenant_id', true), '')
                    OR ({pub_cond})
                );
                """
            )
            op.execute(
                f"""
                CREATE POLICY {tbl}_write_policy ON {tbl}
                AS PERMISSIVE FOR INSERT
                WITH CHECK (tenant_id::text = NULLIF(current_setting('app.current_tenant_id', true), ''));
                """
            )
            op.execute(
                f"""
                CREATE POLICY {tbl}_update_policy ON {tbl}
                AS PERMISSIVE FOR UPDATE
                USING (tenant_id::text = NULLIF(current_setting('app.current_tenant_id', true), ''))
                WITH CHECK (tenant_id::text = NULLIF(current_setting('app.current_tenant_id', true), ''));
                """
            )
            op.execute(
                f"""
                CREATE POLICY {tbl}_delete_policy ON {tbl}
                AS PERMISSIVE FOR DELETE
                USING (tenant_id::text = NULLIF(current_setting('app.current_tenant_id', true), ''));
                """
            )
            op.execute(f"GRANT ALL ON {tbl} TO authenticated;")


def downgrade() -> None:
    bind = op.get_bind()
    is_pg = bind.dialect.name == "postgresql"
    for tbl in [
        "website_sync_events",
        "admission_leads",
        "website_gallery_items",
        "website_gallery_albums",
        "website_content_revisions",
        "website_configs",
    ]:
        if is_pg:
            op.execute(f"DROP POLICY IF EXISTS tenant_isolation_{tbl} ON {tbl};")
            op.execute(f"DROP POLICY IF EXISTS {tbl}_select_policy ON {tbl};")
            op.execute(f"DROP POLICY IF EXISTS {tbl}_write_policy ON {tbl};")
            op.execute(f"DROP POLICY IF EXISTS {tbl}_update_policy ON {tbl};")
            op.execute(f"DROP POLICY IF EXISTS {tbl}_delete_policy ON {tbl};")
        op.drop_table(tbl)

    with op.batch_alter_table("teachers") as batch_op:
        batch_op.drop_column("public_bio")
        batch_op.drop_column("public_photo_url")
        batch_op.drop_column("public_display_order")
        batch_op.drop_column("is_public_directory")

    with op.batch_alter_table("notices") as batch_op:
        batch_op.drop_column("reviewed_at")
        batch_op.drop_column("reviewed_by_user_id")
        batch_op.drop_column("workflow_status")
        batch_op.drop_column("scheduled_publish_at")
        batch_op.drop_column("attachment_url")
        batch_op.drop_column("is_pinned")
        batch_op.drop_column("is_public")
        batch_op.drop_column("category")
