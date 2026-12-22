"""Local inventory and explicit archival of immutable snapshots of rotated logs."""
import gzip
import json
import math
import stat
from dataclasses import asdict, dataclass
from logging.handlers import RotatingFileHandler
from pathlib import Path
from statistics import mean
import re
import time

from rule_manager import safe_file, digest
from storage import atomic

DAY = 86400
ARCHIVE_NAME = re.compile(r"(?:router|server)\.log\.[1-9][0-9]*-[a-f0-9]{64}\.gz|health-[0-9]+-[a-f0-9]{64}\.json\.gz")


@dataclass(frozen=True)
class Retention:
    log_mib: int = 5
    log_copies: int = 3
    metric_days: int = 7
    archive_days: int = 30
    temporary_hours: int = 24
    active_seconds: int = 30
    idle_seconds: int = 300
    auto_delete: bool = False

    def __post_init__(self):
        bounds = {"log_mib": (1, 100), "log_copies": (1, 10), "metric_days": (1, 30),
                  "archive_days": (1, 365), "temporary_hours": (1, 720),
                  "active_seconds": (15, 300), "idle_seconds": (30, 1800)}
        if any(type(getattr(self, key)) is not int or not low <= getattr(self, key) <= high
               for key, (low, high) in bounds.items()):
            raise ValueError("Invalid retention settings.")
        if type(self.auto_delete) is not bool or self.idle_seconds < self.active_seconds:
            raise ValueError("Invalid retention settings.")


def safe_directory(directory, root):
    if not directory.is_relative_to(root):
        raise ValueError("Outside managed storage.")
    for item in (root, *(root / parent for parent in reversed(directory.relative_to(root).parents)), directory):
        if item.is_symlink():
            raise ValueError("Storage directory is linked.")
        if item.exists() and (not item.is_dir()
                              or item.lstat().st_file_attributes & stat.FILE_ATTRIBUTE_REPARSE_POINT):
            raise ValueError("Storage directory is unsafe.")
    return directory
ROTATED = re.compile(r"(?:router|server)\.log\.[1-9][0-9]*")


class RuntimeStorage:
    def __init__(self, data):
        self.data = data.absolute()
        self.root = self.data / "storage"
        self.logs = self.root / "logs"
        self.metrics = self.root / "metrics"
        self.archives = self.root / "archives"
        self.metrics_file = self.metrics / "health-v1.json"
        self.settings_file = self.root / "retention-v1.json"
        self.maintenance_file = self.root / "maintenance-v1.json"
        self.cache = self.data / "cache"
        self.tmp = self.data / "tmp"
        self.backups = self.data / "backups"

    def directory(self, path, create=False):
        safe_directory(path, self.data)
        if create:
            path.mkdir(parents=True, exist_ok=True)
        return path

    def settings(self):
        try:
            self.directory(self.root)
            data = json.loads(safe_file(self.settings_file).read_text(encoding="utf8"))
            if data.pop("version") == 1:
                return Retention(**data)
        except (OSError, ValueError, KeyError, TypeError, AttributeError):
            pass
        return Retention()

    def save_settings(self, policy):
        self.directory(self.root, create=True)
        atomic(self.settings_file, json.dumps(dict(version=1, **asdict(policy))).encode())

    def _archive(self, name, payload):
        checksum = digest(payload)
        if name.endswith(".json"):
            name = name[:-5] + "-" + checksum + ".json"
        else:
            name += "-" + checksum
        target = self.directory(self.archives, create=True) / (name + ".gz")
        if not safe_file(target).exists():
            atomic(target, gzip.compress(payload, mtime=0))
        return target

    def restore(self, name):
        if not ARCHIVE_NAME.fullmatch(name):
            raise ValueError("Invalid archive.")
        source = safe_file(self.directory(self.archives) / name)
        with gzip.open(source, "rb") as file:
            content = file.read(101 * 1024 * 1024)
        checksum = name.split("-")[-1].split(".")[0]
        if digest(content) != checksum:
            raise ValueError("Invalid archive checksum.")
        target = self.directory(self.root / "restored", create=True) / name.removesuffix(".gz")
        if safe_file(target).exists():
            raise FileExistsError(target.name)
        atomic(target, content)
        return target

    def last_cleanup(self):
        try:
            self.directory(self.root)
            return json.loads(safe_file(self.maintenance_file).read_text(encoding="utf8"))["last_cleanup"]
        except (OSError, ValueError, TypeError, KeyError):
            return None

    def sample_health(self, state, info, failures, now=None):
        now = int(time.time() if now is None else now)
        self.directory(self.metrics)
        try:
            data = json.loads(safe_file(self.metrics_file).read_text(encoding="utf8"))
            rows = data["samples"] if data["version"] == 1 and isinstance(data["samples"], list) else []
        except (OSError, ValueError, TypeError, KeyError):
            rows = []
        policy = self.settings()
        self.directory(self.metrics)
        rows = [row for row in rows if isinstance(row, dict) and type(row.get("time")) is int and row["time"] <= now]
        expired = {}
        retained = []
        for row in rows:
            if row["time"] // DAY < (now - policy.metric_days * DAY) // DAY:
                expired.setdefault(row["time"] // DAY, []).append(row)
            else:
                retained.append(row)
        for day, group in expired.items():
            summary = dict(version=1, day=day, samples=len(group),
                           ready=sum(row.get("state") == "RUNNING" for row in group))
            for key in ("cpu", "rss", "active", "failures"):
                values = [row[key] for row in group if type(row.get(key)) in (int, float) and math.isfinite(row[key])]
                if values:
                    summary[key] = dict(min=min(values), max=max(values), average=mean(values))
            self._archive(f"health-{day}.json", json.dumps(summary, sort_keys=True).encode())
        retained = retained[-((policy.metric_days + 1) * DAY // policy.active_seconds - 1):]
        retained.append(dict(time=now, state=state, online=info.get("connected"),
                             active=info.get("active_requests", 0), failures=failures,
                             cpu=info.get("cpu"), rss=info.get("rss")))
        self.directory(self.metrics, create=True)
        atomic(self.metrics_file, json.dumps(dict(version=1, samples=retained)).encode())

    def cleanup_preview(self, now=None, archives=False):
        now = time.time() if now is None else now
        policy = self.settings()
        plan = []
        for directory in (self.logs, self.metrics, self.archives, self.tmp):
            try:
                self.directory(directory)
            except ValueError:
                continue
            for path in directory.iterdir() if directory.is_dir() else ():
                archive = directory == self.archives and ARCHIVE_NAME.fullmatch(path.name)
                temp = path.name.startswith(".ecr-write-")
                if not temp and not (archive and archives):
                    continue
                try:
                    info = safe_file(path).stat()
                except (OSError, ValueError):
                    continue
                age = policy.archive_days * DAY if archive else policy.temporary_hours * 3600
                if info.st_mtime < now - age:
                    plan.append((path, info.st_size, info.st_mtime_ns))
        return plan

    def cleanup(self, plan, archives=False):
        unchanged = set(self.cleanup_preview(archives=archives)).intersection(plan)
        removed = 0
        for path, _, _ in unchanged:
            try:
                safe_file(path).unlink()
                removed += 1
            except (OSError, ValueError):
                continue
        if removed:
            atomic(self.directory(self.root, create=True) / self.maintenance_file.name,
                   json.dumps({"last_cleanup": int(time.time())}).encode())
        return removed

    def inventory(self):
        result = {}
        for name in ("logs", "metrics", "archives", "cache", "tmp", "backups"):
            directory = getattr(self, name)
            count = size = 0
            pending = [directory]
            while pending:
                current = pending.pop()
                try:
                    self.directory(current)
                except ValueError:
                    continue
                for path in current.iterdir() if current.is_dir() else ():
                    if path.is_dir():
                        pending.append(path)
                        continue
                    try:
                        size += safe_file(path).stat().st_size
                        count += 1
                    except (OSError, ValueError):
                        continue
            result[name] = count, size
        return result

    def preview(self):
        result = []
        self.directory(self.logs)
        self.directory(self.archives)
        for path in self.logs.glob("*.log.*"):
            if not ROTATED.fullmatch(path.name):
                continue
            try:
                payload = safe_file(path).read_bytes()
            except (OSError, ValueError):
                continue
            if not (self.archives / f"{path.name}-{digest(payload)}.gz").exists():
                result.append((path.name, digest(payload)))
        return result

    def archive(self, plan):
        self.directory(self.logs)
        for name, checksum in plan:
            if not ROTATED.fullmatch(name):
                raise ValueError("Invalid archive source.")
            try:
                payload = safe_file(self.logs / name).read_bytes()
            except FileNotFoundError:
                continue
            if digest(payload) == checksum:
                self._archive(name, payload)



class RuntimeLogHandler(RotatingFileHandler):
    def __init__(self, data, name):
        self.manager = RuntimeStorage(data)
        policy = self.manager.settings()
        super().__init__(safe_file(self.manager.directory(self.manager.logs, create=True) / name),
                         maxBytes=policy.log_mib * 1024 * 1024, backupCount=policy.log_copies, encoding="utf8")

    def doRollover(self):
        oldest = Path(f"{self.baseFilename}.{self.backupCount}")
        if safe_file(oldest).exists():
            self.manager._archive(oldest.name, oldest.read_bytes())
        super().doRollover()
