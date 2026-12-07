import React from "react";
import type { Metadata } from "next";
import { headers } from "next/headers";
import { notFound } from "next/navigation";
import Script from "next/script";
import SchoolSiteShell from "@/components/school-site/SchoolSiteShell";
import {
  fetchPublicBootstrap,
  fetchPublicBootstrapForMetadata,
  resolvePublicMediaUrl,
} from "@/lib/website-api";

export const dynamic = "force-dynamic";

export async function generateMetadata({
  params,
}: {
  params: Promise<{ slug: string }>;
}): Promise<Metadata> {
  const { slug } = await params;
  const hdrs = await headers();
  const previewToken = hdrs.get("x-educationos-preview-token");
  const canonicalHostHdr = hdrs.get("x-educationos-canonical-host");
  const preventIndexing = hdrs.get("x-educationos-prevent-indexing") === "1";

  const site = await fetchPublicBootstrapForMetadata(slug, previewToken);
  if (!site) {
    return { title: "Institutional Website" };
  }
  const seo = site.seo_settings || {};
  const brand = site.brand_identity || {};
  const title = seo.site_title_en || brand.school_name || "Institutional Website";
  const description =
    seo.meta_description_en || `Official website of ${brand.school_name || "Institution"}.`;
  const canonicalDomain =
    canonicalHostHdr || seo.canonical_domain || site.domain?.canonical_hostname;
  const canonicalUrl = canonicalDomain ? `https://${canonicalDomain}` : undefined;
  const ogImg = resolvePublicMediaUrl(
    seo.og_image_url || brand.hero_image_url || brand.logo_url,
    site.slug,
    previewToken
  );

  return {
    title,
    description,
    keywords: Array.isArray(seo.keywords) ? seo.keywords : undefined,
    alternates: canonicalUrl ? { canonical: canonicalUrl } : undefined,
    robots: site.is_preview
      ? { index: false, follow: false }
      : preventIndexing
      ? { index: false, follow: true }
      : { index: true, follow: true },
    openGraph: {
      title,
      description,
      type: "website",
      url: canonicalUrl,
      siteName: brand.school_name || title,
      images: ogImg ? [{ url: ogImg, alt: brand.school_name || title }] : undefined,
    },
    twitter: {
      card: "summary_large_image",
      title,
      description,
      images: ogImg ? [ogImg] : undefined,
    },
  };
}

export default async function SchoolSiteLayout({
  children,
  params,
}: {
  children: React.ReactNode;
  params: Promise<{ slug: string }>;
}) {
  const { slug } = await params;
  const hdrs = await headers();
  const previewToken = hdrs.get("x-educationos-preview-token");
  const basePathHdr = hdrs.get("x-educationos-base-path");
  const effectiveBasePath = basePathHdr !== null ? basePathHdr : `/school/${slug}`;

  const site = await fetchPublicBootstrap(slug, previewToken);
  if (!site) {
    notFound();
  }

  const brand = site.brand_identity || {};
  const seo = site.seo_settings || {};
  const canonicalHostHdr = hdrs.get("x-educationos-canonical-host");
  const effectiveCanonicalDomain =
    canonicalHostHdr || seo.canonical_domain || site.domain?.canonical_hostname;
  const canonicalUrl = effectiveCanonicalDomain ? `https://${effectiveCanonicalDomain}` : undefined;

  // Verified-facts-only EducationalOrganization JSON-LD (zero unverified EIIN/founding year/rankings)
  const jsonLd: Record<string, unknown> = {
    "@context": "https://schema.org",
    "@type": "School",
    name: brand.school_name,
    ...(brand.school_name_bn ? { alternateName: brand.school_name_bn } : {}),
    ...(canonicalUrl ? { url: canonicalUrl } : {}),
    ...(brand.primary_phone ? { telephone: brand.primary_phone } : {}),
    ...(brand.email ? { email: brand.email } : {}),
    ...(brand.address
      ? {
          address: {
            "@type": "PostalAddress",
            streetAddress: brand.address,
            ...(seo.local_seo_city ? { addressLocality: seo.local_seo_city } : {}),
            addressCountry: "BD",
          },
        }
      : {}),
    ...(brand.facebook_url ? { sameAs: [brand.facebook_url] } : {}),
  };

  return (
    <>
      <Script
        id={`school-jsonld-${site.slug}`}
        type="application/ld+json"
        strategy="afterInteractive"
        dangerouslySetInnerHTML={{ __html: JSON.stringify(jsonLd) }}
      />
      <SchoolSiteShell
        site={site}
        basePath={effectiveBasePath}
        previewToken={previewToken}
      >
        {children}
      </SchoolSiteShell>
    </>
  );
}
