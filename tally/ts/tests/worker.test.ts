// The background worker: statements and webhook delivery.

import { it } from "node:test";
import assert from "node:assert/strict";
import { setTimeout as sleep } from "node:timers/promises";

import * as clock from "../src/clock.ts";
import { makePool } from "../src/db.ts";
import { runOnce } from "../src/worker.ts";
import { useTally } from "./helpers.ts";

const t = useTally();
const DAY = 86_400_000;

it("nightly statements generated once", async () => {
  const a = await t.makeAccount("alice-token");
  await t.fund(a, 100);
  const tomorrow = new Date(clock.now().getTime() + DAY);
  const pool = makePool(t.settings.databaseUrl, 2);
  try {
    await runOnce(pool, t.settings, tomorrow);
    await runOnce(pool, t.settings, tomorrow);
  } finally {
    await pool.end();
  }
  const { rows } = await t.db.query("SELECT body FROM statements WHERE account_id = $1", [a]);
  assert.equal(rows.length, 1);
  assert.equal(rows[0].body.closing_balance, 100);
});

it("failed webhook is retried later", async () => {
  const a = await t.makeAccount("hooked-token");
  await t.fund(a, 100);
  t.receiver.status = 500;
  const pool = makePool(t.settings.databaseUrl, 2);
  const query = "SELECT status, attempts, next_attempt_at FROM webhook_deliveries WHERE payload->'data'->>'to_account' = $1";
  try {
    const now = clock.now();
    await runOnce(pool, t.settings, now);
    const row = (await t.db.query(query, [a])).rows[0];
    assert.equal(row.status, "pending");
    assert.equal(row.attempts, 1);
    assert.ok(row.next_attempt_at > now);

    t.receiver.status = 200;
    await runOnce(pool, t.settings, new Date(now.getTime() + 5 * 60_000));
  } finally {
    t.receiver.status = 200;
    await pool.end();
  }
  const row = (await t.db.query(query, [a])).rows[0];
  assert.equal(row.status, "delivered");
});

it("background worker delivers webhooks", async () => {
  const pool = makePool(t.settings.databaseUrl, 2);
  let stopped = false;
  const loop = (async () => {
    while (!stopped) {
      await runOnce(pool, t.settings);
      await sleep(250);
    }
  })();
  try {
    const a = await t.makeAccount("hooked-token");
    const before = t.receiver.received.length;
    await t.fund(a, 100);
    await sleep(300);
    assert.equal(t.receiver.received.length, before + 1);
  } finally {
    stopped = true;
    await loop;
    await pool.end();
  }
});
