# NIRMAANOPS — Deployment Guide

## Option 1: Docker Compose (Recommended — PostgreSQL 16)

1. Copy `.env.example` to `.env` and set strong random values for:
   - `POSTGRES_PASSWORD`
   - `JWT_SECRET` (generate with `python -c "import secrets; print(secrets.token_urlsafe(48))"`)
   - `CORS_ORIGINS` (your production frontend domain)
   - `ENVIRONMENT=production`
2. Build and start the stack:
   ```bash
   docker compose up -d --build
   ```
3. The backend container automatically executes:
   - `alembic upgrade head` (applies all 41 tables, constraints, and indexes to PostgreSQL 16)
   - `python -m app.seed.demo_data --if-empty`
   - `uvicorn app.main:app --host 0.0.0.0 --port 8000`
4. Verify:
   - `GET /api/v1/health` returns `"database_dialect": "postgresql"`

## Option 2: Local Zero-Docker Deployment

Use `DATABASE_URL=sqlite:///./nirmaanops.db` in `backend/.env` (or default). Run `alembic upgrade head`, seed via `python -m app.seed.demo_data --if-empty`, start FastAPI on port `8000`, and start Next.js on port `3000`.

## Security Checklist Before Production

- Set `ENVIRONMENT=production` so secure cookie flags (`Secure; HttpOnly; SameSite=Lax`) activate and startup enforces non-empty `JWT_SECRET`.
- Terminate TLS (HTTPS/WSS) at Nginx / Caddy / Cloudflare ahead of ports `3000` and `8000`.
- Disable or remove demo seeding (`--if-empty`) and restrict `POST /api/v1/admin/reset-demo` in production.
- Back up PostgreSQL volume (`pgdata`) daily.
