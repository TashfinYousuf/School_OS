"use client";

import React from "react";
import { Eye, Image as ImageIcon, Layout, Plus, Save, Sparkles, Trash2 } from "lucide-react";

interface HeroSlide {
  id: string;
  image_url?: string;
  desktop_focal_point?: string;
  mobile_focal_point?: string;
  badge_en?: string;
  badge_bn?: string;
  headline_en?: string;
  headline_bn?: string;
  description_en?: string;
  description_bn?: string;
  cta_label_en?: string;
  cta_label_bn?: string;
  cta_href?: string;
  secondary_cta_label_en?: string;
  secondary_cta_label_bn?: string;
  secondary_cta_href?: string;
}

const FOCAL_OPTIONS = [
  "center center",
  "center top",
  "center bottom",
  "left center",
  "right center",
];

const VISIBILITY_KEYS: { key: string; label: string }[] = [
  { key: "announcement_bar", label: "Admission Announcement Strip" },
  { key: "introduction", label: "Institutional Introduction" },
  { key: "principal_welcome", label: "Principal's Welcome" },
  { key: "why_choose", label: "Why Choose Us Pillars" },
  { key: "academic_programs", label: "Academic Programs Grid" },
  { key: "special_programs", label: "Special Academic Programs" },
  { key: "academic_info", label: "Academic Info Hub (Routines/Fees/Exams)" },
  { key: "notices", label: "Latest Notices Section" },
  { key: "gallery", label: "Campus & Gallery Showcase" },
  { key: "admissions", label: "Admission Steps & Conversion CTA" },
  { key: "parent_portal", label: "Parent Portal CTA" },
];

export default function WebsiteHomeHeroEditor({
  homeForm,
  setHomeForm,
  assets,
  busy,
  onSaveDraft,
}: {
  homeForm: Record<string, any>;
  setHomeForm: (next: Record<string, any>) => void;
  assets: any[];
  busy: boolean;
  onSaveDraft: (e: React.FormEvent) => Promise<void>;
}) {
  const existingSlides: HeroSlide[] = Array.isArray(homeForm.hero_slides)
    ? homeForm.hero_slides
    : [];

  const slides: HeroSlide[] = [0, 1, 2].map(
    (idx) =>
      existingSlides[idx] || {
        id: `slide-${idx + 1}`,
        image_url: "",
        desktop_focal_point: "center center",
        mobile_focal_point: "center center",
        badge_en: "",
        badge_bn: "",
        headline_en: "",
        headline_bn: "",
        description_en: "",
        description_bn: "",
        cta_label_en: "Admission Inquiry",
        cta_label_bn: "ভর্তি অনুসন্ধান",
        cta_href: "/admissions",
      }
  );

  const visibility = homeForm.visibility || {};
  const principalWelcome = homeForm.principal_welcome || {};
  const whyChooseItems: Record<string, string>[] = Array.isArray(homeForm.why_choose_items)
    ? homeForm.why_choose_items
    : [];
  const specialPrograms: Record<string, string>[] = Array.isArray(homeForm.special_programs)
    ? homeForm.special_programs
    : [];
  const imageAssets = assets.filter((a) => a.public_url && a.file_type !== "pdf");

  function updateWhyChoose(idx: number, patch: Record<string, string>) {
    const next = [...whyChooseItems];
    next[idx] = { ...next[idx], ...patch };
    setHomeForm({ ...homeForm, why_choose_items: next });
  }

  function updateSpecialProgram(idx: number, patch: Record<string, string>) {
    const next = [...specialPrograms];
    next[idx] = { ...next[idx], ...patch };
    setHomeForm({ ...homeForm, special_programs: next });
  }

  function updateSlide(idx: number, patch: Partial<HeroSlide>) {
    const next = [...slides];
    next[idx] = { ...next[idx], ...patch };
    setHomeForm({ ...homeForm, hero_slides: next });
  }

  function toggleVisibility(key: string) {
    const cur = visibility[key] !== false;
    setHomeForm({
      ...homeForm,
      visibility: { ...visibility, [key]: !cur },
    });
  }

  return (
    <form onSubmit={onSaveDraft} className="space-y-6 text-xs">
      {/* 1. Section Visibility Toggles */}
      <div className="rounded-2xl bg-white dark:bg-[#0f0f11] border border-gray-200 dark:border-white/10 p-6 space-y-4">
        <div className="flex items-center justify-between gap-2">
          <div>
            <h2 className="font-bold text-sm flex items-center gap-2">
              <Eye size={15} className="text-blue-600" />
              <span>Homepage Section Visibility Toggles</span>
            </h2>
            <p className="text-gray-500 mt-0.5">
              Enable or hide individual sections on the public homepage without losing saved content.
            </p>
          </div>
        </div>

        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-2.5">
          {VISIBILITY_KEYS.map((item) => {
            const enabled = visibility[item.key] !== false;
            return (
              <label
                key={item.key}
                className={`flex items-center justify-between gap-2 p-3 rounded-xl border cursor-pointer transition-colors ${
                  enabled
                    ? "border-emerald-200 dark:border-emerald-500/30 bg-emerald-50/50 dark:bg-emerald-500/10"
                    : "border-gray-200 dark:border-white/10 bg-gray-50 dark:bg-black/30 opacity-75"
                }`}
              >
                <span className="font-semibold">{item.label}</span>
                <input
                  type="checkbox"
                  checked={enabled}
                  onChange={() => toggleVisibility(item.key)}
                />
              </label>
            );
          })}
        </div>
      </div>

      {/* 2. Three-Slide Hero Carousel Editor */}
      <div className="rounded-2xl bg-white dark:bg-[#0f0f11] border border-gray-200 dark:border-white/10 p-6 space-y-5">
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
          <div>
            <h2 className="font-bold text-sm flex items-center gap-2">
              <Layout size={15} className="text-emerald-600" />
              <span>Hero Slider Editor (3 Configurable Slides + Mobile Focal Points)</span>
            </h2>
            <p className="text-gray-500 mt-0.5">
              Upload campus photographs in Gallery & Media, then assign them here with desktop and mobile focal points.
            </p>
          </div>
          <div className="flex items-center gap-2 shrink-0">
            <label htmlFor="hero-autoplay-interval" className="font-semibold text-[11px]">
              Autoplay Interval (ms):
            </label>
            <input
              id="hero-autoplay-interval"
              type="number"
              min={3000}
              max={10000}
              step={500}
              value={homeForm.hero_autoplay_interval_ms ?? 5000}
              onChange={(e) =>
                setHomeForm({
                  ...homeForm,
                  hero_autoplay_interval_ms: Math.min(
                    10000,
                    Math.max(3000, Number(e.target.value) || 5000)
                  ),
                })
              }
              className="w-24 rounded-lg border border-gray-200 dark:border-white/10 bg-gray-50 dark:bg-black/30 px-2.5 py-1.5 text-xs font-mono"
            />
          </div>
        </div>

        <div className="space-y-5">
          {slides.map((sl, idx) => (
            <div
              key={sl.id || idx}
              className="rounded-2xl border border-gray-200 dark:border-white/10 bg-gray-50/60 dark:bg-black/30 p-5 space-y-3"
            >
              <div className="flex items-center justify-between">
                <span className="font-bold text-xs uppercase tracking-wider text-blue-600">
                  Slide 0{idx + 1}
                </span>
                {imageAssets.length > 0 && (
                  <select
                    aria-label={`Select media asset for Slide ${idx + 1}`}
                    value=""
                    onChange={(e) => {
                      if (e.target.value) updateSlide(idx, { image_url: e.target.value });
                    }}
                    className="rounded-lg border border-gray-200 dark:border-white/10 bg-white dark:bg-[#0f0f11] px-2.5 py-1 text-[11px]"
                  >
                    <option value="">Pick photo from Media Library...</option>
                    {imageAssets.map((a) => (
                      <option key={a.id} value={a.public_url}>
                        {a.file_name}
                      </option>
                    ))}
                  </select>
                )}
              </div>

              <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
                <div>
                  <label className="font-semibold block mb-1">Headline (English)</label>
                  <input
                    value={sl.headline_en || ""}
                    onChange={(e) => updateSlide(idx, { headline_en: e.target.value })}
                    className="w-full rounded-xl border border-gray-200 dark:border-white/10 bg-white dark:bg-[#0f0f11] px-3 py-2"
                  />
                </div>
                <div>
                  <label className="font-semibold block mb-1">Headline (Bengali)</label>
                  <input
                    value={sl.headline_bn || ""}
                    onChange={(e) => updateSlide(idx, { headline_bn: e.target.value })}
                    className="w-full rounded-xl border border-gray-200 dark:border-white/10 bg-white dark:bg-[#0f0f11] px-3 py-2"
                  />
                </div>
                <div>
                  <label className="font-semibold block mb-1">Description (English)</label>
                  <textarea
                    rows={2}
                    value={sl.description_en || ""}
                    onChange={(e) => updateSlide(idx, { description_en: e.target.value })}
                    className="w-full rounded-xl border border-gray-200 dark:border-white/10 bg-white dark:bg-[#0f0f11] px-3 py-2"
                  />
                </div>
                <div>
                  <label className="font-semibold block mb-1">Description (Bengali)</label>
                  <textarea
                    rows={2}
                    value={sl.description_bn || ""}
                    onChange={(e) => updateSlide(idx, { description_bn: e.target.value })}
                    className="w-full rounded-xl border border-gray-200 dark:border-white/10 bg-white dark:bg-[#0f0f11] px-3 py-2"
                  />
                </div>
              </div>

              <div className="grid grid-cols-1 md:grid-cols-3 gap-3">
                <div>
                  <label className="font-semibold block mb-1 flex items-center gap-1">
                    <ImageIcon size={12} /> <span>Slide Image URL</span>
                  </label>
                  <input
                    value={sl.image_url || ""}
                    onChange={(e) => updateSlide(idx, { image_url: e.target.value })}
                    placeholder="/api/v1/public/site/media/..."
                    className="w-full rounded-xl border border-gray-200 dark:border-white/10 bg-white dark:bg-[#0f0f11] px-3 py-2"
                  />
                </div>
                <div>
                  <label className="font-semibold block mb-1">Desktop Focal Point</label>
                  <select
                    value={sl.desktop_focal_point || "center center"}
                    onChange={(e) => updateSlide(idx, { desktop_focal_point: e.target.value })}
                    className="w-full rounded-xl border border-gray-200 dark:border-white/10 bg-white dark:bg-[#0f0f11] px-3 py-2"
                  >
                    {FOCAL_OPTIONS.map((opt) => (
                      <option key={opt} value={opt}>{opt}</option>
                    ))}
                  </select>
                </div>
                <div>
                  <label className="font-semibold block mb-1">Mobile Focal Point</label>
                  <select
                    value={sl.mobile_focal_point || "center center"}
                    onChange={(e) => updateSlide(idx, { mobile_focal_point: e.target.value })}
                    className="w-full rounded-xl border border-gray-200 dark:border-white/10 bg-white dark:bg-[#0f0f11] px-3 py-2"
                  >
                    {FOCAL_OPTIONS.map((opt) => (
                      <option key={opt} value={opt}>{opt}</option>
                    ))}
                  </select>
                </div>
              </div>

              <div className="grid grid-cols-1 md:grid-cols-3 gap-3">
                <input
                  placeholder="Badge (EN)"
                  value={sl.badge_en || ""}
                  onChange={(e) => updateSlide(idx, { badge_en: e.target.value })}
                  className="rounded-xl border border-gray-200 dark:border-white/10 bg-white dark:bg-[#0f0f11] px-3 py-2"
                />
                <input
                  placeholder="Badge (BN)"
                  value={sl.badge_bn || ""}
                  onChange={(e) => updateSlide(idx, { badge_bn: e.target.value })}
                  className="rounded-xl border border-gray-200 dark:border-white/10 bg-white dark:bg-[#0f0f11] px-3 py-2"
                />
                <input
                  placeholder="Primary CTA Route (e.g. /admissions)"
                  value={sl.cta_href || ""}
                  onChange={(e) => updateSlide(idx, { cta_href: e.target.value })}
                  className="rounded-xl border border-gray-200 dark:border-white/10 bg-white dark:bg-[#0f0f11] px-3 py-2"
                />
                <input
                  placeholder="Primary CTA Label (EN)"
                  value={sl.cta_label_en || ""}
                  onChange={(e) => updateSlide(idx, { cta_label_en: e.target.value })}
                  className="rounded-xl border border-gray-200 dark:border-white/10 bg-white dark:bg-[#0f0f11] px-3 py-2"
                />
                <input
                  placeholder="Primary CTA Label (BN)"
                  value={sl.cta_label_bn || ""}
                  onChange={(e) => updateSlide(idx, { cta_label_bn: e.target.value })}
                  className="rounded-xl border border-gray-200 dark:border-white/10 bg-white dark:bg-[#0f0f11] px-3 py-2"
                />
                <input
                  placeholder="Secondary CTA Route (e.g. /programs)"
                  value={sl.secondary_cta_href || ""}
                  onChange={(e) => updateSlide(idx, { secondary_cta_href: e.target.value })}
                  className="rounded-xl border border-gray-200 dark:border-white/10 bg-white dark:bg-[#0f0f11] px-3 py-2"
                />
                <input
                  placeholder="Secondary CTA Label (EN)"
                  value={sl.secondary_cta_label_en || ""}
                  onChange={(e) => updateSlide(idx, { secondary_cta_label_en: e.target.value })}
                  className="rounded-xl border border-gray-200 dark:border-white/10 bg-white dark:bg-[#0f0f11] px-3 py-2"
                />
                <input
                  placeholder="Secondary CTA Label (BN)"
                  value={sl.secondary_cta_label_bn || ""}
                  onChange={(e) => updateSlide(idx, { secondary_cta_label_bn: e.target.value })}
                  className="rounded-xl border border-gray-200 dark:border-white/10 bg-white dark:bg-[#0f0f11] px-3 py-2"
                />
              </div>
            </div>
          ))}
        </div>
      </div>

      {/* 3. Principal's Welcome & Introduction Block */}
      <div className="rounded-2xl bg-white dark:bg-[#0f0f11] border border-gray-200 dark:border-white/10 p-6 space-y-4">
        <h2 className="font-bold text-sm flex items-center gap-2">
          <Sparkles size={15} className="text-amber-500" />
          <span>Homepage Introduction & Principal Welcome</span>
        </h2>
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          <div>
            <label className="font-semibold block mb-1">Introduction Title (EN)</label>
            <input
              value={homeForm.intro_title_en || ""}
              onChange={(e) => setHomeForm({ ...homeForm, intro_title_en: e.target.value })}
              className="w-full rounded-xl border border-gray-200 dark:border-white/10 bg-gray-50 dark:bg-black/30 px-3 py-2"
            />
          </div>
          <div>
            <label className="font-semibold block mb-1">Introduction Title (BN)</label>
            <input
              value={homeForm.intro_title_bn || ""}
              onChange={(e) => setHomeForm({ ...homeForm, intro_title_bn: e.target.value })}
              className="w-full rounded-xl border border-gray-200 dark:border-white/10 bg-gray-50 dark:bg-black/30 px-3 py-2"
            />
          </div>
          <div>
            <label className="font-semibold block mb-1">Introduction Body (EN)</label>
            <textarea
              rows={3}
              value={homeForm.intro_body_en || ""}
              onChange={(e) => setHomeForm({ ...homeForm, intro_body_en: e.target.value })}
              className="w-full rounded-xl border border-gray-200 dark:border-white/10 bg-gray-50 dark:bg-black/30 px-3 py-2"
            />
          </div>
          <div>
            <label className="font-semibold block mb-1">Introduction Body (BN)</label>
            <textarea
              rows={3}
              value={homeForm.intro_body_bn || ""}
              onChange={(e) => setHomeForm({ ...homeForm, intro_body_bn: e.target.value })}
              className="w-full rounded-xl border border-gray-200 dark:border-white/10 bg-gray-50 dark:bg-black/30 px-3 py-2"
            />
          </div>
          <div>
            <label className="font-semibold block mb-1">Principal Name (EN)</label>
            <input
              value={principalWelcome.name || ""}
              onChange={(e) =>
                setHomeForm({
                  ...homeForm,
                  principal_welcome: { ...principalWelcome, name: e.target.value },
                })
              }
              className="w-full rounded-xl border border-gray-200 dark:border-white/10 bg-gray-50 dark:bg-black/30 px-3 py-2"
            />
          </div>
          <div>
            <label className="font-semibold block mb-1">Principal Name (BN)</label>
            <input
              value={principalWelcome.name_bn || ""}
              onChange={(e) =>
                setHomeForm({
                  ...homeForm,
                  principal_welcome: { ...principalWelcome, name_bn: e.target.value },
                })
              }
              className="w-full rounded-xl border border-gray-200 dark:border-white/10 bg-gray-50 dark:bg-black/30 px-3 py-2"
            />
          </div>
          <div>
            <label className="font-semibold block mb-1">Principal Designation (EN)</label>
            <input
              value={principalWelcome.designation_en || ""}
              onChange={(e) =>
                setHomeForm({
                  ...homeForm,
                  principal_welcome: { ...principalWelcome, designation_en: e.target.value },
                })
              }
              className="w-full rounded-xl border border-gray-200 dark:border-white/10 bg-gray-50 dark:bg-black/30 px-3 py-2"
            />
          </div>
          <div>
            <label className="font-semibold block mb-1">Principal Photo URL</label>
            <div className="flex gap-2">
              <input
                value={principalWelcome.photo_url || ""}
                onChange={(e) =>
                  setHomeForm({
                    ...homeForm,
                    principal_welcome: { ...principalWelcome, photo_url: e.target.value },
                  })
                }
                placeholder="/api/v1/public/site/media/..."
                className="flex-1 rounded-xl border border-gray-200 dark:border-white/10 bg-gray-50 dark:bg-black/30 px-3 py-2"
              />
              {imageAssets.length > 0 && (
                <select
                  aria-label="Pick principal photo"
                  value=""
                  onChange={(e) => {
                    if (e.target.value) {
                      setHomeForm({
                        ...homeForm,
                        principal_welcome: { ...principalWelcome, photo_url: e.target.value },
                      });
                    }
                  }}
                  className="rounded-xl border border-gray-200 dark:border-white/10 bg-gray-50 dark:bg-black/30 px-2 py-2"
                >
                  <option value="">Media...</option>
                  {imageAssets.map((a) => (
                    <option key={a.id} value={a.public_url}>{a.file_name}</option>
                  ))}
                </select>
              )}
            </div>
          </div>
          <div>
            <label className="font-semibold block mb-1">Principal Welcome Message (EN)</label>
            <textarea
              rows={3}
              value={principalWelcome.message_en || ""}
              onChange={(e) =>
                setHomeForm({
                  ...homeForm,
                  principal_welcome: { ...principalWelcome, message_en: e.target.value },
                })
              }
              className="w-full rounded-xl border border-gray-200 dark:border-white/10 bg-gray-50 dark:bg-black/30 px-3 py-2"
            />
          </div>
          <div>
            <label className="font-semibold block mb-1">Principal Welcome Message (BN)</label>
            <textarea
              rows={3}
              value={principalWelcome.message_bn || ""}
              onChange={(e) =>
                setHomeForm({
                  ...homeForm,
                  principal_welcome: { ...principalWelcome, message_bn: e.target.value },
                })
              }
              className="w-full rounded-xl border border-gray-200 dark:border-white/10 bg-gray-50 dark:bg-black/30 px-3 py-2"
            />
          </div>
        </div>
      </div>

      {/* 4. Why Choose Us Pillars Editor */}
      <div className="rounded-2xl bg-white dark:bg-[#0f0f11] border border-gray-200 dark:border-white/10 p-6 space-y-4">
        <div className="flex items-center justify-between">
          <div>
            <h2 className="font-bold text-sm">Why Choose Our School Pillars ({whyChooseItems.length})</h2>
            <p className="text-gray-500 mt-0.5">Configurable institutional highlights displayed on the homepage.</p>
          </div>
          <button
            type="button"
            onClick={() =>
              setHomeForm({
                ...homeForm,
                why_choose_items: [
                  ...whyChooseItems,
                  { title_en: "", title_bn: "", detail_en: "", detail_bn: "" },
                ],
              })
            }
            className="px-3 py-1.5 rounded-xl border border-gray-200 dark:border-white/15 font-semibold inline-flex items-center gap-1"
          >
            <Plus size={13} />
            <span>Add Pillar</span>
          </button>
        </div>
        <div className="space-y-3">
          {whyChooseItems.map((item, idx) => (
            <div key={idx} className="rounded-xl border border-gray-200 dark:border-white/10 p-4 space-y-2 bg-gray-50/50 dark:bg-black/20">
              <div className="flex items-center justify-between">
                <span className="font-bold text-[11px] uppercase text-gray-500">Pillar 0{idx + 1}</span>
                <button
                  type="button"
                  onClick={() =>
                    setHomeForm({
                      ...homeForm,
                      why_choose_items: whyChooseItems.filter((_, i) => i !== idx),
                    })
                  }
                  className="text-red-600 p-1 rounded hover:bg-red-50"
                >
                  <Trash2 size={13} />
                </button>
              </div>
              <div className="grid grid-cols-1 md:grid-cols-2 gap-2">
                <input
                  placeholder="Title (EN)"
                  value={item.title_en || ""}
                  onChange={(e) => updateWhyChoose(idx, { title_en: e.target.value })}
                  className="rounded-lg border border-gray-200 dark:border-white/10 bg-white dark:bg-[#0f0f11] px-3 py-1.5"
                />
                <input
                  placeholder="Title (BN)"
                  value={item.title_bn || ""}
                  onChange={(e) => updateWhyChoose(idx, { title_bn: e.target.value })}
                  className="rounded-lg border border-gray-200 dark:border-white/10 bg-white dark:bg-[#0f0f11] px-3 py-1.5"
                />
                <input
                  placeholder="Description (EN)"
                  value={item.detail_en || ""}
                  onChange={(e) => updateWhyChoose(idx, { detail_en: e.target.value })}
                  className="rounded-lg border border-gray-200 dark:border-white/10 bg-white dark:bg-[#0f0f11] px-3 py-1.5"
                />
                <input
                  placeholder="Description (BN)"
                  value={item.detail_bn || ""}
                  onChange={(e) => updateWhyChoose(idx, { detail_bn: e.target.value })}
                  className="rounded-lg border border-gray-200 dark:border-white/10 bg-white dark:bg-[#0f0f11] px-3 py-1.5"
                />
              </div>
            </div>
          ))}
        </div>
      </div>

      {/* 5. Special Academic Programs Editor */}
      <div className="rounded-2xl bg-white dark:bg-[#0f0f11] border border-gray-200 dark:border-white/10 p-6 space-y-4">
        <div className="flex items-center justify-between">
          <div>
            <h2 className="font-bold text-sm">Special Academic Programs ({specialPrograms.length})</h2>
            <p className="text-gray-500 mt-0.5">Featured co-curricular & academic enrichment blocks.</p>
          </div>
          <button
            type="button"
            onClick={() =>
              setHomeForm({
                ...homeForm,
                special_programs: [
                  ...specialPrograms,
                  { tag_en: "", tag_bn: "", title_en: "", title_bn: "", summary_en: "", summary_bn: "" },
                ],
              })
            }
            className="px-3 py-1.5 rounded-xl border border-gray-200 dark:border-white/15 font-semibold inline-flex items-center gap-1"
          >
            <Plus size={13} />
            <span>Add Special Program</span>
          </button>
        </div>
        <div className="space-y-3">
          {specialPrograms.map((sp, idx) => (
            <div key={idx} className="rounded-xl border border-gray-200 dark:border-white/10 p-4 space-y-2 bg-gray-50/50 dark:bg-black/20">
              <div className="flex items-center justify-between">
                <span className="font-bold text-[11px] uppercase text-gray-500">Program 0{idx + 1}</span>
                <button
                  type="button"
                  onClick={() =>
                    setHomeForm({
                      ...homeForm,
                      special_programs: specialPrograms.filter((_, i) => i !== idx),
                    })
                  }
                  className="text-red-600 p-1 rounded hover:bg-red-50"
                >
                  <Trash2 size={13} />
                </button>
              </div>
              <div className="grid grid-cols-1 md:grid-cols-2 gap-2">
                <input
                  placeholder="Tag (EN)"
                  value={sp.tag_en || ""}
                  onChange={(e) => updateSpecialProgram(idx, { tag_en: e.target.value })}
                  className="rounded-lg border border-gray-200 dark:border-white/10 bg-white dark:bg-[#0f0f11] px-3 py-1.5"
                />
                <input
                  placeholder="Tag (BN)"
                  value={sp.tag_bn || ""}
                  onChange={(e) => updateSpecialProgram(idx, { tag_bn: e.target.value })}
                  className="rounded-lg border border-gray-200 dark:border-white/10 bg-white dark:bg-[#0f0f11] px-3 py-1.5"
                />
                <input
                  placeholder="Title (EN)"
                  value={sp.title_en || ""}
                  onChange={(e) => updateSpecialProgram(idx, { title_en: e.target.value })}
                  className="rounded-lg border border-gray-200 dark:border-white/10 bg-white dark:bg-[#0f0f11] px-3 py-1.5"
                />
                <input
                  placeholder="Title (BN)"
                  value={sp.title_bn || ""}
                  onChange={(e) => updateSpecialProgram(idx, { title_bn: e.target.value })}
                  className="rounded-lg border border-gray-200 dark:border-white/10 bg-white dark:bg-[#0f0f11] px-3 py-1.5"
                />
                <input
                  placeholder="Summary (EN)"
                  value={sp.summary_en || ""}
                  onChange={(e) => updateSpecialProgram(idx, { summary_en: e.target.value })}
                  className="rounded-lg border border-gray-200 dark:border-white/10 bg-white dark:bg-[#0f0f11] px-3 py-1.5"
                />
                <input
                  placeholder="Summary (BN)"
                  value={sp.summary_bn || ""}
                  onChange={(e) => updateSpecialProgram(idx, { summary_bn: e.target.value })}
                  className="rounded-lg border border-gray-200 dark:border-white/10 bg-white dark:bg-[#0f0f11] px-3 py-1.5"
                />
              </div>
            </div>
          ))}
        </div>

        <div className="flex justify-end pt-2">
          <button
            type="submit"
            disabled={busy}
            className="px-6 py-2.5 rounded-xl bg-blue-600 hover:bg-blue-700 text-white font-semibold inline-flex items-center gap-1.5"
          >
            <Save size={14} />
            <span>Save Homepage & Hero Draft</span>
          </button>
        </div>
      </div>
    </form>
  );
}
