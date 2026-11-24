// Integration tests through the HTTP API, against real Postgres and Redis.

import { it } from "node:test";
import assert from "node:assert/strict";

import { useTally } from "./helpers.ts";

const t = useTally();

const balance = async (account: string, token: string) =>
  (await t.request("GET", `/accounts/${account}/balance`, { token })).body.balance;

it("create account", async () => {
  const r = await t.request("POST", "/accounts", { token: "alice-token", json: { currency: "EUR", display_name: "  Holiday fund " } });
  assert.equal(r.status, 201);
  assert.equal(r.body.owner, "alice");
  assert.equal(r.body.display_name, "Holiday fund");
  assert.ok(r.body.id.startsWith("acc_"));
});

it("create account needs a token", async () => {
  const r = await t.request("POST", "/accounts", { json: { currency: "EUR", display_name: "x" } });
  assert.equal(r.status, 401);
});

it("unknown currency rejected", async () => {
  const r = await t.request("POST", "/accounts", { token: "alice-token", json: { currency: "XYZ", display_name: "x" } });
  assert.equal(r.status, 400);
  assert.equal(r.body.error.code, "invalid_currency");
});

it("users cannot give themselves an overdraft", async () => {
  const r = await t.request("POST", "/accounts", { token: "alice-token", json: { currency: "USD", display_name: "x", overdraft_limit: 500 } });
  assert.equal(r.status, 403);
});

it("transfer moves money", async () => {
  const a = await t.makeAccount("alice-token");
  const b = await t.makeAccount("bob-token");
  await t.fund(a, 1000);
  const r = await t.request("POST", "/transfers", { token: "alice-token", json: { from_account: a, to_account: b, amount: 300 } });
  assert.equal(r.status, 201);
  assert.equal(await balance(a, "alice-token"), 700);
  assert.equal(await balance(b, "bob-token"), 300);
});

it("transfer rejects insufficient funds", async () => {
  const a = await t.makeAccount("alice-token");
  const b = await t.makeAccount("bob-token");
  await t.fund(a, 100);
  const r = await t.request("POST", "/transfers", { token: "alice-token", json: { from_account: a, to_account: b, amount: 101 } });
  assert.equal(r.status, 422);
  assert.equal(r.body.error.code, "insufficient_funds");
});

it("transfer currency mismatch", async () => {
  const a = await t.makeAccount("alice-token", "USD");
  const b = await t.makeAccount("bob-token", "EUR");
  await t.fund(a, 100);
  const r = await t.request("POST", "/transfers", { token: "alice-token", json: { from_account: a, to_account: b, amount: 10 } });
  assert.equal(r.status, 400);
});

it("transfer is idempotent", async () => {
  const a = await t.makeAccount("alice-token");
  const b = await t.makeAccount("bob-token");
  await t.fund(a, 1000);
  const json = { from_account: a, to_account: b, amount: 250 };
  const headers = { "Idempotency-Key": "k-1" };
  const first = await t.request("POST", "/transfers", { token: "alice-token", json, headers });
  const second = await t.request("POST", "/transfers", { token: "alice-token", json, headers });
  assert.equal(first.status, 201);
  assert.equal(second.status, 201);
  assert.equal(first.body.id, second.body.id);
  assert.equal(await balance(a, "alice-token"), 750);
});

it("cannot read someone else's balance", async () => {
  const a = await t.makeAccount("alice-token");
  const r = await t.request("GET", `/accounts/${a}/balance`, { token: "bob-token" });
  assert.equal(r.status, 403);
});

it("refund", async () => {
  const a = await t.makeAccount("alice-token");
  const b = await t.makeAccount("bob-token");
  await t.fund(a, 1000);
  const tr = (await t.request("POST", "/transfers", { token: "alice-token", json: { from_account: a, to_account: b, amount: 400 } })).body;
  const r = await t.request("POST", "/refunds", { token: "bob-token", json: { transfer_id: tr.id, amount: 150 } });
  assert.equal(r.status, 201);
  assert.equal(r.body.remaining, 250);
});

it("refund cannot exceed transfer", async () => {
  const a = await t.makeAccount("alice-token");
  const b = await t.makeAccount("bob-token");
  await t.fund(a, 1000);
  const tr = (await t.request("POST", "/transfers", { token: "alice-token", json: { from_account: a, to_account: b, amount: 400 } })).body;
  const r = await t.request("POST", "/refunds", { token: "bob-token", json: { transfer_id: tr.id, amount: 401 } });
  assert.equal(r.status, 422);
});

it("statement totals", async () => {
  const a = await t.makeAccount("alice-token");
  const b = await t.makeAccount("bob-token");
  await t.fund(a, 1000);
  await t.request("POST", "/transfers", { token: "alice-token", json: { from_account: a, to_account: b, amount: 300 } });
  const s = (await t.request("GET", `/accounts/${a}/statement`, { token: "alice-token" })).body;
  assert.equal(s.total_in, 1000);
  assert.equal(s.total_out, 300);
  assert.equal(s.closing_balance, 700);
  assert.deepEqual(s.entries.map((e: any) => e.balance_after), [1000, 700]);
});

it("statement today", async () => {
  const a = await t.makeAccount("alice-token");
  await t.fund(a, 500);
  const today = new Date().toISOString().slice(0, 10); // tally's days are UTC days
  const s = (await t.request("GET", `/accounts/${a}/statement?from=${today}`, { token: "alice-token" })).body;
  assert.equal(s.entries.length, 1);
});

it("statement rejects backwards range", async () => {
  const a = await t.makeAccount("alice-token");
  const r = await t.request("GET", `/accounts/${a}/statement?from=2026-03-02&to=2026-03-01`, { token: "alice-token" });
  assert.equal(r.status, 400);
});
