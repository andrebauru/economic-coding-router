import asyncio
import contextlib
import hmac
import json
import logging
import os
import socket
import sqlite3
import time
import uuid
from collections import deque

import httpx
import uvicorn
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse, Response, StreamingResponse
from starlette.middleware.trustedhost import TrustedHostMiddleware

from routing import Router, catalog, BAD
from storage import DATA, Store, token, VIRTUAL, upstream_key

BASE = "https://openrouter.ai/api/v1/"
INSTANCE = os.getenv("ECR_INSTANCE") or uuid.uuid4().hex
CODES = {401: "invalid_key", 402: "credits", 403: "forbidden", 404: "model",
         429: "rate", 502: "provider", 503: "provider", 504: "timeout"}
NETWORK = {"dns", "internet", "timeout"}


def failure(exc):
    if isinstance(exc, httpx.TimeoutException):
        return "timeout"
    while exc:
        if isinstance(exc, socket.gaierror):
            return "dns"
        exc = exc.__cause__
    return "internet"


def record(model, estimate, actual):
    with contextlib.closing(sqlite3.connect(DATA / "usage.db", timeout=2)) as db, db:
        db.execute("CREATE TABLE IF NOT EXISTS usage (at INTEGER, model TEXT, estimated REAL, confirmed REAL)")
        db.execute("INSERT INTO usage VALUES (unixepoch(),?,?,?)", (model, estimate, actual))


class Runtime:
    def __init__(self, client):
        self.client = client
        self.settings = Store()
        self.models = Store("models")
        self.router = Router()
        self.key = upstream_key()
        self.auth = {"Authorization": "Bearer " + self.key}
        self.local = token("continue")
        self.admin = token("admin")
        self.valid = self.connected = self.balance = self.used = None
        self.issue = "unknown" if self.key else "missing_key"
        self.last_model = self.available = None
        self.events = deque(maxlen=32)
        self.refresh = asyncio.Event()
        self.busy = False
        self.stopping = False
        self.shutdown = None
        self.last_check = 0
        self.recheck = asyncio.Event()
        self.last_catalog = 0
        for store in (self.settings, self.models):
            if store.event:
                self.notify("config", store.event)

    def notify(self, topic, message):
        self.events.append((max(time.time_ns(), self.events[-1][0] + 1 if self.events else 0), topic, message))
        logging.info("event %s", topic)

    def state(self, issue):
        online = issue not in NETWORK
        if self.connected is False and online:
            self.notify("network", "Conexão restabelecida")
        self.connected = online
        if self.issue != issue and issue:
            topic = {"invalid_key": "key", "missing_key": "key", "credits": "credits",
                     "rate": "rate", "model": "model"}.get(issue, "network" if not online else "error")
            self.notify(topic, issue)
        self.issue = issue
        if not online:
            self.recheck.set()
        if issue in NETWORK:
            self.available = None
        if issue == "invalid_key":
            self.valid = False
        if issue == "credits":
            self.balance = None

    def health(self):
        try:
            Router().choose({"messages": [{"role": "user", "content": ""}]}, self.settings.value, self.models.value)
            eligible = True
        except LookupError:
            eligible = False
        return dict(instance=INSTANCE, live=True, ready=not self.stopping, configured=bool(self.settings.value),
                    eligible=eligible, inference_ready=bool(eligible and self.key and self.valid is not False
                                                           and not self.stopping and not self.issue),
                    credential=bool(self.key), valid=self.valid, connected=self.connected,
                    issue=self.issue, model=self.last_model, available=self.available,
                    credits=None if self.balance is None else self.balance > 0,
                    updating=self.busy, catalog=len(self.models.value))

    async def update(self):
        self.busy = True
        try:
            r = await self.client.get("models", timeout=15)
            r.raise_for_status()
            rows = await asyncio.to_thread(catalog, r.json()["data"])
            old = self.models.value
            changed = any(old[k]["pricing"] != rows[k]["pricing"] for k in old.keys() & rows.keys())
            if old != rows:
                await asyncio.to_thread(self.models.save, rows)
            self.notify("prices", "Preços alterados" if changed else "Atualização de preços concluída")
            self.last_catalog = time.monotonic()
        finally:
            self.busy = False

    async def check(self):
        if not self.key:
            self.state("missing_key")
            self.connected = None
            return
        r = await self.client.get("key", headers=self.auth, timeout=10)
        if not r.is_success:
            self.state(CODES.get(r.status_code, "internal"))
            return
        self.valid = True
        self.state(self.issue if self.issue in ("model", "provider", "rate", "credits", "internal", "forbidden") else None)
        r = await self.client.get("credits", headers=self.auth, timeout=10)
        if r.is_success:
            data = r.json()["data"]
            self.used = float(data["total_usage"])
            self.balance = float(data["total_credits"]) - self.used
            if self.issue == "credits" and self.balance > 0:
                self.state(None)
        else:
            self.balance = self.used = None

    async def monitor(self):
        while True:
            manual = self.refresh.is_set()
            self.refresh.clear()
            self.recheck.clear()
            now = time.monotonic()
            for operation, due in [(self.update, not self.last_catalog or now - self.last_catalog > 21600),
                                   (self.check, True)]:
                if manual or due:
                    try:
                        await operation()
                    except httpx.HTTPStatusError as exc:
                        self.state(CODES.get(exc.response.status_code, "internal"))
                    except httpx.HTTPError as exc:
                        self.state(failure(exc))
                    except Exception as exc:
                        logging.warning("metadata %s", type(exc).__name__)
                        self.notify("error", "Falha ao atualizar metadados")
            try:
                delay = 30 if self.issue in NETWORK or not self.last_catalog else 300
                if not self.refresh.is_set():
                    self.recheck.clear()
                    await asyncio.wait_for(self.recheck.wait(), delay)
                    if not self.refresh.is_set():
                        await asyncio.sleep(2)
            except TimeoutError:
                pass

    async def watch(self):
        while True:
            await asyncio.sleep(1)
            if await asyncio.to_thread(self.settings.refresh):
                self.notify("config", self.settings.event or "Configurações aplicadas")


@contextlib.asynccontextmanager
async def lifespan(app):
    async with httpx.AsyncClient(base_url=BASE, timeout=120, trust_env=False,
                                 transport=getattr(app.state, "transport", None)) as client:
        rt = app.state.rt = Runtime(client)
        rt.shutdown = getattr(app.state, "shutdown", None)
        tasks = [asyncio.create_task(fn()) for fn in (rt.monitor, rt.watch)]
        try:
            yield
        finally:
            for task in tasks:
                task.cancel()
            await asyncio.gather(*tasks, return_exceptions=True)


app = FastAPI(lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)
app.add_middleware(TrustedHostMiddleware, allowed_hosts=["127.0.0.1", "localhost", "testserver"])


def error(code, message):
    return JSONResponse({"error": {"message": message}}, code)


@app.middleware("http")
async def auth(request, call_next):
    rt = request.app.state.rt
    path = request.url.path
    if request.headers.get("origin"):
        return error(403, "origin")
    if path.startswith(("/v1", "/internal")):
        key = rt.local if path.startswith("/v1") else rt.admin
        if not hmac.compare_digest(request.headers.get("authorization", "").encode(), ("Bearer " + key).encode()):
            return error(401, "local token")
    return await call_next(request)


@app.get("/health/live")
@app.get("/health")
@app.get("/health/ready")
@app.get("/health/upstream")
async def health(request: Request):
    info = app.state.rt.health()
    if request.url.path.endswith("/live"):
        return {"live": True, "instance": INSTANCE}
    if request.url.path.endswith("/ready") and not info["ready"]:
        return JSONResponse(info, 503)
    if request.url.path.endswith("/upstream"):
        return {k: info[k] for k in ("credential", "valid", "connected", "issue", "model", "available", "credits")}
    return info


@app.api_route("/internal/{action}", methods=["GET", "POST"])
async def control(action: str, request: Request):
    rt = app.state.rt
    if request.method == "POST":
        if action == "shutdown" and rt.shutdown:
            rt.stopping = True
            rt.shutdown()
        elif action == "refresh":
            rt.refresh.set()
            rt.recheck.set()
    return {**rt.health(), "events": list(rt.events), "used": rt.used, "balance": rt.balance}


@app.get("/v1/models")
async def models():
    return {"object": "list", "data": [
        {"id": name, "object": "model", "owned_by": "local", "created": 0}
        for name in [*VIRTUAL, "economic-router"]
    ]}


async def read_body(request):
    raw = bytearray()
    async for chunk in request.stream():
        raw.extend(chunk)
        if len(raw) > 16_777_216:
            raise ValueError()
    body = json.loads(raw)
    if isinstance(body, dict) and request.url.path == "/v1/completions":
        prompt = body.get("prompt")
        suffix = body.get("suffix", "")
        if not isinstance(prompt, str) or not isinstance(suffix, str):
            raise ValueError()
        body["messages"] = [
            {"role": "system", "content": "Return only the missing code. No explanation or Markdown fences."},
            {"role": "user", "content": prompt + ("<INSERT_HERE>" + suffix if suffix else "")}]
    if not isinstance(body, dict) or not isinstance(body.get("messages"), list) or not body["messages"]:
        raise ValueError()
    for m in body["messages"]:
        if not isinstance(m, dict) or not isinstance(m.get("role"), str):
            raise ValueError()
        if isinstance(m.get("content"), list) and not all(isinstance(p, dict) for p in m["content"]):
            raise ValueError()
    for key in ("max_tokens", "max_completion_tokens"):
        if key in body and (type(body[key]) != int or not 0 < body[key] <= 10000000):
            raise ValueError()
    if type(body.get("stream", False)) != bool or body.get("n", 1) != 1:
        raise ValueError()
    keep = {"model", "messages", "stream", "tools", "tool_choice", "functions", "function_call", "parallel_tool_calls",
            "temperature", "top_p", "top_k", "stop", "seed", "frequency_penalty", "presence_penalty",
            "max_tokens", "max_completion_tokens", "response_format", "reasoning", "reasoning_effort",
            "logit_bias", "logprobs", "top_logprobs", "stream_options", "user", "min_p", "repetition_penalty"}
    return {k: v for k, v in body.items() if k in keep}


def cost(data):
    usage = data.get("usage") or {}
    value = usage.get("cost") if isinstance(usage, dict) else None
    return value if type(value) in (int, float) and value >= 0 else None


async def finish(response, model, estimate, actual):
    await response.aclose()
    try:
        await asyncio.to_thread(record, model, estimate, actual)
    except sqlite3.Error:
        logging.warning("usage unavailable")


def completion(data):
    data["object"] = "text_completion"
    for choice in data.get("choices", []):
        message = choice.pop("delta", None) or choice.pop("message", None) or {}
        choice["text"] = message.get("content") or ""
    return data


async def stream(response, rt, model, estimate, legacy=False):
    actual = None
    try:
        async for line in response.aiter_lines():
            if line.startswith("data:"):
                try:
                    data = json.loads(line[5:])
                    if isinstance(data, dict):
                        if data.get("error"):
                            rt.state("provider")
                            rt.available = False
                        if legacy:
                            line = "data: " + json.dumps(completion(data))
                        amount = cost(data)
                        if amount is not None:
                            actual = amount
                except ValueError:
                    pass
            yield (line + "\n").encode()
    except httpx.HTTPError as exc:
        rt.state(failure(exc))
        yield b'data: {"error":{"message":"upstream disconnected"}}\n\n'
    finally:
        await asyncio.shield(finish(response, model, estimate, actual))


@app.post("/v1/completions")
@app.post("/v1/chat/completions")
async def chat(request: Request):
    rt = app.state.rt
    if rt.stopping or not rt.key:
        return error(503, "stopping" if rt.stopping else "missing_key")
    if request.headers.get("content-type", "").split(";")[0].lower() != "application/json":
        return error(415, "JSON")
    legacy = request.url.path == "/v1/completions"
    cfg = rt.settings.value
    if legacy:
        cfg = dict(cfg, active="AUTO FREE")
    try:
        body = await read_body(request)
        requested = body.pop("model", "economic-router")
        if not legacy and requested in VIRTUAL:
            cfg = dict(cfg, active=VIRTUAL[requested])
        model, estimate, _, _ = rt.router.choose(body, cfg, rt.models.value, request.headers.get("x-session-id", ""))
        body["model"] = model
        body["provider"] = {"allow_fallbacks": False, "require_parameters": True}
        if cfg["providers"]:
            body["provider"]["only"] = cfg["providers"]
        req = rt.client.build_request("POST", "chat/completions", json=body, headers=rt.auth)
    except (TypeError, ValueError, RecursionError):
        return error(400, "invalid request")
    except LookupError:
        rt.notify("model", "Nenhum modelo autorizado compatível")
        return error(503, "no compatible approved model")
    rt.last_model = model
    rt.available = None
    try:
        pending = asyncio.create_task(rt.client.send(req, stream=True))
        try:
            while not pending.done():
                await asyncio.wait([pending], timeout=.25)
                if not pending.done() and await request.is_disconnected():
                    return Response(status_code=499)
            response = pending.result()
        finally:
            if not pending.done():
                pending.cancel()
                await asyncio.gather(pending, return_exceptions=True)
        if not response.is_success:
            await response.aclose()
            code = response.status_code
            issue = CODES.get(code, "internal" if code >= 500 else "request")
            rt.state(issue)
            if issue in BAD:
                rt.available = False
                rt.router.failed[model] = time.monotonic() + 120
            return error(code, issue)
        rt.valid = rt.available = True
        rt.state(None)
        if body.get("stream"):
            return StreamingResponse(stream(response, rt, model, estimate, legacy), media_type="text/event-stream")
        actual = None
        try:
            raw = await response.aread()
            with contextlib.suppress(ValueError, AttributeError):
                actual = cost(response.json())
                if legacy:
                    return JSONResponse(completion(response.json()))
            return Response(raw, media_type="application/json")
        finally:
            await finish(response, model, estimate, actual)
    except httpx.HTTPError as exc:
        rt.state(failure(exc))
        return error(502, rt.issue)


def run():
    grace = Store().value["grace"]
    server = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=8000, log_config=None,
                            access_log=False, timeout_graceful_shutdown=grace, ws="none"))
    app.state.shutdown = lambda: setattr(server, "should_exit", True)
    server.run()


if __name__ == "__main__":
    from logging.handlers import RotatingFileHandler
    logging.basicConfig(handlers=[RotatingFileHandler(DATA / "server.log", maxBytes=1000000,
                                                      backupCount=2, encoding="utf8")], level=logging.INFO)
    logging.getLogger("httpx").disabled = True
    run()
