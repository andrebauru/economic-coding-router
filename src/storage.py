import json
import logging
import os
import secrets
import tempfile
import time
from datetime import date
from pathlib import Path
from typing import Annotated, Literal

import win32crypt
import win32security
import win32api
import ntsecuritycon
from filelock import FileLock, Timeout
from pydantic import BaseModel, ConfigDict, Field, TypeAdapter, model_validator

SOURCE = Path(__file__).resolve().parent
ROOT = SOURCE.parent if SOURCE.name == "src" else SOURCE
DATA = Path(os.environ.get("ECR_DATA", Path(os.environ["LOCALAPPDATA"]) / "EconomicCodingRouter"))
DATA.mkdir(parents=True, exist_ok=True)
PROFILES = ["AUTO ECONOMIC", "AUTO CODING", "AUTO CREATIVE", "AUTO REASONING",
            "AUTO SECURITY", "AUTO FREE", "PREMIUM MANUAL", "CUSTOM"]
VIRTUAL = dict(zip(["economic-coder", "auto-coding", "auto-creative", "auto-reasoning",
                    "auto-security", "auto-free", "premium-manual", "custom"], PROFILES))


def upstream_key():
    key = os.environ.get("OPENROUTER_API_KEY")
    if key is not None:
        return key.strip()
    path = DATA / "upstream.dpapi"
    try:
        return win32crypt.CryptUnprotectData(path.read_bytes(), None, None, None, 1)[1].decode()
    except Exception:
        return ""


def save_upstream_key(key):
    protected = win32crypt.CryptProtectData(key.encode("utf-8"), None, None, None, None, 1)
    atomic(DATA / "upstream.dpapi", protected)


NOTICES = ["server", "network", "key", "credits", "rate", "model", "prices", "config", "error"]
ModelID = Annotated[str, Field(pattern=r"^[\w.-]+/[\w.:-]+$")]
Score = Annotated[int, Field(ge=0, le=5)]
Price = Annotated[float, Field(ge=0, allow_inf_nan=False)]


class Settings(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    version: Literal[2] = 2
    profiles: dict[str, ModelID] = Field(default_factory=lambda: dict.fromkeys(PROFILES, "openrouter/free"))
    active: str = "AUTO ECONOMIC"
    language: Literal["en-US", "ja-JP", "pt-BR"] | None = None
    hidden: bool = False
    serve: bool = True
    grace: int = Field(default=8, ge=1, le=120)
    notices: list[str] = Field(default_factory=lambda: NOTICES.copy())
    approved: list[ModelID] = []
    economic_rates: dict[ModelID, dict[str, Price]] = {}
    premium: list[ModelID] = []
    blocked: list[ModelID] = []
    providers: list[str] = []
    ratings: dict[ModelID, list[Score]] = {}

    @model_validator(mode="after")
    def check(self):
        if any(not k.strip() or len(k) > 80 for k in self.profiles):
            raise ValueError()
        if self.active not in self.profiles or not set(PROFILES) <= self.profiles.keys():
            raise ValueError()
        if any(len(pair) != 2 for pair in self.ratings.values()) or set(self.notices) - set(NOTICES):
            raise ValueError()
        if set(self.approved) & set(self.premium):
            raise ValueError()
        if not self.economic_rates.keys() <= set(self.approved):
            raise ValueError()
        if any(not {"prompt", "completion"} <= rates.keys() or not any(rates.values())
               for rates in self.economic_rates.values()):
            raise ValueError()
        return self


class Entry(BaseModel):
    pricing: dict[str, Price]
    params: list[str] = []
    inputs: list[str] = ["text"]
    context: int = Field(default=0, ge=0)
    streaming: bool | None = None
    expires: date | None = None
    max_output: int | None = Field(default=None, gt=0)
    benchmarks: dict[str, Price] = {}
    name: str | None = Field(default=None, max_length=160)
    manufacturer: str | None = Field(default=None, max_length=100)
    benchmark_date: date | None = None

    @model_validator(mode="after")
    def check(self):
        if not {"prompt", "completion"} <= self.pricing.keys():
            raise ValueError()
        return self


catalog_type = TypeAdapter(dict[ModelID, Entry])


def validate(name, data):
    json.dumps(data, ensure_ascii=False, allow_nan=False).encode()
    if name == "models":
        return {k: v.model_dump(mode="json") for k, v in catalog_type.validate_python(data).items()}
    if not isinstance(data, dict):
        raise ValueError()
    if data.get("version", 1) == 1:
        if not {"profiles", "active"} <= data.keys() or not isinstance(data["profiles"], dict):
            raise ValueError()
        data = dict(data, version=2, profiles={**Settings().profiles, **data["profiles"]})
    elif not {"active", "profiles"} <= data.keys():
        raise ValueError()
    return Settings.model_validate(data).model_dump()


def restrict(path):
    # Restrict app-created sensitive files to this Windows user and SYSTEM.
    handle = win32security.OpenProcessToken(win32api.GetCurrentProcess(), win32security.TOKEN_QUERY)
    try:
        user = win32security.GetTokenInformation(handle, win32security.TokenUser)[0]
    finally:
        handle.Close()
    acl = win32security.ACL()
    for sid in (user, win32security.CreateWellKnownSid(win32security.WinLocalSystemSid, None)):
        acl.AddAccessAllowedAce(win32security.ACL_REVISION, ntsecuritycon.FILE_ALL_ACCESS, sid)
    win32security.SetNamedSecurityInfo(str(path), win32security.SE_FILE_OBJECT,
        win32security.DACL_SECURITY_INFORMATION | win32security.PROTECTED_DACL_SECURITY_INFORMATION,
        None, None, acl, None)


def atomic(path, raw):
    with tempfile.NamedTemporaryFile(dir=path.parent, prefix=".ecr-write-", delete=False) as f:
        tmp = Path(f.name)
        try:
            restrict(tmp)
            f.write(raw)
            f.flush()
            os.fsync(f.fileno())
        except BaseException:
            f.close()
            tmp.unlink(missing_ok=True)
            raise
    try:
        os.replace(tmp, path)
    finally:
        tmp.unlink(missing_ok=True)


def token(kind):
    path = DATA / (kind + ".dpapi")
    with FileLock(str(path) + ".lock", timeout=5):
        if not path.exists():
            atomic(path, win32crypt.CryptProtectData(secrets.token_hex(32).encode(), None, None, None, None, 1))
        return win32crypt.CryptUnprotectData(path.read_bytes(), None, None, None, 1)[1].decode()


class Store:
    def __init__(self, name="settings"):
        self.name = name
        self.path = DATA / (name + ".json")
        self.backup = self.path.with_suffix(".bak")
        self.lock = FileLock(str(self.path) + ".lock", timeout=3)
        self.value = None
        self.event = ""
        self.stamp = None
        self.load()

    def signature(self):
        try:
            st = self.path.stat()
            return (st.st_mtime_ns, st.st_size, st.st_ino)
        except OSError:
            return None

    def commit(self, value):
        raw = json.dumps(value, ensure_ascii=False, allow_nan=False).encode()
        atomic(self.path, raw)
        atomic(self.backup, raw)
        self.value = value
        self.stamp = self.signature()

    def save(self, data):
        value = validate(self.name, data)
        with self.lock:
            if self.signature() != self.stamp:
                raise ValueError("stale")
            self.commit(value)

    def load(self):
        default = Settings().model_dump() if self.name == "settings" else {}
        self.event = ""
        try:
            with self.lock:
                legacy = ROOT / self.path.name
                paths = [self.path, self.backup]
                if not any(p.exists() for p in paths) and "ECR_DATA" not in os.environ:
                    paths.append(legacy)
                for path in paths:
                    if not path.exists():
                        continue
                    try:
                        obj = json.loads(path.read_text("utf-8-sig"))
                        value = validate(self.name, obj)
                    except (ValueError, TypeError, RecursionError):
                        logging.warning("invalid %s", self.name)
                        self.event = "Configuração inválida. Dados recuperados."
                        if path != legacy:
                            path.replace(path.with_suffix(f".{time.time_ns()}.{secrets.token_hex(6)}.corrupt"))
                        continue
                    if path == self.path and value == obj and self.backup.exists():
                        self.value = value
                        self.stamp = self.signature()
                        try:
                            if self.backup.read_bytes() != path.read_bytes():
                                validate(self.name, json.loads(self.backup.read_text("utf8")))
                                atomic(self.backup, path.read_bytes())
                        except (ValueError, TypeError, RecursionError):
                            self.backup.replace(self.backup.with_suffix(f".{time.time_ns()}.{secrets.token_hex(6)}.corrupt"))
                            atomic(self.backup, path.read_bytes())
                    else:
                        self.commit(self.value if self.value is not None and path == self.backup else value)
                    return
                self.commit(self.value if self.value is not None else default)
        except (OSError, Timeout, UnicodeError):
            logging.warning("storage unavailable %s", self.name)
            self.event = "Falha no armazenamento. Usando configuração em memória."
            if self.value is None:
                self.value = default

    def refresh(self):
        if self.signature() == self.stamp and self.stamp is not None:
            return False
        self.load()
        logging.info("reload %s", self.name)
        return True
