"use client";

import Image from "next/image";
import { useId, useRef, useState, useSyncExternalStore, type ReactNode } from "react";
import type { ContactChannel } from "@/content/contact";
import type { MotifId } from "@/content/customize";
import { fmt } from "@/lib/format";
import { buildCustomRequest, type CustomRequestLabels } from "@/lib/inquiry";
import { GlintMark } from "./Glint";
import { Icon } from "./Icon";
import { MessageReview, type MessageReviewLabels } from "./MessageReview";
import { MotifIcon } from "./MotifIcon";

type Option = { id: string; label: string };
type ColorOpt = Option & { swatch: string };
type MotifOpt = { id: MotifId; label: string };
/** A library charm the request can start from; `slug` is its ref ("12-mint-bear"), matched against ?from=. */
export type InspirationOpt = { slug: string; name: string; image: string | null; path: string };

export type CustomLabels = typeof import("@/i18n/dictionaries/en").default.custom & {
  review: MessageReviewLabels;
  template: CustomRequestLabels;
  currencyLabel: string;
};

type Draft = {
  use: string | null;
  colors: string[];
  motifs: MotifId[];
  quantity: string;
  budget: string;
  personal: string;
  notes: string;
};

type Field = "use" | "style" | "quantity" | "budget" | "personal" | "notes";
type Errors = Partial<Record<Field, string>>;

const LIMITS = { budget: 100, personal: 300, notes: 1000 };

const emptyDraft: Draft = {
  use: null,
  colors: [],
  motifs: [],
  quantity: "1",
  budget: "",
  personal: "",
  notes: "",
};

/** Read ?from=<slug> without useSearchParams (keeps the page prerendered). */
const noopSubscribe = () => () => {};
const readFromParam = () => new URLSearchParams(window.location.search).get("from");

export function CustomizeFlow({
  uses,
  colors,
  motifs,
  inspirations,
  channels,
  siteUrl,
  labels,
}: {
  uses: Option[];
  colors: ColorOpt[];
  motifs: MotifOpt[];
  inspirations: InspirationOpt[];
  channels: ContactChannel[];
  siteUrl: string | null;
  labels: CustomLabels;
}) {
  const [step, setStep] = useState(0);
  const [draft, setDraft] = useState<Draft>(emptyDraft);
  const [errors, setErrors] = useState<Errors>({});
  const [showSummary, setShowSummary] = useState(false);
  // undefined = follow ?from=, null = removed by the visitor, string = chosen slug
  const [inspirationChoice, setInspirationChoice] = useState<string | null | undefined>(undefined);
  const fromParam = useSyncExternalStore(noopSubscribe, readFromParam, () => null);
  const origin = useSyncExternalStore(noopSubscribe, () => siteUrl ?? window.location.origin, () => siteUrl);

  const headingRef = useRef<HTMLHeadingElement>(null);
  const summaryRef = useRef<HTMLDivElement>(null);
  const id = useId();

  const inspirationSlug = inspirationChoice === undefined ? fromParam : inspirationChoice;
  const inspiration = inspirations.find((p) => p.slug === inspirationSlug) ?? null;

  const set = <K extends keyof Draft>(key: K, value: Draft[K]) => {
    setDraft((d) => ({ ...d, [key]: value }));
    // Clear an error as soon as the visitor changes that field.
    const field: Field = key === "colors" || key === "motifs" ? "style" : (key as Field);
    if (errors[field]) setErrors((e) => ({ ...e, [field]: undefined }));
  };

  const toggle = <T extends string>(list: T[], value: T) =>
    list.includes(value) ? list.filter((v) => v !== value) : [...list, value];

  function validate(s: number): Errors {
    const e: Errors = {};
    if (s === 0) {
      if (!draft.use) e.use = labels.useError;
      if (!draft.colors.length && !draft.motifs.length && !inspiration) e.style = labels.styleError;
    }
    if (s === 1) {
      const q = Number(draft.quantity);
      if (!/^\d+$/.test(draft.quantity.trim()) || q < 1 || q > 50) e.quantity = labels.quantityError;
      for (const f of ["budget", "personal", "notes"] as const) {
        if (draft[f].length > LIMITS[f]) e[f] = fmt(labels.tooLong, { max: LIMITS[f], count: draft[f].length });
      }
    }
    return e;
  }

  function goTo(next: number) {
    setStep(next);
    setShowSummary(false);
    requestAnimationFrame(() => {
      headingRef.current?.focus();
      headingRef.current?.scrollIntoView({ block: "start", behavior: "smooth" });
    });
  }

  function advance() {
    const e = validate(step);
    setErrors(e);
    if (Object.values(e).some(Boolean)) {
      setShowSummary(true);
      requestAnimationFrame(() => summaryRef.current?.focus());
      return;
    }
    goTo(step + 1);
  }

  function startOver() {
    if (!window.confirm(labels.startOverConfirm)) return;
    setDraft(emptyDraft);
    setErrors({});
    setInspirationChoice(null);
    goTo(0);
  }

  const labelFor = (list: Option[], value: string) => list.find((o) => o.id === value)?.label ?? value;
  const colorNames = draft.colors.map((c) => labelFor(colors, c));
  const motifNames = draft.motifs.map((m) => labelFor(motifs, m));
  const useName = draft.use ? labelFor(uses, draft.use) : undefined;

  const message = buildCustomRequest(labels.template, {
    type: useName,
    colors: colorNames,
    motifs: motifNames,
    inspiration: inspiration
      ? { name: inspiration.name, url: origin ? `${origin}${inspiration.path}` : null }
      : null,
    quantity: Number(draft.quantity) || 1,
    budget: draft.budget,
    personal: draft.personal,
    notes: draft.notes,
  });

  const errorList = (Object.entries(errors) as [Field, string | undefined][]).filter(([, v]) => v);
  const fieldId = (f: Field) => `${id}-${f}`;
  const errId = (f: Field) => `${id}-${f}-error`;

  return (
    <div className="grid gap-x-14 gap-y-10 lg:grid-cols-[minmax(0,1.35fr)_minmax(0,1fr)]">
      <div className="min-w-0">
        <Stepper
          steps={labels.steps}
          current={step}
          onSelect={(i) => i < step && goTo(i)}
          label={labels.title}
          stepOf={fmt(labels.stepOf, { n: step + 1, total: 3 })}
        />

        <h2
          ref={headingRef}
          tabIndex={-1}
          className="mt-10 scroll-mt-24 font-display text-3xl outline-none sm:text-4xl"
        >
          <span className="sr-only">{fmt(labels.stepOf, { n: step + 1, total: 3 })}: </span>
          {labels.steps[step]}
        </h2>

        {showSummary && errorList.length > 0 && (
          <div
            ref={summaryRef}
            tabIndex={-1}
            role="alert"
            className="mt-6 rounded-2xl border border-danger p-4 outline-none"
          >
            <p className="flex items-center gap-2 font-semibold text-danger">
              <Icon name="alert" size={18} />
              {labels.errorSummary}
            </p>
            <ul className="mt-2 list-disc pl-6 text-sm">
              {errorList.map(([f, msg]) => (
                <li key={f}>
                  <a href={`#${fieldId(f)}`} className="underline underline-offset-4">
                    {msg}
                  </a>
                </li>
              ))}
            </ul>
          </div>
        )}

        {step === 0 && (
          <div className="mt-8 flex flex-col gap-10">
            {inspiration && (
              <div className="flex items-center gap-4 rounded-2xl border border-line bg-surface p-3">
                <span className="relative size-16 shrink-0 overflow-hidden rounded-xl bg-raised">
                  {inspiration.image && (
                    <Image src={inspiration.image} alt="" fill sizes="64px" className="object-contain p-1" />
                  )}
                </span>
                <div className="min-w-0 flex-1">
                  <p className="text-sm text-ink-2">{labels.inspiredBy}</p>
                  <p className="truncate font-semibold">{inspiration.name}</p>
                </div>
                <button
                  type="button"
                  className="btn-quiet cursor-pointer text-sm"
                  onClick={() => setInspirationChoice(null)}
                  aria-label={`${labels.removeInspiration}: ${inspiration.name}`}
                >
                  {labels.removeInspiration}
                </button>
              </div>
            )}

            <fieldset
              id={fieldId("use")}
              tabIndex={-1}
              aria-describedby={`${id}-use-help${errors.use ? ` ${errId("use")}` : ""}`}
              aria-invalid={Boolean(errors.use) || undefined}
            >
              <legend className="text-lg font-semibold">{labels.useLabel}</legend>
              <p id={`${id}-use-help`} className="text-sm text-ink-2">
                {labels.useHelp}
              </p>
              <div className="mt-3 flex flex-wrap gap-2">
                {uses.map((u) => (
                  <label key={u.id} className="chip">
                    <input
                      type="radio"
                      name={`${id}-use`}
                      className="sr-only"
                      checked={draft.use === u.id}
                      onChange={() => set("use", u.id)}
                    />
                    <span className="chip-check" aria-hidden="true">
                      {draft.use === u.id && <span className="block size-1.5 rounded-full bg-current" />}
                    </span>
                    {u.label}
                  </label>
                ))}
              </div>
              <FieldError id={errId("use")} message={errors.use} />
            </fieldset>

            <div
              id={fieldId("style")}
              tabIndex={-1}
              role="group"
              aria-labelledby={`${id}-style-heading`}
              className="flex flex-col gap-8 outline-none"
            >
              <span id={`${id}-style-heading`} className="sr-only">
                {labels.colorsLabel} / {labels.motifsLabel}
              </span>
              <fieldset aria-describedby={`${id}-colors-help${errors.style ? ` ${errId("style")}` : ""}`}>
                <legend className="text-lg font-semibold">{labels.colorsLabel}</legend>
                <p id={`${id}-colors-help`} className="text-sm text-ink-2">
                  {labels.colorsHelp}
                </p>
                <div className="mt-3 flex flex-wrap gap-2">
                  {colors.map((c) => {
                    const on = draft.colors.includes(c.id);
                    return (
                      <label key={c.id} className="chip">
                        <input
                          type="checkbox"
                          className="sr-only"
                          checked={on}
                          onChange={() => set("colors", toggle(draft.colors, c.id))}
                        />
                        <span
                          aria-hidden="true"
                          className="relative grid size-6 place-items-center rounded-full ring-1 ring-[var(--silver-dim)]"
                          style={{ background: c.swatch }}
                        >
                          {on && (
                            <span className="grid size-4 place-items-center rounded-full bg-canvas text-ink">
                              <Icon name="check" size={12} />
                            </span>
                          )}
                        </span>
                        {c.label}
                      </label>
                    );
                  })}
                </div>
              </fieldset>

              <fieldset aria-describedby={`${id}-motifs-help${errors.style ? ` ${errId("style")}` : ""}`}>
                <legend className="text-lg font-semibold">{labels.motifsLabel}</legend>
                <p id={`${id}-motifs-help`} className="text-sm text-ink-2">
                  {labels.motifsHelp}
                </p>
                <div className="mt-3 grid grid-cols-2 gap-2 min-[480px]:grid-cols-3 sm:grid-cols-4">
                  {motifs.map((m) => {
                    const on = draft.motifs.includes(m.id);
                    return (
                      <label
                        key={m.id}
                        className="relative flex min-h-24 cursor-pointer flex-col items-center justify-center gap-2 rounded-2xl border border-line bg-surface p-3 text-center text-sm transition-colors hover:border-field-line has-[:checked]:border-silver has-[:checked]:bg-raised has-[:focus-visible]:outline-2 has-[:focus-visible]:outline-offset-2 has-[:focus-visible]:outline-[var(--focus)]"
                      >
                        <input
                          type="checkbox"
                          className="sr-only"
                          checked={on}
                          onChange={() => set("motifs", toggle(draft.motifs, m.id))}
                        />
                        <MotifIcon id={m.id} size={30} className="text-silver" />
                        <span className={on ? "font-semibold" : ""}>{m.label}</span>
                        {on && (
                          <span aria-hidden="true" className="absolute top-2 right-2 grid size-5 place-items-center rounded-full bg-ink text-canvas">
                            <Icon name="check" size={12} />
                          </span>
                        )}
                      </label>
                    );
                  })}
                </div>
              </fieldset>
              <FieldError id={errId("style")} message={errors.style} />
            </div>
          </div>
        )}

        {step === 1 && (
          <div className="mt-8 flex flex-col gap-8">
            <TextField
              id={fieldId("quantity")}
              label={labels.quantityLabel}
              error={errors.quantity}
              errorId={errId("quantity")}
            >
              {(describedBy) => (
                <input
                  id={fieldId("quantity")}
                  type="text"
                  inputMode="numeric"
                  autoComplete="off"
                  className="field max-w-40 tabular-nums"
                  value={draft.quantity}
                  aria-invalid={Boolean(errors.quantity) || undefined}
                  aria-describedby={describedBy}
                  onChange={(e) => set("quantity", e.target.value)}
                />
              )}
            </TextField>

            <TextField
              id={fieldId("budget")}
              label={labels.budgetLabel}
              help={`${labels.budgetHelp} ${fmt(labels.budgetHelpCurrency, { currency: labels.currencyLabel })}`}
              error={errors.budget}
              errorId={errId("budget")}
            >
              {(describedBy) => (
                <input
                  id={fieldId("budget")}
                  type="text"
                  className="field max-w-sm"
                  value={draft.budget}
                  aria-invalid={Boolean(errors.budget) || undefined}
                  aria-describedby={describedBy}
                  onChange={(e) => set("budget", e.target.value)}
                />
              )}
            </TextField>

            <TextField
              id={fieldId("personal")}
              label={labels.personalLabel}
              help={labels.personalHelp}
              error={errors.personal}
              errorId={errId("personal")}
              count={{ value: draft.personal.length, max: LIMITS.personal }}
            >
              {(describedBy) => (
                <textarea
                  id={fieldId("personal")}
                  rows={3}
                  className="field"
                  value={draft.personal}
                  aria-invalid={Boolean(errors.personal) || undefined}
                  aria-describedby={describedBy}
                  onChange={(e) => set("personal", e.target.value)}
                />
              )}
            </TextField>

            <TextField
              id={fieldId("notes")}
              label={labels.notesLabel}
              help={labels.notesHelp}
              error={errors.notes}
              errorId={errId("notes")}
              count={{ value: draft.notes.length, max: LIMITS.notes }}
            >
              {(describedBy) => (
                <textarea
                  id={fieldId("notes")}
                  rows={5}
                  className="field"
                  value={draft.notes}
                  aria-invalid={Boolean(errors.notes) || undefined}
                  aria-describedby={describedBy}
                  onChange={(e) => set("notes", e.target.value)}
                />
              )}
            </TextField>
          </div>
        )}

        {step === 2 && (
          <div className="mt-8 flex flex-col gap-10">
            <div className="rounded-3xl border border-line bg-surface p-5 sm:p-7">
              <h3 className="sr-only">{labels.summaryTitle}</h3>
              <SummaryBlock title={labels.summaryStyle} editLabel={labels.edit} onEdit={() => goTo(0)}>
                <SummaryRow label={labels.templateType} value={useName ?? labels.none} />
                <SummaryRow label={labels.templateColors} value={colorNames.join(", ") || labels.none} />
                <SummaryRow label={labels.templateMotifs} value={motifNames.join(", ") || labels.none} />
                {inspiration && <SummaryRow label={labels.templateInspiration} value={inspiration.name} />}
              </SummaryBlock>
              <div className="silver-rule my-6" aria-hidden="true" />
              <SummaryBlock title={labels.summaryDetails} editLabel={labels.edit} onEdit={() => goTo(1)}>
                <SummaryRow label={labels.templateQuantity} value={draft.quantity} />
                <SummaryRow label={labels.templateBudget} value={draft.budget.trim() || labels.none} />
                <SummaryRow label={labels.templatePersonal} value={draft.personal.trim() || labels.none} />
                <SummaryRow label={labels.templateNotes} value={draft.notes.trim() || labels.none} />
              </SummaryBlock>
            </div>

            <div>
              <h3 className="font-display text-2xl">{labels.messageTitle}</h3>
              <p className="mt-1 text-ink-2">{labels.messageHelp}</p>
              <div className="mt-5">
                <MessageReview
                  generated={message}
                  subject={labels.title}
                  channels={channels}
                  labels={{ ...labels.review, copy: labels.copy, copied: labels.copied }}
                  rows={12}
                />
              </div>
              <div className="relative mt-2 rounded-2xl border border-[var(--silver-dim)] p-5">
                <GlintMark size={14} className="absolute -top-2 right-6 text-silver" />
                <h4 className="font-display text-xl">{labels.nextTitle}</h4>
                <p className="mt-1 text-ink-2">{labels.nextBody}</p>
              </div>
            </div>
          </div>
        )}

        <div className="mt-10 flex flex-col-reverse gap-3 border-t border-line pt-6 sm:flex-row sm:items-center sm:justify-between">
          <div>
            {step > 0 && (
              <button type="button" className="btn btn-secondary w-full sm:w-auto" onClick={() => goTo(step - 1)}>
                <Icon name="arrowLeft" size={16} />
                {labels.back}
              </button>
            )}
          </div>
          {step < 2 ? (
            <button type="button" className="btn btn-primary btn-shine w-full sm:w-auto sm:px-8" onClick={advance}>
              {step === 1 ? labels.prepare : labels.next}
            </button>
          ) : (
            <button type="button" className="btn-quiet cursor-pointer self-center text-sm" onClick={startOver}>
              {labels.startOver}
            </button>
          )}
        </div>
      </div>

      <aside className="lg:sticky lg:top-24 lg:self-start" aria-labelledby={`${id}-preview`}>
        <StylePreview
          titleId={`${id}-preview`}
          title={labels.preview}
          note={labels.previewNote}
          empty={labels.previewEmpty}
          colors={draft.colors.map((c) => colors.find((o) => o.id === c)!).filter(Boolean)}
          motifs={draft.motifs.map((m) => motifs.find((o) => o.id === m)!).filter(Boolean)}
          use={draft.use}
          inspiration={inspiration}
        />
      </aside>
    </div>
  );
}

/* ——— Pieces ——— */

function Stepper({
  steps,
  current,
  onSelect,
  label,
  stepOf,
}: {
  steps: string[];
  current: number;
  onSelect: (i: number) => void;
  label: string;
  stepOf: string;
}) {
  return (
    <nav aria-label={label}>
      <p className="mb-3 text-sm text-ink-2 sm:hidden" aria-hidden="true">
        {stepOf}
      </p>
      <ol className="flex items-center gap-2 sm:gap-3">
        {steps.map((s, i) => {
          const done = i < current;
          const active = i === current;
          const dot = (
            <span
              className={`grid size-8 shrink-0 place-items-center rounded-full border text-sm font-semibold ${
                active
                  ? "border-ink bg-ink text-canvas"
                  : done
                    ? "border-silver text-ink"
                    : "border-field-line text-ink-2"
              }`}
            >
              {done ? <Icon name="check" size={14} /> : i + 1}
            </span>
          );
          const text = (
            <span
              className={`hidden whitespace-nowrap sm:inline ${active ? "font-semibold" : done ? "underline decoration-[var(--silver-dim)] underline-offset-4" : "text-ink-2"}`}
            >
              {s}
            </span>
          );
          return (
            <li
              key={s}
              className={`flex items-center gap-2 sm:gap-3 ${i < steps.length - 1 ? "flex-1" : ""}`}
              aria-current={active ? "step" : undefined}
            >
              {done ? (
                <button
                  type="button"
                  onClick={() => onSelect(i)}
                  className="flex min-h-11 cursor-pointer items-center gap-2 rounded-full text-left text-sm hover:text-ink"
                >
                  {dot}
                  {text}
                  <span className="sr-only sm:hidden">{s}</span>
                </button>
              ) : (
                <span className="flex min-h-11 items-center gap-2 text-sm">
                  {dot}
                  {text}
                  <span className="sr-only sm:hidden">{s}</span>
                </span>
              )}
              {i < steps.length - 1 && <span aria-hidden="true" className="h-px min-w-3 flex-1 bg-line" />}
            </li>
          );
        })}
      </ol>
    </nav>
  );
}

function FieldError({ id, message }: { id: string; message?: string }) {
  if (!message) return null;
  return (
    <p id={id} className="mt-2 flex items-start gap-2 text-sm font-medium text-danger">
      <Icon name="alert" size={16} className="mt-0.5 shrink-0" />
      {message}
    </p>
  );
}

function TextField({
  id,
  label,
  help,
  error,
  errorId,
  count,
  children,
}: {
  id: string;
  label: string;
  help?: string;
  error?: string;
  errorId: string;
  count?: { value: number; max: number };
  children: (describedBy: string | undefined) => ReactNode;
}) {
  const helpId = `${id}-help`;
  const describedBy = [help ? helpId : null, error ? errorId : null].filter(Boolean).join(" ") || undefined;
  const over = count && count.value > count.max;
  return (
    <div>
      <div className="flex items-baseline justify-between gap-3">
        <label htmlFor={id} className="text-lg font-semibold">
          {label}
        </label>
        {count && (
          <span className={`text-xs tabular-nums ${over ? "font-semibold text-danger" : "text-ink-2"}`}>
            {count.value}/{count.max}
          </span>
        )}
      </div>
      {help && (
        <p id={helpId} className="text-sm text-ink-2">
          {help}
        </p>
      )}
      <div className="mt-2">{children(describedBy)}</div>
      <FieldError id={errorId} message={error} />
    </div>
  );
}

function SummaryBlock({
  title,
  editLabel,
  onEdit,
  children,
}: {
  title: string;
  editLabel: string;
  onEdit: () => void;
  children: ReactNode;
}) {
  return (
    <section>
      <div className="flex items-center justify-between gap-3">
        <h4 className="text-lg font-semibold">{title}</h4>
        <button type="button" onClick={onEdit} className="btn-quiet cursor-pointer text-sm" aria-label={`${editLabel}: ${title}`}>
          {editLabel}
        </button>
      </div>
      <dl className="mt-3 grid gap-x-6 gap-y-2 sm:grid-cols-[10rem_1fr]">{children}</dl>
    </section>
  );
}

function SummaryRow({ label, value }: { label: string; value: string }) {
  return (
    <>
      <dt className="text-sm text-ink-2">{label}</dt>
      <dd className="whitespace-pre-wrap [overflow-wrap:anywhere]">{value}</dd>
    </>
  );
}

/**
 * A mood board of the visitor's picks drawn as a single beaded strand.
 * Clearly labelled as a style reference, never as the finished charm.
 */
function StylePreview({
  titleId,
  title,
  note,
  empty,
  colors,
  motifs,
  use,
  inspiration,
}: {
  titleId: string;
  title: string;
  note: string;
  empty: string;
  colors: ColorOpt[];
  motifs: MotifOpt[];
  use: string | null;
  inspiration: InspirationOpt | null;
}) {
  // Build a full strand: chosen colours repeat as beads, chosen shapes hang
  // every third position, so even one or two picks read like a charm.
  type Item = { kind: "bead"; c: ColorOpt } | { kind: "motif"; m: MotifOpt } | { kind: "spacer" };
  const items: Item[] = [];
  if (colors.length || motifs.length) {
    const length = Math.max(7, colors.length + motifs.length);
    let ci = 0;
    let mi = 0;
    for (let k = 0; k < length; k++) {
      const motifSlot = motifs.length > 0 && k % 3 === 1;
      if (motifSlot) items.push({ kind: "motif", m: motifs[mi++ % motifs.length] });
      else if (colors.length) items.push({ kind: "bead", c: colors[ci++ % colors.length] });
      else items.push({ kind: "spacer" });
    }
  }
  const hasPicks = items.length > 0;

  return (
    <div className="jewel">
      <div className="jewel-glow" aria-hidden="true" />
      <div className="jewel-frame">
        <div className="jewel-lining p-6 sm:p-8">
          <h2 id={titleId} className="font-display text-2xl">
            {title}
          </h2>
          <p className="mt-1 text-sm text-ink-2">{note}</p>

          <div className="relative mt-6 flex min-h-[19rem] flex-col items-center" aria-hidden="true">
            {/* Hardware: a ring for bag charms, a cord loop for straps */}
            {use === "strap" ? (
              <span className="block h-14 w-8 rounded-t-full border-2 border-b-0 border-silver" />
            ) : (
              <span className="block size-12 rounded-full border-[3px] border-silver shadow-[inset_0_0_6px_rgb(255_255_255/0.4)]" />
            )}
            <span className="absolute top-12 bottom-6 left-1/2 w-px -translate-x-1/2 bg-[var(--silver-dim)]" />
            <ul className="relative mt-2 flex flex-col items-center gap-2.5">
              {items.map((it, i) =>
                it.kind === "spacer" ? (
                  <li key={`s-${i}`} className="size-3 rounded-full bg-silver/70" />
                ) : it.kind === "bead" ? (
                  <li
                    key={`b-${i}`}
                    className="size-8 rounded-full shadow-[inset_-3px_-4px_6px_rgb(0_0_0/0.18),inset_3px_3px_5px_rgb(255_255_255/0.45)] ring-1 ring-[var(--silver-dim)]"
                    style={{ background: it.c.swatch, animation: `rise 0.4s ${i * 40}ms var(--ease-out-soft) both` }}
                  />
                ) : (
                  <li
                    key={`m-${i}`}
                    className="grid size-14 place-items-center rounded-full bg-raised text-silver ring-1 ring-[var(--silver-dim)]"
                    style={{ animation: `rise 0.4s ${i * 40}ms var(--ease-out-soft) both` }}
                  >
                    <MotifIcon id={it.m.id} size={32} />
                  </li>
                ),
              )}
            </ul>
            {!hasPicks && !inspiration && (
              <p className="absolute top-1/2 max-w-[14rem] -translate-y-1/2 rounded-xl bg-surface/90 px-4 py-3 text-center text-sm text-ink-2">
                {empty}
              </p>
            )}
          </div>

          {(hasPicks || inspiration) && (
            <ul className="mt-6 flex flex-wrap gap-1.5 text-xs text-ink-2">
              {colors.map((c) => (
                <li key={c.id} className="rounded-full border border-line px-2.5 py-1">
                  {c.label}
                </li>
              ))}
              {motifs.map((m) => (
                <li key={m.id} className="rounded-full border border-line px-2.5 py-1">
                  {m.label}
                </li>
              ))}
              {inspiration && (
                <li className="rounded-full border border-line px-2.5 py-1">{inspiration.name}</li>
              )}
            </ul>
          )}
        </div>
      </div>
    </div>
  );
}
