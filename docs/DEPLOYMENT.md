# Deployment Guide

Repository: [github.com/arifshekh291172-web/NIRMAANOPS](https://github.com/arifshekh291172-web/NIRMAANOPS)

## Option 1: Render Blueprint (Managed PostgreSQL + FastAPI + Next.js)

1. Open the one-click Blueprint link:
   [Deploy to Render](https://render.com/deploy?repo=https://github.com/arifshekh291172-web/NIRMAANOPS)
   (Reads [`render.yaml`](../render.yaml) to provision `nirmaanops-db`, `nirmaanops-api`, and `nirmaanops-web`.)
2. Once both web services are created, copy their generated `*.onrender.com` URLs into Environment Variables:
   - **`nirmaanops-api`**
     - `CORS_ORIGINS`: `https://<your-web-service>.onrender.com` (no trailing slash)
     - `GEMINI_API_KEY`: optional key from [Google AI Studio](https://aistudio.google.com/app/apikey)
   - **`nirmaanops-web`**
     - `NEXT_PUBLIC_API_URL`: `https://<your-api-service>.onrender.com/api/v1`
     - `NEXT_PUBLIC_WS_URL`: `wss://<your-api-service>.onrender.com/ws/control-tower`
3. Trigger **Manual Deploy → Clear build cache & deploy** on `nirmaanops-web` so Next.js bakes the production `NEXT_PUBLIC_*` values.
4. Verify:
   - API health: `https://<your-api-service>.onrender.com/api/v1/health` reports `"database_dialect": "postgresql"`
   - Swagger docs: `https://<your-api-service>.onrender.com/docs`
   - Web app: `https://<your-web-service>.onrender.com`

> Free Render web services sleep after 15 minutes of inactivity (~30–50s cold start), and free PostgreSQL instances expire after 30 days.

## Option 2: Docker Compose (PostgreSQL 16)

1. Copy [`.env.example`](../.env.example) to `.env` and replace `POSTGRES_PASSWORD` and `JWT_SECRET` (`python -c "import secrets; print(secrets.token_urlsafe(48))"`).
2. Run:
   ```bash
   docker compose up -d --build
   ```
3. Backend runs `alembic upgrade head`, seeds if empty, and starts Uvicorn on port `8000`; frontend runs on port `3000`.

## Option 3: Local Zero-Docker

Use `DATABASE_URL=sqlite:///./nirmaanops.db` (default), run `start_nirmaanops.bat` on Windows, or start FastAPI and Next.js manually from [README.md](../README.md).

## Production Security Checklist

- Keep `ENVIRONMENT=production` so secure cookies activate and missing `JWT_SECRET` fails fast.
- Rotate any API keys immediately if they were ever shared or saved in tracked files.
- Upgrade `next` past `15.1.6` to the latest patched 15.x release before opening to public users.
- Restrict or disable `POST /api/v1/admin/reset-demo` in production deployments.
