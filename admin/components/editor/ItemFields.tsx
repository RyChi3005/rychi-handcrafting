"use client";

import {
  colorLabels,
  colors,
  colorSwatches,
  formLabels,
  forms,
  motifLabels,
  motifs,
} from "@rychi/client/content/vocab";
import { saveItem, translateField } from "@/app/actions";
import { changedFields, type ItemValues } from "@/lib/changes";
import type { AdminItem } from "@/lib/types";
import { ActionStatus, useAction } from "../useAction";
import { useSynced } from "../useSynced";
import { Badge } from "./Badge";

type Lang = "en" | "vi";
type TextField = "name" | "description" | "features";
const LANGS: Lang[] = ["en", "vi"];
const LANG_NAME: Record<Lang, string> = { en: "English", vi: "Vietnamese" };
const FIELD_LABEL: Record<TextField, string> = { name: "Name", description: "Description", features: "Features" };

/** The form's values; features are edited one per line, sort order as typed. */
type Draft = Omit<ItemValues, "features_en" | "features_vi" | "sort_order"> & {
  features_en: string;
  features_vi: string;
  sort_order: string;
};

const draftOf = (item: AdminItem): Draft => ({
  name_en: item.name.en,
  name_vi: item.name.vi,
  description_en: item.description.en,
  description_vi: item.description.vi,
  features_en: item.features.en.join("\n"),
  features_vi: item.features.vi.join("\n"),
  form: item.form ?? "",
  colors: item.colors,
  motifs: item.motifs,
  featured: item.featured,
  sort_order: String(item.sort_order),
});

const lines = (text: string) => text.split("\n").map((s) => s.trim()).filter(Boolean);

/** The draft as the backend stores it (trimmed text, features as lines, a number). */
const valuesOf = (d: Draft): ItemValues => ({
  ...d,
  name_en: d.name_en.trim(),
  name_vi: d.name_vi.trim(),
  description_en: d.description_en.trim(),
  description_vi: d.description_vi.trim(),
  features_en: lines(d.features_en),
  features_vi: lines(d.features_vi),
  sort_order: Number(d.sort_order.trim()),
});

export function ItemFields({ item }: { item: AdminItem }) {
  const saved = draftOf(item);
  const [draft, setDraft] = useSynced(saved);
  const { pending, message, run } = useAction();
  // Compared with what this form loaded, never with the backend's newer values (see lib/changes).
  const changes = changedFields(valuesOf(saved), valuesOf(draft));
  const dirty = Object.keys(changes).length > 0;
  const sortValid = /^-?\d{1,9}$/.test(draft.sort_order.trim());
  const set = <K extends keyof Draft>(key: K, value: Draft[K]) => setDraft({ ...draft, [key]: value });
  const toggleIn = (key: "colors" | "motifs", id: string) =>
    set(key, draft[key].includes(id) ? draft[key].filter((x) => x !== id) : [...draft[key], id]);

  const translate = (field: TextField, from: Lang) =>
    run(`${FIELD_LABEL[field]} updated in ${LANG_NAME[from === "en" ? "vi" : "en"]}.`, () =>
      translateField(item.id, field, from),
    );

  return (
    <form
      aria-labelledby="text-title"
      onSubmit={(e) => {
        e.preventDefault();
        if (!sortValid) return;
        run("Saved. The public site shows it on the next visit.", () => saveItem(item.id, changes));
      }}
      className="space-y-8"
    >
      <section className="space-y-5">
        <h2 id="text-title" className="text-xl">
          Text
        </h2>
        {(Object.keys(FIELD_LABEL) as TextField[]).map((field) => (
          <fieldset key={field} className="grid gap-4 md:grid-cols-2">
            <legend className="sr-only">{FIELD_LABEL[field]}</legend>
            {LANGS.map((lang) => {
              const key = `${field}_${lang}` as const;
              const id = `f-${key}`;
              const empty = !draft[key].trim();
              return (
                <div key={lang}>
                  <div className="mb-1 flex flex-wrap items-center gap-2">
                    <label htmlFor={id} className="text-sm font-semibold">
                      {FIELD_LABEL[field]} ({LANG_NAME[lang]})
                    </label>
                    <Badge provenance={item.provenance} field={key} />
                    <button
                      type="button"
                      className="ml-auto text-sm underline-offset-2 hover:underline disabled:opacity-50"
                      disabled={pending || dirty || empty}
                      title={dirty ? "Save your changes first" : undefined}
                      onClick={() => translate(field, lang)}
                    >
                      Update the other language
                    </button>
                  </div>
                  {field === "name" ? (
                    <input id={id} className="field" lang={lang} maxLength={200} value={draft[key]}
                      onChange={(e) => set(key, e.target.value)} />
                  ) : (
                    <textarea id={id} className="field" lang={lang} rows={field === "features" ? 4 : 5} value={draft[key]}
                      onChange={(e) => set(key, e.target.value)}
                      aria-describedby={field === "features" ? "features-hint" : undefined} />
                  )}
                </div>
              );
            })}
          </fieldset>
        ))}
        <p id="features-hint" className="text-sm text-ink-2">
          Features: one per line. &ldquo;Update the other language&rdquo; asks the AI to rewrite the other
          side from this one and replaces it (save your edits first).
        </p>
      </section>

      <section className="space-y-4" aria-labelledby="listing-title">
        <h2 id="listing-title" className="text-xl">
          Listing
        </h2>
        <div className="flex flex-wrap items-end gap-6">
          <label className="chip">
            <input type="checkbox" className="sr-only" checked={draft.featured}
              onChange={(e) => set("featured", e.target.checked)} />
            <span className="chip-check" aria-hidden="true" />
            Featured
          </label>
          <div>
            <label htmlFor="f-sort" className="mb-1 block text-sm font-semibold">
              Sort order
            </label>
            <input id="f-sort" className="field !w-32" inputMode="numeric" value={draft.sort_order}
              aria-describedby="sort-hint" aria-invalid={!sortValid}
              onChange={(e) => set("sort_order", e.target.value)} />
          </div>
        </div>
        <p id="sort-hint" className="text-sm text-ink-2">
          Featured charms come first. Then a lower sort order comes first (0 is the default; use
          negative numbers to move a charm up), then the newest.
        </p>
        {!sortValid && (
          <p role="alert" className="text-sm text-danger">
            Sort order must be a whole number.
          </p>
        )}
      </section>

      <section className="space-y-5" aria-labelledby="tags-title">
        <h2 id="tags-title" className="text-xl">
          Tags
        </h2>
        <fieldset>
          <legend className="mb-2 flex items-center gap-2 text-sm font-semibold">
            Form <Badge provenance={item.provenance} field="form" />
          </legend>
          <div className="flex flex-wrap gap-2">
            {forms.map((f) => (
              <label key={f} className="chip">
                <input type="radio" name="form" className="sr-only" checked={draft.form === f} onChange={() => set("form", f)} />
                <span className="chip-check" aria-hidden="true" />
                {formLabels[f].en}
              </label>
            ))}
          </div>
        </fieldset>
        <fieldset>
          <legend className="mb-2 flex items-center gap-2 text-sm font-semibold">
            Colours <Badge provenance={item.provenance} field="colors" />
          </legend>
          <div className="flex flex-wrap gap-2">
            {colors.map((c) => (
              <label key={c} className="chip">
                <input type="checkbox" className="sr-only" checked={draft.colors.includes(c)} onChange={() => toggleIn("colors", c)} />
                <span className="h-4 w-4 rounded-full border border-line" style={{ background: colorSwatches[c] }} aria-hidden="true" />
                {colorLabels[c].en}
              </label>
            ))}
          </div>
        </fieldset>
        <fieldset>
          <legend className="mb-2 flex items-center gap-2 text-sm font-semibold">
            Motifs <Badge provenance={item.provenance} field="motifs" />
          </legend>
          <div className="flex flex-wrap gap-2">
            {motifs.map((m) => (
              <label key={m} className="chip">
                <input type="checkbox" className="sr-only" checked={draft.motifs.includes(m)} onChange={() => toggleIn("motifs", m)} />
                <span className="chip-check" aria-hidden="true" />
                {motifLabels[m].en}
              </label>
            ))}
          </div>
        </fieldset>
      </section>

      <div className="sticky bottom-0 -mx-4 flex flex-wrap items-center gap-3 border-t border-line bg-canvas/95 px-4 py-3 backdrop-blur">
        <button type="submit" className="btn btn-primary" disabled={pending || !dirty || !sortValid}>
          Save changes
        </button>
        <button type="button" className="btn btn-quiet" disabled={pending || !dirty} onClick={() => setDraft(saved)}>
          Discard
        </button>
        <ActionStatus pending={pending} message={message} />
      </div>
    </form>
  );
}
