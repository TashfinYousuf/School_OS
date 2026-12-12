"use client";

import React, { useCallback, useEffect, useMemo, useRef, useState } from "react";
import Link from "next/link";
import {
  ArrowRight,
  ChevronLeft,
  ChevronRight,
  GraduationCap,
  MapPin,
  MessageCircle,
  Pause,
  Play,
} from "lucide-react";
import {
  buildSchoolHref,
  resolvePublicMediaUrl,
  sanitizeSafeHttpUrl,
  trackSchoolConversion,
  type HeroSlideConfig,
  type PublicSiteBootstrap,
} from "@/lib/website-api";

interface HeroSliderProps {
  site: PublicSiteBootstrap;
  basePath: string;
  previewToken?: string | null;
  isBn: boolean;
  whatsappHref: string | null;
}

export default function HeroSlider({
  site,
  basePath,
  previewToken,
  isBn,
  whatsappHref,
}: HeroSliderProps) {
  const brand = site.brand_identity || {};
  const home = site.home_sections || {};
  const schoolName = (isBn && brand.school_name_bn) || brand.school_name || "Institutional Website";
  const logoSrc = resolvePublicMediaUrl(brand.logo_url, site.slug, previewToken);
  const analyticsEnabled = Boolean(brand.analytics_enabled);

  // Configurable autoplay interval: 5000ms default, clamped to [3000ms, 10000ms]
  const rawInterval = Number(home.hero_autoplay_interval_ms);
  const autoplayIntervalMs = Number.isFinite(rawInterval)
    ? Math.min(10000, Math.max(3000, Math.round(rawInterval)))
    : 5000;

  const slides: HeroSlideConfig[] = useMemo(() => {
    const raw: HeroSlideConfig[] = Array.isArray(home.hero_slides)
      ? home.hero_slides.filter(
          (s: HeroSlideConfig) => s && (s.headline_en || s.headline_bn || s.image_url)
        )
      : [];
    if (raw.length > 0) {
      return raw.slice(0, 3);
    }
    return [
      {
        id: "default-slide-1",
        image_url: brand.hero_image_url || "",
        desktop_focal_point: "center center",
        mobile_focal_point: "center center",
        badge_en: home.hero_badge_en || "Official Institutional Portal",
        badge_bn: home.hero_badge_bn || "অফিশিয়াল প্রাতিষ্ঠানিক ওয়েবসাইট",
        headline_en: home.hero_headline_en || schoolName,
        headline_bn: home.hero_headline_bn || schoolName,
        description_en: home.hero_subheadline_en || "",
        description_bn: home.hero_subheadline_bn || "",
        cta_label_en: brand.academic_session
          ? `Admission ${brand.academic_session} Inquiry`
          : "Admission Inquiry",
        cta_label_bn: brand.academic_session
          ? `ভর্তি ${brand.academic_session} অনুসন্ধান`
          : "ভর্তি অনুসন্ধান",
        cta_href: "/admissions",
        secondary_cta_label_en: "Explore Academics",
        secondary_cta_label_bn: "একাডেমিক কার্যক্রম",
        secondary_cta_href: "/academics",
      },
    ];
  }, [brand, home, schoolName]);

  const [activeIndex, setActiveIndex] = useState(0);
  const [hasSwitchedSlide, setHasSwitchedSlide] = useState(false);
  const [loadedIndices, setLoadedIndices] = useState<Set<number>>(() => new Set([0]));
  const [manualPaused, setManualPaused] = useState(false);
  const [isHovered, setIsHovered] = useState(false);
  const [isFocusWithin, setIsFocusWithin] = useState(false);
  const [isTabHidden, setIsTabHidden] = useState(false);
  const [prefersReducedMotion, setPrefersReducedMotion] = useState(false);
  const [timerResetTick, setTimerResetTick] = useState(0);
  const [logoFailed, setLogoFailed] = useState(false);

  const safeIndex = activeIndex % slides.length;
  const current = slides[safeIndex];
  const lastAdvanceAtRef = useRef<number>(0);

  // Sync tab visibility & prefers-reduced-motion listeners cleanly
  useEffect(() => {
    if (typeof window === "undefined" || typeof document === "undefined") return;

    const updateVisibility = () => {
      setIsTabHidden(document.visibilityState === "hidden");
    };
    updateVisibility();
    document.addEventListener("visibilitychange", updateVisibility);

    const mq = window.matchMedia
      ? window.matchMedia("(prefers-reduced-motion: reduce)")
      : null;
    const updateReduced = () => {
      setPrefersReducedMotion(Boolean(mq?.matches));
    };
    updateReduced();
    if (mq?.addEventListener) {
      mq.addEventListener("change", updateReduced);
    }

    return () => {
      document.removeEventListener("visibilitychange", updateVisibility);
      if (mq?.removeEventListener) {
        mq.removeEventListener("change", updateReduced);
      }
    };
  }, []);

  const goToSlide = useCallback(
    (nextIdx: number, isManual: boolean = false) => {
      const normalized = ((nextIdx % slides.length) + slides.length) % slides.length;
      setHasSwitchedSlide(true);
      setActiveIndex(normalized);
      lastAdvanceAtRef.current = Date.now();
      setLoadedIndices((prev) => {
        if (prev.has(normalized)) return prev;
        const copy = new Set(prev);
        copy.add(normalized);
        return copy;
      });
      if (isManual) {
        setTimerResetTick((t) => t + 1);
      }
    },
    [slides.length]
  );

  const isAutoplayPaused =
    slides.length <= 1 || manualPaused || isHovered || isFocusWithin || isTabHidden || prefersReducedMotion;

  // Deterministic autoplay timer: resets cleanly on manual interaction and never stacks callbacks
  useEffect(() => {
    if (isAutoplayPaused) return;
    const id = window.setInterval(() => {
      setHasSwitchedSlide(true);
      setActiveIndex((prev) => {
        const next = (prev + 1) % slides.length;
        setLoadedIndices((loaded) => {
          if (loaded.has(next)) return loaded;
          const copy = new Set(loaded);
          copy.add(next);
          return copy;
        });
        return next;
      });
    }, autoplayIntervalMs);
    return () => window.clearInterval(id);
  }, [isAutoplayPaused, autoplayIntervalMs, slides.length, timerResetTick]);

  const resolveSlideHref = (rawHref?: string | null, fallbackPath: string = "/admissions") => {
    const href = (rawHref || fallbackPath).trim();
    if (href.startsWith("http://") || href.startsWith("https://")) {
      return sanitizeSafeHttpUrl(href) || buildSchoolHref(basePath, fallbackPath, previewToken);
    }
    if (href.startsWith("/login")) {
      return href;
    }
    return buildSchoolHref(basePath, href, previewToken);
  };

  const primaryBadge = isBn ? current.badge_bn || current.badge_en : current.badge_en || current.badge_bn;
  const primaryHeadline = isBn
    ? current.headline_bn || current.headline_en || schoolName
    : current.headline_en || current.headline_bn || schoolName;
  const primaryDesc = isBn
    ? current.description_bn || current.description_en
    : current.description_en || current.description_bn;
  const primaryCtaLabel = isBn
    ? current.cta_label_bn || current.cta_label_en || "ভর্তি অনুসন্ধান"
    : current.cta_label_en || current.cta_label_bn || "Admission Inquiry";
  const secondaryCtaLabel = isBn
    ? current.secondary_cta_label_bn || current.secondary_cta_label_en
    : current.secondary_cta_label_en || current.secondary_cta_label_bn;

  const activePhotoUrl = resolvePublicMediaUrl(
    current.image_url || brand.hero_image_url,
    site.slug,
    previewToken
  );

  return (
    <section
      aria-roledescription="carousel"
      aria-label={isBn ? "প্রতিষ্ঠান প্রদর্শনী" : "Institutional Showcase"}
      onMouseEnter={() => setIsHovered(true)}
      onMouseLeave={() => setIsHovered(false)}
      onFocusCapture={() => setIsFocusWithin(true)}
      onBlurCapture={(e) => {
        if (!e.currentTarget.contains(e.relatedTarget as Node | null)) {
          setIsFocusWithin(false);
        }
      }}
      className="relative bg-[var(--site-navy,#173B67)] text-white overflow-hidden border-b-4 border-[var(--site-gold,#D9A441)]"
    >
      {/* Background photographic layer with 800ms crossfade and restrained zoom */}
      <div className="absolute inset-0 pointer-events-none">
        {slides.map((slide, idx) => {
          const slidePhoto = resolvePublicMediaUrl(
            slide.image_url || (idx === 0 ? brand.hero_image_url : null),
            site.slug,
            previewToken
          );
          if (!slidePhoto || (!loadedIndices.has(idx) && idx !== safeIndex)) {
            return null;
          }
          const isActive = idx === safeIndex;
          return (
            <div
              key={slide.id || idx}
              className="absolute inset-0 transition-opacity duration-[800ms] ease-out"
              style={{ opacity: isActive ? 0.34 : 0 }}
            >
              {/* eslint-disable-next-line @next/next/no-img-element */}
              <img
                src={slidePhoto}
                alt={
                  (isBn ? slide.headline_bn || slide.headline_en : slide.headline_en) ||
                  schoolName
                }
                loading={idx === 0 ? "eager" : "lazy"}
                fetchPriority={idx === 0 ? "high" : "auto"}
                className={`w-full h-full object-cover institutional-focal-img transition-transform duration-[900ms] ease-out ${
                  isActive && !prefersReducedMotion ? "scale-100" : "scale-[1.03]"
                }`}
                style={
                  {
                    "--focal-desktop": slide.desktop_focal_point || "center center",
                    "--focal-mobile": slide.mobile_focal_point || "center center",
                  } as React.CSSProperties
                }
              />
            </div>
          );
        })}
        <div
          className="absolute inset-0"
          style={{
            background:
              "linear-gradient(95deg, rgba(23,59,103,0.96) 0%, rgba(23,59,103,0.86) 58%, rgba(40,92,145,0.72) 100%)",
          }}
        />
      </div>

      {/* Editorial Grid Content */}
      <div className="relative z-10 max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-12 sm:py-16 lg:py-20">
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-8 lg:gap-12 items-center min-h-[400px]">
          <div className="lg:col-span-7 space-y-5">
            <div
              key={`slide-text-${safeIndex}`}
              className={`space-y-5 ${
                hasSwitchedSlide && !prefersReducedMotion ? "institutional-hero-text" : ""
              }`}
            >
              {primaryBadge && (
                <div className="inline-flex items-center gap-2 px-3.5 py-1.5 rounded-full bg-[#D9A441]/15 border border-[#D9A441]/45 text-[#F6D78F] text-xs font-semibold tracking-wide">
                  <span className="w-1.5 h-1.5 rounded-full bg-[#D9A441]" />
                  <span>{primaryBadge}</span>
                </div>
              )}

              <h1 className="text-3xl sm:text-4xl lg:text-[3.1rem] font-extrabold tracking-tight text-white leading-[1.12]">
                {primaryHeadline}
              </h1>

              {primaryDesc && (
                <p className="text-base sm:text-lg text-[#EEF4F9]/90 leading-relaxed max-w-2xl">
                  {primaryDesc}
                </p>
              )}

              <div className="flex flex-wrap items-center gap-3 pt-2">
                <Link
                  href={resolveSlideHref(current.cta_href, "/admissions")}
                  className="inline-flex items-center gap-2 px-6 py-3.5 rounded-xl bg-[var(--site-gold,#D9A441)] hover:opacity-95 text-[var(--site-navy,#173B67)] text-sm font-bold shadow-sm transition-opacity"
                >
                  <span>{primaryCtaLabel}</span>
                  <ArrowRight size={16} />
                </Link>

                {secondaryCtaLabel && (
                  <Link
                    href={resolveSlideHref(current.secondary_cta_href, "/academics")}
                    className="inline-flex items-center gap-2 px-5 py-3.5 rounded-xl bg-white/10 hover:bg-white/20 text-white text-sm font-semibold border border-white/25 transition-colors"
                  >
                    <span>{secondaryCtaLabel}</span>
                  </Link>
                )}

                {whatsappHref && (
                  <a
                    href={whatsappHref}
                    target="_blank"
                    rel="noopener noreferrer"
                    onClick={() =>
                      trackSchoolConversion("whatsapp_click", { surface: "hero" }, analyticsEnabled)
                    }
                    className="inline-flex items-center gap-2 px-5 py-3.5 rounded-xl bg-[var(--site-emerald,#477C68)] hover:opacity-95 text-white text-sm font-semibold border border-white/20 transition-opacity"
                  >
                    <MessageCircle size={16} />
                    <span>{isBn ? "হোয়াটসঅ্যাপ" : "WhatsApp"}</span>
                  </a>
                )}
              </div>
            </div>
          </div>

          {/* Right Institutional Showcase Frame */}
          <div className="lg:col-span-5">
            <div className="rounded-2xl border border-white/20 bg-white/98 text-[#263445] overflow-hidden shadow-lg">
              <div className="relative h-64 sm:h-76 w-full overflow-hidden bg-[#EEF4F9]">
                {activePhotoUrl ? (
                  // eslint-disable-next-line @next/next/no-img-element
                  <img
                    src={activePhotoUrl}
                    alt={schoolName}
                    loading={safeIndex === 0 ? "eager" : "lazy"}
                    fetchPriority={safeIndex === 0 ? "high" : "auto"}
                    className={`w-full h-full object-cover institutional-focal-img transition-transform duration-[900ms] ease-out ${
                      prefersReducedMotion ? "" : "hover:scale-[1.03]"
                    }`}
                    style={
                      {
                        "--focal-desktop": current.desktop_focal_point || "center center",
                        "--focal-mobile": current.mobile_focal_point || "center center",
                      } as React.CSSProperties
                    }
                  />
                ) : (
                  <div className="h-full w-full flex flex-col items-center justify-center p-8 text-center space-y-4 bg-gradient-to-br from-[#FAF9F5] via-[#EEF4F9] to-white">
                    <div className="w-20 h-20 rounded-full border-2 border-[#D9A441] bg-[#173B67] flex items-center justify-center overflow-hidden shadow-sm">
                      {logoSrc && !logoFailed ? (
                        // eslint-disable-next-line @next/next/no-img-element
                        <img
                          src={logoSrc}
                          alt={schoolName}
                          className="w-full h-full object-cover"
                          onError={() => setLogoFailed(true)}
                        />
                      ) : (
                        <GraduationCap size={34} className="text-[#D9A441]" />
                      )}
                    </div>
                    <div className="space-y-1">
                      <p className="font-bold text-lg text-[#173B67] tracking-tight">{schoolName}</p>
                      {(brand.address || brand.address_bn) && (
                        <p className="text-xs text-[#64748B] inline-flex items-center gap-1 justify-center">
                          <MapPin size={12} className="text-[#477C68] shrink-0" />
                          <span>{isBn && brand.address_bn ? brand.address_bn : brand.address}</span>
                        </p>
                      )}
                    </div>
                    {(brand.admission_classes || brand.admission_classes_bn) && (
                      <div className="inline-flex items-center gap-2 px-3.5 py-1 rounded-full bg-[#EEF4F9] border border-[#E5E9EF] text-[11px] font-semibold text-[#173B67]">
                        <span>
                          {isBn
                            ? brand.admission_classes_bn || brand.admission_classes
                            : brand.admission_classes}
                        </span>
                      </div>
                    )}
                  </div>
                )}
              </div>

              <div className="px-5 py-3.5 bg-[#FAF9F5] border-t border-[#E5E9EF] grid grid-cols-2 gap-4 text-xs">
                <div>
                  <div className="text-[#64748B]">{isBn ? "শ্রেণি কার্যক্রম" : "Classes Offered"}</div>
                  <div className="font-bold text-[#173B67] mt-0.5 truncate">
                    {isBn
                      ? brand.admission_classes_bn || brand.admission_classes || "—"
                      : brand.admission_classes || "—"}
                  </div>
                </div>
                <div>
                  <div className="text-[#64748B]">{isBn ? "অফিস হেল্পলাইন" : "Admissions Desk"}</div>
                  <div className="font-bold text-[#285C91] mt-0.5 truncate">
                    {brand.primary_phone || "—"}
                  </div>
                </div>
              </div>
            </div>
          </div>
        </div>

        {/* Carousel Controls, Progress Bar & Slide Indicators */}
        {slides.length > 1 && (
          <div className="mt-8 pt-4 border-t border-white/15 space-y-2.5">
            <div className="h-1 w-full rounded-full bg-white/15 overflow-hidden" aria-hidden="true">
              <div
                key={`progress-${safeIndex}-${timerResetTick}`}
                className={`h-full bg-[var(--site-gold,#D9A441)] hero-slide-progress ${
                  isAutoplayPaused ? "hero-slide-progress-paused" : ""
                }`}
                style={{ "--hero-interval": `${autoplayIntervalMs}ms` } as React.CSSProperties}
              />
            </div>

            <div className="flex flex-wrap items-center justify-between gap-4">
              <div className="flex items-center gap-1" role="tablist" aria-label="Hero slides">
                {slides.map((s, idx) => (
                  <button
                    key={s.id || idx}
                    type="button"
                    role="tab"
                    aria-selected={idx === safeIndex}
                    aria-label={`Slide ${idx + 1}`}
                    onClick={() => goToSlide(idx, true)}
                    className="min-w-[28px] min-h-[28px] inline-flex items-center justify-center rounded-full"
                  >
                    <span
                      className={`h-2 rounded-full transition-all duration-300 ${
                        idx === safeIndex
                          ? "w-7 bg-[#D9A441]"
                          : "w-2 bg-white/40 hover:bg-white/70"
                      }`}
                    />
                  </button>
                ))}
                <span className="ml-2 text-[11px] font-mono text-[#EEF4F9]/85">
                  0{safeIndex + 1} / 0{slides.length}
                </span>
                {manualPaused && (
                  <span className="ml-1 text-[10px] uppercase tracking-wider text-[#F6D78F]">
                    {isBn ? "বিরতি" : "Paused"}
                  </span>
                )}
              </div>

              <div className="flex items-center gap-2">
                <button
                  type="button"
                  onClick={() => setManualPaused((p) => !p)}
                  aria-label={manualPaused ? "Resume slideshow" : "Pause slideshow"}
                  className="p-2 rounded-lg border border-white/20 text-[#EEF4F9] hover:text-white hover:bg-white/10 transition-colors"
                >
                  {manualPaused ? <Play size={14} /> : <Pause size={14} />}
                </button>
                <button
                  type="button"
                  onClick={() => goToSlide(safeIndex - 1, true)}
                  aria-label="Previous slide"
                  className="p-2 rounded-lg border border-white/20 text-[#EEF4F9] hover:text-white hover:bg-white/10 transition-colors"
                >
                  <ChevronLeft size={16} />
                </button>
                <button
                  type="button"
                  onClick={() => goToSlide(safeIndex + 1, true)}
                  aria-label="Next slide"
                  className="p-2 rounded-lg border border-white/20 text-[#EEF4F9] hover:text-white hover:bg-white/10 transition-colors"
                >
                  <ChevronRight size={16} />
                </button>
              </div>
            </div>
          </div>
        )}
      </div>
    </section>
  );
}
