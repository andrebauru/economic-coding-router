import asyncio
import contextlib
import hmac
import json
import logging
import os
import re
import socket
import sqlite3
import time
import uuid
from collections import defaultdict, deque
from decimal import Decimal, InvalidOperation
from filelock import Timeout

import httpx
import uvicorn
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse, Response, StreamingResponse
from starlette.middleware.trustedhost import TrustedHostMiddleware

from routing import Router, catalog, catalog_prices, within_rates, BAD
from storage import DATA, Store, token, VIRTUAL, upstream_key

from usage import migrate, project_at_dispatch, scope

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


def record(model, estimate, actual, stats):
    path = DATA / "usage.db"
    estimated_usd = stats.get("estimated_usd")
    if estimated_usd is None and estimate is not None:
        estimated_usd = str(estimate)
    with contextlib.closing(sqlite3.connect(path, timeout=2)) as db, db:
        if not db.execute("SELECT 1 FROM sqlite_master WHERE name='usage_metadata_v1'").fetchone():
            migrate(path)
        db.execute("""CREATE TABLE IF NOT EXISTS response_stats
            (usage_id INTEGER PRIMARY KEY, profile TEXT, task TEXT, language TEXT, served TEXT,
             input_tokens INTEGER, output_tokens INTEGER, elapsed_ms INTEGER, finish TEXT)""")
        db.execute("""CREATE TABLE IF NOT EXISTS decisions_v1
            (usage_id INTEGER PRIMARY KEY, category TEXT, complexity TEXT, reason TEXT)""")
        row = db.execute("INSERT INTO usage VALUES (unixepoch(),?,?,?)",
                         (model, estimate, float(actual) if actual is not None else None))
        db.execute("INSERT INTO usage_metadata_v1 VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)", (
            row.lastrowid, stats.get("scope"), stats.get("project"), stats.get("generation"),
            stats.get("provider"), stats.get("total_tokens"), stats.get("cache_read"),
            stats.get("cache_write"), stats.get("reasoning"),
            estimated_usd, str(actual) if actual is not None else None,
            stats.get("rate_class"), stats.get("inference_ms")))
        db.execute("INSERT INTO decisions_v1 VALUES (?,?,?,?)",
                   (row.lastrowid, stats.get("category"), stats.get("level"), stats.get("reason")))
        db.execute("INSERT INTO response_stats VALUES (?,?,?,?,?,?,?,?,?)",
                   (row.lastrowid, stats["profile"], stats["task"], stats["language"], stats.get("served"),
                    stats.get("prompt_tokens"), stats.get("completion_tokens"),
                    stats.get("elapsed_ms", int((time.monotonic()-stats["start"])*1000)), stats.get("finish")))


def recent_operations():
    path = DATA / "usage.db"
    result = defaultdict(list)
    if not path.is_file():
        return result
    try:
        with contextlib.closing(sqlite3.connect(path.as_uri() + "?mode=ro", uri=True, timeout=2)) as db:
            rows = db.execute("""
                WITH recent AS (
                    SELECT rowid, model, confirmed FROM usage ORDER BY rowid DESC LIMIT 4096
                )
                SELECT model, task, language, finish, elapsed_ms, confirmed
                FROM recent JOIN response_stats ON recent.rowid = usage_id
            """)
            for model, task, language, finish, elapsed, charged in rows:
                delivered = finish in ("stop", "tool_calls", "function_call")
                failed = finish in ("length", "error", "transport", "HTTP 404", "HTTP 429",
                                    "HTTP 500", "HTTP 502", "HTTP 503", "HTTP 504")
                if (delivered or failed) and isinstance(elapsed, (int, float)) and elapsed >= 0:
                    observation = (delivered, elapsed / 1000, charged)
                    result[model, task, language].append(observation)
                    result[model, None, None].append(observation)
    except sqlite3.Error:
        return {}
    return result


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
        self.scoped_endpoints = {}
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
                self.scoped_endpoints.clear()
            added, removed = len(rows.keys() - old.keys()), len(old.keys() - rows.keys())
            message = "Preços alterados" if changed else "Atualização de preços concluída"
            if added or removed:
                message += f" · {added} novos · {removed} removidos"
            self.notify("prices", message)
            self.last_catalog = time.monotonic()
        finally:
            self.busy = False

    async def economic_providers(self, model, price, configured):
        if any(part in (".", "..") for part in model.split("/")):
            return []
        now = time.monotonic()
        expires, endpoints = self.scoped_endpoints.get(model, (0, []))
        if now >= expires:
            reply = await self.client.get(f"models/{model}/endpoints", timeout=10)
            reply.raise_for_status()
            endpoints = []
            for endpoint in reply.json()["data"]["endpoints"]:
                try:
                    tag = endpoint["tag"]
                    if isinstance(tag, str) and tag:
                        endpoints.append((tag, catalog_prices(endpoint["pricing"])))
                except (AttributeError, KeyError, TypeError, ValueError):
                    continue
            if len(self.scoped_endpoints) >= 256:
                self.scoped_endpoints.pop(next(iter(self.scoped_endpoints)))
            self.scoped_endpoints[model] = (now + 60, endpoints)
        return [tag for tag, rates in endpoints if within_rates(rates, price)
                and (not configured or any(tag == value or tag.startswith(value + "/") for value in configured))]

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
        next_history = 0
        while True:
            await asyncio.sleep(1)
            if await asyncio.to_thread(self.settings.refresh):
                self.notify("config", self.settings.event or "Configurações aplicadas")
            if time.monotonic() >= next_history:
                self.router.operations = await asyncio.to_thread(recent_operations)
                next_history = time.monotonic() + 60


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
    if type(value) not in (int, float, Decimal):
        return None
    try:
        amount = Decimal(str(value))
        if amount.is_finite() and 0 <= amount <= 10**9 and abs(amount.as_tuple().exponent) <= 100:
            return amount
    except InvalidOperation:
        pass
    return None


def serial_tools(data):
    # A client that explicitly disables parallel calls can receive only index zero.
    changed = False
    for choice in data.get("choices") or []:
        message = choice.get("delta") or choice.get("message") or {}
        calls = message.get("tool_calls")
        if calls:
            retained = [call for i, call in enumerate(calls) if call.get("index", i) == 0]
            if len(retained) != len(calls):
                message["tool_calls"] = retained
                changed = True
    return changed


def observe(stats, data):
    if not isinstance(data, dict):
        return
    generation = data.get("id")
    if isinstance(generation, str) and generation.startswith("gen-"):
        stats["generation"] = scope(generation)
    provider = data.get("provider")
    if isinstance(provider, str) and provider.isprintable() and 0 < len(provider) <= 80:
        stats["provider"] = provider
    name = data.get("model")
    if isinstance(name, str) and len(name) <= 160 and re.fullmatch(r"[\w.-]+/[\w.:-]+", name, re.ASCII):
        stats["served"] = name
    usage = data.get("usage")
    if isinstance(usage, dict):
        for field in ("prompt_tokens", "completion_tokens", "total_tokens"):
            n = usage.get(field)
            if type(n) is int and 0 <= n <= 10**9:
                stats[field] = n
        for group, field, target in (
            ("prompt_tokens_details", "cached_tokens", "cache_read"),
            ("prompt_tokens_details", "cache_write_tokens", "cache_write"),
            ("completion_tokens_details", "reasoning_tokens", "reasoning"),
        ):
            details = usage.get(group)
            n = details.get(field) if isinstance(details, dict) else None
            if type(n) is int and 0 <= n <= 10**9:
                stats[target] = n
    choices = data.get("choices")
    if isinstance(choices, list) and choices and isinstance(choices[0], dict):
        choice = choices[0]
        message = choice.get("delta") or choice.get("message")
        if isinstance(message, dict) and (message.get("content") or message.get("tool_calls") or message.get("function_call")):
            stats["delivered_payload"] = True
        reason = choice.get("finish_reason")
        if reason in ("stop", "length", "tool_calls", "error", "content_filter", "function_call"):
            stats["finish"] = reason


async def save_result(model, estimate, actual, stats):
    if stats.get("recorded"):
        return
    stats["recorded"] = True
    ended = time.monotonic()
    stats["elapsed_ms"] = int((ended - stats["start"]) * 1000)
    if "inference_start" in stats:
        stats["inference_ms"] = int((ended - stats["inference_start"]) * 1000)
    try:
        await asyncio.to_thread(record, model, estimate, actual, stats)
    except (sqlite3.Error, OSError, Timeout):
        logging.warning("usage unavailable")


async def finish(response, model, estimate, actual, stats):
    try:
        await response.aclose()
    finally:
        await save_result(model, estimate, actual, stats)


class StopFilter:
    """Hold only ambiguous suffixes. Keep reading usage after a local match."""
    def __init__(self, stops):
        if isinstance(stops, str):
            stops = [stops]
        if (not isinstance(stops, list) or len(stops) > 64
                or any(not isinstance(t, str) or not 0 < len(t) <= 256 for t in stops)):
            raise ValueError("stop")
        self.stops = stops
        self.pending = ""
        self.stopped = False
        self.prefixes = {t[:i] for t in stops for i in range(1, len(t))}
        self.limit = max(map(len, self.prefixes), default=0)

    def take(self, text, final=False):
        if self.stopped:
            return ""
        text = self.pending + text
        self.pending = ""
        first = min((pos for token in self.stops if (pos := text.find(token)) >= 0), default=-1)
        if first >= 0:
            self.stopped = True
            return text[:first]
        if not final:
            for n in range(min(self.limit, len(text)), 0, -1):
                if text[-n:] in self.prefixes:
                    self.pending = text[-n:]
                    return text[:-n]
        return text


def completion(data, stops=None, final=False):
    data["object"] = "text_completion"
    for choice in data.get("choices", []):
        message = choice.pop("delta", None) or choice.pop("message", None) or {}
        choice["text"] = message.get("content") or ""
        if stops:
            choice["text"] = stops.take(choice["text"], final or bool(choice.get("finish_reason")))
            if stops.stopped and choice.get("finish_reason"):
                choice["finish_reason"] = "stop"
    return data


async def stream(response, rt, model, estimate, stats, legacy=False):
    actual = None
    completed = failed = False
    try:
        stops = stats.get("local_stop")
        async for line in response.aiter_lines():
            if line.strip() == "data: [DONE]":
                completed = True
            if stops and stops.pending and line.strip() == "data: [DONE]":
                tail = dict(object="text_completion", choices=[dict(
                    index=0, text=stops.take("", True), finish_reason=None)])
                yield ("data: " + json.dumps(tail) + "\n\n").encode()
            if line.startswith("data:"):
                try:
                    data = json.loads(line[5:])
                    if isinstance(data, dict):
                        precise_cost = cost(json.loads(line[5:], parse_float=Decimal)) if "usage" in data else None
                        if stats.get("serial") and serial_tools(data):
                            line = "data: " + json.dumps(data)
                        observe(stats, data)
                        if data.get("error"):
                            failed = True
                            rt.state("provider")
                            rt.available = False
                        if legacy:
                            line = "data: " + json.dumps(completion(data, stops))
                        if precise_cost is not None:
                            actual = precise_cost
                except ValueError:
                    pass
            yield (line + "\n").encode()
    except httpx.HTTPError as exc:
        failed = True
        rt.state(failure(exc))
        yield b'data: {"error":{"message":"upstream disconnected"}}\n\n'
    finally:
        if failed:
            stats["finish"] = "error"
        elif not completed or stats.get("finish") in ("stop", "tool_calls", "function_call") and not stats.get("delivered_payload"):
            stats["finish"] = "unknown"
        await asyncio.shield(finish(response, model, estimate, actual, stats))


@app.post("/v1/completions")
@app.post("/v1/chat/completions")
async def chat(request: Request):
    rt = app.state.rt
    started = time.monotonic()
    fingerprint = scope(request.headers.get("x-session-id"))
    project = None
    if fingerprint:
        with contextlib.suppress(sqlite3.Error, OSError, ValueError):
            project = await asyncio.to_thread(project_at_dispatch, DATA / "usage.db", fingerprint)
    legacy = request.url.path == "/v1/completions"
    cfg = rt.settings.value
    if legacy:
        cfg = dict(cfg, active="AUTO FREE")
    attribution = dict(scope=fingerprint, project=project, start=started)

    async def reject(code, message, model=None, estimate=None, details=None):
        details = details or dict(attribution, profile=cfg["active"], task=None, language=None)
        details["finish"] = f"rejected HTTP {code}"
        await save_result(model, estimate, None, details)
        return error(code, message)

    if rt.stopping or not rt.key:
        return await reject(503, "stopping" if rt.stopping else "missing_key")
    if request.headers.get("content-type", "").split(";")[0].lower() != "application/json":
        return await reject(415, "JSON")
    try:
        body = await read_body(request)
        requested = body.pop("model", "economic-router")
        if requested in VIRTUAL:
            cfg = dict(cfg, active=VIRTUAL[requested])
        if legacy:
            # Continue also uses text completions for Apply. Honor the profile
            # without enabling paid autocomplete, even for explicit paid IDs.
            cfg = dict(cfg, approved=[], premium=[], economic_rates={})
        # Record only bounded protocol facts, never input values or user-defined identifiers.
        logging.info("route legacy=%s profile=%s params=%s", legacy, requested if requested in VIRTUAL else "legacy",
                     ",".join(sorted(body)))
        parallel = body.get("parallel_tool_calls")
        if parallel is not None and type(parallel) is not bool:
            return await reject(400, "parallel_tool_calls")
        if parallel is not None:
            body.pop("parallel_tool_calls")
        decision = {}
        model, estimate, task, language = rt.router.choose(body, cfg, rt.models.value, request.headers.get("x-session-id", ""), decision)
        stats = dict(attribution, **decision, profile=cfg["active"], task=task, language=language,
                     catalog=rt.models.value)
        stats["rate_class"] = "Paid" if any(rt.models.value[model]["pricing"].values()) else "Free"
        logging.info("selection task=%s id=%s", task, model)
        if parallel is not None and "parallel_tool_calls" in rt.models.value[model]["params"]:
            body["parallel_tool_calls"] = parallel
        elif parallel is False and body.get("tools"):
            stats["serial"] = True
        if legacy and "stop" in body and "stop" not in rt.models.value[model]["params"]:
            stops = body.pop("stop")
            if stops is not None:
                stats["local_stop"] = StopFilter(stops)
        body["model"] = model
        body["provider"] = {"allow_fallbacks": False, "require_parameters": True}
        if not any(rt.models.value[model]["pricing"].values()):
            body["provider"]["max_price"] = {"prompt": 0, "completion": 0, "request": 0, "image": 0, "audio": 0}
        if decision["scoped"]:
            price = stats["catalog"][model]["pricing"]
            try:
                providers = await rt.economic_providers(model, price, cfg["providers"])
            except (httpx.HTTPError, AttributeError, KeyError, TypeError, ValueError):
                providers = []
            if not providers:
                rt.router.failed[model] = time.monotonic() + 60
                return await reject(503, "no compatible economic provider", model, estimate, stats)
            body["provider"]["only"] = providers
            body["provider"]["max_price"] = {
                "prompt": price["prompt"] * 1_000_000, "completion": price["completion"] * 1_000_000,
                **{k: price.get(k, 0) for k in ("request", "image", "audio")},
            }
        elif cfg["providers"]:
            body["provider"]["only"] = cfg["providers"]
        req = rt.client.build_request("POST", "chat/completions", json=body, headers=rt.auth)
    except (TypeError, ValueError, RecursionError):
        return await reject(400, "invalid request")
    except LookupError:
        rt.notify("model", "Nenhum modelo autorizado compatível")
        return await reject(503, "no compatible approved model")
    rt.last_model = model
    rt.available = None
    try:
        stats["inference_start"] = time.monotonic()
        pending = asyncio.create_task(rt.client.send(req, stream=True))
        try:
            while not pending.done():
                await asyncio.wait([pending], timeout=.25)
                if not pending.done() and await request.is_disconnected():
                    stats["finish"] = "cancelled"
                    await save_result(model, estimate, None, stats)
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
            if code == 429:
                rt.router.failed[model] = time.monotonic() + 60
            if issue in BAD:
                rt.available = False
                rt.router.failed[model] = time.monotonic() + 120
            stats["finish"] = f"HTTP {code}"
            await save_result(model, estimate, None, stats)
            return error(code, issue)
        rt.valid = rt.available = True
        rt.state(None)
        if body.get("stream"):
            return StreamingResponse(stream(response, rt, model, estimate, stats, legacy), media_type="text/event-stream")
        actual = None
        try:
            raw = await response.aread()
            with contextlib.suppress(ValueError, AttributeError):
                data = response.json()
                if stats.get("serial") and serial_tools(data):
                    raw = json.dumps(data).encode()
                observe(stats, data)
                if isinstance(data, dict) and data.get("error"):
                    stats["finish"] = "error"
                elif stats.get("finish") in ("stop", "tool_calls", "function_call") and not stats.get("delivered_payload"):
                    stats["finish"] = "unknown"
                actual = cost(json.loads(await response.aread(), parse_float=Decimal))
                if legacy:
                    return JSONResponse(completion(data, stats.get("local_stop"), final=True))
            return Response(raw, media_type="application/json")
        finally:
            await finish(response, model, estimate, actual, stats)
    except httpx.HTTPError as exc:
        issue = failure(exc)
        rt.state(issue)
        stats["finish"] = "transport"
        await save_result(model, estimate, None, stats)
        return error(502, issue)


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
