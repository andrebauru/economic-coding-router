import hashlib
import json
import re
import time

from storage import Entry, ModelID, TypeAdapter

# Reviewed free candidates. A catalog addition alone never extends this list.
FREE = {"google/gemma-4-31b-it:free", "google/gemma-4-26b-a4b-it:free",
        "nvidia/nemotron-3-ultra-550b-a55b:free"}
# WebDev Arena presence is a weak visual tie-break only. No inferred benchmark score.
# Also include the reviewed Design Arena website entry in MODEL_AUDIT.md.
WEB = {"nvidia/nemotron-3-ultra-550b-a55b:free", "google/gemini-4-carbon", "google/gemini-4-neon", "qwen/qwen4-max",
       "deepseek/deepseek-v4.1-flash-1017"}
LANG = re.compile(r"\b(python|php|html|css|javascript|typescript|react|laravel|tailwind|rust|java|go|mysql|sql|csharp|ruby|swift|kotlin|vue|js|ts)\b")
VISUAL = re.compile(r"landing|layout|website|site comercial|responsiv|design|tipograf|typograph|anima|visual|tailwind|css|html|react|interface|\b(ui|ux)\b|página")
BAD = {"model", "provider", "internal"}


def catalog(rows):
    result = {}
    check = TypeAdapter(ModelID)
    for row in rows:
        try:
            name = check.validate_python(row["id"])
            if "text" not in row["architecture"]["output_modalities"]:
                continue
            entry = Entry(pricing=row["pricing"], params=row.get("supported_parameters", []),
                          inputs=row["architecture"]["input_modalities"], context=row["context_length"])
            result[name] = entry.model_dump()
        except (ValueError, TypeError, KeyError):
            continue
    if not result:
        raise ValueError("empty catalog")
    return result


def classify(body, profile):
    text = " ".join(str(m.get("content", "")) for m in body["messages"] if m["role"] == "user").lower()[-12000:]
    language = LANG.findall(text)
    kind = "CODING"
    if VISUAL.search(text):
        kind = "CREATIVE"
    elif re.search("security|seguran|autentica|privacidade|permiss|credencia|credential|vazamento", text):
        kind = "SECURITY"
    elif re.search("reason|racioc|complexidade|proof|demonstre|arquitetura", text):
        kind = "REASONING"
    if profile.startswith("AUTO ") and profile not in ("AUTO ECONOMIC", "AUTO FREE"):
        kind = profile[5:]
    return kind, language[0] if language else "unknown"


def complexity(body):
    text = " ".join(str(m.get("content", "")) for m in body["messages"] if m["role"] == "user").lower()
    if len(text) > 4000 or re.search("complex|audit|arquitetura|architecture", text):
        return "high"
    if len(text) > 400 or re.search("refator|refactor|landing|responsiv|api rest", text):
        return "medium"
    return "low"


def estimate(price, units):
    return sum(price.get(k, 0) * v for k, v in units.items())


class Router:
    def __init__(self):
        self.sessions = {}
        self.failed = {}

    def choose(self, body, cfg, entries, session=""):
        profile = cfg["active"]
        task, lang = classify(body, profile)
        fixed = cfg["profiles"][profile]
        if profile == "PREMIUM MANUAL" and fixed not in cfg["premium"]:
            raise LookupError()
        auto = profile.startswith("AUTO ") or fixed == "openrouter/free"
        allowed = FREE | set(cfg["approved"])
        if profile == "PREMIUM MANUAL" and fixed in cfg["premium"]:
            allowed = {fixed}
        if not auto:
            allowed = allowed & {fixed}
        params = set()
        if body.get("tools") or body.get("functions") or any(m.get("tool_calls") or m["role"] in ("tool", "function") for m in body["messages"]):
            params.add("tools")
        for param in ("tool_choice", "response_format", "reasoning", "structured_outputs", "parallel_tool_calls"):
            if param in body:
                params.add(param)
        content = json.dumps(body, ensure_ascii=False)
        units = {"prompt": max(1, len(content) // 3), "completion": body.get("max_completion_tokens") or body.get("max_tokens") or 1024,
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
        now = time.monotonic()
        self.sessions = {k: v for k, v in self.sessions.items() if v[1] > now}
        first = next((m for m in body["messages"] if m["role"] == "user"), None)
        key = hashlib.sha256((profile + (session or json.dumps(first, sort_keys=True))).encode()).digest()
        previous = self.sessions.get(key, (None,))[0]
        choices = []
        for name in sorted(allowed - set(cfg["blocked"])):
            row = entries.get(name)
            if not row or name.startswith("openrouter/") or self.failed.get(name, 0) > now:
                continue
            if name in cfg["premium"] and profile != "PREMIUM MANUAL":
                continue
            if not params <= set(row["params"]) or not modalities <= set(row["inputs"]):
                continue
            if body.get("stream") and row["streaming"] is False:
                continue
            if row["context"] and units["prompt"] + units["completion"] > row["context"]:
                continue
            price = row["pricing"]
            if (profile == "AUTO FREE" or name in FREE or fixed == "openrouter/free" and not profile.startswith("AUTO ")) and any(price.values()):
                continue
            cost = estimate(price, units)
            if "input_cache_write" in units:
                cost = max(cost, estimate(price, {**units, "prompt": 0, "input_cache_write": 0,
                                                   "input_cache_read": units["prompt"]}))
            tech, visual = cfg["ratings"].get(name, (0, 0))
            quality = (visual * 3 + tech + int(name in WEB)) if task == "CREATIVE" else tech * 3
            if task == "REASONING" and "reasoning" in row["params"]:
                quality += 1
            if task == "SECURITY" and "tools" in row["params"]:
                quality += 1
            choices.append((name != previous, -quality, cost, name))
        if not choices:
            raise LookupError()
        _, _, cost, model = min(choices)
        if first or session:
            if len(self.sessions) >= 1024:
                self.sessions.pop(next(iter(self.sessions)))
            self.sessions[key] = model, now + 900
        return model, cost, task, lang
