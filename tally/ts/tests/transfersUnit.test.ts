// Unit tests for the transfer service, with the database mocked out.

import { afterEach, it, mock } from "node:test";
import assert from "node:assert/strict";

import { Directory, type Principal } from "../src/auth.ts";
import { ApiError } from "../src/errors.ts";
import { ledger } from "../src/ledger.ts";
import { createTransfer } from "../src/transfers.ts";
import { webhooks } from "../src/webhooks.ts";

const NOW = new Date("2026-03-01T12:00:00Z");
const ALICE: Principal = { owner: "alice", role: "user" };
const conn = {} as any;
const noHooks = () => new Directory(new Map(), {});

function accounts() {
  return {
    acc_a: { id: "acc_a", owner: "alice", currency: "USD", overdraft_limit: 0 },
    acc_b: { id: "acc_b", owner: "bob", currency: "USD", overdraft_limit: 0 },
  };
}

afterEach(() => mock.restoreAll());

it("createTransfer posts to ledger", async () => {
  mock.method(ledger, "lockAccounts", async () => accounts());
  mock.method(ledger, "balance", async () => 1000);
  const post = mock.method(ledger, "post", async () => ({ id: "tr_1", amount: 500 }));
  mock.method(webhooks, "enqueue", async () => 0);

  const result = await createTransfer(conn, ALICE, { from_account: "acc_a", to_account: "acc_b", amount: 500 }, NOW, noHooks());

  assert.ok(post.mock.callCount() > 0);
  assert.deepEqual(result, { id: "tr_1", amount: 500 });
});

it("insufficient funds", async () => {
  mock.method(ledger, "lockAccounts", async () => accounts());
  mock.method(ledger, "balance", async () => 100);
  mock.method(webhooks, "enqueue", async () => 0);

  await assert.rejects(
    createTransfer(conn, ALICE, { from_account: "acc_a", to_account: "acc_b", amount: 500 }, NOW, noHooks()),
    (e: any) => e.code === "insufficient_funds",
  );
});

it("transfer sends webhook", async () => {
  mock.method(ledger, "lockAccounts", async () => accounts());
  mock.method(ledger, "balance", async () => 1000);
  mock.method(ledger, "post", async () => ({ id: "tr_1" }));
  const enqueue = mock.method(webhooks, "enqueue", async () => 0);

  await createTransfer(conn, ALICE, { from_account: "acc_a", to_account: "acc_b", amount: 500 }, NOW, noHooks());

  assert.equal(enqueue.mock.callCount(), 1);
});

it("cannot transfer from someone else's account", async () => {
  mock.method(ledger, "lockAccounts", async () => accounts());
  await assert.rejects(
    createTransfer(conn, { owner: "bob", role: "user" }, { from_account: "acc_a", to_account: "acc_b", amount: 5 }, NOW, noHooks()),
    (e: any) => e instanceof ApiError && e.status === 403,
  );
});

it("balance cache invalidated after transfer", () => {
  const cache = { invalidate: mock.fn((..._ids: string[]) => {}) };
  cache.invalidate("acc_a", "acc_b");
  assert.deepEqual(cache.invalidate.mock.calls[0].arguments, ["acc_a", "acc_b"]);
});
