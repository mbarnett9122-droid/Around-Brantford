# Around Brantford — Powered by LocalLaunch

Independent community platform for Brantford and surrounding communities.

## First application build
- Public homepage, local stories, events and business directory
- Member registration and login
- Member submissions for stories, events and business listings
- Private moderation queue with approve/reject actions
- Advertising information page
- PostgreSQL support, with SQLite for local development
- Docker and Render deployment configuration

## Run locally
1. Install Python 3.12.
2. Create and activate a virtual environment: `python -m venv .venv`
3. Install dependencies: `pip install -r requirements.txt`
4. Set `SESSION_SECRET` to a long random value.
5. Set `ADMIN_EMAIL` and `ADMIN_PASSWORD` (at least 12 characters).
6. Run `uvicorn main:app --reload`.
7. Open http://127.0.0.1:8000.

## Deployment
The Render Blueprint describes a web service. A persistent PostgreSQL database must be provisioned separately and its connection string supplied as the secret `DATABASE_URL`. The initial administrator email and password must also be supplied as secret environment variables. Deployment requires the repository owner to connect the GitHub repository to a hosting account and configure those secrets. Review the provider's current pricing, storage persistence, backup and free-tier limits before relying on it.

## Production launch checklist
This is an initial MVP and has not yet undergone a production security review. Before accepting public users, add email verification, password reset, CSRF protection, rate limiting, abuse reporting, privacy and terms pages, backups, moderation audit logs, spam controls and a secure admin bootstrap flow. Configure a strong `SESSION_SECRET`, use HTTPS and keep all secrets out of Git. Do not reuse passwords.

No user-generated stories, events or businesses are pre-populated. No audience, advertiser or traffic claims are made.
