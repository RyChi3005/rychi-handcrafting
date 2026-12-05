import { test } from "node:test";
import assert from "node:assert/strict";
import libraryImageLoader from "./image-loader.ts";

const src = "/media/7/w1600.webp?v=42";

test("maps a requested width to the nearest variant at least as wide", () => {
  assert.equal(libraryImageLoader({ src, width: 80 }), "/media/7/w480.webp?v=42");
  assert.equal(libraryImageLoader({ src, width: 480 }), "/media/7/w480.webp?v=42");
  assert.equal(libraryImageLoader({ src, width: 481 }), "/media/7/w960.webp?v=42");
  assert.equal(libraryImageLoader({ src, width: 1200 }), "/media/7/w1600.webp?v=42");
});

test("caps at the largest variant and keeps a missing query missing", () => {
  assert.equal(libraryImageLoader({ src: "/media/7/w480.webp", width: 3840 }), "/media/7/w1600.webp");
});

test("leaves other sources alone", () => {
  assert.equal(libraryImageLoader({ src: "/icon.svg", width: 64 }), "/icon.svg");
  assert.equal(libraryImageLoader({ src: "/media/7/original.jpg", width: 64 }), "/media/7/original.jpg");
});
