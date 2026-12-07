import type { Metadata } from "next";
import { headers } from "next/headers";
import {
  fetchPublicBootstrapForMetadata,
  type PublicSiteBootstrap,
} from "@/lib/website-api";

export async function generateSchoolSubpageMetadata(
  slug: string,
  titleOrBuilder:
    | string
    | ((site: PublicSiteBootstrap | null, institutionName: string) => Metadata)
): Promise<Metadata> {
  const hdrs = await headers();
  const previewToken = hdrs.get("x-educationos-preview-token");
  const site = await fetchPublicBootstrapForMetadata(slug, previewToken);
  const name = site?.brand_identity?.school_name || "Institution";
  if (typeof titleOrBuilder === "function") {
    return titleOrBuilder(site, name);
  }
  return { title: `${titleOrBuilder} | ${name}` };
}
