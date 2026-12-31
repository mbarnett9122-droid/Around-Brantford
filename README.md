# Around Brantford

A community website powered by LocalLaunch.

## Features
- Community stories and local events
- Business directory submissions
- Member accounts
- Submission moderation before publication
- Advertising information and contact
- Responsive layout

## Deploy
Connect this repository to Render as a Python web service. Build command: `pip install -r requirements.txt`. Start command: `gunicorn app:app`.

## Launch limitations
This is an early MVP, not a hardened production release. SQLite is stored on the service filesystem and may be reset by redeploys or instance replacement on free hosting. Do not rely on it for permanent records until persistent database storage is configured. Admin access currently grants admin status to an account registering with the configured `ADMIN_EMAIL`; email verification and stronger admin bootstrap controls are required before broad public launch. CSRF protection, rate limiting, password reset, email verification and database migrations are also required before production use.

Set a strong `SECRET_KEY` in the hosting environment. Initial admin email: `locallaunch519@gmail.com`.
