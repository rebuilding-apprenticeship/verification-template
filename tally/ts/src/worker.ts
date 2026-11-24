// The background worker: nightly statements and webhook delivery.
//
// `main.ts worker` loops forever; `main.ts worker --once [--now <instant>]` does one
// pass and prints what it did, which is how tests drive it.

import type pg from "pg";

import * as clock from "./clock.ts";
import type { Settings } from "./config.ts";
import { logger } from "./log.ts";
import { buildStatement } from "./statements.ts";
import { webhooks } from "./webhooks.ts";

const log = logger("tally.worker");

/** The previous whole UTC day. */
export function statementPeriod(now: Date): [Date, Date] {
  const end = new Date(Date.UTC(now.getUTCFullYear(), now.getUTCMonth(), now.getUTCDate()));
  return [new Date(end.getTime() - 86_400_000), end];
}

export async function generateStatements(pool: pg.Pool, now: Date): Promise<number> {
  const [start, end] = statementPeriod(now);
  let made = 0;
  const { rows: accounts } = await pool.query(
    "SELECT a.* FROM accounts a WHERE a.created_at < $1 AND NOT EXISTS " +
      "(SELECT 1 FROM statements s WHERE s.account_id = a.id AND s.period_start = $2) ORDER BY a.id",
    [end, start],
  );
  for (const account of accounts) {
    const body = await buildStatement(pool, account, start, end);
    const { rows } = await pool.query(
      "INSERT INTO statements (account_id, period_start, period_end, body, generated_at) " +
        "VALUES ($1, $2, $3, $4, $5) ON CONFLICT DO NOTHING RETURNING account_id",
      [account.id, start, end, JSON.stringify(body), clock.now()],
    );
    made += rows.length;
  }
  return made;
}

export async function runOnce(pool: pg.Pool, settings: Settings, now?: Date) {
  now = now ?? clock.now();
  const summary = { statements: await generateStatements(pool, now) };
  return { ...summary, ...(await webhooks.deliverDue(pool, now, settings.webhookTimeoutSeconds)) };
}

export async function runForever(pool: pg.Pool, settings: Settings, interval = 5): Promise<never> {
  for (;;) {
    try {
      const summary = await runOnce(pool, settings);
      if (Object.values(summary).some((v) => v)) log.info(`worker pass: ${JSON.stringify(summary)}`);
    } catch (e: any) {
      log.error(`worker pass failed: ${e?.stack ?? e}`);
    }
    await new Promise((r) => setTimeout(r, interval * 1000));
  }
}
