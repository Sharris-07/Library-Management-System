# Account provisioning and login

## Account roles

The application uses four roles: `STUDENT`, `RECEPTION`, `LIBRARIAN`, and `ADMIN`.

- Public registration always creates a `STUDENT`. A submitted role field is ignored.
- An administrator creates `LIBRARIAN` and `RECEPTION` accounts through the protected administrator user-management page.
- The initial administrator is created once from the backend operator's local terminal.

## Create the first administrator

Run these commands from the repository root after configuring `.env` with the MongoDB connection and Flask secret:

```powershell
..venv\Scripts\Activate.ps1
python -m backend.create_admin
```

The command prompts for the administrator's name, email, and password without echoing the password. Use a password of at least 12 characters. It refuses to create an administrator if an ADMIN account already exists. It does not print or store the password in the repository.

After creation, open the normal application login page and sign in using that administrator email and password. The administrator dashboard will open automatically.

## Create librarian accounts

1. Sign in as an administrator at the normal `/login` page.
2. Open **User Management** from the administrator navigation.
3. Select **Add Staff Account**.
4. Enter the staff member's full name, email, an initial password of at least 12 characters, and select **Librarian**.
5. Give the initial password to the staff member through a secure channel.
6. The librarian opens the same `/login` page and signs in with their own email and password. The application routes them to the librarian dashboard based on their stored role.

The same process can create Reception accounts.

## Account access controls

- Administrators can view all accounts and activate/deactivate staff accounts.
- A deactivated account cannot log in. Existing sessions are also rejected on the next authenticated request.
- Public registration cannot create staff or administrator accounts.
- The administrator API never returns password hashes.
- The last active administrator cannot be deactivated, and an administrator cannot deactivate their own account.
- Administrator creation is intentionally not exposed through the public API or staff-management page.

## API endpoints

| Method | Endpoint | Access | Purpose |
|---|---|---|---|
| GET | `/api/users` | ADMIN | List accounts |
| POST | `/api/users/staff` | ADMIN | Create LIBRARIAN or RECEPTION |
| PATCH | `/api/users/{id}/status` | ADMIN | Activate/deactivate an account |
| POST | `/api/users/{id}/password` | ADMIN | Reset a non-admin account password (minimum 12 characters) |
| POST | `/api/auth/login` | Public | Sign in for every role |
| POST | `/api/auth/logout` | Authenticated | End the session |
| GET | `/api/auth/me` | Authenticated | Restore current session |

Passwords are hashed before storage. Sessions use the Flask session cookie configured by the backend.
