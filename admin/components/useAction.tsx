"use client";

import { useState, useTransition } from "react";
import type { ActionResult } from "@/lib/types";

/** Run a Server Action in a transition and keep a short success/error message for a status line. */
export function useAction() {
  const [pending, start] = useTransition();
  const [message, setMessage] = useState<{ ok: boolean; text: string } | null>(null);
  const run = (success: string, fn: () => Promise<ActionResult>, after?: () => void) =>
    start(async () => {
      const r = await fn();
      setMessage(r.ok ? { ok: true, text: success } : { ok: false, text: r.error });
      if (r.ok) after?.();
    });
  return { pending, message, run };
}

export function ActionStatus({ pending, message }: Pick<ReturnType<typeof useAction>, "pending" | "message">) {
  return (
    <span role="status" className={`text-sm ${message?.ok === false ? "text-danger" : "text-ink-2"}`}>
      {pending ? "Working…" : message?.text}
    </span>
  );
}
