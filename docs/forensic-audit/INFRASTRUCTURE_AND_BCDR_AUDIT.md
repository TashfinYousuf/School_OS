# Infrastructure & BCDR Forensic Audit

**Audit Date:** 2026-11-30 (Asia/Dhaka)  
**Reviewed Platforms:** Render, Vercel, Supabase PostgreSQL, Cloudflare / DNS, Resend, GitHub Actions (`render.yaml`, `frontend/vercel.json`, `next.config.ts`, `docker-compose.prod.yml`, `.github/workflows/`).

---

## 1. Platform-by-Platform Architecture Findings

| Layer | Current Configuration | Forensic Finding / Operational Risk | Severity |
| :--- | :--- | :--- | :--- |
| **Backend (Render)** | `plan: free`, `region: singapore`, `uvicorn --workers 2` (`render.yaml:6-10`) | **15-min idle spin-down** (30–50s cold starts; triggers 4s timeout in Next.js `middleware.ts`); **ephemeral disk** wipes uploaded files & runtime `mfa_store.json`; **`--workers 2` breaks process-local state** (`RateLimiterService`, `_AttemptLimiter`, `_WEBAUTHN_CHALLENGES`, domain/institution caches). **Zero background workers** run (`outbox_worker`, `billing_lifecycle_worker`, `rag_worker`). | **CRITICAL (Commercial)** |
| **Database (Supabase PG)** | Pooler URL on port 6543; `keep-alive.yaml` cron every 3 days; local `backup_db.py` | **No automated encrypted off-site backups**; no `restore_db.py` script; PITR/restore never tested in repo; `DATABASE_BACKUP_AND_DISASTER_RECOVERY_PLAN.md:11` itself flags disposable Postgres unavailable. `curriculum_documents` & `student_enrollment_history` lack `FORCE RLS`. | **HIGH** |
| **Storage (Cloudflare R2 / S3)** | `storage_service.py:117` imports `boto3` optionally | **`boto3` missing from `backend/requirements.txt`** and `STORAGE_*` vars absent from `render.yaml`. Production silently falls back to ephemeral local disk (`backend/uploads/`), losing uploaded attachments & syllabus PDFs on Render restarts. | **HIGH** |
| **Frontend (Vercel)** | Next.js `16.4.5` (`output: "standalone"`), `vercel.json` headers | **CI Node Drift Fixed in Workspace:** `.github/workflows/ci.yml:43` used Node `"20"` while `package.json` requires `>=22.13.0` (`--experimental-strip-types`). Updated to Node `"22"`. Custom/wildcard school domains still need Vercel Project Domains setup. | **MEDIUM** |
| **Email (Resend)** | `EMAIL_PROVIDER=resend` in `render.yaml:33-54` | `SUPABASE_AUTH_MANAGED_EMAILS=true` disables forgot-password & email verification. No `outbox_worker` runs on Render for retries. | **HIGH** |
| **CI/CD (`.github/workflows/ci.yml`)** | Compile, `ruff`, `check_hardcoded_tenant.sh`, `tsc`, `eslint`, `npm test`, `npm run build` | **Does NOT run `pytest`**, `openapi_contract.py`, `alembic check`, `pip-audit`, or `npm audit` in CI. | **MEDIUM** |

---

## 2. Business Continuity & Disaster Recovery (BCDR) Assessment

- **RTO / RPO Reality:**
  - *Stated vs Actual:* With Render Free tier + Supabase Free/Starter without verified PITR restore or off-site encrypted R2 backups (`backend/scripts/backup_db.py` writes only to developer laptop `backend/backups/`), RPO is effectively dependent on Supabase provider snapshots, and RTO during a Render redeploy/sleep includes cold start (`~30-50s`) plus **total loss of ephemeral uploaded files** (`learning_studio` / `ai/curriculum` local fallback).
- **Required Production Upgrades Before Multi-School Commercial Billing:**
  1. Upgrade Render Backend to an always-on tier (`Starter` or single shared instance with Redis) + add Redis (`RateLimiter`, WebAuthn/MFA state, caches) + schedule `outbox_worker` & `billing_lifecycle_worker`.
  2. Add `boto3>=1.34.0` to `backend/requirements.txt` and provision Cloudflare R2 bucket + `STORAGE_*` env vars so uploads survive deploys.
  3. Implement automated encrypted daily `pg_dump` -> Cloudflare R2 + quarterly restore verification drill using `restore_db.py`.
  4. Enable `pytest`, `openapi_contract.py`, and security audits inside `.github/workflows/ci.yml`.

