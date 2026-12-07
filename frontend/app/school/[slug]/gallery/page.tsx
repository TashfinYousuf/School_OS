import type { Metadata } from "next";
import { notFound } from "next/navigation";
import { SchoolGalleryView } from "@/components/school-site/SchoolSubpages";
import { generateSchoolSubpageMetadata } from "@/lib/school-metadata";
import { fetchPublicBootstrap, fetchPublicGallery } from "@/lib/website-api";

export const dynamic = "force-dynamic";

export async function generateMetadata({ params }: { params: Promise<{ slug: string }> }): Promise<Metadata> {
  const { slug } = await params;
  return generateSchoolSubpageMetadata(slug, "Campus Gallery");
}

export default async function SchoolGalleryPage({
  params,
  searchParams,
}: {
  params: Promise<{ slug: string }>;
  searchParams: Promise<{ preview_token?: string }>;
}) {
  const [{ slug }, sp] = await Promise.all([params, searchParams]);
  const pt = sp?.preview_token;
  const [site, galleryRes] = await Promise.all([
    fetchPublicBootstrap(slug, pt),
    fetchPublicGallery(slug, undefined, pt),
  ]);
  if (!site) notFound();
  return <SchoolGalleryView albums={galleryRes?.albums || []} />;
}
