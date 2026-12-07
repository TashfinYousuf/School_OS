# Commercial Gap-Closure & Production Rollout Roadmap

**Target:** Transition EducationOS from Controlled KSIS Pilot -> Commercial Multi-Tenant SaaS  
**Principle:** Reuse existing stack (Next.js, FastAPI, Supabase PG, Render, Vercel, Cloudflare, Resend) and prioritize blocking defects before paid rollout.

---

## Phase 0 — Immediate Pre-Deploy & Owner Approvals (Before Pushing Current Workspace)

| # | Action | Type | Owner Approval Needed? | Impact |
| :--- | :--- | :--- | :--- | :--- |
| **0.1** | Rotate TOTP secret & recovery codes for owner user `eba88c83-dbda-4bdd-9025-3d20de5238cb` (leaked in git history via `mfa_store.json`); run `git filter-repo` if repo stays public | Credential Security | **Yes (Owner)** | Eliminates historical MFA secret exposure |
| **0.2** | Approve & execute `alembic upgrade head` (`a9b0c1d2e3f4_add_tenant_domains_table.py`) on production Supabase + run `bash backend/scripts/check.sh` and `cd backend && pytest -q` | DB Migration | **Yes (Owner)** | Enables `tenant_domains`, `/api/v1/domains/*`, dynamic CORS, and closes schema drift gate |
| **0.3** | Set `SUPABASE_AUTH_MANAGED_EMAILS=false` in Render env (unless Supabase GoTrue SDK is implemented) and confirm `RESEND_API_KEY` + `RESEND_WEBHOOK_SECRET` | Env Config | **Yes (Owner)** | Unblocks forgot-password & email verification delivery via Resend |
| **0.4** | Review & push verified workspace commits to `main` (includes all Critical Auth/XSS/BOLA/Upload/Role/Domain/ci.yml fixes + tests) | Git Release | **Yes (Owner)** | Deploys fixes to Render & Vercel |

---

## Phase 1 — Pilot Launch Hardening (KSIS Controlled Pilot — Low Cost)

1. **PostgreSQL RLS Security Migration (Requires Owner DB Approval):**
   - Enable `FORCE ROW LEVEL SECURITY` on `curriculum_documents` and `student_enrollment_history`.
   - Enable RLS on `billing_webhook_events` and restrict `revoked_token_records` policy (remove `FOR ALL USING (true)` for `authenticated`).
   - Fail **closed** (raise 503 instead of warning & continuing) in `app/core/database.py` if `SET LOCAL` tenant/role enforcement fails.
2. **Tighten Production CORS & Security Headers:**
   - Replace wildcard `*.vercel.app` regex in `render.yaml` / `config.py` with exact project slug regex (e.g., `^https://(www\.)?educationosbd\.com$` + specific team preview pattern + `DynamicTenantCORSMiddleware` for verified custom domains).
   - Add `Content-Security-Policy` + security headers middleware in Next.js / FastAPI.
3. **Storage Durability (Cloudflare R2 Free Tier 10 GB):**
   - Add `boto3>=1.34.0` to `backend/requirements.txt` and configure free Cloudflare R2 env vars (`STORAGE_*`) in Render so RAG PDFs and attachments do not vanish on Render restarts.
4. **Domain Edge Onboarding (Vercel & Cloudflare DNS):**
   - Add `educationosbd.com`, `www.educationosbd.com`, `*.educationosbd.com` (check Vercel plan wildcard support or add `kids-shine.educationosbd.com` / `ksis.educationosbd.com`), `kidsshinebd.com`, `www.kidsshinebd.com`, and `portal.kidsshinebd.com` in Vercel Domains and Registrar DNS (`TXT` + `CNAME` -> `cname.educationosbd.com`).
5. **Fix Truthfulness & Minor Backend Ledger Bugs:**
   - Fix `billing.py:1081` (`/admin/reverse-payment` voiding all tenant paid invoices -> add `payment_id` FK), `admissions.py:355` (require phone match for public `/status`), `admissions.py:856` (record `FeePayment` on verified admission fees), and separate Resend alias for `subscription_confirmation` vs `invoice_notification`.
   - Align public website/docs copy on SMS/WhatsApp automation until SMS gateway is live.

---

## Phase 2 — Commercial SaaS Infrastructure Upgrade (Before Onboarding Paying External Schools)

| Workstream | Cost-Conscious Recommendation | Why Required |
| :--- | :--- | :--- |
| **Compute & Background Workers** | Render Web Service (`Starter` ~$7/mo, always-on) + low-cost Upstash Redis Free/PayG + Render Cron Job (every 5 min) | Eliminates 30–50s cold starts (which break `middleware.ts` 4s timeout), shares rate limits / MFA / WebAuthn / domain caches across `--workers 2`, and drains `OutboxWorkerDaemon` + `BillingLifecycleWorker`. |
| **Live Payment Gateways (Mode B)** | Authorized merchant integration for **SSLCommerz** (covers bKash/Nagad/Cards via 1 IPN) or direct bKash Tokenized + Nagad PGW | Currently **zero live automated gateway APIs** exist; remove `payment.educationos.app` placeholder and remove `Depends(get_current_tenant_id)` from school payment webhooks (use signed gateway IPN validation instead). |
| **Subscription Enforcement & Billing UI** | Enforce `require_active_subscription` & `require_entitlement` on write endpoints; unify `pricing_engine.py`, `PRICING_PLANS`, & `plan_versions` DB; add invoice creation/PDF download/defaulters UI | Prevents suspended tenants from continuing full operations for free; equips accountants/admins with complete finance workflows. |
| **Bilingual Email/PDF & Bangladesh SMS** | Add Bangla (`NotoSansBengali`) ReportLab PDFs & BN email templates; route attendance/fee/OTP SMS through `NotificationOutbox(channel="SMS")` with UCS-2 support, BTRC masking ID, and credit ledger | Delivers native BN/EN receipts & compliant BTRC SMS notifications billed accurately under `sms_bundle_500`. |
| **WebAuthn Passkeys & BCDR Drills** | Implement FIDO2/COSE verification (`webauthn` package) + `user_webauthn_credentials` DB table; automate encrypted `pg_dump` -> Cloudflare R2 + tested `restore_db.py` | Safely restores passwordless passkey login and establishes verifiable RTO/RPO. |

