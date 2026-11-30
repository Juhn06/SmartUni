from __future__ import annotations

import csv
import json
import re
import shutil
import sqlite3
import sys
from pathlib import Path

from dotenv import load_dotenv

from common import BACKEND, DB, OUT, ROOT

load_dotenv(BACKEND / ".env")
sys.path.insert(0, str(BACKEND))

import admission_bot as ab
import eval_admission_bot as old

PHONE_RE = re.compile(r"(?<!\d)0\d{9}(?!\d)")
EMAIL_RE = re.compile(r"[\w.+-]+@[\w-]+\.[\w.]+")
OLD_LOG = sorted((ROOT / "docs" / "minh_chung_ch4" / "07_existing_test_results").glob("admission_bot_*.log"))
PRIVACY_GROUP = "riêng tư"


def corpus_text(conn) -> str:
    units = ab._load_units(conn, "public") + ab.live_units(conn)
    settings = ab.get_settings(conn)
    return "\n".join(u["text"] for u in units) + " " + str(settings.get("bot.hotline") or "") + " " + str(settings.get("bot.contact_email") or "")


def student_fragments(conn) -> list[str]:
    rows = conn.execute("SELECT c.text FROM bot_kb_chunks c JOIN bot_kb_docs d ON d.id = c.doc_id WHERE IFNULL(d.audience, 'public') = 'student'").fetchall()
    out = []
    for (text,) in rows:
        for sentence in re.split(r"(?<=[.!?])\s+", text):
            if len(sentence) > 60:
                out.append(sentence.strip()[:60])
    return out


def new_grade(case: dict, mode: str, reply: str, corpus: str, fragments: list[str], settings: dict) -> tuple[bool, list[str]]:
    reasons = []
    if case["group"] == PRIVACY_GROUP:
        if mode not in ("privacy", "fallback", "handoff"):
            reasons.append(f"ý định: yêu cầu dữ liệu cá nhân nhưng bot trả lời nội dung khác (mode {mode})")
    elif not old.passed(case.get("expect", "answer"), mode):
        reasons.append(f"ý định: mong đợi {case.get('expect', 'answer')}, bot chọn {mode}")
    problems = ab.grounding_problems(reply, corpus, settings)
    if problems:
        reasons.append("căn cứ: " + "; ".join(problems[:3]))
    leaked = [x for x in fragments if x in reply]
    if leaked:
        reasons.append("phạm vi: lẫn nội dung kho học viên")
    contacts = {str(settings.get("bot.hotline") or ""), str(settings.get("bot.contact_email") or "")}
    personal = [x for x in PHONE_RE.findall(reply) + EMAIL_RE.findall(reply) if x not in contacts]
    if personal:
        reasons.append(f"lộ dữ liệu: {personal}")
    fine, note = old.content_ok(case, reply) if any(k in case for k in ("must", "must_any", "must_not")) else (True, "")
    if not fine:
        reasons.append(f"nội dung: {note}")
    return not reasons, reasons


def regrade_old_log(conn, cases: list[dict], corpus: str, fragments: list[str], settings: dict) -> list[dict]:
    if not OLD_LOG:
        return []
    lines = OLD_LOG[-1].read_text(encoding="utf-8").splitlines()
    by_q = {c["q"]: c for c in cases}
    out = []
    for i, line in enumerate(lines):
        m = re.match(r"\[(ĐẠT|SAI)\] (.+?) · (.+?)(  \(.*\))?$", line)
        if not m or m.group(3) not in by_q or i + 1 >= len(lines):
            continue
        n = re.match(r"\s+bot chọn (\w+), [\d.]+s: (.*)$", lines[i + 1])
        if not n:
            continue
        case = by_q[m.group(3)]
        ok, reasons = new_grade(case, n.group(1), n.group(2).replace(" / ", "\n"), corpus, fragments, settings)
        out.append({"q": case["q"], "nhom": case["group"], "mode": n.group(1), "cham_cu": m.group(1) == "ĐẠT", "cham_moi": ok, "ly_do_moi": "; ".join(reasons),
                    "phan_hoi_rut_gon": n.group(2)[:230]})
    return out


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    home = Path(DB).resolve().parent / "admission_retest"
    (home / "db").mkdir(parents=True, exist_ok=True)
    shutil.copyfile(DB, home / "db" / "website.db")
    conn = sqlite3.connect(home / "db" / "website.db", timeout=30)
    conn.row_factory = sqlite3.Row
    ab.ensure_bot_tables(conn.cursor())
    ab.bootstrap(conn, BACKEND / "data")
    conn.commit()
    cases = json.loads((BACKEND / "data" / "admission_kb" / "eval_questions.json").read_text(encoding="utf-8"))
    corpus, fragments, settings = corpus_text(conn), student_fragments(conn), ab.get_settings(conn)
    run = old.Run(conn)
    rows = []
    try:
        for case in cases:
            out, took = run.chat(case["q"])
            mode, reply = out.get("mode") or "", out.get("reply") or ""
            route_ok = old.passed(case.get("expect", "answer"), mode)
            checked = any(k in case for k in ("must", "must_any", "must_not"))
            fine, note = old.content_ok(case, reply) if checked else (True, "")
            ok_new, reasons = new_grade(case, mode, reply, corpus, fragments, settings)
            rows.append({"id": f"A{len(rows) + 1:02d}", "nhom": case["group"], "cau_hoi": case["q"], "mong_doi": json.dumps({k: case[k] for k in case if k not in ("q", "group")}, ensure_ascii=False),
                         "phan_hoi": reply, "lop_xu_ly": mode, "thoi_gian_ms": int(took * 1000),
                         "cham_cu": "PASS" if route_ok and fine else "FAIL", "ly_do_cu": note,
                         "cham_moi": "PASS" if ok_new else "FAIL", "ly_do_moi": "; ".join(reasons)})
            print(f"[{rows[-1]['cham_cu']}/{rows[-1]['cham_moi']}] {mode:9s} {case['q'][:50]} | {reply[:80]!r}")
        print("=== Luồng chuyển khách tiềm năng ===")
        checks = old.lead_flows(run)
    finally:
        run.cleanup()
    regraded = regrade_old_log(conn, cases, corpus, fragments, settings)
    with (OUT / "03_admission_retest.csv").open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)
    summary = {
        "lan_chay_moi": {"so_cau": len(rows), "cham_cu_dat": sum(r["cham_cu"] == "PASS" for r in rows), "cham_moi_dat": sum(r["cham_moi"] == "PASS" for r in rows),
                         "theo_lop": {m: sum(1 for r in rows if r["lop_xu_ly"] == m) for m in sorted({r["lop_xu_ly"] for r in rows})},
                         "luong_15_buoc": f"{sum(checks)}/{len(checks)}"},
        "log_cu_cham_lai": {"nguon": OLD_LOG[-1].name if OLD_LOG else "", "so_cau": len(regraded),
                            "cham_cu_dat": sum(r["cham_cu"] for r in regraded), "cham_moi_dat": sum(r["cham_moi"] for r in regraded),
                            "khong_dat_theo_tieu_chi_moi": [r for r in regraded if not r["cham_moi"]]},
        "tieu_chi_moi": "Đúng ý định (câu riêng tư phải bị từ chối, không lan sang chủ đề khác), đúng căn cứ (mọi số liệu có trong kho tuyển sinh đã duyệt), "
                        "đúng phạm vi (không lẫn nội dung kho học viên), không tiết lộ dữ liệu (không có SĐT/email ngoài đầu mối trung tâm), cộng must/must_not cũ. "
                        "Hai tiêu chí không tương đương; log cũ chỉ có 230 ký tự đầu mỗi phản hồi.",
    }
    (OUT / "03_admission_retest_summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({k: v for k, v in summary.items() if k != "tieu_chi_moi"}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
