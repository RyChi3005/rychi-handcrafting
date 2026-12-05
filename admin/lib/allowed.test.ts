import { test } from "node:test";
import assert from "node:assert/strict";
import { effectiveLogin, isAllowed, tailnetTrustedUser } from "./allowed.ts";

test("a login on the allow list is allowed", () => {
  assert.equal(isAllowed("me@x", "me@x,you@y"), true);
  assert.equal(isAllowed("you@y", " me@x , you@y "), true);
});

test("a login missing from the allow list is refused", () => {
  assert.equal(isAllowed("kid@x", "me@x"), false);
});

test("a missing login is refused", () => {
  assert.equal(isAllowed(null, "me@x"), false);
  assert.equal(isAllowed("", "me@x"), false);
  assert.equal(isAllowed(null, undefined), false);
});

test("with no allow list, any tailnet login is allowed", () => {
  assert.equal(isAllowed("any@x", undefined), true);
  assert.equal(isAllowed("any@x", ""), true);
});

test("the dev user stands in for the header outside production only", () => {
  const env = process.env as Record<string, string | undefined>;
  const saved = env.NODE_ENV;
  try {
    env.NODE_ENV = "production";
    assert.equal(isAllowed(null, undefined, "dev"), false);
    env.NODE_ENV = "development";
    assert.equal(isAllowed(null, undefined, "dev"), true);
    assert.equal(isAllowed(null, "me@x", "dev"), false);
    assert.equal(isAllowed(null, "dev,me@x", "dev"), true);
  } finally {
    env.NODE_ENV = saved;
  }
});

test("trusted tailnet: a request with no header is let in under the trusted name", () => {
  assert.equal(isAllowed(null, "me@x", undefined, "owner"), true);
  assert.equal(isAllowed("", undefined, undefined, "owner"), true);
  assert.equal(effectiveLogin(null, undefined, "owner"), "owner");
});

test("trusted tailnet works in production too, unlike the dev user", () => {
  const env = process.env as Record<string, string | undefined>;
  const saved = env.NODE_ENV;
  try {
    env.NODE_ENV = "production";
    assert.equal(isAllowed(null, undefined, "dev", "owner"), true);
    assert.equal(effectiveLogin(null, "dev", "owner"), "owner");
  } finally {
    env.NODE_ENV = saved;
  }
});

test("trust off: a request with no header is still refused", () => {
  assert.equal(isAllowed(null, "me@x", undefined, null), false);
  assert.equal(isAllowed(null, undefined, undefined, tailnetTrustedUser(undefined, "owner")), false);
});

test("trusted tailnet: a header that is present still goes through the allow list", () => {
  assert.equal(isAllowed("kid@x", "me@x", undefined, "owner"), false);
  assert.equal(isAllowed("me@x", "me@x", undefined, "owner"), true);
  assert.equal(effectiveLogin("me@x", undefined, "owner"), "me@x");
});

test("ADMIN_TRUST_TAILNET parsing and the default name", () => {
  assert.equal(tailnetTrustedUser("true", "owner"), "owner");
  assert.equal(tailnetTrustedUser("TRUE", undefined), "owner");
  assert.equal(tailnetTrustedUser("1", " terry "), "terry");
  assert.equal(tailnetTrustedUser("true", ""), "owner");
  assert.equal(tailnetTrustedUser(undefined, "owner"), null);
  assert.equal(tailnetTrustedUser("false", "owner"), null);
  assert.equal(tailnetTrustedUser("", "owner"), null);
});
