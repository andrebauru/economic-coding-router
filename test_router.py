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
from integration import yaml_config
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
                return httpx.Response(self.code, text="FAKE_SECRET")
            if body.get("stream"):
                return httpx.Response(200, content=b'data: {"choices":[{"delta":{"tool_calls":[{"id":"call1"}]}}]}\n\ndata: [DONE]\n\n')
            return httpx.Response(200, json={"usage": {"cost": .001}})
        data = {"total_credits": 1, "total_usage": .1}
        if request.url.path.endswith("/models"):
            data = [entry(A), entry(B), entry("test/new", self.price)]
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
        path.write_text("models: []\n")
        text = yaml_config(True, path)
        self.assertNotIn("FAKE_SECRET", text)
        self.assertIn(token("continue"), text)
        self.assertEqual(next(self.path.glob("*.bak")).read_text(), "models: []\n")
        self.assertEqual(yaml_config(True, path).count("economic-coder"), 1)
        self.assertNotIn(token("continue").encode(), (self.path / "continue.dpapi").read_bytes())

    def test_routing(self):
        cfg = Settings(approved=["test/a", "test/b"], premium=["test/p"], blocked=[A, B]).model_dump()
        rows = catalog([entry("test/a", .00001), entry("test/b", .00002), entry("test/p"), entry("test/unknown")])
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
                        provider={"only": ["bad"]}, models=["premium"], model="premium")
            r = client.post("/v1/chat/completions", json=body)
            self.assertIn("call1", r.text)
            self.assertIn("[DONE]", r.text)
            self.assertFalse(self.calls[0]["provider"]["allow_fallbacks"])
            self.assertNotIn("models", self.calls[0])
            self.assertEqual(self.calls[0]["tools"], body["tools"])
            follow = dict(BODY, messages=BODY["messages"] + [{"role": "tool", "tool_call_id": "call1", "content": "ok"}])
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

    def test_schema(self):
        import jsonschema
        from ruamel.yaml import YAML
        files = list((Path.home()/".vscode/extensions").glob("continue.continue-*/**/config-yaml-schema.json"))
        if not files:
            self.skipTest("schema unavailable")
        schema = json.loads(files[-1].read_text("utf8"))
        validator = jsonschema.validators.validator_for(schema)(schema)
        self.assertTrue(validator.is_valid(YAML(typ="safe").load(yaml_config())))

    def test_ui(self):
        import runpy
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
            window.clicked(ui["QSystemTrayIcon"].DoubleClick)
            self.assertTrue(window.isVisible())
            window.profile.setCurrentText("AUTO CREATIVE")
            self.assertEqual(Store().value["active"], "AUTO CREATIVE")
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
