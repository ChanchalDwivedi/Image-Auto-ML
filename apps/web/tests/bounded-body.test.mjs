import test from "node:test";
import assert from "node:assert/strict";
import { readBoundedBody } from "../src/lib/security/bounded-body.ts";

test("bounded body accepts a stream at the byte limit", async () => {
  const body = new ReadableStream({
    start(controller) {
      controller.enqueue(new TextEncoder().encode("1234"));
      controller.enqueue(new TextEncoder().encode("5678"));
      controller.close();
    },
  });
  const result = await readBoundedBody(body, 8);
  assert.equal(new TextDecoder().decode(result), "12345678");
});

test("bounded body stops and rejects an oversized chunked stream", async () => {
  let cancelled = false;
  const body = new ReadableStream({
    start(controller) {
      controller.enqueue(new Uint8Array(5));
      controller.enqueue(new Uint8Array(5));
    },
    cancel() { cancelled = true; },
  });
  const result = await readBoundedBody(body, 8);
  assert.equal(result, null);
  assert.equal(cancelled, true);
});

test("bounded body accepts an empty body", async () => {
  const result = await readBoundedBody(null, 0);
  assert.equal(result?.byteLength, 0);
});
