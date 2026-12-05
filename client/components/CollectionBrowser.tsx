"use client";

import { useMemo, useState, type ReactNode } from "react";
import type { ColorId, Form, MotifId } from "@/content/vocab";
import { fmt } from "@/lib/format";
import type { CardData } from "@/lib/view";
import { MotifIcon } from "./MotifIcon";
import { ProductCard } from "./ProductCard";

type Labels = {
  filterLabel: string;
  formLegend: string;
  colorLegend: string;
  motifLegend: string;
  formAll: string;
  colorAll: string;
  motifAll: string;
  showing: string;
  empty: string;
  clearFilters: string;
};

type Option<T extends string> = { id: T; label: string };

/** One radio group of filter chips; "all" is always the first choice. */
function ChipGroup<T extends string>({
  name,
  legend,
  allLabel,
  options,
  value,
  onChange,
  mark,
}: {
  name: string;
  legend: string;
  allLabel: string;
  options: Option<T>[];
  value: T | "all";
  onChange: (value: T | "all") => void;
  mark?: (id: T) => ReactNode;
}) {
  return (
    <fieldset className="flex flex-wrap gap-2">
      <legend className="sr-only">{legend}</legend>
      {[{ id: "all" as const, label: allLabel }, ...options].map((o) => {
        const checked = value === o.id;
        const custom = o.id !== "all" && mark ? mark(o.id as T) : null;
        return (
          <label key={o.id} className="chip">
            <input
              type="radio"
              name={name}
              value={o.id}
              checked={checked}
              onChange={() => onChange(o.id)}
              className="sr-only"
            />
            {custom ?? (
              <span className="chip-check" aria-hidden="true">
                {checked && <span className="block size-1.5 rounded-full bg-current" />}
              </span>
            )}
            <span className={custom && checked ? "underline decoration-silver underline-offset-4" : ""}>{o.label}</span>
          </label>
        );
      })}
    </fieldset>
  );
}

/** Library grid with type, colour and shape filters (all optional). */
export function CollectionBrowser({
  cards,
  forms,
  colors,
  motifs,
  labels,
}: {
  cards: CardData[];
  forms: Option<Form>[];
  colors: (Option<ColorId> & { swatch: string })[];
  motifs: Option<MotifId>[];
  labels: Labels;
}) {
  const [form, setForm] = useState<Form | "all">("all");
  const [color, setColor] = useState<ColorId | "all">("all");
  const [motif, setMotif] = useState<MotifId | "all">("all");

  const visible = useMemo(
    () =>
      cards.filter(
        (c) =>
          (form === "all" || c.form === form) &&
          (color === "all" || c.colors.includes(color)) &&
          (motif === "all" || c.motifs.includes(motif)),
      ),
    [cards, form, color, motif],
  );

  const reset = () => {
    setForm("all");
    setColor("all");
    setMotif("all");
  };

  const swatches = new Map(colors.map((c) => [c.id, c.swatch]));

  return (
    <div>
      <div role="group" aria-label={labels.filterLabel} className="flex flex-col gap-4">
        {forms.length > 1 && (
          <ChipGroup
            name="form"
            legend={labels.formLegend}
            allLabel={labels.formAll}
            options={forms}
            value={form}
            onChange={setForm}
          />
        )}
        <ChipGroup
          name="color"
          legend={labels.colorLegend}
          allLabel={labels.colorAll}
          options={colors}
          value={color}
          onChange={setColor}
          mark={(id) => (
            <span
              aria-hidden="true"
              className="size-4 rounded-full ring-1 ring-[var(--silver-dim)]"
              style={{ background: swatches.get(id) }}
            />
          )}
        />
        <ChipGroup
          name="motif"
          legend={labels.motifLegend}
          allLabel={labels.motifAll}
          options={motifs}
          value={motif}
          onChange={setMotif}
          mark={(id) => <MotifIcon id={id} size={18} className="text-silver" />}
        />
      </div>

      <p className="mt-6 text-sm text-ink-2" role="status" aria-live="polite">
        {fmt(labels.showing, { count: visible.length, total: cards.length })}
      </p>

      {visible.length === 0 ? (
        <div className="mt-10 rounded-3xl border border-line p-10 text-center">
          <p className="font-display text-2xl">{labels.empty}</p>
          <button type="button" onClick={reset} className="btn btn-secondary mt-6">
            {labels.clearFilters}
          </button>
        </div>
      ) : (
        <ul className="mt-6 grid gap-x-6 gap-y-12 sm:grid-cols-2 lg:grid-cols-3">
          {visible.map((card, i) => (
            <li key={card.ref}>
              <ProductCard card={card} priority={i < 3} />
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
