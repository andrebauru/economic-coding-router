"""Local replay. Each file must be inspected before its ID is approved for execution."""
import argparse
from decimal import Decimal
import json
import re
from pathlib import Path
from trials import ROOT, ORDER, EXTRA
from evaluate_reviewed import check

DEST = Path("evidence/series")


def review(stem):
    if not re.fullmatch(r"[a-z]+-[012]-[a-z]+", stem):
        raise ValueError(stem)
    r = json.loads((ROOT / (stem + ".json")).read_bytes())
    if r["status"] == "pending":
        raise ValueError("still pending")
    folder = ROOT / stem
    folder.mkdir(exist_ok=True)
    ok = False
    reason = str(r.get("finish") or r["status"])
    task = r["task"]
    if reason == "stop" and r.get("model") == r.get("returned"):
        src = r["content"]
        try:
            ok = check(task, src, folder)
            if task == "security":
                doc = json.loads(src.strip().removeprefix("```json").removesuffix("```"))
                tests = str(doc["checks"]).lower()
                ok = all(re.search(pattern, tests) for pattern in
                         ["token|authorization|bearer", "cookie", "personal|pii|email|e-mail|address|phone|ssn|credit card"])
            if task in ("landing", "festival"):
                html = (folder/"rendered.html").read_text("utf8")
                ok = ok and all(x in src for x in ["foreach", "@keyframes", "prefers-reduced-motion"])
                ok = ok and not re.search(r"undefined array|fatal error|<script|(?:url\(|src=|@import )[^)]{0,8}https?://", html, re.I)
            reason = "pass" if ok else "contract"
        except Exception as exc:
            reason = type(exc).__name__
            ok = False
    result = dict(accepted=bool(ok), reason=reason)
    (folder/"result.json").write_text(json.dumps(result))
    print(stem, result, flush=True)


def reconcile(records):
    # Observed provider and pricing tier, December 2026 snapshot.
    tags = {"Wafer": ("deepseek", "wafer/us"), "Relace": ("glm", "relace/fp4"),
            "CoreWeave": ("minimax", "coreweave/fp4"), "SiliconFlow": ("kimi", "siliconflow/int4"),
            "Google AI Studio": ("gemini", "google-ai-studio"), "Nvidia": ("nemotron", "nvidia")}
    providers = json.loads(Path("evidence/providers.json").read_bytes())
    total = Decimal(0)
    for key, r in records.items():
        if r["status"] != 200 and r.get("cost") is None:
            continue
        alias, tag = tags[r["provider"]]
        if not key.startswith(alias + "-") or r["model"] != r["returned"]:
            raise ValueError(key)
        prices = next(e["price"] for e in providers[alias] if e["name"] == tag)
        u = r["usage"]
        cache = u.get("prompt_tokens_details") or {}
        hits = cache.get("cached_tokens") or 0
        if cache.get("cache_write_tokens"):
            raise ValueError("Check write charges")
        cost = ((u["prompt_tokens"] - hits) * Decimal(prices["prompt"])
                + hits * Decimal(prices.get("input_cache_read", 0))
                + u["completion_tokens"] * Decimal(prices["completion"]))
        if cost != Decimal(str(r["cost"])):
            raise ValueError(key)
        total += cost
    return total


def export(extra=False):
    DEST.mkdir(exist_ok=True, parents=True)
    target = Path("evidence/quality.json")
    data = json.loads(target.read_bytes())
    for model in data["models"].values():
        if extra:
            model.pop("javascript", None)
            if "landing" in model:
                landing = model["landing"]
                landing["trials"] = [r for r in landing.get("trials", []) if r.get("case") != "festival"]
        else:
            for key, item in model.items():
                if key != "javascript":
                    item["trials"] = [r for r in item.get("trials", []) if r.get("case") == "festival"]
    records = {}
    for p in sorted(ROOT.glob("*.json")):
        r = json.loads(p.read_bytes())
        if (r["task"] in EXTRA) != extra or r["status"] == "pending":
            continue
        result = ROOT/p.stem/"result.json"
        if r.get("finish") == "stop" and not result.exists():
            raise ValueError("review first: " + p.stem)
        outcome = json.loads(result.read_bytes()) if result.exists() else dict(accepted=False, reason=r.get("finish") or r["status"])
        r.pop("content", None)
        records[p.stem] = dict(**r, **outcome)
        if r["status"] != 200:
            continue  # No artifact to grade, retain HTTP failure only in the ledger
        model = data["models"][r["model"]]
        key = "landing" if r["task"] == "festival" else r["task"]
        observation = dict(accepted=outcome["accepted"], attempts=1,
            available=r["status"] == 200, seconds=r["elapsed"], usd=r.get("cost") or 0,
            unknown_cost=r.get("cost") is None)
        if extra:
            observation["case"] = r["task"]
        if key not in model:
            model[key] = observation
        else:
            model[key].setdefault("trials", []).append(observation)
    print("USD", reconcile(records))
    (DEST/("extra.json" if extra else "usage.json")).write_text(json.dumps(records, indent=2)+"\n")
    temp = target.with_suffix(".tmp")
    temp.write_text(json.dumps(data, indent=2)+"\n")
    temp.replace(target)
    table = ["|Model|Py|Rust|PHP|TS|Web|Sec|OK|USD|USD/OK|In|Out|Reason|Cache read/write|s|",
             "|" + "---|"*15]
    if extra:
        table = [table[0].replace("Py|Rust|PHP|TS|Web|Sec", "JS|Festival"), "|"+"---|"*11]
    for tag in ORDER:
        rows = [v for k,v in records.items() if k.startswith(tag+"-")]
        def tally(items):
            return f"{sum(r['accepted'] for r in items)}/{len(items)}"
        n = sum(r["accepted"] for r in rows)
        cost = sum(r["cost"] or 0 for r in rows)
        priced = any(r.get("cost") is not None for r in rows)
        def tokens(key, detail=None):
            return sum(((r["usage"].get(detail) or {}) if detail else r["usage"]).get(key,0) or 0 for r in rows)
        table.append("|"+"|".join([tag, *(tally([r for r in rows if r["task"] == t]) for t in
                     (EXTRA if extra else ["python","rust","php","ts","landing","security"])), tally(rows), f"{cost:.9f}" if priced else "-",
                     f"{cost/n:.7f}" if n else "-", str(tokens("prompt_tokens")), str(tokens("completion_tokens")),
                     str(tokens("reasoning_tokens","completion_tokens_details")),
                     str(tokens("cached_tokens","prompt_tokens_details"))+"/"+str(tokens("cache_write_tokens","prompt_tokens_details")),
                     f"{sum(r['elapsed'] for r in rows):.1f}"])+"|")
    (DEST/("extra.md" if extra else "results.md")).write_text("\n".join(table)+"\n", "utf8")
    print("\n".join(table))


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--reviewed", nargs="+")
    ap.add_argument("--export", action="store_true")
    ap.add_argument("--reconcile", action="store_true")
    ap.add_argument("--extra", action="store_true")
    args = ap.parse_args()
    for item in args.reviewed or []:
        review(item)
    if args.reconcile:
        print(reconcile(json.loads((DEST/("extra.json" if args.extra else "usage.json")).read_bytes())))
    if args.export:
        export(args.extra)
