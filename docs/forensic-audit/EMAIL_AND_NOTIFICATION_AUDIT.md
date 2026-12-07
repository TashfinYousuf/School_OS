# Email & Notification Infrastructure Forensic Audit

**Audit Date:** 2026-11-30 (Asia/Dhaka)  
**Scope:** Resend integration, Supabase SMTP boundaries, sender identity, templates (EN/BN), webhooks, retries, idempotency, unsubscribe compliance, and notification channels.

---

## 1. Classification Matrix

| Component | Classification | Reference | Automated Tests | Live Verified |
| :--- | :--- | :--- | :--- | :--- |
| **Resend API Provider & Svix Webhook** | Implemented & Unit-Tested (Webhooks 503 awaiting prod secret) | `services/email_providers.py`, `endpoints/email.py:119-173` | `test_production_email_resend.py` (12 passed w/ mock HTTP) | `POST /webhooks/resend` returns `503` (secret unset in Render); live Resend API key send not run yet |
| **Sender Allowlist & Reply-To Mapping** | Implemented & Unit-Tested | `email_providers.py:41-153` | `test_production_email_resend.py`, `test_multi_tenant_domains.py` | Live SPF/DKIM/DMARC records in DNS/Resend unverified from sandbox |
| **SaaS Billing & Student Fee PDF Invoices/Receipts** | Implemented & Unit-Tested (`PAID`/`COMPLETED` guard) | `services/invoice_pdf.py`, `billing.py`, `finance.py` | `test_production_email_resend.py` | Not live-tested; PDF email-only (no UI download endpoint) |
| **Auth Emails (Forgot Password / Email Verification)** | **Broken in Prod Defaults (`SUPABASE_AUTH_MANAGED_EMAILS=true`)** | `config.py:125`, `render.yaml:49`, `auth.py:1964, 2340` | Tested in dev mode + suppression test | **Broken in live prod** (Supabase GoTrue not integrated) |
| **One-Click Unsubscribe (`List-Unsubscribe`)** | **Broken in Prod -> Bridge Route Added in Workspace** | `email_service.py:153`, `frontend/app/api/v1/email/unsubscribe/route.ts` | Backend unit test only | Added Next.js `/api/v1/email/unsubscribe` forwarder (needs deploy) |
| **Outbox Retry Worker (`OutboxWorkerDaemon`)** | **Backend-Only (Not Scheduled on Render)** | `workers/outbox_worker.py`, `render.yaml` | `test_communication_outbox_and_providers.py` | **No retry daemon on Render Free tier** |
| **Bilingual (Bangla + English) Email Templates & PDFs** | **Completely Missing (EN-only)** | `email_templates.py`, `invoice_pdf.py` | N/A | N/A |
| **Admin Notification / Delivery Logs UI** | **Backend-Only (`GET /email/delivery-logs`)** | `endpoints/email.py:613-673` | None in frontend | No frontend UI exists |
| **WebPush (`POST /notifications/dispatch-reminder`)** | **Stub / Incomplete** | `endpoints/notifications.py:55-104` | None | Never inserts to `NotificationOutbox` or pushes |
| **Support & Contact Form Email Dispatch** | **Completely Missing (Frontend state / static `mailto:`)** | `frontend/app/contact/page.tsx`, `support/page.tsx` | None | N/A |

---

## 2. Critical & High Findings

### 1. [CRITICAL] Production Auth Email Dead-Zone (`SUPABASE_AUTH_MANAGED_EMAILS=true`)
- **Evidence:** `render.yaml:49-50` and `backend/app/core/config.py:125-132` set `supabase_owns_auth_emails = True` in production, short-circuiting `/api/v1/auth/forgot-password` (`auth.py:1964`) and `/api/v1/auth/email-verification/request` (`auth.py:2340`). Meanwhile zero Supabase Auth (`supabase.auth`) code exists in frontend or backend.
- **Business Impact:** End users in production cannot reset forgotten passwords or verify email addresses while receiving misleading `"Instructions Dispatched"` messages.
- **Required Remediation:** Set `SUPABASE_AUTH_MANAGED_EMAILS=false` in Render and configure Resend templates (`password-recovery`, `email-verification`), or formally wire Supabase Auth GoTrue with Resend custom SMTP.

### 2. [HIGH] Broken Production One-Click Unsubscribe URL — MITIGATED IN WORKSPACE
- **Evidence:** `email_service.py:153-156` built `{APP_PUBLIC_URL}/api/v1/email/unsubscribe?token=...` pointing to `www.educationosbd.com` (Vercel frontend), where no rewrite or Next.js route existed.
- **Remediation Applied (Safe):** Created Next.js App Router proxy handler [`frontend/app/api/v1/email/unsubscribe/route.ts`](file:///Users/tashfinyousuf/Python/SCHOOL_OS/frontend/app/api/v1/email/unsubscribe/route.ts) forwarding `GET`/`POST` requests to FastAPI (`resolveApiUrl("/api/v1/email/unsubscribe")`).

### 3. [HIGH] Transient Email Retries Never Drain on Render Production
- **Evidence:** `schedule_background_dispatch` (`email_service.py:749-768`) uses FastAPI `BackgroundTasks` for attempt #1 only. Failures move to `FAILED` with `next_retry_at`, relying on `OutboxWorkerDaemon` (`workers/outbox_worker.py`). `render.yaml` has no worker service or cron job.
- **Business Impact:** Any transient 429/5xx Resend outage permanently drops notifications on Render.
- **Required Remediation:** Add a Render Cron Job (or external authenticated cron calling an admin-secret-protected `/api/v1/email/internal/drain-outbox` endpoint every 5 minutes) or run a background worker process.

### 4. [HIGH] English-Only Email & PDF Templates
- **Evidence:** `email_templates.py:75` (`<html lang="en">`) and `invoice_pdf.py` (ReportLab `Helvetica` ASCII font only) contain zero Bangla templates or Unicode Bangla font embedding (`NotoSansBengali`).
- **Required Remediation:** Add `language` context (`EN` / `BN`) to `email_templates.py` with UTF-8 Bangla templates and embed a Bangla TTF font (`NotoSansBengali`) in `invoice_pdf.py`.

### 5. [MEDIUM] Resend Template Alias Collision & Env Lookup Split
- **Evidence:** `email_templates.py:503-504` maps both `subscription_confirmation` and `invoice_notification` to `"subscription-invoice"` despite distinct variable sets (`plan_name`/`transaction_reference` vs `due_date`/`billing_url`). Additionally `email_providers.py` reads `os.getenv(...)` instead of `settings`.
- **Required Remediation:** Separate published Resend template aliases (`subscription-confirmation` vs `subscription-invoice`) and centralize config reads on `settings`.

### 6. [MEDIUM] Missing Triggers & Frontend Delivery Visibility
- **Evidence:** `contact/page.tsx` does not submit to backend; `guardians.py:1010` (`/onboard`), `students.py:1003`, `guardians.py:1073`, and `users.py:64` do not send emails; zero frontend pages consume `/api/v1/email/delivery-logs` or `/marketing/opt-in`.

