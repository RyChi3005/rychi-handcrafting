"use client";

import { useEffect, useId, useRef, useState } from "react";
import type { ContactChannel } from "@/content/contact";
import { fmt } from "@/lib/format";
import { channelLink } from "@/lib/inquiry";
import { tailorEmail, useAssistEnabled, type AssistErrorCode } from "@/lib/use-assist";
import { GlintMark } from "./Glint";
import { Icon } from "./Icon";

export type MessageReviewLabels = {
  message: string;
  messageHelp: string;
  reset: string;
  edited: string;
  copy: string;
  copied: string;
  copyFailed: string;
  continueTo: string;
  continueToPrefilled: string;
  opened: string;
  noPrefill: string;
  notConfigured: string;
  lengthHint: string;
  emailDraft: string;
  sendTo: string;
  copyAddress: string;
  addressCopied: string;
  ai: {
    tailor: string;
    retailor: string;
    working: string;
    done: string;
    disclosure: string;
    undo: string;
    errors: Record<AssistErrorCode, string>;
  };
};

type Status = { kind: "idle" | "copied" | "failed" | "opened" | "ai"; text: string };

/**
 * Editable final message + honest handoff. The visitor reviews the generated
 * text, may edit it, copies it, and/or opens a configured channel. We only
 * ever report what actually happened (copied / app opening) — never "sent".
 */
export function MessageReview({
  generated,
  subject,
  channels,
  labels,
  rows = 9,
}: {
  generated: string;
  subject: string;
  channels: ContactChannel[];
  labels: MessageReviewLabels;
  rows?: number;
}) {
  const [override, setOverride] = useState<string | null>(null);
  const [status, setStatus] = useState<Status>({ kind: "idle", text: "" });
  const textareaRef = useRef<HTMLTextAreaElement>(null);
  const id = useId();
  const text = override ?? generated;
  const edited = override !== null && override !== generated;

  // Optional AI step: only shown when the server has a llama-swap connector.
  const aiEnabled = useAssistEnabled();
  const [aiWorking, setAiWorking] = useState(false);
  const [aiUsed, setAiUsed] = useState(false);
  const [beforeAi, setBeforeAi] = useState<string | null>(null);
  const abortRef = useRef<AbortController | null>(null);
  useEffect(() => () => abortRef.current?.abort(), []);

  async function tailor() {
    abortRef.current?.abort();
    const controller = new AbortController();
    abortRef.current = controller;
    const source = beforeAi ?? text; // re-tailor from the visitor's own text, not the AI's
    setAiWorking(true);
    setStatus({ kind: "ai", text: labels.ai.working });
    const locale = document.documentElement.lang === "vi" ? "vi" : "en";
    const result = await tailorEmail(source, locale, controller.signal);
    if (controller.signal.aborted) return;
    setAiWorking(false);
    if ("email" in result) {
      setBeforeAi(source);
      setOverride(result.email);
      setAiUsed(true);
      setStatus({ kind: "ai", text: labels.ai.done });
    } else {
      setStatus({ kind: "failed", text: labels.ai.errors[result.error] });
    }
  }

  function undoAi() {
    setOverride(beforeAi === generated ? null : beforeAi);
    setBeforeAi(null);
    setAiUsed(false);
    setStatus({ kind: "idle", text: "" });
  }

  async function copy() {
    try {
      if (!navigator.clipboard?.writeText) throw new Error("no clipboard");
      await navigator.clipboard.writeText(text);
      setStatus({ kind: "copied", text: labels.copied });
    } catch {
      // Fallback: select the text so the visitor can copy it themselves.
      const el = textareaRef.current;
      el?.focus();
      el?.select();
      let ok = false;
      try {
        ok = document.execCommand("copy");
      } catch {
        ok = false;
      }
      setStatus(ok ? { kind: "copied", text: labels.copied } : { kind: "failed", text: labels.copyFailed });
    }
  }

  const links = channels.map((channel) => ({ channel, link: channelLink(channel, text, subject) }));
  const leading = links.find((l) => l.link.prefilled) ?? null;

  function renderChannel({ channel, link }: (typeof links)[number], primary: boolean) {
    const external = /^https?:/.test(link.href);
    const label =
      channel.kind === "email" && link.prefilled
        ? labels.emailDraft
        : fmt(link.prefilled ? labels.continueToPrefilled : labels.continueTo, { channel: channel.label });
    return (
      <div key={channel.id}>
        <a
          href={link.href}
          target={external ? "_blank" : undefined}
          rel={external ? "noopener noreferrer" : undefined}
          className={`btn w-full ${primary ? "btn-primary btn-shine" : "btn-secondary"}`}
          onClick={() => setStatus({ kind: "opened", text: fmt(labels.opened, { channel: channel.label }) })}
        >
          <Icon name={channel.kind === "email" ? "mail" : "external"} size={18} />
          {label}
        </a>
        {!link.prefilled && (
          <p className="mt-2 text-sm text-ink-2">{fmt(labels.noPrefill, { channel: channel.label })}</p>
        )}
      </div>
    );
  }

  return (
    <div className="flex flex-col gap-5">
      <div>
        <div className="flex items-baseline justify-between gap-3">
          <label htmlFor={`${id}-msg`} className="font-semibold">
            {labels.message}
          </label>
          <span className="text-xs text-ink-2 tabular-nums" aria-hidden="true">
            {fmt(labels.lengthHint, { count: text.length })}
          </span>
        </div>
        <p id={`${id}-help`} className="mt-1 text-sm text-ink-2">
          {labels.messageHelp}
        </p>
        <textarea
          ref={textareaRef}
          id={`${id}-msg`}
          aria-describedby={`${id}-help`}
          className="field mt-2 font-[450]"
          rows={rows}
          value={text}
          aria-busy={aiWorking || undefined}
          readOnly={aiWorking}
          onChange={(e) => {
            setOverride(e.target.value);
            setBeforeAi(null); // manual edits win; undo would discard them
            if (status.kind !== "idle") setStatus({ kind: "idle", text: "" });
          }}
          spellCheck
        />
        {/* After an untouched AI rewrite, "Undo AI changes" is the way back instead. */}
        {edited && beforeAi === null && (
          <p className="mt-2 flex flex-wrap items-center gap-x-3 text-sm text-ink-2">
            <span>{labels.edited}</span>
            <button
              type="button"
              className="btn-quiet cursor-pointer"
              onClick={() => {
                setOverride(null);
                setBeforeAi(null);
                setAiUsed(false);
              }}
            >
              {labels.reset}
            </button>
          </p>
        )}
        {aiEnabled && (
          <div className="mt-3 flex flex-col gap-2">
            <div className="flex flex-wrap items-center gap-x-4 gap-y-2">
              <button
                type="button"
                onClick={tailor}
                disabled={aiWorking || !text.trim()}
                className="btn btn-secondary cursor-pointer disabled:cursor-progress disabled:opacity-70"
              >
                <GlintMark size={14} className={`text-[var(--silver)] ${aiWorking ? "motion-safe:animate-pulse" : ""}`} />
                {aiUsed ? labels.ai.retailor : labels.ai.tailor}
              </button>
              {beforeAi !== null && !aiWorking && (
                <button type="button" className="btn-quiet cursor-pointer text-sm" onClick={undoAi}>
                  {labels.ai.undo}
                </button>
              )}
            </div>
            {aiUsed && <p className="text-sm text-ink-2">{labels.ai.disclosure}</p>}
          </div>
        )}
      </div>

      {channels.length > 0 && (
        <div className="rounded-2xl border border-line bg-canvas/50 p-4">
          <p className="text-sm text-ink-2">{labels.sendTo}</p>
          <ul className="mt-1 flex flex-col gap-1">
            {channels.map((channel) => (
              <li key={channel.id} className="flex flex-wrap items-center justify-between gap-x-3">
                <span className="font-semibold [overflow-wrap:anywhere]">
                  {channel.display ?? channel.destination}
                  <span className="sr-only"> ({channel.label})</span>
                </span>
                <button
                  type="button"
                  className="btn-quiet cursor-pointer text-sm"
                  onClick={async () => {
                    try {
                      await navigator.clipboard.writeText(channel.destination);
                      setStatus({ kind: "copied", text: labels.addressCopied });
                    } catch {
                      setStatus({ kind: "failed", text: labels.copyFailed });
                    }
                  }}
                >
                  {labels.copyAddress}
                </button>
              </li>
            ))}
          </ul>
        </div>
      )}

      <div className="flex flex-col gap-3">
        {/* A channel that accepts the whole message is the most direct path, so it leads. */}
        {leading && renderChannel(leading, true)}
        <button
          type="button"
          onClick={copy}
          className={`btn w-full ${leading ? "btn-secondary" : "btn-primary btn-shine"}`}
        >
          <Icon name={status.kind === "copied" ? "check" : "copy"} size={18} />
          {labels.copy}
        </button>
        {links.filter((l) => l !== leading).map((l) => renderChannel(l, false))}
        {channels.length === 0 && (
          <p className="rounded-2xl border border-line bg-canvas/60 p-4 text-sm text-ink-2">
            {labels.notConfigured}
          </p>
        )}
      </div>

      <p
        role="status"
        aria-live="polite"
        className={`min-h-6 text-sm ${status.kind === "failed" ? "text-danger" : "text-emphasis"}`}
      >
        {status.text}
      </p>
    </div>
  );
}
