// frontend/components/settings/DomainManagementPanel.tsx
"use client";

import React, { useCallback, useEffect, useState } from "react";
import {
  Globe,
  Plus,
  CheckCircle2,
  Clock,
  ShieldCheck,
  AlertCircle,
  Copy,
  Check,
  RefreshCw,
  Star,
  Trash2,
  Loader2,
  Lock,
} from "lucide-react";
import { fetchWithTenant } from "@/lib/api-client";

interface DnsInstructionRecord {
  purpose: string;
  record_type: string;
  name: string;
  value: string;
  ttl: number;
}

interface TenantDomainRecord {
  id: string;
  tenant_id: string;
  domain: string;
  subdomain_slug?: string | null;
  domain_type: "platform_subdomain" | "custom_domain";
  is_primary: boolean;
  verification_method: string;
  verification_status: string;
  verification_token?: string | null;
  verification_expires_at?: string | null;
  verified_at?: string | null;
  ssl_status: string;
  status: string;
  last_checked_at?: string | null;
  last_error?: string | null;
  dns_instructions?: {
    type: string;
    cname_target?: string;
    txt_host?: string;
    txt_value?: string;
    summary?: string;
    records?: DnsInstructionRecord[];
  };
}

export default function DomainManagementPanel({ language = "EN" }: { language?: "EN" | "BN" }) {
  const [domains, setDomains] = useState<TenantDomainRecord[]>([]);
  const [cnameTarget, setCnameTarget] = useState("cname.educationosbd.com");
  const [platformBaseDomain, setPlatformBaseDomain] = useState("educationosbd.com");
  const [loading, setLoading] = useState(true);
  const [busyId, setBusyId] = useState<string | null>(null);

  const [subdomainSlug, setSubdomainSlug] = useState("");
  const [customDomain, setCustomDomain] = useState("");
  const [feedback, setFeedback] = useState<{ type: "ok" | "err"; text: string } | null>(null);
  const [copiedKey, setCopiedKey] = useState<string | null>(null);

  const loadDomains = useCallback(async () => {
    setLoading(true);
    try {
      const res = await fetchWithTenant("/api/v1/domains");
      if (res.ok) {
        const data = await res.json();
        const list: TenantDomainRecord[] = Array.isArray(data?.domains) ? data.domains : [];
        setDomains(list);
        if (data?.cname_target) setCnameTarget(data.cname_target);
        if (data?.platform_base_domain) setPlatformBaseDomain(data.platform_base_domain);
        const sub = list.find((d) => d.domain_type === "platform_subdomain");
        if (sub?.subdomain_slug) setSubdomainSlug(sub.subdomain_slug);
      }
    } catch {
      setFeedback({ type: "err", text: "Unable to load institutional domains right now." });
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    let active = true;
    fetchWithTenant("/api/v1/domains")
      .then(async (res) => {
        if (!active) return;
        if (res.ok) {
          const data = await res.json();
          if (!active) return;
          const list: TenantDomainRecord[] = Array.isArray(data?.domains) ? data.domains : [];
          setDomains(list);
          if (data?.cname_target) setCnameTarget(data.cname_target);
          if (data?.platform_base_domain) setPlatformBaseDomain(data.platform_base_domain);
          const sub = list.find((d) => d.domain_type === "platform_subdomain");
          if (sub?.subdomain_slug) setSubdomainSlug(sub.subdomain_slug);
        }
      })
      .catch(() => {
        if (active) setFeedback({ type: "err", text: "Unable to load institutional domains right now." });
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, []);

  async function extractError(res: Response, fallback: string): Promise<string> {
    const body = await res.json().catch(() => null);
    if (typeof body?.detail === "string") return body.detail;
    if (Array.isArray(body?.detail)) {
      return body.detail.map((d: { msg?: string }) => d?.msg || "Validation error").join(" • ");
    }
    return fallback;
  }

  async function handleSaveSubdomain(e: React.FormEvent) {
    e.preventDefault();
    setFeedback(null);
    setBusyId("subdomain");
    try {
      const res = await fetchWithTenant("/api/v1/domains/subdomain", {
        method: "POST",
        body: JSON.stringify({ slug: subdomainSlug.trim().toLowerCase() }),
      });
      if (!res.ok) {
        setFeedback({ type: "err", text: await extractError(res, "Failed to save subdomain.") });
      } else {
        const data = await res.json();
        setFeedback({ type: "ok", text: data.message || "Platform subdomain saved." });
        await loadDomains();
      }
    } catch {
      setFeedback({ type: "err", text: "Network error while saving subdomain." });
    } finally {
      setBusyId(null);
    }
  }

  async function handleAddCustomDomain(e: React.FormEvent) {
    e.preventDefault();
    setFeedback(null);
    setBusyId("add-custom");
    try {
      const res = await fetchWithTenant("/api/v1/domains/custom", {
        method: "POST",
        body: JSON.stringify({ domain: customDomain.trim().toLowerCase(), verification_method: "DNS_TXT" }),
      });
      if (!res.ok) {
        setFeedback({ type: "err", text: await extractError(res, "Could not register custom domain.") });
      } else {
        const data = await res.json();
        setCustomDomain("");
        setFeedback({ type: "ok", text: data.message || "Custom domain added." });
        await loadDomains();
      }
    } catch {
      setFeedback({ type: "err", text: "Network error while registering custom domain." });
    } finally {
      setBusyId(null);
    }
  }

  async function runDomainAction(id: string, action: "verify" | "check-ssl" | "primary" | "delete") {
    setFeedback(null);
    setBusyId(`${action}:${id}`);
    try {
      const res =
        action === "delete"
          ? await fetchWithTenant(`/api/v1/domains/${id}`, { method: "DELETE" })
          : await fetchWithTenant(`/api/v1/domains/${id}/${action}`, { method: "POST" });

      if (!res.ok) {
        setFeedback({ type: "err", text: await extractError(res, `Failed to ${action} domain.`) });
      } else {
        const data = await res.json().catch(() => ({}));
        if (action === "verify") {
          setFeedback({
            type: data.verified ? "ok" : "err",
            text: data.verified
              ? data.routing_ready
                ? "DNS ownership verified and domain routing is active."
                : "DNS ownership verified! Point your CNAME/A record to activate live traffic."
              : data?.domain?.last_error || "DNS TXT verification record not detected yet.",
          });
        } else if (action === "check-ssl") {
          setFeedback({
            type: data.ssl_status === "active" ? "ok" : "err",
            text:
              data.ssl_status === "active"
                ? "HTTPS / TLS certificate verified as active."
                : data?.domain?.last_error || `Current SSL status: ${data.ssl_status || "pending"}.`,
          });
        } else {
          setFeedback({ type: "ok", text: data.message || "Domain updated." });
        }
        await loadDomains();
      }
    } catch {
      setFeedback({ type: "err", text: "Network error during domain operation." });
    } finally {
      setBusyId(null);
    }
  }

  function copyValue(key: string, value: string) {
    if (typeof navigator !== "undefined" && navigator.clipboard) {
      navigator.clipboard.writeText(value).catch(() => {});
      setCopiedKey(key);
      setTimeout(() => setCopiedKey(null), 1800);
    }
  }

  return (
    <div className="space-y-6 text-xs">
      {feedback && (
        <div
          className={`p-3.5 rounded-2xl border flex items-center gap-2 font-medium ${
            feedback.type === "ok"
              ? "bg-emerald-50 dark:bg-emerald-500/10 border-emerald-200 dark:border-emerald-500/20 text-emerald-700 dark:text-emerald-300"
              : "bg-red-50 dark:bg-red-500/10 border-red-200 dark:border-red-500/20 text-red-700 dark:text-red-300"
          }`}
        >
          {feedback.type === "ok" ? <CheckCircle2 size={16} /> : <AlertCircle size={16} />}
          <span>{feedback.text}</span>
        </div>
      )}

      {/* Card 1: Platform Subdomain */}
      <form
        onSubmit={handleSaveSubdomain}
        className="bg-white dark:bg-[#0f0f11] border border-gray-200 dark:border-white/10 rounded-3xl p-6 shadow-sm space-y-4"
      >
        <div className="flex items-start justify-between gap-4">
          <div>
            <h3 className="text-sm font-bold text-gray-900 dark:text-white flex items-center gap-2">
              <Globe size={16} className="text-blue-600" />
              <span>
                {language === "EN"
                  ? "EducationOS Platform Subdomain"
                  : "এডুকেশন ওএস প্ল্যাটফর্ম সাবডোমেইন"}
              </span>
            </h3>
            <p className="text-gray-500 mt-1">
              Instant managed HTTPS address under <span className="font-mono">*.{platformBaseDomain}</span> for your school portal and sign-in page.
            </p>
          </div>
        </div>

        <div className="flex flex-col sm:flex-row gap-2.5">
          <div className="flex-1 flex items-center rounded-xl border border-gray-200 dark:border-white/10 bg-gray-50 dark:bg-black/40 overflow-hidden focus-within:border-blue-500">
            <input
              type="text"
              required
              minLength={3}
              maxLength={48}
              value={subdomainSlug}
              onChange={(e) => setSubdomainSlug(e.target.value.toLowerCase().replace(/[^a-z0-9-]/g, ""))}
              placeholder="kids-shine"
              className="flex-1 px-3.5 py-2.5 bg-transparent outline-none font-mono text-gray-900 dark:text-white"
            />
            <span className="px-3 py-2.5 bg-gray-100 dark:bg-white/5 border-l border-gray-200 dark:border-white/10 font-mono text-gray-500">
              .{platformBaseDomain}
            </span>
          </div>
          <button
            type="submit"
            disabled={busyId === "subdomain" || !subdomainSlug.trim()}
            className="px-5 py-2.5 bg-blue-600 hover:bg-blue-700 text-white rounded-xl font-semibold inline-flex items-center justify-center gap-2 transition-colors disabled:opacity-50"
          >
            {busyId === "subdomain" && <Loader2 size={14} className="animate-spin" />}
            <span>{language === "EN" ? "Save Subdomain" : "সাবডোমেইন সংরক্ষণ"}</span>
          </button>
        </div>
      </form>

      {/* Card 2: Add Custom School Domain */}
      <form
        onSubmit={handleAddCustomDomain}
        className="bg-white dark:bg-[#0f0f11] border border-gray-200 dark:border-white/10 rounded-3xl p-6 shadow-sm space-y-4"
      >
        <div>
          <h3 className="text-sm font-bold text-gray-900 dark:text-white flex items-center gap-2">
            <ShieldCheck size={16} className="text-emerald-600" />
            <span>
              {language === "EN"
                ? "Connect Custom School Domain"
                : "স্কুলের নিজস্ব কাস্টম ডোমেইন সংযুক্ত করুন"}
            </span>
          </h3>
          <p className="text-gray-500 mt-1">
            Add your own domain (e.g. <span className="font-mono">kidsshinebd.com</span> or{" "}
            <span className="font-mono">www.kidsshinebd.com</span>). DNS ownership verification is required before activation.
          </p>
        </div>

        <div className="flex flex-col sm:flex-row gap-2.5">
          <input
            type="text"
            required
            value={customDomain}
            onChange={(e) => setCustomDomain(e.target.value)}
            placeholder="kidsshinebd.com"
            className="flex-1 px-3.5 py-2.5 rounded-xl border border-gray-200 dark:border-white/10 bg-gray-50 dark:bg-black/40 outline-none focus:border-blue-500 font-mono text-gray-900 dark:text-white"
          />
          <button
            type="submit"
            disabled={busyId === "add-custom" || !customDomain.trim()}
            className="px-5 py-2.5 bg-emerald-600 hover:bg-emerald-700 text-white rounded-xl font-semibold inline-flex items-center justify-center gap-2 transition-colors disabled:opacity-50"
          >
            {busyId === "add-custom" ? <Loader2 size={14} className="animate-spin" /> : <Plus size={14} />}
            <span>{language === "EN" ? "Add Custom Domain" : "ডোমেইন যোগ করুন"}</span>
          </button>
        </div>
      </form>

      {/* Card 3: Configured Domains & DNS Verification */}
      <div className="bg-white dark:bg-[#0f0f11] border border-gray-200 dark:border-white/10 rounded-3xl p-6 shadow-sm space-y-4">
        <div className="flex items-center justify-between">
          <h3 className="text-sm font-bold text-gray-900 dark:text-white">
            {language === "EN" ? "Registered Institutional Domains" : "নিবন্ধিত ডোমেইন তালিকা"}
          </h3>
          <button
            type="button"
            onClick={() => void loadDomains()}
            disabled={loading}
            className="px-3 py-1.5 rounded-xl border border-gray-200 dark:border-white/10 hover:bg-gray-50 dark:hover:bg-white/5 inline-flex items-center gap-1.5 font-semibold"
          >
            <RefreshCw size={13} className={loading ? "animate-spin" : ""} />
            <span>Refresh</span>
          </button>
        </div>

        {loading && domains.length === 0 ? (
          <div className="py-8 flex items-center justify-center text-gray-500 gap-2">
            <Loader2 size={16} className="animate-spin" />
            <span>Loading domain configuration...</span>
          </div>
        ) : domains.length === 0 ? (
          <div className="p-6 rounded-2xl bg-gray-50 dark:bg-white/5 border border-dashed border-gray-200 dark:border-white/10 text-center text-gray-500">
            No custom domains or platform subdomains configured yet. Claim your{" "}
            <span className="font-mono">*.{platformBaseDomain}</span> subdomain above to launch your school portal.
          </div>
        ) : (
          <div className="space-y-4">
            {domains.map((dom) => {
              const isVerified = dom.verification_status === "verified";
              const isActive = dom.status === "active";
              const isSslActive = dom.ssl_status === "active";
              return (
                <div
                  key={dom.id}
                  className="p-4 sm:p-5 rounded-2xl border border-gray-200 dark:border-white/10 bg-gray-50/70 dark:bg-black/30 space-y-4"
                >
                  <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
                    <div className="space-y-1">
                      <div className="flex flex-wrap items-center gap-2">
                        <span className="font-mono font-bold text-sm text-gray-900 dark:text-white">
                          {dom.domain}
                        </span>
                        {dom.is_primary && (
                          <span className="px-2 py-0.5 rounded-full bg-blue-100 dark:bg-blue-500/20 text-blue-700 dark:text-blue-300 text-[10px] font-bold inline-flex items-center gap-1">
                            <Star size={10} /> Primary Canonical
                          </span>
                        )}
                        <span
                          className={`px-2 py-0.5 rounded-full text-[10px] font-bold ${
                            isActive
                              ? "bg-emerald-100 dark:bg-emerald-500/20 text-emerald-700 dark:text-emerald-300"
                              : isVerified
                              ? "bg-amber-100 dark:bg-amber-500/20 text-amber-700 dark:text-amber-300"
                              : "bg-gray-200 dark:bg-white/10 text-gray-700 dark:text-gray-300"
                          }`}
                        >
                          {dom.status.toUpperCase()}
                        </span>
                        <span
                          className={`px-2 py-0.5 rounded-full text-[10px] font-semibold inline-flex items-center gap-1 ${
                            isSslActive
                              ? "bg-emerald-100 dark:bg-emerald-500/20 text-emerald-700 dark:text-emerald-300"
                              : "bg-amber-100 dark:bg-amber-500/20 text-amber-700 dark:text-amber-300"
                          }`}
                        >
                          <Lock size={10} /> SSL: {dom.ssl_status.toUpperCase()}
                        </span>
                      </div>
                      <p className="text-[11px] text-gray-500">
                        Type:{" "}
                        {dom.domain_type === "platform_subdomain"
                          ? "Managed Platform Subdomain"
                          : `Custom Domain (${dom.verification_method})`}
                        {dom.is_primary && " • Other verified domains redirect here automatically."}
                      </p>
                    </div>

                    <div className="flex flex-wrap items-center gap-2">
                      {dom.domain_type === "custom_domain" && (
                        <>
                          <button
                            type="button"
                            onClick={() => void runDomainAction(dom.id, "verify")}
                            disabled={busyId !== null}
                            className="px-3 py-1.5 rounded-xl bg-blue-600 hover:bg-blue-700 text-white font-semibold inline-flex items-center gap-1.5 disabled:opacity-50"
                          >
                            {busyId === `verify:${dom.id}` ? (
                              <Loader2 size={12} className="animate-spin" />
                            ) : (
                              <RefreshCw size={12} />
                            )}
                            <span>Verify DNS</span>
                          </button>

                          {isVerified && (
                            <button
                              type="button"
                              onClick={() => void runDomainAction(dom.id, "check-ssl")}
                              disabled={busyId !== null}
                              className="px-3 py-1.5 rounded-xl border border-gray-200 dark:border-white/10 hover:bg-white dark:hover:bg-white/5 font-semibold inline-flex items-center gap-1.5 disabled:opacity-50"
                            >
                              {busyId === `check-ssl:${dom.id}` ? (
                                <Loader2 size={12} className="animate-spin" />
                              ) : (
                                <Lock size={12} />
                              )}
                              <span>Check SSL</span>
                            </button>
                          )}
                        </>
                      )}

                      {isActive && !dom.is_primary && (
                        <button
                          type="button"
                          onClick={() => void runDomainAction(dom.id, "primary")}
                          disabled={busyId !== null}
                          className="px-3 py-1.5 rounded-xl border border-blue-200 dark:border-blue-500/30 text-blue-600 dark:text-blue-400 hover:bg-blue-50 dark:hover:bg-blue-500/10 font-semibold inline-flex items-center gap-1.5 disabled:opacity-50"
                        >
                          <Star size={12} />
                          <span>Set Primary</span>
                        </button>
                      )}

                      {dom.domain_type === "custom_domain" && (
                        <button
                          type="button"
                          onClick={() => void runDomainAction(dom.id, "delete")}
                          disabled={busyId !== null}
                          className="px-2.5 py-1.5 rounded-xl border border-red-200 dark:border-red-500/20 text-red-600 dark:text-red-400 hover:bg-red-50 dark:hover:bg-red-500/10 inline-flex items-center gap-1 disabled:opacity-50"
                          title="Remove custom domain"
                        >
                          <Trash2 size={12} />
                        </button>
                      )}
                    </div>
                  </div>

                  {dom.last_error && (
                    <div className="p-2.5 rounded-xl bg-amber-50 dark:bg-amber-500/10 border border-amber-200 dark:border-amber-500/20 text-amber-800 dark:text-amber-200 text-[11px] flex items-center gap-2">
                      <Clock size={13} className="shrink-0" />
                      <span>{dom.last_error}</span>
                    </div>
                  )}

                  {dom.domain_type === "custom_domain" &&
                    dom.dns_instructions?.records &&
                    dom.dns_instructions.records.length > 0 && (
                      <div className="space-y-2 pt-2 border-t border-gray-200 dark:border-white/10">
                        <p className="text-[11px] font-semibold text-gray-700 dark:text-gray-300">
                          Required DNS Records at Your Registrar (CNAME target: {cnameTarget})
                        </p>
                        <div className="overflow-x-auto">
                          <table className="w-full text-left text-[11px] border-collapse">
                            <thead>
                              <tr className="text-gray-500 border-b border-gray-200 dark:border-white/10">
                                <th className="py-1.5 pr-3">Type</th>
                                <th className="py-1.5 pr-3">Host / Name</th>
                                <th className="py-1.5 pr-3">Value / Target</th>
                                <th className="py-1.5 text-right">Copy</th>
                              </tr>
                            </thead>
                            <tbody>
                              {dom.dns_instructions.records.map((rec, idx) => {
                                const cKey = `${dom.id}:${idx}`;
                                const isTxt = rec.record_type === "TXT";
                                const maskedVal = isTxt
                                  ? `${rec.value.slice(0, 12)}••••••••••••`
                                  : rec.value;
                                return (
                                  <tr
                                    key={cKey}
                                    className="border-b border-gray-100 dark:border-white/5 last:border-b-0"
                                  >
                                    <td className="py-2 pr-3 font-mono font-bold">{rec.record_type}</td>
                                    <td className="py-2 pr-3 font-mono text-gray-700 dark:text-gray-300">
                                      {rec.name}
                                    </td>
                                    <td className="py-2 pr-3 font-mono break-all text-gray-900 dark:text-white">
                                      {maskedVal}
                                    </td>
                                    <td className="py-2 text-right">
                                      <button
                                        type="button"
                                        onClick={() => copyValue(cKey, rec.value)}
                                        className="px-2 py-1 rounded-lg border border-gray-200 dark:border-white/10 hover:bg-white dark:hover:bg-white/5 inline-flex items-center gap-1"
                                      >
                                        {copiedKey === cKey ? (
                                          <Check size={11} className="text-emerald-600" />
                                        ) : (
                                          <Copy size={11} />
                                        )}
                                        <span>{copiedKey === cKey ? "Copied" : "Copy"}</span>
                                      </button>
                                    </td>
                                  </tr>
                                );
                              })}
                            </tbody>
                          </table>
                        </div>
                      </div>
                    )}
                </div>
              );
            })}
          </div>
        )}
      </div>
    </div>
  );
}
