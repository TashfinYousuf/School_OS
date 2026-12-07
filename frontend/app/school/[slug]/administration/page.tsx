import type { Metadata } from "next";
import { notFound } from "next/navigation";
import { SchoolAdministrationView } from "@/components/school-site/SchoolExtraPages";
import { generateSchoolSubpageMetadata } from "@/lib/school-metadata";
import { fetchPublicBootstrap, fetchPublicLeadership } from "@/lib/website-api";

export const dynamic = "force-dynamic";

export async function generateMetadata({ params }: { params: Promise<{ slug: string }> }): Promise<Metadata> {
  const { slug } = await params;
  return generateSchoolSubpageMetadata(slug, "Administration & Leadership");
}

export default async function SchoolAdministrationPage({
  params,
  searchParams,
}: {
  params: Promise<{ slug: string }>;
  searchParams: Promise<{ preview_token?: string }>;
}) {
  const [{ slug }, sp] = await Promise.all([params, searchParams]);
  const pt = sp?.preview_token;
  const [site, leadRes] = await Promise.all([
    fetchPublicBootstrap(slug, pt),
    fetchPublicLeadership(slug, undefined, pt),
  ]);
  if (!site) notFound();
  return <SchoolAdministrationView site={site} members={leadRes?.members || []} />;
}
