// The HTTP API.

import Fastify, { type FastifyInstance, type FastifyReply, type FastifyRequest } from "fastify";
import { Redis } from "ioredis";
import type pg from "pg";

import * as accounts from "./accounts.ts";
import { Directory, requireOwner, type Principal } from "./auth.ts";
import { BalanceCache, RateLimiter } from "./cache.ts";
import * as clock from "./clock.ts";
import * as config from "./config.ts";
import * as db from "./db.ts";
import { ApiError, badRequest } from "./errors.ts";
import * as idempotency from "./idempotency.ts";
import { ledger } from "./ledger.ts";
import { logger } from "./log.ts";
import * as refunds from "./refunds.ts";
import { buildStatement } from "./statements.ts";
import * as transfers from "./transfers.ts";

const log = logger("tally.api");

export const DEFAULT_STATEMENT_DAYS = 30;

type Action = (conn: pg.PoolClient, now: Date) => Promise<[object, string[]]>;

export async function createApp(settings: config.Settings = config.load()): Promise<FastifyInstance> {
  await db.migrate(settings.databaseUrl);
  const pool = db.makePool(settings.databaseUrl);
  const client = new Redis(settings.redisUrl);
  const cache = new BalanceCache(client, settings.redisPrefix, settings.balanceTtlSeconds);
  const limiter = new RateLimiter(client, settings.redisPrefix, settings.rateLimitPerMinute);
  const directory = Directory.fromFile(settings.tokensFile);

  const app = Fastify({ logger: false });
  app.addHook("onClose", async () => {
    await pool.end();
    client.disconnect();
  });

  app.setErrorHandler((err: any, request, reply) => {
    if (err instanceof ApiError) {
      if (err.retryAfter) reply.header("Retry-After", String(err.retryAfter));
      return reply.code(err.status).send(err.body());
    }
    if (err.statusCode && err.statusCode >= 400 && err.statusCode < 500) {
      return reply.code(400).send(badRequest("invalid_request", "the request body must be a JSON object").body());
    }
    log.error(`${request.method} ${request.url} failed: ${err?.stack ?? err}`);
    return reply.code(500).send({ error: { code: "internal", message: "internal error" } });
  });

  async function principal(request: FastifyRequest): Promise<Principal> {
    const who = directory.authenticate(request.headers.authorization);
    const [allowed, reset] = await limiter.allow(who.owner);
    if (!allowed) {
      const err = new ApiError(429, "rate_limited", "too many requests; slow down");
      err.retryAfter = reset;
      throw err;
    }
    return who;
  }

  function body(payload: unknown): Record<string, any> {
    if (!payload || typeof payload !== "object" || Array.isArray(payload)) {
      throw badRequest("invalid_request", "the request body must be a JSON object");
    }
    return payload as Record<string, any>;
  }

  /** Run action(conn, now) in one transaction, remembering its response under the key. */
  async function idempotent(request: FastifyRequest, reply: FastifyReply, who: Principal, payload: object, action: Action) {
    const header = request.headers["idempotency-key"];
    const key = idempotency.checkKey(Array.isArray(header) ? header[0] : header);
    const now = clock.now();
    const outcome = await db.transaction(pool, async (conn) => {
      if (key !== null) {
        const path = request.url.split("?")[0];
        const stored = await idempotency.claim(conn, who.owner, key, idempotency.requestHash(path, payload), now);
        if (stored !== null) return { replay: stored };
      }
      const [result, touched] = await action(conn, now);
      if (key !== null) await idempotency.record(conn, who.owner, key, 201, result);
      return { result, touched };
    });
    if ("replay" in outcome) {
      const [status, stored] = outcome.replay!;
      return reply.code(status).header("Idempotent-Replayed", "true").send(stored);
    }
    await cache.invalidate(...outcome.touched!);
    return reply.code(201).send(outcome.result);
  }

  app.get("/healthz", async () => ({ ok: true }));

  app.post("/accounts", async (request, reply) => {
    const who = await principal(request);
    const account = await accounts.createAccount(pool, who, body(request.body), clock.now());
    return reply.code(201).send(account);
  });

  app.get<{ Params: { id: string } }>("/accounts/:id/balance", async (request) => {
    const who = await principal(request);
    const accountId = request.params.id;
    const account = await accounts.getAccount(pool, accountId);
    requireOwner(who, account);
    let balance = await cache.get(accountId);
    if (balance === null) {
      balance = await ledger.balance(pool, accountId);
      await cache.put(accountId, balance);
    }
    return { account_id: accountId, currency: account.currency, balance, as_of: clock.iso(clock.now()) };
  });

  app.get<{ Params: { id: string }; Querystring: Record<string, string> }>("/accounts/:id/statement", async (request) => {
    const who = await principal(request);
    const params = request.query;
    let start: Date;
    let end: Date;
    try {
      end = "to" in params ? clock.parseInstant(params.to) : clock.now();
      start = "from" in params ? clock.parseInstant(params.from) : new Date(end.getTime() - DEFAULT_STATEMENT_DAYS * 86_400_000);
    } catch {
      throw badRequest("invalid_range", "from and to must be dates (2026-11-16) or timestamps with an offset");
    }
    if (start > end) throw badRequest("invalid_range", "from must not be after to");
    const account = await accounts.getAccount(pool, request.params.id);
    requireOwner(who, account);
    return buildStatement(pool, account, start, end);
  });

  app.post("/transfers", async (request, reply) => {
    const who = await principal(request);
    const payload = body(request.body);
    return idempotent(request, reply, who, payload, async (conn, now) => {
      const t = await transfers.createTransfer(conn, who, payload, now, directory);
      return [t, [t.from_account, t.to_account]];
    });
  });

  app.post("/refunds", async (request, reply) => {
    const who = await principal(request);
    const payload = body(request.body);
    return idempotent(request, reply, who, payload, async (conn, now) => {
      const r = await refunds.createRefund(conn, who, payload, now, directory);
      const row = (await conn.query("SELECT from_account, to_account FROM transfers WHERE id = $1", [r.id])).rows[0];
      return [r, [row.from_account, row.to_account]];
    });
  });

  return app;
}
