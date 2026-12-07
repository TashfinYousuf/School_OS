"use client";

import React, { createContext, useContext } from "react";
import { buildSchoolHref, resolvePublicMediaUrl } from "@/lib/website-api";

interface SchoolSiteContextValue {
  slug: string;
  basePath: string;
  previewToken?: string | null;
  href: (subpath?: string) => string;
  mediaUrl: (url?: string | null) => string | null;
}

const SchoolSiteContext = createContext<SchoolSiteContextValue | null>(null);

export function SchoolSiteProvider({
  slug,
  basePath,
  previewToken,
  children,
}: {
  slug: string;
  basePath: string;
  previewToken?: string | null;
  children: React.ReactNode;
}) {
  const value: SchoolSiteContextValue = {
    slug,
    basePath,
    previewToken,
    href: (subpath = "") => buildSchoolHref(basePath, subpath, previewToken),
    mediaUrl: (url) => resolvePublicMediaUrl(url, slug, previewToken),
  };
  return <SchoolSiteContext.Provider value={value}>{children}</SchoolSiteContext.Provider>;
}

export function useSchoolSiteContext(fallbackSlug: string = ""): SchoolSiteContextValue {
  const ctx = useContext(SchoolSiteContext);
  if (ctx) return ctx;
  const fallbackBase = fallbackSlug ? `/school/${fallbackSlug}` : "";
  return {
    slug: fallbackSlug,
    basePath: fallbackBase,
    previewToken: null,
    href: (subpath = "") => buildSchoolHref(fallbackBase, subpath, null),
    mediaUrl: (url) => resolvePublicMediaUrl(url, fallbackSlug, null),
  };
}
