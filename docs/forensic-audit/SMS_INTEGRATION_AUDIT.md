# SMS Infrastructure Forensic Audit

**Audit Date:** 2026-11-30 (Asia/Dhaka)  
**Scope:** SMS gateway adapters, OTP/attendance/fee/notice SMS triggers, DLR webhooks, retries, cost controls, and Bangladesh BTRC compliance.

---

## 1. Classification Matrix

| Capability | Classification | Code Reference | Evidence & Status |
| :--- | :--- | :--- | :--- |
| **SMS Provider Adapter (`greenweb`, `osel`, `sslwireless`, generic)** | **Mocked / Sandbox Code Only (Unconfigured in Prod)** | `services/communication_providers.py:265-480` | `render.yaml` has zero `SMS_*` env vars. Zero live gateway tests executed. |
| **Provider Configured Check (`is_configured()`)** | **Bug Fixed in Workspace** | `communication_providers.py:294-300` | Previously returned `True` for `greenweb`/`osel`/`sslwireless` even with empty API keys; fixed + unit-tested in `test_security_forensic_remediation.py`. |
| **Manual Admin Dispatch (`POST /communication/dispatch-sms`)** | **Backend-Only (Bypassing Outbox & UI)** | `endpoints/communication.py:324-335` | Sends synchronously; no `NotificationOutbox`, no retries, no rate limit, no frontend UI. |
| **OTP SMS Delivery** | **Completely Missing** | `auth.py`, `communication_providers.py` | Zero SMS OTP code exists anywhere. |
| **Attendance Absentee SMS** | **Completely Missing (Contradicts Website Claims)** | `attendance.py`, `app/docs/page.tsx:64,178` | Only saves attendance rows; `app/page.tsx` & `docs/page.tsx` overstate automated SMS queuing. |
| **Fee Reminders & Payment Confirmation SMS** | **Completely Missing** | `finance.py`, `billing.py` | Email-only; guardians only have manual WhatsApp `wa.me` template text. |
| **Emergency Notices SMS** | **Completely Missing** | `notices.py:34-114` | `/compose` generates AI draft string; `POST /notices/` saves DB row only. |
| **Academy Exam Result Dispatch (`dispatch-result-sms`)** | **Stub / Non-Functional** | `endpoints/academy.py:735-784` | Checks `SMS_GATEWAY_URL`, returns `"QUEUED"` string without calling `SmsProvider` or `NotificationOutbox`. |
| **Delivery Reports (DLR Webhooks)** | **Completely Missing** | N/A | No callback route or gateway message ID correlation for SMS DLRs. |
| **Provider Fallback & Cost/Credit Controls** | **Completely Missing** | `pricing_engine.py:164` | Bills `sms_bundle_500` in quotes, with zero credit ledger, balance deduction, or quota enforcement. |
| **Bangladesh BTRC Sender ID & Bangla Unicode SMS** | **Partially Implemented / Non-Compliant** | `communication_providers.py:280,340,378` | Defaults `SMS_SENDER_ID="EDUSYS"`, GreenWeb omits `sender_id` and uses plain HTTP, `osel` hardcodes `"type": "TEXT"` (breaks Bangla UCS-2), Bangla numerals `০-৯` fail ASCII MSISDN cleaning. |

---

## 2. Critical & High Gaps

1. **[HIGH] False Marketing / Documentation Claims vs. Reality:** Public site (`frontend/app/page.tsx:191`, `docs/page.tsx:64,178`, `solutions/schools/page.tsx:21`) advertises automated SMS/WhatsApp queues for attendance and dues; backend has zero automated SMS triggers.
2. **[HIGH] False-Positive Health Status — FIXED IN WORKSPACE:** `SmsProvider.is_configured()` previously reported `"READY"` when `SMS_GATEWAY_PROVIDER=greenweb` was set without `GREENWEB_API_KEY`. Now requires non-empty gateway credentials.
3. **[HIGH] Insecure Plain HTTP & Missing Bangla/BTRC Controls:** `GreenWeb` (`http://api.greenweb.com.bd/api.php`) sends API tokens over unencrypted HTTP; no UCS-2 Bangla encoding toggle or segment counter (`70 chars/segment`) exists; no per-tenant BTRC masking ID configuration exists.
4. **[HIGH] Unthrottled Synchronous Dispatch & Missing Cost Ledger:** `POST /api/v1/communication/dispatch-sms` bypasses `RateLimiterService`, bypasses `NotificationOutbox`, and does not enforce `sms_bundle_500` quotas.

---

## 3. Recommended Remediation
1. Update marketing/docs copy immediately to distinguish manual WhatsApp link sharing vs. optional SMS gateway add-on until live SMS is activated.
2. Route all SMS sends through `NotificationOutbox(channel="SMS")` with `RateLimiterService`, SMS credit ledger enforcement, DLR webhook support, HTTPS-only GreenWeb URL, and UCS-2 Bangla auto-detection (`[^\x00-\x7F]`).
3. Provision authorized BTRC-registered masking/non-masking credentials (SSLWireless / GreenWeb / Onnorokom) in Render and verify live test delivery to an owner test number before enabling school-wide alerts.

