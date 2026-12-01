from __future__ import annotations

import json
import os
import subprocess
import sys
import time
from collections import defaultdict

import requests
from dotenv import load_dotenv

from common import BACKEND, OUT, Web, db

load_dotenv(BACKEND / ".env")
sys.path.insert(0, str(BACKEND))

import student_bot as sb
import student_bot_lang as sl
from tn05_performance import stats

QUESTIONS = [
    ("E2eMscm", "tôi còn nợ bao nhiêu tiền"), ("E2eMms", "lịch thi của tôi"), ("E2eMba", "điểm các môn của tôi"),
    ("E2eMscm", "chuyên cần môn Logistics của tôi"), ("E2eMms", "tôi có học bổng không"), ("E2eMba", "luận văn của tôi"),
    ("E2eMscm", "What do I still owe?"), ("E2eMms", "What are my grades?"), ("E2eMba", "Who is my thesis supervisor?"),
    ("E2eMscm", "Học phí kỳ 1 của mình còn thiếu bao nhiêu?"), ("E2eMms", "Điểm thi cuối kỳ môn Marketing Strategy của mình là mấy?"),
    ("E2eMba", "Luận văn của mình được chấm bao nhiêu điểm?"), ("E2eMscm", "Khi nào mình thi cuối kỳ môn Logistics & Distribution?"),
    ("E2eMms", "Mình đã bắt đầu làm luận văn chưa?"), ("E2eMba", "Ai là người hướng dẫn luận văn của mình?"),
    ("E2eMscm", "Luận văn của mình đã có giảng viên hướng dẫn chưa?"), ("E2eMms", "Thư viện cho mượn sách tối đa bao nhiêu cuốn?"),
    ("E2eMba", "Mình bảo vệ luận văn ở phòng nào?"), ("E2eMscm", "Tuần này mình có lịch học hay lịch thi gì?"),
    ("E2eMms", "Buổi học tiếp theo của mình là khi nào?"),
]
OLLAMA = os.environ.get("OLLAMA_HOST", "http://127.0.0.1:11434")


def ollama_ps() -> list[dict]:
    try:
        return requests.get(f"{OLLAMA}/api/ps", timeout=5).json().get("models") or []
    except Exception:
        return []


def model_load_ms(model: str) -> dict:
    requests.post(f"{OLLAMA}/api/generate", json={"model": model, "keep_alive": 0}, timeout=60)
    time.sleep(2)
    t0 = time.perf_counter()
    r = requests.post(f"{OLLAMA}/api/generate", json={"model": model, "prompt": "xin chào", "stream": False, "options": {"num_predict": 1}}, timeout=600).json()
    return {"tong_ms": int((time.perf_counter() - t0) * 1000), "load_duration_ms": int((r.get("load_duration") or 0) / 1e6)}


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    model = sb.student_model()
    result = {"mo_hinh": model, "nap_mo_hinh_khi_lanh": model_load_ms(model)}
    timings: dict = defaultdict(list)
    from rag_service import _get_client

    client = _get_client()
    original_create = client.chat.completions.create
    original_translate = sl.llm_translate
    original_verify = sb.verify_answer
    state = {"llm": 0.0, "translate": 0.0, "verify": 0.0}

    def create(*a, **k):
        t0 = time.perf_counter()
        try:
            return original_create(*a, **k)
        finally:
            state["llm"] += time.perf_counter() - t0

    def translate(*a, **k):
        t0 = time.perf_counter()
        try:
            return original_translate(*a, **k)
        finally:
            state["translate"] += time.perf_counter() - t0

    def verify(*a, **k):
        t0 = time.perf_counter()
        try:
            return original_verify(*a, **k)
        finally:
            state["verify"] += time.perf_counter() - t0

    client.chat.completions.create = create
    sl.llm_translate = translate
    sb.verify_answer = verify
    conn = db()
    ctxs = {}
    rows = []
    for rnd in ("lan_1_bo_dem_rong", "lan_2_hoi_lai"):
        for login, q in QUESTIONS:
            if login not in ctxs:
                uid = conn.execute("SELECT id FROM user WHERE email = ?", (login,)).fetchone()[0]
                ctxs[login] = sb.student_context(conn, uid)
            ctx = ctxs[login]
            text = sb.normalize_question(q)
            lang = sb.question_lang(text)
            for k in state:
                state[k] = 0.0
            cache_before = len(sb._ANSWER_CACHE)
            t0 = time.perf_counter()
            decision = sb.route(conn, ctx, text, lang)
            t1 = time.perf_counter()
            sb.compose_reply(ctx, text, decision, lang)
            t2 = time.perf_counter()
            llm_ms = state["llm"] * 1000
            row = {"vong": rnd, "cau_hoi": q, "lop": decision["mode"], "route_ms": round((t1 - t0) * 1000, 1), "compose_ms": round((t2 - t1) * 1000, 1),
                   "tong_trong_tien_trinh_ms": round((t2 - t0) * 1000, 1), "goi_llm_ms": round(llm_ms, 1), "dich_llm_ms": round(state["translate"] * 1000, 1),
                   "kiem_chung_ms": round(state["verify"] * 1000, 1), "bo_dem_cau_tra_loi": "hit" if decision["mode"] == "smart" and llm_ms == 0 else ("miss" if llm_ms else "khong_dung"),
                   "co_moi_cache": len(sb._ANSWER_CACHE) > cache_before}
            row["xu_ly_khong_tinh_llm_ms"] = round(row["tong_trong_tien_trinh_ms"] - row["goi_llm_ms"] - row["dich_llm_ms"], 1)
            rows.append(row)
            print(f"{rnd} {row['lop']:9s} tổng {row['tong_trong_tien_trinh_ms']:8.1f} llm {row['goi_llm_ms']:8.1f} dịch {row['dich_llm_ms']:7.1f} {q}")
    groups = defaultdict(list)
    for r in rows:
        groups[(r["vong"], r["lop"])].append(r)
    result["theo_lop"] = {f"{v}|{l}": {"tong": stats([x["tong_trong_tien_trinh_ms"] for x in g]), "goi_llm": stats([x["goi_llm_ms"] for x in g if x["goi_llm_ms"]]),
                                        "dich_llm": stats([x["dich_llm_ms"] for x in g if x["dich_llm_ms"]]), "kiem_chung": stats([x["kiem_chung_ms"] for x in g if x["kiem_chung_ms"]]),
                                        "xu_ly_khong_tinh_llm": stats([x["xu_ly_khong_tinh_llm_ms"] for x in g])} for (v, l), g in groups.items()}
    result["bo_dem"] = {v: dict(__import__("collections").Counter(r["bo_dem_cau_tra_loi"] for r in rows if r["vong"] == v)) for v in ("lan_1_bo_dem_rong", "lan_2_hoi_lai")}
    result["ollama_ps_sau_do"] = [{"ten": m.get("name"), "kich_thuoc_GB": round((m.get("size") or 0) / 1e9, 2), "size_vram": m.get("size_vram")} for m in ollama_ps()]
    try:
        out = subprocess.run(["powershell", "-NoProfile", "-Command",
                              "Get-Process llama-server -ErrorAction SilentlyContinue | ForEach-Object { [math]::Round($_.WorkingSet64/1MB) }"],
                             capture_output=True, text=True, timeout=20).stdout.split()
        result["ram_llama_server_MB"] = [int(x) for x in out]
    except Exception:
        result["ram_llama_server_MB"] = []
    result["ghi_chu"] = ("Đo trong tiến trình (route + compose_reply), không gồm HTTP; thời gian HTTP toàn trình xem 08_student_final_holdout.json và 07_old50_regression.json. "
                         "Vòng 2 hỏi lại đúng câu cũ để đo bộ đệm câu trả lời; câu tiếng Anh ở lớp quy tắc có thể gọi mô hình để dịch phần còn tiếng Việt.")
    (OUT / "07_performance_bench.json").write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    with (OUT / "07_performance_bench_rows.json").open("w", encoding="utf-8") as f:
        json.dump(rows, f, ensure_ascii=False, indent=2)
    print(json.dumps({k: v for k, v in result.items() if k != "theo_lop"}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
