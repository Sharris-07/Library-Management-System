# Architecture

**Status:** Implemented academic demonstrator on the `integration-full-lms` branch. This document describes the current implementation, not a future target.

## 1. Application scope

The Smart University Library Platform supports four roles:

- **Students:** registration, catalogue browsing, book reservations, loans and fine history, and library entry-slot booking.
- **Reception:** entry-slot rosters, check-in/no-show recording, member lookup and cash fine payments.
- **Librarians:** catalogue metadata and physical-copy management, issue/return, reservation allocation and pickup, fine assessment/waiver, and entry-slot administration.
- **Administrators:** staff account provisioning and access control, audit-log review, live dashboard metrics, and borrowing-policy settings.

Entry booking reserves an arrival window. It does not reserve a seat or measure live occupancy.

## 2. Technology and deployment shape

- Frontend: React + Vite.
- Backend: Python + Flask.
- Database: MongoDB accessed through PyMongo.
- API: REST endpoints exchanging JSON.
- Tests: pytest, ESLint and Vite production build.

The application is a layered modular monolith. React communicates with Flask over the API; the browser never connects directly to MongoDB.

```
React + Vite
    | HTTP/JSON, session cookie
    v
Flask routes and role authorization
    v
Application services and business rules
    v
MongoDB repositories
    v
MongoDB Atlas
```

## 3. Backend layers

- **Routes:** validate request shape, enforce authentication/roles, call services and translate outcomes into HTTP responses.
- **Services:** enforce domain rules for registration, catalogue, booking, circulation, reservations, fines, payments and account administration.
- **Repositories:** encapsulate MongoDB queries and atomic conditional updates.
- **Models:** define domain serialization and safe public representations.
- **Shared utilities:** session authorization, audit recording and common support functions.

## 4. Main domain records

The database schema defines twelve collections:

`users`, `library_locations`, `books`, `book_copies`, `loans`, `entry_slots`, `bookings`, `book_reservations`, `fines`, `payments`, `activity_logs`, and `system_settings`.

Timestamps are stored as UTC BSON dates. Library locations carry an IANA timezone. Money is stored as integer cents to avoid floating-point rounding.

## 5. Consistency and concurrency

- Entry-slot capacity is claimed with a conditional atomic MongoDB update; duplicate active bookings are prevented by a unique index.
- A physical copy is claimed conditionally before a loan is created, preventing two staff actions from issuing the same available copy.
- Reservation allocation claims a copy and changes the oldest waiting reservation to a three-day pickup hold. Expired holds are processed when relevant reservation APIs are used; there is no background expiry scheduler.
- Cash payments use integer cents, an idempotency key and a conditional fine-balance update.
- These multi-document workflows use compensating updates where needed. They are not a claim of full multi-document transactional guarantees.

## 6. Security controls

- Passwords are stored as Werkzeug password hashes.
- Public registration creates STUDENT accounts only. The first ADMIN is provisioned from a local CLI; ADMIN creates LIBRARIAN and RECEPTION accounts.
- Flask session cookies are HttpOnly and role checks are enforced server-side. The default cookie policy is SameSite=Lax; set `SESSION_COOKIE_SECURE=1` behind HTTPS in any deployed environment.
- A dedicated CSRF-token mechanism is not implemented. Treat this branch as a local academic demonstrator; a real deployment must add CSRF protection and validate the production cookie/CORS configuration.
- CORS uses an explicit configured origin allowlist.
- Protected APIs derive identity and role from the authenticated session, not request-supplied user IDs.
- User/member responses omit password hashes.
- Successful supported mutations and failed login attempts are audited without storing request bodies or credentials.
- Secrets and database credentials belong in the local environment file and must never be committed.

## 7. Verification and release

The repository includes backend route/service tests and frontend lint/build workflows. CI passing does not replace a final browser-based role-by-role demonstration against a separate development database.

Never run destructive tests against development or production data. See `docs/implementation-plan.md` for the release checklist and `docs/demo-data.md` for safe demonstration setup.

## 8. Academic pilot limitations

This is an academic demonstrator, not an approved institutional production deployment. A real SRH pilot additionally requires institutional ownership, privacy/security review, production hosting, monitoring, backups and recovery, accessibility checks, support ownership and any required integration approvals.
