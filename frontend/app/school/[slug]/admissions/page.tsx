import type { Metadata } from "next";
import { notFound } from "next/navigation";
import { SchoolAdmissionsView } from "@/components/school-site/SchoolSubpages";
import { generateSchoolSubpageMetadata } from "@/lib/school-metadata";
import { fetchPublicBootstrap } from "@/lib/website-api";

export const dynamic = "force-dynamic";

export async function generateMetadata({ params }: { params: Promise<{ slug: string }> }): Promise<Metadata> {
  const { slug } = await params;
  return generateSchoolSubpageMetadata(slug, (site, name) => {
    const session = site?.brand_identity?.academic_session || "";
    return {
      title: `Admissions ${session} | ${name}`.trim(),
      description:
        site?.admission_sections?.discount_waiver_notice_en ||
        `Admission inquiry and requirements for ${name}.`,
    };
  });
}

export default async function SchoolAdmissionsPage({
  params,
  searchParams,
}: {
  params: Promise<{ slug: string }>;
  searchParams: Promise<{ preview_token?: string }>;
}) {
  const [{ slug }, sp] = await Promise.all([params, searchParams]);
  const site = await fetchPublicBootstrap(slug, sp?.preview_token);
  if (!site) notFound();
  return <SchoolAdmissionsView site={site} />;
}
