"""Run the approved synthetic comparison without executing generated artifacts."""
import argparse
import json
import time
from decimal import Decimal
from pathlib import Path

import httpx
from filelock import FileLock

from benchmark import TASKS, upstream_key
from trials import EXTRA

ROOT = Path("quality-results/validation-20261215")
MODELS = {
    "deepseek": ("deepseek/deepseek-v4.1-flash-1214", .1, .4),
    "gemini": ("google/gemini-3.5-flash-lite", .3, 2.5),
    "kimi": ("moonshotai/kimi-k2.7-code", .63, 3.5),
    "glm": ("z-ai/glm-5.3-flash", .042, .184),
    "minimax": ("minimax/minimax-m3.1-flash", .15, .6),
    "nemotron": ("nvidia/nemotron-3-ultra-550b-a55b:free", 0, 0),
    "flint": ("recursive/flint-v1.1:free", 0, 0),
}
PROMPTS = TASKS | EXTRA
MAX_INPUT = 2048
RESERVED_OUTPUT = 8192
MAX_OUTPUT = 4096
TEST_CEILING = Decimal("1.50")
REJECTED = (400, 404, 429)
ENDPOINTS = {
    "deepseek": "relace/fp4", "gemini": "google-ai-studio",
    "kimi": "inceptron/int4", "glm": "wafer/us", "minimax": "minimax",
    "nemotron": "nvidia", "flint": "recursive/bf16",
}


def read(path):
    return json.loads(path.read_bytes())


def write(path, row):
    scratch = path.with_suffix(".tmp")
    scratch.write_text(json.dumps(row, ensure_ascii=False, indent=2), "utf8")
    scratch.replace(path)


def spend():
    total = Decimal(0)
    for path in ROOT.glob("*-[01r].json"):
        row = read(path)
        if row.get("cost") is not None:
            amount = Decimal(str(row["cost"]))
            if not amount.is_finite() or amount < 0:
                raise SystemExit("Invalid charge in " + path.stem)
            total += amount
        elif not row.get("rejected"):
            raise SystemExit("Unconfirmed charge in " + path.stem)
    return total


def call(client, catalog, alias, task, correction=None, reconfigure=False):
    suffix = "1" if correction else "r" if reconfigure else "0"
    path = ROOT / f"{alias}-{task}-{suffix}.json"
    if path.exists():
        return
    model, pin, pout = MODELS[alias]
    endpoint = ENDPOINTS[alias]
    endpoints = client.get(f"models/{model}/endpoints").raise_for_status().json()["data"]["endpoints"]
    prices = next(row["pricing"] for row in endpoints if row["tag"] == endpoint)
    tiers = [prices, *prices.get("overrides", [])]
    reasoning_price = pout if alias == "gemini" else 0
    caps = dict(prompt=pin, completion=pout, input_cache_read=pin,
                input_cache_write=pin, internal_reasoning=reasoning_price, request=0)
    if any(float(tier.get(key, 0)) * 1e6 > limit + 1e-10
           for tier in tiers for key, limit in caps.items()):
        raise SystemExit("Price changed for " + alias)
    reserve = Decimal(str((MAX_INPUT * 2 * pin + RESERVED_OUTPUT * (pout + reasoning_price)) / 1e6))
    before = spend()
    if before + reserve > TEST_CEILING:
        raise SystemExit("Authorized test envelope exhausted")
    prompt = PROMPTS[task]
    if correction:
        prompt += "\nA previous answer failed this check. Return a complete replacement. " + correction
    assert len(prompt.encode()) <= MAX_INPUT - 256
    body = dict(model=model, max_tokens=MAX_OUTPUT if task in ("landing", "festival") else 2048,
                messages=[dict(role="system", content="Return only the requested artifact, without Markdown fences."),
                          dict(role="user", content=prompt)],
                provider=dict(only=[endpoint], allow_fallbacks=False,
                              max_price={k: caps[k] for k in ("prompt", "completion", "request")}))
    # Some reasoning providers reject a request to disable thinking.
    row = dict(alias=alias, model=model, task=task, correction=bool(correction), status="pending",
               endpoint=endpoint, pricing=prices)
    with path.open("x", encoding="utf8") as pending:
        json.dump(row, pending)
    start = time.monotonic()
    response = client.post("chat/completions", json=body)
    data = response.json()
    usage = data.get("usage") or {}
    choice = (data.get("choices") or [{}])[0]
    error = data.get("error") or {}
    row.update(status=response.status_code, seconds=round(time.monotonic()-start, 3),
               generation=data.get("id"), provider=data.get("provider"), returned=data.get("model"),
               canonical=catalog[model].get("canonical_slug"),
               finish=choice.get("finish_reason"), error_code=error.get("code"),
               rejected=response.status_code in REJECTED and not data.get("id") and not usage,
               content=(choice.get("message") or {}).get("content") or "", usage=usage,
               cost=usage.get("cost"))
    write(path, row)
    print(path.stem, row["status"], row["finish"], row["cost"], row["seconds"], flush=True)
    if error and isinstance(error.get("message"), str):
        message = error["message"]
        # Report only standard routing errors, never provider payloads.
        for category in ("No endpoints", "reasoning", "max_price", "rate limit", "provider"):
            if category.lower() in message.lower():
                print("Error category:", category, flush=True)
                break
    actual = spend() - before
    if actual > reserve or (usage.get("prompt_tokens") or 0) > MAX_INPUT or (
            usage.get("completion_tokens") or 0) > RESERVED_OUTPUT:
        raise SystemExit("Usage exceeded the reservation. Reconcile before continuing.")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--authorized-paid", action="store_true", required=True)
    parser.add_argument("--repairs", type=Path, help="JSON mapping of reviewed alias-task IDs to feedback")
    parser.add_argument("--reconfigure", action="store_true", help="Re-run initial HTTP 400 rejections with the pinned provider")
    args = parser.parse_args()
    ROOT.mkdir(parents=True, exist_ok=True)
    with FileLock(str(ROOT / "run.lock"), timeout=600), httpx.Client(
            base_url="https://openrouter.ai/api/v1/", timeout=120, trust_env=False,
            headers={"Authorization": "Bearer " + upstream_key()}) as client:
        repairs = read(args.repairs) if args.repairs else None
        catalog = {r["id"]: r for r in client.get("models").raise_for_status().json()["data"]}
        for task in PROMPTS:
            for alias in MODELS:
                initial = ROOT / f"{alias}-{task}-0.json"
                reconfigured = ROOT / f"{alias}-{task}-r.json"
                if args.reconfigure:
                    if initial.exists() and read(initial).get("rejected") and read(initial)["status"] == 400:
                        call(client, catalog, alias, task, reconfigure=True)
                elif repairs is None:
                    call(client, catalog, alias, task)
                elif feedback := repairs.get(f"{alias}-{task}"):
                    original = read(reconfigured if reconfigured.exists() else initial)
                    if original["status"] == 200:
                        call(client, catalog, alias, task, feedback)


if __name__ == "__main__":
    main()
