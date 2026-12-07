import type { Metadata } from "next";
import { notFound } from "next/navigation";
import { SchoolExamScheduleView } from "@/components/school-site/SchoolExtraPages";
import { generateSchoolSubpageMetadata } from "@/lib/school-metadata";
import { fetchPublicBootstrap, fetchPublicExams } from "@/lib/website-api";

export const dynamic = "force-dynamic";

export async function generateMetadata({ params }: { params: Promise<{ slug: string }> }): Promise<Metadata> {
  const { slug } = await params;
  return generateSchoolSubpageMetadata(slug, "Examination Schedule");
}

export default async function SchoolExamSchedulePage({
  params,
  searchParams,
}: {
  params: Promise<{ slug: string }>;
  searchParams: Promise<{ preview_token?: string }>;
}) {
  const [{ slug }, sp] = await Promise.all([params, searchParams]);
  const pt = sp?.preview_token;
  const [site, examRes] = await Promise.all([
    fetchPublicBootstrap(slug, pt),
    fetchPublicExams(slug, undefined, undefined, pt),
  ]);
  if (!site) notFound();
  return (
    <SchoolExamScheduleView
      site={site}
      schedules={examRes?.schedules || []}
      coreExams={examRes?.exams || []}
    />
  );
}
