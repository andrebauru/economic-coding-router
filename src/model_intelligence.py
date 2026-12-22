"""Read-only model intelligence drawn from catalog and existing reviewed evidence."""
from datetime import date, datetime
from decimal import Decimal

from routing import automatic_model, metrics
from usage import grouped

BENCHMARK_SOURCES = {
    "coding_index": "https://artificialanalysis.ai/",
    "intelligence_index": "https://artificialanalysis.ai/",
    "agentic_index": "https://artificialanalysis.ai/",
    "cyber_index": "https://artificialanalysis.ai/",
    "website": "https://designarena.ai/",
    "codecategories": "https://designarena.ai/",
}
SPECIALTIES = {
    "General coding": {"python", "javascript", "ts", "php", "rust", "coding_index", "codecategories"},
    "Frontend": {"landing", "festival", "website"},
    "Backend": {"python", "php", "rust"},
    "Creative design": {"landing", "festival", "website"},
    "Reasoning": {"intelligence_index", "agentic_index"},
    "Security": {"security", "cyber_index"},
    "Refactoring": {"refactoring"},
    "Autocomplete": {"autocomplete"},
}


def review_rows(catalog, samples, usage, updated, specialty=None):
    by_model = grouped([row for row in usage if row["served"] or row["model"]],
                       lambda row: row["served"] or row["model"])
    latest, providers = {}, {}
    for row in usage:
        model = row["served"] or row["model"]
        if row["reason"]:
            latest.setdefault(model, row["reason"])
        if row["provider"]:
            providers.setdefault(model, set()).add(row["provider"])
    relevant = SPECIALTIES.get(specialty)
    for name in sorted(set(catalog) | set(samples) | set(by_model)):
        entry = catalog.get(name, {})
        benchmark = entry.get("benchmarks", {})
        operations = by_model.get(name, {})
        evidence = []
        reviewed_tasks = samples.get(name) or {}
        if not isinstance(reviewed_tasks, dict):
            reviewed_tasks = {}
        for task, sample in reviewed_tasks.items():
            if relevant and task not in relevant:
                continue
            try:
                evidence.append((task, metrics(sample, precise=True)))
            except (KeyError, AttributeError, TypeError, ValueError, OverflowError):
                continue
        n = sum(item["n"] for _, item in evidence)
        wins = sum(item["wins"] for _, item in evidence)
        known = n and all(item["known_cost"] for _, item in evidence)
        unit = (sum((item["spend"] for _, item in evidence), Decimal(0)) / wins) if wins and known else None
        pricing = entry.get("pricing", {})
        public = [f"{key}={score:g} ({BENCHMARK_SOURCES[key]}, date {entry.get('benchmark_date') or 'unknown'})"
                  for key, score in benchmark.items() if key in BENCHMARK_SOURCES and (not relevant or key in relevant)]
        availability = ("Catalog candidate" if automatic_model(name, entry, date.today().isoformat())
                        else "Outside automatic catalog") if entry else "Historical only"
        yield dict(model=name, name=entry.get("name"), manufacturer=entry.get("manufacturer"),
                   namespace=name.split("/")[0], provider=", ".join(sorted(providers.get(name, ()))) or None,
                   input_usd=pricing["prompt"] * 1_000_000 if "prompt" in pricing else None,
                   output_usd=pricing["completion"] * 1_000_000 if "completion" in pricing else None,
                   context=entry.get("context") or None, tools=("tools" in entry.get("params", [])) if entry else None,
                   modalities=", ".join(entry.get("inputs", [])) or None, availability=availability,
                   public_evidence=" · ".join(public) or None, specialties=", ".join(
                       specialty_name for specialty_name, keys in SPECIALTIES.items()
                       if keys & (set(benchmark) | {task for task, _ in evidence})) or None,
                   requests=operations.get("requests", 0), tokens=operations.get("total_tokens"),
                   input_tokens=operations.get("input_tokens"), output_tokens=operations.get("output_tokens"),
                   error_rate_pct=round(100 * operations["error"] / operations["requests"], 1)
                   if operations.get("requests") else None,
                   confirmed_usd=operations.get("confirmed_usd"), estimated_usd=operations.get("estimated_usd"),
                   latency_ms=operations.get("average_ms"), verified_rate_pct=100 * wins/n if n else None,
                   reviewed=n or None, usd_per_completed=float(unit) if unit is not None else None,
                   selection_reason=latest.get(name),
                   catalog_updated=datetime.fromtimestamp(updated).isoformat(timespec="seconds") if entry and updated else None)
