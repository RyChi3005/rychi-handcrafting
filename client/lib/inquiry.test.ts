import { test } from "node:test";
import assert from "node:assert/strict";
import {
  buildCustomRequest,
  buildProductInquiry,
  channelLink,
  MAX_PREFILL_URL,
} from "./inquiry.ts";

import en from "../i18n/dictionaries/en.ts";
import vi from "../i18n/dictionaries/vi.ts";

const pl = {
  greeting: "Hi RyChi! I’d like something like this charm:",
  design: "Design",
  link: "Link",
  quantity: "Quantity",
  question: "My question",
  close: "Could we talk about making one like it? Thank you!",
};

test("product inquiry includes chosen details and omits empty question", () => {
  const msg = buildProductInquiry(pl, {
    name: "Pastel butterfly cascade",
    url: "https://x.test/en/collections/12-pastel-butterfly-cascade",
    quantity: 2,
    question: "   ",
  });
  assert.match(msg, /^Hi RyChi! I’d like something like this charm:/);
  assert.match(msg, /Design: Pastel butterfly cascade/);
  assert.match(msg, /Link: https:\/\/x\.test\/en\/collections\/12-pastel-butterfly-cascade\n/);
  assert.match(msg, /Quantity: 2/);
  assert.doesNotMatch(msg, /My question/);
});

test("product inquiry keeps Unicode questions intact", () => {
  const msg = buildProductInquiry(pl, {
    name: "Charm bướm",
    quantity: 1,
    question: "Màu xanh mint được không? 🦋",
  });
  assert.match(msg, /Màu xanh mint được không\? 🦋/);
});

for (const [lang, dict] of Object.entries({ en, vi })) {
  test(`${lang} product inquiry asks for something like the charm, never for a price`, () => {
    const i = dict.inquiry;
    const msg = buildProductInquiry(
      {
        greeting: i.templateGreeting,
        design: i.templateDesign,
        link: i.templateLink,
        quantity: i.templateQuantity,
        question: i.templateQuestion,
        close: i.templateClose,
      },
      { name: "Mint bear", url: `https://x.test/${lang}/collections/3-mint-bear`, quantity: 1 },
    );
    assert.ok(msg.includes(`${i.templateLink}: https://x.test/${lang}/collections/3-mint-bear`));
    assert.doesNotMatch(msg, /price|giá|available|còn hàng/i);
  });
}

test("product CTA wording", () => {
  assert.equal(en.product.ask, "I'd like something like this");
  assert.equal(vi.product.ask, "Mình muốn một mẫu như thế này");
});

const cl = {
  greeting: "Hi",
  type: "Type",
  colors: "Colours",
  motifs: "Shapes",
  inspiration: "Inspired by",
  quantity: "Quantity",
  budget: "Budget",
  personal: "Personal",
  notes: "Notes",
  close: "Thanks",
};

test("custom request lists selections and skips blank optionals", () => {
  const msg = buildCustomRequest(cl, {
    type: "Phone strap",
    colors: ["Lilac", "Mint"],
    motifs: ["Butterfly"],
    inspiration: { name: "Mint bear", url: null },
    quantity: 3,
    budget: "",
    notes: "  ",
  });
  assert.match(msg, /Colours: Lilac, Mint/);
  assert.match(msg, /Inspired by: Mint bear\n/);
  assert.doesNotMatch(msg, /Budget|Notes|Personal/);
});

test("email link prefills an encoded subject and body", () => {
  const link = channelLink(
    { kind: "email", destination: "a@b.test" },
    "Hi & hello\nLine 2",
    "Charm inquiry",
  );
  assert.equal(link.prefilled, true);
  assert.equal(
    link.href,
    "mailto:a@b.test?subject=Charm%20inquiry&body=Hi%20%26%20hello%0ALine%202",
  );
});

test("long messages fall back to an unprefilled link", () => {
  const link = channelLink(
    { kind: "email", destination: "a@b.test" },
    "x".repeat(MAX_PREFILL_URL),
    "S",
  );
  assert.equal(link.prefilled, false);
  assert.equal(link.href, "mailto:a@b.test?subject=S");
});

test("channels without prefill support never attach the message", () => {
  const z = channelLink({ kind: "zalo", destination: "0901 234 567" }, "hi", "s");
  assert.deepEqual(z, { href: "https://zalo.me/0901234567", prefilled: false });
  const ig = channelLink({ kind: "instagram", destination: "@shop" }, "hi", "s");
  assert.deepEqual(ig, { href: "https://ig.me/m/shop", prefilled: false });
});
