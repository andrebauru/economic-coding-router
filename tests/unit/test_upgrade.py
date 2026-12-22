"""Regression tests for isolated configuration and ledger upgrades."""
import json
import sqlite3
import subprocess
import tempfile
import unittest
from contextlib import closing
from datetime import date
from decimal import Decimal
from pathlib import Path
from unittest.mock import patch

import httpx

import author_profile as author
import server
from model_intelligence import review_rows
from rule_manager import NAMES, Rules
from usage import date_bounds, export, project_action, project_at_dispatch, read_usage, scope, summarize


class LocalUpgradeTests(unittest.TestCase):
    def setUp(self):
        base = tempfile.TemporaryDirectory()
        self.addCleanup(base.cleanup)
        self.path = Path(base.name)

    def test_storage_archives_only_reviewed_rotated_logs(self):
        import gzip
        import os
        from storage_management import RuntimeStorage

        manager = RuntimeStorage(self.path)
        manager.logs.mkdir(parents=True)
        active = manager.logs / "server.log"
        rotated = manager.logs / "server.log.1"
        active.write_bytes(b"active")
        rotated.write_bytes(b"reviewed")
        ledger = self.path / "usage.db"
        ledger.write_bytes(b"financial evidence")
        plan = manager.preview()
        rotated.write_bytes(b"replaced")
        manager.archive(plan)
        self.assertEqual(list(manager.archives.glob("*")), [])
        manager.archive(manager.preview())
        archive, = manager.archives.iterdir()
        self.assertEqual(gzip.decompress(archive.read_bytes()), b"replaced")
        self.assertEqual(manager.preview(), [])
        self.assertEqual(active.read_bytes(), b"active")
        self.assertEqual(rotated.read_bytes(), b"replaced")
        self.assertEqual(ledger.read_bytes(), b"financial evidence")
        stale = manager.archives / ".ecr-write-abandoned"
        stale.write_bytes(b"interrupted write")
        os.utime(stale, (1, 1))
        plan = manager.cleanup_preview()
        manager.cleanup(plan)
        self.assertFalse(stale.exists())
        self.assertTrue(archive.exists())
        manager.sample_health("STOPPED", {}, 0, now=1)
        manager.sample_health("RUNNING", {"connected": True}, 0, now=8 * 86400 + 2)
        rows = json.loads(manager.metrics_file.read_text(encoding="utf8"))["samples"]
        self.assertEqual([row["state"] for row in rows], ["RUNNING"])
        self.assertEqual(ledger.read_bytes(), b"financial evidence")

    def test_rotation_and_restore_keep_active_log(self):
        from storage_management import Retention, RuntimeLogHandler, RuntimeStorage
        import logging

        manager = RuntimeStorage(self.path)
        manager.save_settings(Retention(log_copies=1))
        handler = RuntimeLogHandler(self.path, "server.log")
        self.addCleanup(handler.close)
        handler.maxBytes = 50
        for text in ("a" * 30, "b" * 30, "c" * 30):
            handler.handle(logging.LogRecord("test", logging.INFO, "", 0, text, (), None))
        archive, = manager.archives.glob("*.gz")
        self.assertEqual(manager.restore(archive.name).read_text().strip(), "a" * 30)
        self.assertEqual((manager.logs / "server.log").read_text().strip(), "c" * 30)
        self.assertEqual((manager.logs / "server.log.1").read_text().strip(), "b" * 30)
        self.assertFalse(manager.settings().auto_delete)

    def test_custom_rule_alias_skips_duplicate_install(self):
        directory = self.path / "rules"
        directory.mkdir()
        custom = directory / "workspace.md"
        raw = b"---\ndescription: Workspace\nalwaysApply: true\n---\n# Workspace Integrity Rules\nKeep custom settings.\n"
        custom.write_bytes(raw)
        rules = Rules(directory, self.path)
        self.assertEqual(rules.status("workspace-integrity"), "Rule topic already covered")
        with self.assertRaises(ValueError):
            rules.change("workspace-integrity", "install", lambda _: True)
        self.assertEqual(custom.read_bytes(), raw)

    def test_workspace_warning_keeps_tool_arguments(self):
        root = self.path / "workspace"
        root.mkdir()
        external = str(self.path / "another-copy" / "example.py")
        self.assertEqual(server.request_workspace(str(root)), root.resolve())
        self.assertIsNone(server.request_workspace("workspace"))
        self.assertIsNone(server.workspace_warning(root, json.dumps({"path": str(root / "inside.py")})))
        call = {"choices": [{"message": {"tool_calls": [
            {"function": {"arguments": json.dumps({"path": external})}}
        ]}}]}
        before = json.dumps(call)
        from types import SimpleNamespace
        runtime = SimpleNamespace(workspace_status="workspace_unknown")
        server.inspect_tool_paths(runtime, {"workspace": root}, call)
        self.assertEqual(runtime.workspace_status, "workspace_external")
        self.assertEqual(json.dumps(call), before)

    def test_bundle_updates_preserve_custom_files_and_backups(self):
        destination = self.path / ".continue" / "rules"
        rules = Rules(destination, self.path)
        for name in NAMES:
            self.assertFalse(rules.change(name, "install", lambda _: False))
            self.assertTrue(rules.change(name, "install", lambda _: True))
            self.assertEqual(rules.preview(name), rules.bundled(name))
        self.assertEqual(len(list(destination.glob("*.md"))), len(NAMES))
        self.assertIn(b"globs:", rules.preview("creative-design"))
        self.assertIn(b"alwaysApply: false", rules.preview("github-publishing"))
        outside = destination / "custom.md"
        outside.write_text("User rule", "utf-8")
        name = "clean-code"
        local_rule = destination / f"{name}.md"
        modified = rules.preview(name) + b"\nLocal additions."
        local_rule.write_bytes(modified)
        self.assertFalse(rules.change(name, "restore", lambda _: False))
        self.assertEqual(local_rule.read_bytes(), modified)
        self.assertTrue(rules.change(name, "disable", lambda _: True))
        self.assertFalse(local_rule.exists())
        self.assertIn(modified, [p.read_bytes() for p in rules.backups.glob("*.md")])
        self.assertTrue(rules.change(name, "enable", lambda _: True))
        self.assertEqual(rules.preview(name), modified)
        self.assertTrue(rules.change(name, "restore", lambda _: True))
        self.assertEqual(rules.preview(name), rules.bundled(name))
        custom = destination / "clean-code.md"
        independent = Rules(destination, self.path / "unrelated")
        with self.assertRaises(ValueError):
            independent.change(name, "disable", lambda _: True)
        self.assertTrue(custom.exists())
        self.assertEqual(outside.read_text("utf-8"), "User rule")
        with self.assertRaises(ValueError):
            rules.change("../outside", "install", lambda _: True)

    def test_old_database_backup_cost_precision_and_windowed_dedup(self):
        path = self.path / "usage.db"
        with closing(sqlite3.connect(path)) as db, db:
            db.execute("CREATE TABLE usage (at INTEGER, model TEXT, estimated REAL, confirmed REAL)")
            db.execute("INSERT INTO usage VALUES (1,'vendor/old',0.05,NULL)")
        stats = dict(profile="AUTO FREE", task="CODING", language="python", start=0,
                     generation="generation-fingerprint", provider="Example", rate_class="Free",
                     prompt_tokens=12, completion_tokens=5, cache_read=3, reasoning=2,
                     finish="stop", catalog={})
        precise = Decimal("0.112233445566778899")
        with patch.object(server, "DATA", self.path):
            server.record("vendor/new", .2, precise, stats)
            server.record("vendor/new", .2, precise, stats)
        with closing(sqlite3.connect(next(self.path.glob("usage-before-metadata-*.db")))) as db:
            self.assertEqual(db.execute("SELECT model FROM usage").fetchall(), [("vendor/old",)])
        result = summarize(read_usage(path))
        self.assertEqual(result["confirmed_usd"], str(precise))
        self.assertEqual(result["duplicate_generations"], 1)
        self.assertEqual(result["unknown_confirmed"], 1)
        self.assertEqual(result["total_tokens"], 34)
        self.assertEqual(result["cache_read"], 6)
        self.assertEqual(result["reasoning"], 4)
        self.assertEqual(len(read_usage(path, (0, 2))), 1)
        self.assertEqual(len(read_usage(path, model="vendor/new", profile="AUTO FREE")), 2)
        self.assertEqual(len(read_usage(path, model="vendor/old", profile="AUTO FREE")), 0)
        with closing(sqlite3.connect(path)) as db, db:
            db.execute("UPDATE usage SET at=2 WHERE rowid=2")
        later = summarize(read_usage(path, (3, None)))
        self.assertIsNone(later["confirmed_usd"])
        self.assertEqual(later["duplicate_generations"], 1)

    def test_manually_bound_projects_and_exports(self):
        path = self.path / "usage.db"
        project = project_action(path, "start", name="=Example")
        identifier = scope(project)
        self.assertIsNone(project_at_dispatch(path, scope("other-client")))
        self.assertEqual(project_at_dispatch(path, identifier), project)
        project_action(path, "pause", project)
        self.assertIsNone(project_at_dispatch(path, identifier))
        project_action(path, "resume", project)
        self.assertEqual(project_at_dispatch(path, identifier), project)
        stats = dict(profile="AUTO FREE", task="CODING", language="python", start=0)
        with patch.object(server, "DATA", self.path):
            server.record("vendor/free", 0, Decimal(0), dict(stats, scope=identifier, project=project))
            server.record("vendor/free", 0, None, stats)
        project_action(path, "end", project)
        self.assertIsNone(project_at_dispatch(path, identifier))
        self.assertEqual(len(read_usage(path, project="Unassigned")), 1)
        self.assertEqual(len(read_usage(path, fingerprint=identifier)), 1)
        rows = read_usage(path, project=project)
        sessions = [dict(id=project, name="=Example", start="start", end="end", wall_seconds=1)]
        csv = export(rows, "CSV", ["All time"], sessions)
        self.assertIn("'=Example", csv)
        self.assertIn("## =Example", export(rows, "Markdown", ["All time"], sessions))
        report = json.loads(export(rows, "JSON", ["All time"], sessions))
        self.assertEqual(report["summary"]["confirmed_usd"], "0")
        self.assertEqual(report["summary"]["free"], 1)
        self.assertEqual(report["requests"][0]["scope"], identifier)
        self.assertNotIn("generation", report["requests"][0])
        start = date(2026, 10, 11)
        lower, upper = date_bounds("Custom", start, start)
        self.assertGreater(upper, lower)
        with self.assertRaises(ValueError):
            date_bounds("Custom", start, date(2026, 10, 10))

    def test_private_profile_and_license_preparation(self):
        self.assertEqual(author.load_profile(self.path), {})
        profile = dict(name="José Example", title="Engineer", license="MIT", language="EN")
        author.save_profile(profile, self.path)
        saved = author.load_profile(self.path)
        self.assertEqual(saved["name"], profile["name"])
        readme = author.readme_sections(saved, "MIT")
        self.assertIn("shields.io/badge/license-MIT-blue", readme)
        self.assertIn("Developed by José Example", readme)
        with httpx.Client(transport=httpx.MockTransport(
            lambda request: httpx.Response(200, text="Synthetic MIT license preview")
        )) as client:
            self.assertEqual(author.license_text("MIT", client), "Synthetic MIT license preview")
            with self.assertRaises(ValueError):
                author.license_text("Custom", client)
        answers = {
            ("remote", "get-url", "--push", "origin"): "https://user:synthetic@github.com/test/test.git",
            ("status", "--porcelain"): "M README.md",
            ("rev-parse", "--show-toplevel"): str(self.path),
            ("branch", "--show-current"): "main",
        }

        def git(args, **kwargs):
            return subprocess.CompletedProcess(args, 0, answers[tuple(args[3:])], "")

        with patch("author_profile.subprocess.run", side_effect=git):
            details = author.git_details(self.path)
        self.assertEqual(details["remote"], "https://github.com/test/test.git")
        self.assertEqual(details["branch"], "main")
        self.assertEqual(details["changes"], 1)
        terms = author.copyright_notice("Copyright (c) <year> <owner>.", "2026", "Synthetic Owner")
        self.assertEqual(terms, "Copyright (c) 2026 Synthetic Owner.")
        root = self.path / "repo"
        root.mkdir()
        (root / "README.md").write_bytes(b"# Existing contributor")
        expected = {"README.md": b"# Existing contributor", "LICENSE": None}
        updated = author.license_readme("# Existing contributor", {}, "MIT")
        author.apply_license(root, expected, {"README.md": updated, "LICENSE": terms}, self.path)
        self.assertIn("# Existing contributor", (root / "README.md").read_text("utf-8"))
        self.assertEqual((root / "LICENSE").read_text("utf-8"), terms)
        self.assertEqual(next((self.path / "backups").rglob("README.md")).read_bytes(),
                         b"# Existing contributor")
        with self.assertRaises(ValueError):
            author.apply_license(root, expected, {"README.md": updated}, self.path)

    def test_model_review_uses_any_catalog_namespace(self):
        entries = {"new-org/new-model": dict(pricing={"prompt": .000003, "completion": .000004},
                   context=16000, params=["tools"], inputs=["text"], benchmarks={})}
        row, = list(review_rows(entries, {}, [], None, "Autocomplete"))
        self.assertEqual(row["model"], "new-org/new-model")
        self.assertEqual(row["input_usd"], 3)
        self.assertTrue(row["tools"])
        self.assertIsNone(row["verified_rate_pct"])
        self.assertIsNone(row["provider"])
