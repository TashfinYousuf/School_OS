import type { Metadata } from "next";
import { notFound } from "next/navigation";
import { SchoolMarksDistributionView } from "@/components/school-site/SchoolExtraPages";
import { generateSchoolSubpageMetadata } from "@/lib/school-metadata";
import { fetchPublicBootstrap, fetchPublicMarksDistribution } from "@/lib/website-api";

export const dynamic = "force-dynamic";

export async function generateMetadata({ params }: { params: Promise<{ slug: string }> }): Promise<Metadata> {
  const { slug } = await params;
  return generateSchoolSubpageMetadata(slug, "Marks Distribution");
}

export default async function SchoolMarksDistributionPage({
  params,
  searchParams,
}: {
  params: Promise<{ slug: string }>;
  searchParams: Promise<{ preview_token?: string }>;
}) {
  const [{ slug }, sp] = await Promise.all([params, searchParams]);
  const pt = sp?.preview_token;
  const [site, marksRes] = await Promise.all([
    fetchPublicBootstrap(slug, pt),
    fetchPublicMarksDistribution(slug, undefined, pt),
  ]);
  if (!site) notFound();
  return <SchoolMarksDistributionView distributions={marksRes?.distributions || []} />;
}
