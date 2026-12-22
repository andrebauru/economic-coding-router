"""Evaluate explicitly reviewed synthetic outputs and export content-free evidence."""
import argparse
import json
import re
from decimal import Decimal
from pathlib import Path

import httpx

from evaluate_reviewed import check
from validation_run import MODELS, PROMPTS, ROOT, read, upstream_key, write

DEST = Path("evidence/validation-20261215")
VISUAL = ("landing", "festival")


def reconcile():
    metered = {}
    with httpx.Client(base_url="https://openrouter.ai/api/v1/", timeout=15, trust_env=False,
                      headers={"Authorization": "Bearer " + upstream_key()}) as client:
        for path in sorted(ROOT.glob("*-[01r].json")):
            row = read(path)
            if not row.get("generation"):
                continue
            response = client.get("generation", params={"id": row["generation"]})
            result = {"status": response.status_code, "matched": False}
            if response.is_success:
                data = response.json()["data"]
                result.update({k: data[k] for k in (
                    "total_cost", "model", "provider_name", "native_tokens_prompt",
                    "native_tokens_completion", "native_tokens_reasoning", "native_tokens_cached",
                )})
                result["matched"] = (data["total_cost"] is not None and row["cost"] is not None
                                     and Decimal(str(data["total_cost"])) == Decimal(str(row["cost"])))
            metered[path.stem] = result
    write(DEST / "reconciliation.json", metered)
    print(sum(row["matched"] for row in metered.values()), "/", len(metered), "charges matched")


def review(stem):
    if not re.fullmatch(r"[a-z]+-[a-z]+-[01r]", stem):
        raise ValueError(stem)
    row = read(ROOT / f"{stem}.json")
    folder = DEST / stem
    folder.mkdir(exist_ok=True)
    src = row.get("content", "").strip()
    if src.startswith("```") and src.endswith("```"):
        src = "\n".join(src.splitlines()[1:-1])
    task = row["task"]
    accepted = False
    reason = row.get("finish") or str(row["status"])
    if row["status"] == 200 and reason == "stop" and src:
        if row["returned"] in (row["model"], row.get("canonical")):
            try:
                accepted = bool(check(task, src, folder, visual=True))
                if task == "security":
                    doc = json.loads(src)
                    checks = " ".join(doc["checks"]).lower()
                    accepted = all(re.search(p, checks) for p in (
                        "token|authorization|bearer", "cookie", "personal|pii|email|address|phone",
                    ))
                if task in VISUAL:
                    report = read(folder / "screens/report.json")
                    accepted = (accepted and all(mark in src for mark in
                                ("foreach", "@keyframes", "prefers-reduced-motion"))
                                and not re.search(r"<script\b", src, re.I)
                                and all(item["visual"]["animation_ms"]
                                        and max(item["visual"]["reduced_animation_ms"], default=0) <= 50
                                        and item["visual"]["keyboard_focus"]
                                        and not item["visual"].get("axe", {}).get("violations")
                                        for item in report))
                reason = "pass" if accepted else "contract"
            except Exception as exc:
                reason = type(exc).__name__
        else:
            reason = "model_mismatch"
    write(folder / "result.json", dict(accepted=accepted, reason=reason))
    print(stem, accepted, reason, flush=True)


def summarize():
    records = {}
    scores = DEST / "visual.json"
    visual = read(scores) if scores.exists() else {}
    evidence = read(Path("evidence/quality.json"))
    table = [
        "|Modelo / Model|Py|Rust|PHP|TS|Kumo|Sec|JS|Festival|OK/8|Correções / Repairs|Tokens in/out|USD conhecido / Known|s|USD/OK|",
        "|" + "---|" * 15,
    ]
    for alias, (model, _, _) in MODELS.items():
        outcomes = []
        for task in PROMPTS:
            rows = []
            eligible_rows = []
            for suffix in ("0", "r", "1"):
                stem = f"{alias}-{task}-{suffix}"
                path = ROOT / f"{stem}.json"
                if not path.exists():
                    continue
                row = read(path)
                row.pop("content", None)
                row.pop("generation", None)
                result = DEST / stem / "result.json"
                if row.get("finish") == "stop" and not result.exists():
                    raise ValueError("Review " + stem)
                row.update(read(result) if result.exists() else dict(accepted=False, reason=row.get("finish") or str(row["status"])))
                if (DEST / stem / "screens/report.json").exists() and stem not in visual:
                    raise ValueError("Add visual scores for " + stem)
                if stem in visual:
                    row["visual_grade"] = sum(visual[stem]["scores"]) / 20
                records[stem] = row
                rows.append(row)
                if suffix == "r":
                    # The first HTTP 400 came from a superseded request configuration.
                    eligible_rows.clear()
                eligible_rows.append(row)
            if not rows:
                raise ValueError(f"Missing {alias}-{task}")
            succeeded = any(row["accepted"] for row in rows)
            outcomes.append((succeeded, rows))
            # One task outcome, including transport failures and repair expense.
            key = "landing" if task == "festival" else task
            sample = dict(case="20261215-" + task, accepted=succeeded,
                          attempts=1 + int(any(row["correction"] for row in eligible_rows)),
                          available=any(row["status"] == 200 for row in eligible_rows),
                          grade=max((row.get("visual_grade", 1) for row in eligible_rows if row["accepted"]), default=0),
                          seconds=sum(row["seconds"] for row in eligible_rows),
                          usd=sum(row.get("cost") or 0 for row in eligible_rows),
                          unknown_cost=any(row.get("cost") is None for row in eligible_rows))
            model_samples = evidence["models"].setdefault(model, {})
            if key not in model_samples or model_samples[key].get("case") == sample["case"]:
                previous = model_samples.get(key, {})
                model_samples[key] = dict(sample, trials=previous.get("trials", []))
            else:
                samples = model_samples[key].setdefault("trials", [])
                samples[:] = [r for r in samples if r.get("case") != sample["case"]]
                samples.append(sample)
        wins = sum(ok for ok, _ in outcomes)
        rows = [r for _, group in outcomes for r in group]
        cost = sum(Decimal(str(r["cost"])) for r in rows if r["cost"] is not None)
        tokens = "/".join(str(sum(r["usage"].get(key) or 0 for r in rows))
                          for key in ("prompt_tokens", "completion_tokens"))
        table.append("|" + "|".join([alias, *("✓" if ok else "—" for ok, _ in outcomes), str(wins),
                     str(sum(r["correction"] for r in rows)), tokens, f"{cost:.9f}",
                     f"{sum(r['seconds'] for r in rows):.2f}", f"{cost/wins:.9f}" if wins else "—"]) + "|")
    write(DEST / "usage.json", records)
    write(Path("evidence/quality.json"), evidence)
    (DEST / "results.md").write_text("\n".join(table) + "\n", "utf8")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--reviewed", nargs="+", default=[])
    parser.add_argument("--reject", nargs=2, action="append", default=[],
                        metavar=("STEM", "REASON"), help="Record a manual contract failure after review")
    parser.add_argument("--export", action="store_true")
    parser.add_argument("--reconcile", action="store_true", help="Only GET generation metadata")
    args = parser.parse_args()
    DEST.mkdir(parents=True, exist_ok=True)
    for stem in args.reviewed:
        review(stem)
    for stem, reason in args.reject:
        if not re.fullmatch(r"[a-z]+-[a-z]+-[01r]", stem):
            raise ValueError(stem)
        result = DEST / stem / "result.json"
        read(result)
        write(result, dict(accepted=False, reason=reason))
    if args.export:
        summarize()
    if args.reconcile:
        reconcile()


if __name__ == "__main__":
    main()
