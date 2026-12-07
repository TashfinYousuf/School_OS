import type { Metadata } from "next";
import { notFound } from "next/navigation";
import { SchoolFeeStructureView } from "@/components/school-site/SchoolExtraPages";
import { generateSchoolSubpageMetadata } from "@/lib/school-metadata";
import { fetchPublicBootstrap, fetchPublicFees } from "@/lib/website-api";

export const dynamic = "force-dynamic";

export async function generateMetadata({ params }: { params: Promise<{ slug: string }> }): Promise<Metadata> {
  const { slug } = await params;
  return generateSchoolSubpageMetadata(slug, "Fee Structure");
}

export default async function SchoolFeeStructurePage({
  params,
  searchParams,
}: {
  params: Promise<{ slug: string }>;
  searchParams: Promise<{ preview_token?: string }>;
}) {
  const [{ slug }, sp] = await Promise.all([params, searchParams]);
  const pt = sp?.preview_token;
  const [site, feeRes] = await Promise.all([
    fetchPublicBootstrap(slug, pt),
    fetchPublicFees(slug, pt),
  ]);
  if (!site) notFound();
  return <SchoolFeeStructureView site={site} fees={feeRes?.fees || []} />;
}
