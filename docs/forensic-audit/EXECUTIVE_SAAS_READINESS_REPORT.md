# EducationOS — Executive Commercial SaaS Readiness & Forensic Audit Report

**Audit Date:** 2026-11-30 (Asia/Dhaka)  
**Baseline Deployed Commit (`origin/main`):** `55b211f`  
**Workspace State:** Hardened & gap-closed locally (uncommitted, awaiting owner review & approval before Supabase migration + push)  
**Pilot Institution:** Kids Shine International School (KSIS)  

---

## 1. Executive Release Decision

> **DECISION: `CONDITIONAL GO` for Controlled Single-School Pilot (KSIS) | `NO-GO` for General Commercial Multi-Tenant SaaS**

### Why **CONDITIONAL GO** for Controlled KSIS Pilot (Once Phase 0 Approvals Run)
1. Critical authentication bypasses discovered in the baseline codebase (passwordless WebAuthn passkey bypass, raw-email MFA verify fallback, cross-user email verification OTP takeover, guardian login `ilike("%%")` wildcard bug), broken teacher scoping on admissions (`claims.get("roles")`), attendance HTML XSS, unbounded `learning_studio` attachment uploads, student `PATCH` `AuditLog` crash, `finance/ledger?search=` crash, student/guardian login redirect loop, `accountant`/`finance_officer` login blockage, and false-positive `SmsProvider.is_configured()` **have been closed and regression-tested locally in this workspace** (and `**/mfa_store.json` added to `.gitignore`).
2. Core academic operations, double-entry manual fee collection, manual SaaS subscription claim approval, Resend transactional email architecture, and multi-tenant custom domain / platform subdomain routing are structurally implemented, provided the owner completes **Phase 0 Approvals** below (run `git rm --cached -f` on tracked `mfa_store.json` + rotate leaked owner MFA secret, apply `a9b0c1d2e3f4` migration to Supabase, set `SUPABASE_AUTH_MANAGED_EMAILS=false` in Render, push to `main`).

### Why **NO-GO** for Unattended Commercial Multi-Tenant SaaS Today
1. **No Live Automated Payment Gateways:** bKash, Nagad, and SSLCommerz operate **only** via manual TrxID submission (`01705-587837`) + Superadmin approval; gateway HTTP clients in `payment_providers.py` return `False` and SaaS `checkout_url` points to unhosted `payment.educationos.app`.
2. **Subscription Lifecycle Not Enforced:** `require_active_subscription` and `require_entitlement` are unused across API routes, and `billing_lifecycle_worker.py` / `outbox_worker.py` do not run on Render.
3. **Render Free-Tier Multi-Worker & Storage Constraints:** Ephemeral disk loses uploaded curriculum/study files (`boto3` missing from `requirements.txt`), 30–50s idle spin-downs time out Next.js domain middleware, and `--workers 2` splits in-memory rate limiters and MFA/WebAuthn state across processes.
4. **SMS & Bilingual Email Gaps:** Automated SMS alerts (attendance, OTP, fee reminders, emergency notices) are completely absent; email templates & ReportLab PDFs are English-only; `Supabase Auth` is not integrated despite `SUPABASE_AUTH_MANAGED_EMAILS=true`.
5. **BCDR & PostgreSQL RLS Edge Gaps:** Automated encrypted offsite backups & restore drills do not exist yet, and `curriculum_documents`, `student_enrollment_history`, `billing_webhook_events`, and `revoked_token_records` require an owner-approved Postgres RLS hardening migration.

---

## 2. Architecture Reality Matrix (Truthful Status Legend)

1. **Fully implemented & verified (offline unit/integration):** Multi-tenant RLS isolation core, SQL injection parameterization, CSV/PDF fee calculation math, ReportLab PDF verification, Svix Resend webhook verification, critical workspace security remediations (`91` offline backend tests + `101` frontend tests).
2. **Implemented, not live-tested yet:** Multi-tenant custom domain resolution & Next.js `middleware.ts` (`a9b0c1d2e3f4` unapplied in Supabase), `/api/v1/email/unsubscribe` Next.js forwarder, `accountant`/`finance_officer`/`student`/`guardian` fixed UI flows, Render Resend email live delivery.
3. **Partially implemented:** TOTP 2FA (JSON split-brain + non-superadmin enforcement/redirect wired only in login), password reset & email verification (disabled under `SUPABASE_AUTH_MANAGED_EMAILS=true`), rate limiting (process-local dicts), upload hardening (`institution.py` CSV & `academy.py` OMR still unbounded), frontend Bangla localization.
4. **Backend-only:** `OutboxWorkerDaemon`, `BillingLifecycleWorker`, `GET /api/v1/email/delivery-logs`, student invoice creation (`POST /finance/invoices`), payment reversals (`POST /finance/reversal`), `POST /communication/dispatch-sms`, `require_entitlement`.
5. **Frontend-only:** `/contact` lead submission form (`submitted` React state only), `/support` static `mailto:`.
6. **Mocked or sandbox-only:** bKash/Nagad/SSLCommerz payment gateway providers (`payment_providers.py`), GreenWeb/Osel/SSLWireless SMS adapters (unconfigured in `render.yaml`), `academy.py:dispatch-result-sms` stub, `notifications.py:dispatch-reminder` WebPush stub.
7. **Completely missing:** Live bKash/Nagad/SSLCommerz API integration, FIDO2/WebAuthn cryptographic assertion verification (`login-verify` safely disabled at `HTTP 501`), automated SMS triggers & DLR webhooks, SMS credit ledger, Bangla email/PDF templates, Vercel/Cloudflare automated custom-domain edge provisioning, scheduled offsite encrypted backups + restore verification, Class-wise `FeeStructure` & Defaulters report.

---

## 3. Audit Deliverables Index

1. [EXECUTIVE_SAAS_READINESS_REPORT.md](file:///Users/tashfinyousuf/Python/SCHOOL_OS/docs/forensic-audit/EXECUTIVE_SAAS_READINESS_REPORT.md) — Executive summary, release decision, and verification inventory
2. [AUTHENTICATION_AND_IAM_AUDIT.md](file:///Users/tashfinyousuf/Python/SCHOOL_OS/docs/forensic-audit/AUTHENTICATION_AND_IAM_AUDIT.md) — Identity, 7-role RBAC, MFA, passkeys, sessions, OTP, and student recovery
3. [EMAIL_AND_NOTIFICATION_AUDIT.md](file:///Users/tashfinyousuf/Python/SCHOOL_OS/docs/forensic-audit/EMAIL_AND_NOTIFICATION_AUDIT.md) — Resend, Supabase SMTP mismatch, webhooks, outbox retries, unsubscribe, and EN/BN templates
4. [SMS_INTEGRATION_AUDIT.md](file:///Users/tashfinyousuf/Python/SCHOOL_OS/docs/forensic-audit/SMS_INTEGRATION_AUDIT.md) — SMS providers, triggers, DLR, cost controls, and Bangladesh BTRC compliance
5. [PAYMENT_AND_BILLING_AUDIT.md](file:///Users/tashfinyousuf/Python/SCHOOL_OS/docs/forensic-audit/PAYMENT_AND_BILLING_AUDIT.md) — School finance & SaaS billing, bKash/Nagad/SSLCommerz, lifecycle, and ledger integrity
6. [MULTITENANT_DOMAIN_AUDIT.md](file:///Users/tashfinyousuf/Python/SCHOOL_OS/docs/forensic-audit/MULTITENANT_DOMAIN_AUDIT.md) — `tenant_domains`, DNS/SSL lifecycle, `educationosbd.com` / KSIS targets, and Next.js routing
7. [SECURITY_FORENSIC_AUDIT.md](file:///Users/tashfinyousuf/Python/SCHOOL_OS/docs/forensic-audit/SECURITY_FORENSIC_AUDIT.md) — OWASP Top 10 findings, BOLA/IDOR, XSS, uploads, git secret remediation, and RLS audit
8. [INFRASTRUCTURE_AND_BCDR_AUDIT.md](file:///Users/tashfinyousuf/Python/SCHOOL_OS/docs/forensic-audit/INFRASTRUCTURE_AND_BCDR_AUDIT.md) — Render, Vercel, Supabase, Cloudflare R2, GitHub CI, dependencies, and BCDR
9. [ROLE_BASED_UAT_REPORT.md](file:///Users/tashfinyousuf/Python/SCHOOL_OS/docs/forensic-audit/ROLE_BASED_UAT_REPORT.md) — Role-by-role UX, responsiveness, 422 error handling, localization, and WCAG audit
10. [COMMERCIAL_GAP_CLOSURE_ROADMAP.md](file:///Users/tashfinyousuf/Python/SCHOOL_OS/docs/forensic-audit/COMMERCIAL_GAP_CLOSURE_ROADMAP.md) — Prioritized Phase 0–2 remediation & rollout plan

---

## 4. Verification Evidence Observed After Final Edits

- **Static & Contract Gates:**
  - `SKIP_DB=1 bash backend/scripts/check.sh` -> **`ALL OK`** (syntax, ruff `E9,F63,F7,F82`, `import app.main`, `tsc --noEmit`; `schema_drift.py` skipped intentionally because live Supabase DDL is unapplied awaiting approval and sandbox has no external network).
  - `venv/bin/python backend/scripts/openapi_contract.py` -> **`OK: OpenAPI contract matches recorded specification (no diff).`**
  - `bash scripts/check_hardcoded_tenant.sh` -> **`OK: no hardcoded tenant branding`**
- **Backend Automated Tests (SQLite In-Memory / ASGI `TestClient`):**
  - Targeted 11-suite security/domain/email/SMS/auth/RBAC/finance/billing/admission run -> **`91 passed, 6 warnings in 66.41s`** (`tests/test_security_forensic_remediation.py`, `test_multi_tenant_domains.py`, `test_production_email_resend.py`, `test_communication_outbox_and_providers.py`, `security/test_mfa_and_passkey_auth.py`, `test_stage03_auth.py`, `test_stage05_rbac.py`, `test_stage06_finance.py`, `test_stage12_subscription_billing.py`, `test_admission_models_and_payments.py`, `test_rbac_role_isolation.py`).
  - *Not run / Errored in offline sandbox:* Live Supabase PostgreSQL suites (`test_owasp_top10_audit.py`, `test_rc4_bugfixes.py`, `security/test_guardian_student_isolation.py`, full `pytest -q`) require external network access to `aws-1-ap-south-1.pooler.supabase.com` and application of `a9b0c1d2e3f4` before `schema_drift.py` passes cleanly.
- **Frontend Automated Tests & Checks:**
  - `cd frontend && npx tsc --noEmit` -> exit `0`
  - `cd frontend && npm test` -> **`101 passed, 0 failed`** (`32 suites`)
  - `cd frontend && npm run lint` -> **`0 errors`**, `429 warnings`
  - `cd frontend && npm audit --offline` -> **`found 0 vulnerabilities`**
  - *Not completed:* `npm run build` previously stalled at Next.js optimization inside sandbox; live browser E2E testing across deployed Vercel/Render was not executed for uncommitted workspace edits.

---

## 5. Immediate Owner Sign-Off Checklist

1. **Rotate leaked MFA secret & recovery codes** for `eba88c83-dbda-4bdd-9025-3d20de5238cb` (committed in git; run `git rm --cached -f backend/app/data/mfa_store.json backend/app/app/data/mfa_store.json` before committing).
2. **Approve Supabase DDL (`alembic upgrade head`)** to create `tenant_domains`, then execute full `bash backend/scripts/check.sh` and `cd backend && pytest -q` against Postgres.
3. **Set `SUPABASE_AUTH_MANAGED_EMAILS=false` in Render** (unless integrating Supabase Auth) and confirm `RESEND_API_KEY` + `RESEND_WEBHOOK_SECRET`.
4. **Approve committing & pushing workspace fixes to `main`**, followed by Vercel/DNS setup for `educationosbd.com`, `kids-shine.educationosbd.com`, `kidsshinebd.com`, and `portal.kidsshinebd.com`.
