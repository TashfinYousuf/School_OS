# Payment & Billing Forensic Audit (School Finance & SaaS Billing)

**Audit Date:** 2026-11-30 (Asia/Dhaka)  
**Scope:** Domain A (School Student Fees, Invoices, Receipts, Admissions, Reversals) and Domain B (EducationOS SaaS Subscriptions, Gateways, Entitlements, Lifecycle Worker).

---

## 1. Classification Matrix

| Capability | Classification | Reference | Automated Tests | Live Verified |
| :--- | :--- | :--- | :--- | :--- |
| **School Fee Ledger & Cash Desk Collection** | Implemented (`?search=` bug fixed in workspace) | `finance.py:236-328, 839-995`, `models/finance.py` | `test_stage06_finance.py`, `test_security_forensic_remediation.py` | Not verified end-to-end live on prod |
| **Guardian & Student Fee Portal (`fee-summary`)** | Implemented (Teacher access bug closed in workspace) | `finance.py:571-765`, `dashboard/finance/page.tsx` | `test_rc4_bugfixes.py` (needs PG), `test_guardian_student_isolation.py` | Requires live guardian login UAT |
| **Student Fee Invoices & Line Items** | **Backend-Only (Missing UI & `ISSUED` balance bug)** | `finance.py:1132-1299`, `students.py:299` | `test_stage06_finance.py` | No UI in `/dashboard/finance` |
| **School Finance Reversals / Refunds** | **Backend-Only (No UI; accounting reversal only)** | `finance.py:1350-1443` | `test_stage06_finance.py` | No gateway refund API |
| **Admission Fee Invoices & Receipts** | Implemented (`FeePayment` ledger sync missing) | `admissions.py:769-980`, `dashboard/admissions/page.tsx` | `test_admission_models_and_payments.py` | Verified admissions bypass closed |
| **Outstanding Dues / Defaulters Report** | **Completely Missing** | N/A | N/A | N/A |
| **School MFS/Bank Gateways (`bKash/Nagad/SSLCommerz`)** | **Mocked / Stubbed Webhook Handler Only** | `services/payment_providers.py`, `finance.py:1001` | `test_stage06_finance.py` (mocked) | Zero real gateway APIs; webhook requires JWT! |
| **SaaS Subscription Manual Claims & Superadmin Custody** | Implemented & Unit-Tested (`01705-587837` manual flow) | `billing.py:361-612, 804-1130`, `dashboard/settings/page.tsx` | `test_stage12_subscription_billing.py`, `test_trial_and_manual_payment.py` | Not live-tested end-to-end |
| **SaaS Gateway Automated Checkout / IPN (`bKash/Nagad/SSLCommerz`)** | **Mocked / Completely Missing Live APIs** | `billing.py:409, 613-781` | Generic HMAC test only | Fake URL `payment.educationos.app`; `PAYMENT_WEBHOOK_SECRET` unset in Render |
| **SaaS Entitlements & Quota Gating** | **Backend-Only (Not Attached to Any Route)** | `services/entitlement.py`, `models/billing.py` | `test_stage12_subscription_billing.py` | Suspended tenants are NOT blocked on endpoints |
| **SaaS Lifecycle Dunning Worker** | **Backend-Only (Not Scheduled in Prod)** | `workers/billing_lifecycle_worker.py` | `test_stage12_subscription_billing.py` | No Render cron/worker configured |

---

## 2. Critical & High Ledger Integrity Findings

### Domain A — School Finance
1. **[HIGH] Ledger Search `?search=` 500 Crash — CLOSED IN WORKSPACE (`finance.py:261-262`):** Referenced non-existent `FeePayment.transaction_id` & `receipt_no`; fixed to `provider_transaction_id` & `receipt_number` (`test_security_forensic_remediation.py`).
2. **[HIGH] External School Payment Webhooks Blocked by User JWT Dependency (`finance.py:1007`):** `POST /api/v1/finance/webhook/{provider_name}` requires `Depends(get_current_tenant_id)` (JWT header), rejecting external bKash/Nagad/SSLCommerz server-to-server callbacks. Additionally, no admin manual reconciliation UI/endpoint exists for `PENDING` school MFS payments.
3. **[HIGH] Teachers Permitted on Student Financial Endpoints — CLOSED IN WORKSPACE (`finance.py:587, 1313`):** Removed `"teacher"` from `portal/fee-summary` and `receipts/{payment_id}` to enforce `rbac.py` least privilege.
4. **[MEDIUM] Silent UI Bugs & Ledger Gaps:**
   - `CollectFeePayload.discount` (`finance.py:54`) is submitted by `dashboard/finance/page.tsx:388` but ignored server-side.
   - `verify_admission_payment` (`admissions.py:856`) marks `Invoice=PAID` without recording a `FeePayment` row, excluding admission collections from `/finance/summary` and `/reports/monthly`.
   - `students.py:299` omits `"ISSUED"` and `"OVERDUE"` when computing `outstanding_balance`.
   - `InvoicePDFService` generates PDFs for emails only; no direct PDF download endpoint exists for browser receipts.

### Domain B — EducationOS SaaS Billing
5. **[CRITICAL — COMMERCIAL BLOCKER] Zero Live Payment Gateway APIs (Manual Claim Mode Only):** `BKashMerchantProvider`, `NagadProvider`, `SSLCommerzProvider`, and `billing.py` execute zero HTTP requests to bKash Tokenized Checkout, Nagad PGW, or SSLCommerz Session/IPN Validation APIs. `checkout_url` points to unhosted `https://payment.educationos.app/...`. **Do not enable automated merchant collection without authorized gateway credentials and native IPN validation.**
6. **[HIGH] Contradictory Lifecycle State Machines & Unenforced Suspension (`billing.py:324-330` vs `entitlement.py:159-213`):** `GET /billing/status` immediately downgrades expired plans to `free_trial / EXPIRED` bypassing `GRACE_PERIOD -> SUSPENDED`, while `require_active_subscription` and `require_entitlement` are unused on every API router.
7. **[HIGH] Disconnected Pricing Engines (`billing.py` PRICING_PLANS vs `pricing_engine.py` vs `plan_versions` DB):** Public onboarding/pricing calculator quotes dynamic modular prices via `pricing_engine.py`, whereas `/billing/checkout` strictly bills 7 static `PRICING_PLANS` (`settings/page.tsx:1245` only shows 6).
8. **[HIGH] `/admin/reverse-payment` Voids All Tenant Paid Invoices (`billing.py:1081-1084`):** Because `BillingInvoice` lacks a `payment_id`/`payment_reference` FK, reversing one payment marks **all** historical `PAID` invoices for that tenant as `VOID`. Add a `payment_id` FK before exposing payment reversals in admin UI.

