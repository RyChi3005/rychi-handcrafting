import { test } from "node:test";
import assert from "node:assert/strict";
import { readTextCapped } from "./read-capped.ts";

const post = (body: BodyInit, headers: Record<string, string> = {}) =>
  new Request("http://x.test/api/assist", { method: "POST", body, headers, duplex: "half" } as RequestInit);

test("readTextCapped returns a small body", async () => {
  assert.equal(await readTextCapped(post('{"message":"hi"}'), 100), '{"message":"hi"}');
  assert.equal(await readTextCapped(post("Gấu mint"), 100), "Gấu mint");
});

test("readTextCapped refuses a declared content-length over the cap without reading", async () => {
  let pulled = false;
  const stream = new ReadableStream<Uint8Array>({
    pull(c) {
      pulled = true;
      c.enqueue(new Uint8Array(10));
      c.close();
    },
  }, { highWaterMark: 0 });
  const req = post(stream, { "content-length": "5000" });
  assert.equal(await readTextCapped(req, 100), null);
  assert.equal(pulled, false);
});

test("readTextCapped stops reading a stream once it passes the cap", async () => {
  let sent = 0;
  let cancelled = false;
  const stream = new ReadableStream<Uint8Array>({
    pull(c) {
      sent += 1;
      c.enqueue(new Uint8Array(40));
      if (sent > 1000) c.close();
    },
    cancel() {
      cancelled = true;
    },
  });
  assert.equal(await readTextCapped(post(stream), 100), null);
  assert.ok(sent < 10, `read ${sent} chunks`);
  assert.equal(cancelled, true);
});
