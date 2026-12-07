"use client";

import React from "react";
import { AlertTriangle, RefreshCw } from "lucide-react";

export default function SchoolSiteError({
  reset,
}: {
  error: Error & { digest?: string };
  reset: () => void;
}) {
  return (
    <div className="min-h-[60vh] flex items-center justify-center px-4 py-16 bg-[#FAF9F5] text-[#173B67]">
      <div className="max-w-md w-full rounded-2xl bg-white border border-[#173B67]/15 p-8 text-center space-y-4 shadow-sm">
        <div className="w-12 h-12 rounded-full bg-[#B83A3A]/10 text-[#B83A3A] flex items-center justify-center mx-auto">
          <AlertTriangle size={24} />
        </div>
        <h1 className="text-xl font-bold">Website Service Temporarily Unavailable</h1>
        <p className="text-sm text-[#173B67]/75 leading-relaxed">
          We could not load live institutional information right now. Please try again in a few moments.
        </p>
        <button
          type="button"
          onClick={() => reset()}
          className="inline-flex items-center gap-2 px-5 py-2.5 rounded-xl bg-[#173B67] text-white text-xs font-bold hover:bg-[#285C91] transition-colors"
        >
          <RefreshCw size={14} />
          <span>Retry</span>
        </button>
      </div>
    </div>
  );
}
