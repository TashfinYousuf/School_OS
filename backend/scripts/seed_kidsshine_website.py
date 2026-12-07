#!/usr/bin/env python3
"""
Idempotent seed script for Kids Shine International School (KSIS) Institutional Website.
Populates ONLY owner-verified facts into the Education OS authoritative database for
tenant_id = 1dcd99ff-0c62-4a45-a6d9-a06a6b5b3b31.

Unverified sections (establishment year, EIIN, history, leaflet facility claims,
leadership profiles, class-wise fee table) are explicitly tagged REQUIRES_ADMIN_APPROVAL
and never fabricated.
"""
import datetime
import os
import sys
import uuid

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from sqlalchemy import text

from app.core.database import SessionLocal
from app.models.domain import TenantDomain
from app.models.notice import Notice
from app.models.tenant import SchoolProfile, Tenant
from app.models.website import (
    SchoolEvent,
    WebsiteConfig,
    WebsiteContentRevision,
    WebsiteGalleryAlbum,
)
from app.services.website_service import emit_website_sync_event, extract_config_snapshot

KSIS_TENANT_ID = "1dcd99ff-0c62-4a45-a6d9-a06a6b5b3b31"


def main() -> None:
    db = SessionLocal()
    try:
        if db.bind and db.bind.dialect.name == "postgresql":
            db.execute(text("SELECT set_config('app.current_tenant_id', :tid, true)"), {"tid": KSIS_TENANT_ID})

        tenant = db.query(Tenant).filter(Tenant.id == uuid.UUID(KSIS_TENANT_ID)).first()
        if not tenant:
            print(f"SKIP: Tenant {KSIS_TENANT_ID} not found in database.")
            return

        # 1. Align SchoolProfile with verified institutional contact details
        profile = db.query(SchoolProfile).filter(SchoolProfile.tenant_id == KSIS_TENANT_ID).first()
        if profile:
            profile.school_name = "Kids Shine International School"
            profile.address = "Nazrul Avenue, Kandirpar, Cumilla, Bangladesh"
            profile.contact_phone = "01971122084"
            profile.contact_email = "kidsshineschool@gmail.com"
            profile.academic_year = "2026-27"

        # 2. Ensure verified KSIS WebsiteConfig exists (slug = "kidsshine")
        cfg = db.query(WebsiteConfig).filter(WebsiteConfig.tenant_id == KSIS_TENANT_ID).first()
        now = datetime.datetime.now(datetime.timezone.utc)

        theme_config = {
            "primary_navy": "#173B67",
            "royal_blue": "#285C91",
            "accent_gold": "#D9A441",
            "surface_ivory": "#FAF9F5",
            "soft_blue": "#EEF4F9",
            "text_primary": "#263445",
            "text_secondary": "#64748B",
            "border_color": "#E5E9EF",
            "accent_emerald": "#477C68",
            "accent_crimson": "#B83A3A",
            "font_en": "Plus Jakarta Sans",
            "font_bn": "Hind Siliguri",
        }

        brand_identity = {
            "school_name": "Kids Shine International School",
            "school_name_bn": "কিডস শাইন ইন্টারন্যাশনাল স্কুল",
            "short_code": "KSIS",
            "tagline": "Warm, Structured Early & Primary Learning in Cumilla",
            "tagline_bn": "কুমিল্লায় যত্নশীল ও সুশৃঙ্খল প্রাথমিক শিক্ষার বিশ্বস্ত প্রতিষ্ঠান",
            "logo_url": "",  # Upload official KSIS circular logo via Media Library
            "hero_image_url": "",  # Upload authentic KSIS campus building photograph via Media Library
            "academic_session": "2026–27",
            "admission_classes": "Play Group to Class 5",
            "admission_classes_bn": "প্লে গ্রুপ থেকে পঞ্চম শ্রেণি",
            "primary_phone": "01971122084",
            "whatsapp_phone": "01857332071",
            "backup_phone": "01711122084",
            "email": "kidsshineschool@gmail.com",
            "address": "Nazrul Avenue, Kandirpar, Cumilla, Bangladesh",
            "address_bn": "নজরুল অ্যাভিনিউ, কান্দিরপাড়, কুমিল্লা, বাংলাদেশ",
            "office_hours": "Sunday – Thursday: 8:00 AM – 2:30 PM",
            "office_hours_bn": "রবিবার – বৃহস্পতিবার: সকাল ৮:০০টা – দুপুর ২:৩০টা",
            "website_domain": "kidsshinebd.com",
            "facebook_handle": "@kidsshineschool",
            "facebook_url": "https://www.facebook.com/kidsshineschool",
            "youtube_url": "",
            "map_embed_url": "",
            "map_link": "https://maps.google.com/?q=Nazrul+Avenue+Kandirpar+Cumilla+Bangladesh",
            "technology_partner": "Education OS",
            "admission_offer_summary": "25–30% admission fee waiver opportunity across eligible classes for Session 2026–27",
            "admission_offer_summary_bn": "২০২৬–২৭ শিক্ষাবর্ষে শ্রেণিভেদে ভর্তি ফিতে ২৫–৩০% পর্যন্ত ছাড়ের সুযোগ",
            "analytics_enabled": False,
            "analytics_consent_required": True,
        }

        home_sections = {
            "hero_badge_en": "Admissions Open — Academic Session 2026–27",
            "hero_badge_bn": "ভর্তি চলছে — শিক্ষাবর্ষ ২০২৬–২৭",
            "hero_headline_en": "Kids Shine International School",
            "hero_headline_bn": "কিডস শাইন ইন্টারন্যাশনাল স্কুল",
            "hero_subheadline_en": "Play Group to Class 5 at Nazrul Avenue, Kandirpar, Cumilla — unified with Education OS for transparent parent-school communication.",
            "hero_subheadline_bn": "নজরুল অ্যাভিনিউ, কান্দিরপাড়, কুমিল্লায় প্লে গ্রুপ থেকে পঞ্চম শ্রেণি পর্যন্ত পাঠদান — অভিভাবকদের সাথে স্বচ্ছ যোগাযোগে এডুকেশন ওএস যুক্ত।",
            "hero_autoplay_interval_ms": 5000,
            "hero_slides": [
                {
                    "id": "slide-1",
                    "image_url": "",
                    "desktop_focal_point": "center center",
                    "mobile_focal_point": "center center",
                    "badge_en": "Admissions Open — Session 2026–27",
                    "badge_bn": "ভর্তি চলছে — শিক্ষাবর্ষ ২০২৬–২৭",
                    "headline_en": "Nurturing Confident Young Learners in Cumilla",
                    "headline_bn": "কুমিল্লায় শিশুদের আত্মবিশ্বাসী ও সুশৃঙ্খল শিক্ষার ভিত্তি",
                    "description_en": "Structured early childhood and primary education from Play Group to Class 5 at Nazrul Avenue, Kandirpar — with 25–30% admission fee waiver opportunity.",
                    "description_bn": "নজরুল অ্যাভিনিউ, কান্দিরপাড়, কুমিল্লায় প্লে গ্রুপ থেকে পঞ্চম শ্রেণি পর্যন্ত যত্নশীল পাঠদান — ভর্তি ফিতে ২৫–৩০% পর্যন্ত ছাড়ের সুযোগ।",
                    "cta_label_en": "Admission Inquiry",
                    "cta_label_bn": "ভর্তি অনুসন্ধান",
                    "cta_href": "/admissions",
                    "secondary_cta_label_en": "Academic Programs",
                    "secondary_cta_label_bn": "একাডেমিক কার্যক্রম",
                    "secondary_cta_href": "/programs",
                },
                {
                    "id": "slide-2",
                    "image_url": "",
                    "desktop_focal_point": "center center",
                    "mobile_focal_point": "center top",
                    "badge_en": "Play Group to Class 5",
                    "badge_bn": "প্লে গ্রুপ থেকে পঞ্চম শ্রেণি",
                    "headline_en": "Attentive Classrooms & Guided Academic Growth",
                    "headline_bn": "যত্নশীল শ্রেণিকক্ষ ও সুপরিকল্পিত পাঠ্যক্রম",
                    "description_en": "Balanced Bengali & English literacy, foundational numeracy, moral values, and regular progress evaluations tailored for young minds.",
                    "description_bn": "বাংলা ও ইংরেজি দক্ষতা, গণিতের দৃঢ় ভিত্তি, নৈতিক শিক্ষা এবং নিয়মিত মূল্যায়নের সমন্বিত শিক্ষাব্যবস্থা।",
                    "cta_label_en": "Explore Class Routine",
                    "cta_label_bn": "ক্লাস রুটিন দেখুন",
                    "cta_href": "/class-routine",
                    "secondary_cta_label_en": "Fee Structure",
                    "secondary_cta_label_bn": "ফি কাঠামো",
                    "secondary_cta_href": "/fee-structure",
                },
                {
                    "id": "slide-3",
                    "image_url": "",
                    "desktop_focal_point": "center center",
                    "mobile_focal_point": "center center",
                    "badge_en": "Connected Smart School — Education OS",
                    "badge_bn": "স্মার্ট স্কুল প্ল্যাটফর্ম — এডুকেশন ওএস",
                    "headline_en": "Real-Time Parent & School Transparency",
                    "headline_bn": "অভিভাবক ও স্কুলের মধ্যে স্বচ্ছ ডিজিটাল যোগাযোগ",
                    "description_en": "Official notices, daily attendance, exam schedules, marks distribution, and digital progress cards unified in one secure parent portal.",
                    "description_bn": "অফিশিয়াল নোটিশ, দৈনিক হাজিরা, পরীক্ষার সময়সূচি, নম্বর বণ্টন ও ডিজিটাল প্রগ্রেস কার্ড এখন এক পোর্টালে।",
                    "cta_label_en": "Parent Portal",
                    "cta_label_bn": "অভিভাবক পোর্টাল",
                    "cta_href": "/parent-portal",
                    "secondary_cta_label_en": "Official Notices",
                    "secondary_cta_label_bn": "নোটিশ বোর্ড",
                    "secondary_cta_href": "/notices",
                },
            ],
            "visibility": {
                "announcement_bar": True,
                "notices": True,
                "introduction": True,
                "principal_welcome": True,
                "why_choose": True,
                "academic_programs": True,
                "special_programs": True,
                "gallery": True,
                "academic_info": True,
                "admissions": True,
                "parent_portal": True,
            },
            "principal_welcome": {
                "name": "",
                "name_bn": "",
                "designation_en": "Principal, Kids Shine International School",
                "designation_bn": "অধ্যক্ষ, কিডস শাইন ইন্টারন্যাশনাল স্কুল",
                "photo_url": "",
                "title_en": "A Warm Welcome to Families in Cumilla",
                "title_bn": "অভিভাবক ও শিক্ষার্থীদের প্রতি শুভেচ্ছা",
                "message_en": "At Kids Shine International School, every child is guided with warmth, structured discipline, and attentive care from Play Group through Class 5. Together with parents through Education OS, we foster curiosity, integrity, and lifelong confidence.",
                "message_bn": "কিডস শাইন ইন্টারন্যাশনাল স্কুলে প্রতিটি শিশুকে প্লে গ্রুপ থেকে পঞ্চম শ্রেণি পর্যন্ত যত্ন, শৃঙ্খলা ও ভালোবাসার সাথে গড়ে তোলা হয়। এডুকেশন ওএস-এর মাধ্যমে অভিভাবকদের সাথে স্বচ্ছ সমন্বয়ে আমরা শিশুদের উজ্জ্বল ভবিষ্যৎ নির্মাণে প্রতিশ্রুতিবদ্ধ।",
                "approval_status": "REQUIRES_ADMIN_APPROVAL",
            },
            "why_choose_items": [
                {
                    "title_en": "Child-Safe Kandirpar Campus",
                    "title_bn": "নিরাপদ ও পরিচ্ছন্ন ক্যাম্পাস",
                    "detail_en": "Centrally located at Nazrul Avenue, Kandirpar, Cumilla with supervised classrooms designed for early and primary learners.",
                    "detail_bn": "কুমিল্লার কান্দিরপাড়ের নজরুল অ্যাভিনিউতে অবস্থিত প্রাক-প্রাথমিক ও প্রাথমিক শিক্ষার্থীদের উপযোগী নিরাপদ পরিবেশ।",
                },
                {
                    "title_en": "Balanced Bilingual Foundation",
                    "title_bn": "বাংলা ও ইংরেজির সমন্বিত ভিত্তি",
                    "detail_en": "Structured literacy, spoken confidence, and clear numeracy progression from Play Group to Class 5.",
                    "detail_bn": "প্লে গ্রুপ থেকে পঞ্চম শ্রেণি পর্যন্ত পঠন, লিখন ও গণিতে সুশৃঙ্খল ও আনন্দময় ভিত্তি গঠন।",
                },
                {
                    "title_en": "Attentive Educator Guidance",
                    "title_bn": "যত্নশীল শিক্ষকমণ্ডলী",
                    "detail_en": "Dedicated teachers focused on individual attention, positive habits, and steady academic progress.",
                    "detail_bn": "প্রতিটি শিক্ষার্থীর প্রতি ব্যক্তিগত মনোযোগ ও ইতিবাচক শিক্ষণ অভ্যাসে নিবেদিত শিক্ষকবৃন্দ।",
                },
                {
                    "title_en": "Unified Education OS Portal",
                    "title_bn": "এডুকেশন ওএস স্মার্ট পোর্টাল",
                    "detail_en": "Parents receive verified digital notices, class routines, attendance updates, and fee records in real time.",
                    "detail_bn": "অভিভাবকেরা তাৎক্ষণিক নোটিশ, ক্লাস রুটিন, হাজিরা ও ফি-সংক্রান্ত তথ্য সরাসরি দেখতে পারেন।",
                },
            ],
            "special_programs": [
                {
                    "tag_en": "Literacy & Phonics",
                    "tag_bn": "ভাষা ও ফনিক্স",
                    "title_en": "Early Reading & Spoken English Club",
                    "title_bn": "ইংরেজি ও বাংলা পঠন ও উচ্চারণ চর্চা",
                    "summary_en": "Guided phonics, reading comprehension, and confident classroom speaking from Play Group onward.",
                    "summary_bn": "প্রাক-প্রাথমিক স্তর থেকেই শুদ্ধ উচ্চারণ, পঠন ও সাবলীল কথোপকথন অনুশীলন।",
                },
                {
                    "tag_en": "STEM Foundation",
                    "tag_bn": "গণিত ও বিজ্ঞান",
                    "title_en": "Primary Numeracy & Discovery Lab",
                    "title_bn": "প্রাথমিক গণিত ও বিজ্ঞান অনুসন্ধান",
                    "summary_en": "Hands-on problem solving, mental math fluency, and curiosity-driven primary science activities.",
                    "summary_bn": "হাতে-কলমে গাণিতিক অনুশীলন ও কৌতূহল-ভিত্তিক প্রাথমিক বিজ্ঞান কার্যক্রম।",
                },
                {
                    "tag_en": "Character & Culture",
                    "tag_bn": "নৈতিকতা ও সংস্কৃতি",
                    "title_en": "Moral Values, Art & Cultural Enrichment",
                    "title_bn": "নৈতিক শিক্ষা, চারুকলা ও সাংস্কৃতিক চর্চা",
                    "summary_en": "Creative drawing, handwriting care, national observances, and respectful social habits.",
                    "summary_bn": "সৃজনশীল অঙ্কন, সুন্দর হাতের লেখা, জাতীয় দিবস উদযাপন ও মানবিক মূল্যবোধ চর্চা।",
                },
            ],
            "intro_title_en": "A Caring Foundation for Young Learners",
            "intro_title_bn": "শিশুদের উজ্জ্বল ভবিষ্যতের যত্নশীল ভিত্তি",
            "intro_body_en": "Located at Nazrul Avenue, Kandirpar, Cumilla, Kids Shine International School serves students from Play Group through Class 5 with attentive early and primary education.",
            "intro_body_bn": "কুমিল্লার কান্দিরপাড়ের নজরুল অ্যাভিনিউতে অবস্থিত কিডস শাইন ইন্টারন্যাশনাল স্কুলে প্লে গ্রুপ থেকে পঞ্চম শ্রেণি পর্যন্ত যত্নশীল ও সুশৃঙ্খল প্রাথমিক পাঠদান পরিচালিত হয়।",
            "intro_approval_status": "VERIFIED",
            "smart_school_title_en": "Smart School Connected with Education OS",
            "smart_school_title_bn": "এডুকেশন ওএস পরিচালিত স্মার্ট স্কুল ব্যবস্থা",
            "smart_school_body_en": "Parents and students stay connected through official digital notices, class routines, attendance tracking, progress cards, and verified fee records on one unified platform.",
            "smart_school_body_bn": "অফিশিয়াল ডিজিটাল নোটিশ, ক্লাস রুটিন, দৈনিক হাজিরা, পরীক্ষার ফলাফল এবং ফি সংক্রান্ত তথ্য একীভূত এডুকেশন ওএস প্ল্যাটফর্মে নিরাপদে সংরক্ষিত থাকে।",
            "admission_steps": [
                {
                    "step": 1,
                    "title_en": "Submit Admission Inquiry",
                    "title_bn": "ভর্তি অনুসন্ধান জমা দিন",
                    "detail_en": "Fill in the online inquiry form or message our IT Cell & Admissions WhatsApp (01857332071).",
                    "detail_bn": "অনলাইন ফর্ম পূরণ করুন অথবা আইটি সেল ও ভর্তি হোয়াটসঅ্যাপে (01857332071) যোগাযোগ করুন।",
                },
                {
                    "step": 2,
                    "title_en": "Campus Visit & Consultation",
                    "title_bn": "ক্যাম্পাস পরিদর্শন ও পরামর্শ",
                    "detail_en": "Visit our Nazrul Avenue, Kandirpar office to review class placement and verified fee details.",
                    "detail_bn": "নজরুল অ্যাভিনিউ, কান্দিরপাড় অফিসে এসে শ্রেণি নির্ধারণ ও ভর্তি ফিসহ বিস্তারিত জেনে নিন।",
                },
                {
                    "step": 3,
                    "title_en": "Verification & Enrollment",
                    "title_bn": "কাগজপত্র যাচাই ও চূড়ান্ত ভর্তি",
                    "detail_en": "Submit required documents and receive verified parent/student access to Education OS.",
                    "detail_bn": "প্রয়োজনীয় কাগজপত্র জমা দিয়ে ভর্তি সম্পন্ন করুন এবং এডুকেশন ওএস পোর্টালে যুক্ত হোন।",
                },
            ],
        }

        about_sections = {
            "overview_en": "Kids Shine International School is located at Nazrul Avenue, Kandirpar, Cumilla, offering structured early-childhood and primary education from Play Group to Class 5.",
            "overview_bn": "কিডস শাইন ইন্টারন্যাশনাল স্কুল কুমিল্লার কান্দিরপাড়ের নজরুল অ্যাভিনিউতে অবস্থিত একটি আধুনিক শিক্ষা প্রতিষ্ঠান, যেখানে প্লে গ্রুপ থেকে পঞ্চম শ্রেণি পর্যন্ত পাঠদান করা হয়।",
            "mission_en": "",
            "mission_bn": "",
            "mission_approval_status": "REQUIRES_ADMIN_APPROVAL",
            "vision_en": "",
            "vision_bn": "",
            "vision_approval_status": "REQUIRES_ADMIN_APPROVAL",
            "philosophy_en": "",
            "philosophy_bn": "",
            "philosophy_approval_status": "REQUIRES_ADMIN_APPROVAL",
            "history_en": "",
            "history_bn": "",
            "history_approval_status": "REQUIRES_ADMIN_APPROVAL",
            "leadership": [],
            "core_values": [
                {"title_en": "Child-Safe Learning", "title_bn": "শিশু-নিরাপদ পরিবেশ"},
                {"title_en": "Parent Transparency", "title_bn": "অভিভাবকদের সাথে স্বচ্ছতা"},
                {"title_en": "Structured Primary Foundation", "title_bn": "সুদৃঢ় প্রাথমিক ভিত্তি"},
            ],
            "facilities_pending_verification": [
                {
                    "label_en": "Historical leaflet facilities list",
                    "label_bn": "পূর্ববর্তী লিফলেটে উল্লিখিত সুবিধাসমূহ",
                    "approval_status": "REQUIRES_ADMIN_APPROVAL",
                    "note": "Review and publish only currently active, verified campus facilities.",
                }
            ],
        }

        academics_sections = {
            "overview_en": "Academic programs span Play Group through Class 5 for Academic Session 2026–27. Detailed syllabus items, routines, and exam calendars are maintained directly inside Education OS.",
            "overview_bn": "২০২৬–২৭ শিক্ষাবর্ষে প্লে গ্রুপ থেকে পঞ্চম শ্রেণি পর্যন্ত একাডেমিক কার্যক্রম পরিচালিত হয়। সিলেবাস, ক্লাস রুটিন ও পরীক্ষার সময়সূচি সরাসরি এডুকেশন ওএস থেকে হালনাগাদ করা হয়।",
            "class_programs": [
                {"class_name": "Play Group", "name_bn": "প্লে গ্রুপ", "stage": "Early Years", "summary_en": "Joyful early-childhood readiness and social development.", "summary_bn": "আনন্দময় প্রাক-প্রাথমিক প্রস্তুতি ও সামাজিক বিকাশ।"},
                {"class_name": "Nursery", "name_bn": "নার্সারি", "stage": "Early Years", "summary_en": "Foundational literacy, numeracy, and creative expression.", "summary_bn": "প্রাথমিক ভাষা, সংখ্যা ধারণা ও সৃজনশীল চর্চা।"},
                {"class_name": "KG", "name_bn": "কেজি", "stage": "Pre-Primary", "summary_en": "Structured readiness for primary reading, writing, and math.", "summary_bn": "প্রাথমিক শ্রেণির জন্য সুশৃঙ্খল পঠন, লিখন ও গণিত প্রস্তুতি।"},
                {"class_name": "Class 1", "name_bn": "প্রথম শ্রেণি", "stage": "Primary", "summary_en": "Core primary curriculum in Bangla, English, and Mathematics.", "summary_bn": "বাংলা, ইংরেজি ও গণিতের মৌলিক প্রাথমিক পাঠ্যক্রম।"},
                {"class_name": "Class 2", "name_bn": "দ্বিতীয় শ্রেণি", "stage": "Primary", "summary_en": "Strengthening reading fluency, comprehension, and problem solving.", "summary_bn": "পঠন দক্ষতা, বোধগম্যতা ও গাণিতিক অনুশীলন।"},
                {"class_name": "Class 3", "name_bn": "তৃতীয় শ্রেণি", "stage": "Primary", "summary_en": "Expanded core subjects including Science and Global Studies.", "summary_bn": "বিজ্ঞান ও বিশ্বপরিচয়সহ বিস্তৃত প্রাথমিক পাঠ্যক্রম।"},
                {"class_name": "Class 4", "name_bn": "চতুর্থ শ্রেণি", "stage": "Primary", "summary_en": "Analytical thinking, structured writing, and regular assessments.", "summary_bn": "বিশ্লেষণী চিন্তা, সুশৃঙ্খল লিখন ও নিয়মিত মূল্যায়ন।"},
                {"class_name": "Class 5", "name_bn": "পঞ্চম শ্রেণি", "stage": "Primary Terminal", "summary_en": "Comprehensive primary completion preparation and academic readiness.", "summary_bn": "প্রাথমিক শিক্ষা সমাপনী প্রস্তুতি ও মাধ্যমিকের ভিত্তি গঠন।"},
            ],
            "academic_calendar": [],
            "exam_routines": [],
            "syllabus_resources": [],
        }

        admission_sections = {
            "session_label": "Academic Session 2026–27",
            "session_label_bn": "শিক্ষাবর্ষ ২০২৬–২৭",
            "eligible_classes": [
                "Play Group",
                "Nursery",
                "KG",
                "Class 1",
                "Class 2",
                "Class 3",
                "Class 4",
                "Class 5",
            ],
            "discount_waiver_notice_en": "25–30% admission fee discount/waiver opportunity is available across classes for Academic Session 2026–27. Contact the Primary Office (01971122084) or IT Cell / WhatsApp (01857332071) for verified class-wise terms.",
            "discount_waiver_notice_bn": "২০২৬–২৭ শিক্ষাবর্ষে শ্রেণিভেদে ভর্তি ফিতে ২৫–৩০% পর্যন্ত ছাড়ের সুযোগ রয়েছে। শ্রেণিভিত্তিক অনুমোদিত ফি ও শর্তাবলি জানতে অফিস (01971122084) অথবা হোয়াটসঅ্যাপে (01857332071) যোগাযোগ করুন।",
            "fee_disclosure_note_en": "Structured class-wise tuition and admission fee amounts have not yet been published online and are confirmed directly by the school office.",
            "fee_disclosure_note_bn": "শ্রেণিভিত্তিক চূড়ান্ত ফি তালিকা প্রশাসনিক অনুমোদন সাপেক্ষে স্কুল অফিস থেকে নিশ্চিত করা হয়।",
            "requirements": [
                {"item_en": "Student's Birth Registration Certificate (copy)", "item_bn": "শিক্ষার্থীর জন্ম নিবন্ধন সনদের কপি"},
                {"item_en": "Recent passport-size photographs of the student", "item_bn": "শিক্ষার্থীর সাম্প্রতিক পাসপোর্ট সাইজ ছবি"},
                {"item_en": "Parent / Guardian NID copy and active mobile number", "item_bn": "অভিভাবকের জাতীয় পরিচয়পত্রের কপি ও সচল মোবাইল নম্বর"},
                {"item_en": "Previous academic report / Transfer Certificate (for Class 1–5 where applicable)", "item_bn": "পূর্ববর্তী শ্রেণির ফলাফল বা ছাড়পত্র (প্রযোজ্য ক্ষেত্রে প্রথম থেকে পঞ্চম শ্রেণির জন্য)"},
            ],
            "online_application_enabled": False,
            "notification_emails": [
                "kidsshineschool@gmail.com",
                "yousufaltashfin@gmail.com",
            ],
        }

        seo_settings = {
            "site_title_en": "Kids Shine International School | Cumilla — Admission 2026–27",
            "site_title_bn": "কিডস শাইন ইন্টারন্যাশনাল স্কুল | কান্দিরপাড়, কুমিল্লা — ভর্তি ২০২৬–২৭",
            "meta_description_en": "Official website of Kids Shine International School at Nazrul Avenue, Kandirpar, Cumilla. Admissions open for Play Group to Class 5 (Session 2026–27) with Education OS.",
            "meta_description_bn": "নজরুল অ্যাভিনিউ, কান্দিরপাড়, কুমিল্লায় অবস্থিত কিডস শাইন ইন্টারন্যাশনাল স্কুলের অফিশিয়াল ওয়েবসাইট। ২০২৬–২৭ শিক্ষাবর্ষে প্লে গ্রুপ থেকে পঞ্চম শ্রেণিতে ভর্তি চলছে।",
            "og_image_url": "",
            "keywords": [
                "Kids Shine International School Cumilla",
                "School admission in Cumilla",
                "Play Group admission Cumilla",
                "Primary school in Kandirpar",
                "Kids Shine School admission 2026-27",
            ],
            "local_seo_city": "Cumilla",
            "canonical_domain": "kidsshinebd.com",
        }

        if not cfg:
            cfg = WebsiteConfig(
                tenant_id=KSIS_TENANT_ID,
                slug="kidsshine",
                is_published=True,
                workflow_status="PUBLISHED",
                revision_number=1,
                theme_config=theme_config,
                brand_identity=brand_identity,
                home_sections=home_sections,
                about_sections=about_sections,
                academics_sections=academics_sections,
                admission_sections=admission_sections,
                seo_settings=seo_settings,
                published_at=now,
            )
            cfg.published_snapshot = extract_config_snapshot(cfg)
            db.add(cfg)
            db.flush()
            db.add(
                WebsiteContentRevision(
                    tenant_id=KSIS_TENANT_ID,
                    website_config_id=cfg.id,
                    revision_number=1,
                    workflow_status="PUBLISHED",
                    change_summary="Initial verified Kids Shine International School configuration seeded",
                    snapshot=cfg.published_snapshot,
                    author_user_id="system-seed",
                    publisher_user_id="system-seed",
                )
            )
            emit_website_sync_event(
                db,
                tenant_id=KSIS_TENANT_ID,
                event_type="WEBSITE_PUBLISHED",
                entity_type="WebsiteConfig",
                entity_id=str(cfg.id),
                payload={"slug": cfg.slug, "seeded": True},
            )
            print("CREATED: WebsiteConfig (slug='kidsshine') for Kids Shine International School.")
        else:
            # Clean any pre-existing unapproved CMS prompt placeholders & ensure admission notification recipients
            changed = False
            cur_home = dict(cfg.home_sections or {})
            if "Education OS Website Manager" in str(cur_home.get("intro_body_en", "")):
                cur_home["intro_body_en"] = home_sections["intro_body_en"]
                cur_home["intro_body_bn"] = home_sections["intro_body_bn"]
                cur_home["intro_approval_status"] = "VERIFIED"
                changed = True
            cur_theme = dict(cfg.theme_config or {})
            if not cur_theme or cur_theme.get("primary_navy") in (None, "#0B1F3A"):
                cur_theme.update(theme_config)
                cfg.theme_config = cur_theme
                changed = True
            for hkey in ("hero_slides", "visibility", "principal_welcome", "why_choose_items", "special_programs", "hero_autoplay_interval_ms"):
                if not cur_home.get(hkey):
                    cur_home[hkey] = home_sections[hkey]
                    changed = True
            if changed:
                cfg.home_sections = cur_home
            cur_brand = dict(cfg.brand_identity or {})
            for bkey in ("office_hours", "office_hours_bn", "map_link"):
                if not cur_brand.get(bkey) and brand_identity.get(bkey):
                    cur_brand[bkey] = brand_identity[bkey]
                    changed = True
            if changed:
                cfg.brand_identity = cur_brand
            cur_about = dict(cfg.about_sections or {})
            for key in ("mission_en", "mission_bn", "vision_en", "vision_bn", "philosophy_en", "philosophy_bn", "history_en", "history_bn"):
                if str(cur_about.get(key, "")).startswith("[Pending") or str(cur_about.get(key, "")).startswith("[প্রশাসনিক"):
                    cur_about[key] = ""
                    changed = True
            if changed:
                cfg.about_sections = cur_about
            cur_adm = dict(cfg.admission_sections or {})
            if not cur_adm.get("notification_emails"):
                cur_adm["notification_emails"] = admission_sections["notification_emails"]
                cfg.admission_sections = cur_adm
                changed = True
            if changed and cfg.is_published:
                cfg.published_snapshot = extract_config_snapshot(cfg)
                emit_website_sync_event(
                    db,
                    tenant_id=KSIS_TENANT_ID,
                    event_type="WEBSITE_PUBLISHED",
                    entity_type="WebsiteConfig",
                    entity_id=str(cfg.id),
                    payload={"slug": cfg.slug, "sanitized_unapproved_placeholders": True},
                )
            print(f"EXISTS: WebsiteConfig present (slug='{cfg.slug}', rev={cfg.revision_number}, synced={changed}).")

        # 3. Ensure at least one verified public Admission 2026-27 notice exists in authoritative `notices`
        existing_pub_notice = (
            db.query(Notice)
            .filter(Notice.tenant_id == KSIS_TENANT_ID, Notice.is_public.is_(True))
            .first()
        )
        if not existing_pub_notice:
            notice = Notice(
                tenant_id=KSIS_TENANT_ID,
                memo_no="KSIS/ADM/2026-27/01",
                title="Admission Open for Academic Session 2026–27 (Play Group to Class 5)",
                content=(
                    "Admissions are open at Kids Shine International School (Nazrul Avenue, Kandirpar, Cumilla) "
                    "for Academic Session 2026–27 from Play Group to Class 5. Eligible applicants may receive "
                    "a 25–30% admission fee waiver opportunity. For inquiries, call Primary Office: 01971122084 "
                    "or IT Cell / WhatsApp: 01857332071."
                ),
                official_notice=(
                    "Admissions are open at Kids Shine International School (Nazrul Avenue, Kandirpar, Cumilla) "
                    "for Academic Session 2026–27 from Play Group to Class 5."
                ),
                category="ADMISSION",
                is_public=True,
                is_pinned=True,
                is_published=True,
                workflow_status="PUBLISHED",
                status="Published",
                target_audience="ALL",
                created_by="system-seed",
            )
            db.add(notice)
            db.flush()
            emit_website_sync_event(
                db,
                tenant_id=KSIS_TENANT_ID,
                event_type="NOTICE_UPDATED",
                entity_type="Notice",
                entity_id=str(notice.id),
                payload={"seeded": True},
            )
            print("CREATED: Initial verified Admission 2026–27 public notice in shared notices table.")

        # 4. Ensure suggested draft gallery album containers exist (DRAFT until owner uploads authentic photos & confirms privacy)
        existing_titles = {
            row[0]
            for row in db.query(WebsiteGalleryAlbum.title)
            .filter(WebsiteGalleryAlbum.tenant_id == KSIS_TENANT_ID)
            .all()
        }
        suggested_albums = [
            ("Our School", "আমাদের স্কুল", "CAMPUS", "Upload authentic exterior school building photographs via Media Library."),
            ("Campus and Reception", "ক্যাম্পাস ও রিসেপশন", "CAMPUS", "Upload authentic reception and staircase photographs via Media Library."),
            ("Classrooms", "শ্রেণিকক্ষ", "CLASSROOM", "Upload verified classroom interior photographs via Media Library."),
            ("Learning Environment", "পাঠদান ও শিক্ষার পরিবেশ", "ACADEMIC_ACTIVITIES", "Upload verified learning environment photographs after minor privacy clearance."),
            ("School Activities", "বিদ্যালয়ের কার্যক্রম", "SCHOOL_EVENTS", "Upload verified student and cultural activity photographs after minor privacy clearance."),
        ]
        created_albums = 0
        for idx, (title, title_bn, cat, desc) in enumerate(suggested_albums):
            if title in existing_titles:
                continue
            db.add(
                WebsiteGalleryAlbum(
                    tenant_id=KSIS_TENANT_ID,
                    title=title,
                    title_bn=title_bn,
                    category=cat,
                    description=desc,
                    sort_order=idx,
                    is_featured=(idx == 0),
                    workflow_status="DRAFT",
                    is_public=False,
                    student_privacy_cleared=False,
                    created_by_user_id="system-seed",
                )
            )
            created_albums += 1
        if created_albums:
            print(f"CREATED: {created_albums} suggested DRAFT gallery album containers awaiting authentic owner photo upload.")

        # 5. Ensure permanent platform subdomain (kidsshine.educationosbd.com) AND custom domains exist
        sub_dom = db.query(TenantDomain).filter(TenantDomain.domain == "kidsshine.educationosbd.com").first()
        primary_active = (
            db.query(TenantDomain)
            .filter(
                TenantDomain.tenant_id == uuid.UUID(KSIS_TENANT_ID),
                TenantDomain.is_primary.is_(True),
                TenantDomain.verification_status == "verified",
                TenantDomain.status == "active",
            )
            .first()
        )
        legacy_only_primary = (
            primary_active is not None
            and primary_active.domain == "kids-shine.educationosbd.com"
        )
        if not sub_dom:
            should_be_primary = primary_active is None or legacy_only_primary
            if legacy_only_primary and primary_active is not None:
                primary_active.is_primary = False
            db.add(
                TenantDomain(
                    tenant_id=uuid.UUID(KSIS_TENANT_ID),
                    domain="kidsshine.educationosbd.com",
                    subdomain_slug="kidsshine",
                    domain_type="platform_subdomain",
                    is_primary=should_be_primary,
                    verification_method="PLATFORM_MANAGED",
                    verification_status="verified",
                    verified_at=now,
                    ssl_status="active",
                    status="active",
                    created_by_user_id="system-seed",
                )
            )
            print("CREATED (active platform subdomain): kidsshine.educationosbd.com")

        for dom, d_type in [
            ("kidsshinebd.com", "custom_domain"),
            ("www.kidsshinebd.com", "custom_domain"),
            ("admin.kidsshinebd.com", "custom_domain"),
        ]:
            exists_dom = db.query(TenantDomain).filter(TenantDomain.domain == dom).first()
            if not exists_dom:
                db.add(
                    TenantDomain(
                        tenant_id=uuid.UUID(KSIS_TENANT_ID),
                        domain=dom,
                        domain_type=d_type,
                        is_primary=False,
                        verification_method="DNS_TXT",
                        verification_status="pending",
                        verification_token=f"educationos-verify={uuid.uuid4().hex[:24]}",
                        verification_expires_at=now + datetime.timedelta(days=7),
                        ssl_status="pending",
                        status="pending",
                        created_by_user_id="system-seed",
                    )
                )
                print(f"REGISTERED (pending DNS verification): {dom}")

        # 6. Ensure initial verified SchoolEvent exists
        existing_ev = db.query(SchoolEvent).filter(SchoolEvent.tenant_id == KSIS_TENANT_ID).first()
        if not existing_ev:
            db.add(
                SchoolEvent(
                    tenant_id=KSIS_TENANT_ID,
                    title="Admissions Open — Academic Session 2026–27",
                    title_bn="ভর্তি কার্যক্রম — শিক্ষাবর্ষ ২০২৬–২৭",
                    category="ADMISSION",
                    time_label="Sunday – Thursday, 8:00 AM – 2:30 PM",
                    venue="Nazrul Avenue, Kandirpar, Cumilla",
                    venue_bn="নজরুল অ্যাভিনিউ, কান্দিরপাড়, কুমিল্লা",
                    description="Admissions inquiry and campus consultation open for Play Group to Class 5 with 25–30% admission fee waiver opportunity.",
                    description_bn="প্লে গ্রুপ থেকে পঞ্চম শ্রেণি পর্যন্ত ভর্তি অনুসন্ধান ও ক্যাম্পাস পরিদর্শন চলছে (ভর্তি ফিতে ২৫–৩০% ছাড়ের সুযোগ)।",
                    is_featured=True,
                    is_public=True,
                )
            )
            print("CREATED: Initial verified Admission Session 2026–27 event.")

        db.commit()
        print("SUCCESS: Kids Shine International School website seed complete.")
    finally:
        db.close()


if __name__ == "__main__":
    main()
