"""Manage only explicitly installed Continue Markdown rules."""
import hashlib
import json
import os
import stat
from pathlib import Path
from uuid import uuid4

from filelock import FileLock
from ruamel.yaml import YAML

from storage import DATA, ROOT, atomic

BUNDLE_VERSION = 4
BUNDLE = ROOT / "rules"
NAMES = ("windows-terminal", "clean-code", "project-architecture", "creative-design",
         "token-economy", "security", "internationalization", "github-publishing",
         "workspace-integrity", "storage-management")

# Existing user rules can cover these topics under a different file name.
TOPIC_TITLES = {
    "windows-terminal": {"windows terminal rules"},
    "clean-code": {"clean code standards"},
    "project-architecture": {"project architecture standards"},
    "creative-design": {"creative design standards"},
    "workspace-integrity": {"workspace integrity rules"},
    "storage-management": {"storage and artifact management"},
}


def rule_parts(raw):
    lines = raw.decode("utf-8-sig").splitlines()
    stop = lines.index("---", 1)
    front = YAML(typ="safe").load("\n".join(lines[1:stop]))
    heading = next((line[2:].strip().casefold() for line in lines[stop + 1:] if line.startswith("# ")), "")
    return {str(front.get("name", "")).strip().casefold(), heading} - {""}, " ".join(
        " ".join(lines[stop + 1:]).split())


def continue_installation():
    home = Path.home()
    root = Path(os.environ.get("CONTINUE_GLOBAL_DIR") or home / ".continue").expanduser().resolve()
    versions = set()
    for editor in (".vscode", ".vscode-insiders", ".cursor", ".windsurf"):
        for item in (home / editor / "extensions").glob("continue.continue-*/package.json"):
            try:
                meta = json.loads(item.read_text(encoding="utf-8"))
                if meta.get("publisher") == "Continue" or meta.get("publisher") == "continue":
                    versions.add(meta["version"])
            except (OSError, ValueError, KeyError):
                continue
    return root / "rules", sorted(versions)


def safe_file(path):
    if path.is_symlink() or (path.exists() and (
        not path.is_file() or path.lstat().st_file_attributes & stat.FILE_ATTRIBUTE_REPARSE_POINT
    )):
        raise ValueError(f"Unsafe file path: {path.name}")
    return path


def validate(raw):
    if len(raw) > 65536:
        raise ValueError("Rule exceeds 64 KiB.")
    lines = raw.decode("utf-8-sig").splitlines()
    if not lines or lines[0] != "---" or "---" not in lines[1:]:
        raise ValueError("Add Markdown YAML frontmatter with a name.")
    stop = lines.index("---", 1)
    front = YAML(typ="safe").load("\n".join(lines[1:stop]))
    if not isinstance(front, dict) or not isinstance(front.get("name"), str) or not front["name"].strip():
        raise ValueError("Rule needs a frontmatter name.")
    if not any(line.strip() for line in lines[stop + 1:]):
        raise ValueError("Rule body is empty.")
    if front.get("invokable"):
        raise ValueError("Invokable Markdown is discovered as a command in Continue. Use a rule file.")
    if "description" in front and not isinstance(front["description"], str):
        raise ValueError("description must be text.")
    if "alwaysApply" in front and type(front["alwaysApply"]) is not bool:
        raise ValueError("alwaysApply must be true or false.")
    for key in ("globs", "regex"):
        value = front.get(key)
        if key in front and not (isinstance(value, str) or isinstance(value, list)
                                 and all(isinstance(item, str) for item in value)):
            raise ValueError(f"{key} must be text or a list of text.")
    return raw


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


class Rules:
    def __init__(self, directory, data=DATA):
        self.directory = directory
        self.state = data / "continue-rules-v1.json"
        self.backups = data / "backups" / "continue-rules"

    def _path(self, name):
        if name not in NAMES:
            raise ValueError("Unknown bundle rule.")
        return safe_file(self.directory / f"{name}.md")

    def _state(self):
        if not self.state.exists():
            return {}
        data = json.loads(self.state.read_text(encoding="utf-8"))
        return data.get(str(self.directory), {})

    def _save(self, managed):
        data = json.loads(self.state.read_text(encoding="utf-8")) if self.state.exists() else {}
        data[str(self.directory)] = managed
        atomic(self.state, json.dumps(data, indent=2).encode())

    def bundled(self, name):
        self._path(name)
        return validate((BUNDLE / f"{name}.md").read_bytes())

    def overlap(self, name, raw=None):
        path = self._path(name)
        names, body = rule_parts(raw or self.bundled(name))
        names.update(TOPIC_TITLES.get(name, ()))
        for sibling in self.directory.glob("*.md"):
            if sibling == path:
                continue
            try:
                other_names, other_body = rule_parts(safe_file(sibling).read_bytes())
            except (OSError, ValueError, TypeError, AttributeError):
                continue
            if names.intersection(other_names) or body == other_body:
                return sibling.name
        return None

    def status(self, name):
        path = self._path(name)
        entry = self._state().get(name)
        if not path.exists():
            if entry:
                return "Disabled / missing"
            return "Rule topic already covered" if self.overlap(name) else "Available"
        if not entry or not entry.get("active"):
            return "Custom file · protected"
        if digest(path.read_bytes()) != entry["hash"]:
            return "Managed · locally modified"
        version = entry["version"]
        if version != "custom" and digest(path.read_bytes()) != digest(self.bundled(name)):
            return "Bundle update available"
        return "Installed · customized" if version == "custom" else f"Installed · bundle v{version}"

    def preview(self, name):
        path = self._path(name)
        entry = self._state().get(name)
        if path.exists():
            return path.read_bytes()
        if entry and not entry.get("active"):
            return entry["content"].encode()
        return self.bundled(name)

    def change(self, name, action, confirm, content=None):
        """Confirm any client write and preserve a snapshot before replacing a file."""
        path = self._path(name)
        current = path.read_bytes() if path.exists() else None
        managed = self._state()
        entry = managed.get(name)
        if current is not None and (not entry or not entry.get("active")):
            raise ValueError(f"{path.name} is a custom file. Move it yourself before installing.")
        if action == "disable" and current is None:
            return False
        if action == "enable" and current is not None:
            return False
        if action == "disable":
            replacement = None
        elif action == "enable":
            replacement = self.preview(name)
        elif action in ("edit", "import"):
            replacement = validate(content)
        elif action in ("install", "update", "restore"):
            replacement = self.bundled(name)
        else:
            raise ValueError("Unknown rule operation.")
        keep_disabled = entry and not entry.get("active") and action in ("edit", "import", "update", "restore")
        if keep_disabled:
            if replacement == entry["content"].encode():
                return False
        elif replacement == current:
            return False
        modified = current is not None and digest(current) != entry["hash"]
        message = f"{action.capitalize()} {path.name} in Continue?"
        if modified:
            message += "\nOverwrite or move the locally modified rule after saving a backup?"
        if not confirm(message):
            return False
        with FileLock(str(self.state) + ".lock", timeout=2):
            if replacement is not None and not keep_disabled:
                if self.overlap(name, replacement):
                    raise ValueError("A Continue rule already covers this name or content.")
            if self._state() != managed or (path.read_bytes() if path.exists() else None) != current:
                raise ValueError("Rule or manifest changed. Review it again.")
            if current is not None:
                self.backups.mkdir(parents=True, exist_ok=True)
                atomic(self.backups / f"{name}-{uuid4().hex}.md", current)
            self.directory.mkdir(parents=True, exist_ok=True)
            if replacement is None:
                path.unlink()
            elif not keep_disabled:
                atomic(path, replacement)
            active = replacement is not None and not keep_disabled
            saved = current if replacement is None else replacement
            version = BUNDLE_VERSION if saved == self.bundled(name) else "custom"
            managed[name] = dict(hash=digest(saved), version=version, active=active,
                                 **({} if active else {"content": saved.decode("utf-8-sig")}))
            try:
                self._save(managed)
            except Exception:
                if current is None:
                    path.unlink(missing_ok=True)
                else:
                    atomic(path, current)
                raise
        return True
