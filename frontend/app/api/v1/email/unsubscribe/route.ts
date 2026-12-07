// frontend/app/api/v1/email/unsubscribe/route.ts
import { NextResponse, type NextRequest } from "next/server";
import { resolveApiUrl } from "@/lib/api-client";

async function forwardUnsubscribe(request: NextRequest, method: "GET" | "POST") {
  const token = request.nextUrl.searchParams.get("token") || "";
  if (!token.trim()) {
    return NextResponse.json({ detail: "Missing unsubscribe token." }, { status: 400 });
  }

  const targetUrl = resolveApiUrl(`/api/v1/email/unsubscribe?token=${encodeURIComponent(token.trim())}`);
  const upstream = await fetch(targetUrl, {
    method,
    headers: { Accept: "application/json" },
    cache: "no-store",
  });
  const body = await upstream.text();
  return new NextResponse(body, {
    status: upstream.status,
    headers: { "Content-Type": upstream.headers.get("Content-Type") || "application/json" },
  });
}

export async function GET(request: NextRequest) {
  return forwardUnsubscribe(request, "GET");
}

export async function POST(request: NextRequest) {
  return forwardUnsubscribe(request, "POST");
}

