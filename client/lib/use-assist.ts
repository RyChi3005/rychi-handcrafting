"use client";

import { useEffect, useState } from "react";

let statusPromise: Promise<boolean> | null = null;

/** Whether the server has a llama-swap connector configured (fetched once per page load). */
export function useAssistEnabled() {
  const [enabled, setEnabled] = useState(false);
  useEffect(() => {
    statusPromise ??= fetch("/api/assist", { cache: "no-store" })
      .then((r) => (r.ok ? r.json() : { enabled: false }))
      .then((b: { enabled?: boolean }) => b.enabled === true)
      .catch(() => false);
    let live = true;
    statusPromise.then((v) => live && setEnabled(v));
    return () => {
      live = false;
    };
  }, []);
  return enabled;
}

export type AssistErrorCode = "unavailable" | "timeout" | "lost_details" | "rate_limited" | "invalid_input";

export async function tailorEmail(
  message: string,
  locale: string,
  signal?: AbortSignal,
): Promise<{ email: string } | { error: AssistErrorCode }> {
  try {
    const res = await fetch("/api/assist", {
      method: "POST",
      headers: { "content-type": "application/json" },
      body: JSON.stringify({ message, locale }),
      signal,
    });
    const body = (await res.json().catch(() => ({}))) as { email?: string; error?: string };
    if (res.ok && typeof body.email === "string") return { email: body.email };
    const known: AssistErrorCode[] = ["timeout", "lost_details", "rate_limited", "invalid_input"];
    return { error: known.includes(body.error as AssistErrorCode) ? (body.error as AssistErrorCode) : "unavailable" };
  } catch {
    return { error: "unavailable" };
  }
}
