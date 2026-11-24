// Overdraft protection must hold when transfers race each other.

import { it } from "node:test";
import assert from "node:assert/strict";

import { useTally } from "./helpers.ts";
import { runTogether } from "./support/concurrency.ts";

const t = useTally();

it("concurrent transfers cannot overdraw", async () => {
  const a = await t.makeAccount("alice-token");
  const b = await t.makeAccount("bob-token");
  await t.fund(a, 1000);

  const spend = async () =>
    (await t.request("POST", "/transfers", { token: "alice-token", json: { from_account: a, to_account: b, amount: 100 } })).status;

  const statuses = await runTogether(Array(20).fill(spend));

  assert.equal(statuses.filter((s) => s === 201).length, 10);
  assert.equal(statuses.filter((s) => s === 422).length, 10);
  assert.equal((await t.request("GET", `/accounts/${a}/balance`, { token: "alice-token" })).body.balance, 0);
});
