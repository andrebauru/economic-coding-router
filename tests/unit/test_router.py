import asyncio
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import httpx
from fastapi.testclient import TestClient

import server
import storage
from integration import Connection, ConfigurationError
from routing import Router, classify, catalog
from storage import Store, Settings, token

A = "google/gemma-4-31b-it:free"
B = "google/gemma-4-26b-a4b-it:free"
BODY = {"messages": [{"role": "user", "content": "Python"}]}


def entry(name, price=0):
    return dict(id=name, architecture=dict(input_modalities=["text"], output_modalities=["text"]),
                context_length=32768, pricing=dict(prompt=price, completion=price * 2),
                supported_parameters=["tools", "tool_choice"])


class Tests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.path = Path(temp.name)
        for obj in (server, storage):
            p = patch.object(obj, "DATA", self.path)
            p.start()
            self.addCleanup(p.stop)
        env = patch.dict(os.environ, ECR_DATA=temp.name, OPENROUTER_API_KEY="FAKE_SECRET")
        env.start()
        self.addCleanup(env.stop)
        self.calls = []
        self.code = 200
        self.price = 0
        self.headers = {"Authorization": "Bearer " + token("continue")}
        server.app.state.transport = httpx.MockTransport(self.mock)
        self.addCleanup(delattr, server.app.state, "transport")

    def mock(self, request):
        if request.method == "POST":
            body = json.loads(request.content)
            self.calls.append(body)
            if self.code == 0:
                raise httpx.ReadTimeout("timeout")
            if self.code != 200:
                return httpx.Response(self.code, json=getattr(self, "error_body", {"error": {"message": "FAKE_SECRET"}}))
            if body.get("stream") and getattr(self, "chunks", None):
                parts = [dict(choices=[dict(delta=dict(content=t))]) for t in self.chunks]
                parts.append(dict(usage=dict(cost=0.0), choices=[]))
                return httpx.Response(200, content=("".join("data: " + json.dumps(x) + "\n\n"
                    for x in parts) + "data: [DONE]\n\n").encode())
            if body.get("stream"):
                return httpx.Response(200, content=b'data: {"choices":[{"delta":{"tool_calls":[{"id":"call1"}]}}]}\n\ndata: [DONE]\n\n')
            return httpx.Response(200, json={"usage": {"cost": .001}})
        data = {"total_credits": 1, "total_usage": .1}
        if request.url.path.endswith("/endpoints"):
            return httpx.Response(200, json={"data": {"endpoints": getattr(self, "endpoints", [])}})
        if request.url.path.endswith("/models"):
            data = getattr(self, "catalog_entries", [entry(A), entry(B), entry("test/new", self.price)])
        return httpx.Response(200, json={"data": data})

    def test_recovery(self):
        s = Store()
        s.save(dict(s.value, hidden=True))
        s.path.write_text("bad")
        self.assertTrue(Store().value["hidden"])
        s.path.write_text("[]")
        s.backup.write_text("bad")
        self.assertFalse(Store().value["hidden"])
        self.assertEqual(len(list(self.path.glob("*.corrupt"))), 3)
        s.path.write_text(json.dumps({"profiles": {"old": A}, "active": "old"}))
        self.assertEqual(Store().value["active"], "old")
        self.assertRaises(ValueError, s.save, s.value)
        m = Store("models")
        m.path.write_text('{"invalid":"price"}')
        self.assertEqual(Store("models").value, {})

    def test_health_auth(self):
        with patch.dict(os.environ, OPENROUTER_API_KEY=""), TestClient(server.app) as client:
            for path in ["", "/ready", "/live", "/upstream"]:
                r = client.get("/health" + path)
                self.assertEqual(r.status_code, 200)
                self.assertNotIn(token("continue"), r.text)
            self.assertFalse(client.get("/health").json()["credential"])
            self.assertEqual(client.get("/v1/models").status_code, 401)
            self.assertEqual(client.get("/internal/status", headers=self.headers).status_code, 401)
            self.assertEqual(client.get("/v1/models", headers=self.headers).status_code, 200)
            self.assertEqual(client.post("/v1/chat/completions", headers=self.headers, json=BODY).status_code, 503)

    def test_yaml(self):
        path = self.path / "config.yaml"
        original = b"name: Local\nversion: 1.0.0\nschema: v1\nmodels: []\nrules: [Keep this]\n"
        path.write_bytes(original)
        manager = Connection(path, ["2.0.0"], self.path)
        manager.apply(manager.plan("router"))
        router = path.read_bytes()
        self.assertIn(token("continue").encode(), router)
        self.assertEqual(manager.inspect(), "router")
        self.assertNotIn(token("continue").encode(), manager.history.read_bytes())
        with self.assertRaisesRegex(ConfigurationError, "connection.secret"):
            manager.plan("direct", A, catalog([entry(A)]))
        (self.path / ".env").write_text("OPENROUTER_API_KEY=FAKE_SECRET")
        manager.apply(manager.plan("direct", A, catalog([entry(A)])))
        self.assertEqual(manager.inspect(), "direct")
        self.assertIn(b"secrets.OPENROUTER_API_KEY", path.read_bytes())
        self.assertIn(b"Keep this", path.read_bytes())
        self.assertNotIn(b"FAKE_SECRET", path.read_bytes())
        self.assertNotIn(b"FAKE_SECRET", manager.history.read_bytes())
        path.write_text("invalid: [")
        plan = manager.plan("previous")
        self.assertTrue(plan[2])
        manager.apply(plan)
        self.assertEqual(path.read_bytes(), router)
        plan = manager.plan("original")
        path.write_bytes(router + b"# concurrent edit\n")
        with self.assertRaisesRegex(ConfigurationError, "connection.conflict"):
            manager.apply(plan)
        manager.apply(manager.plan("original"))
        self.assertEqual(path.read_bytes(), original)

    def test_compatibility_and_request_health(self):
        model = entry(B)
        model["supported_parameters"].append("temperature")
        Store("models").save(catalog([entry(A), model]))
        with TestClient(server.app, headers=self.headers) as client:
            reply = client.post("/v1/chat/completions", json=dict(BODY, temperature=.2))
            self.assertEqual(reply.status_code, 200)
            self.assertEqual(self.calls[-1]["model"], B)
            self.assertTrue(client.get("/health").json()["inference_ready"])
            self.code = 400
            self.error_body = {"error": {"message": "Maximum context window exceeded FAKE_SECRET",
                                         "metadata": {"provider_name": "Mock Provider"}}}
            reply = client.post("/v1/chat/completions", json=BODY)
            self.assertEqual(reply.status_code, 400)
            self.assertEqual(reply.json()["error"]["message"], "context_limit")
            self.assertTrue(client.get("/health").json()["inference_ready"])
            report = client.get("/internal/status", headers={"Authorization": "Bearer " + token("admin")}).json()["last_error"]
            self.assertEqual((report["source"], report["provider"], report["cost_status"]),
                             ("provider", "Mock Provider", "unknown"))
            self.assertNotIn("FAKE_SECRET", str(report))
            before = len(self.calls)
            for fields, reason in [({"frequency_penalty": .2}, "unsupported_parameters"),
                                   ({"max_tokens": 40000}, "context_limit")]:
                reply = client.post("/v1/chat/completions", json=dict(BODY, **fields))
                self.assertEqual(reply.status_code, 400)
                self.assertIn(reason, reply.json()["error"]["categories"])
            self.assertEqual(len(self.calls), before)

    def test_routing(self):
        cfg = Settings(approved=["test/a", "test/b"], premium=["test/p"], blocked=[A, B]).model_dump()
        rows = catalog([entry("test/a", .00001), entry("test/b", .00002), entry("test/p"),
                        entry("test/unknown", .000001)])
        rt = Router()
        self.assertEqual(rt.choose(BODY, cfg, rows)[0], "test/a")
        cfg["ratings"]["test/b"] = [0, 4]
        design = {"messages": [{"role": "user", "content": "landing page PHP Tailwind"}]}
        self.assertEqual(rt.choose(design, cfg, rows)[0:3:2], ("test/b", "CREATIVE"))
        rt.failed["test/a"] = float("inf")
        self.assertEqual(rt.choose(BODY, cfg, rows)[0], "test/b")
        cfg["active"] = "AUTO FREE"
        self.assertRaises(LookupError, rt.choose, BODY, cfg, rows)
        cfg["active"] = "PREMIUM MANUAL"
        cfg["profiles"]["PREMIUM MANUAL"] = "test/p"
        self.assertEqual(rt.choose(BODY, cfg, rows)[0], "test/p")
        self.assertEqual(classify(BODY, "AUTO SECURITY")[0], "SECURITY")

    def test_stream_tools_corrupt(self):
        Store("models").save(catalog([entry(A), entry(B)]))
        with TestClient(server.app, headers=self.headers) as client:
            rt = server.app.state.rt
            rt.settings.path.write_text("{")
            rt.settings.refresh()
            body = dict(BODY, tools=[{"type": "function", "function": {"name": "read"}}], stream=True,
                        provider={"only": ["bad"]}, models=["premium"], model="economic-router")
            r = client.post("/v1/chat/completions", json=body)
            self.assertIn("call1", r.text)
            self.assertIn("[DONE]", r.text)
            self.assertFalse(self.calls[0]["provider"]["allow_fallbacks"])
            self.assertNotIn("models", self.calls[0])
            self.assertEqual(self.calls[0]["tools"], body["tools"])
            follow = dict(BODY, messages=BODY["messages"] + [
                {"role": "assistant", "tool_calls": [{"id": "call1", "type": "function",
                                                      "function": {"name": "read", "arguments": "{}"}}]},
                {"role": "tool", "tool_call_id": "call1", "content": "ok"}])
            self.assertTrue(client.post("/v1/chat/completions", json=follow).is_success)
            self.assertEqual(self.calls[0]["model"], self.calls[1]["model"])
            self.assertEqual(self.calls[1]["messages"], follow["messages"])

    def test_virtual(self):
        Store("models").save(catalog([entry(A), entry(B)]))
        with TestClient(server.app, headers=self.headers) as client:
            names = [m["id"] for m in client.get("/v1/models").json()["data"]]
            self.assertEqual(names[:8], list(storage.VIRTUAL))
            res = client.post("/v1/chat/completions", json=dict(BODY, model="premium-manual"))
            self.assertEqual(res.status_code, 503)
            self.assertFalse(self.calls)
            res = client.post("/v1/chat/completions", json=dict(BODY, model="economic-coder"))
            self.assertTrue(res.is_success)

    def test_local_stop(self):
        Store("models").save(catalog([entry(A)]))
        f = server.StopFilter(["END", "END!", "STOP"])
        self.assertEqual(f.take("ok EN"), "ok ")
        self.assertEqual(f.take("D! secret"), "")
        self.assertEqual(f.take("late"), "")
        g = server.StopFilter("STOP")
        self.assertEqual(g.take("x ST"), "x ")
        self.assertEqual(g.take("X", True), "STX")
        self.assertRaises(ValueError, server.StopFilter, [""])
        with TestClient(server.app, headers=self.headers) as client:
            r = client.post("/v1/completions", json=dict(prompt="a", stop=["END"]))
            self.assertEqual(r.status_code, 200)
            self.assertNotIn("stop", self.calls[-1])
            self.assertEqual(len(self.calls), 1)
            for chunks, expected in [(["good E", "ND hidden"], "good "), (["good EN"], "good EN")]:
                self.chunks = chunks
                r = client.post("/v1/completions", json=dict(prompt="a", stop="END", stream=True))
                rows = [json.loads(line[6:]) for line in r.text.splitlines() if line.startswith("data: {")]
                self.assertEqual("".join(c["text"] for row in rows for c in row["choices"]), expected)
                self.assertIn("[DONE]", r.text)
                self.assertIn('"cost": 0.0', r.text)
            self.assertEqual(len(self.calls), 3)

    def test_autocomplete(self):
        Store("models").save(catalog([entry(A), entry(B)]))
        with TestClient(server.app, headers=self.headers) as client:
            r = client.post("/v1/completions", json={"prompt": "def f():", "suffix": "return 1"})
            self.assertEqual(r.json()["object"], "text_completion")
            self.assertIn("return 1", self.calls[-1]["messages"][-1]["content"])
            self.assertIn(self.calls[-1]["model"], (A, B))
            r = client.post("/v1/completions", json={"prompt": "def f():", "stream": True})
            self.assertIn("text_completion", r.text)

    def test_errors_no_replay(self):
        Store("models").save(catalog([entry(A), entry(B)]))
        with TestClient(server.app, headers=self.headers) as client:
            for code, issue in [(0, "timeout"), (401, "invalid_key"), (402, "credits"), (403, "forbidden"),
                                (429, "rate"), (404, "model"), (503, "provider"), (500, "internal")]:
                server.app.state.rt.router.failed.clear()
                self.code = code
                n = len(self.calls)
                r = client.post("/v1/chat/completions", json=BODY)
                self.assertEqual(r.json()["error"]["message"], issue)
                self.assertNotIn("FAKE_SECRET", r.text)
                self.assertEqual(len(self.calls), n + 1)

    def test_continue_agent_and_apply(self):
        import sqlite3
        model = "nvidia/nemotron-3-ultra-550b-a55b:free"
        Store("models").save(catalog([entry(model)]))
        with TestClient(server.app, headers=self.headers) as client:
            request = dict(BODY, model="auto-creative", tools=[{"type":"function", "function":{"name":"read"}}],
                           parallel_tool_calls=False, stream=True)
            response = client.post("/v1/chat/completions", json=request)
            self.assertIn("call1", response.text)
            self.assertNotIn("parallel_tool_calls", self.calls[-1])
            self.assertEqual(self.calls[-1]["provider"]["max_price"],
                             {"prompt": 0, "completion": 0, "request": 0, "image": 0, "audio": 0})
            response = client.post("/v1/completions", json={"model":"auto-creative", "prompt":"Apply a diff"})
            self.assertEqual(response.status_code, 200)
            db = sqlite3.connect(self.path / "usage.db")
            try:
                self.assertEqual(db.execute("SELECT count(*) FROM decisions_v1 WHERE category='design' AND reason IS NOT NULL").fetchone()[0], 2)
                results = db.execute("SELECT profile,task,confirmed FROM response_stats JOIN usage ON usage_id=usage.rowid ORDER BY usage_id").fetchall()
            finally:
                db.close()
            self.assertEqual(results, [("AUTO CREATIVE","CREATIVE",None), ("AUTO CREATIVE","CREATIVE",.001)])
            data = {"choices":[{"delta":{"tool_calls":[{"index":0,"id":"a"},{"index":1,"id":"b"}]}}]}
            self.assertTrue(server.serial_tools(data))
            self.assertEqual(data["choices"][0]["delta"]["tool_calls"], [{"index":0,"id":"a"}])

    def test_usage_metadata_from_authenticated_client(self):
        from usage import project_action, read_usage, summarize

        db = self.path / "usage.db"
        project = project_action(db, "start", name="Mock project")
        Store("models").save(catalog([entry(A), entry(B)]))
        payload = (b'{"id":"gen-mock","provider":"Mock provider","usage":'
                   b'{"cost":0.01234567890123456789,"prompt_tokens":12,"completion_tokens":7,'
                   b'"total_tokens":19,"prompt_tokens_details":{"cached_tokens":4},'
                   b'"completion_tokens_details":{"reasoning_tokens":2}}}')
        forwarded = []

        def mock(request):
            if request.method != "POST":
                return self.mock(request)
            forwarded.append(request.headers.get("x-session-id"))
            return httpx.Response(200, content=payload)

        server.app.state.transport = httpx.MockTransport(mock)
        with TestClient(server.app, headers=self.headers) as client:
            self.assertEqual(client.post("/v1/chat/completions", json=BODY,
                                         headers={"x-session-id": project}).status_code, 200)
            self.assertEqual(client.post("/v1/chat/completions", json=BODY).status_code, 200)
            self.assertEqual(client.post("/v1/chat/completions", json={"messages": []}).status_code, 400)
        assigned, = read_usage(db, project=project)
        self.assertEqual(assigned["provider"], "Mock provider")
        self.assertEqual(assigned["reasoning"], 2)
        self.assertEqual(assigned["cache_read"], 4)
        self.assertEqual(assigned["total_tokens"], 19)
        self.assertIsNotNone(assigned["inference_ms"])
        self.assertEqual(assigned["confirmed_usd"], "0.01234567890123456789")
        result = summarize(read_usage(db))
        self.assertEqual(result["rejected"], 1)
        self.assertEqual(result["duplicate_generations"], 1)
        self.assertEqual(forwarded, [None, None])

    def test_rate_cooldown(self):
        Store("models").save(catalog([entry(A), entry(B)]))
        with TestClient(server.app, headers=self.headers) as client:
            self.code = 429
            self.assertEqual(client.post("/v1/chat/completions", json=BODY).status_code, 429)
            self.assertEqual(len(self.calls), 1)
            self.code = 200
            self.assertEqual(client.post("/v1/chat/completions", json=BODY).status_code, 200)
            self.assertNotEqual(self.calls[0]["model"], self.calls[1]["model"])

    def test_adaptive(self):
        from routing import evaluation_key, metrics, evidence_rank
        self.assertEqual(evaluation_key("CODING", "javascript", ""), "javascript")
        self.assertEqual(evaluation_key("CODING", "laravel", ""), "laravel")
        self.assertEqual(classify({"messages": [{"role": "user", "content": "security audit HTML"}]}, "AUTO FREE")[0], "SECURITY")
        result = dict(accepted=True, attempts=1, usd=.001, seconds=1)
        samples = {A: {"python": dict(result)}}
        small = evidence_rank(samples, A, "python", .001)[0]
        samples[A]["python"]["trials"] = [result] * 12
        self.assertGreater(evidence_rank(samples, A, "python", .001)[0], small)
        samples[A]["python"]["trials"] = [dict(result, accepted=False, available=False)] * 12
        self.assertLess(evidence_rank(samples, A, "python", .001)[0], 0)
        self.assertAlmostEqual(metrics(samples[A]["python"])["unit"], .013)
        self.assertEqual(evidence_rank(samples, A, "rust", .001)[0], 0)
        self.assertAlmostEqual(evidence_rank(samples, A, "python", .001)[1], .013)
        entries = catalog([entry(A), entry(B)])
        entries[A]["params"] = []
        r = Router()
        cfg = Settings().model_dump()
        for text, key in [("Python", "simple"), ("refactor Rust", "coding"),
                          ("arquitetura", "architecture"), ("complex Python", "complex"),
                          ("landing PHP", "design"), ("security", "security"), ("proof", "reasoning")]:
            details = {}
            body = dict(messages=[dict(role="user", content=text)], tools=[{"type":"function"}])
            self.assertEqual(r.choose(body, cfg, entries, decision=details)[0], B)
            self.assertEqual(details["category"], key)
            self.assertIn("tools", details["reason"])

    def test_dynamic_catalog_and_economic_scope(self):
        new_id = "future/new-release"
        reference = "fixture/approved"
        rates = {"prompt": .000002, "completion": .000004}
        Store().save(Settings(approved=[reference], economic_rates={reference: rates}).model_dump())
        new = entry(new_id)
        new["benchmarks"] = {"artificial_analysis": {"coding_index": 85},
                             "design_arena": [{"arena": "models", "category": "website", "elo": 1400}]}
        retired = dict(entry("a/retired"), expiration_date="2020-01-01")
        self.catalog_entries = [entry(A), new, retired, entry(reference, .000002)]
        self.endpoints = [{"tag": "mock/small", "pricing": entry(new_id, .000001)["pricing"]},
                          {"tag": "mock/high", "pricing": entry(new_id, .000003)["pricing"]}]
        with TestClient(server.app, headers=self.headers) as client:
            rt = server.app.state.rt
            client.portal.call(rt.update)
            self.assertEqual(rt.models.value[new_id]["benchmarks"], {"coding_index": 85, "website": 1400})
            self.assertEqual(client.post("/v1/chat/completions", json=BODY,
                                         headers={"x-session-id": "free"}).status_code, 200)
            self.assertEqual(self.calls[-1]["model"], new_id)
            self.catalog_entries[1] = dict(new, pricing=entry(new_id, .000001)["pricing"])
            client.portal.call(rt.update)
            self.assertEqual(client.post("/v1/chat/completions", json=BODY,
                                         headers={"x-session-id": "scoped"}).status_code, 200)
            self.assertEqual(self.calls[-1]["provider"]["only"], ["mock/small"])
            self.assertEqual(self.calls[-1]["provider"]["max_price"]["completion"], 2)
            self.endpoints = [self.endpoints[1]]
            rt.scoped_endpoints.clear()
            before = len(self.calls)
            self.assertEqual(client.post("/v1/chat/completions", json=BODY,
                                         headers={"x-session-id": "scoped"}).status_code, 503)
            self.assertEqual(len(self.calls), before)
            self.catalog_entries[1] = dict(new, pricing=entry(new_id, .000003)["pricing"])
            client.portal.call(rt.update)
            self.assertEqual(rt.router.choose(BODY, rt.settings.value, rt.models.value)[0], A)
            self.catalog_entries = [entry(A)]
            client.portal.call(rt.update)
            self.assertNotIn(new_id, rt.models.value)

    def test_delivery_history_distinguishes_unknown(self):
        import time
        from routing import operations_rank
        stats = dict(profile="AUTO FREE", task="CODING", language="python", start=time.monotonic())
        for outcome, charge in [("stop", .002), ("length", .003), ("unknown", None), ("cancelled", None)]:
            server.record(A, .001, charge, dict(stats, finish=outcome))
        records = server.recent_operations()[A, "CODING", "python"]
        self.assertEqual(len(records), 2)
        self.assertAlmostEqual(operations_rank(records, .001)[1], .005)

    def test_catalog_price_overrides(self):
        timed = entry("test/paid", .000001)
        timed["pricing"]["overrides"] = [
            {"utc_start": 100, "utc_end": 400, "utc_days": ["monday"], "completion": ".000004"}
        ]
        self.assertEqual(catalog([timed])["test/paid"]["pricing"],
                         {"prompt": .000001, "completion": .000004})
        timed["pricing"]["overrides"][0]["completion"] = "invalid"
        self.assertNotIn("test/paid", catalog([timed, entry(A)]))

    def test_quality_version(self):
        import routing
        folder = self.path / "evidence"
        folder.mkdir()
        with patch.object(routing, "ROOT", self.path):
            for version in (1, 2):
                (folder / "quality.json").write_text(json.dumps(dict(version=version, models={A: {}})))
                self.assertEqual(Router().samples, {A: {}} if version == 1 else {})
        for bad in (True, -1, float("nan"), "0"):
            samples = {A: {"python": dict(accepted=True, attempts=1, usd=bad)}}
            self.assertEqual(routing.evidence_rank(samples, A, "python", .001), (0, .001))

    def test_task_evidence(self):
        cfg = Settings(approved=["test/paid"]).model_dump()
        entries = catalog([entry(A), entry("test/paid", .000001)])
        router = Router()
        router.samples = {A: {"python": {"accepted": False, "attempts": 2, "usd": 0}},
                          "test/paid": {"python": {"accepted": True, "attempts": 1, "usd": .003}}}
        self.assertEqual(router.choose(BODY, cfg, entries)[0], "test/paid")
        cfg["active"] = "AUTO FREE"
        self.assertEqual(router.choose(BODY, cfg, entries)[0], A)
        cfg["active"] = "AUTO ECONOMIC"
        cfg["blocked"] = ["test/paid"]
        self.assertEqual(router.choose(BODY, cfg, entries)[0], A)
        cfg["blocked"] = []
        cfg["approved"] = []
        self.assertEqual(router.choose(BODY, cfg, entries)[0], A)

    def test_schema(self):
        import jsonschema
        from ruamel.yaml import YAML
        files = list((Path.home()/".vscode/extensions").glob("continue.continue-*/**/config-yaml-schema.json"))
        if not files:
            self.skipTest("schema unavailable")
        schema = json.loads(files[-1].read_text("utf8"))
        validator = jsonschema.validators.validator_for(schema)(schema)
        path = self.path / "config.yaml"
        path.write_text("name: Local\nversion: 1.0.0\nschema: v1\nmodels: []\n")
        (self.path / ".env").write_text("OPENROUTER_API_KEY=FAKE_SECRET")
        config = Connection(path, ["2.0.0"], self.path)
        for mode in ("router", "direct"):
            _, replacement, _ = config.plan(mode, A, catalog([entry(A)]))
            validator.validate(YAML(typ="safe").load(replacement))

    def test_ui(self):
        import runpy
        import time
        os.environ["QT_QPA_PLATFORM"] = "offscreen"
        ui = runpy.run_path("router.pyw")
        app = ui["QApplication"].instance() or ui["QApplication"]([])
        with patch.object(ui["Window"], "poll", return_value=None):
            window = ui["Window"]()
            self.assertTrue(window.isVisible())
            window.showMinimized()
            app.processEvents()
            app.processEvents()
            self.assertTrue(window.isHidden())
            self.assertEqual(window.timer.interval(), 2000)
            window.clicked(ui["QSystemTrayIcon"].DoubleClick)
            self.assertTrue(window.isVisible())
            self.assertEqual(window.timer.interval(), 500)
            window.profile.setCurrentText("AUTO CREATIVE")
            self.assertEqual(Store().value["active"], "AUTO CREATIVE")
            from PySide6.QtWidgets import QDialog

            def inspect_history(dialog):
                deadline = time.monotonic() + 5
                while dialog.running and time.monotonic() < deadline:
                    app.processEvents()
                    time.sleep(.01)
                self.assertFalse(dialog.running)
                self.assertEqual(dialog.tabs.count(), 4)
                self.assertGreater(dialog.history.columnCount(), 5)
                self.assertGreater(dialog.models.columnCount(), 5)
                self.assertGreater(dialog.projects.columnCount(), 5)
                self.assertEqual(dialog.chart_kind.count(), 8)

            with patch.object(QDialog, "exec", inspect_history), patch("desktop_tools.DATA", self.path):
                window.history()

            import i18n
            keys = set(i18n.catalog("en-US"))
            self.assertTrue(keys)
            self.assertEqual(keys, set(i18n.catalog("ja-JP")))
            self.assertEqual(keys, set(i18n.catalog("pt-BR")))
            before = i18n.language
            i18n.set_language("ja-JP")
            shown = []
            def inspect_connection(dialog):
                shown.append(dialog.windowTitle())
                self.assertTrue(dialog.grab().size().isValid())

            try:
                window.connection = Connection(self.path / "config.yaml", ["2.0.0"], self.path)
                with patch.object(QDialog, "exec", inspect_connection):
                    window.connections("direct")
                self.assertEqual(shown, ["接続マネージャー"])
            finally:
                i18n.set_language(before)
            window.close()
            self.assertTrue(window.isHidden())
            window.tray.hide()
            window.timer.stop()

    def test_supervisor_limit(self):
        from resident import Supervisor
        supervisor = Supervisor()
        self.addCleanup(supervisor.client.close)
        for _ in range(3):
            supervisor.failure("test")
            self.assertEqual(supervisor.state, "RECOVERING")
        supervisor.failure("test")
        self.assertEqual(supervisor.state, "ERROR")
        self.assertFalse(supervisor.wanted)
        supervisor.command("stop")
        self.assertEqual(supervisor.state, "STOPPED")

    def test_dns(self):
        import socket
        self.assertEqual(server.failure(socket.gaierror()), "dns")
        self.assertEqual(server.failure(httpx.ConnectError("test")), "internet")

    def test_reconnect_prices(self):
        async def run():
            async with httpx.AsyncClient(base_url=server.BASE, transport=server.app.state.transport) as client:
                rt = server.Runtime(client)
                rt.state("internet")
                await rt.check()
                self.assertTrue(rt.valid and rt.connected)
                await rt.update()
                self.price = .1
                await rt.update()
                self.assertIn("Preços alterados", [e[2] for e in rt.events])
                self.assertFalse(self.calls)
        asyncio.run(run())


if __name__ == "__main__":
    unittest.main()
