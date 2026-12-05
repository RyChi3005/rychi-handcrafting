"use client";

import { useState, useTransition } from "react";
import { syncNow } from "@/app/actions";

export function SyncNowButton() {
  const [pending, start] = useTransition();
  const [message, setMessage] = useState<string | null>(null);
  return (
    <span className="inline-flex items-center gap-2">
      <button
        type="button"
        className="btn btn-secondary btn-sm"
        disabled={pending}
        onClick={() =>
          start(async () => {
            const r = await syncNow();
            setMessage(r.ok ? "Check requested; the worker picks it up shortly." : r.error);
          })
        }
      >
        {pending ? "Requesting…" : "Check Immich now"}
      </button>
      <span role="status" className="text-ink-2">
        {message}
      </span>
    </span>
  );
}
