"""Manage the Continue local YAML profile using protected, verified snapshots."""
import base64
import io
import json
import os
import re
import time
from pathlib import Path

import win32crypt
from filelock import FileLock
from ruamel.yaml import YAML

from rule_manager import continue_installation, digest, safe_file
from storage import DATA, VIRTUAL, atomic, token

LOCAL = "http://127.0.0.1:8000/v1"
DIRECT = "https://openrouter.ai/api/v1"
SECRET = re.compile(r"\s*\$\{\{\s*secrets\.([A-Za-z_][A-Za-z_0-9]*)\s*\}\}\s*")
LEGACY_BACKUP = re.compile(r"config\.[0-9]+(?:\.[a-f0-9]+)?\.bak")
DIRECT_NAME = "Economic Router · OpenRouter Direct"


class ConfigurationError(ValueError):
    pass


def validate(raw):
    try:
        data = YAML().load(raw.decode("utf-8-sig"))
    except Exception:
        raise ConfigurationError("connection.invalid") from None
    if (not isinstance(data, dict) or data.get("schema") != "v1"
            or not isinstance(data.get("name"), str) or not data["name"].strip()
            or not isinstance(data.get("version"), str) or not data["version"].strip()
            or not isinstance(data.get("models", []), list)):
        raise ConfigurationError("connection.invalid")
    for item in data.get("models", []):
        if not isinstance(item, dict):
            raise ConfigurationError("connection.invalid")
        required = ("uses",) if "uses" in item else ("name", "provider", "model")
        if any(not isinstance(item.get(k), str) or not item[k].strip() for k in required):
            raise ConfigurationError("connection.invalid")
    return data


def managed(item):
    if item.get("provider") != "openai":
        return False
    url = item.get("apiBase")
    return (url == LOCAL and item.get("model") in {*VIRTUAL, "economic-router"}
            or url == DIRECT and item.get("name") == DIRECT_NAME)


class Connection:
    def __init__(self, path=None, versions=None, data=DATA):
        directory, detected = continue_installation() if path is None else (path.parent / "rules", [])
        self.path = path or directory.parent / "config.yaml"
        self.versions = detected if versions is None else versions
        self.directory = data / "backups" / "continue-config"
        self.history = self.directory / (digest(os.fsencode(self.path.resolve())) + ".v1.dpapi")


    def read(self):
        if not self.versions or any(not v.startswith("2.") for v in self.versions):
            raise ConfigurationError("connection.version")
        path = safe_file(self.path)
        if not path.is_file():
            raise ConfigurationError("connection.missing")
        return path.read_bytes()

    def records(self):
        if not self.history.exists():
            return []
        try:
            payload = win32crypt.CryptUnprotectData(safe_file(self.history).read_bytes(), None, None, None, 1)[1]
            data = json.loads(payload)
            if data["version"] != 1 or not isinstance(data["records"], list):
                raise ValueError()
            for row in data["records"]:
                self.snapshot(row)
            return data["records"]
        except Exception:
            raise ConfigurationError("connection.backup_invalid") from None

    def snapshot(self, row):
        raw = base64.b64decode(row["content"], validate=True)
        if digest(raw) != row["sha256"]:
            raise ConfigurationError("connection.backup_invalid")
        return raw

    def inspect(self):
        data = validate(self.read())
        entries = [item for item in data.get("models", []) if managed(item)]
        return "direct" if any(item["apiBase"] == DIRECT for item in entries) else "router" if entries else "original"

    def _reference(self, entries):
        for item in entries:
            if (item.get("provider") == "openrouter" or item.get("apiBase") == DIRECT) and isinstance(item.get("apiKey"), str):
                if SECRET.fullmatch(item["apiKey"]):
                    return item["apiKey"]
        # Continue resolves the value itself. Inspect only the variable name.
        env = safe_file(self.path.parent / ".env")
        if env.is_file() and re.search(r"(?m)^\s*(?:export\s+)?OPENROUTER_API_KEY\s*=\s*\S",
                                      env.read_text(encoding="utf-8-sig")):
            return "${{ secrets.OPENROUTER_API_KEY }}"
        raise ConfigurationError("connection.secret")

    def legacy_backups(self):
        return sorted(path for path in self.path.parent.glob("config.*.bak") if LEGACY_BACKUP.fullmatch(path.name))

    def plan(self, action, model=None, catalog=None, legacy=None):
        current = self.read()
        records = self.records()
        if action == "legacy":
            if legacy not in self.legacy_backups():
                raise ConfigurationError("connection.no_backup")
            replacement = safe_file(legacy).read_bytes()
            validate(replacement)
            return current, replacement, True
        if action in ("original", "previous"):
            if not records:
                raise ConfigurationError("connection.no_backup")
            if action == "original":
                record = records[0]
            else:
                for record in reversed(records):
                    if record["after"] == record["sha256"]:
                        continue
                    try:
                        validate(self.snapshot(record))
                    except ConfigurationError:
                        continue
                    break
                else:
                    raise ConfigurationError("connection.no_backup")
            replacement = self.snapshot(record)
            validate(replacement)
            # A changed file requires an explicit conflict confirmation. Invalid current files can be recovered.
            last_change = next((row for row in reversed(records) if row["after"] != row["sha256"]), None)
            conflict = digest(current) != (last_change["after"] if last_change else record["sha256"])
            return current, replacement, conflict
        data = validate(current)
        if action == "backup":
            return current, current, False
        entries = data.setdefault("models", [])
        preserved = [item for item in entries if not managed(item)]
        if action == "direct":
            if model not in (catalog or {}):
                raise ConfigurationError("connection.model")
            entry = dict(name=DIRECT_NAME, provider="openai", model=model, apiBase=DIRECT,
                         apiKey=self._reference(entries), roles=["chat", "edit", "apply"])
            if "tools" in catalog[model]["params"]:
                entry["capabilities"] = ["tool_use"]
            entries[:] = [entry] + preserved
        elif action == "router":
            entries[:] = [dict(provider="openai", apiBase=LOCAL, apiKey=token("continue"),
                               roles=["chat", "edit", "apply"], capabilities=["tool_use"],
                               name="Economic Router · " + profile, model=name)
                          for name, profile in VIRTUAL.items()] + preserved
        else:
            raise ConfigurationError("connection.invalid")
        out = io.StringIO()
        yaml = YAML()
        yaml.preserve_quotes = True
        yaml.dump(data, out)
        replacement = out.getvalue().encode("utf8")
        validate(replacement)
        return current, replacement, False

    def apply(self, plan):
        current, replacement, _ = plan
        validate(replacement)
        self.directory.mkdir(parents=True, exist_ok=True)
        with FileLock(str(self.history) + ".lock", timeout=3):
            if self.read() != current:
                raise ConfigurationError("connection.conflict")
            records = self.records()
            records.append(dict(timestamp=time.time(), sha256=digest(current), after=digest(replacement),
                                content=base64.b64encode(current).decode("ascii")))
            protected = win32crypt.CryptProtectData(
                json.dumps(dict(version=1, records=records)).encode(), None, None, None, None, 1)
            atomic(self.history, protected)
            if self.read() != current:
                raise ConfigurationError("connection.conflict")
            if current != replacement:
                atomic(self.path, replacement)
