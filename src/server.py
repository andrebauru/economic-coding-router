import asyncio
import contextlib
import hmac
import json
import logging
import os
import re
import socket
import sqlite3
import sys
import time
import uuid
from collections import defaultdict, deque
from decimal import Decimal, InvalidOperation
from filelock import Timeout
from pathlib import Path

import httpx
import uvicorn
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse, Response, StreamingResponse
from starlette.middleware.trustedhost import TrustedHostMiddleware

from routing import Router, catalog, catalog_prices, within_rates, BAD, MODEL_PARAMETERS
from storage import DATA, ROOT, Store, token, VIRTUAL, upstream_key

if __name__ == "__main__":
    sys.path.insert(0, str(ROOT))

from usage import migrate, project_at_dispatch, scope

BASE = "https://openrouter.ai/api/v1/"
INSTANCE = os.getenv("ECR_INSTANCE") or uuid.uuid4().hex
CODES = {401: "invalid_key", 402: "credits", 403: "forbidden", 404: "model",
         413: "request_too_large", 429: "rate", 502: "provider", 503: "provider", 504: "timeout"}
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
        self.issue_since = time.monotonic()
        self.last_model = self.available = None
        self.last_error = None
        self.workspace_status = "workspace_unknown"
        self.active_requests = 0
        self.eligibility = None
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
        if self.issue != issue:
            self.issue_since = time.monotonic()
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
        snapshot = (self.settings.value, self.models.value)
        if self.eligibility is None or any(a is not b for a, b in zip(snapshot, self.eligibility[0])):
            try:
                Router().choose({"messages": [{"role": "user", "content": ""}]}, *snapshot)
                eligible = True
            except LookupError:
                eligible = False
            self.eligibility = snapshot, eligible
        eligible = self.eligibility[1]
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
        persistent = self.issue == "credits" or (self.issue in {"model", "provider", "rate", "internal", "forbidden"}
                                                  and time.monotonic() - self.issue_since < 300)
        self.state(self.issue if persistent else None)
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
        history_stamp = None
        while True:
            await asyncio.sleep(1)
            if await asyncio.to_thread(self.settings.refresh):
                self.notify("config", self.settings.event or "Configurações aplicadas")
            if time.monotonic() >= next_history:
                next_history = time.monotonic() + 60
                try:
                    stat = (DATA / "usage.db").stat()
                    stamp = stat.st_mtime_ns, stat.st_size
                except OSError:
                    stamp = None
                if stamp != history_stamp:
                    self.router.operations = await asyncio.to_thread(recent_operations)
                    history_stamp = stamp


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
    return {**rt.health(), "events": list(rt.events), "last_error": rt.last_error, "workspace_status": rt.workspace_status,
            "active_requests": rt.active_requests, "used": rt.used, "balance": rt.balance}


@app.get("/v1/models")
async def models():
    return {"object": "list", "data": [
        {"id": name, "object": "model", "owned_by": "local", "created": 0}
        for name in [*VIRTUAL, "economic-router"]
    ]}


class InvalidRequest(ValueError):
    pass


def validate_messages(messages):
    pending = set()
    roles = {"system", "developer", "user", "assistant", "tool", "function"}
    for message in messages:
        if not isinstance(message, dict) or message.get("role") not in roles:
            raise InvalidRequest("invalid_role")
        role, content = message["role"], message.get("content")
        if pending and role != "tool":
            raise InvalidRequest("invalid_tool_sequence")
        if isinstance(content, list):
            for part in content:
                if not isinstance(part, dict):
                    raise InvalidRequest("invalid_content")
                kind = part.get("type")
                if kind == "text":
                    valid = isinstance(part.get("text"), str)
                elif kind in ("image_url", "input_audio", "file"):
                    valid = role == "user" and isinstance(part.get(kind), dict)
                else:
                    valid = False
                if not valid:
                    raise InvalidRequest("invalid_content")
        elif not isinstance(content, str) and not (
            role == "assistant" and content is None and (message.get("tool_calls") or message.get("function_call"))
        ):
            raise InvalidRequest("invalid_content")
        if "tool_calls" in message:
            calls = message["tool_calls"]
            if role != "assistant" or not isinstance(calls, list) or not calls:
                raise InvalidRequest("invalid_tool_sequence")
            for call in calls:
                if not isinstance(call, dict) or not isinstance(call.get("id"), str) or not call["id"] or call["id"] in pending:
                    raise InvalidRequest("invalid_tool_sequence")
                function = call.get("function")
                if (call.get("type") != "function" or not isinstance(function, dict)
                        or not isinstance(function.get("name"), str) or not isinstance(function.get("arguments"), str)):
                    raise InvalidRequest("invalid_tool_sequence")
                pending.add(call["id"])
        if role == "tool":
            call_id = message.get("tool_call_id")
            if not isinstance(call_id, str) or call_id not in pending:
                raise InvalidRequest("invalid_tool_sequence")
            pending.remove(call_id)
    if pending:
        raise InvalidRequest("invalid_tool_sequence")


async def read_body(request):
    raw = bytearray()
    async for chunk in request.stream():
        if len(raw) + len(chunk) > 16_777_216:
            raise InvalidRequest("request_too_large")
        raw.extend(chunk)
    body = json.loads(raw)
    if not isinstance(body, dict):
        raise InvalidRequest("invalid_request")
    legacy = request.url.path == "/v1/completions"
    if legacy:
        prompt = body.pop("prompt", None)
        suffix = body.pop("suffix", "")
        if not isinstance(prompt, str) or not isinstance(suffix, str):
            raise InvalidRequest("invalid_request")
        body["messages"] = [
            {"role": "system", "content": "Return only the missing code. No explanation or Markdown fences."},
            {"role": "user", "content": prompt + ("<INSERT_HERE>" + suffix if suffix else "")}]
    if not isinstance(body.get("messages"), list) or not body["messages"]:
        raise InvalidRequest("invalid_request")
    validate_messages(body["messages"])
    # Strip only router-owned routing overrides and null optional fields.
    if type(body.get("n", 1)) is not int or body.get("n", 1) != 1:
        raise InvalidRequest("unsupported_parameters")
    body = {k: v for k, v in body.items() if k not in {"provider", "models", "n"} and v is not None}
    for key in ("max_tokens", "max_completion_tokens"):
        if key in body and (type(body[key]) != int or not 0 < body[key] <= 10000000):
            raise InvalidRequest("invalid_output_limit")
    if {"max_tokens", "max_completion_tokens"} <= body.keys():
        if body["max_tokens"] != body["max_completion_tokens"]:
            raise InvalidRequest("invalid_output_limit")
        body.pop("max_tokens")
    if type(body.get("stream", False)) != bool or type(body.get("parallel_tool_calls", False)) != bool:
        raise InvalidRequest("invalid_stream")
    if "stream_options" in body:
        options = body["stream_options"]
        if (not body.get("stream") or not isinstance(options, dict)
                or options.keys() - {"include_usage"} or type(options.get("include_usage", False)) != bool):
            raise InvalidRequest("invalid_stream")
    for field in ("tools", "functions"):
        if field not in body:
            continue
        if not isinstance(body[field], list):
            raise InvalidRequest("invalid_tools")
        names = set()
        for item in body[field]:
            function = item
            if field == "tools":
                function = item.get("function") if isinstance(item, dict) and item.get("type") == "function" else None
            name = function.get("name") if isinstance(function, dict) else None
            if (not isinstance(name, str) or not re.fullmatch(r"[A-Za-z0-9_-]{1,64}", name)
                    or name in names or not isinstance(function.get("parameters", {}), dict)):
                raise InvalidRequest("invalid_tools")
            names.add(name)
        choice = body.get("tool_choice" if field == "tools" else "function_call")
        if isinstance(choice, dict):
            selection = choice.get("function") if field == "tools" else choice
            if (not isinstance(selection, dict) or not isinstance(selection.get("name"), str)
                    or selection["name"] not in names or field == "tools" and choice.get("type") != "function"):
                raise InvalidRequest("invalid_tool_choice")
        elif choice not in (None, "auto", "none", "required" if field == "tools" and names else None):
            raise InvalidRequest("invalid_tool_choice")
    for choice, field in (("tool_choice", "tools"), ("function_call", "functions")):
        if choice in body and field not in body and body[choice] not in ("auto", "none"):
            raise InvalidRequest("invalid_tool_choice")
    if "response_format" in body:
        fmt = body["response_format"]
        if (not isinstance(fmt, dict) or fmt.get("type") not in ("text", "json_object", "json_schema")
                or fmt["type"] == "json_schema" and not isinstance(fmt.get("json_schema"), dict)):
            raise InvalidRequest("invalid_response_format")
    if "reasoning" in body and not isinstance(body["reasoning"], dict):
        raise InvalidRequest("invalid_reasoning")
    if "stop" in body:
        stop = body["stop"]
        if not (isinstance(stop, str) and stop or isinstance(stop, list) and all(isinstance(x, str) and x for x in stop)):
            raise InvalidRequest("invalid_stop")
    keep = MODEL_PARAMETERS | {"model", "messages", "stream", "tools", "functions", "function_call",
                               "max_tokens", "max_completion_tokens", "stream_options", "user"}
    if body.keys() - keep:
        raise InvalidRequest("unsupported_parameters")
    seen = set()
    messages = []
    for message in body["messages"]:
        if message["role"] == "system" and isinstance(message.get("content"), str):
            key = json.dumps(message, sort_keys=True)
            if key in seen:
                continue
            seen.add(key)
        messages.append(message)
    body["messages"] = messages
    return body


async def upstream_error(response):
    # Inspect bounded content and only emit fixed descriptions. Raw errors may quote prompts.
    if response.is_stream_consumed:
        raw = response.content[:65536]
    else:
        raw = bytearray()
        async for chunk in response.aiter_bytes(chunk_size=8192):
            raw.extend(chunk)
            if len(raw) >= 65536:
                break
    try:
        data = json.loads(raw).get("error", {})
        meta = data.get("metadata") or {}
        provider = meta.get("provider_name")
        message = str(data.get("message", "")) + " " + str(meta.get("raw", ""))
    except (ValueError, TypeError, AttributeError, RecursionError):
        provider, message = None, ""
    if not isinstance(provider, str) or not re.fullmatch(r"[A-Za-z0-9 _./-]{1,48}", provider) or re.search(
            r"[A-Za-z0-9]{20,}|(?:sk|key|token)[_-]", provider, re.I):
        provider = None
    hints = {
        "context_limit": r"context (?:window|length|limit)|too many input tokens",
        "output_limit": r"max(?:imum)?[_ ](?:completion[_ ])?tokens|output token limit",
        "invalid_tool_sequence": r"tool_call_id|tool.{0,25}(?:sequence|orphan)",
        "invalid_tools": r"(?:invalid|unsupported).{0,25}(?:tool|function)|tool.{0,25}(?:invalid|unsupported)",
        "unsupported_parameters": r"unsupported param|does not support|no endpoints found that support",
        "invalid_content": r"invalid message|invalid content|unsupported modality",
    }
    hint = next((name for name, pattern in hints.items() if re.search(pattern, message.lower())), None)
    return provider, hint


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


def request_workspace(value):
    # The authenticated client may explicitly supply its local workspace. No header is standard in Continue.
    if not value or len(value) > 1024 or not re.fullmatch(r"[A-Za-z]:[\\/].+", value):
        return None
    try:
        path = Path(value).resolve(strict=True)
        if path.is_dir():
            return path
    except (OSError, ValueError):
        pass
    return None


def workspace_warning(workspace, arguments):
    if workspace is None or not isinstance(arguments, str) or len(arguments) > 32768:
        return None
    try:
        data = json.loads(arguments)
    except (ValueError, RecursionError):
        return None
    pending = [data]
    while pending:
        value = pending.pop()
        if isinstance(value, dict):
            pending.extend(value.values())
        elif isinstance(value, list):
            pending.extend(value)
        elif isinstance(value, str) and re.fullmatch(r"[A-Za-z]:[\\/][^\r\n]+", value):
            try:
                target = Path(value).resolve()
                if not target.is_relative_to(workspace):
                    return "workspace_router" if target.is_relative_to(ROOT) else "workspace_external"
            except (OSError, ValueError):
                continue
    return None


def inspect_tool_paths(runtime, stats, data, streaming=False):
    workspace = stats.get("workspace")
    if workspace is None:
        return
    choices = data.get("choices") if isinstance(data, dict) else None
    for choice in choices if isinstance(choices, list) else ():
        if not isinstance(choice, dict):
            continue
        message = choice.get("delta" if streaming else "message")
        if not isinstance(message, dict):
            continue
        calls = message.get("tool_calls", [])
        if not isinstance(calls, list):
            continue
        for call in calls:
            function = call.get("function") if isinstance(call, dict) else None
            args = function.get("arguments") if isinstance(function, dict) else None
            if not isinstance(args, str):
                continue
            if streaming:
                index = call.get("index", 0)
                if type(index) is not int or not 0 <= index < 32:
                    continue
                parts = stats.setdefault("workspace_tool_args", {})
                args = (parts.get(index, "") + args)[:32769]
                parts[index] = args
            warning = workspace_warning(workspace, args)
            if warning:
                runtime.workspace_status = warning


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


async def stream(response, rt, model, estimate, stats, legacy=False, diagnostic=None):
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
                        inspect_tool_paths(rt, stats, data, streaming=True)
                        if data.get("error"):
                            failed = True
                            event = data.get("error")
                            code = event.get("code") if isinstance(event, dict) else None
                            category = "request" if code in (400, 413, 422) else "provider"
                            if category == "provider":
                                rt.state(category)
                                rt.available = False
                            if diagnostic:
                                diagnostic(code if type(code) is int else 502, category, "openrouter", model)
                            data = {"error": {"message": category}}
                            line = "data: " + json.dumps(data)
                        if legacy and not data.get("error"):
                            line = "data: " + json.dumps(completion(data, stops))
                        if precise_cost is not None:
                            actual = precise_cost
                except ValueError:
                    pass
            yield (line + "\n").encode()
    except httpx.HTTPError as exc:
        failed = True
        rt.state(failure(exc))
        if diagnostic:
            diagnostic(502, failure(exc), "network", model)
        yield b'data: {"error":{"message":"upstream disconnected"}}\n\n'
    finally:
        if failed:
            stats["finish"] = "error"
        elif not completed or stats.get("finish") in ("stop", "tool_calls", "function_call") and not stats.get("delivered_payload"):
            stats["finish"] = "unknown"
        rt.active_requests -= 1
        await asyncio.shield(finish(response, model, estimate, actual, stats))


@app.post("/v1/completions")
@app.post("/v1/chat/completions")
async def chat(request: Request):
    rt = app.state.rt
    started = time.monotonic()
    fingerprint = scope(request.headers.get("x-session-id"))
    workspace = request_workspace(request.headers.get("x-ecr-workspace"))
    rt.workspace_status = "workspace_supplied" if workspace else "workspace_unknown"
    project = None
    if fingerprint:
        with contextlib.suppress(sqlite3.Error, OSError, ValueError):
            project = await asyncio.to_thread(project_at_dispatch, DATA / "usage.db", fingerprint)
    legacy = request.url.path == "/v1/completions"
    cfg = rt.settings.value
    if legacy:
        cfg = dict(cfg, active="AUTO FREE")
    attribution = dict(scope=fingerprint, project=project, start=started)
    decision = {}
    request_id = uuid.uuid4().hex

    def diagnostic(code, category, source, model=None, provider=None, cost_status="unknown"):
        report = dict(timestamp=time.time(), request_id=request_id, profile=cfg["active"], model=model,
                      provider=provider, status=code, category=category, source=source,
                      context_estimate=decision.get("context_estimate"), tools=decision.get("tool_required"),
                      incompatibilities=decision.get("incompatibilities", []),
                      retry_eligible=False, cost_status=cost_status)
        rt.last_error = report
        logging.warning("request_failure %s", json.dumps(report, separators=(",", ":")))
        return report

    async def reject(code, message, model=None, estimate=None, details=None):
        details = details or dict(attribution, profile=cfg["active"], task=None, language=None)
        details["finish"] = f"rejected HTTP {code}"
        if message == "no compatible approved model" and decision.get("incompatibilities"):
            message = decision["incompatibilities"][0] if len(decision["incompatibilities"]) == 1 else message
        await save_result(model, estimate, None, details)
        diagnostic(code, message, "local", model, cost_status="confirmed_zero")
        return JSONResponse({"error": {"message": message, "request_id": request_id,
                                       "categories": decision.get("incompatibilities", [])}}, code)

    if rt.stopping or not rt.key:
        return await reject(503, "stopping" if rt.stopping else "missing_key")
    if request.headers.get("content-type", "").split(";")[0].lower() != "application/json":
        return await reject(415, "JSON")
    try:
        body = await read_body(request)
        requested = body.pop("model", "economic-router")
        if not isinstance(requested, str) or requested not in {*VIRTUAL, "economic-router"}:
            raise InvalidRequest("invalid_model")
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
        model, estimate, task, language = rt.router.choose(
            body, cfg, rt.models.value, request.headers.get("x-session-id", ""), decision, legacy=legacy)
        stats = dict(attribution, **decision, profile=cfg["active"], task=task, language=language,
                     catalog=rt.models.value, workspace=workspace)
        stats["rate_class"] = "Paid" if any(rt.models.value[model]["pricing"].values()) else "Free"
        logging.info("selection task=%s id=%s", task, model)
        if parallel is not None and "parallel_tool_calls" in rt.models.value[model]["params"]:
            body["parallel_tool_calls"] = parallel
        elif parallel is False and body.get("tools"):
            body.pop("parallel_tool_calls")
            stats["serial"] = True
        elif parallel is False:
            body.pop("parallel_tool_calls")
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
    except InvalidRequest as exc:
        category = str(exc)
        return await reject(413 if category == "request_too_large" else 400, category)
    except (TypeError, ValueError, RecursionError):
        return await reject(400, "invalid_request")
    except LookupError:
        rt.notify("model", "Nenhum modelo autorizado compatível")
        return await reject(400 if decision.get("incompatibilities") else 503, "no compatible approved model")
    rt.last_model = model
    rt.active_requests += 1
    streaming = False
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
            try:
                provider, hint = await upstream_error(response)
            finally:
                await response.aclose()
            code = response.status_code
            issue = CODES.get(code, "internal" if code >= 500 else "request")
            if code not in (400, 413, 422):
                rt.state(issue)
            if provider:
                stats["provider"] = provider
            diagnostic(code, hint if code in (400, 413, 422) and hint else issue, "provider" if provider else "openrouter",
                       model, provider)
            if code == 429:
                rt.router.failed[model] = time.monotonic() + 60
            if issue in BAD:
                rt.available = False
                rt.router.failed[model] = time.monotonic() + 120
            stats["finish"] = f"HTTP {code}"
            await save_result(model, estimate, None, stats)
            return JSONResponse({"error": {"message": hint if code == 400 and hint else issue,
                                           "request_id": request_id}}, code)
        rt.valid = rt.available = True
        rt.state(None)
        if body.get("stream"):
            streaming = True
            return StreamingResponse(stream(response, rt, model, estimate, stats, legacy, diagnostic), media_type="text/event-stream")
        actual = None
        try:
            raw = await response.aread()
            with contextlib.suppress(ValueError, AttributeError):
                data = response.json()
                if stats.get("serial") and serial_tools(data):
                    raw = json.dumps(data).encode()
                observe(stats, data)
                inspect_tool_paths(rt, stats, data)
                if isinstance(data, dict) and data.get("error"):
                    stats["finish"] = "error"
                    provider, hint = await upstream_error(response)
                    event = data["error"]
                    code = event.get("code") if isinstance(event, dict) else None
                    code = code if type(code) is int and 400 <= code < 600 else 502
                    issue = CODES.get(code, "internal" if code >= 500 else "request")
                    if code not in (400, 413, 422):
                        rt.state(issue)
                    diagnostic(code, hint or issue, "provider" if provider else "openrouter", model, provider)
                    actual = cost(json.loads(raw, parse_float=Decimal))
                    return JSONResponse({"error": {"message": hint or issue, "request_id": request_id}}, code)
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
        diagnostic(502, issue, "network", model)
        stats["finish"] = "transport"
        await save_result(model, estimate, None, stats)
        return error(502, issue)
    finally:
        if not streaming:
            rt.active_requests -= 1


def run():
    grace = Store().value["grace"]
    server = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=8000, log_config=None,
                            access_log=False, timeout_graceful_shutdown=grace, ws="none"))
    app.state.shutdown = lambda: setattr(server, "should_exit", True)
    server.run()


if __name__ == "__main__":
    from storage_management import RuntimeLogHandler
    logging.basicConfig(handlers=[RuntimeLogHandler(DATA, "server.log")], level=logging.INFO)
    logging.getLogger("httpx").disabled = True
    run()
