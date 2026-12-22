"""Run the real Windows process tree against an isolated, synthetic upstream."""
import argparse
import csv
import json
import os
import shutil
import socket
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import httpx
import psutil

ROOT = Path(__file__).resolve().parents[2]
SOURCE = ROOT / "src"
sys.path.insert(0, str(SOURCE))
sys.path.insert(0, str(ROOT))
FAKE = '''
async def mock(request):
    if (DATA / "offline").exists():
        raise httpx.ConnectError("simulated")
    if request.url.path.endswith("/models"):
        return httpx.Response(200,json={"data":[{"id":"google/gemma-4-31b-it:free",
            "pricing":{"prompt":"0","completion":"0"},"architecture":{"input_modalities":["text"],
            "output_modalities":["text"]},"context_length":8000,"supported_parameters":["tools"]}]})
    if request.url.path.endswith("/credits"):
        return httpx.Response(200,json={"data":{"total_credits":1,"total_usage":0}})
    if request.method == "POST":
        if json.loads(request.content).get("stream"):
            return httpx.Response(200,stream=Slow(),headers={"content-type":"text/event-stream"})
        return httpx.Response(200,json={"usage":{"cost":0}})
    return httpx.Response(200,json={"data":{}})


class Slow(httpx.AsyncByteStream):
    async def __aiter__(self):
        for _ in range(60):
            yield b'data: {"choices":[]}\\n\\n'
            await asyncio.sleep(1)


app.state.transport = httpx.MockTransport(mock)
'''


def wait(check, timeout=25):
    until = time.monotonic() + timeout
    while time.monotonic() < until:
        try:
            result = check()
            if result:
                return result
        except (OSError, httpx.HTTPError, EOFError):
            pass
        time.sleep(.3)
    raise AssertionError("timeout")


def run(seconds, output, regression=False, port=8000, detail_output=None):
    detail_output = detail_output or Path(output).with_suffix(".process.csv")
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", port))
    with tempfile.TemporaryDirectory() as tmp:
        base = Path(tmp)
        staged_source = base / "src"
        staged_source.mkdir()
        for file in ("server.py", "resident.py", "storage.py", "routing.py", "integration.py",
                     "rule_manager.py", "author_profile.py", "desktop_tools.py", "model_intelligence.py",
                     "storage_management.py", "i18n.py"):
            shutil.copy(SOURCE / file, staged_source)
        for file in ("router.pyw", "usage.py"):
            shutil.copy(ROOT / file, base)
        shutil.copytree(ROOT / "resources" / "i18n", base / "resources" / "i18n")
        if (ROOT / "evidence/quality.json").exists():
            (base / "evidence").mkdir()
            shutil.copy(ROOT / "evidence/quality.json", base / "evidence")
        source = staged_source / "server.py"
        code = source.read_text("utf8")
        marker = 'if __name__ == "__main__":'
        head, entrypoint, tail = code.rpartition(marker)
        assert entrypoint
        source.write_text((head + FAKE + "\n" + entrypoint + tail).replace(
            "https://openrouter.ai", "https://offline.invalid"), "utf8")
        for name in ("server.py", "resident.py"):
            target = staged_source / name
            target.write_text(target.read_text("utf8").replace("port=8000", f"port={port}").replace("127.0.0.1:8000", f"127.0.0.1:{port}"), "utf8")
        os.environ.update(ECR_DATA=tmp, OPENROUTER_API_KEY="mock", QT_QPA_PLATFORM="offscreen")
        from resident import rpc
        BASE = f"http://127.0.0.1:{port}"
        from storage import token, Store
        store = Store()
        store.save(dict(store.value, grace=2))
        process = subprocess.Popen([sys.executable, str(staged_source / "resident.py")], cwd=tmp)
        client = httpx.Client(base_url=BASE, headers={"Authorization": "Bearer " + token("continue")}, trust_env=False)
        status = lambda: rpc("status")
        try:
            wait(lambda: status()["state"] == "RUNNING")
            first = status()
            assert first["ui"] and first["server"]
            assert client.get("/v1/models").is_success
            if regression:
                flag = base / "offline"
                flag.touch()
                rpc("refresh")
                wait(lambda: client.get("/health").json()["connected"] is False)
                assert client.get("/v1/models").is_success
                flag.unlink()
                rpc("refresh")
                wait(lambda: client.get("/health").json()["connected"] is True)
                print("simulated internet recovered")
                # Only use handles belonging to this isolated supervisor tree.
                parent = psutil.Process(process.pid)
                tree = parent.children(recursive=True)
                gui = next(p for p in tree if p.pid == first["ui"])
                for child in gui.children(recursive=True):
                    child.kill()
                if gui.is_running():
                    gui.kill()
                wait(lambda: status()["ui"] not in (None, first["ui"]))
                assert client.get("/health").json()["instance"] == first["instance"]
                print("UI restart, server survived")
                server = next(p for p in tree if p.pid == first["server"])
                server.kill()
                wait(lambda: status()["state"] == "RUNNING" and status()["instance"] != first["instance"])
                print("server recovered")
                rpc("stop")
                wait(lambda: status()["state"] == "STOPPED")
                time.sleep(3)
                assert status()["state"] == "STOPPED"
                rpc("start")
                wait(lambda: status()["state"] == "RUNNING")
                print("manual stop and start")
                # Suspend only the private worker, simulating a hung event loop.
                current = status()
                worker = next(p for p in parent.children(recursive=True) if p.pid == current["server"])
                workers = worker.children(recursive=True)
                (workers[-1] if workers else worker).suspend()
                wait(lambda: status()["state"] == "RUNNING" and status()["instance"] != current["instance"], 45)
                print("hung server recovered")
            parent = psutil.Process(process.pid)
            start = time.monotonic()
            last = start
            prev = None
            last_cpu = {}
            errors = restarts = 0
            instance = status()["instance"]
            with open(output, "w", newline="") as f, open(detail_output, "w", newline="") as detail:
                writer, by_process = csv.writer(f), csv.writer(detail)
                writer.writerow(["elapsed_s", "cpu_pct_one_core", "rss_MiB", "threads", "processes", "handles", "connections", "health_ms", "available", "errors", "restarts"])
                by_process.writerow(["elapsed_s", "role", "pid", "cpu_pct_one_core", "rss_MiB", "threads", "handles", "connections", "open_files"])
                while True:
                    t = time.monotonic()
                    elapsed = round(t-start, 2)
                    begin = time.perf_counter()
                    try:
                        ready = client.get("/health/ready")
                        available = ready.is_success and ready.json()["ready"]
                        if ready.json()["instance"] != instance:
                            restarts += 1
                            instance = ready.json()["instance"]
                    except (httpx.HTTPError, ValueError, KeyError):
                        available = False
                    errors += int(not available)
                    ms = (time.perf_counter() - begin) * 1000
                    rows = []
                    for proc in [parent] + parent.children(recursive=True):
                        try:
                            children = proc.children()
                            args = " ".join(proc.cmdline())
                            role = "supervisor" if "resident.py" in args else "api" if "server.py" in args else "ui"
                            if children and (role != "supervisor" or proc.pid == parent.pid):
                                role += "-launcher"
                            times = proc.cpu_times()
                            cpu = times.user + times.system
                            percent = max(0, (cpu-last_cpu.get(proc.pid, cpu))*100/max(t-last, .001))
                            last_cpu[proc.pid] = cpu
                            values = [round(percent, 3), proc.memory_info().rss/1048576, proc.num_threads(),
                                      proc.num_handles(), len(proc.net_connections()), len(proc.open_files())]
                            by_process.writerow([elapsed, role, proc.pid, *values])
                            rows.append(values)
                        except psutil.NoSuchProcess:
                            continue
                    total = [sum(col) for col in zip(*rows)]
                    if not total:
                        raise RuntimeError("empty process tree")
                    row = [elapsed, round(total[0], 2), round(total[1], 2), total[2], len(rows), total[3],
                           total[4], round(ms, 2), int(available), errors, restarts]
                    writer.writerow(row)
                    f.flush()
                    detail.flush()
                    last = t
                    if t - start >= seconds:
                        print(row)
                        break
                    time.sleep(min(2 if seconds < 60 else 30, max(.01, seconds - (time.monotonic() - start))))
            if regression:
                import concurrent.futures
                path = "/v1/chat/completions"
                body = {"messages": [{"role": "user", "content": "test"}]}
                with concurrent.futures.ThreadPoolExecutor(6) as pool:
                    assert all(r.is_success for r in pool.map(lambda _: client.post(path, json=body), range(12)))
                with client.stream("POST", path, json=dict(body, stream=True)) as cancelled:
                    assert next(cancelled.iter_lines()).startswith("data:")
                assert client.get("/health").is_success
                with client.stream("POST", path, json=dict(body, stream=True)) as r:
                    assert next(r.iter_lines()).startswith("data:")
                    store.path.write_text("{")
                    time.sleep(1.5)
                    assert client.post(path, json=body).is_success
                    store.load()
                    store.save(dict(store.value, hidden=True))
                    rpc("quit")
                    process.wait(15)
                print("shutdown under SSE load")
        finally:
            client.close()
            if process.poll() is None:
                try:
                    rpc("quit")
                    process.wait(15)
                except Exception:
                    for child in psutil.Process(process.pid).children(recursive=True):
                        if child.is_running():
                            child.kill()
                    process.kill()
                    process.wait()
            for name in ["router.log", "server.log"]:
                if (base / "storage" / "logs" / name).exists():
                    print((base / "storage" / "logs" / name).read_text(errors="ignore")[-650:])
        assert socket.socket().connect_ex(("127.0.0.1", port)) != 0


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--minutes", type=float, choices=[.2, 30, 120, 480, 1440], default=.2)
    parser.add_argument("--regression", action="store_true")
    parser.add_argument("--port", type=int, default=8000)
    parser.add_argument("--revision", action="store_true")
    args = parser.parse_args()
    prefix = "stability-recheck" if args.revision else "stability"
    output = ROOT / "tests" / "reports" / "stability"
    output.mkdir(parents=True, exist_ok=True)
    name = f"{prefix}-{args.minutes:g}-{time.time_ns()}"
    metrics = ROOT / "storage" / "metrics"
    active = metrics / "stability" / f"{name}.partial.csv"
    processes = metrics / "processes" / f"{name}.partial.process.csv"
    for path in (active.parent, processes.parent):
        path.mkdir(parents=True, exist_ok=True)
    run(args.minutes * 60, active, args.regression, args.port, detail_output=processes)
    processes.rename(output / f"{name}.process.csv")
    active.rename(output / f"{name}.csv")
