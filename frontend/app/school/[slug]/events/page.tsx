import type { Metadata } from "next";
import { notFound } from "next/navigation";
import { SchoolEventsView } from "@/components/school-site/SchoolExtraPages";
import { generateSchoolSubpageMetadata } from "@/lib/school-metadata";
import { fetchPublicBootstrap, fetchPublicEvents } from "@/lib/website-api";

export const dynamic = "force-dynamic";

export async function generateMetadata({ params }: { params: Promise<{ slug: string }> }): Promise<Metadata> {
  const { slug } = await params;
  return generateSchoolSubpageMetadata(slug, "School Events");
}

export default async function SchoolEventsPage({
  params,
  searchParams,
}: {
  params: Promise<{ slug: string }>;
  searchParams: Promise<{ preview_token?: string }>;
}) {
  const [{ slug }, sp] = await Promise.all([params, searchParams]);
  const pt = sp?.preview_token;
  const [site, evRes] = await Promise.all([
    fetchPublicBootstrap(slug, pt),
    fetchPublicEvents(slug, undefined, pt),
  ]);
  if (!site) notFound();
  return <SchoolEventsView site={site} events={evRes?.events || []} />;
}
