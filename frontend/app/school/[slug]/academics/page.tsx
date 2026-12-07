import type { Metadata } from "next";
import { notFound } from "next/navigation";
import { SchoolAcademicsView } from "@/components/school-site/SchoolSubpages";
import { generateSchoolSubpageMetadata } from "@/lib/school-metadata";
import { fetchPublicAcademics, fetchPublicBootstrap } from "@/lib/website-api";

export const dynamic = "force-dynamic";

export async function generateMetadata({ params }: { params: Promise<{ slug: string }> }): Promise<Metadata> {
  const { slug } = await params;
  return generateSchoolSubpageMetadata(slug, "Academics & Routines");
}

export default async function SchoolAcademicsPage({
  params,
  searchParams,
}: {
  params: Promise<{ slug: string }>;
  searchParams: Promise<{ preview_token?: string }>;
}) {
  const [{ slug }, sp] = await Promise.all([params, searchParams]);
  const pt = sp?.preview_token;
  const [site, academicsData] = await Promise.all([
    fetchPublicBootstrap(slug, pt),
    fetchPublicAcademics(slug, pt),
  ]);
  if (!site) notFound();
  return <SchoolAcademicsView site={site} academicsData={academicsData} />;
}
