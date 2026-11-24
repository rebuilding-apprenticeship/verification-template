// Fixtures for tally's tests.
//
// Integration tests run against real Postgres and Redis (your codespace runs both; see the track README). Each test
// file gets its own database and Redis key prefix, and one real tally server on a free port.
// Call useTally() at the top of a test file; its fields are ready inside tests.

import { after, before } from "node:test";
import { randomBytes } from "node:crypto";
import { mkdtempSync, writeFileSync } from "node:fs";
import { createServer, type Server } from "node:http";
import { tmpdir } from "node:os";
import { join } from "node:path";

import type { FastifyInstance } from "fastify";
import { Redis } from "ioredis";
import pg from "pg";

import { createApp } from "../src/app.ts";
import * as config from "../src/config.ts";
import { connectionConfig } from "../src/db.ts";

export const PG_ADMIN = process.env.TALLY_TEST_POSTGRES ?? "postgresql://postgres:postgres@localhost:5432/postgres";
export const REDIS = process.env.TALLY_TEST_REDIS ?? "redis://localhost:6379/0";

export const TOKENS = {
  "alice-token": { owner: "alice", role: "user" },
  "bob-token": { owner: "bob", role: "user" },
  "hooked-token": { owner: "hooked", role: "user" },
  "admin-token": { owner: "ops", role: "admin" },
};

export const auth = (token: string) => ({ Authorization: `Bearer ${token}` });

function urlFor(database: string): string {
  if (!PG_ADMIN.includes("://")) return `${PG_ADMIN} dbname=${database}`;
  const u = new URL(PG_ADMIN);
  u.pathname = `/${database}`;
  return u.toString();
}

export type Received = { path: string; headers: Record<string, any>; body: any };
export type Response = { status: number; body: any; headers: Headers };

export type Tally = {
  baseUrl: string;
  settings: config.Settings;
  receiver: { received: Received[]; status: number };
  db: pg.Client;
  redis: Redis;
  request(method: string, path: string, opts?: { token?: string; json?: unknown; headers?: Record<string, string> }): Promise<Response>;
  makeAccount(token?: string, currency?: string, displayName?: string, extra?: object): Promise<string>;
  fund(accountId: string, amount: number, currency?: string): Promise<any>;
};

export function useTally(): Tally {
  const t = { receiver: { received: [] as Received[], status: 200 } } as Tally;
  const name = `tally_test_${randomBytes(4).toString("hex")}`;
  const prefix = `test-${randomBytes(4).toString("hex")}:`;
  let app: FastifyInstance;
  let hooks: Server;
  const treasury: Record<string, string> = {};

  before(async () => {
    const admin = new pg.Client(connectionConfig(PG_ADMIN));
    try {
      await admin.connect();
    } catch (e: any) {
      console.error(`Can't reach Postgres at ${PG_ADMIN}. Start them first: see the track README, or run \`python run.py doctor\`.\n${e.message}`);
      process.exit(3);
    }
    await admin.query(`CREATE DATABASE ${name}`);
    await admin.end();

    hooks = createServer((req, res) => {
      let data = "";
      req.on("data", (c) => (data += c));
      req.on("end", () => {
        t.receiver.received.push({ path: req.url!, headers: req.headers, body: JSON.parse(data || "null") });
        res.writeHead(t.receiver.status).end();
      });
    });
    await new Promise<void>((r) => hooks.listen(0, "127.0.0.1", r));
    const hook = `http://127.0.0.1:${(hooks.address() as any).port}/hooks`;

    const tokens = join(mkdtempSync(join(tmpdir(), "tally-")), "tokens.json");
    writeFileSync(tokens, JSON.stringify({ tokens: TOKENS, webhooks: { hooked: hook } }));
    Object.assign(process.env, {
      DATABASE_URL: urlFor(name), REDIS_URL: REDIS, TALLY_REDIS_PREFIX: prefix, TALLY_TOKENS_FILE: tokens,
    });
    t.settings = config.load();
    app = await createApp(t.settings);
    await app.listen({ host: "127.0.0.1", port: 0 });
    t.baseUrl = `http://127.0.0.1:${(app.server.address() as any).port}`;
    t.db = new pg.Client(connectionConfig(t.settings.databaseUrl));
    await t.db.connect();
    t.redis = new Redis(REDIS);
  });

  after(async () => {
    await app?.close();
    await t.db?.end();
    for (const key of await t.redis.keys(`${prefix}*`)) await t.redis.del(key);
    t.redis?.disconnect();
    hooks?.close();
    const admin = new pg.Client(connectionConfig(PG_ADMIN));
    await admin.connect();
    await admin.query(`DROP DATABASE IF EXISTS ${name} WITH (FORCE)`);
    await admin.end();
  });

  t.request = async (method, path, opts = {}) => {
    const headers: Record<string, string> = { ...(opts.token ? auth(opts.token) : {}), ...(opts.headers ?? {}) };
    if (opts.json !== undefined) headers["content-type"] = "application/json";
    const r = await fetch(t.baseUrl + path, {
      method, headers, body: opts.json === undefined ? undefined : JSON.stringify(opts.json),
    });
    const text = await r.text();
    return { status: r.status, body: text ? JSON.parse(text) : null, headers: r.headers };
  };

  t.makeAccount = async (token = "alice-token", currency = "USD", displayName = "Test account", extra = {}) => {
    const r = await t.request("POST", "/accounts", { token, json: { currency, display_name: displayName, ...extra } });
    if (r.status !== 201) throw new Error(`creating an account failed: ${r.status} ${JSON.stringify(r.body)}`);
    return r.body.id;
  };

  /** Money comes from one admin-owned account per currency with a large overdraft. */
  t.fund = async (accountId, amount, currency = "USD") => {
    treasury[currency] ??= await t.makeAccount("admin-token", currency, `Treasury ${currency}`, { overdraft_limit: 10 ** 11 });
    const r = await t.request("POST", "/transfers", {
      token: "admin-token", json: { from_account: treasury[currency], to_account: accountId, amount },
    });
    if (r.status !== 201) throw new Error(`funding failed: ${r.status} ${JSON.stringify(r.body)}`);
    return r.body;
  };

  return t;
}
