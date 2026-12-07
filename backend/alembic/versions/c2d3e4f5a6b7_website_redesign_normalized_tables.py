"""website_redesign_normalized_tables

Revision ID: c2d3e4f5a6b7
Revises: b1c2d3e4f5a6
Create Date: 2026-12-07 03:15:00.000000

"""
from typing import Sequence, Union

from alembic import context, op
import sqlalchemy as sa

revision: str = "c2d3e4f5a6b7"
down_revision: Union[str, Sequence[str], None] = "b1c2d3e4f5a6"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def _now_default(is_pg: bool):
    return sa.text("now()") if is_pg else sa.func.now()


def upgrade() -> None:
    bind = op.get_bind()
    is_pg = bind.dialect.name == "postgresql"
    offline = context.is_offline_mode()
    existing_tables: set[str] = set()
    if not offline:
        insp = sa.inspect(bind)
        existing_tables = set(insp.get_table_names())

    # 1. website_fee_structures
    if "website_fee_structures" not in existing_tables:
        op.create_table(
            "website_fee_structures",
            sa.Column("id", sa.UUID(), nullable=False),
            sa.Column("tenant_id", sa.String(length=64), nullable=False),
            sa.Column("academic_year", sa.String(length=32), nullable=False, server_default="2026-27"),
            sa.Column("class_name", sa.String(length=80), nullable=False),
            sa.Column("class_name_bn", sa.String(length=120), nullable=True),
            sa.Column("admission_fee", sa.Numeric(precision=12, scale=2), nullable=False, server_default="0"),
            sa.Column("tuition_fee_monthly", sa.Numeric(precision=12, scale=2), nullable=False, server_default="0"),
            sa.Column("session_fee", sa.Numeric(precision=12, scale=2), nullable=True),
            sa.Column("exam_fee", sa.Numeric(precision=12, scale=2), nullable=True),
            sa.Column("waiver_summary", sa.String(length=255), nullable=True),
            sa.Column("waiver_summary_bn", sa.String(length=255), nullable=True),
            sa.Column("notes", sa.Text(), nullable=True),
            sa.Column("notes_bn", sa.Text(), nullable=True),
            sa.Column("sort_order", sa.Integer(), nullable=False, server_default="0"),
            sa.Column("is_public", sa.Boolean(), nullable=False, server_default=sa.text("true")),
            sa.Column("created_at", sa.DateTime(timezone=True), server_default=_now_default(is_pg), nullable=False),
            sa.Column("updated_at", sa.DateTime(timezone=True), server_default=_now_default(is_pg), nullable=False),
            sa.PrimaryKeyConstraint("id"),
        )
        op.create_index("ix_website_fee_structures_tenant_id", "website_fee_structures", ["tenant_id"], unique=False)
        op.create_index("ix_website_fees_tenant_pub_sort", "website_fee_structures", ["tenant_id", "is_public", "sort_order"], unique=False)

    # 2. school_events
    if "school_events" not in existing_tables:
        op.create_table(
            "school_events",
            sa.Column("id", sa.UUID(), nullable=False),
            sa.Column("tenant_id", sa.String(length=64), nullable=False),
            sa.Column("title", sa.String(length=200), nullable=False),
            sa.Column("title_bn", sa.String(length=200), nullable=True),
            sa.Column("category", sa.String(length=50), nullable=False, server_default="ACADEMIC"),
            sa.Column("event_date", sa.Date(), nullable=True),
            sa.Column("end_date", sa.Date(), nullable=True),
            sa.Column("time_label", sa.String(length=100), nullable=True),
            sa.Column("venue", sa.String(length=200), nullable=True),
            sa.Column("venue_bn", sa.String(length=200), nullable=True),
            sa.Column("description", sa.Text(), nullable=True),
            sa.Column("description_bn", sa.Text(), nullable=True),
            sa.Column("cover_image_url", sa.String(length=500), nullable=True),
            sa.Column("is_featured", sa.Boolean(), nullable=False, server_default=sa.text("false")),
            sa.Column("is_public", sa.Boolean(), nullable=False, server_default=sa.text("true")),
            sa.Column("created_at", sa.DateTime(timezone=True), server_default=_now_default(is_pg), nullable=False),
            sa.Column("updated_at", sa.DateTime(timezone=True), server_default=_now_default(is_pg), nullable=False),
            sa.PrimaryKeyConstraint("id"),
        )
        op.create_index("ix_school_events_tenant_id", "school_events", ["tenant_id"], unique=False)
        op.create_index("ix_school_events_category", "school_events", ["category"], unique=False)
        op.create_index("ix_school_events_event_date", "school_events", ["event_date"], unique=False)
        op.create_index("ix_school_events_tenant_pub_date", "school_events", ["tenant_id", "is_public", "event_date"], unique=False)

    # 3. marks_distributions
    if "marks_distributions" not in existing_tables:
        op.create_table(
            "marks_distributions",
            sa.Column("id", sa.UUID(), nullable=False),
            sa.Column("tenant_id", sa.String(length=64), nullable=False),
            sa.Column("class_name", sa.String(length=80), nullable=False),
            sa.Column("subject_name", sa.String(length=120), nullable=False),
            sa.Column("subject_name_bn", sa.String(length=120), nullable=True),
            sa.Column("written_marks", sa.Integer(), nullable=False, server_default="70"),
            sa.Column("mcq_or_oral_marks", sa.Integer(), nullable=False, server_default="20"),
            sa.Column("practical_or_ca_marks", sa.Integer(), nullable=False, server_default="10"),
            sa.Column("total_marks", sa.Integer(), nullable=False, server_default="100"),
            sa.Column("pass_marks", sa.Integer(), nullable=False, server_default="33"),
            sa.Column("grading_notes", sa.String(length=255), nullable=True),
            sa.Column("sort_order", sa.Integer(), nullable=False, server_default="0"),
            sa.Column("is_public", sa.Boolean(), nullable=False, server_default=sa.text("true")),
            sa.Column("created_at", sa.DateTime(timezone=True), server_default=_now_default(is_pg), nullable=False),
            sa.Column("updated_at", sa.DateTime(timezone=True), server_default=_now_default(is_pg), nullable=False),
            sa.PrimaryKeyConstraint("id"),
        )
        op.create_index("ix_marks_distributions_tenant_id", "marks_distributions", ["tenant_id"], unique=False)
        op.create_index("ix_marks_distributions_class_name", "marks_distributions", ["class_name"], unique=False)
        op.create_index("ix_marks_dist_tenant_cls_sort", "marks_distributions", ["tenant_id", "class_name", "sort_order"], unique=False)

    # 4. website_exam_schedules
    if "website_exam_schedules" not in existing_tables:
        op.create_table(
            "website_exam_schedules",
            sa.Column("id", sa.UUID(), nullable=False),
            sa.Column("tenant_id", sa.String(length=64), nullable=False),
            sa.Column("exam_name", sa.String(length=150), nullable=False),
            sa.Column("exam_name_bn", sa.String(length=150), nullable=True),
            sa.Column("term", sa.String(length=64), nullable=True),
            sa.Column("academic_year", sa.String(length=32), nullable=False, server_default="2026-27"),
            sa.Column("class_name", sa.String(length=80), nullable=False),
            sa.Column("subject_name", sa.String(length=120), nullable=False),
            sa.Column("subject_name_bn", sa.String(length=120), nullable=True),
            sa.Column("exam_date", sa.Date(), nullable=True),
            sa.Column("start_time", sa.String(length=32), nullable=True),
            sa.Column("end_time", sa.String(length=32), nullable=True),
            sa.Column("room_number", sa.String(length=64), nullable=True),
            sa.Column("syllabus_note", sa.Text(), nullable=True),
            sa.Column("is_public", sa.Boolean(), nullable=False, server_default=sa.text("true")),
            sa.Column("created_at", sa.DateTime(timezone=True), server_default=_now_default(is_pg), nullable=False),
            sa.Column("updated_at", sa.DateTime(timezone=True), server_default=_now_default(is_pg), nullable=False),
            sa.PrimaryKeyConstraint("id"),
        )
        op.create_index("ix_website_exam_schedules_tenant_id", "website_exam_schedules", ["tenant_id"], unique=False)
        op.create_index("ix_website_exam_schedules_class_name", "website_exam_schedules", ["class_name"], unique=False)
        op.create_index("ix_website_exam_schedules_exam_date", "website_exam_schedules", ["exam_date"], unique=False)
        op.create_index("ix_website_exam_sched_tenant_pub_date", "website_exam_schedules", ["tenant_id", "is_public", "exam_date"], unique=False)

    # 5. website_leadership_members
    if "website_leadership_members" not in existing_tables:
        op.create_table(
            "website_leadership_members",
            sa.Column("id", sa.UUID(), nullable=False),
            sa.Column("tenant_id", sa.String(length=64), nullable=False),
            sa.Column("full_name", sa.String(length=150), nullable=False),
            sa.Column("full_name_bn", sa.String(length=150), nullable=True),
            sa.Column("role_title", sa.String(length=120), nullable=False),
            sa.Column("role_title_bn", sa.String(length=120), nullable=True),
            sa.Column("category", sa.String(length=40), nullable=False, server_default="ADMINISTRATION"),
            sa.Column("qualification", sa.String(length=200), nullable=True),
            sa.Column("photo_url", sa.String(length=500), nullable=True),
            sa.Column("message", sa.Text(), nullable=True),
            sa.Column("message_bn", sa.Text(), nullable=True),
            sa.Column("email_public", sa.String(length=150), nullable=True),
            sa.Column("sort_order", sa.Integer(), nullable=False, server_default="0"),
            sa.Column("is_featured_principal", sa.Boolean(), nullable=False, server_default=sa.text("false")),
            sa.Column("is_public", sa.Boolean(), nullable=False, server_default=sa.text("true")),
            sa.Column("created_at", sa.DateTime(timezone=True), server_default=_now_default(is_pg), nullable=False),
            sa.Column("updated_at", sa.DateTime(timezone=True), server_default=_now_default(is_pg), nullable=False),
            sa.PrimaryKeyConstraint("id"),
        )
        op.create_index("ix_website_leadership_members_tenant_id", "website_leadership_members", ["tenant_id"], unique=False)
        op.create_index("ix_website_leadership_members_category", "website_leadership_members", ["category"], unique=False)
        op.create_index("ix_website_leadership_tenant_pub_sort", "website_leadership_members", ["tenant_id", "is_public", "sort_order"], unique=False)

    # 6. Native PostgreSQL RLS policies for all 5 tables (strict tenant isolation;
    #    public website endpoints always call _set_public_rls_tenant() after slug/host resolution)
    if is_pg:
        strict_tenant_tables = [
            "website_fee_structures",
            "school_events",
            "marks_distributions",
            "website_exam_schedules",
            "website_leadership_members",
        ]
        for tbl in strict_tenant_tables:
            op.execute(f"ALTER TABLE {tbl} ENABLE ROW LEVEL SECURITY;")
            op.execute(f"ALTER TABLE {tbl} FORCE ROW LEVEL SECURITY;")
            op.execute(f"DROP POLICY IF EXISTS {tbl}_select_policy ON {tbl};")
            op.execute(f"DROP POLICY IF EXISTS {tbl}_write_policy ON {tbl};")
            op.execute(f"DROP POLICY IF EXISTS {tbl}_update_policy ON {tbl};")
            op.execute(f"DROP POLICY IF EXISTS {tbl}_delete_policy ON {tbl};")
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


def downgrade() -> None:
    bind = op.get_bind()
    is_pg = bind.dialect.name == "postgresql"
    for tbl in [
        "website_leadership_members",
        "website_exam_schedules",
        "marks_distributions",
        "school_events",
        "website_fee_structures",
    ]:
        if is_pg:
            op.execute(f"DROP POLICY IF EXISTS tenant_isolation_{tbl} ON {tbl};")
            op.execute(f"DROP POLICY IF EXISTS {tbl}_select_policy ON {tbl};")
            op.execute(f"DROP POLICY IF EXISTS {tbl}_write_policy ON {tbl};")
            op.execute(f"DROP POLICY IF EXISTS {tbl}_update_policy ON {tbl};")
            op.execute(f"DROP POLICY IF EXISTS {tbl}_delete_policy ON {tbl};")
            op.execute(f"ALTER TABLE {tbl} NO FORCE ROW LEVEL SECURITY;")
            op.execute(f"ALTER TABLE {tbl} DISABLE ROW LEVEL SECURITY;")
        op.drop_table(tbl)
