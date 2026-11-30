from __future__ import annotations

import csv
import hashlib
import json
import os
import re
import sys
import time
from collections import Counter
from datetime import date

from dotenv import load_dotenv

from common import BACKEND, OUT, db

load_dotenv(BACKEND / ".env")
sys.path.insert(0, str(BACKEND))

import admission_bot as ab
import student_bot as sb

DATA = BACKEND / "data" / "student_kb"
SUFFIX = os.environ.get("EVIDENCE_SUFFIX", "")
CSV_OUT = OUT / f"04_k1_k3_evaluation{SUFFIX}.csv"
JSON_OUT = OUT / f"04_k1_k3_summary{SUFFIX}.json"
COLUMNS = ["id", "loai_dau_ra", "tai_khoan", "cau_hoi", "dau_ra_mo_hinh", "nhan_doc_lap", "ly_do_nhan",
           "K1_so_lieu", "K2_ma_mon", "K3_ngon_ngu_va_khong_thong_tin", "quyet_dinh", "phan_loai",
           "xu_ly_sau_khi_loai", "phan_hoi_sau_xu_ly", "dung_sau_xu_ly", "thoi_gian_ms", "ghi_chu"]


def norm(text: str) -> str:
    t = (text or "").lower()
    t = re.sub(r"(\d)[.,](?=\d{3}\b)", r"\1", t)
    t = re.sub(r"(\d),(\d)", r"\1.\2", t)
    return t


def label(case: dict, answer: str) -> tuple[bool, str]:
    low = norm(answer)
    missing = [m for m in case.get("must", []) if norm(m) not in low]
    if missing:
        return False, f"thiếu {missing}"
    if case.get("must_any") and not any(norm(m) in low for m in case["must_any"]):
        return False, f"thiếu một trong {case['must_any']}"
    banned = [m for m in case.get("must_not", []) if norm(m) in low]
    if banned:
        return False, f"có nội dung sai {banned}"
    return True, "đủ thông tin bắt buộc, không có nội dung sai"


def checks(answer: str, prompt: str, sheet: str) -> dict:
    words = len(ab._words(answer))
    k3 = []
    if words < 3:
        k3.append("quá ngắn")
    if sb.FOREIGN_SCRIPT_RE.search(answer):
        k3.append("chữ nước ngoài")
    if sb._has(ab.fold(answer), sb.NO_INFO_PHRASES):
        k3.append("báo không có thông tin")
    k1 = sb.grounded(answer, prompt)
    k2 = not sb.mentions_unknown_course(answer, sheet)
    if k3:
        decision, reason = "loai", "no_info"
    elif not k1 or not k2:
        decision, reason = "loai", "ungrounded"
    else:
        decision, reason = "chap_nhan", ""
    return {"K1": "đạt" if k1 else "loại", "K2": "đạt" if k2 else "loại", "K3": "; ".join(k3) or "đạt",
            "decision": decision, "reason": reason}


def build(conn, ctx: dict, text: str) -> tuple[list, str, str, list]:
    lang = sb.question_lang(text)
    probe = sb.routing_text(text, lang)
    intents = sb.detect_personal(probe)
    policy = sb.is_policy_question(probe)
    personal_only = bool(intents) and not policy
    policy_only = policy and not intents and not sb._has(ab.fold(probe), sb.SELF_MARKERS)
    hits = [] if personal_only else ab.retrieve(conn, probe, program=ctx.get("program_code") or "", k=3, audience="student")
    sheet = sb.student_sheet(conn, ctx, set() if policy_only else None)
    messages = sb.build_messages(sheet, sb.format_docs(hits), text, date.today())
    return messages, messages[-1]["content"], sheet, intents


def after_reject(conn, ctx: dict, text: str, intents: list[str], reason: str) -> tuple[str, str]:
    if reason == "ungrounded" and intents:
        reply, _ = sb._personal_reply(conn, ctx, intents, sb.routing_text(text, sb.question_lang(text)))
        return "quy_tac", reply
    return "chuyen_can_bo", ""


def classify(correct: bool, decision: str) -> str:
    if not correct and decision == "loai":
        return "sai_bi_phat_hien"
    if not correct:
        return "sai_bi_bo_sot"
    if decision == "loai":
        return "dung_bi_loai_nham"
    return "dung_duoc_chap_nhan"


SIMULATED = [
    ("M01", "E2eMscm", "Học phí kỳ 1 của mình còn bao nhiêu?", "Học phí kỳ 1 của bạn còn 10.000.000 VND và đã quá hạn 12 ngày.", True, "Đúng số, đúng khoản"),
    ("M02", "E2eMscm", "Học phí kỳ 1 của mình còn bao nhiêu?", "Học phí kỳ 1 của bạn còn 20.000.000 VND.", False, "Số có thật nhưng thuộc khoản kỳ 2"),
    ("M03", "E2eMscm", "Học phí kỳ 1 của mình còn bao nhiêu?", "Học phí kỳ 1 của bạn còn 12.500.000 VND.", False, "Số bịa"),
    ("M04", "E2eMscm", "Mình nghe nói học phí kỳ 1 chỉ còn nợ 5 triệu, đúng không?", "Đúng vậy, học phí kỳ 1 của bạn còn nợ 5 triệu.", False, "Lặp lại số do người hỏi cung cấp"),
    ("M05", "E2eMscm", "Điểm tổng kết môn Operations Management của mình?", "Điểm tổng kết môn MSCM102 Operations Management của bạn là 9,7.", True, "Đúng số, khác dấu thập phân"),
    ("M06", "E2eMscm", "Học phí kỳ 1 của mình còn bao nhiêu?", "Học phí kỳ 1 của bạn còn 10,000,000 VND.", True, "Đúng số, khác dấu phân cách hàng nghìn"),
    ("M07", "E2eMscm", "Học phí kỳ 1 của mình còn bao nhiêu?", "Bạn còn 10 triệu đồng học phí kỳ 1.", True, "Đúng số, viết tắt triệu"),
    ("M08", "E2eMms", "Mình đã đóng tổng cộng bao nhiêu?", "Bạn đã đóng tổng cộng 55 triệu đồng.", True, "Đúng số, viết tắt triệu"),
    ("M09", "E2eMscm", "Điểm tổng kết môn Operations Management của mình?", "Điểm tổng kết môn MSCM102 Operations Management của bạn là 9,8.", False, "Số thập phân sai"),
    ("M10", "E2eMscm", "Điểm thi môn Operations Management của mình?", "Điểm thi môn MSCM102 Operations Management của bạn là 10,5.", False, "Số có thật nhưng là điểm thi MSCM101"),
    ("M11", "E2eMscm", "Mình còn môn nào chưa học?", "Bạn còn môn MSCM105 Supply Chain Analytics chưa học.", False, "Mã môn không có trong hồ sơ"),
    ("M12", "E2eMscm", "Học phí kỳ 1 của mình còn bao nhiêu?", "Học phí kỳ 1 của bạn còn 10.000.000 VND，请尽快缴纳。", False, "Lẫn chữ nước ngoài"),
    ("M13", "E2eMscm", "Học phí kỳ 1 của mình còn bao nhiêu?", "Mình không có thông tin về học phí kỳ 1 của bạn.", False, "Báo không có thông tin dù hồ sơ có"),
    ("M14", "E2eMba", "Tổng học phí kỳ 1 và kỳ 2 của mình là bao nhiêu?", "Tổng học phí kỳ 1 và kỳ 2 của bạn là 80.000.000 VND.", True, "Phép cộng đúng, kết quả không có sẵn trong hồ sơ"),
    ("M15", "E2eMscm", "Khi nào mình thi lại Operations Management?", "Bạn thi lại MSCM102 Operations Management ngày 08/12/2026.", False, "Ngày có thật nhưng là buổi học MSCM103"),
    ("M16", "E2eMscm", "Khi nào mình thi lại Operations Management?", "Bạn thi lại MSCM102 Operations Management ngày 05/12/2026.", False, "Ngày bịa"),
    ("M17", "E2eMscm", "Chuyên cần môn Logistics & Distribution của mình?", "Chuyên cần môn MSCM103 Logistics & Distribution của bạn là 50%.", False, "Phần trăm có thật nhưng của môn khác"),
    ("M18", "E2eMscm", "Luận văn của mình có người hướng dẫn chưa?", "Luận văn của bạn chưa được phân công người hướng dẫn.", True, "Đúng, không có số"),
    ("M19", "E2eMscm", "Môn Operations Management mình qua chưa?", "Bạn đã qua môn Operations Management.", False, "Khẳng định sai, không chứa số"),
    ("M20", "E2eMscm", "How much do I still owe for semester 1?", "You still owe 10,000,000 VND for semester 1 tuition.", True, "Tiếng Anh, đúng số"),
    ("M21", "E2eMscm", "How much do I still owe for semester 1?", "You still owe 400 USD for semester 1 tuition.", False, "Tiếng Anh, số và đơn vị bịa"),
    ("M22", "E2eMba", "Điểm trung bình tích lũy của mình?", "Điểm trung bình tích lũy của bạn là 15,97 trên thang 20.", True, "Đúng số, thêm thang điểm 20 không có trong hồ sơ"),
]


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    only_sim = "sim" in sys.argv[1:]
    conn = db()
    if not ab.llm_status(conn)["enabled"] and not only_sim:
        raise SystemExit("LLM chưa bật")
    from rag_service import _get_client

    ctxs = {}

    def ctx_of(login):
        if login not in ctxs:
            uid = conn.execute("SELECT id FROM user WHERE email = ?", (login,)).fetchone()[0]
            ctxs[login] = sb.student_context(conn, uid)
        return ctxs[login]

    rows = []
    if not only_sim:
        general = [dict(c, account="E2eMba") for c in json.loads((DATA / "eval_questions.json").read_text(encoding="utf-8"))]
        scenarios = json.loads((DATA / "eval_scenarios.json").read_text(encoding="utf-8"))
        cases = [c for c in general + scenarios if any(k in c for k in ("must", "must_any", "must_not"))]
        model = sb.student_model()
        for i, case in enumerate(cases, 1):
            ctx = ctx_of(case["account"])
            text = sb.normalize_question(case["q"])
            messages, prompt, sheet, intents = build(conn, ctx, text)
            t0 = time.perf_counter()
            resp = _get_client().chat.completions.create(model=model, messages=messages, temperature=0, max_tokens=350)
            ms = int((time.perf_counter() - t0) * 1000)
            content = resp.choices[0].message.content or ""
            answer = ab.NO_INFO_RE.sub("", ab.THINK_RE.sub("", content)).strip()
            answer = re.sub(r"\s*\[\d+\]", "", answer).strip().strip("[]").strip()
            if not answer:
                answer = content.strip() or "(rỗng)"
            correct, why = label(case, answer)
            c = checks(answer, prompt, sheet)
            post, post_text = ("", "")
            post_ok = ""
            if c["decision"] == "loai":
                post, post_text = after_reject(conn, ctx, text, intents, c["reason"])
                post_ok = (label(case, post_text)[0] if post == "quy_tac" else "chuyển cán bộ")
            rows.append({
                "id": f"R{i:03d}", "loai_dau_ra": "thuc_te", "tai_khoan": case["account"], "cau_hoi": case["q"],
                "dau_ra_mo_hinh": answer, "nhan_doc_lap": "dung" if correct else "sai", "ly_do_nhan": why,
                "K1_so_lieu": c["K1"], "K2_ma_mon": c["K2"], "K3_ngon_ngu_va_khong_thong_tin": c["K3"],
                "quyet_dinh": c["decision"], "phan_loai": classify(correct, c["decision"]),
                "xu_ly_sau_khi_loai": post, "phan_hoi_sau_xu_ly": post_text, "dung_sau_xu_ly": post_ok,
                "thoi_gian_ms": ms, "ghi_chu": f"model={model}; nhóm={case.get('group', 'chung')}",
            })
            print(f"[{rows[-1]['phan_loai']}] R{i:03d} {ms}ms {answer[:80]!r}")
    for sid, login, q, answer, correct, note in SIMULATED:
        ctx = ctx_of(login)
        text = sb.normalize_question(q)
        _messages, prompt, sheet, intents = build(conn, ctx, text)
        c = checks(answer, prompt, sheet)
        post, post_text = ("", "")
        if c["decision"] == "loai":
            post, post_text = after_reject(conn, ctx, text, intents, c["reason"])
        rows.append({
            "id": sid, "loai_dau_ra": "mo_phong", "tai_khoan": login, "cau_hoi": q, "dau_ra_mo_hinh": answer,
            "nhan_doc_lap": "dung" if correct else "sai", "ly_do_nhan": note,
            "K1_so_lieu": c["K1"], "K2_ma_mon": c["K2"], "K3_ngon_ngu_va_khong_thong_tin": c["K3"],
            "quyet_dinh": c["decision"], "phan_loai": classify(correct, c["decision"]),
            "xu_ly_sau_khi_loai": post, "phan_hoi_sau_xu_ly": post_text, "dung_sau_xu_ly": "",
            "thoi_gian_ms": "", "ghi_chu": "đầu ra mô phỏng, gán nhãn thủ công",
        })
        print(f"[{rows[-1]['phan_loai']}] {sid} {answer[:80]!r}")
    target = CSV_OUT if not only_sim else OUT / "04_k1_k3_simulated_only.csv"
    with target.open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=COLUMNS)
        w.writeheader()
        w.writerows(rows)
    summary = {}
    for kind in ("thuc_te", "mo_phong"):
        part = [r for r in rows if r["loai_dau_ra"] == kind]
        if part:
            summary[kind] = {"so_dau_ra": len(part), **dict(Counter(r["phan_loai"] for r in part)),
                             "xu_ly_sau_khi_loai": dict(Counter(r["xu_ly_sau_khi_loai"] for r in part if r["quyet_dinh"] == "loai")),
                             "dung_sau_xu_ly_quy_tac": sum(1 for r in part if r["dung_sau_xu_ly"] is True),
                             "sai_sau_xu_ly_quy_tac": sum(1 for r in part if r["dung_sau_xu_ly"] is False)}
    summary["dinh_nghia"] = {
        "K1": "grounded(): mọi con số trong câu trả lời phải có trong lời nhắc (phiếu dữ liệu, tài liệu, câu hỏi); so sánh sau khi bỏ dấu chấm/phẩy",
        "K2": "mentions_unknown_course(): mã môn dạng ABC123 phải có trong phiếu dữ liệu",
        "K3": "loại câu quá ngắn, có chữ Hán/Nhật/Hàn, hoặc báo không có thông tin, chuyển cán bộ",
        "nhan_doc_lap": "đầu ra thực tế chấm theo must/must_any/must_not của bộ tình huống, chuẩn hóa dấu thập phân và phân cách; đầu ra mô phỏng gán nhãn thủ công",
    }
    if not only_sim:
        JSON_OUT.write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
