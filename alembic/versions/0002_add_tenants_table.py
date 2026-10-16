"""Add tenants table, foreign keys, and RLS policies

Revision ID: 0002
Revises: 0001
Create Date: 2026-10-16

This migration:
  1. Creates the `tenants` table for organization metadata & subdomain lookup.
  2. Ensures `users.tenant_name` column exists for compatibility.
  3. Adds foreign key constraints linking `users.tenant_id` and `projects.tenant_id` to `tenants.id`.
  4. Enables Row Level Security on `tenants` with public subdomain lookup & admin updates.
"""
from pathlib import Path
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

# revision identifiers used by Alembic
revision = '0002'
down_revision = '0001'
branch_labels = None
depends_on = None

PROJECT_ROOT = Path(__file__).parents[2]
DB_DIR = PROJECT_ROOT / "db"


def _read(relative_path: str) -> str:
    """Read a SQL file relative to the db/ directory."""
    return (DB_DIR / relative_path).read_text(encoding="utf-8")


def _exec_sql_file(relative_path: str) -> None:
    """Execute SQL statements from a file individually (required by asyncpg)."""
    content = _read(relative_path)
    for stmt in content.split(";"):
        cleaned = stmt.strip()
        if cleaned:
            op.execute(cleaned)


def upgrade() -> None:
    # 1. Create tenants table
    op.create_table(
        "tenants",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("name", sa.String(255), nullable=False),
        sa.Column("subdomain", sa.String(63), nullable=False, unique=True),
        sa.Column("created_at", sa.DateTime(), nullable=False, server_default=sa.text("now()")),
    )
    op.create_index("idx_tenants_subdomain", "tenants", ["subdomain"])

    # 2. Add tenant_name column to users if not already present
    conn = op.get_bind()
    result = conn.execute(
        sa.text(
            "SELECT 1 FROM information_schema.columns "
            "WHERE table_name='users' AND column_name='tenant_name'"
        )
    )
    if not result.scalar():
        op.add_column("users", sa.Column("tenant_name", sa.String(255), nullable=True))

    # 3. Backfill any existing tenant_ids from users and projects to preserve data
    op.execute("""
        INSERT INTO tenants (id, name, subdomain)
        SELECT DISTINCT ON (u.tenant_id)
               u.tenant_id, 
               COALESCE(NULLIF(u.tenant_name, ''), 'Organization ' || substr(u.tenant_id::text, 1, 8)),
               'tenant-' || replace(u.tenant_id::text, '-', '')
        FROM users u
        WHERE u.tenant_id IS NOT NULL
        ON CONFLICT (id) DO NOTHING;
    """)
    op.execute("""
        INSERT INTO tenants (id, name, subdomain)
        SELECT DISTINCT ON (p.tenant_id)
               p.tenant_id,
               'Organization ' || substr(p.tenant_id::text, 1, 8),
               'tenant-' || replace(p.tenant_id::text, '-', '')
        FROM projects p
        WHERE p.tenant_id IS NOT NULL
        ON CONFLICT (id) DO NOTHING;
    """)

    # 4. Add foreign keys to tenants.id
    op.create_foreign_key(
        "fk_users_tenant_id",
        "users",
        "tenants",
        ["tenant_id"],
        ["id"],
        ondelete="CASCADE",
    )
    op.create_foreign_key(
        "fk_projects_tenant_id",
        "projects",
        "tenants",
        ["tenant_id"],
        ["id"],
        ondelete="CASCADE",
    )

    # 4. Apply RLS policies for tenants
    _exec_sql_file("policies/008_tenants_policies.sql")


def downgrade() -> None:
    # Drop policies on tenants
    for policy in ["tenants_update", "tenants_insert", "tenants_select"]:
        op.execute(f"DROP POLICY IF EXISTS {policy} ON tenants;")

    # Drop foreign keys
    op.drop_constraint("fk_projects_tenant_id", "projects", type_="foreignkey")
    op.drop_constraint("fk_users_tenant_id", "users", type_="foreignkey")

    # Drop tenants table
    op.drop_index("idx_tenants_subdomain", table_name="tenants")
    op.drop_table("tenants")
