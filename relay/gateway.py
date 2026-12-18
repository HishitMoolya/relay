"""FreeLLMAPI integration. Keys stay server-side. Only explicit chat selections use it."""
import re
import threading
import time

from .network import ServiceError, request

MODES = {
    "auto": "Dashboard fallback chain",
    "auto:balanced": "Balanced",
    "auto:fast": "Fast",
    "auto:smart": "Higher intelligence",
    "auto:reliable": "Reliable",
    "auto:cheap": "Budget",
}


def catalog(payload):
    rows = payload.get("data") if isinstance(payload, dict) else None
    if not isinstance(rows, list):
        raise ValueError("Invalid FreeLLMAPI catalog. Check the /v1 base URL.")
    result = {}
    for row in rows:
        if not isinstance(row, dict) or row.get("available") is False:
            continue
        name = row.get("id")
        if not isinstance(name, str) or not re.fullmatch(r"[^\s\x00-\x1f]{1,256}", name):
            continue
        if name in MODES or name == "fusion":
            continue
        profile = name.startswith("auto:")
        if not profile and row.get("execution_status") != "ready":
            continue
        params = row.get("supported_parameters")
        tools = profile or (isinstance(params, list) and "tools" in params)
        result[name] = dict(id=name, tools=tools, profile=profile)
    return list(result.values())


class Gateway:
    def __init__(self, config):
        self.c = config
        self.lock = threading.Lock()
        self.models = []
        self.expires = 0

    def require_key(self):
        if not self.c.gateway_key:
            raise ValueError("Add FREELLMAPI_KEY to .env and restart Relay.")

    def discover(self, refresh=False):
        self.require_key()
        with self.lock:
            if refresh or time.monotonic() >= self.expires:
                payload = request(self.c.gateway_base+"/models", token=self.c.gateway_key,
                                  query={"execution_status":"ready"}, timeout=10)
                self.models = catalog(payload)
                self.expires = time.monotonic()+60
            return self.models

    def select(self, model):
        if not model:
            return None
        self.require_key()
        if not isinstance(model, str):
            raise ValueError("Invalid model ID")
        if model in MODES:
            return dict(id=model, tools=True)
        for row in self.discover():
            if model == row["id"]:
                return row
        raise ValueError("Model is unavailable. Refresh FreeLLMAPI models.")

    def complete(self, body):
        self.require_key()
        headers = {}
        try:
            result = request(self.c.gateway_base+"/chat/completions", token=self.c.gateway_key,
                             body=body, timeout=self.c.gateway_timeout, metadata=headers)
        except ServiceError as exc:
            if exc.status in (401,403):
                raise ValueError("FreeLLMAPI denied access. Check the unified key and permissions.") from None
            raise
        return result, headers
