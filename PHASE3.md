> Historical Phase 3 reference. [Phase 4](PHASE4.md) supersedes statements about image availability, public detection paths and model testing.

# Phase 3 · PostgreSQL and account management

VeriLens now has a private workspace for each registered user. New accounts start with zero scans, empty history and the system theme. Image, audio, video, text, document and screenshot previews stay local in the interface. An educational report can be opened separately. No model is available. No validation request creates a scan.

## This Windows workspace

The verified [EDB Windows archive](https://www.enterprisedb.com/download-postgresql-binaries) supplied PostgreSQL 17.12. The local cluster lives in .local/data and listens on localhost:5432. There is no Windows service or automatic restart. The existing instance has both databases and the migration. Do not initialize the directory again. Keep .local and backend/.env private. The initial local administrator credential is in .local/admin.txt, separate from application credentials. Both credential files are restricted to the Windows user and SYSTEM. Do not share them.

Check the server first. Run the start command only if status reports no server.

```powershell
cd "D:\VeriLens AI"
.\.local\pgsql\bin\pg_ctl.exe -D .\.local\data status
.\.local\pgsql\bin\pg_ctl.exe -D .\.local\data -l .\.local\postgres.log start
```

In one PowerShell window, run the API.

```powershell
cd "D:\VeriLens AI\backend"
.\venv\Scripts\python.exe -m alembic upgrade head
.\venv\Scripts\python.exe -m uvicorn app.main:app --reload --port 8000 --reload-dir app
```

In another, start the frontend.

```powershell
cd "D:\VeriLens AI\frontend"
npm.cmd run dev -- --host 127.0.0.1 --port 5180
```

Use [registration](http://127.0.0.1:5180/register), [login](http://127.0.0.1:5180/login), [readiness](http://localhost:8000/api/v1/health/ready) and [Swagger](http://localhost:8000/docs). Stop Vite and FastAPI with Ctrl+C. When finished with PostgreSQL, from the project root run `.\.local\pgsql\bin\pg_ctl.exe -D .\.local\data stop`.

## Fresh installation on another Windows PC

1. Install a local [PostgreSQL Windows distribution](https://www.postgresql.org/download/windows/), Python 3.11 and Node 22.12 or compatible. Use port 5432. Connect with psql as the local administrator. Run `\l` and `\du` to inspect existing databases and roles. Use only the missing creation commands below for a new installation. Never drop or replace an existing database. The psql password prompts keep passwords out of SQL history.
2. Use a dedicated owner for each database. The application never runs as postgres.

```sql
CREATE ROLE verilens_user LOGIN;
\password verilens_user
CREATE DATABASE verilens_db OWNER verilens_user;
REVOKE CONNECT ON DATABASE verilens_db FROM PUBLIC;
CREATE ROLE verilens_test_user LOGIN;
\password verilens_test_user
CREATE DATABASE verilens_test OWNER verilens_test_user;
REVOKE CONNECT ON DATABASE verilens_test FROM PUBLIC;
```

3. From backend, create a new virtual environment if missing. Run the following on a fresh checkout.

```powershell
py -3.11 -m venv venv
.\venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python -m pip check
if (!(Test-Path .env)) { Copy-Item .env.example .env }
```

4. Edit backend/.env privately. Set DATABASE_URL to `postgresql+psycopg://verilens_user:ENCODED_PASSWORD@localhost:5432/verilens_db` and TEST_DATABASE_URL to `postgresql+psycopg://verilens_test_user:OTHER_ENCODED_PASSWORD@localhost:5432/verilens_test`. Percent-encode the password component only. For example, @ becomes %40 and # becomes %23. Use different passwords. The test URL can be omitted if tests are never run. Do not leave placeholders.
5. Generate the signing key without printing it. The following command replaces only the example placeholder. Keep JWT_ALGORITHM=HS256, ACCESS_TOKEN_EXPIRE_MINUTES=60, JWT_ISSUER=verilens-api and JWT_AUDIENCE=verilens-frontend. Choose explicit browser origins in ALLOWED_ORIGINS. Add http://127.0.0.1:5180 to the JSON array to match the commands above, or run Vite on the default 5173.

```powershell
python -c "from pathlib import Path; import secrets; p=Path('.env'); p.write_text(p.read_text().replace('REPLACE_WITH_SECURE_RANDOM_SECRET',secrets.token_urlsafe(48)))"
python -m alembic upgrade head
python -m alembic current
python -m alembic history
python -m alembic check
```

6. Run `npm.cmd ci` in frontend. VITE_API_BASE_URL defaults to http://localhost:8000/api/v1. Only public settings belong in the frontend environment. Start both applications as described above.

## Design for interviews

| Component | Job |
|---|---|
| PostgreSQL | Persists rows, enforces foreign keys and uniqueness, and provides transactions |
| SQLAlchemy 2.1.10 | Maps Python objects to tables and generates parameterized SQL |
| Psycopg 3.3.11 with binary support | Carries SQL and results between Python and PostgreSQL |
| Alembic 1.20.1 | Records versioned schema changes independently of application startup |
| argon2-cffi 25.1.0 | Hashes passwords with Argon2id and a library-generated salt, verifies and supports rehashing |
| PyJWT 2.15.1 | Signs and verifies short-lived bearer tokens. Claims are readable, so secrets stay out of them |
| email-validator 2.4.0 | Validates email syntax through Pydantic EmailStr. The application normalizes addresses to lowercase |

FastAPI synchronous routes and dependencies run blocking operations on worker threads. A reusable engine checks pooled connections. Each database request gets its own session. Errors cause rollback and the session closes at request end. The token subject supplies the owner UUID. Queries include that owner even when looking up a record by its own UUID.

| Table | Relationship and constraints |
|---|---|
| users | UUID primary key, unique normalized email, full name, Argon2id hash, active flag, creation and update times |
| user_preferences | Unique user foreign key, one row per account, theme constrained to system, light or dark |
| analysis_records | Many per user, constrained modality, status and classification, nonnegative size and timing, nullable model fields and JSONB metadata |
| detection_findings | Many per analysis, constrained severity, description and optional JSONB evidence |

Rows use UUIDs and timezone-aware timestamps. Deleting an analysis cascades to its findings. User deletion cascades to owned records and preferences. There is no public account deletion endpoint. Indexes cover owner, chronology, modality, classification and finding lookups. Model scores require a score type. They are not assumed to be calibrated probabilities. Keep raw text and media out of all metadata, evidence and logs.

Only trusted future detection services should call the internal analysis write functions. Open one `SessionLocal.begin()` transaction around related writes. The service flushes without committing, locks the owned record before finalization and rejects repeated final writes. No public endpoint creates records.

The initial revision is `28c701c528f1`. The normal startup never calls create_all. For a future change, update models, run `python -m alembic revision --autogenerate -m "describe change"`, review both directions and constraints in the revision, then run `python -m alembic upgrade head` and `python -m alembic check`. Do not regenerate the initial migration.

## Complete HTTP interface

The root GET / returns API links. All paths below use the /api/v1 prefix. JSON responses retain the Phase 2 envelope with request IDs. The server returns sanitized error codes and HTTP status values.

| Method | Path | Access and behavior |
|---|---|---|
| GET | /health | Public liveness. Database status is not_checked |
| GET | /health/ready | Public PostgreSQL SELECT 1. Returns 503 on connection loss |
| GET | /detect/modules | Public capability registry |
| POST | /validate/image, /validate/video, /validate/audio, /validate/document, /validate/screenshot | Public preliminary multipart checks, one file field |
| POST | /validate/text | Public preliminary JSON text check |
| POST | /detect/{modality} | Public availability placeholder only. 501 for known modules, 404 otherwise |
| POST | /auth/register | Public full_name, email and password. Returns 201 or 409 for duplicates |
| POST | /auth/login | Public email and password. Returns user and token or generic 401 |
| GET | /auth/me | Bearer profile |
| PATCH | /users/me | Bearer full_name only |
| POST | /users/me/password | Bearer current_password and new_password |
| GET, PATCH | /preferences | Bearer read or update theme |
| GET | /history | Bearer paginated search |
| GET, DELETE | /history/{analysis_id} | Bearer details or deletion. Foreign records return 404 |
| GET | /analytics/summary | Bearer SQL counts, zero for new accounts |
| GET | /analytics/activity | Bearer daily UTC counts, 30 days by default, up to 366 days |
| GET | /analytics/distribution | Bearer counts by modality and classification |

History accepts modality, classification, search, start_date, end_date, page and page_size. Search is literal case-insensitive filename matching. Page defaults to 1 and size to 20, maximum 100. Analytics also accepts start_date and end_date. Dates are inclusive UTC calendar days in YYYY-MM-DD format. Summary and distribution default to all history. The UI fills missing activity days with zero. Potentially synthetic combines likely AI-generated and potentially manipulated records.

Validation remains public for standalone preflight checks and sample testing. It consumes no inference resources and creates no history. Any future inference route must require an active user before accepting content. Keep the current size limits and cleanup behavior.

## Test authentication manually

Register in the UI, then use PowerShell with an interactive password prompt. This example does not print the token.

```powershell
$api = "http://localhost:8000/api/v1"
$credential = Get-Credential -Message "Use your VeriLens email and password"
$payload = @{ email=$credential.UserName; password=$credential.GetNetworkCredential().Password } | ConvertTo-Json
$session = Invoke-RestMethod "$api/auth/login" -Method Post -ContentType "application/json; charset=utf-8" -Body $payload
$headers = @{ Authorization="Bearer " + $session.data.access_token }
Invoke-RestMethod "$api/auth/me" -Headers $headers
Invoke-RestMethod "$api/history?page=1&page_size=20" -Headers $headers
Invoke-RestMethod "$api/analytics/summary" -Headers $headers
Remove-Variable credential,payload,session,headers
```

In Swagger, use Authorize with the access token value. Never paste tokens into project files or chat.

## Tests and boundaries

From backend with the environment activated, run the tests in order.

```powershell
python -m pytest -v
python browser_test.py
cd ..\frontend
npm.cmd run typecheck
npm.cmd run build
node check-api.mjs
```

Pytest checks the test database and role before applying migrations. Most tests roll back an outer transaction. The concurrency test cleans up its unique account. The Chrome test requires installed Chrome, Node and frontend dependencies. It runs isolated servers on ports 8001 and 5181, creates two random accounts, then removes just those accounts. The final check-api command uses the normal live servers on ports 5180 and 8000 for public validation and Swagger. The default Swagger assets require browser network access.

JWTs stay in memory only. Refresh, tab closure or logout clears the client session. Logout and password changes do not invalidate issued tokens. Expiration, signature checks, issuer, audience and active-account checks still apply. No refresh tokens, token blacklist, email verification, reset service, OAuth or rate limiter is present. HTTPS and authentication rate limiting would be necessary before public deployment. Preliminary file checks are limited to the Phase 2 scope. No AI predictions, trained models or automated deployments are included.
