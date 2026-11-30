# Public demo deployment (Render + MongoDB Atlas)

This project can be deployed as one same-origin Flask web service. Flask serves
the built React application and the `/api` endpoints from the same HTTPS
origin. This avoids cross-site session-cookie configuration.

## Before deployment

1. Create a **separate MongoDB Atlas database** named
   `library_management_demo`. Do not point the public demo at a personal or
   development database.
2. Create a dedicated Atlas database user for this application. Grant access
   only to the `library_management_demo` database (read/write); do not use an
   Atlas project owner account.
3. Configure the Atlas network access list. Render free services do not provide
   a stable outbound IP address, so an Atlas allow-list entry may need to permit
   connections from `0.0.0.0/0`. This makes the database endpoint network-
   reachable from the internet; access still requires the dedicated database
   credentials. Use a strong unique password and restrict the database user's
   privileges to the demo database. Never commit the URI.
4. Push the `integration-full-lms` branch to GitHub.

## Create the Render service

1. Sign in to Render and choose **New → Blueprint**.
2. Connect the public GitHub repository
   `Sharris-07/Library-Management-System`.
3. Select branch `integration-full-lms` and let Render read `render.yaml`.
4. When prompted, set `MONGODB_URI` to the Atlas connection string for the
   dedicated demo database user. Keep it secret.
5. Create the service. Render will install Python dependencies, install the
   frontend dependencies, build React, and start Gunicorn.
6. Wait for the deployment to become live. The health check is
   `/api/health`; a healthy response reports the database as connected.
7. Open the Render URL. React pages and API requests should share the same
   HTTPS origin.

## Initialize demo data and administrator

Do not run the seed script against the development database by accident.

On a trusted local machine, create a temporary deployment environment file
outside the repository (or temporarily set environment variables in the
terminal) using the **demo** Atlas URI and:

```text
MONGODB_DB_NAME=library_management_demo
```

With the repository's virtual environment activated and those demo-only
environment variables set, run:

```powershell
python -m backend.seed_demo_data
python -m backend.create_admin
```

The seeder is additive and idempotent. The admin command prompts for the
administrator's name, email and password. Use a unique demonstration password.
Do not reuse a personal password. Do not share administrator credentials in
the public repository or in public group messages.

After initialization, remove the temporary environment variables/file.
Registration on the public website creates student accounts only; staff
accounts must be created by an administrator.

## Post-deployment verification

- Open the public URL in a private/incognito browser window.
- Register a test student and log in.
- Verify catalogue browsing and entry-slot availability.
- Verify login persists on refresh and logout clears the session.
- Verify student users cannot access staff/admin operations.
- Verify the health endpoint reports the database as connected.
- Test one librarian/reception/admin workflow with designated team testers.
- Check Render logs for startup errors; do not expose secrets in screenshots.

## Free-tier and security limitations

- Render free web services may spin down after inactivity; the first request
  after idle time can be slow. Free-tier availability and limits can change.
- This is an academic demonstration, not a production library service.
- The application currently does not implement dedicated CSRF token
  protection. Same-origin hosting reduces cross-site complexity but does not
  replace CSRF protection. Do not use real personal data or real payments.
- Use only synthetic demo accounts and data. Avoid uploading sensitive
  information.
- Free hosting is not a guaranteed SLA, and the demo may be unavailable or
  resource-limited.
