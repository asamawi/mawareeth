import assert from "node:assert/strict";
import { afterEach, test } from "node:test";

import { fetchFreeLimit } from "./public-api.ts";

const original = globalThis.fetch;
afterEach(() => { globalThis.fetch = original; });

function answer(make: () => Response | Promise<Response>): string[] {
  const asked: string[] = [];
  globalThis.fetch = (async (input: RequestInfo | URL) => {
    asked.push(String(input));
    return make();
  }) as typeof fetch;
  return asked;
}

const load = () => fetchFreeLimit(new AbortController().signal);

test("the limit the server answers is returned, from one GET to the internal endpoint", async () => {
  for (const limit of [60, 25]) {
    const asked = answer(() => Response.json({ free_per_ip_per_hour: limit }));
    assert.equal(await load(), limit);
    assert.deepEqual(asked, ["/api/v1/public-api/"]);
  }
});

test("a failure or a value that is not a whole number of at least 1 is null, asked once", async () => {
  const bodies = [{}, { free_per_ip_per_hour: 0 }, { free_per_ip_per_hour: 2.5 }, { free_per_ip_per_hour: "60" }, { free_per_ip_per_hour: 2 ** 53 }, null];
  const answers = [
    ...bodies.map((body) => () => Response.json(body)),
    () => new Response("no", { status: 503 }),
    () => Response.json({ free_per_ip_per_hour: 60 }, { status: 503 }),
    () => new Response("<html>", { status: 200 }),
    () => Promise.reject(new TypeError("offline")),
  ];
  for (const make of answers) {
    const asked = answer(make);
    assert.equal(await load(), null);
    assert.equal(asked.length, 1);
  }
});

test("a slow answer is given up on", async () => {
  globalThis.fetch = ((_input: RequestInfo | URL, init?: RequestInit) =>
    new Promise((_resolve, reject) => {
      init?.signal?.addEventListener("abort", () => reject(new DOMException("aborted", "AbortError")));
    })) as typeof fetch;
  assert.equal(await fetchFreeLimit(new AbortController().signal, 5), null);
});
