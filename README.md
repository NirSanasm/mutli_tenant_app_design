# Multi-Tenant Task Platform

A production-style **multi-tenant task management API** built with FastAPI and PostgreSQL.

Tenants (organisations) are fully isolated at the **database level** using PostgreSQL
Row Level Security (RLS) — the same approach used by Supabase and PostgREST. No tenant
can ever read or write another tenant's data, even if application-layer bugs exist.

---

## Tech Stack

| Layer | Technology |
|---|---|
| API | FastAPI (async) |
| Database | PostgreSQL 15+ |
| ORM | SQLAlchemy (async) |
| Driver | asyncpg |
| Auth | JWT (python-jose) |
| Migrations | Alembic |
| Frontend | React + Vite |

---

## Architecture — How Multi-Tenancy Works

```
HTTP Request
  │
  ├─ Bearer JWT → get_current_user_context()
  │                 extracts: user_id, tenant_id
  │
  ├─ get_db()
  │    SET LOCAL app.current_tenant_id = '<uuid>'  ← PostgreSQL session variable
  │    SET LOCAL app.current_user_id   = '<uuid>'
  │
  └─ SQL query hits PostgreSQL
       │
       ├─ RESTRICTIVE policy: tenant_id = current_setting('app.current_tenant_id')
       │    → blocks all cross-tenant rows at DB level
       │
       └─ PERMISSIVE policies: RBAC per table (admin / manager / member roles)
```

All RLS policies, SECURITY DEFINER helper functions, and role grants live in
[`db/`](db/README.md) as versioned SQL files, applied automatically via
`alembic upgrade head`.

---

## Getting Started

### Prerequisites

- Python 3.11+
- PostgreSQL 15+
- Node.js 18+ (for the frontend)

---

### 1. Clone the repo

```bash
git clone <your-repo-url>
cd mutli_tenant_app_design
```

---

### 2. Create and activate a virtual environment

```bash
# Create
python -m venv .venv

# Activate — Windows
.venv\Scripts\activate

# Activate — macOS / Linux
source .venv/bin/activate
```

---

### 3. Install Python dependencies

```bash
pip install -r requirements.txt
```

---

### 4. Configure environment variables

```bash
cp .env.example .env
```

Open `.env` and fill in your values:

```env
DATABASE_URL=postgresql+asyncpg://fastapi_user:admin@localhost:5432/taskplatform
SECRET_KEY=your-long-random-secret-key-here
ALGORITHM=HS256
ACCESS_TOKEN_EXPIRE_MINUTES=60
APP_BASE_URL=http://127.0.0.1:8000
```

> **Tip:** Generate a strong secret key with:
> ```bash
> python -c "import secrets; print(secrets.token_hex(32))"
> ```

---

### 5. Set up PostgreSQL

#### 5a. Create the database

```sql
-- In psql as the postgres superuser:
CREATE DATABASE taskplatform;
```

#### 5b. Create the application role

Creates the restricted runtime DB user the app connects with.
Run **once** as the postgres superuser:

```bash
psql -U postgres -d taskplatform -f db/roles/001_create_roles.sql
```

> `fastapi_user` gets only `SELECT / INSERT / UPDATE / DELETE` — no DDL permissions.
> Alembic migrations run as the postgres superuser via `ALEMBIC_DB_URL`.

---

### 6. Run database migrations

One command creates all tables, the `app` schema, SECURITY DEFINER functions,
and all RLS policies:

```bash
alembic upgrade head
```

Verify it applied:

```bash
alembic current
# Expected: 0001 (head)
```

Roll back everything:

```bash
alembic downgrade base
```

---

### 7. Start the API server

```bash
uvicorn main:app --reload
```

- API: **http://127.0.0.1:8000**
- Interactive docs: **http://127.0.0.1:8000/docs**

---

### 8. Start the frontend (optional)

```bash
cd frontend
npm install
npm run dev
```

Frontend runs at **http://localhost:5173** (or any workspace subdomain like **http://acme.localhost:5173**) and proxies API calls to port 8000.

---

## Dynamic Subdomain Multi-Tenancy

Tenants represent organizations. Each tenant has a dedicated, URL-safe **subdomain slug** (e.g. `acme`):

- **In local dev**: Access directly at `http://<subdomain>.localhost:5173` (e.g., `http://acme.localhost:5173`). Modern browsers automatically route `*.localhost` to `127.0.0.1` with zero hosts file editing required.
- **In production**: Subdomains like `https://acme.taskflow.app` route to the app. The backend extracts the tenant from the `Host` / `X-Forwarded-Host` header or `X-Tenant-Slug` header.
- **No UUIDs in login**: Users never need to remember or input a raw `tenant_id` UUID. When visiting their organization's subdomain, they enter only their **Email** and **Password**.
- **Self-service registration**: Creating an account prompts for Organization Name and generates/validates a unique subdomain slug in real-time.

---

## API Overview

| Method | Endpoint | Auth | Description |
|---|---|---|---|
| `GET` | `/tenants/by-subdomain/{subdomain}` | ❌ | Public lookup: resolve organization details from a subdomain slug |
| `GET` | `/tenants/check-subdomain/{subdomain}` | ❌ | Real-time validation: check if a subdomain is valid and available |
| `POST` | `/register` | ❌ | Register a new organization and admin user. Body: `email`, `password`, `tenant_name`, `subdomain` |
| `POST` | `/token` | ❌ | Login — returns JWT. Accepts `username` (email), `password`, and optional `subdomain` / `Host` header |
| `GET` | `/users/me` | ✅ | Get current user profile (includes `tenant_name` and `tenant_subdomain`) |
| `GET` | `/users` | ✅ | List all users in your tenant |
| `GET` | `/projects` | ✅ | List all projects you are a member of |
| `GET` | `/projects/{project_id}` | ✅ | Get a single project by ID |
| `POST` | `/create_project?name=` | ✅ | Create a new project |
| `GET` | `/projects/{project_id}/members` | ✅ | List all members of a specific project |
| `GET` | `/project_members/{member_id}` | ✅ | Get a single project member record |
| `POST` | `/project_members` | ✅ Admin/Manager | Add a user to a project |
| `PUT` | `/project_members/{member_id}` | ✅ Admin | Update a member role |
| `DELETE` | `/project_members/{member_id}` | ✅ Admin/Manager | Remove a member from a project |
| `GET` | `/tasks` | ✅ | List all tasks across your accessible projects |
| `GET` | `/tasks/{task_id}` | ✅ | Get a single task by ID |
| `POST` | `/tasks` | ✅ Admin/Manager | Create a task in a project |
| `PUT` | `/tasks/{task_id}` | ✅ Admin/Manager/Assignee | Update task title, status, or assignee |
| `DELETE` | `/tasks/{task_id}` | ✅ Admin/Manager | Delete a task |
| `POST` | `/invitations` | ✅ Tenant Admin | Send an invitation email to a user |
| `POST` | `/invitation/accept` | ❌ | Accept an invitation using a token and set password |

### Task Status Values

The Kanban board uses these exact status strings:

| Value | Displayed As |
|---|---|
| `pending` | ⭕ Pending (default) |
| `in_progress` | 🕐 In Progress |
| `review` | ⚠️ Review |
| `completed` | ✅ Completed |

---

## Database Layer

All PostgreSQL-specific logic is in [`db/`](db/README.md):

```
db/
├── roles/        ← DB user creation (run once by superuser via psql)
├── schemas/      ← CREATE SCHEMA app (for SECURITY DEFINER functions)
├── functions/    ← has_project_role, is_tenant_admin, accept_invitation ...
└── policies/     ← RESTRICTIVE tenant isolation + PERMISSIVE RBAC per table
```

All `db/functions/` and `db/policies/` files are embedded in the Alembic migration
via `op.execute()` — applied automatically with `alembic upgrade head`.

---

## Local Dev: Reset the Database

> ⚠️ **Drops all data. Never use against production.**

```bash
python init_db.py
alembic upgrade head
```

---

## Project Structure

```
mutli_tenant_app_design/
├── main.py              ← FastAPI app + all route handlers
├── models.py            ← SQLAlchemy ORM models
├── dependencies.py      ← get_db, get_db_public, JWT auth
├── database.py          ← Async engine + session factory
├── config.py            ← Pydantic settings (reads .env)
├── utils.py             ← Token generation, email helpers
├── init_db.py           ← Local dev database reset
├── .env.example         ← Environment variable template
│
├── db/                  ← All raw PostgreSQL logic (versioned SQL)
│   ├── roles/
│   ├── schemas/
│   ├── functions/
│   └── policies/
│
├── alembic/             ← Database migration history
│   └── versions/
│       └── 0001_initial_schema.py
│
└── frontend/            ← React + Vite frontend
    └── src/




