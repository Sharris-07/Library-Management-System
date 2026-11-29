# Implemented API Documentation

**Base path:** `/api`  
**Transport:** JSON over HTTP; timestamps are ISO-8601. MongoDB ObjectIds are returned as string IDs.  
**Authentication:** Flask session cookie with credentialed CORS. All authorization is enforced by Flask role decorators; frontend route guards are only a usability layer.

## Roles

- `STUDENT` — own loans, fines, reservations and entry bookings; catalogue browsing.
- `RECEPTION` — member lookup, entry attendance and cash fine payments.
- `LIBRARIAN` — catalogue, circulation, reservation allocation/pickup, fines and entry-slot administration.
- `ADMIN` — all administrator operations, staff provisioning and system settings.

## Authentication

| Method | Path | Access | Purpose |
|---|---|---|---|
| GET | `/health` | Public | Backend/database health |
| POST | `/auth/register` | Public | Create a STUDENT account |
| POST | `/auth/login` | Public | Sign in for all roles |
| POST | `/auth/logout` | Authenticated | End session |
| GET | `/auth/me` | Authenticated | Return safe current-user profile |

Public registration cannot assign a staff or administrator role. Staff accounts are provisioned by an administrator.

## Catalogue and locations

| Method | Path | Access | Purpose |
|---|---|---|---|
| GET | `/books` | Public | Browse/search catalogue; supports `q`, `category`, `limit`, `offset` |
| GET | `/books/{book_id}` | Public | Book details, physical copies and availability |
| POST | `/books` | LIBRARIAN, ADMIN | Create catalogue title |
| PATCH | `/books/{book_id}` | LIBRARIAN, ADMIN | Update title metadata without changing copy/loan history |
| POST | `/books/{book_id}/copies` | LIBRARIAN, ADMIN | Register physical copy |
| GET | `/libraries` | Public | List active library locations |

## Library entry booking

| Method | Path | Access | Purpose |
|---|---|---|---|
| GET | `/entry-slots` | Public | List future open slots |
| GET | `/entry-slots/manage` | RECEPTION, LIBRARIAN, ADMIN | Staff schedule view |
| GET | `/entry-slots/{slot_id}/bookings` | RECEPTION, LIBRARIAN, ADMIN | Slot roster with safe student details |
| POST | `/entry-slots` | LIBRARIAN, ADMIN | Create future slot |
| PATCH | `/entry-slots/{slot_id}/status` | LIBRARIAN, ADMIN | Open, close or cancel future slot |
| POST | `/entry-slots/{slot_id}/bookings` | STUDENT | Book slot |
| GET | `/my/bookings` | STUDENT | Own booking history |
| POST | `/bookings/{booking_id}/cancel` | STUDENT (owner) | Cancel confirmed booking before start |
| POST | `/bookings/{booking_id}/check-in` | RECEPTION, LIBRARIAN, ADMIN | Check in during slot |
| POST | `/bookings/{booking_id}/no-show` | RECEPTION, LIBRARIAN, ADMIN | Record no-show after slot ends |

Slot capacity is claimed atomically in MongoDB. Duplicate confirmed bookings and over-capacity bookings are rejected.

## Circulation and reservations

| Method | Path | Access | Purpose |
|---|---|---|---|
| POST | `/loans/issue` | LIBRARIAN, ADMIN | Issue available physical copy to active student |
| POST | `/loans/{loan_id}/return` | LIBRARIAN, ADMIN | Record return and restore copy availability |
| GET | `/loans` | RECEPTION, LIBRARIAN, ADMIN | List loans; optional `status=ACTIVE` or `RETURNED` |
| GET | `/my/loans` | STUDENT | Own loan history |
| POST | `/books/{book_id}/reservations` | STUDENT | Join queue when all copies are unavailable |
| GET | `/my/reservations` | STUDENT | Own reservation history, including book title |
| POST | `/reservations/{reservation_id}/cancel` | STUDENT (owner) | Cancel a waiting or unexpired ready reservation; an overdue pickup hold is first marked EXPIRED and its copy is released |
| GET | `/books/{book_id}/reservations` | RECEPTION, LIBRARIAN, ADMIN | View active FIFO queue and allocated reservations |
| POST | `/books/{book_id}/reservations/allocate-next` | LIBRARIAN, ADMIN | Allocate available copy to oldest waiting reservation |
| POST | `/reservations/{reservation_id}/fulfill` | LIBRARIAN, ADMIN | Complete pickup, create loan and mark reservation fulfilled |

Ready-for-pickup reservations have a three-day hold. Expired holds are marked `EXPIRED` and their copies are released when the student history, staff queue, next-allocation, cancellation or pickup action is requested. Allocation to the next waiting member is a staff action.

## Fines and payments

| Method | Path | Access | Purpose |
|---|---|---|---|
| POST | `/loans/{loan_id}/fine` | LIBRARIAN, ADMIN | Assess overdue fine after return |
| GET | `/my/fines` | STUDENT | Own fine balances |
| GET | `/fines` | RECEPTION, LIBRARIAN, ADMIN | List fines; optional status filter |
| POST | `/fines/{fine_id}/payments` | RECEPTION, LIBRARIAN, ADMIN | Record cash payment in integer cents |
| GET | `/fines/{fine_id}/payments` | RECEPTION, LIBRARIAN, ADMIN | Payment history |
| POST | `/fines/{fine_id}/waive` | LIBRARIAN, ADMIN | Waive outstanding balance with reason |

Payment requests require an idempotency key and cannot exceed the outstanding balance. No online payment gateway is connected.

## Users, audit and settings

| Method | Path | Access | Purpose |
|---|---|---|---|
| GET | `/users` | ADMIN | List/filter all accounts |
| POST | `/users/staff` | ADMIN | Create LIBRARIAN or RECEPTION account |
| PATCH | `/users/{user_id}/status` | ADMIN | Activate/deactivate account |
| POST | `/users/{user_id}/password` | ADMIN | Reset a non-admin account password (minimum 12 characters) |
| GET | `/members` | RECEPTION, LIBRARIAN, ADMIN | Search active student accounts; safe fields only |
| GET | `/audit-logs` | LIBRARIAN, ADMIN | Search recent audit events; filters include action, entity type, actor and limit |
| GET | `/system-settings` | ADMIN | Read borrowing policy |
| PUT | `/system-settings` | ADMIN | Save loan duration and daily fine rate |

System settings currently include loan period (1–90 days) and daily fine rate (€0.00–€100.00). The maximum active-loan count remains fixed in application policy.

## Error handling and security

- `400` invalid input, `401` unauthenticated, `403` role denied, `404` missing record, `409` business-rule conflict, `500` unexpected server failure.
- Error bodies use an `error` field. Successful mutation responses generally include a message and the affected resource.
- Password hashes, session secrets and MongoDB credentials are never returned by API responses.
- Audit events record successful supported mutations and failed login attempts without storing passwords or request bodies.
- The API does not expose a public endpoint for creating ADMIN accounts.

## Known limitations

- Catalogue metadata can be edited. Archiving/deleting titles and withdrawing individual physical copies are not yet exposed.
- Existing account roles cannot be changed. Administrator passwords must be changed through the administrator account recovery process.
- Reservation pickup is completed by librarian action; no automatic reservation allocation occurs on return.
- Entry booking reserves an arrival window, not a seat or live occupancy.
- Payment collection is cash-recording only; there is no payment provider integration.