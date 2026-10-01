# Nexus Multi-Tenant Platform — Frontend

A modern, high-performance web interface built with **React** and **Vite** for the FastAPI Multi-Tenant Workspace & Task Architecture. Fully integrated with PostgreSQL Row-Level Security (RLS).

---

## 🌟 Key Features

1. **Multi-Tenant Authentication & Session Management**:
   - **Sign In**: Log into any tenant workspace using your credentials and Tenant UUID.
   - **Register**: Join an existing tenant or generate a brand-new Tenant UUID in 1-click.
   - **Accept Invitations**: Redeem raw 32-character invite tokens directly from the UI to activate member accounts.
   - **Automatic Token & Context Persistence**: Securely stores JWT bearer tokens and tenant context in `localStorage`.

2. **Projects & Role-Based Member Management**:
   - Create projects partitioned securely by `tenant_id`.
   - Manage project memberships with roles:
     - 🛡️ **Admin**: Full authority to add/remove members and assign roles.
     - ⚡ **Manager**: Manage tasks, invite members, and assign work.
     - 👤 **Member**: View tasks and execute assigned workflows.
   - Automatically prevents deleting admins and protects tenant integrity.

3. **Interactive Kanban Task Board**:
   - 4-stage pipeline: **Pending**, **In Progress**, **Review**, and **Completed**.
   - Create, assign, edit, and delete tasks.
   - Real-time status transitions with color-coded status badges.
   - Assignee tags with quick search and filtering.

4. **All Tasks & Analytics Dashboard**:
   - Tenant-wide task overview across all projects.
   - Live metrics: Total Tasks, Pending, In Progress, and Completed counts.
   - Multi-parameter filtering by project, status, and title search.

5. **Tenant Team & Invitations**:
   - View all registered users in your isolated tenant.
   - Send tenant invitations with configurable roles (`admin` or `not_admin`).
   - Built-in token redemption modal to test the full invitation lifecycle.

---

## 🚀 Getting Started

### 1. Ensure the Backend is Running
From the root project directory:
```bash
uvicorn main:app --reload --port 8000
```
Backend API will be accessible at `http://127.0.0.1:8000`.

### 2. Start the Frontend
From the `frontend` directory:
```bash
npm install
npm run dev
```
Open your browser at:
```
http://localhost:5173
```

---

## 📁 Project Structure

```
frontend/
├── index.html                 # HTML shell with Google Fonts
├── vite.config.js             # Vite configuration with proxy & host setup
├── package.json
└── src/
    ├── main.jsx               # React entry point
    ├── App.jsx                # App shell, tab routing & providers
    ├── index.css              # Custom dark-mode design system & animations
    ├── context/
    │   ├── AuthContext.jsx    # Authentication & tenant state
    │   └── ToastContext.jsx   # Toast alert system
    ├── services/
    │   └── api.js             # Unified FastAPI REST client
    └── components/
        ├── AuthView.jsx       # Login, Register & Accept Invite forms
        ├── Navbar.jsx         # App header, active tenant badge & user pill
        ├── ProjectsKanbanView.jsx # Project switcher & Kanban board
        ├── CreateTaskModal.jsx    # Modal for creating & editing tasks
        ├── ManageMembersModal.jsx # Project member permissions modal
        ├── AllTasksView.jsx   # Task table & status filter analytics
        └── TeamView.jsx       # Tenant users & invitation manager
```

---

## 🔒 Security & Tenant Isolation

- All data requests are filtered by the backend using PostgreSQL Row-Level Security (`app.current_tenant_id` and `app.current_user_id`).
- Attempting to inspect or modify another tenant's project or task fails automatically at the database level.
