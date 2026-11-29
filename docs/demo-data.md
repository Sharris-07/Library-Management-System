# Demonstration Data

## Purpose

`python -m backend.seed_demo_data` creates a small, repeatable dataset for a local LMS demonstration.

## Records created

- One active demonstration library location: `LMS-DEMO`.
- Ten computer science and software engineering catalogue titles.
- Two available physical copies per title (20 copies total).
- Six future entry-booking slots across the next three calendar days, each with a capacity of 30.

## Safety and repeatability

- The seeder is additive and idempotent. Running it again does not duplicate its location, titles, copies or slots.
- It does not delete, overwrite or reset existing records.
- It does not create administrator, librarian, reception or student accounts.
- Create student accounts through the public registration page and staff accounts through the administrator interface.
- The demonstration library address is descriptive placeholder data, not a physical street address.

## Suggested manual demonstration sequence

1. Create two or more student accounts through registration.
2. As a student, reserve one of the future entry slots.
3. As Reception, open that slot and check the student in during its scheduled time.
4. As a librarian, issue both physical copies of one title to students.
5. As another student, reserve that unavailable title.
6. As a librarian, allocate the next reservation and complete pickup to create a real loan.
7. Return a book and, where it is overdue, assess and record a fine.
8. As Reception, record a cash payment against an outstanding fine.

Use separate test accounts and the development database for this demonstration.
