import type { Metadata } from "next";
import { notFound } from "next/navigation";
import { SchoolAboutView } from "@/components/school-site/SchoolSubpages";
import { generateSchoolSubpageMetadata } from "@/lib/school-metadata";
import { fetchPublicBootstrap } from "@/lib/website-api";

export const dynamic = "force-dynamic";

export async function generateMetadata({ params }: { params: Promise<{ slug: string }> }): Promise<Metadata> {
  const { slug } = await params;
  return generateSchoolSubpageMetadata(slug, "About");
}

export default async function SchoolAboutPage({
  params,
  searchParams,
}: {
  params: Promise<{ slug: string }>;
  searchParams: Promise<{ preview_token?: string }>;
}) {
  const [{ slug }, sp] = await Promise.all([params, searchParams]);
  const site = await fetchPublicBootstrap(slug, sp?.preview_token);
  if (!site) notFound();
  return <SchoolAboutView site={site} />;
}
