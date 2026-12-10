# Deploy SecureVault on Vercel with Neon

This repository serves the React app and FastAPI API from one Vercel project and one origin. Backend code and Alembic files live in `backend/`. The Vite production build is written to `backend/app/static`, which FastAPI serves at `/ui/`. The API remains at `/auth` and `/vault`.

## Vercel project settings

1. Set **Root Directory** to the repository root. Do not set it to `frontend/`; that deploys only the Vite app and leaves the API routes unavailable.
2. Keep the project connected to this repository and redeploy after pushing the deployment changes.
3. Add these environment variables in Vercel for Production (and Preview if you use it):
   - `DATABASE_URL`: the Neon connection string. Prefer Neon’s pooled connection string for Vercel functions.
   - `JWT_SECRET_KEY`: a stable random secret with at least 32 characters. Keep the same value between deployments.
   - `EXPECTED_DATABASE_NAME`: set this to `neondb` for the Neon database you are using. The code default is `Vault_db`, and Vercel does not read your local `.env` file.

Do not commit `.env` or paste these values into chat. Vercel’s environment variables override values from a local `.env` file.

## Database setup

Run `alembic -c backend/alembic.ini upgrade head` once against the intended Neon database before first use. The application checks that the configured database name matches `EXPECTED_DATABASE_NAME` and that the `securevault` schema has been migrated. Do not create a second Neon database for a redeploy if you need to keep existing accounts and vault items; continue using the same database URL.

## URLs to check after deployment

- `/` redirects to `/ui/`.
- `/health` returns JSON when the database is reachable.
- `/auth/login` and `/vault/items` are served by the same FastAPI deployment as `/ui/`.

If `/auth/login` returns an HTML 404 page, check that the Vercel project Root Directory is the repository root and that the deployment used the latest commit.
