# Smart University Library Platform

A role-based university Library Management System built as an academic demonstrator and potential university pilot.

## Product scope

- **Students:** register and sign in, search the catalogue, view loans and fines, reserve unavailable books, and book/cancel library entry slots.
- **Reception:** review entry-slot rosters, check students in, record no-shows, and record cash fine payments.
- **Librarians:** manage catalogue titles and physical copies, create entry slots, issue and return books, manage reservation queues, complete reservation pickups, assess overdue fines, and review members.
- **Administrators:** manage staff accounts, activate/deactivate accounts, review audit logs, view live system statistics, and configure loan duration and the daily fine rate.

Entry booking reserves an arrival window. It does not reserve a seat or measure live occupancy.

## Technology

| Area | Technology |
|---|---|
| Frontend | React + Vite |
| Backend | Python + Flask |
| Database | MongoDB Atlas via PyMongo |
| API | REST + JSON |
| Testing | pytest + ESLint + Vite build |
| Architecture | Layered modular monolith |

React communicates only with Flask. The browser never connects directly to MongoDB.

## Roles and account provisioning

- Public registration creates **STUDENT** accounts only.
- The first **ADMIN** account is created locally with `python -m backend.create_admin`.
- Administrators create **LIBRARIAN** and **RECEPTION** accounts from User Management.
- All roles use the same login page. The backend role determines the permitted routes and dashboard.

## Repository layout

- `backend/` — Flask application, MongoDB schema, services, repositories, routes and tests
- `frontend-react/` — React application
- `docs/` — architecture, database, API and operational documentation

## Backend setup

1. Install Python 3.11 or later.
2. Create and activate a virtual environment.
3. Install dependencies: `pip install -r backend/requirements.txt`.
4. Create the repository-root `.env` file and configure MongoDB Atlas credentials.
5. Initialize the database from the repository root:

   `cd backend` then `python init_db.py`, then return to the repository root with `cd ..`

6. Create the first administrator if one does not already exist:

   `python -m backend.create_admin`

7. Optionally add a demonstration library, catalogue, physical copies and future entry slots:

   `python -m backend.seed_demo_data`

8. Start Flask from the repository root:

   `cd backend` then `python run.py`

The API runs locally on port 5000. The health endpoint is `http://127.0.0.1:5000/api/health`.

## Frontend setup

From `frontend-react/`:

```powershell
npm ci
npm run dev
```

The Vite development server runs at `http://localhost:5173` and proxies `/api` requests to Flask.

## Verification

From the repository root:

```powershell
python -m pytest backend/tests -v
```

From `frontend-react/`:

```powershell
npm run lint
npm run build
```

Tests use isolated test doubles/configuration. Never point destructive tests at a development or production database.

## Security rules

- Never commit `.env`, Atlas credentials, passwords or private keys.
- Use individual least-privilege Atlas users.
- Keep development, test and production databases separate.
- Backend authorization is mandatory; frontend role checks are not security controls.
- Password hashes and database credentials must never be exposed to the browser.

## Documentation

- `docs/architecture.md` — system architecture and security
- `docs/database-design.md` — collections, validators, indexes and consistency rules
- `docs/api-documentation.md` — API routes and response contracts
- `docs/account-management.md` — administrator bootstrap and staff accounts
- `docs/demo-data.md` — safe demonstration-data setup