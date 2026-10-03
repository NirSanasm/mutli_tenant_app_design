"""Initial schema: tables + app schema + SECURITY DEFINER functions + RLS policies

Revision ID: 0001
Revises: 
Create Date: 2026-10-01

This is the foundational migration. It:
  1. Creates all application tables (via SQLAlchemy metadata)
  2. Creates the `app` schema and helper SECURITY DEFINER functions
  3. Enables and forces Row Level Security on all tables
  4. Applies all tenant-isolation (RESTRICTIVE) policies
  5. Applies all RBAC (PERMISSIVE) policies per table

After applying this migration, running `alembic upgrade head` on a fresh
database will produce a fully secured, multi-tenant-ready schema — no
manual psql steps required (except the one-time role setup in db/roles/).

To reproduce from scratch:
    alembic upgrade head

To tear down:
    alembic downgrade base
"""
from pathlib import Path

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

# revision identifiers used by Alembic
revision = '0001'
down_revision = None
branch_labels = None
depends_on = None

# Root of the project (two levels up from this file: alembic/versions/ → project root)
PROJECT_ROOT = Path(__file__).parents[2]
DB_DIR = PROJECT_ROOT / "db"


def _read(relative_path: str) -> str:
    """Read a SQL file relative to the db/ directory."""
    return (DB_DIR / relative_path).read_text(encoding="utf-8")


def upgrade() -> None:
    # -------------------------------------------------------------------------
    # 1. Tables — created via SQLAlchemy metadata so models.py is the
    #    single source of truth for column definitions.
    # -------------------------------------------------------------------------
    op.create_table(
        "users",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("email", sa.String(255), nullable=False),
        sa.Column("hashed_password", sa.String(255), nullable=False),
        sa.Column("tenant_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("tenant_role", sa.Enum("admin", "not_admin", name="userroleenum"), nullable=False, server_default="not_admin"),
        sa.Column("tenant_name", sa.String(255), nullable=False),
        sa.UniqueConstraint("email", "tenant_id", name="uq_users_email_tenant"),
    )
    op.create_index("idx_users_tenant_id", "users", ["tenant_id"])
    op.create_index("idx_users_email", "users", ["email"])

    op.create_table(
        "projects",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("tenant_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("name", sa.String(255), nullable=False),
    )
    op.create_index("idx_projects_tenant_id", "projects", ["tenant_id"])

    op.create_table(
        "project_members",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("project_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("projects.id", ondelete="CASCADE"), nullable=False),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("tenant_id", postgresql.UUID(as_uuid=True), nullable=False),   # NOT NULL — required by RLS policy
        sa.Column("role", sa.Enum("admin", "manager", "member", name="projectroleenum"), nullable=False, server_default="member"),
        sa.UniqueConstraint("user_id", "project_id", name="uq_project_members_user_project"),
    )
    op.create_index("idx_project_members_user_project", "project_members", ["user_id", "project_id"])
    # Covering index for the has_project_role() SECURITY DEFINER function
    op.execute("""
        CREATE INDEX IF NOT EXISTS idx_project_members_lookup
            ON project_members (project_id, user_id, tenant_id)
            INCLUDE (role);
    """)

    op.create_table(
        "tasks",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("tenant_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("project_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("projects.id"), nullable=False),
        sa.Column("title", sa.String(255), nullable=False),
        sa.Column("status", sa.Enum("pending", "in_progress", "done", name="taskstatusenum"), nullable=False, server_default="pending"),
        sa.Column("assignee_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("users.id"), nullable=True),
    )
    op.create_index("idx_tasks_tenant_project", "tasks", ["tenant_id", "project_id"])

    op.create_table(
        "invitations",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("tenant_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("email", sa.String(255), nullable=False),
        sa.Column("tenant_role", sa.Enum("admin", "not_admin", name="userroleenum"), nullable=False, server_default="not_admin"),
        sa.Column("invited_by", postgresql.UUID(as_uuid=True), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("token_hash", sa.String(255), nullable=False),
        sa.Column("status", sa.Enum("pending", "accepted", "expired", "revoked", name="invitationstatusenum"), nullable=False, server_default="pending"),
        sa.Column("expires_at", sa.DateTime, nullable=False),
        sa.Column("accepted_at", sa.DateTime, nullable=True),
        sa.Column("created_at", sa.DateTime, nullable=False),
        sa.UniqueConstraint("tenant_id", "email", name="uq_invitations_tenant_email"),
    )
    op.create_index("idx_invitations_tenant_id", "invitations", ["tenant_id"])
    op.create_index("idx_invitations_email", "invitations", ["email"])

    # -------------------------------------------------------------------------
    # 2. App schema + SECURITY DEFINER helper functions
    #    These functions are the only safe way for RLS policies to do cross-
    #    table lookups (project_members) without causing infinite recursion.
    # -------------------------------------------------------------------------
    op.execute(_read("schemas/001_create_app_schema.sql"))
    op.execute(_read("functions/001_has_project_role.sql"))
    op.execute(_read("functions/002_is_task_assignee.sql"))
    op.execute(_read("functions/003_is_tenant_admin.sql"))
    op.execute(_read("functions/004_accept_invitation.sql"))

    # -------------------------------------------------------------------------
    # 3. Row Level Security
    #    Enable + Force, then Restrictive tenant isolation, then Permissive RBAC.
    # -------------------------------------------------------------------------
    op.execute(_read("policies/001_enable_rls.sql"))
    op.execute(_read("policies/002_tenant_isolation.sql"))
    op.execute(_read("policies/003_users_policies.sql"))
    op.execute(_read("policies/004_projects_policies.sql"))
    op.execute(_read("policies/005_project_members_policies.sql"))
    op.execute(_read("policies/006_tasks_policies.sql"))
    op.execute(_read("policies/007_invitations_policies.sql"))


def downgrade() -> None:
    # Drop policies first (depend on functions)
    for table, policies in [
        ("invitations",     ["invitations_update", "invitations_insert", "invitations_select", "tenant_isolation_invitations_policy"]),
        ("tasks",           ["tasks_delete", "tasks_update", "tasks_insert", "tasks_select", "tenant_isolation_tasks_policy"]),
        ("project_members", ["pm_delete", "pm_update", "pm_insert", "pm_select", "tenant_isolation_project_members_policy"]),
        ("projects",        ["projects_delete", "projects_update", "projects_insert", "projects_select", "tenant_isolation_projects_policy"]),
        ("users",           ["users_update", "users_insert", "users_select", "tenant_isolation_users_policy"]),
    ]:
        for policy in policies:
            op.execute(f"DROP POLICY IF EXISTS {policy} ON {table};")

    # Drop helper functions
    op.execute("DROP FUNCTION IF EXISTS app.accept_invitation(text, text);")
    op.execute("DROP FUNCTION IF EXISTS app.is_tenant_admin();")
    op.execute("DROP FUNCTION IF EXISTS app.is_task_assignee(uuid);")
    op.execute("DROP FUNCTION IF EXISTS app.has_project_role(uuid, text[]);")
    op.execute("DROP SCHEMA IF EXISTS app CASCADE;")

    # Drop tables (reverse dependency order)
    op.drop_table("invitations")
    op.drop_table("tasks")
    op.drop_table("project_members")
    op.drop_table("projects")
    op.drop_table("users")

    # Drop enums
    op.execute("DROP TYPE IF EXISTS invitationstatusenum;")
    op.execute("DROP TYPE IF EXISTS taskstatusenum;")
    op.execute("DROP TYPE IF EXISTS projectroleenum;")
    op.execute("DROP TYPE IF EXISTS userroleenum;")
