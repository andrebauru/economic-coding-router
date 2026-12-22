"""Summarize stability.py CSVs. Does not contact any remote service."""
import argparse
import csv
import time
from collections import defaultdict
from pathlib import Path
from statistics import mean

ROOT = Path(__file__).resolve().parents[2]
REPORTS = ROOT / "tests" / "reports" / "stability"
METRICS = ROOT / "storage" / "metrics"


def rows(path):
    if not path.exists():
        return []
    with path.open(newline="") as f:
        return [r for r in csv.DictReader(f) if all(v is not None and v != "" for v in r.values())]


def summarize(prefix="stability", watch=False):
    result = ["# Estabilidade / Endurance", "",
              "Medições por amostragem, sem inferência real. Simulated upstream, sampled availability. "
              "CPU % of one core. RSS in MiB. Latency in ms. / CPU relativa a um núcleo. RSS em MiB. Latência em ms.", "",
              "|Target min|Observed s|Samples|Available|Errors|API restarts|CPU mean|RSS max|Handles min–max|Threads max|Processes max|Connections max|Health mean / max|",
              "|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
    detail = ["", "## Processos / Processes", "",
              "Após 60 segundos. Handles inicial, mínimo, máximo e final. After 60 seconds. First, minimum, maximum and last handle count.",
              "", "|Target min|Role|Handles|Threads range|Files range|Connections range|RSS range|CPU mean|",
              "|---|---|---|---|---|---|---|---|"]
    complete = True
    for minutes in (30, 120, 480, 1440):
        archived = REPORTS / f"{prefix}-{minutes}.csv"
        timestamped = sorted(REPORTS.glob(f"{prefix}-{minutes}-[0-9]*.csv"), reverse=True)
        path = next((item for item in timestamped if not item.name.endswith(".process.csv")), archived)
        by_process = path.with_suffix(".process.csv")
        active = sorted((METRICS / "stability").glob(f"{prefix}-{minutes}-*.partial.csv"), reverse=True)
        if watch and active and (not timestamped or active[0].name > path.name):
            path = active[0]
            by_process = METRICS / "processes" / path.name.replace(".partial.csv", ".partial.process.csv")
            complete = False
        data = rows(path)
        if not data or float(data[-1]["elapsed_s"]) < 60*minutes:
            complete = False
        if not data:
            continue
        def values(key):
            return [float(r[key]) for r in data]
        last = data[-1]
        result.append(f"|{minutes}|{last['elapsed_s']}|{len(data)}|{sum(values('available')):.0f}/{len(data)}|"
                      f"{last['errors']}|{last['restarts']}|{mean(values('cpu_pct_one_core')):.2f}|"
                      f"{max(values('rss_MiB')):.2f}|{min(values('handles')):g}–{max(values('handles')):g}|"
                      f"{max(values('threads')):g}|{max(values('processes')):g}|{max(values('connections')):g}|"
                      f"{mean(values('health_ms')):.2f} / {max(values('health_ms')):.2f}|")
        groups = defaultdict(list)
        for row in rows(by_process):
            if float(row["elapsed_s"]) >= 60:
                groups[row["role"]].append(row)
        for role, group in sorted(groups.items()):
            handles = [int(item["handles"]) for item in group]
            ranges = []
            for key in ["threads", "open_files", "connections", "rss_MiB"]:
                nums = [round(float(item[key]), 2) for item in group]
                ranges.append(f"{min(nums)}–{max(nums)}")
            detail.append(f"|{minutes}|{role}|{handles[0]}, {min(handles)}, {max(handles)}, {handles[-1]}|"
                          + "|".join(ranges) + f"|{mean(float(item['cpu_pct_one_core']) for item in group):.2f}|")
    return "\n".join(result + detail) + "\n", complete


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--watch", action="store_true")
    parser.add_argument("--revision", action="store_true")
    args = parser.parse_args()
    REPORTS.mkdir(parents=True, exist_ok=True)
    deadline = time.monotonic() + 25 * 3600
    while True:
        text, done = summarize("stability-recheck" if args.revision else "stability", watch=args.watch)
        (REPORTS / ("soak-recheck.md" if args.revision else "soak-live.md")).write_text(text, encoding="utf8")
        if not args.watch or done or time.monotonic() > deadline:
            break
        time.sleep(60)
