import { test } from "node:test";
import assert from "node:assert/strict";
import { formatRef, parseRef } from "./ref.ts";

test("parseRef reads the id in front of the slug", () => {
  assert.equal(parseRef("12-mint-bear"), 12);
  assert.equal(parseRef("12"), 12);
});

test("parseRef rejects refs without a positive id", () => {
  assert.equal(parseRef("abc"), null);
  assert.equal(parseRef("0-x"), null);
  assert.equal(parseRef("-1"), null);
  assert.equal(parseRef(""), null);
  assert.equal(parseRef("mint-bear"), null);
});

test("formatRef joins id and slug", () => {
  assert.equal(formatRef(12, "mint-bear"), "12-mint-bear");
});
