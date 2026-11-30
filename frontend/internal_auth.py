from __future__ import annotations

import hashlib
import hmac
import os
import secrets
import threading
import time
from urllib.parse import unquote, urlsplit

SIGNED_HEADERS = (
    "X-User-Id",
    "X-Program-Scopes",
    "X-Dept-Codes",
    "X-Role-Mode",
    "X-As-Student",
    "X-Student-Email",
    "X-Actor",
    "X-Client-IP",
)
MAX_SKEW_SEC = 60
_seen_nonces: dict[str, float] = {}
_lock = threading.Lock()


def secret() -> bytes:
    return (os.environ.get("INTERNAL_API_SECRET") or "").encode("utf-8")


def body_digest(body) -> str:
    if body is None:
        body = b""
    if isinstance(body, str):
        body = body.encode("utf-8")
    if not isinstance(body, (bytes, bytearray)):
        return "stream"
    return hashlib.sha256(bytes(body)).hexdigest()


def canonical(method: str, target: str, ts: str, nonce: str, digest: str, headers) -> str:
    parts = [method.upper(), target, ts, nonce, digest]
    parts += [f"{name.lower()}:{headers.get(name) or ''}" for name in SIGNED_HEADERS]
    return "\n".join(parts)


def target_of(url: str) -> str:
    split = urlsplit(url)
    return unquote(split.path or "/") + (f"?{split.query}" if split.query else "")


def sign(method: str, url: str, body, headers) -> dict:
    key = secret()
    if not key:
        return {}
    ts = str(int(time.time()))
    nonce = secrets.token_hex(16)
    digest = body_digest(body)
    mac = hmac.new(key, canonical(method, target_of(url), ts, nonce, digest, headers).encode("utf-8"), hashlib.sha256).hexdigest()
    return {"X-Internal-Ts": ts, "X-Internal-Nonce": nonce, "X-Internal-Body": digest, "X-Internal-Sig": mac}


def _remember(nonce: str, now: float) -> bool:
    with _lock:
        for key, expiry in list(_seen_nonces.items()):
            if expiry < now:
                del _seen_nonces[key]
        if nonce in _seen_nonces:
            return False
        _seen_nonces[nonce] = now + 2 * MAX_SKEW_SEC
        return True


def verify(method: str, path: str, query: str, body: bytes | None, headers) -> tuple[bool, str]:
    key = secret()
    if not key:
        return False, "INTERNAL_API_SECRET chưa được cấu hình"
    ts = headers.get("X-Internal-Ts") or ""
    nonce = headers.get("X-Internal-Nonce") or ""
    sig = headers.get("X-Internal-Sig") or ""
    declared = headers.get("X-Internal-Body") or ""
    if not (ts and nonce and sig and declared):
        return False, "Thiếu chữ ký nội bộ"
    try:
        stamp = int(ts)
    except ValueError:
        return False, "Thời điểm ký không hợp lệ"
    now = time.time()
    if abs(now - stamp) > MAX_SKEW_SEC:
        return False, "Chữ ký đã hết hạn"
    if declared != "stream" and declared != body_digest(body):
        return False, "Nội dung yêu cầu không khớp chữ ký"
    target = path + (f"?{query}" if query else "")
    expected = hmac.new(key, canonical(method, target, ts, nonce, declared, headers).encode("utf-8"), hashlib.sha256).hexdigest()
    if not hmac.compare_digest(expected, sig):
        return False, "Chữ ký không hợp lệ"
    if not _remember(nonce, now):
        return False, "Yêu cầu bị phát lại"
    return True, ""


def install_requests_signer(api_base: str) -> None:
    import requests

    base = api_base.rstrip("/")
    original = requests.Session.send
    if getattr(original, "_smartuni_signed", False):
        return

    def send(self, request, **kwargs):
        if request.url and (request.url == base or request.url.startswith(base + "/")):
            for name in ("X-Internal-Ts", "X-Internal-Nonce", "X-Internal-Body", "X-Internal-Sig"):
                request.headers.pop(name, None)
            request.headers.update(sign(request.method or "GET", request.url, request.body, request.headers))
        return original(self, request, **kwargs)

    send._smartuni_signed = True
    requests.Session.send = send
