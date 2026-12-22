import hashlib
import math
import json
import re
import time
from datetime import date
from decimal import Decimal

from storage import Entry, ModelID, Price, TypeAdapter, ROOT

LANG = re.compile(r"\b(python|php|html|css|javascript|typescript|react|laravel|tailwind|rust|java|go|mysql|sql|csharp|ruby|swift|kotlin|vue|js|ts)\b")
VISUAL = re.compile(r"landing|layout|website|site comercial|responsiv|design|tipograf|typograph|anima|visual|tailwind|css|html|react|interface|\b(ui|ux)\b|página")
BAD = {"model", "provider", "internal"}
MODEL_PARAMETERS = {"tools", "tool_choice", "response_format", "structured_outputs",
                    "reasoning", "reasoning_effort", "parallel_tool_calls", "temperature",
                    "top_p", "top_k", "stop", "seed", "frequency_penalty", "presence_penalty",
                    "logit_bias", "logprobs", "top_logprobs", "min_p", "repetition_penalty"}
PRICE_MAP = TypeAdapter(dict[str, Price])
PRICE_CONDITIONS = {"utc_start", "utc_end", "utc_days", "min_prompt_tokens", "max_prompt_tokens",
                    "min_completion_tokens", "max_completion_tokens"}


def catalog_prices(raw):
    pricing = PRICE_MAP.validate_python({k: v for k, v in raw.items() if k not in {"overrides", "discount"}})
    for override in raw.get("overrides", []):
        rates = PRICE_MAP.validate_python({k: v for k, v in override.items()
                                           if k not in PRICE_CONDITIONS | {"discount"}})
        for key, value in rates.items():
            pricing[key] = max(pricing.get(key, 0), value)
    if not {"prompt", "completion"} <= pricing.keys():
        raise ValueError("missing token prices")
    return pricing


def benchmark_scores(row):
    data = row.get("benchmarks") or {}
    if not isinstance(data, dict):
        return {}
    aa = data.get("artificial_analysis")
    arena = data.get("design_arena")
    aa = aa if isinstance(aa, dict) else {}
    arena = arena if isinstance(arena, list) else []
    scores = {}
    for source in ("coding_index", "intelligence_index", "agentic_index", "cyber_index"):
        value = aa.get(source)
        if type(value) in (int, float) and 0 <= value <= 100:
            scores[source] = value
    for item in arena:
        if isinstance(item, dict) and item.get("arena") == "models" and item.get("category") in ("website", "codecategories"):
            value = item.get("elo")
            if type(value) in (int, float) and 0 < value <= 5000:
                scores[item["category"]] = value
    return scores


def automatic_model(name, row, today):
    return (not name.startswith("openrouter/") and not name.endswith(":batch")
            and (not row.get("expires") or row["expires"] > today))


def within_rates(price, rates):
    return all(value <= rates.get(key, 0) for key, value in price.items())


def catalog(rows):
    result = {}
    check = TypeAdapter(ModelID)
    for row in rows:
        try:
            name = check.validate_python(row["id"])
            endpoints = row.get("endpoints")
            if ("text" not in row["architecture"]["output_modalities"]
                    or endpoints and "/api/v1/chat/completions" not in endpoints):
                continue
            pricing = catalog_prices(row["pricing"])
            entry = Entry(pricing=pricing, params=row.get("supported_parameters", []),
                          inputs=row["architecture"]["input_modalities"], context=row["context_length"],
                          streaming=(row.get("top_provider") or {}).get("supports_streaming"),
                          expires=row.get("expiration_date"), benchmarks=benchmark_scores(row),
                          name=row.get("name"), manufacturer=row.get("manufacturer"),
                          max_output=(row.get("top_provider") or {}).get("max_completion_tokens") or None)
            result[name] = entry.model_dump(mode="json")
        except (AttributeError, ValueError, TypeError, KeyError):
            continue
    if not result:
        raise ValueError("empty catalog")
    return result


def classify(body, profile):
    text = " ".join(str(m.get("content", "")) for m in body["messages"] if m["role"] == "user").lower()[-12000:]
    language = LANG.findall(text)
    kind = "CODING"
    if re.search(r"security|seguran|autentica|privacidade|permiss|credencia|credential|vazamento", text):
        kind = "SECURITY"
    elif VISUAL.search(text):
        kind = "CREATIVE"
    elif re.search("reason|racioc|complexidade|proof|demonstre|arquitetura", text):
        kind = "REASONING"
    if profile.startswith("AUTO ") and profile not in ("AUTO ECONOMIC", "AUTO FREE"):
        kind = profile[5:]
    return kind, language[0] if language else "unknown"


def complexity(body):
    text = " ".join(str(m.get("content", "")) for m in body["messages"] if m["role"] == "user").lower()
    if len(text) > 4000 or re.search("complex|audit|arquitetura|architecture|distributed|distribuíd|proof|demonstre", text):
        return "high"
    if len(text) > 400 or re.search("refator|refactor|landing|responsiv|api rest|implement|desenvolv|debug|corrigir|fix bug", text):
        return "medium"
    return "low"


def evaluation_key(task, language, content):
    if task == "CREATIVE":
        return "landing" if re.search(r"landing|página|website", content, re.I) else None
    if task == "SECURITY":
        return "security"
    if task != "CODING":
        return None
    return {"js": "javascript", "typescript": "ts"}.get(language, language)


def local_results():
    try:
        data = json.loads((ROOT / "evidence" / "quality.json").read_text("utf8"))
        return data["models"] if data.get("version") == 1 and isinstance(data.get("models"), dict) else {}
    except (OSError, ValueError, AttributeError):
        return {}


def metrics(sample, precise=False):
    # One historical outcome plus independent attempts, never count a fix twice.
    runs = [sample, *sample.get("trials", [])]
    if not runs or len(runs) > 10000:
        raise ValueError()
    wins = fixes = seconds = available = quality = 0
    spend = Decimal(0) if precise else 0
    known = True
    for r in runs:
        ok, attempts, usd = r["accepted"], r["attempts"], r["usd"]
        elapsed = r.get("seconds", sum(a.get("elapsed", 0) for a in r.get("runs", [])))
        grade = r.get("grade", int(ok))
        if (type(ok) is not bool or type(attempts) is not int or not 1 <= attempts <= 10
                or any(type(v) not in (int, float) or not 0 <= v <= limit
                       for v, limit in [(usd, 100), (elapsed, 86400), (grade, 1)])):
            raise ValueError()
        wins += ok
        fixes += attempts - 1
        known = known and not r.get("unknown_cost", False)
        spend += Decimal(str(usd)) if precise else usd
        seconds += elapsed
        quality += grade
        available += r.get("available", True) is True
    n = len(runs)
    return dict(n=n, wins=wins, rate=wins/n, availability=available/n,
                grade=quality/n, repairs=fixes/n, seconds=seconds/n, spend=spend, known_cost=known,
                unit=float(spend/wins) if wins and known else None,
                confidence="baixa" if n < 10 else "média" if n < 30 else "maior")


def evidence_rank(samples, model, key, estimate):
    try:
        m = metrics(samples[model][key])
        weight = m["n"] / (m["n"] + 8)
        score = weight * (4 * (m["rate"] - .5) + m["grade"] - .5
                          - (1 - m["availability"]) - .5 * m["repairs"]
                          - min(m["seconds"] / 180, .5))
        # Smooth the success rate toward 50% before estimating retries.
        projected = estimate * (1 + m["repairs"]) / ((m["wins"] + 2) / (m["n"] + 4))
        # The observed cost per success already includes unsuccessful runs.
        projected = max(projected, m["unit"] or 0)
        return score, projected
    except (KeyError, TypeError, AttributeError, ValueError, OverflowError):
        return 0, estimate


def category(task, level, content):
    if task == "CREATIVE":
        return "design"
    if task == "SECURITY":
        return "security"
    if re.search(r"arquitetura|architecture", content, re.I):
        return "architecture"
    if task == "REASONING":
        return "reasoning"
    return {"low": "simple", "medium": "coding", "high": "complex"}[level]


def estimate(price, units):
    return sum(price.get(k, 0) * v for k, v in units.items())


def operations_rank(records, estimate):
    # Delivery signals are independent of confirmed artifact quality.
    if not records:
        return 0, estimate
    delivered = [row for row in records if row[0]]
    n = len(records)
    rate = (len(delivered) + 2) / (n + 4)
    latency = sum(row[1] for row in delivered) / max(1, len(delivered))
    known = [row[2] for row in records if row[2] is not None]
    unit = sum(known) / len(delivered) if delivered and len(known) == n else 0
    return (n / (n + 12) * (1.5 * (rate - .5) - min(latency / 120, .5)),
            max(unit, estimate / rate))


class Router:
    def __init__(self):
        self.sessions = {}
        self.failed = {}
        self.samples = local_results()
        self.operations = {}
        self.next_refresh = time.monotonic() + 60

    def choose(self, body, cfg, entries, session="", decision=None, legacy=False):
        if time.monotonic() >= self.next_refresh:
            self.samples = local_results()
            self.next_refresh = time.monotonic() + 60
        profile = cfg["active"]
        task, lang = classify(body, profile)
        fixed = cfg["profiles"][profile]
        if profile == "PREMIUM MANUAL" and fixed not in cfg["premium"]:
            raise LookupError()
        auto = profile.startswith("AUTO ") or fixed == "openrouter/free"
        approved = set(cfg["approved"])
        premium = set(cfg["premium"])
        rate_scopes = tuple(rates for name, rates in cfg.get("economic_rates", {}).items() if name in approved)
        params = set()
        if body.get("tools") or body.get("functions") or any(m.get("tool_calls") or m["role"] in ("tool", "function") for m in body["messages"]):
            params.add("tools")
        params.update(MODEL_PARAMETERS.intersection(body))
        if legacy:
            params.discard("stop")  # Implemented by the local completion adapter.
        if body.get("parallel_tool_calls") is False:
            params.discard("parallel_tool_calls")  # The adapter exposes one complete call.
        if body.get("response_format", {}).get("type") == "json_schema":
            params.add("structured_outputs")
        content = json.dumps(body, ensure_ascii=False)
        units = {"prompt": max(1, (len(content.encode("utf8")) + 2) // 3), "completion": body.get("max_completion_tokens") or body.get("max_tokens") or 1024,
                 "request": 1}
        if body.get("reasoning") or body.get("reasoning_effort"):
            units["internal_reasoning"] = units["completion"]
        if "cache_control" in content:
            # Conservative cold-cache estimate. A hit can only be confirmed after dispatch.
            units["input_cache_write"] = units["prompt"]
        modalities = {"text"}
        for m in body["messages"]:
            if isinstance(m.get("content"), list):
                for part in m["content"]:
                    mode = {"image_url": "image", "input_audio": "audio", "file": "file"}.get(part.get("type"))
                    if mode:
                        modalities.add(mode)
                        units[mode] = units.get(mode, 0) + 1
        if decision is not None:
            decision.update(context_estimate=units["prompt"] + units["completion"],
                            tool_required="tools" in params)
        incompatibilities = set()
        now = time.monotonic()
        self.sessions = {k: v for k, v in self.sessions.items() if v[1] > now}
        first = next((m for m in body["messages"] if m["role"] == "user"), None)
        key = hashlib.sha256((profile + (session or json.dumps(first, sort_keys=True))).encode()).digest()
        previous = self.sessions.get(key, (None,))[0]
        choices = []
        content = " ".join(str(m.get("content", "")) for m in body["messages"]
                           if m["role"] == "user")[-12000:]
        level = complexity(body)
        group = category(task, level, content)
        sample_key = evaluation_key(task, lang, content)
        if group in ("architecture", "complex", "reasoning"):
            sample_key = f"{group}/{lang}"
        if group == "security" and lang not in ("python", "unknown"):
            sample_key = f"security/{lang}"
        if group == "design" and lang not in ("php", "html", "css", "unknown"):
            sample_key = f"landing/{lang}"
        today = date.today().isoformat()
        blocked = set(cfg["blocked"])
        for name in (entries if auto else (fixed,)):
            row = entries.get(name)
            if (not row or name in blocked or not automatic_model(name, row, today)
                    or self.failed.get(name, 0) > now):
                continue
            if name in premium and profile != "PREMIUM MANUAL":
                continue
            price = row["pricing"]
            free = not any(price.values())
            free_only = profile == "AUTO FREE" or not profile.startswith("AUTO ") and fixed == "openrouter/free"
            if free_only and not free:
                continue
            scoped = (auto and not free and name not in approved and not free_only
                      and any(within_rates(price, rates) for rates in rate_scopes))
            if not free and name not in approved and not scoped and profile != "PREMIUM MANUAL":
                continue
            supported = set(row["params"])
            if "reasoning" in supported:
                supported.add("reasoning_effort")
            missing = params - supported
            limit = body.get("max_completion_tokens") or body.get("max_tokens")
            reasons = {
                "unsupported_parameters": bool(missing),
                "unsupported_content": not modalities <= set(row["inputs"]),
                "unsupported_stream": body.get("stream") and row["streaming"] is False,
                "context_limit": row["context"] and units["prompt"] + units["completion"] > row["context"],
                "output_limit": limit and row.get("max_output") and limit > row["max_output"],
            }
            rejected = {reason for reason, applies in reasons.items() if applies}
            if rejected:
                incompatibilities.update(rejected)
                continue
            cost = estimate(price, units)
            if "input_cache_write" in units:
                cost = max(cost, estimate(price, {**units, "prompt": 0, "input_cache_write": 0,
                                                   "input_cache_read": units["prompt"]}))
            tech, visual = cfg["ratings"].get(name, (0, 0))
            quality = (visual * 3 + tech) if task == "CREATIVE" else tech * 3
            scores = row.get("benchmarks", {})
            primary = {"CREATIVE": "website", "REASONING": "intelligence_index",
                       "SECURITY": "cyber_index"}.get(task, "coding_index")
            benchmark = scores.get(primary)
            if task == "CODING" and benchmark is None:
                benchmark = scores.get("codecategories")
            if benchmark is not None:
                quality += ((benchmark - 1200) / 250 if benchmark > 100 else (benchmark - 40) / 30)
            if task == "REASONING" and "reasoning" in row["params"]:
                quality += 1
            if task == "SECURITY" and "tools" in row["params"]:
                quality += 1
            evidence, projected = evidence_rank(self.samples, name, sample_key, cost)
            operational, delivery_cost = operations_rank(
                self.operations.get((name, task, lang), self.operations.get((name, None, None))), cost)
            projected = max(projected, delivery_cost)
            penalty = .25 if group == "simple" else .12 if group == "coding" else .05
            score = quality + evidence + operational - penalty * math.log1p(projected * 1000)
            rated = visual if task == "CREATIVE" else tech
            unproven_paid = auto and not free and not (benchmark is not None or rated or evidence > 0)
            tie = hashlib.sha256(key + name.encode()).digest()
            choices.append((name != previous, unproven_paid, -score, projected, tie, name, cost, evidence, scoped))
        if not choices:
            if decision is not None:
                decision["incompatibilities"] = sorted(incompatibilities)
            raise LookupError()
        _, _, _, projected, _, model, cost, signal, scoped = min(choices)
        if decision is not None:
            reason = ("perfil fixo" if not auto else "continuidade" if model == previous
                      else "único compatível" if len(choices) == 1 else "qualidade e custo")
            decision.update(category=group, level=level, reason=(
                f"{reason} · {len(choices)} elegíveis · evidência {signal:+.2f} · "
                f"projeção US$ {projected:.6f}" + (" · tools" if "tools" in params else "")), scoped=scoped)
            prices = entries[model]["pricing"]

            def amount(scenario):
                return sum((Decimal(str(prices.get(key, 0))) * count for key, count in scenario.items()),
                           Decimal(0))

            selected_estimate = amount(units)
            if "input_cache_write" in units:
                selected_estimate = max(selected_estimate, amount(
                    dict(units, prompt=0, input_cache_write=0, input_cache_read=units["prompt"])))
            decision["estimated_usd"] = str(selected_estimate)
        if first or session:
            if len(self.sessions) >= 1024:
                self.sessions.pop(next(iter(self.sessions)))
            self.sessions[key] = model, now + 900
        return model, cost, task, lang
