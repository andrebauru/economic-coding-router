import hmac
import json
import logging
import os
import queue
import secrets
import subprocess
import sys
import threading
import time
from collections import deque
from multiprocessing.connection import Client, Listener
from pathlib import Path

import httpx
import psutil
import win32api
import win32job
import win32process
import win32event
from filelock import FileLock, Timeout

from storage import DATA, ROOT, SOURCE, Store, token
from storage_management import DAY, RuntimeLogHandler, RuntimeStorage

BASE = "http://127.0.0.1:8000"
PIPE = r"\\.\pipe\EconomicRouter-" + token("pipe_name")[:24]
AUTH = token("pipe").encode()
STATES = ("STOPPED", "STARTING", "RUNNING", "DEGRADED", "RECOVERING", "STOPPING", "ERROR")


def rpc(command):
    with Client(PIPE, family="AF_PIPE", authkey=AUTH) as conn:
        conn.send_bytes(command.encode())
        return json.loads(conn.recv_bytes(65536))


class Child:
    """Own a private non-inheritable Job. Assign before the venv launcher can spawn."""
    def __init__(self, script, instance):
        self.job = win32job.CreateJobObject(None, "ECR-" + secrets.token_hex(24))
        cls = win32job.JobObjectExtendedLimitInformation
        info = win32job.QueryInformationJobObject(self.job, cls)
        info["BasicLimitInformation"]["LimitFlags"] |= win32job.JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE
        win32job.SetInformationJobObject(self.job, cls, info)
        exe = str(Path(sys.executable).with_name("pythonw.exe"))
        args = subprocess.list2cmdline([exe, str((ROOT if script == "router.pyw" else SOURCE) / script)])
        env = dict(os.environ, ECR_INSTANCE=instance)
        if script == "router.pyw":
            env["ECR_UPSTREAM_FROM_ENV"] = "1" if "OPENROUTER_API_KEY" in env else "0"
            env.pop("OPENROUTER_API_KEY", None)
        self.handle, thread, self.pid, _ = win32process.CreateProcess(
            exe, args, None, None, False, 4 | subprocess.CREATE_NO_WINDOW, env, str(ROOT), win32process.STARTUPINFO())
        try:
            win32job.AssignProcessToJobObject(self.job, self.handle)
            win32process.ResumeThread(thread)
        except Exception:
            win32process.TerminateProcess(self.handle, 1)
            raise
        finally:
            thread.Close()

    def alive(self):
        return win32event.WaitForSingleObject(self.handle, 0) == 258

    def close(self):
        self.job.Close()
        win32event.WaitForSingleObject(self.handle, 3000)
        self.handle.Close()


class Supervisor:
    def __init__(self):
        self.store = Store()
        self.started_at = time.monotonic()
        self.last_health = None
        self.idle = True
        self.sample = {}
        self.cpu_baseline = {}
        self.maintenance_at = time.time() + DAY
        self.admin = {"Authorization": "Bearer " + token("admin")}
        self.client = httpx.Client(base_url=BASE, trust_env=False, timeout=1)
        self.commands = queue.Queue()
        self.child = self.ui = None
        self.state = "STOPPED"
        self.wanted = self.store.value["serve"]
        self.quit = False
        self.metadata = None
        self.failures = self.misses = self.ui_failures = 0
        self.next = self.next_ui = self.probe_at = self.healthy = 0
        self.info = {}
        self.events = deque(maxlen=32)
        self.snapshot = {}
        self.instance = ""
        self.last_event = 0
        if self.store.event:
            self.notify("config", self.store.event)
        self.publish()

    def notify(self, topic, text):
        self.events.append((max(time.time_ns(), self.events[-1][0] + 1 if self.events else 0), topic, text))
        logging.info("%s %s", topic, text)

    def publish(self):
        self.snapshot = dict(state=self.state, info=self.info, events=list(self.events),
                             instance=self.instance, ui=self.ui.pid if self.ui else None,
                             idle=self.idle, uptime=int(time.monotonic() - self.started_at),
                             last_health=self.last_health, resources=self.sample, maintenance_at=self.maintenance_at,
                             server=self.child.pid if self.child else None)

    def listen(self, listener):
        while not self.quit:
            try:
                with listener.accept() as conn:
                    if conn.poll(2):
                        command = conn.recv_bytes(64).decode()
                        if command in ("start", "stop", "restart", "quit", "refresh", "open", "ui_active", "ui_idle"):
                            self.commands.put(command)
                        conn.send_bytes(json.dumps(self.snapshot).encode())
            except Exception as exc:
                logging.warning("IPC %s", type(exc).__name__)

    def launch(self):
        self.instance = secrets.token_hex(24)
        self.state = "STARTING"
        self.info = {}
        self.started = time.monotonic()
        self.misses = self.probe_at = self.healthy = 0
        self.child = Child("server.py", self.instance)

    def local(self, action="status"):
        live = self.client.get("/health/live").json()
        if not hmac.compare_digest(live["instance"], self.instance):
            raise ValueError("wrong instance")
        method = "GET" if action == "status" else "POST"
        reply = self.client.request(method, "/internal/" + action, headers=self.admin)
        reply.raise_for_status()
        return reply.json()

    def stop(self):
        if not self.child:
            self.state = "STOPPED"
            return
        self.state = "STOPPING"
        self.publish()
        if self.child.alive():
            try:
                self.local("shutdown")
                win32event.WaitForSingleObject(self.child.handle, (self.grace + 3) * 1000)
            except Exception as exc:
                logging.warning("shutdown %s", type(exc).__name__)
        self.child.close()
        self.child = None
        self.info = {}
        self.state = "STOPPED"

    def failure(self, reason):
        logging.error("server %s", reason)
        self.stop()
        if not self.wanted:
            return
        self.failures += 1
        if self.failures > 3:
            self.state = "ERROR"
            self.wanted = False
            self.notify("error", "Erro crítico. Consulte router.log e server.log.")
        else:
            self.next = time.monotonic() + 2 ** self.failures
            self.state = "RECOVERING"
            self.notify("error", "Falha local. Recuperação em andamento.")

    def refresh_stopped(self):
        # Explicit user action only. Never start the API after a manual stop.
        import asyncio
        from server import Runtime, BASE as UPSTREAM

        async def work():
            async with httpx.AsyncClient(base_url=UPSTREAM, trust_env=False) as client:
                rt = Runtime(client)
                await rt.update()
                await rt.check()
                return dict(used=rt.used, balance=rt.balance), list(rt.events)
        try:
            self.commands.put(("metadata", *asyncio.run(work())))
        except Exception:
            self.commands.put(("metadata", {}, [(0, "error", "Falha de atualização")]))

    def resources(self):
        now = time.monotonic()
        baseline = {}
        cpu = rss = 0
        try:
            parent = psutil.Process()
            processes = [parent, *parent.children(recursive=True)]
        except psutil.Error:
            return {}
        for process in processes:
            try:
                times = process.cpu_times()
                total = times.user + times.system
                key = (process.pid, process.create_time())
                old, then = self.cpu_baseline.get(key, (total, now))
                memory = process.memory_info().rss
                baseline[key] = total, now
                cpu += max(0, (total - old) * 100 / max(now - then, .001))
                rss += memory
            except psutil.Error:
                continue
        self.cpu_baseline = baseline
        return dict(cpu=round(cpu, 2), rss=rss, processes=len(baseline))

    def command(self, cmd):
        if cmd in ("ui_active", "ui_idle"):
            self.idle = cmd == "ui_idle"
            return
        if isinstance(cmd, tuple):
            if not self.child:
                self.info = cmd[1]
                for _, topic, message in cmd[2]:
                    self.notify(topic, message)
            return
        if cmd == "refresh" and not self.child:
            if not self.metadata or not self.metadata.is_alive():
                self.metadata = threading.Thread(target=self.refresh_stopped, daemon=True)
                self.metadata.start()
            return
        if cmd in ("stop", "restart", "quit"):
            self.wanted = False
            self.stop()
            self.quit = cmd == "quit"
        if cmd in ("start", "restart"):
            self.failures = self.next = 0
            self.wanted = True
        if cmd == "open":
            self.ui_failures = self.next_ui = 0
            self.notify("open", "open")
        if cmd == "refresh" and self.child:
            try:
                self.local("refresh")
            except Exception:
                self.notify("error", "Falha na atualização")

    def tick(self):
        now = time.monotonic()
        if self.ui and not self.ui.alive():
            self.ui.close()
            self.ui = None
            if now - self.ui_started > 120:
                self.ui_failures = 0
            self.ui_failures += 1
            self.next_ui = now + 2 ** min(3, self.ui_failures)
        if not self.ui and self.ui_failures <= 3 and now >= self.next_ui:
            try:
                self.ui_started = now
                self.ui = Child("router.pyw", "gui")
            except Exception as exc:
                self.ui_failures += 1
                self.next_ui = now + 5
                logging.error("UI %s", type(exc).__name__)
        if not self.wanted:
            return
        if not self.child and now >= self.next:
            try:
                self.store.refresh()
                self.grace = self.store.value["grace"]
                self.launch()
            except Exception as exc:
                self.failure(type(exc).__name__)
        if not self.child:
            return
        if not self.child.alive():
            return self.failure(win32process.GetExitCodeProcess(self.child.handle))
        if now < self.probe_at:
            return
        try:
            data = self.local()
            for stamp, topic, text in data.pop("events"):
                if stamp > self.last_event:
                    self.notify(topic, text)
                    self.last_event = stamp
            self.info = data
            self.last_health = time.time()
            if not self.healthy:
                self.notify("server", "Servidor recuperado" if self.failures else "Servidor iniciado")
            self.healthy = self.healthy or now
            if now - self.healthy >= 120:
                self.failures = 0
            self.state = "RUNNING" if data["inference_ready"] and data["valid"] and data["connected"] else "DEGRADED"
            self.misses = 0
            self.probe_at = now + 4
        except Exception as exc:
            self.misses += 1
            self.probe_at = now + 2
            if self.misses >= 3 and now - self.started > 15:
                self.failure(type(exc).__name__)

    def run(self):
        metrics = RuntimeStorage(DATA)
        last_sample = 0
        policy = metrics.settings()
        with Listener(PIPE, family="AF_PIPE", authkey=AUTH) as listener:
            threading.Thread(target=self.listen, args=(listener,), daemon=True).start()
            try:
                while not self.quit:
                    try:
                        self.command(self.commands.get(timeout=0.5))
                    except queue.Empty:
                        pass
                    if not self.quit:
                        self.tick()
                    self.publish()
                    now = time.monotonic()
                    interval = policy.idle_seconds if self.idle else policy.active_seconds
                    if now - last_sample >= interval:
                        last_sample = now
                        policy = metrics.settings()
                        self.sample = self.resources()
                        try:
                            metrics.sample_health(self.state, dict(self.info, **self.sample), self.failures)
                        except (OSError, ValueError):
                            logging.warning("health metrics unavailable")
                    if time.time() >= self.maintenance_at:
                        self.maintenance_at = time.time() + DAY
                        if policy.auto_delete:
                            try:
                                metrics.cleanup(metrics.cleanup_preview(archives=True), archives=True)
                            except (OSError, ValueError):
                                logging.warning("runtime maintenance unavailable")
            finally:
                self.stop()
                if self.ui:
                    self.ui.close()
                self.client.close()


def main():
    try:
        with FileLock(str(DATA / "resident.lock"), timeout=0):
            logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s",
                                handlers=[RuntimeLogHandler(DATA, "router.log")])
            logging.getLogger("httpx").disabled = True
            Supervisor().run()
    except Timeout:
        rpc("open")


if __name__ == "__main__":
    main()
