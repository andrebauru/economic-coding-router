"""Versioned local usage metadata and reporting over the existing ledger."""
import csv
import hashlib
import io
import json
import re
import sqlite3
import time
import uuid
from collections import defaultdict
from contextlib import closing
from datetime import datetime, timedelta
from decimal import Decimal, InvalidOperation, localcontext

from filelock import FileLock
from storage import restrict


def scope(value):
    # A random UUID supplied by the authenticated client is also the manual binding.
    if not value or not re.fullmatch(r"[\w.-]{1,128}", value, re.ASCII):
        return None
    return hashlib.sha256(value.encode()).hexdigest()


def migrate(path):
    with FileLock(str(path) + ".upgrade.lock", timeout=2):
        with closing(sqlite3.connect(path, timeout=2)) as db, db:
            tables = {row[0] for row in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
            if "usage_metadata_v1" in tables:
                return
            if "usage" in tables:
                backup = path.with_name(f"usage-before-metadata-{uuid.uuid4().hex}.db")
                backup.touch(exist_ok=False)
                restrict(backup)
                with closing(sqlite3.connect(backup)) as target:
                    db.backup(target)
            db.execute("BEGIN IMMEDIATE")
            db.execute("""CREATE TABLE IF NOT EXISTS usage_metadata_v1 (
                usage_id INTEGER PRIMARY KEY, scope TEXT, project TEXT, generation TEXT,
                provider TEXT, total_tokens INTEGER, cache_read INTEGER, cache_write INTEGER,
                reasoning INTEGER, estimated_usd TEXT, confirmed_usd TEXT, rate_class TEXT, inference_ms INTEGER)""")
            db.execute("""CREATE TABLE IF NOT EXISTS projects_v1 (
                id TEXT PRIMARY KEY, scope TEXT UNIQUE, name TEXT NOT NULL,
                started INTEGER NOT NULL, ended INTEGER, paused INTEGER,
                active_seconds INTEGER NOT NULL DEFAULT 0, resumed INTEGER NOT NULL)""")
            db.execute("CREATE INDEX usage_generation_v1 ON usage_metadata_v1(generation)")
            db.execute("CREATE TABLE IF NOT EXISTS usage (at INTEGER, model TEXT, estimated REAL, confirmed REAL)")
            db.execute("CREATE INDEX IF NOT EXISTS usage_at_v1 ON usage(at)")


def project_action(path, action, identifier=None, name=None):
    migrate(path)
    now = int(time.time())
    with closing(sqlite3.connect(path, timeout=2)) as db, db:
        if action == "start":
            name = (name or "").strip()
            if not 1 <= len(name) <= 120 or any(ord(c) < 32 for c in name):
                raise ValueError("Enter a project name of 1–120 characters.")
            identifier = uuid.uuid4().hex
            db.execute("INSERT INTO projects_v1 VALUES (?,?,?,?,NULL,NULL,0,?)",
                       (identifier, scope(identifier), name, now, now))
        elif action == "pause":
            db.execute("""UPDATE projects_v1 SET paused=?, active_seconds=active_seconds+?-resumed
                          WHERE id=? AND ended IS NULL AND paused IS NULL""", (now, now, identifier))
        elif action == "resume":
            db.execute("""UPDATE projects_v1 SET paused=NULL, resumed=?
                          WHERE id=? AND ended IS NULL AND paused IS NOT NULL""", (now, identifier))
        elif action == "end":
            db.execute("""UPDATE projects_v1 SET ended=?, active_seconds=active_seconds+
                          CASE WHEN paused IS NULL THEN ?-resumed ELSE 0 END
                          WHERE id=? AND ended IS NULL""", (now, now, identifier))
        else:
            raise ValueError("Unknown project action")
    return identifier


def project_at_dispatch(path, fingerprint):
    if not fingerprint or not path.is_file():
        return None
    with closing(sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True, timeout=.2)) as db:
        exists = db.execute("SELECT 1 FROM sqlite_master WHERE name='projects_v1'").fetchone()
        if exists:
            row = db.execute("""SELECT id FROM projects_v1
                                WHERE scope=? AND paused IS NULL AND ended IS NULL""", (fingerprint,)).fetchone()
            return row[0] if row else None


def projects(path):
    if not path.is_file():
        return []
    with closing(sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True, timeout=1)) as db:
        if not db.execute("SELECT 1 FROM sqlite_master WHERE name='projects_v1'").fetchone():
            return []
        return db.execute("""SELECT id,name,started,ended,paused,active_seconds,resumed
                             FROM projects_v1 ORDER BY started DESC""").fetchall()


def date_bounds(period, start, end):
    today = datetime.now().date()
    day = timedelta(days=1)
    ranges = {
        "Today": (today, today + day), "Yesterday": (today - day, today),
        "Last 7 days": (today - 6 * day, today + day),
        "Last 30 days": (today - 29 * day, today + day),
        "Current month": (today.replace(day=1), today + day),
        "All time": (None, None), "Custom": (start, end + day),
    }
    first, stop = ranges[period]
    if first and first >= stop:
        raise ValueError("Start date must be on or before end date.")
    return tuple(int(datetime.combine(d, datetime.min.time()).timestamp()) if d else None
                 for d in (first, stop))


def read_usage(path, bounds=(None, None), model="", profile="", project="", fingerprint=None):
    if not path.is_file():
        return []
    with closing(sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True, timeout=1)) as db:
        db.row_factory = sqlite3.Row
        tables = {r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        if "usage" not in tables:
            return []
        stats = "response_stats" in tables
        enriched = "usage_metadata_v1" in tables
        fields = {"profile": "s.profile", "served": "s.served", "input_tokens": "s.input_tokens",
                  "output_tokens": "s.output_tokens", "elapsed_ms": "s.elapsed_ms", "finish": "s.finish"}
        metadata = ("scope", "project", "generation", "provider", "total_tokens", "cache_read",
                    "cache_write", "reasoning", "rate_class", "inference_ms")
        selection = [f"{expr if stats else 'NULL'} AS {name}" for name, expr in fields.items()]
        selection += [f"{'m.' + name if enriched else 'NULL'} AS {name}" for name in metadata]
        selection += [
            f"{'COALESCE(m.estimated_usd,u.estimated)' if enriched else 'u.estimated'} AS estimated_usd",
            f"{'COALESCE(m.confirmed_usd,u.confirmed)' if enriched else 'u.confirmed'} AS confirmed_usd",
        ]
        joins = (" LEFT JOIN response_stats s ON s.usage_id=u.rowid" if stats else "")
        joins += (" LEFT JOIN usage_metadata_v1 m ON m.usage_id=u.rowid" if enriched else "")
        joins += (" LEFT JOIN decisions_v1 d ON d.usage_id=u.rowid" if "decisions_v1" in tables else "")
        selection.append("d.reason AS reason" if "decisions_v1" in tables else "NULL AS reason")
        clauses, parameters = [], []
        for value, clause in ((bounds[0], "at>=?"), (bounds[1], "at<?"),
                              (model or None, "COALESCE(served,model)=?"),
                              (profile or None, "profile=?"), (fingerprint, "scope=?")):
            if value is not None:
                clauses.append(clause)
                parameters.append(value)
        if project == "Unassigned":
            clauses.append("project IS NULL")
        elif project:
            clauses.append("(project=? OR scope=?)")
            parameters.extend((project, project))
        where = " WHERE " + " AND ".join(clauses) if clauses else ""
        # Use one canonical confirmed charge per generation across all filter ranges.
        charge = """CASE WHEN m.generation IS NOT NULL AND u.rowid != COALESCE((
                    SELECT MIN(a.usage_id) FROM usage_metadata_v1 a
                    WHERE a.generation=m.generation AND a.confirmed_usd IS NOT NULL), (
                    SELECT MIN(a.usage_id) FROM usage_metadata_v1 a WHERE a.generation=m.generation))
                    THEN 1 ELSE 0 END""" if enriched else "0"
        query = (f"SELECT * FROM (SELECT u.rowid AS id,u.at,u.model,{','.join(selection)},"
                 f"{charge} AS duplicate FROM usage u{joins}){where} ORDER BY at DESC,id DESC")
        rows = [dict(row) for row in db.execute(query, parameters)]
    for row in rows:
        if row["total_tokens"] is None and None not in (row["input_tokens"], row["output_tokens"]):
            row["total_tokens"] = row["input_tokens"] + row["output_tokens"]
        for field in ("estimated_usd", "confirmed_usd"):
            if row[field] is not None:
                try:
                    amount = Decimal(str(row[field]))
                    row[field] = str(amount) if amount.is_finite() and amount >= 0 else None
                except InvalidOperation:
                    row[field] = None
        if row["duplicate"]:
            row["confirmed_usd"] = row["estimated_usd"] = None
        row["status"] = outcome(row["finish"])
        if (row["finish"] or "").startswith("rejected"):
            row["rate_class"] = None
        row["date"] = datetime.fromtimestamp(row.pop("at")).isoformat(timespec="seconds")
        if row["confirmed_usd"] is not None:
            row["rate_class"] = "Paid" if Decimal(row["confirmed_usd"]) else "Free"
    return rows


def outcome(finish):
    if (finish or "").startswith(("HTTP 4", "rejected")):
        return "Rejected"
    if (finish or "").startswith("HTTP 5") or finish in ("transport", "error"):
        return "Error"
    if finish in ("stop", "tool_calls", "function_call"):
        return "Delivered"
    return "Other"


def money_total(values):
    if not values:
        return None
    with localcontext() as context:
        context.prec = 128
        return str(sum(values, Decimal(0)))


def summarize(rows):
    result = {"requests": len(rows)}
    for key in ("input_tokens", "output_tokens", "total_tokens", "cache_read", "cache_write", "reasoning"):
        values = [row[key] for row in rows if row[key] is not None]
        result[key] = sum(values) if values else None
        result[f"{key}_reported"] = len(values)
    for key in ("confirmed_usd", "estimated_usd"):
        values = [Decimal(row[key]) for row in rows if row[key] is not None]
        result[key] = money_total(values)
    unknown = [row for row in rows if row["confirmed_usd"] is None and not row["duplicate"]]
    estimated_only = [Decimal(row["estimated_usd"]) for row in unknown if row["estimated_usd"] is not None]
    result["estimated_only_usd"] = money_total(estimated_only)
    result["unknown_confirmed"] = len(unknown)
    result["unknown_cost"] = len(unknown) - len(estimated_only)
    result["duplicate_generations"] = sum(row["duplicate"] for row in rows)
    for status in ("Rejected", "Error", "Delivered", "Other"):
        result[status.lower()] = sum(row["status"] == status for row in rows)
    for rate in ("Free", "Paid"):
        result[rate.lower()] = sum(row["rate_class"] == rate for row in rows)
    result["unknown_rate"] = len(rows) - result["free"] - result["paid"]
    elapsed = [row["elapsed_ms"] for row in rows if row["elapsed_ms"] is not None]
    result["average_ms"] = round(sum(elapsed) / len(elapsed), 1) if elapsed else None
    inference = [row["inference_ms"] for row in rows if row["inference_ms"] is not None]
    result["inference_ms"] = sum(inference) if inference else None
    result["models"] = sorted({row["served"] or row["model"] for row in rows if row["served"] or row["model"]})
    result["profiles"] = sorted({row["profile"] for row in rows if row["profile"]})
    return result


def grouped(rows, key):
    groups = defaultdict(list)
    for row in rows:
        groups[key(row)].append(row)
    return {name: summarize(group) for name, group in sorted(groups.items())}


def export(rows, kind, filters, sessions):
    fields = ("id", "date", "project", "scope", "model", "served", "provider", "profile", "status",
              "input_tokens", "output_tokens", "total_tokens", "cache_read", "cache_write",
              "reasoning", "confirmed_usd", "estimated_usd", "rate_class", "elapsed_ms", "inference_ms", "duplicate")
    if kind == "CSV":
        project_fields = ("project_name", "project_start", "project_end", "project_wall_seconds")
        fields += project_fields
        accounts = {session["id"]: session for session in sessions}
        output = io.StringIO(newline="")
        writer = csv.DictWriter(output, fields, extrasaction="ignore")
        writer.writeheader()
        for row in rows:
            session = accounts.get(row["project"], {})
            values = dict(row, **dict(zip(project_fields, (
                session.get("name"), session.get("start"), session.get("end"), session.get("wall_seconds")
            ))))
            writer.writerow({key: "'" + val if isinstance(val, str) and val.lstrip().startswith(
                ("=", "+", "-", "@")) else val for key, val in values.items()})
        return output.getvalue()
    if kind == "JSON":
        return json.dumps(dict(filters=filters, summary=summarize(rows), projects=sessions,
                               requests=[{key: row[key] for key in fields} for row in rows]),
                          ensure_ascii=False, indent=2)
    lines = ["# Usage report", "", "Local time · " + " · ".join(filters), ""]
    for key, value in summarize(rows).items():
        lines.append(f"- {key.replace('_', ' ')} – {display(value)}")
    project_usage = grouped([row for row in rows if row["project"]], lambda r: r["project"])
    for session in sessions:
        identifier = session["id"]
        label = re.sub(r"([\\`*_[\]<>])", r"\\\1", session["name"])
        lines += ["", f"## {label} ({identifier})",
                  f"- Start – {session['start']}", f"- End – {display(session['end'])}",
                  f"- Wall-clock elapsed (seconds) – {session['wall_seconds']}"]
        values = project_usage.get(identifier)
        if values:
            lines += [f"- {key.replace('_', ' ')} – {display(value)}" for key, value in values.items()]
    return "\n".join(lines) + "\n"


def display(value):
    if value is None:
        return "Unknown"
    if isinstance(value, list):
        return ", ".join(value) or "—"
    return str(value)
