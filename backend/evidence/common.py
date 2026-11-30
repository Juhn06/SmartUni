from __future__ import annotations

import csv
import hashlib
import json
import os
import re
import sqlite3
import time
from pathlib import Path

import requests
from dotenv import load_dotenv

HERE = Path(__file__).resolve().parent
BACKEND = HERE.parent
ROOT = BACKEND.parent
OUT = Path(os.environ.get("EVIDENCE_OUT") or ROOT / "docs" / "minh_chung_ch4")
OUT.mkdir(parents=True, exist_ok=True)
load_dotenv(BACKEND / ".env")

WEB = os.environ.get("EVIDENCE_WEB", "http://127.0.0.1:8037").rstrip("/")
API = os.environ.get("EVIDENCE_API", "http://127.0.0.1:8036").rstrip("/")
DB = os.environ.get("EVIDENCE_DB", "")
PASSWORD = os.environ.get("EVIDENCE_PASSWORD", "123!")

SIGNING = os.environ.get("EVIDENCE_SIGN", "1") == "1"
if SIGNING:
    import sys as _sys

    _sys.path.insert(0, str(BACKEND))
    import internal_auth as _internal_auth

    _internal_auth.install_requests_signer(API)

COLUMNS = ["id", "nhom", "dieu_kien", "dau_vao", "mong_doi", "thuc_te", "ket_qua", "thoi_gian_ms", "ly_do", "minh_chung"]


def db() -> sqlite3.Connection:
    if not DB:
        raise SystemExit("Chưa đặt EVIDENCE_DB (đường dẫn bản sao cơ sở dữ liệu kiểm thử)")
    conn = sqlite3.connect(DB, timeout=30)
    conn.row_factory = sqlite3.Row
    return conn


def sha256(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def mask(token: str) -> str:
    return f"sha256:{sha256(token)[:12]}" if token else ""


def user_id(login: str) -> int:
    with db() as conn:
        row = conn.execute("SELECT id FROM user WHERE email = ?", (login,)).fetchone()
    if not row:
        raise SystemExit(f"Không có tài khoản {login} trong cơ sở dữ liệu kiểm thử")
    return int(row[0])


class Web:
    def __init__(self, login: str | None = None):
        self.login = login
        self.s = requests.Session()
        if login:
            r = self.s.post(f"{WEB}/login", data={"email": login, "password": PASSWORD}, allow_redirects=False, timeout=30)
            if r.status_code not in (301, 302) or "/login" in r.headers.get("Location", ""):
                raise SystemExit(f"Đăng nhập {login} thất bại: {r.status_code}")

    def call(self, method: str, path: str, **kw) -> tuple[requests.Response, int]:
        kw.setdefault("timeout", 120)
        kw.setdefault("allow_redirects", False)
        t0 = time.perf_counter()
        r = self.s.request(method, f"{WEB}{path}", **kw)
        return r, int((time.perf_counter() - t0) * 1000)


def api_call(method: str, path: str, user: int | None = None, **kw) -> tuple[requests.Response, int]:
    headers = dict(kw.pop("headers", {}) or {})
    if user is not None:
        headers["X-User-Id"] = str(user)
    kw.setdefault("timeout", 120)
    t0 = time.perf_counter()
    r = requests.request(method, f"{API}{path}", headers=headers, **kw)
    return r, int((time.perf_counter() - t0) * 1000)


def raw_call(method: str, path: str, headers: dict | None = None, body: bytes | None = None) -> tuple[int, str, int]:
    import urllib.error
    import urllib.request

    req = urllib.request.Request(f"{API}{path}", data=body, method=method, headers=headers or {})
    t0 = time.perf_counter()
    try:
        with urllib.request.urlopen(req, timeout=60) as resp:
            status, text = resp.status, resp.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as e:
        status, text = e.code, e.read().decode("utf-8", "replace")
    return status, text, int((time.perf_counter() - t0) * 1000)


def page_message(html: str) -> str:
    found = re.findall(r'<p class="badge[^"]*"[^>]*>(.*?)</p>', html or "", re.S)
    return re.sub(r"\s+", " ", found[0]).strip() if found else ""


def body(r: requests.Response, limit: int = 220) -> str:
    try:
        data = r.json()
        text = json.dumps(data, ensure_ascii=False)
    except ValueError:
        text = re.sub(r"\s+", " ", r.text or "")
    return text[:limit]


class Report:
    def __init__(self, name: str):
        self.name = name
        self.rows: list[dict] = []

    def add(self, **row) -> dict:
        row = {k: row.get(k, "") for k in COLUMNS}
        self.rows.append(row)
        print(f"[{row['ket_qua']}] {row['id']} {row['thuc_te'][:110]}")
        return row

    def save(self) -> Path:
        path = OUT / self.name
        with path.open("w", encoding="utf-8-sig", newline="") as f:
            w = csv.DictWriter(f, fieldnames=COLUMNS)
            w.writeheader()
            w.writerows(self.rows)
        summary = {k: sum(1 for r in self.rows if r["ket_qua"] == k) for k in ("PASS", "FAIL", "SKIP")}
        print(f"Đã ghi {path} | {len(self.rows)} case | {summary}")
        return path


def now_iso() -> str:
    from datetime import datetime, timezone

    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%f")[:-3] + "Z"
