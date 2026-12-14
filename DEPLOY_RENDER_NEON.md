# HVIA abosetta on Render and Neon

The showcase uses one Docker Web Service, one dedicated Neon PostgreSQL database and one HTTPS origin for the React application and FastAPI. Only the sign-in page, assets and health status are public. The operator demonstrates the application while signed in. Never share the operator password in the repository or post real exports to this service.

## 1. Prepare an isolated database

1. In the [Neon console](https://console.neon.tech/), create a **new Free project** for the showcase. Use a region near the web service. The local verification used PostgreSQL 17. Choose a new empty database on its own branch. Never reuse the operator database.
2. In **Connect**, select the intended database, branch and role. Save a direct URL for administrative commands and a pooled URL for the application in your secret manager. Preserve the TLS options. Consult [Neon's connection guide](https://neon.com/docs/connect/connect-from-any-app) and [pooling reference](https://neon.com/docs/connect/connection-pooling).
3. Confirm both dashboards still show Free with no paid upgrade, card requirement or extra resource. Stop if a billable choice is required. Check [Neon pricing](https://neon.com/pricing) and [Render Free limits](https://render.com/docs/free) before provisioning.

The application uses psycopg 3, SQLAlchemy NullPool, repeatable reads and disabled automatic prepared statements. Production requires PostgreSQL and a TLS setting of `require`, `verify-ca` or `verify-full`. Prefer certificate verification when supported. Keep the hostname and any required channel binding options from the connection dialog.

## 2. Migrate and initialize once

Run from the release checkout in a new trusted PowerShell session with the environment installed as described in the [README](README.md). Verify the database selection before executing any migration. Keep the direct URL out of command history. This example prompts for it with hidden input.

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

## 3. Create the Render service

1. Confirm main contains the reviewed [Blueprint](render.yaml), [Dockerfile](Dockerfile) and a successful [CI run](https://github.com/morad-elnahla/HVIA-abosetta/actions).
2. Open [New Blueprint for HVIA-abosetta](https://dashboard.render.com/blueprint/new?repo=https://github.com/morad-elnahla/HVIA-abosetta). Authorize the Render GitHub app for this repository only. Choose **main**, root `render.yaml`, and a new Blueprint name. Avoid connecting any existing service with a matching name.
3. In the initial setup prompt for **DATABASE_URL**, enter the **pooled** Neon URL for the dedicated database. Render prompts for this value via `sync: false`. Keep it in Render's environment settings. Subsequent rotations must be applied in the Dashboard.
4. Review the plan before clicking **Apply**. Expect exactly one Free web service with Docker runtime, no disk, no Render Postgres, no background workers and no paid pre-deploy command. Cancel if the proposed changes affect any other service or introduce charges.
5. Wait for a successful deployment and use the HTTPS hostname shown by Render. Verify the deployed revision. Automatic deployments are gated by CI checks on main.

The [Blueprint specification](https://render.com/docs/blueprint-spec) defines service fields. The build installs the Node lockfile, compiles Vite assets and copies the result into the Python runtime. The application runs as a non-root user and listens on `0.0.0.0:$PORT`. Render terminates HTTPS. Startup neither migrates nor imports data. The Free service can sleep after inactivity. A slow first request can include both service and database wake-up time.

| Setting | Where | Value or purpose |
|---|---|---|
| APP_ENV | Blueprint | production, secure cookies and TLS database requirement |
| APP_MODE | Blueprint | showcase, generated data only and authenticated reports |
| DATABASE_URL | Render secret | Pooled database URL supplied during setup |
| PORT | Render | Platform HTTP listener port |
| POSTGRES_PASSWORD | Local Compose only | Password for the isolated local PostgreSQL volume |
| ADMIN_PASSWORD | Optional one-time seed environment | Alternative to the interactive prompt on a trusted machine |

Other modes remain separate. The `demo` tour has no database and no reporting access. The `private` mode supports deliberate operator imports in a different environment. Never point a public service at that environment.

## 4. Verify before sharing

- Open the actual HTTPS URL and check `/health` returns 200 with an ok response. The showcase requires a matching seed, current pipeline and account. See [Render health checks](https://render.com/docs/health-checks).
- In a new browser session, verify `/api/report` returns 401 and the dashboard requires login. Sign in privately and inspect `/api/views/quality`. Confirm `synthetic` is true and the data matches the generated fixture.
- Visit sales, inventory and forecast routes. Refresh a deep link. Compare a branch filter with its dashboard row. Check cookie flags Secure, HttpOnly and SameSite Strict.
- Log out and verify the reporting endpoint returns 401 again. Review service logs for errors and inadvertent secrets. Do not capture request cookies, connection strings or credentials in screenshots.
- Confirm the deployed commit and service health in the Dashboard before publishing a live link.

## 5. Updates and recovery

Keep a recoverable database backup before any upgrade. Apply compatible migrations separately to the dedicated database and confirm grants. The runtime has no disk requirement. If a synthetic release changes the fixture digest, prepare a **new empty database** and verify it before switching the service secret. Keep the previous database until the new revision passes checks. Do not use a destructive reset to bypass the guard.

A 503 can mean an uninitialized account, incorrect dataset or stale pipeline. Check configuration and the migration head against the intended branch. A 401 after login can indicate the wrong host or an HTTP origin receiving a Secure cookie. Review the [deployment lifecycle](https://render.com/docs/deploys) before retrying. Revert code with a normal reviewed commit and a compatible database version. Rotate any exposed secrets immediately.
