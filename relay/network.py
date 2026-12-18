"""Bounded JSON transport with no redirects, inherited proxy or automatic retries."""
import json
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import build_opener, HTTPRedirectHandler, ProxyHandler, Request


class ServiceError(ValueError):
    def __init__(self, status, message):
        self.status = status
        super().__init__(message)


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


def request(url, *, token="", headers=None, body=None, query=None, form=None, timeout=25, metadata=None):
    h = {"Accept": "application/json", "User-Agent": "RelayLocal/1", **(headers or {})}
    if token:
        h["Authorization"] = "Bearer " + token
    if query:
        url += "?" + urlencode(query)
    data = None
    if body is not None:
        data = json.dumps(body,ensure_ascii=False,separators=(",",":")).encode()
        h["Content-Type"] = "application/json"
    if form is not None:
        data = urlencode(form).encode()
        h["Content-Type"] = "application/x-www-form-urlencoded"
    try:
        opener = build_opener(ProxyHandler({}), NoRedirect())
        with opener.open(Request(url, data=data, headers=h), timeout=timeout) as response:
            if metadata is not None:
                for key in ("X-Routed-Via", "X-Fallback-Attempts"):
                    metadata[key] = response.headers.get(key, "")[:200]
            raw = response.read(2_000_001)
            if len(raw) > 2_000_000:
                raise ValueError("Response too large")
            return json.loads(raw) if raw else {"ok": True}
    except HTTPError as e:
        raise ServiceError(e.code, f"Service returned HTTP {e.code}. Check permissions, endpoint and model.") from None
    except (URLError, OSError, TimeoutError):
        raise ServiceError(0, "Could not reach service or request timed out. Check connection and service status.") from None
    except (UnicodeError, json.JSONDecodeError):
        raise ValueError("Service returned invalid JSON") from None
