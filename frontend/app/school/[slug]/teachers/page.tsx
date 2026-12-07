import type { Metadata } from "next";
import { notFound } from "next/navigation";
import { SchoolTeachersView } from "@/components/school-site/SchoolSubpages";
import { generateSchoolSubpageMetadata } from "@/lib/school-metadata";
import { fetchPublicBootstrap, fetchPublicTeachers } from "@/lib/website-api";

export const dynamic = "force-dynamic";

export async function generateMetadata({ params }: { params: Promise<{ slug: string }> }): Promise<Metadata> {
  const { slug } = await params;
  return generateSchoolSubpageMetadata(slug, "Teacher Directory");
}

export default async function SchoolTeachersPage({
  params,
  searchParams,
}: {
  params: Promise<{ slug: string }>;
  searchParams: Promise<{ preview_token?: string }>;
}) {
  const [{ slug }, sp] = await Promise.all([params, searchParams]);
  const pt = sp?.preview_token;
  const [site, teacherRes] = await Promise.all([
    fetchPublicBootstrap(slug, pt),
    fetchPublicTeachers(slug, pt),
  ]);
  if (!site) notFound();
  return <SchoolTeachersView teachers={teacherRes?.teachers || []} />;
}
