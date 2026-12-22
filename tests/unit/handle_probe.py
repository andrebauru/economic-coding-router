"""Isolated loopback control for supervisor-like HTTP traffic. No keys or live API."""
import gc
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import httpx
import psutil


class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def do_GET(self):
        self.send_response(200)
        self.send_header("Content-Length", "2")
        self.end_headers()
        self.wfile.write(b"{}")

    def log_message(self, *args):
        pass


def sample():
    handles = psutil.Process().num_handles()
    requests = sum(type(o).__name__ == "PoolRequest" and type(o).__module__.startswith("httpcore")
                   for o in gc.get_objects())
    return handles, requests


def run():
    with HTTPServer(("127.0.0.1", 0), Handler) as server:
        worker = threading.Thread(target=server.serve_forever, daemon=True)
        worker.start()
        try:
            with httpx.Client(base_url=f"http://127.0.0.1:{server.server_port}", trust_env=False) as client:
                client.get("/health/live").json()
                for mode, rounds in [("normal", 3000), ("paused", 100), ("paused", 100)]:
                    gc.collect()
                    if mode == "paused":
                        gc.disable()
                    try:
                        readings = [sample()]
                        for i in range(rounds):
                            client.get("/health/live").json()
                            reply = client.get("/internal/status")
                            reply.raise_for_status()
                            reply.json()
                            if (i+1) % (rounds//10) == 0:
                                readings.append(sample())
                    finally:
                        gc.enable()
                    gc.collect()
                    print(mode, rounds, readings, "after GC", sample(), flush=True)
        finally:
            server.shutdown()
            worker.join()


if __name__ == "__main__":
    run()
