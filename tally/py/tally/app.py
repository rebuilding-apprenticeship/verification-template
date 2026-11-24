"""The HTTP API."""

from __future__ import annotations

import logging
from contextlib import asynccontextmanager
from datetime import timedelta
from typing import Any

import redis
from fastapi import Body, Depends, FastAPI, Header, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from . import accounts, clock, config, db, idempotency, ledger, refunds, transfers
from .auth import Directory, Principal, require_owner
from .cache import BalanceCache, RateLimiter
from .errors import ApiError, bad_request
from .statements import build_statement

log = logging.getLogger("tally.api")

DEFAULT_STATEMENT_DAYS = 30


def create_app(settings: config.Settings | None = None) -> FastAPI:
    settings = settings or config.load()

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        db.migrate(settings.database_url)
        app.state.pool = db.make_pool(settings.database_url)
        client = redis.Redis.from_url(settings.redis_url, decode_responses=True)
        app.state.cache = BalanceCache(client, settings.redis_prefix, settings.balance_ttl_seconds)
        app.state.limiter = RateLimiter(client, settings.redis_prefix, settings.rate_limit_per_minute)
        app.state.directory = Directory.from_file(settings.tokens_file)
        yield
        app.state.pool.close()
        client.close()

    app = FastAPI(title="tally", version="1.0.0", lifespan=lifespan)

    @app.exception_handler(ApiError)
    async def api_error(request: Request, exc: ApiError):
        headers = {"Retry-After": str(exc.retry_after)} if getattr(exc, "retry_after", None) else None
        return JSONResponse(exc.body(), status_code=exc.status, headers=headers)

    @app.exception_handler(RequestValidationError)
    async def invalid_body(request: Request, exc: RequestValidationError):
        return JSONResponse(bad_request("invalid_request", "the request body must be a JSON object").body(), status_code=400)

    def principal(request: Request, authorization: str | None = Header(default=None)) -> Principal:
        who = request.app.state.directory.authenticate(authorization)
        allowed, reset = request.app.state.limiter.allow(who.owner)
        if not allowed:
            err = ApiError(429, "rate_limited", "too many requests; slow down")
            err.retry_after = reset
            raise err
        return who

    def body(payload: Any) -> dict:
        if not isinstance(payload, dict):
            raise bad_request("invalid_request", "the request body must be a JSON object")
        return payload

    def idempotent(request: Request, who: Principal, key: str | None, payload: dict, action) -> JSONResponse:
        """Run action(conn, now) in one transaction, remembering its response under the key."""
        key = idempotency.check_key(key)
        now = clock.now()
        with request.app.state.pool.connection() as conn:
            with conn.transaction():
                if key is not None:
                    stored = idempotency.claim(conn, who.owner, key, idempotency.request_hash(request.url.path, payload), now)
                    if stored is not None:
                        return JSONResponse(stored[1], status_code=stored[0], headers={"Idempotent-Replayed": "true"})
                result, touched = action(conn, now)
                if key is not None:
                    idempotency.record(conn, who.owner, key, 201, result)
        request.app.state.cache.invalidate(*touched)
        return JSONResponse(result, status_code=201)

    @app.get("/healthz")
    def healthz():
        return {"ok": True}

    @app.post("/accounts", status_code=201)
    def create_account(request: Request, payload: Any = Body(default=None), who: Principal = Depends(principal)):
        with request.app.state.pool.connection() as conn:
            return accounts.create_account(conn, who, body(payload), clock.now())

    @app.get("/accounts/{account_id}/balance")
    def get_balance(account_id: str, request: Request, who: Principal = Depends(principal)):
        with request.app.state.pool.connection() as conn:
            account = accounts.get_account(conn, account_id)
            require_owner(who, account)
            cache: BalanceCache = request.app.state.cache
            balance = cache.get(account_id)
            if balance is None:
                balance = ledger.balance(conn, account_id)
                cache.put(account_id, balance)
        return {"account_id": account_id, "currency": account["currency"], "balance": balance, "as_of": clock.iso(clock.now())}

    @app.get("/accounts/{account_id}/statement")
    def get_statement(account_id: str, request: Request, who: Principal = Depends(principal)):
        params = request.query_params
        try:
            end = clock.parse_instant(params["to"]) if "to" in params else clock.now()
            start = clock.parse_instant(params["from"]) if "from" in params else end - timedelta(days=DEFAULT_STATEMENT_DAYS)
        except ValueError:
            raise bad_request("invalid_range", "from and to must be dates (2026-11-16) or timestamps with an offset")
        if start > end:
            raise bad_request("invalid_range", "from must not be after to")
        with request.app.state.pool.connection() as conn:
            account = accounts.get_account(conn, account_id)
            require_owner(who, account)
            return build_statement(conn, account, start, end)

    @app.post("/transfers")
    def create_transfer(request: Request, payload: Any = Body(default=None), who: Principal = Depends(principal),
                        idempotency_key: str | None = Header(default=None)):
        payload = body(payload)
        directory = request.app.state.directory

        def action(conn, now):
            t = transfers.create_transfer(conn, who, payload, now, directory)
            return t, (t["from_account"], t["to_account"])

        return idempotent(request, who, idempotency_key, payload, action)

    @app.post("/refunds")
    def create_refund(request: Request, payload: Any = Body(default=None), who: Principal = Depends(principal),
                      idempotency_key: str | None = Header(default=None)):
        payload = body(payload)
        directory = request.app.state.directory

        def action(conn, now):
            r = refunds.create_refund(conn, who, payload, now, directory)
            row = conn.execute("SELECT from_account, to_account FROM transfers WHERE id = %s", (r["id"],)).fetchone()
            return r, (row["from_account"], row["to_account"])

        return idempotent(request, who, idempotency_key, payload, action)

    return app
