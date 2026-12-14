# Vercel and Neon

[Overview](../README.md) · [Local setup](DEVELOPMENT.md#local-setup) · [Live dashboard](https://hvia-abosetta.vercel.app/)

Vercel serves the React build and routes the protected API to FastAPI. The hosted application uses a dedicated Neon PostgreSQL database with generated data. Keep all operational data in a separate environment.

## 1. Prepare an isolated database

1. In the [Neon console](https://console.neon.tech/), create a **new Free project** for the showcase. Use a region near the web service. The local verification used PostgreSQL 17. Choose a new empty database on its own branch. Never reuse the operator database.
2. In **Connect**, select the intended database, branch and role. Save a direct URL for administrative commands and a pooled URL for the application in your secret manager. Preserve the TLS options. Consult [Neon's connection guide](https://neon.com/docs/connect/connect-from-any-app) and [pooling reference](https://neon.com/docs/connect/connection-pooling).
3. Confirm the selected plan and included resources before continuing. This project uses the free tier.

The application uses psycopg 3, SQLAlchemy NullPool, repeatable reads and disabled automatic prepared statements. Production requires PostgreSQL and a TLS setting of `require`, `verify-ca` or `verify-full`. Prefer certificate verification when supported. Keep the hostname and any required channel binding options from the connection dialog.

## 2. Migrate and initialize once

Run from the release checkout in a new trusted PowerShell session with the environment installed as described in the [setup guide](DEVELOPMENT.md#local-setup). Verify the database selection before executing any migration. Keep the direct URL out of command history. This example prompts for it with hidden input.

```powershell
$env:APP_ENV = "production"
$env:APP_MODE = "showcase"
$secret = Read-Host "Direct Neon URL for the empty showcase" -AsSecureString
$env:DATABASE_URL = [System.Net.NetworkCredential]::new("", $secret).Password
try {
    .venv/Scripts/python -m alembic upgrade head
    if ($LASTEXITCODE) { throw "Migration failed" }
    .venv/Scripts/python -m alembic check
    if ($LASTEXITCODE) { throw "Schema check failed" }
    .venv/Scripts/python -m server.cli showcase
    if ($LASTEXITCODE) { throw "Showcase initialization failed" }
} finally {
    Remove-Item Env:DATABASE_URL, Env:APP_MODE, Env:APP_ENV
    Remove-Variable secret
}
```

The command generates synthetic records in memory. A fresh PostgreSQL installation prompts for a strong unique password for **admin**. Use 14–256 characters. Ensure your local session has no inherited ADMIN_PASSWORD unless intentionally provided from a secret manager. Save this password privately. An existing matching seed and account are retained. Any different reporting dataset or pre-existing account in an uninitialized warehouse stops seeding. The showcase disables file imports, checks the seed digest and provenance on reporting requests, and cannot reset the existing administrator through the initialization command.

For least privilege, use a separate runtime role with CONNECT on this database, USAGE on the schema, SELECT on accounts and reporting tables, and SELECT, INSERT and DELETE on sessions. Keep schema ownership and loading permissions with the migration role. Recheck grants after adding tables. The service does not need an administrator password environment variable. There are no HTTP routes for changing accounts or loading data.

## 3. Deploy the application

1. In the intended Vercel team, connect the private GitHub repository at its root. Use the Other preset. The production branch is `main`. GitHub Actions runs the verification suite independently of Vercel.
2. In **Production** set `APP_ENV=production` and `APP_MODE=showcase`. Store `DATABASE_URL` as a sensitive variable using the pooled Neon connection for a restricted role, with `sslmode=verify-full`. The role needs SELECT on the warehouse and accounts, with SELECT, INSERT and DELETE on sessions. Never use a browser-facing variable for this value. Preview deployments have no production database access.
3. Deploy after setting the variables. [vercel.json](../vercel.json) runs the locked frontend install and Vite build, publishes only `web/dist` as static assets, and routes `/api/*` and `/health` to [the Python entry point](../api/index.py). A deployment does not migrate or seed the database.
4. Verify [health](https://hvia-abosetta.vercel.app/health), unauthenticated denial on `/api/report`, sign-in, `synthetic: true` in the quality response, a refreshed deep link and session revocation after logout. Use the project's own origin for a separate deployment.

## 4. Updates and recovery

Keep a recoverable database backup before any upgrade. Apply compatible migrations separately to the dedicated database and confirm grants. The runtime has no disk requirement. If a synthetic release changes the fixture digest, prepare a **new empty database** and verify it before switching the service secret. Keep the previous database until the new revision passes checks. Do not use a destructive reset to bypass the guard.

A 503 can mean an uninitialized account, incorrect dataset or stale pipeline. Check configuration and the migration head against the intended branch. A 401 after login can indicate the wrong host or an HTTP origin receiving a Secure cookie. Revert code with a normal reviewed commit and a compatible database version. Rotate any exposed secrets immediately.

## Local PostgreSQL with Docker

Use Docker Desktop or Docker Engine with Compose. In a fresh checkout, supply a unique local database password through your shell. Retain that secret for future use with the same volume.

```powershell
$env:APP_MODE = "showcase"
$env:POSTGRES_PASSWORD = [guid]::NewGuid().ToString("N")
docker compose up --build -d
docker compose exec app python -m alembic check
docker compose exec app python -m server.cli showcase
```

Wait for Compose to finish starting the API before checking migrations. The first PostgreSQL showcase initializer prompts for a new operator password. Use 14–256 characters. Open [the Compose service](http://127.0.0.1:8080) as **admin**. Stop with `docker compose down`. Compose keeps PostgreSQL internal and uses development cookies on loopback. The production image expects a TLS PostgreSQL connection and HTTPS at the edge.
