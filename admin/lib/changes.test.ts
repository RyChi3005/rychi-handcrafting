import { test } from "node:test";
import assert from "node:assert/strict";
import { changedFields, sanitizeAltChanges, sanitizeItemChanges } from "./changes.ts";

const loaded = {
  name_en: "Mint bow",
  name_vi: "Nơ bạc hà",
  description_en: "Old AI text",
  description_vi: "Văn bản cũ",
  features_en: ["soft"],
  features_vi: ["mềm"],
  form: "clasp",
  colors: ["mint"],
  motifs: ["bow"],
  featured: false,
  sort_order: 0,
};

test("only fields changed against the loaded baseline are sent", () => {
  // Meanwhile the AI rewrote the description on the backend; the form still shows the loaded text.
  const draft = { ...loaded, name_en: "Mint bow, edited" };
  assert.deepEqual(changedFields(loaded, draft), { name_en: "Mint bow, edited" });
});

test("nothing changed sends nothing", () => {
  assert.deepEqual(changedFields(loaded, { ...loaded }), {});
});

test("lists and numbers compare by value", () => {
  const draft = { ...loaded, colors: ["mint", "pearl"], features_vi: ["mềm"], sort_order: 3, featured: true };
  assert.deepEqual(changedFields(loaded, draft), { colors: ["mint", "pearl"], sort_order: 3, featured: true });
});

test("item changes keep known keys only, trimmed and typed", () => {
  assert.deepEqual(
    sanitizeItemChanges({
      name_en: "  Bow ",
      features_en: [" a ", "", "b"],
      sort_order: "4",
      featured: "yes",
      provenance: { name_en: "ai" },
      status: "published",
    }),
    { name_en: "Bow", features_en: ["a", "b"], sort_order: 4, featured: false },
  );
  assert.throws(() => sanitizeItemChanges({ sort_order: "1.5" }));
  assert.throws(() => sanitizeItemChanges(null));
});

test("alt changes keep alt_en / alt_vi only", () => {
  assert.deepEqual(sanitizeAltChanges({ alt_en: " Bow ", label_en: "x", hidden: true }), { alt_en: "Bow" });
});
