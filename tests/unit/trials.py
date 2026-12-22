"""One authorized synthetic series, immutable attempt IDs, no transport retries."""
import json
import time
from pathlib import Path
import httpx
from filelock import FileLock
from benchmark import PAID, FREE, TASKS, upstream_key

ROOT = Path("quality-results/trials")
LIMITS = dict(python=512, rust=512, php=512, ts=512, security=768, landing=1792)
ORDER = ("deepseek", "glm", "kimi", "nemotron", "gemini", "minimax")


EXTRA = {
    "javascript": "Plain ES2022 JavaScript only. Write function compact(events) returning an array of the newest event for each id, preserving first id insertion order. Each event is {id:string, time:number, value:string}. Higher time wins, last wins equal times. Do not mutate input. Include all ids even empty string and __proto__. No dependencies or exports.",
    "festival": "Create a Brazilian Portuguese PHP landing page for a coastal jazz festival called Maré Azul. Bold original typographic poster, multiple colors, CSS illustration of waves and subtle animation with prefers-reduced-motion override. Responsive 360 to 1440px, accessible contrast, keyboard CTA linked to #menu. Render schedule names Sol, Lua, Mar via PHP foreach over a local array. Use inline CSS and semantic HTML, no JS or external resources. Only PHP array, foreach and simple echo. Return complete file under 2000 tokens.",
}


def run(client, *, extra=False, ceiling=.15):
    tasks = EXTRA if extra else TASKS
    limits = {"javascript": 1536, "festival": 4096} if extra else LIMITS
    spent = 0
    for path in ROOT.glob("*.json"):
        row = json.loads(path.read_bytes())
        if row["status"] not in (200, 400, 404, 429) or row["status"] == 200 and row.get("cost") is None:
            raise ValueError("Unconfirmed charge")
        spent += row.get("cost") or 0
    models = {m["id"]: m for m in client.get("models").raise_for_status().json()["data"]}
    for index in range(3):
        for tag in ORDER:
            model, pin, pout = PAID.get(tag, (FREE["nemotron"], 0, 0))
            prices = models[model]["pricing"]
            if float(prices["prompt"]) > pin/1e6 or float(prices["completion"]) > pout/1e6:
                raise ValueError("Price changed")
            for task, cap in limits.items():
                path = ROOT / f"{tag}-{index}-{task}.json"
                if path.exists():
                    continue
                reserve = (.001024 * (pin + float(prices.get("input_cache_write", 0))*1e6)
                           + max(cap, 8192 if tag == "kimi" else 2048)
                           * (pout/1e6 + float(prices.get("internal_reasoning", 0))))
                if spent + reserve > ceiling:
                    print("Deferred", tag, index, task)
                    continue
                body = dict(model=model, max_tokens=cap, messages=[
                    dict(role="system", content="Return just the requested artifact. No Markdown fences or prose."),
                    dict(role="user", content=tasks[task])],
                    provider=dict(allow_fallbacks=False, max_price=dict(prompt=pin, completion=pout)))
                if "reasoning" in models[model]["supported_parameters"]:
                    body["reasoning"] = {"enabled": False} if extra else {"effort": "minimal"}
                row = dict(model=model, task=task, trial=index, status="pending", cap=cap)
                with path.open("x") as f:
                    json.dump(row, f)
                start = time.monotonic()
                resp = client.post("chat/completions", json=body, headers={"Authorization": "Bearer "+upstream_key()})
                data = resp.json()
                usage = data.get("usage") or {}
                choice = (data.get("choices") or [{}])[0]
                row.update(status=resp.status_code, elapsed=round(time.monotonic()-start, 3),
                           provider=data.get("provider"), returned=data.get("model"),
                           finish=choice.get("finish_reason"), cost=usage.get("cost"),
                           usage=usage, content=(choice.get("message") or {}).get("content") or "")
                path.write_text(json.dumps(row, ensure_ascii=False), "utf8")
                if resp.is_success and row["cost"] is None or resp.status_code not in (200, 400, 404, 429):
                    raise ValueError("Reconcile before resuming")
                spent += row["cost"] or 0
                print(path.stem, resp.status_code, row["finish"], spent, flush=True)
                if (row["cost"] or 0) > reserve:
                    raise ValueError("Unexpected charge")


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("--authorized-paid", action="store_true", required=True)
    parser.add_argument("--extra", action="store_true")
    parser.add_argument("--session-usd", type=float, required=True)
    args = parser.parse_args()
    if not 0 < args.session_usd < float("inf"):
        parser.error("Invalid session amount")
    ROOT.mkdir(parents=True, exist_ok=True)
    with FileLock(str(ROOT/"run.lock"), timeout=1), httpx.Client(
            base_url="https://openrouter.ai/api/v1/", trust_env=False, timeout=180) as client:
        run(client, extra=args.extra, ceiling=args.session_usd)
