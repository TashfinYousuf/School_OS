import type { Metadata } from "next";
import { notFound } from "next/navigation";
import { SchoolNoticesView } from "@/components/school-site/SchoolSubpages";
import { generateSchoolSubpageMetadata } from "@/lib/school-metadata";
import { fetchPublicBootstrap, fetchPublicNotices } from "@/lib/website-api";

export const dynamic = "force-dynamic";

export async function generateMetadata({ params }: { params: Promise<{ slug: string }> }): Promise<Metadata> {
  const { slug } = await params;
  return generateSchoolSubpageMetadata(slug, "Notice Board");
}

export default async function SchoolNoticesPage({
  params,
  searchParams,
}: {
  params: Promise<{ slug: string }>;
  searchParams: Promise<{ preview_token?: string }>;
}) {
  const [{ slug }, sp] = await Promise.all([params, searchParams]);
  const pt = sp?.preview_token;
  const [site, noticeRes] = await Promise.all([
    fetchPublicBootstrap(slug, pt),
    fetchPublicNotices(slug, undefined, undefined, pt),
  ]);
  if (!site) notFound();
  return <SchoolNoticesView notices={noticeRes?.notices || site.latest_notices || []} />;
}
