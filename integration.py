import contextlib
import io
import secrets
import time
from pathlib import Path

from filelock import FileLock
from ruamel.yaml import YAML

from storage import token, atomic, VIRTUAL

CONTINUE = Path.home() / ".continue" / "config.yaml"


def yaml_config(apply=False, path=CONTINUE):
    yaml = YAML()
    yaml.preserve_quotes = True
    model = dict(provider="openai",
                 apiBase="http://127.0.0.1:8000/v1", apiKey=token("continue"),
                 roles=["chat", "edit", "apply"], capabilities=["tool_use"])
    default = dict(name="Local", version="1.0.0", schema="v1", models=[])
    if apply:
        path.parent.mkdir(parents=True, exist_ok=True)
    lock = FileLock(str(path) + ".lock", timeout=3) if apply else contextlib.nullcontext()
    with lock:
        raw = path.read_bytes() if apply and path.exists() else None
        data = yaml.load(raw.decode("utf-8-sig")) if raw else default
        if not isinstance(data, dict) or not isinstance(data.setdefault("models", []), list):
            raise ValueError()
        entries = data["models"]
        preserved = [item for item in entries if not (isinstance(item, dict)
                     and item.get("apiBase") == model["apiBase"]
                     and item.get("model") in {*VIRTUAL, "economic-router"})]
        entries[:] = [dict(model, name="Economic Router · " + profile, model=name)
                      for name, profile in VIRTUAL.items()] + preserved
        buf = io.StringIO()
        yaml.dump(data, buf)
        if apply:
            if raw is not None:
                atomic(path.with_suffix(f".{time.time_ns()}.{secrets.token_hex(6)}.bak"), raw)
                if path.read_bytes() != raw:
                    raise ValueError()
            atomic(path, buf.getvalue().encode())
        return buf.getvalue()
