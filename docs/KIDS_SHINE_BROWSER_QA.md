# Kids Shine International School — Live Browser QA Report

**Document ID:** `docs/KIDS_SHINE_BROWSER_QA.md`  
**Date:** 2026-12-05  
**Target Environment:** Local Next.js Production Server (`http://127.0.0.1:3015`) + FastAPI API (`http://127.0.0.1:8015`) connected to live Supabase PostgreSQL (`b1c2d3e4f5a6 (head)`)  
**Browser Engine:** Headless Google Chrome via Chrome DevTools Protocol (CDP)

---

## 1. Route & Viewport Matrix (Final Verification Pass)

All 25 captures across Desktop (`1440x900`), Tablet (`768x1024`), Mobile Large (`430x932`), and Mobile Small (`375x812`) completed with **HTTP 200**, **0 horizontal overflow**, **0 broken images**, **0 unlabelled form controls**, **0 console/hydration errors**, and **0 failed network requests**:

| Check ID | Route | Viewport | Status | Overflow (`scrollW/innerW`) | Console / Net Errors | Unlabelled Inputs | Screenshot |
| :--- | :--- | :--- | :---: | :---: | :---: | :---: | :--- |
| `01_home_desktop` | `/school/kidsshine` (EN) | `1440x900` | 200 | `false` (`1436/1440`) | `0 / 0` | `0` | [01_home_desktop.png](file:///Users/tashfinyousuf/Python/SCHOOL_OS/docs/ui-audit/kidsshine/01_home_desktop.png) |
| `02_home_tablet` | `/school/kidsshine` | `768x1024` | 200 | `false` (`768/768`) | `0 / 0` | `0` | [02_home_tablet.png](file:///Users/tashfinyousuf/Python/SCHOOL_OS/docs/ui-audit/kidsshine/02_home_tablet.png) |
| `03_home_mobile_430` | `/school/kidsshine` | `430x932` | 200 | `false` (`430/430`) | `0 / 0` | `0` | [03_home_mobile_430.png](file:///Users/tashfinyousuf/Python/SCHOOL_OS/docs/ui-audit/kidsshine/03_home_mobile_430.png) |
| `04_home_mobile_375` | `/school/kidsshine` | `375x812` | 200 | `false` (`375/375`) | `0 / 0` | `0` | [04_home_mobile_375.png](file:///Users/tashfinyousuf/Python/SCHOOL_OS/docs/ui-audit/kidsshine/04_home_mobile_375.png) |
| `05_home_bn_desktop` | `/school/kidsshine` (BN Toggle) | `1440x900` | 200 | `false` (`1436/1440`) | `0 / 0` | `0` | [05_home_bn_desktop.png](file:///Users/tashfinyousuf/Python/SCHOOL_OS/docs/ui-audit/kidsshine/05_home_bn_desktop.png) |
| `06_home_mobile_menu_375` | `/school/kidsshine` (Drawer Open) | `375x812` | 200 | `false` (`375/375`) | `0 / 0` | `0` | [06_home_mobile_menu_375.png](file:///Users/tashfinyousuf/Python/SCHOOL_OS/docs/ui-audit/kidsshine/06_home_mobile_menu_375.png) |
| `07_about_desktop` | `/school/kidsshine/about` | `1440x900` | 200 | `false` (`1436/1440`) | `0 / 0` | `0` | [07_about_desktop.png](file:///Users/tashfinyousuf/Python/SCHOOL_OS/docs/ui-audit/kidsshine/07_about_desktop.png) |
| `08_about_mobile_375` | `/school/kidsshine/about` | `375x812` | 200 | `false` (`375/375`) | `0 / 0` | `0` | [08_about_mobile_375.png](file:///Users/tashfinyousuf/Python/SCHOOL_OS/docs/ui-audit/kidsshine/08_about_mobile_375.png) |
| `09_academics_desktop` | `/school/kidsshine/academics` | `1440x900` | 200 | `false` (`1436/1440`) | `0 / 0` | `0` | [09_academics_desktop.png](file:///Users/tashfinyousuf/Python/SCHOOL_OS/docs/ui-audit/kidsshine/09_academics_desktop.png) |
| `10_academics_mobile_375` | `/school/kidsshine/academics` | `375x812` | 200 | `false` (`375/375`) | `0 / 0` | `0` | [10_academics_mobile_375.png](file:///Users/tashfinyousuf/Python/SCHOOL_OS/docs/ui-audit/kidsshine/10_academics_mobile_375.png) |
| `11_admissions_desktop` | `/school/kidsshine/admissions` | `1440x900` | 200 | `false` (`1436/1440`) | `0 / 0` | `0` | [11_admissions_desktop.png](file:///Users/tashfinyousuf/Python/SCHOOL_OS/docs/ui-audit/kidsshine/11_admissions_desktop.png) |
| `12_admissions_mobile_375` | `/school/kidsshine/admissions` | `375x812` | 200 | `false` (`375/375`) | `0 / 0` | `0` | [12_admissions_mobile_375.png](file:///Users/tashfinyousuf/Python/SCHOOL_OS/docs/ui-audit/kidsshine/12_admissions_mobile_375.png) |
| `13_notices_desktop` | `/school/kidsshine/notices` | `1440x900` | 200 | `false` (`1436/1440`) | `0 / 0` | `0` | [13_notices_desktop.png](file:///Users/tashfinyousuf/Python/SCHOOL_OS/docs/ui-audit/kidsshine/13_notices_desktop.png) |
| `14_notices_mobile_375` | `/school/kidsshine/notices` | `375x812` | 200 | `false` (`375/375`) | `0 / 0` | `0` | [14_notices_mobile_375.png](file:///Users/tashfinyousuf/Python/SCHOOL_OS/docs/ui-audit/kidsshine/14_notices_mobile_375.png) |
| `15_gallery_desktop` | `/school/kidsshine/gallery` | `1440x900` | 200 | `false` (`1436/1440`) | `0 / 0` | `0` | [15_gallery_desktop.png](file:///Users/tashfinyousuf/Python/SCHOOL_OS/docs/ui-audit/kidsshine/15_gallery_desktop.png) |
| `16_gallery_mobile_375` | `/school/kidsshine/gallery` | `375x812` | 200 | `false` (`375/375`) | `0 / 0` | `0` | [16_gallery_mobile_375.png](file:///Users/tashfinyousuf/Python/SCHOOL_OS/docs/ui-audit/kidsshine/16_gallery_mobile_375.png) |
| `17_teachers_desktop` | `/school/kidsshine/teachers` | `1440x900` | 200 | `false` (`1436/1440`) | `0 / 0` | `0` | [17_teachers_desktop.png](file:///Users/tashfinyousuf/Python/SCHOOL_OS/docs/ui-audit/kidsshine/17_teachers_desktop.png) |
| `18_teachers_mobile_375` | `/school/kidsshine/teachers` | `375x812` | 200 | `false` (`375/375`) | `0 / 0` | `0` | [18_teachers_mobile_375.png](file:///Users/tashfinyousuf/Python/SCHOOL_OS/docs/ui-audit/kidsshine/18_teachers_mobile_375.png) |
| `19_contact_desktop` | `/school/kidsshine/contact` | `1440x900` | 200 | `false` (`1436/1440`) | `0 / 0` | `0` | [19_contact_desktop.png](file:///Users/tashfinyousuf/Python/SCHOOL_OS/docs/ui-audit/kidsshine/19_contact_desktop.png) |
| `20_contact_mobile_375` | `/school/kidsshine/contact` | `375x812` | 200 | `false` (`375/375`) | `0 / 0` | `0` | [20_contact_mobile_375.png](file:///Users/tashfinyousuf/Python/SCHOOL_OS/docs/ui-audit/kidsshine/20_contact_mobile_375.png) |
| `21_admin_overview_desktop` | `/dashboard/website` | `1440x900` | 200 | `false` (`1440/1440`) | `0 / 0` | `0` | [21_admin_overview_desktop.png](file:///Users/tashfinyousuf/Python/SCHOOL_OS/docs/ui-audit/kidsshine/21_admin_overview_desktop.png) |
| `22_admin_leads_desktop` | `/dashboard/website` (Leads Tab) | `1440x900` | 200 | `false` (`1440/1440`) | `0 / 0` | `0` | [22_admin_leads_desktop.png](file:///Users/tashfinyousuf/Python/SCHOOL_OS/docs/ui-audit/kidsshine/22_admin_leads_desktop.png) |
| `23_admin_gallery_desktop` | `/dashboard/website` (Gallery Tab) | `1440x900` | 200 | `false` (`1440/1440`) | `0 / 0` | `0` | [23_admin_gallery_desktop.png](file:///Users/tashfinyousuf/Python/SCHOOL_OS/docs/ui-audit/kidsshine/23_admin_gallery_desktop.png) |
| `24_admin_sync_desktop` | `/dashboard/website` (Sync Tab) | `1440x900` | 200 | `false` (`1440/1440`) | `0 / 0` | `0` | [24_admin_sync_desktop.png](file:///Users/tashfinyousuf/Python/SCHOOL_OS/docs/ui-audit/kidsshine/24_admin_sync_desktop.png) |
| `25_admin_overview_mobile_375` | `/dashboard/website` | `375x812` | 200 | `false` (`375/375`) | `0 / 0` | `0` | [25_admin_overview_mobile_375.png](file:///Users/tashfinyousuf/Python/SCHOOL_OS/docs/ui-audit/kidsshine/25_admin_overview_mobile_375.png) |

---

## 2. Issues Found During Live Browser QA & Verified Resolutions

| ID | Severity | Reproduction Steps & Observed Defect | Resolution & Verification |
| :--- | :---: | :--- | :--- |
| **QA-01** | **HIGH** | In Pass 1 (`01_home_desktop.png`, `04_home_mobile_375.png`, `11_admissions_desktop.png`), the global `<PWAInstallPrompt />` overlay (`"Install EducationOS App"`) rendered over `/school/kidsshine/*`, obstructing the Admission Tracker inputs and overlapping the floating WhatsApp CTA. | Updated `frontend/components/PWAInstallPrompt.tsx` to return `null` on `/school*` and `/portal*` routes. Verified in Pass 2/3 that public pages have zero SaaS PWA overlay and the green WhatsApp CTA displays cleanly. |
| **QA-02** | **HIGH** | In Pass 1 (`07_about_desktop.png`), unapproved CMS prompt text (`[Pending School Admin Approval]` / `[প্রশাসনিক অনুমোদনের অপেক্ষায়]...`) rendered directly to parents on `/about`, and Home intro mentioned `"Education OS Website Manager"`. | Filtered `[Pending` / `[প্রশাসনিক অনুমোদনের অপেক্ষায়]` placeholders out of `SchoolAboutView` in `frontend/components/school-site/SchoolSubpages.tsx`, updated `backend/scripts/seed_kidsshine_website.py`, and synced Supabase so `/about` displays only verified institutional copy. |
| **QA-03** | **MEDIUM** | In Pass 1 (`09_academics_desktop.png`), `/academics` displayed two empty duplicate `Class 5` cards under "Curriculum & Subjects" pulled from unpopulated DB rows alongside the 8 class program cards. | Updated `SchoolAcademicsView` in `frontend/components/school-site/SchoolSubpages.tsx` to deduplicate and display DB `grade_levels` cards only when subjects or descriptions exist; re-verified cleanly in Pass 2 (`09_academics_desktop.png`). |
| **QA-04** | **MEDIUM** | In Pass 1/2, `11_admissions_desktop` had 9 unlabelled inputs, `13_notices_desktop` had 1 unlabelled search input, and `23_admin_gallery_desktop` had 3 unlabelled inputs (`unlabelledInputs > 0`). | Bound explicit `htmlFor`/`id` pairs across Inquiry & Status Tracker forms, added `sr-only` `<label>` + `aria-label` on Notice search, and added `aria-label` on Album inputs. Pass 3 measured `unlabelledInputs=0` across all 25 captures. |
| **QA-05** | **LOW** | In Pass 1/2 (`01_home_desktop.png`, `04_home_mobile_375.png`), `"Kids Shine International School"` truncated to `"Kids Shine..."` in the sticky header due to `truncate` inside the flex row. | Adjusted header brand container and nav spacing in `frontend/components/school-site/SchoolSiteShell.tsx` (`line-clamp-2`, compact nav padding). Pass 3 screenshots (`01_home_desktop.png`, `02_home_tablet.png`, `03_home_mobile_430.png`) show full school name unclipped. |
