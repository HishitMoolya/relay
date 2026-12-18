from pathlib import Path
import os
import re
import tomllib
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parents[1]


def endpoint(url, local=False):
    parts = urlsplit(url)
    if not parts.hostname or parts.username or parts.password or parts.query or parts.fragment:
        raise ValueError("Use an endpoint without credentials, query or fragment")
    if parts.scheme != "https" and not (
        local and parts.scheme == "http" and parts.hostname in ("localhost", "127.0.0.1", "::1")
    ):
        raise ValueError("Only HTTPS or a loopback model URL is allowed")
    return url.rstrip("/")


class Config:
    def __init__(self, root=ROOT):
        self.root = Path(root)
        self.workspace = self.root / "workspace"
        self.data = self.root / "data"
        for directory in (self.workspace, self.data):
            directory.mkdir(mode=0o700, exist_ok=True)
        self.env = {}
        path = self.root / ".env"
        if path.exists():
            for line in path.read_text("utf-8-sig").splitlines():
                if line.strip() and not line.lstrip().startswith("#"):
                    key, _, value = line.partition("=")
                    self.env[key.strip()] = value.strip().strip("\"'")
        path = self.root / "config.toml"
        cfg = tomllib.loads(path.read_text("utf-8-sig")) if path.exists() else {}
        model = cfg.get("model", {})
        self.base = endpoint(model.get("base", "http://127.0.0.1:11434/v1"), True)
        self.model = model.get("name", "qwen3:4b")
        self.local = urlsplit(self.base).hostname in ("127.0.0.1", "localhost", "::1")
        self.key = self.secret(model.get("key_env", ""))
        gateway = cfg.get("freellmapi", {})
        self.gateway_base = endpoint(gateway.get("base", "http://127.0.0.1:3001/v1"), True)
        self.gateway_key_env = gateway.get("key_env", "FREELLMAPI_KEY")
        self.gateway_key = self.secret(self.gateway_key_env)
        self.gateway_timeout = gateway.get("timeout", 90)
        if type(self.gateway_timeout) is not int or not 5 <= self.gateway_timeout <= 300:
            raise ValueError("FreeLLMAPI timeout must be 5–300 seconds")
        self.gateway_fallback = gateway.get("fallback_local", False) is True
        if self.gateway_fallback and (not self.local or self.base == self.gateway_base):
            raise ValueError("FreeLLMAPI fallback requires a separate local model endpoint")
        self.apis = cfg.get("api", {})
        self.commands = cfg.get("command", {})
        for name in [*self.apis, *self.commands]:
            if not re.fullmatch("[a-z][a-z0-9_]{0,39}", name):
                raise ValueError("Invalid integration name")
        for api in self.apis.values():
            endpoint(api["url"])
            if api["method"] not in ("GET", "POST") or not isinstance(api["fields"], list):
                raise ValueError("Configure GET or POST and a fields list")
        for command in self.commands.values():
            if not isinstance(command["argv"], list) or not command["argv"]:
                raise ValueError("Configure a fixed argv list")

    def secret(self, name):
        return os.getenv(name, self.env.get(name, "")) if name else ""
