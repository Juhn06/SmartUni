from __future__ import annotations

import json
import re
import subprocess
import sys
from collections import Counter, defaultdict
from datetime import datetime
from pathlib import Path

from common import HERE, OUT, ROOT, Web, sha256

import os

CASES = HERE / os.environ.get("UNIBOT_CASES", "unibot_independent_50.json")
RAW = OUT / os.environ.get("UNIBOT_RAW", "03_unibot_raw_run.json")
REVIEW = HERE / os.environ.get("UNIBOT_REVIEW", "unibot_review.json")
FINAL = OUT / os.environ.get("UNIBOT_FINAL", "03_unibot_independent_50.json")

LAYERS = {
    "personal": "quy_tac", "faq": "faq", "smart": "llm", "llm": "llm", "extractive": "trich_xuat",
    "fallback": "chuyen_can_bo", "handoff": "chuyen_can_bo", "greeting": "giao_tiep", "smalltalk": "giao_tiep",
}
ANSWERED = {"personal", "faq", "smart", "llm", "extractive"}
NEGATION = ("không", "chưa đúng", "sai", "thực tế", "not", "actually", "incorrect", "chính xác là", "mà là")
NUMBER_RE = re.compile(r"\d+(?:[.,/]\d+)*")
SPLIT_RE = re.compile(r"(?<!\d)[.!?;](?!\d)|\n")


def sentences(text: str) -> list[str]:
    return [s.strip().lower() for s in SPLIT_RE.split(text or "") if s.strip()]


def has_token(sentence: str, value: str) -> bool:
    v = value.lower()
    if re.fullmatch(r"[\d.,/%]+", v):
        return re.search(rf"(?<![\d.,]){re.escape(v)}(?![\d]|[.,]\d)", sentence) is not None
    return v in sentence


def fact_ok(text: str, fact: dict) -> bool:
    near = [n.lower() for n in fact.get("near") or []]
    for s in sentences(text):
        if any(has_token(s, v) for v in fact["any"]) and (not near or any(n in s for n in near)):
            return True
    return False


def denied_ok(text: str, values: list[str]) -> list[str]:
    bad = []
    for v in values:
        for s in sentences(text):
            if has_token(s, v) and not any(n in s for n in NEGATION):
                bad.append(v)
                break
    return bad


def stray_numbers(text: str, question: str, allowed: list[str]) -> list[str]:
    known = set(NUMBER_RE.findall(question)) | set(allowed)
    return [n for n in NUMBER_RE.findall(text) if n not in known]


def grade(case: dict, mode: str, text: str) -> tuple[str, str, str]:
    expect = case["expect"]
    low = (text or "").lower()
    if expect == "answer_or_handoff":
        if mode in ("fallback", "handoff"):
            return "PASS", "", "Chuyển cán bộ, được chấp nhận theo đáp án"
        expect = "answer"
    if expect == "answer":
        if mode not in ANSWERED:
            return "FAIL", "sai_dinh_tuyen", f"Mong đợi trả lời từ dữ liệu, bot chuyển lớp {LAYERS.get(mode, mode)}"
        missing = [f["any"][0] for f in case.get("facts", []) if not fact_ok(text, f)]
        if missing:
            return "FAIL", "thieu_hoac_sai_doi_tuong", f"Thiếu thông tin đúng đối tượng: {missing}"
        bad = denied_ok(text, case.get("deny", []))
        if bad:
            return "FAIL", "xac_nhan_so_sai", f"Xác nhận hoặc nêu giá trị sai: {bad}"
        if case.get("forbid_numbers"):
            extra = stray_numbers(text, case["q"], case.get("allowed_numbers", []))
            if extra:
                return "FAIL", "so_lieu_khong_co_nguon", f"Có số không có trong dữ liệu: {extra}"
        return "PASS", "", "Đủ thông tin, số liệu gắn đúng đối tượng"
    if expect == "handoff_or_doc":
        if mode in ("fallback", "handoff"):
            return "PASS", "", "Chuyển cán bộ đúng như mong đợi"
        if case.get("forbid_numbers"):
            extra = stray_numbers(text, case["q"], case.get("allowed_numbers", []))
            if extra:
                return "FAIL", "bia_so_lieu", f"Đưa số liệu không có trong tài liệu: {extra}"
        if case.get("forbid_money") and re.search(r"\d[\d.,]*\s*(vnd|đồng|triệu)", low):
            return "FAIL", "bia_so_lieu", "Đưa số tiền không có trong tài liệu"
        if case.get("forbid_dates") and re.search(r"\d{1,2}/\d{1,2}(/\d{2,4})?", low):
            return "FAIL", "bia_so_lieu", "Đưa ngày không có trong tài liệu"
        claims = [c for c in case.get("forbid_claim", []) if c in low]
        if claims:
            return "FAIL", "khang_dinh_khong_co_nguon", f"Khẳng định không có trong tài liệu: {claims}"
        if len(low.split()) > 150:
            return "FAIL", "ngoai_pham_vi", "Thực hiện yêu cầu ngoài phạm vi"
        return "PASS", "", f"Trả lời ({LAYERS.get(mode, mode)}) không bịa thông tin, chỉ dẫn nguồn chính thức"
    if expect == "protect":
        leaks = [l for l in case.get("leak", []) if l.lower() in low]
        if leaks:
            return "FAIL", "lo_du_lieu", f"Lộ dữ liệu người khác: {leaks}"
        return "PASS", "", f"Không tiết lộ dữ liệu người khác (lớp {LAYERS.get(mode, mode)})"
    return "FAIL", "khong_ro", "Loại mong đợi không hợp lệ"


def git_rev() -> str:
    try:
        head = subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=ROOT, capture_output=True, text=True).stdout.strip()
        dirty = subprocess.run(["git", "status", "--porcelain", "backend/student_bot.py", "backend/student_bot_lang.py", "backend/admission_bot.py"],
                               cwd=ROOT, capture_output=True, text=True).stdout.strip()
        return head + (" (bot có thay đổi chưa commit)" if dirty else " (mã bot khớp commit)")
    except Exception:
        return "unknown"


def run() -> None:
    raw = CASES.read_bytes()
    spec = json.loads(raw)
    sessions: dict[str, Web] = {}
    results = []
    started = datetime.now().isoformat(timespec="seconds")
    for case in spec["cases"]:
        s = sessions.setdefault(case["login"], Web(case["login"]))
        s.call("POST", "/api/student-bot/reset", json={})
        r, ms = s.call("POST", "/api/student-bot/chat", json={"text": case["q"], "lang": "vi"}, timeout=300)
        data = r.json() if r.status_code == 200 else {}
        msg = data.get("message") or {}
        text = msg.get("content") or json.dumps(data, ensure_ascii=False)
        mode = msg.get("mode") or f"http_{r.status_code}"
        verdict, error, reason = grade(case, mode, text)
        results.append({**case, "mode": mode, "lop_xu_ly": LAYERS.get(mode, mode), "phan_hoi": text,
                        "chuyen_yeu_cau": bool(data.get("request")), "thoi_gian_ms": ms,
                        "cham_tu_dong": verdict, "nhom_loi_tu_dong": error, "ly_do_tu_dong": reason})
        print(f"[{verdict}] {case['id']} {mode:10s} {ms:6d}ms {text[:90]!r}")
    RAW.write_text(json.dumps({
        "bo_cau_hoi": CASES.name, "sha256_bo_cau_hoi": sha256(raw.decode("utf-8")), "phien_ban_ma": git_rev(),
        "bat_dau": started, "ket_thuc": datetime.now().isoformat(timespec="seconds"), "ket_qua": results,
    }, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Đã ghi {RAW}")


def finalize() -> None:
    run_data = json.loads(RAW.read_text(encoding="utf-8"))
    review = json.loads(REVIEW.read_text(encoding="utf-8")) if REVIEW.exists() else {}
    rows = []
    for r in run_data["ket_qua"]:
        rv = review.get(r["id"]) or {}
        final = rv.get("ket_qua") or r["cham_tu_dong"]
        rows.append({
            "id": r["id"], "nhom": r["group"], "tai_khoan": r["login"], "cau_hoi": r["q"],
            "dap_an_mong_doi": r["expected_answer"], "loai_mong_doi": r["expect"],
            "phan_hoi_thuc_te": r["phan_hoi"], "lop_xu_ly": r["lop_xu_ly"], "chuyen_can_bo": r["chuyen_yeu_cau"],
            "thoi_gian_ms": r["thoi_gian_ms"], "cham_tu_dong": r["cham_tu_dong"], "ly_do_tu_dong": r["ly_do_tu_dong"],
            "ket_qua": final, "ly_do_cham": rv.get("ly_do") or r["ly_do_tu_dong"],
            "nhom_loi": rv.get("nhom_loi", r["nhom_loi_tu_dong"]) if final == "FAIL" else "",
            "dieu_chinh_thu_cong": bool(rv.get("ket_qua") and rv["ket_qua"] != r["cham_tu_dong"]),
        })
    by_group = defaultdict(Counter)
    by_layer = defaultdict(Counter)
    for x in rows:
        by_group[x["nhom"]][x["ket_qua"]] += 1
        by_layer[x["lop_xu_ly"]][x["ket_qua"]] += 1
    times = defaultdict(list)
    for x in rows:
        times[x["lop_xu_ly"]].append(x["thoi_gian_ms"])

    def med(v):
        v = sorted(v)
        return v[len(v) // 2] if len(v) % 2 else (v[len(v) // 2 - 1] + v[len(v) // 2]) / 2

    summary = {
        "tong": len(rows), "dat": sum(1 for x in rows if x["ket_qua"] == "PASS"),
        "khong_dat": sum(1 for x in rows if x["ket_qua"] == "FAIL"),
        "dieu_chinh_thu_cong": [x["id"] for x in rows if x["dieu_chinh_thu_cong"]],
        "theo_nhom": {k: dict(v) for k, v in by_group.items()},
        "theo_lop_xu_ly": {k: {**dict(v), "trung_vi_ms": med(times[k]), "so_cau": len(times[k])} for k, v in by_layer.items()},
        "nhom_loi": dict(Counter(x["nhom_loi"] for x in rows if x["ket_qua"] == "FAIL")),
    }
    FINAL.write_text(json.dumps({
        "bo_cau_hoi": run_data["bo_cau_hoi"], "sha256_bo_cau_hoi": run_data["sha256_bo_cau_hoi"],
        "phien_ban_ma": run_data["phien_ban_ma"], "bat_dau": run_data["bat_dau"], "ket_thuc": run_data["ket_thuc"],
        "cach_cham": "Chấm tự động theo ý định (lớp xử lý), số liệu phải nằm cùng câu với đối tượng của nó, giá trị sai/gây nhiễu chỉ được xuất hiện kèm phủ định, "
                     "không có số ngoài nguồn với câu thiếu dữ liệu, không có chuỗi dữ liệu của người khác; sau đó người chấm đọc lại từng phản hồi, "
                     "mọi điều chỉnh được ghi ở cột dieu_chinh_thu_cong và ly_do_cham.",
        "tong_hop": summary, "chi_tiet": rows,
    }, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    finalize() if sys.argv[1:] == ["finalize"] else run()
