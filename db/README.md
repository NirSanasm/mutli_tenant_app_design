# Database Layer

This directory contains all raw SQL that cannot be expressed through SQLAlchemy models
alone — specifically: PostgreSQL roles, the `app` schema, helper functions, RLS policies,
and row-level grants.

## Why Raw SQL here AND Alembic?

- **Alembic** (`alembic/versions/`) tracks DDL changes to *tables, columns, constraints,
  indexes* so that schema drift between environments is impossible.
- **Raw SQL files** (`db/`) are the *source of truth* for non-DDL objects (functions,
  policies, roles). They are **embedded inside Alembic migrations** via `op.execute()` so
  that the same single command (`alembic upgrade head`) reproduces the full database from
  scratch on a new machine.

## Directory Structure

```
db/
├── README.md              ← You are here
├── roles/
│   └── 001_create_roles.sql      ← DB user + role grants (run once by superuser)
├── schemas/
│   └── 001_create_app_schema.sql ← CREATE SCHEMA app; GRANT USAGE
├── functions/
│   ├── 001_has_project_role.sql  ← SECURITY DEFINER — used by RLS policies
│   ├── 002_is_task_assignee.sql  ← SECURITY DEFINER — used by tasks policies
│   ├── 003_is_tenant_admin.sql   ← SECURITY DEFINER — used by invitation policies
│   └── 004_accept_invitation.sql ← SECURITY DEFINER — atomic invite acceptance
└── policies/
    ├── 001_enable_rls.sql         ← ENABLE + FORCE RLS on all tables
    ├── 002_tenant_isolation.sql   ← RESTRICTIVE cross-table tenant isolation
    ├── 003_users_policies.sql     ← Permissive RBAC for users table
    ├── 004_projects_policies.sql  ← Permissive RBAC for projects table
    ├── 005_project_members_policies.sql ← Permissive RBAC for project_members
    ├── 006_tasks_policies.sql     ← Permissive RBAC for tasks table
    └── 007_invitations_policies.sql     ← Permissive RBAC for invitations table

alembic/versions/
└── 0001_initial_schema.py        ← Creates tables + calls all db/ SQL via op.execute()
```

## How to set up a fresh database

```bash
# 1. Ensure your .env has DATABASE_URL pointing to the new database
# 2. Run as the postgres superuser (for role + schema creation):
psql -U postgres -d your_db -f db/roles/001_create_roles.sql

# 3. Run all Alembic migrations (handles schema + functions + policies automatically):
alembic upgrade head
```

## Adding a new policy or modifying a function

1. Edit the relevant file in `db/functions/` or `db/policies/`
2. Generate a new Alembic migration: `alembic revision -m "describe change"`
3. In the migration's `upgrade()`, use `op.execute(open("db/functions/001_has_project_role.sql").read())`
4. Write the matching `downgrade()` (e.g. DROP POLICY / DROP FUNCTION)
5. Commit both the SQL file change and the migration file together

This ensures: **one `git diff` shows exactly what changed, and `alembic upgrade head` reproduces it.**
