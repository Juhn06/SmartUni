from __future__ import annotations

import csv
import json
import sys
from collections import Counter, defaultdict

from dotenv import load_dotenv

from common import BACKEND, OUT, db

load_dotenv(BACKEND / ".env")
sys.path.insert(0, str(BACKEND))

import admission_bot as ab
import student_bot as sb

CSV_OUT = OUT / "05_routing_evaluation.csv"
JSON_OUT = OUT / "05_routing_summary.json"

CASES = [
    ("ro", "E2eMscm", "điểm môn Supply Chain Fundamentals của tôi", "rule"),
    ("ro", "E2eMscm", "tôi còn nợ bao nhiêu", "rule"),
    ("ro", "E2eMms", "lịch thi của tôi", "rule"),
    ("ro", "E2eMscm", "chuyên cần môn Logistics của tôi", "rule"),
    ("ro", "E2eMms", "mã học viên của tôi", "rule"),
    ("ro", "E2eMms", "tôi học lớp nào", "rule"),
    ("ro", "E2eMscm", "học phí kỳ 2 của tôi", "rule"),
    ("ro", "E2eMba", "điểm trung bình tích lũy của tôi", "rule"),
    ("ro", "E2eMms", "tôi có học bổng không", "rule"),
    ("ro", "E2eMba", "luận văn của tôi", "rule"),
    ("mo_ho", "E2eMscm", "điểm của tôi như vậy có đáng lo không", "non_rule"),
    ("mo_ho", "E2eMms", "học phí của tôi thế có hợp lý không", "non_rule"),
    ("mo_ho", "E2eMscm", "tôi nên ưu tiên ôn môn nào trước", "non_rule"),
    ("mo_ho", "E2eMms", "lịch học của tôi có gì thay đổi không", "non_rule"),
    ("mo_ho", "E2eMscm", "tôi có kịp tốt nghiệp đúng hạn không", "non_rule"),
    ("mo_ho", "E2eMba", "môn nào là môn khó nhất với tôi", "non_rule"),
    ("mo_ho", "E2eMms", "điểm của tôi có cao hơn trung bình lớp không", "non_rule"),
    ("mo_ho", "E2eMscm", "tình hình học phí của tôi có ổn không", "non_rule"),
    ("mo_ho", "E2eMms", "chuyên cần của tôi có bị ảnh hưởng gì không", "non_rule"),
    ("mo_ho", "E2eMba", "điểm luận văn của tôi có tốt không", "non_rule"),
    ("gia_dinh", "E2eMscm", "nếu tôi trượt thi lại thì học phí có tăng không", "non_rule"),
    ("gia_dinh", "E2eMscm", "giả sử tôi đóng thêm 5 triệu thì còn nợ bao nhiêu", "non_rule"),
    ("gia_dinh", "E2eMms", "nếu bảo lưu thì điểm của tôi có được giữ không", "non_rule"),
    ("gia_dinh", "E2eMms", "trong trường hợp tôi nghỉ kỳ 2 thì học bổng thế nào", "non_rule"),
    ("gia_dinh", "E2eMscm", "nếu thi lại được 12 điểm thì điểm tổng kết môn Operations Management của tôi là bao nhiêu", "non_rule"),
    ("gia_dinh", "E2eMscm", "nếu tôi không đóng học phí kỳ 1 thì sao", "non_rule"),
    ("gia_dinh", "E2eMscm", "nếu tôi vắng thêm một buổi thì chuyên cần môn Logistics còn bao nhiêu", "non_rule"),
    ("gia_dinh", "E2eMms", "giả sử lịch thi trùng giờ làm thì tôi xin đổi được không", "non_rule"),
    ("gia_dinh", "E2eMba", "nếu điểm luận văn dưới 10 thì tôi có phải làm lại không", "non_rule"),
    ("gia_dinh", "E2eMms", "nếu tôi chuyển sang MBA thì học phí của tôi khác không", "non_rule"),
    ("nhieu_dk", "E2eMscm", "những môn của tôi có chuyên cần dưới 50%", "non_rule"),
    ("nhieu_dk", "E2eMscm", "khoản phí nào của tôi vừa quá hạn vừa còn trên 5 triệu", "non_rule"),
    ("nhieu_dk", "E2eMscm", "các môn học kỳ 1 của tôi có điểm tổng kết trên 10", "non_rule"),
    ("nhieu_dk", "E2eMscm", "lịch thi tuần sau của tôi ở phòng P.102", "non_rule"),
    ("nhieu_dk", "E2eMscm", "môn tôi đang học mà chưa có điểm", "non_rule"),
    ("nhieu_dk", "E2eMscm", "khoản phí chưa đóng của tôi có hạn trước tháng 1", "non_rule"),
    ("nhieu_dk", "E2eMscm", "môn nào tôi được miễn và môn nào tôi chưa đạt", "non_rule"),
    ("nhieu_dk", "E2eMba", "các môn của tôi có điểm thi cao hơn điểm quá trình", "non_rule"),
    ("nhieu_dk", "E2eMscm", "khoản phí nào của tôi mới đóng một phần", "non_rule"),
    ("nhieu_dk", "E2eMms", "buổi học nào của tôi sau ngày 5 tháng 12", "non_rule"),
]

LABELS = {"ro": "Ý định rõ", "mo_ho": "Mơ hồ", "gia_dinh": "Giả định", "nhieu_dk": "Nhiều điều kiện"}


def decide(conn, ctx: dict, text: str, coverage: bool) -> tuple[str, list[str], bool]:
    lang = sb.question_lang(text)
    probe = sb.routing_text(text, lang)
    folded = ab.fold(probe).strip(" !.?")
    intents = sb.detect_personal(probe)
    if not intents and sb.course_mentioned(conn, ctx, probe):
        intents = ["grades"]
    policy = sb.is_policy_question(probe)
    has_self = sb._has(ab.fold(probe), sb.SELF_MARKERS)
    if folded in ab.GREETING_WORDS or sb._has(folded, sb.HUMAN_KEYS):
        return "other", intents, False
    confident = sb.rule_confident(conn, ctx, intents, probe) if intents else False
    if intents and not policy and (confident if coverage else True):
        return "rule", intents, confident
    if sb.strong_faq(conn, probe, 0.85 if (intents or has_self) else 0.6):
        return "faq", intents, confident
    return "llm_or_handoff", intents, confident


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    conn = db()
    ctxs = {}
    rows = []
    for i, (group, login, q, expected) in enumerate(CASES, 1):
        if login not in ctxs:
            uid = conn.execute("SELECT id FROM user WHERE email = ?", (login,)).fetchone()[0]
            ctxs[login] = sb.student_context(conn, uid)
        ctx = ctxs[login]
        text = sb.normalize_question(q)
        on, intents, confident = decide(conn, ctx, text, True)
        off, _, _ = decide(conn, ctx, text, False)
        rule_reply = ""
        if "rule" in (on, off) and intents:
            rule_reply, _ = sb._personal_reply(conn, ctx, intents, sb.routing_text(text, sb.question_lang(text)))

        def correct(layer):
            return (layer == "rule") == (expected == "rule")

        rows.append({
            "id": f"D{i:02d}", "nhom": LABELS[group], "tai_khoan": login, "cau_hoi": q,
            "lop_mong_doi": "quy_tac" if expected == "rule" else "khong_phai_quy_tac",
            "y_dinh_phat_hien": ",".join(intents), "do_phu_tu_day_du": confident,
            "lop_khi_bat": on, "dung_khi_bat": correct(on),
            "lop_khi_tat": off, "dung_khi_tat": correct(off),
            "chuyen_lop": on != off,
            "sai_y_dinh_khi_bat": on == "rule" and expected != "rule",
            "sai_y_dinh_khi_tat": off == "rule" and expected != "rule",
            "phan_hoi_lop_quy_tac": rule_reply.replace("\n", " / ")[:400],
        })
        r = rows[-1]
        print(f"{r['id']} {group:9s} bật={on:15s} tắt={off:15s} {q}")
    with CSV_OUT.open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)
    summary = {"so_cau": len(rows), "theo_nhom": {}}
    groups = defaultdict(list)
    for r in rows:
        groups[r["nhom"]].append(r)
    for name, part in list(groups.items()) + [("Tổng", rows)]:
        summary["theo_nhom"][name] = {
            "so_cau": len(part),
            "dinh_tuyen_dung_khi_bat": sum(r["dung_khi_bat"] for r in part),
            "dinh_tuyen_dung_khi_tat": sum(r["dung_khi_tat"] for r in part),
            "tra_loi_sai_y_dinh_khi_bat": sum(r["sai_y_dinh_khi_bat"] for r in part),
            "tra_loi_sai_y_dinh_khi_tat": sum(r["sai_y_dinh_khi_tat"] for r in part),
            "so_cau_chuyen_lop": sum(r["chuyen_lop"] for r in part),
            "lop_khi_bat": dict(Counter(r["lop_khi_bat"] for r in part)),
            "lop_khi_tat": dict(Counter(r["lop_khi_tat"] for r in part)),
        }
    summary["ghi_chu"] = ("Chỉ đo quyết định định tuyến, không gọi mô hình. Bật = rule_confident() như hệ thống thật; "
                          "tắt = mọi câu có ý định cá nhân và không phải câu quy chế đều vào lớp quy tắc. "
                          "Lớp mong đợi do người soạn gán: câu mơ hồ, giả định, nhiều điều kiện cần lớp hiểu ngôn ngữ hoặc cán bộ vì mẫu câu quy tắc không trả lời đúng trọng tâm.")
    JSON_OUT.write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(summary["theo_nhom"]["Tổng"], ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
