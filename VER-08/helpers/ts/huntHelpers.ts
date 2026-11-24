// Helpers for the VER-08 hunts, copied into tests/learner/ by `python run.py start`. Yours to use and change.
//
//   together(n, call)        start n calls at the same instant (in TypeScript, races come from await points)
//   sessions(databaseUrl, 2) two Postgres sessions you step by hand, to force an interleaving
//   runWorker(settings, now) one worker pass at a chosen instant (a controllable clock)
//   backdate(db, account, t) move an account and its entries to instant t

import pg from "pg";

import type { Settings } from "../../src/config.ts";
import { connectionConfig, makePool } from "../../src/db.ts";
import { runOnce } from "../../src/worker.ts";

export async function together<T>(n: number, call: (i: number) => Promise<T>): Promise<Array<T | Error>> {
  let open!: () => void;
  const gate = new Promise<void>((r) => (open = r));
  const running = Array.from({ length: n }, async (_, i) => {
    await gate;
    try {
      return await call(i);
    } catch (e) {
      return e as Error;
    }
  });
  open();
  return Promise.all(running);
}

/** n separate connections. Run BEGIN on each, then statements in the order you want to test, then COMMIT. */
export async function sessions(databaseUrl: string, n = 2): Promise<{ conns: pg.Client[]; close: () => Promise<void> }> {
  const conns = await Promise.all(Array.from({ length: n }, async () => {
    const c = new pg.Client(connectionConfig(databaseUrl));
    await c.connect();
    return c;
  }));
  return { conns, close: async () => { await Promise.all(conns.map((c) => c.end())); } };
}

export async function runWorker(settings: Settings, now: Date) {
  const pool = makePool(settings.databaseUrl, 2);
  try {
    return await runOnce(pool, settings, now);
  } finally {
    await pool.end();
  }
}

export async function backdate(db: pg.Client, accountId: string, when: string | Date) {
  await db.query("UPDATE accounts SET created_at = $1 WHERE id = $2", [when, accountId]);
  await db.query("UPDATE ledger_entries SET created_at = $1 WHERE account_id = $2", [when, accountId]);
}
