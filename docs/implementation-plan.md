# Implementation and Release Plan

**Academic delivery target:** Tuesday, 1 December 2026.

## 1. Delivery strategy

The target is a stable academic demonstrator with explainable code, role-separated workflows, repeatable setup and a complete end-to-end demonstration. The integration branch is the release candidate; `main` and the original feature branches remain unchanged until the team reviews and accepts the integration.

## 2. Implementation status

| Workstream | Implementation status | Final verification still required |
|---|---|---|
| MongoDB Atlas foundation | 12 domain collections, validators and indexes defined | Confirm clean setup and Atlas data integrity |
| Authentication and RBAC | Student registration, shared login, session restore/logout, role checks | Full role-boundary regression |
| Administrator provisioning | First-admin CLI, staff creation, account activation/deactivation | Full administrator workflow regression |
| Student catalogue | Live search, category filter, details, availability and reservations | Browser workflow and edge cases |
| Student circulation | Live dashboard, loans/history, fines and book reservations | Complete student lifecycle |
| Student entry booking | Browse future slots, book, view history, cancel | Capacity and time-window checks |
| Reception | Slot roster, attendance check-in/no-show and cash fine payments | Reception role regression |
| Librarian catalogue | Create/edit titles and physical copies | Data validation and copy lifecycle |
| Librarian circulation | Issue/return, overdue tracking and fine handling | End-to-end loan/fine flow |
| Reservation queue | FIFO allocation, pickup hold, pickup fulfillment into a loan | Full reservation lifecycle |
| Librarian member directory | Live active student lookup and borrowing counts | Privacy/access checks |
| Entry-slot administration | Create, open, close and cancel future slots | Timezone/capacity checks |
| Administrator dashboard | Live counts, borrowing trend, category distribution and recent audit events | Validate aggregation against records |
| Audit logs | Real mutation events and staff/admin query | Confirm audit coverage |
| System settings | Persistent loan duration and daily fine rate | Confirm settings affect new transactions |
| Demo data | Idempotent seed script for library, books, copies and future slots | Run once in development DB |
| Documentation | README, API contract, account provisioning and demo-data guide updated | Final code/documentation consistency review |

Implementation status means code has been added; it does not mean the final integrated version has passed the release test suite.

## 3. Remaining release work

1. Finish any remaining UI/API gaps and ensure every role has working navigation.
2. Review all new backend and frontend changes for API contract mismatches and React lint issues.
3. Complete backend and frontend regression tests after feature work is frozen.
4. Seed the development database with demonstration catalogue records and create student accounts through the UI.
5. Execute the full student → librarian → reception → administrator demonstration sequence.
6. Review security boundaries, audit coverage, error handling, setup instructions and known limitations.
7. Freeze features; only fix release-blocking defects before submission.

## 6. Security review findings

- Current session authentication uses HttpOnly cookies and a strict CORS allowlist, with SameSite=Lax by default.
- A dedicated CSRF-token mechanism is not implemented. Do not deploy this academic branch for real institutional use until CSRF protection is added and HTTPS-only Secure cookies are configured (`SESSION_COOKIE_SECURE=1`).
- The current application is an academic demonstrator; production deployment also requires institutional privacy/security review, monitoring, backups and operational ownership.

## 4. Quality and safety gates

- Never commit `.env`, Atlas credentials, passwords or private keys.
- Use separate development and test databases. Do not run destructive tests against development or production data.
- Derive user identity and role from authenticated server-side state.
- Enforce slot capacity atomically in MongoDB.
- Preserve physical-copy and loan state consistency through issue, return and reservation pickup.
- Never display sample metrics as live system data.
- Keep `main` unchanged until review and explicit merge approval.
- A feature is release-ready only after its executable tests and end-to-end workflow pass.

## 5. Academic pilot limitations

This is an academic demonstrator, not an approved institutional production deployment. A real SRH pilot additionally requires institutional ownership, privacy/security review, production hosting, monitoring, backups and recovery, accessibility checks, support ownership and any required integration approvals.
