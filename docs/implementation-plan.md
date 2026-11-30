# Implementation and Release Status

**Academic delivery target:** Tuesday, 1 December 2026  
**Release-candidate branch:** `integration-full-lms`  
**Status reviewed:** 30 November 2026

## 1. Implementation scope

The integration branch contains the complete academic-demonstrator workflows for four roles:

- **Student:** registration/login, catalogue search and details, borrowing history, fines, book reservations, and library entry-slot booking/cancellation.
- **Reception:** entry-slot roster, student check-in/no-show recording, and cash fine payments.
- **Librarian:** catalogue and physical-copy management, member lookup, entry-slot administration, issue/return, reservation queue allocation and pickup, overdue fine assessment, and waiver handling.
- **Administrator:** live dashboard, staff account creation and status management, password reset, activity logs, and system settings.

The stack is React/Vite, Flask/Python, MongoDB Atlas through PyMongo, and a REST/JSON API. Backend code is organized into models, repositories, services, and routes. The browser communicates with Flask and does not connect directly to MongoDB.

## 2. Automated verification completed

The current branch head is `950bca93a5e0a8820940f475db40f1be1722ee8e`.

| Check | Result | Evidence |
|---|---|---|
| Backend automated tests | **Passed: 66 tests** | GitHub Actions run on the current branch head, 29 Nov 2026 |
| Frontend ESLint | **Passed** | GitHub Actions frontend checks, commit `fd5fdc11` |
| Frontend production build | **Passed** | Same frontend checks, commit `fd5fdc11` |

The seven commits after `fd5fdc11` changed backend tests and documentation only; no frontend source or workflow files changed after the successful frontend check. The backend test workflow was also successful on the current branch head.

Automated CI results do not replace a manual browser-based end-to-end demonstration.

## 3. Final manual verification still required

Before submission, use a separate development database and verify:

1. Student registration, login, session restoration and logout.
2. Student catalogue search, availability, entry booking and cancellation.
3. Librarian creation/editing of titles and copies, issue and return.
4. Reservation queue order, allocation, pickup, and expiry.
5. Fine assessment, partial/full cash payment, and waiver.
6. Reception check-in/no-show and cash payment.
7. Administrator staff creation, activation/deactivation, password reset, audit logs and settings.
8. Correct access restrictions when a user attempts to open another role's pages or endpoints.

The demonstration seeder is additive and idempotent. It creates one demo location, ten computer-science titles, twenty copies and six future entry slots. It does not create user accounts. Run it only after confirming that the local environment points to the development database. Create student accounts through the registration page.

## 4. Security and operational limitations

- Passwords are stored as Werkzeug password hashes.
- Session authentication uses HttpOnly cookies; role authorization is enforced by the backend.
- CORS uses an explicit origin allowlist. Member-facing responses do not expose password hashes.
- A dedicated CSRF-token mechanism is not implemented. Do not deploy this academic branch for real institutional use until CSRF protection is added and HTTPS-only Secure cookies are configured (`SESSION_COOKIE_SECURE=1`).
- Reservation pickup-hold expiry is handled lazily when relevant reservation endpoints are used; there is no background scheduler.
- Cash payments are recorded in the system; no external payment gateway is integrated.
- The system is an academic demonstrator, not an approved institutional production deployment. A real pilot requires institutional privacy/security review, production hosting, monitoring, backups and recovery, accessibility checks, and operational ownership.

## 5. Release rules

- Keep `main` and the original feature branches unchanged until the team explicitly reviews and approves integration.
- Never commit `.env`, Atlas credentials, passwords or private keys.
- Use separate development and test databases. Do not run destructive tests against development or production data.
- After the manual verification sequence, freeze features and make only release-blocking fixes.
- The final project report must describe implemented and verified behavior accurately and must identify the limitations above.
