"""Private author preferences and explicitly generated repository material."""
import json
import re
import subprocess
from uuid import uuid4
from importlib import metadata
from pathlib import Path
from urllib.parse import urlsplit

import httpx

from filelock import FileLock
from rule_manager import safe_file
from storage import DATA, atomic

FIELDS = ("name", "title", "brand", "website", "github", "linkedin", "email",
          "license", "language", "visibility")
LICENSES = {
    "MIT": "Permissive with attribution.",
    "Apache-2.0": "Permissive with explicit patent terms and notice obligations.",
    "BSD-2-Clause": "Permissive with copyright and disclaimer retention.",
    "BSD-3-Clause": "BSD terms with a non-endorsement clause.",
    "GPL-3.0-only": "Strong copyleft on distribution.",
    "LGPL-3.0-only": "Library copyleft with conditions for linking.",
    "AGPL-3.0-only": "Strong copyleft including network use obligations.",
    "MPL-2.0": "File-level copyleft.",
    "Proprietary": "Terms supplied and approved by the owner.",
    "Custom": "Terms supplied and approved by the owner.",
}


def load_profile(data=DATA):
    path = data / "author-v1.json"
    return json.loads(path.read_text(encoding="utf-8")) if path.is_file() else {}


def save_profile(profile, data=DATA):
    if profile.get("license") and profile["license"] not in LICENSES:
        raise ValueError("Unknown license choice.")
    value = {key: profile.get(key, "").strip() for key in FIELDS}
    if any(len(item) > 240 or any(ord(c) < 32 for c in item) for item in value.values()):
        raise ValueError("Profile fields must be single lines of at most 240 characters.")
    atomic(data / "author-v1.json", json.dumps(value, ensure_ascii=False, indent=2).encode())


def readme_sections(profile, selected_license):
    # Every value remains plain text, including Markdown punctuation supplied by the user.
    def escape(value):
        return re.sub(r"([\\`*_{}\[\]<>|])", r"\\\1", value)
    name = escape(profile.get("name", ""))
    signature = " · ".join(escape(profile[k]) for k in ("title", "brand") if profile.get(k))
    developed = "Desenvolvido por" if profile.get("language") == "PT-BR" else "Developed by"
    heading = "Licença" if profile.get("language") == "PT-BR" else "License"
    lines = [f"## {heading}", ""]
    if selected_license and selected_license in LICENSES and selected_license not in {"Custom", "Proprietary"}:
        lines += [f"[![License](https://img.shields.io/badge/license-{selected_license.replace('-', '--')}-blue)](LICENSE)",
                  "", f"[{selected_license}](LICENSE)", ""]
    elif selected_license:
        lines += [f"[{selected_license}](LICENSE)", ""]
    if name:
        lines += [f"{developed} {name}" + (f" | {signature}" if signature else "")]
    lines.extend(escape(profile[k]) for k in ("website", "github", "linkedin", "email") if profile.get(k))
    return "\n".join(lines).strip() + "\n"


def license_text(identifier, client):
    if identifier in {"Custom", "Proprietary"} or identifier not in LICENSES:
        raise ValueError("Supply approved terms for this license.")
    def fetch(spdx_id):
        response = client.get(f"https://raw.githubusercontent.com/spdx/license-list-data/main/text/{spdx_id}.txt")
        response.raise_for_status()
        raw = response.content
        if not raw or len(raw) > 200_000:
            raise ValueError("Unexpected SPDX license text.")
        return raw.decode("utf-8")

    terms = fetch(identifier)
    if identifier == "LGPL-3.0-only":
        terms += "\n\nIncorporated terms — GNU General Public License v3\n\n" + fetch("GPL-3.0-only")
    return terms


def dependency_notes(selected, requirements):
    notes = []
    for line in requirements.read_text(encoding="utf-8").splitlines():
        match = re.match(r"[A-Za-z0-9_.-]+", line)
        if not match:
            continue
        name = match.group()
        try:
            info = metadata.metadata(name)
        except metadata.PackageNotFoundError:
            continue
        declared = " ".join(filter(None, [info.get("License-Expression"), info.get("License"),
                                          *info.get_all("Classifier", [])]))
        if re.search(r"\b(?:A?GPL|General Public License)\b", declared, re.I):
            notes.append(f"{name} declares copyleft terms. Check linking and distribution obligations "
                         f"before distributing the project under {selected}.")
    return notes


def git_details(directory):
    def git(*args):
        result = subprocess.run(["git", "-C", str(directory), *args], check=True, capture_output=True,
                                encoding="utf-8", errors="replace", timeout=5,
                                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        return result.stdout.strip()

    root = Path(git("rev-parse", "--show-toplevel"))
    try:
        remote = git("remote", "get-url", "--push", "origin")
    except subprocess.CalledProcessError:
        remote = None
    if remote and "://" in remote:
        url = urlsplit(remote)
        remote = f"{url.scheme}://{url.hostname}{url.path}"
    status = git("status", "--porcelain")
    return dict(root=str(root), branch=git("branch", "--show-current") or "Detached HEAD",
                remote=remote, changes=len(status.splitlines()), license_files=[
                    item.name for item in root.iterdir()
                    if item.is_file() and item.name.upper().split(".")[0] in {"LICENSE", "COPYING", "LICENCE"}])


def copyright_notice(terms, year, holder):
    if not re.fullmatch(r"\d{4}(?:-\d{4})?", year) or not 1 <= len(holder) <= 200 or not holder.isprintable():
        raise ValueError("Enter a copyright year and holder as they should appear in the license.")
    return terms.replace("<year>", year, 1).replace("<copyright holders>", holder, 1).replace("<owner>", holder, 1)


README_START = "<!-- economic-coding-router:license -->"
README_STOP = "<!-- /economic-coding-router:license -->"


def license_readme(current, profile, identifier):
    section = f"{README_START}\n{readme_sections(profile, identifier)}{README_STOP}"
    if current.count(README_START) == current.count(README_STOP) == 1:
        before, start, after = current.partition(README_START)
        _, stop, remainder = after.partition(README_STOP)
        if start and stop:
            return before + section + remainder
    if README_START in current or README_STOP in current:
        raise ValueError("The README license markers need review before updating.")
    if re.search(r"^#{1,6} +[^\n]*(?:license|licen[çc]a)|\]\([^\n]*LICENSE", current, re.I | re.M):
        raise ValueError("The README already references a license. Preserve and review that section manually.")
    separator = "\n\n" if current else ""
    return current.rstrip() + separator + section + "\n"


def apply_license(root, expected, updates, data=DATA):
    """Back up the exact reviewed versions and roll back if a later write fails."""
    with FileLock(str(data / "author-license.lock"), timeout=3):
        paths = {name: safe_file(root / name) for name in updates}
        if any((path.read_bytes() if path.exists() else None) != expected[name]
               for name, path in paths.items()):
            raise ValueError("Repository files changed since review.")
        backup = data / "backups" / "licenses" / uuid4().hex
        for name, path in paths.items():
            if expected[name] is not None:
                backup.mkdir(parents=True, exist_ok=True)
                atomic(backup / name, expected[name])
        written = []
        try:
            for name, path in paths.items():
                atomic(path, updates[name].encode("utf-8"))
                written.append(name)
        except BaseException:
            for name in reversed(written):
                if expected[name] is None:
                    paths[name].unlink(missing_ok=True)
                else:
                    atomic(paths[name], expected[name])
            raise
