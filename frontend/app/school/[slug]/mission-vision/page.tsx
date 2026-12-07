import type { Metadata } from "next";
import { notFound } from "next/navigation";
import { SchoolMissionVisionView } from "@/components/school-site/SchoolExtraPages";
import { generateSchoolSubpageMetadata } from "@/lib/school-metadata";
import { fetchPublicBootstrap } from "@/lib/website-api";

export const dynamic = "force-dynamic";

export async function generateMetadata({ params }: { params: Promise<{ slug: string }> }): Promise<Metadata> {
  const { slug } = await params;
  return generateSchoolSubpageMetadata(slug, "Mission & Vision");
}

export default async function SchoolMissionVisionPage({
  params,
  searchParams,
}: {
  params: Promise<{ slug: string }>;
  searchParams: Promise<{ preview_token?: string }>;
}) {
  const [{ slug }, sp] = await Promise.all([params, searchParams]);
  const site = await fetchPublicBootstrap(slug, sp?.preview_token);
  if (!site) notFound();
  return <SchoolMissionVisionView site={site} />;
}
