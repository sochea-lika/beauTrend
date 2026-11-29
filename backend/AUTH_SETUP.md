# BeautyTrend account sign-in

Users register and sign in with an email address and password. User records
and sessions are stored in Railway PostgreSQL. The backend creates the
`app_users` and `app_sessions` tables when an account is first registered or
the login API is first called. Passwords are stored as salted PBKDF2-HMAC-SHA256
hashes; session tokens are random and only their SHA-256 hashes are stored.

## Required Railway configuration

The backend service needs `DATABASE_URL` pointing to the Railway PostgreSQL
database and `CORS_ORIGINS` containing the frontend origin, for example:

```text
CORS_ORIGINS=https://beautrend.up.railway.app
```

The frontend service needs `VITE_API_URL` set to the public backend URL, for
example `https://beautrend-production.up.railway.app`.

## Local development

Set `DATABASE_URL` and `CORS_ORIGINS=http://localhost:5173` for the backend.
Run the API on port 8000, then run Vite on port 5173 with
`VITE_API_URL=http://localhost:8000`.

Password reset is not implemented yet. Users who forget their password need
to contact the site owner.
