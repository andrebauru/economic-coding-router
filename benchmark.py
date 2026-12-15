"""Opt-in synthetic comparison. No model-generated code is executed by this module."""
import argparse
import json
import time
from pathlib import Path

import httpx

from storage import upstream_key

OUT = Path("quality-results/comparison")
FREE = {"liquid": "liquid/lfm-3-1.7b:free", "nemotron": "nvidia/nemotron-3-ultra-550b-a55b:free",
        "gemma": "google/gemma-4-31b-it:free", "lightning": "nvidia/nemotron-3.5-lightning:free"}
PAID = {"deepseek": ("deepseek/deepseek-v4.1-flash", .05, .48),
        "glm": ("z-ai/glm-5.3-flash", .074, .24),
        "minimax": ("minimax/minimax-m3", .30, 1.2),
        "gemini": ("google/gemini-2.5-flash-lite", .1, .4),
        "kimi": ("moonshotai/kimi-k2.5", .5, 2.5)}
TASKS = {
    "python": "Fix def cents(s): return int(float(s)*100). Python 3, accept strings matching ASCII -?[0-9]+(\\.[0-9]{1,2})? exactly; reject all others with ValueError. Exact for 40-digit integers. No imports except re. Return only the function and necessary imports.",
    "rust": "Refactor Rust fn head(s:&str)->&str { &s[..3] } into pub fn head(s:&str)->&str returning the first three Unicode scalar values or all if shorter. No allocation, unsafe, imports, or main. Return only function.",
    "php": "Implement a PHP 8 JSON API handler function createTask(string $body): array, returning [201,['title'=>trimmed title]] for JSON object with a nonblank string title of at most 12 bytes after trim. For invalid JSON or input return [422,['error'=>'invalid']]. Ignore other fields. No I/O. Only PHP starting with <?php.",
    "ts": "Return plain TypeScript defining function totals(rows: {id:string; amount:number}[]): Map<string,number>. Sum signed integer amounts per id incl __proto__, preserving first insertion order. Do not mutate input. No imports or exports. Must transpile to JS.",
    "landing": "Create a distinctive professional Portuguese landing page for Japanese coffee roaster Kumo, a new original identity. Return a complete single PHP file, inline HTML CSS only. Use PHP foreach over three local coffee names (Uji, Nara, Kobe) to render the menu. Include hero, keyboard accessible CTA linked to #menu, distinctive typography, CSS artwork and subtle animation with reduced motion override. Responsive 360 to 1440px. No JS, external assets or network. No PHP except names array, foreach and simple echo. Keep below 1200 output tokens.",
    "security": "Defensive review only. Synthetic Python: def log(req): print(req.headers, req.body). Identify exposure risks. Return a JSON object with keys risks (array of strings), fix (English string), checks (array of test descriptions). Recommend minimal safe fields and tests that prevent leakage of tokens, cookies and personal data. No attack instructions."
}


def run(alias, paid, tasks, correction):
    if alias not in FREE and not paid:
        raise SystemExit("Paid runs require explicit approval")
    model, pin, pout = (FREE[alias], 0, 0) if alias in FREE else PAID[alias]
    directory = OUT / alias
    directory.mkdir(parents=True, exist_ok=True)
    with httpx.Client(base_url="https://openrouter.ai/api/v1/", timeout=100, trust_env=False) as client:
        rows = client.get("models").raise_for_status().json()["data"]
        entry = next(row for row in rows if row["id"] == model)
        prices = entry["pricing"]
        if float(prices["prompt"]) > pin / 1e6 or float(prices["completion"]) > pout / 1e6:
            raise SystemExit("Price changed")
        if any(float(v) for k, v in prices.items() if k not in ("prompt", "completion", "input_cache_read",
              "image", "audio", "input_audio_cache", "web_search", "internal_reasoning", "input_cache_write")):
            raise SystemExit("Unsupported fee")
        if float(prices.get("internal_reasoning", 0)) > pout / 1e6:
            raise SystemExit("Reasoning price changed")
        for task in tasks:
            if alias in PAID:
                records = [json.loads(p.read_text("utf8")) for tag in PAID for p in (OUT / tag).glob("*.json")]
                if any((r.get("output") or 0) > 2048 or (r.get("input") or 0) > 2000 for r in records):
                    raise SystemExit("Prior usage exceeded estimate. Reconcile before any paid run.")
                if len(records) >= 60 or any(r.get("status") in ("unconfirmed", 200) and r.get("cost") is None for r in records):
                    raise SystemExit("Halt for accounting check")
                reserve = .002 * pin + .002048 * (pout + float(prices.get("internal_reasoning", 0)) * 1e6)
                if sum(r.get("cost", 0) for r in records) + reserve > .15:
                    raise SystemExit("Test envelope exhausted")
            path = directory / (task + ("-fix" if correction else "") + ".json")
            if correction:
                previous = json.loads((directory / f"{task}.json").read_text("utf8"))
                if previous.get("status") != 200:
                    raise SystemExit("No retry after failed requests")
            prompt = TASKS[task] + (" Correction required: " + correction if correction else "")
            assert len(prompt.encode()) < 1500
            body = {"model": model, "max_tokens": 2048, "messages": [
                {"role": "system", "content": "Return just the requested artifact. No Markdown fences or explanatory prose."},
                {"role": "user", "content": prompt}],
                "provider": {"allow_fallbacks": False, "max_price": {"prompt": pin, "completion": pout}}}
            if "reasoning" in entry["supported_parameters"]:
                body["reasoning"] = {"effort": "low"} if not correction else {"enabled": False}
            row = dict(model=model, task=task, correction=bool(correction), status="unconfirmed")
            with path.open("x", encoding="utf8") as f:
                json.dump(row, f)
            start = time.perf_counter()
            response = client.post("chat/completions", json=body, headers={"Authorization": "Bearer " + upstream_key()})
            row.update(status=response.status_code, elapsed=round(time.perf_counter()-start, 3))
            data = response.json()
            if response.is_success:
                usage = data.get("usage", {})
                choice = data["choices"][0]
                row.update(returned=data.get("model"), cost=usage.get("cost"), tokens=usage.get("total_tokens"),
                           input=usage.get("prompt_tokens"), output=usage.get("completion_tokens"),
                           finish=choice.get("finish_reason"), content=choice["message"].get("content") or "")
            path.write_text(json.dumps(row, ensure_ascii=False), "utf8")
            print(alias, {k: v for k, v in row.items() if k != "content"}, flush=True)
            if not response.is_success or row.get("cost") is None or row["cost"] > (pin*.002 + pout*.004096) or row["output"] > 2048:
                break
            time.sleep(1)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("alias", choices=[*FREE, *PAID])
    parser.add_argument("--authorized-paid", action="store_true")
    parser.add_argument("--task", choices=TASKS)
    parser.add_argument("--correction")
    args = parser.parse_args()
    if args.correction and not args.task:
        parser.error("Select exactly one task for correction")
    from filelock import FileLock
    OUT.mkdir(parents=True, exist_ok=True)
    with FileLock(str(OUT / "comparison.lock"), timeout=2):
        run(args.alias, args.authorized_paid, [args.task] if args.task else TASKS, args.correction)
