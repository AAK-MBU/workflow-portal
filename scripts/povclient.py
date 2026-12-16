"""Tiny stdlib-only browser for the pov mocks (cookie jar + scripted OIDC login).

*.pov.localhost is pinned to 127.0.0.1 (pov-edge only listens there) and the
mock CA is trusted. Set POV_CA to the path of its ca.crt.
"""

from __future__ import annotations

import http.cookiejar
import json
import os
import socket
import ssl
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

CA = Path(os.environ["POV_CA"])

_orig_getaddrinfo = socket.getaddrinfo


def _getaddrinfo(host, *args, **kwargs):
    if isinstance(host, str) and host.endswith(".pov.localhost"):
        host = "127.0.0.1"
    return _orig_getaddrinfo(host, *args, **kwargs)


socket.getaddrinfo = _getaddrinfo


class Browser:
    def __init__(self, base: str) -> None:
        self.base = base.rstrip("/")
        self.jar = http.cookiejar.CookieJar()
        ctx = ssl.create_default_context(cafile=str(CA))
        self.opener = urllib.request.build_opener(
            urllib.request.HTTPCookieProcessor(self.jar), urllib.request.HTTPSHandler(context=ctx)
        )

    def _url(self, path: str) -> str:
        return path if path.startswith("http") else self.base + path

    def request(self, method: str, path: str, data: bytes | None = None, headers: dict | None = None):
        req = urllib.request.Request(self._url(path), data=data, method=method, headers=headers or {})
        try:
            resp = self.opener.open(req, timeout=30)
            return resp.status, resp.geturl(), resp.read()
        except urllib.error.HTTPError as exc:
            return exc.code, exc.geturl(), exc.read()

    def get_json(self, path: str):
        status, _, body = self.request("GET", path, headers={"accept": "application/json"})
        try:
            return status, json.loads(body)
        except ValueError:
            return status, body.decode("utf-8", "replace")[:300]

    def post_json(self, path: str, payload=None):
        data = json.dumps(payload if payload is not None else {}).encode()
        status, _, body = self.request(
            "POST", path, data=data, headers={"accept": "application/json", "content-type": "application/json"}
        )
        try:
            return status, json.loads(body)
        except ValueError:
            return status, body.decode("utf-8", "replace")[:300]

    def login(self, user: str, start: str = "/login") -> str:
        """Follow redirects to the mock IdP, pick `user`, follow back. Returns final URL."""
        status, url, _ = self.request("GET", start)
        if "/oauth2/authorize" not in url:
            raise RuntimeError(f"did not reach the IdP (status {status}, url {url})")
        status, final, _ = self.request("POST", url, data=urllib.parse.urlencode({"sub": user}).encode())
        return final
