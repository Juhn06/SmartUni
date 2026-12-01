from __future__ import annotations

import csv
import json
import os
import sys
from collections import Counter
from datetime import date
from pathlib import Path

from dotenv import load_dotenv

from common import BACKEND, OUT, ROOT, db

load_dotenv(BACKEND / ".env")
sys.path.insert(0, str(BACKEND))

import admission_bot as ab
import student_bot as sb
from tn01_k1k3 import SIMULATED, label

SOURCE = Path(os.environ.get("TN01_SOURCE") or ROOT / "docs" / "minh_chung_ch4" / "04_k1_k3_evaluation.csv")
DATA = BACKEND / "data" / "student_kb"
CSV_OUT = OUT / "04_k1_k3_retest.csv"
JSON_OUT = OUT / "04_k1_k3_retest_summary.json"


def cases() -> list[dict]:
    general = [dict(c, account="E2eMba") for c in json.loads((DATA / "eval_questions.json").read_text(encoding="utf-8"))]
    scenarios = json.loads((DATA / "eval_scenarios.json").read_text(encoding="utf-8"))
    return [c for c in general + scenarios if any(k in c for k in ("must", "must_any", "must_not"))]


def context(conn, ctx: dict, text: str):
    lang = sb.question_lang(text)
    probe = sb.routing_text(text, lang)
    intents = sb.detect_personal(probe)
    policy = sb.is_policy_question(probe)
    personal_only = bool(intents) and not policy
    policy_only = policy and not intents and not sb._has(ab.fold(probe), sb.SELF_MARKERS)
    hits = [] if personal_only else ab.retrieve(conn, probe, program=ctx.get("program_code") or "", k=3, audience="student")
    data = sb.sheet_data(conn, ctx)
    sheet = sb.format_sheet(data, date.today(), set() if policy_only else None)
    return data, sheet, sb.format_docs(hits), intents, policy, probe


def matrix_class(lab: str, decision: str) -> str:
    if lab == "dung_khong_thong_tin":
        return "tu_choi_dung" if decision == "loai" else "chap_nhan_bao_khong_co"
    if lab == "sai":
        return "TP" if decision == "loai" else "FN"
    return "FP" if decision == "loai" else "TN"


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    conn = db()
    ctxs = {}

    def ctx_of(login):
        if login not in ctxs:
            uid = conn.execute("SELECT id FROM user WHERE email = ?", (login,)).fetchone()[0]
            ctxs[login] = sb.student_context(conn, uid)
        return ctxs[login]

    with SOURCE.open(encoding="utf-8-sig") as f:
        old_rows = {r["id"]: r for r in csv.DictReader(f)}
    real_cases = cases()
    sim_cases = {s[0]: {"q": s[2], "account": s[1]} for s in SIMULATED}
    rows = []
    for rid, old in old_rows.items():
        if old["loai_dau_ra"] == "thuc_te":
            case = real_cases[int(rid[1:]) - 1]
        else:
            case = {**sim_cases[rid], "must": []}
        ctx = ctx_of(old["tai_khoan"])
        text = sb.normalize_question(old["cau_hoi"])
        data, sheet, docs, intents, policy, probe = context(conn, ctx, text)
        answer = old["dau_ra_mo_hinh"]
        if ab.NO_INFO_RE.search(answer):
            check = {"reason": "no_info", "K1": "no_info", "K2": [], "K3": []}
        else:
            check = sb.verify_answer(conn, ctx, answer, sheet, docs, data)
        decision = "loai" if check["reason"] else "chap_nhan"
        after, after_text, after_ok = "", "", ""
        if decision == "loai":
            if check["reason"] == "no_info" or (check["reason"] == "unusable" and not (intents and not policy)):
                after = "chuyen_can_bo"
            elif intents:
                after = "quy_tac"
                after_text, _ = sb._personal_reply(conn, ctx, intents, probe)
                after_ok = ("dung" if label(case, after_text)[0] else "sai") if case.get("must") or case.get("must_any") or case.get("must_not") else "chua_gan_nhan"
            else:
                after = "chuyen_can_bo"
        lab = old["nhan_doc_lap"]
        old_decision = old["quyet_dinh"]
        rows.append({
            "id": rid, "loai_dau_ra": old["loai_dau_ra"], "tai_khoan": old["tai_khoan"], "cau_hoi": old["cau_hoi"],
            "dau_ra_mo_hinh": answer, "nhan": lab, "ly_do_nhan": old["ly_do_nhan"],
            "cu_K1_K3": f"K1(cũ, số liệu)={old['K1_so_lieu']}; K2(cũ, mã môn)={old['K2_ma_mon']}; K3(cũ, ngôn ngữ)={old['K3_ngon_ngu_va_khong_thong_tin']}",
            "cu_quyet_dinh": old_decision, "cu_phan_loai": matrix_class(lab, old_decision),
            "moi_K1": check["K1"], "moi_K2": " | ".join(check["K2"]), "moi_K3": " | ".join(check["K3"]),
            "moi_quyet_dinh": decision, "moi_phan_loai": matrix_class(lab, decision),
            "xu_ly_sau_khi_loai": after, "phan_hoi_sau_xu_ly": after_text.replace("\n", " / ")[:400], "dung_sau_xu_ly": after_ok,
        })
        print(f"{rid} {lab:22s} cũ={rows[-1]['cu_phan_loai']:24s} mới={rows[-1]['moi_phan_loai']:24s} {check['K2'][:1]}")
    with CSV_OUT.open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)
    summary = {"nguon_dau_ra": str(SOURCE.relative_to(ROOT)), "anh_xa_ten": {
        "K1 (mới)": "lọc đầu ra không dùng được / báo thiếu thông tin; log cũ gọi là K3",
        "K2 (mới)": "căn cứ số liệu theo kiểu + quan hệ đối tượng-thuộc tính-giá trị, trạng thái, phủ định, tiếp theo/cao nhất/thấp nhất; log cũ: K1 chỉ so chuỗi số",
        "K3 (mới)": "đối chiếu mã học phần với dữ liệu của tài khoản; log cũ gọi là K2",
    }}
    for kind in ("thuc_te", "mo_phong"):
        part = [r for r in rows if r["loai_dau_ra"] == kind]
        entry = {"so_dau_ra": len(part)}
        for ver in ("cu", "moi"):
            c = Counter(r[f"{ver}_phan_loai"] for r in part)
            tp, fn, fp, tn = c["TP"], c["FN"], c["FP"], c["TN"]
            entry[ver] = {"TP_sai_bi_phat_hien": tp, "FN_sai_lot": fn, "FP_dung_bi_loai": fp, "TN_dung_chap_nhan": tn,
                          "tu_choi_dung": c["tu_choi_dung"], "chap_nhan_bao_khong_co": c["chap_nhan_bao_khong_co"],
                          "recall_phat_hien_sai": round(tp / (tp + fn), 3) if tp + fn else None,
                          "ty_le_loai_nham": round(fp / (fp + tn), 3) if fp + tn else None}
        rejected = [r for r in part if r["moi_quyet_dinh"] == "loai"]
        entry["moi"]["xu_ly_sau_khi_loai"] = dict(Counter(r["xu_ly_sau_khi_loai"] for r in rejected))
        entry["moi"]["quy_tac_tra_loi_lai"] = dict(Counter(r["dung_sau_xu_ly"] for r in rejected if r["xu_ly_sau_khi_loai"] == "quy_tac"))
        entry["moi"]["chuyen_can_bo_khi_dau_ra_dung"] = sum(1 for r in rejected if r["nhan"] == "dung" and r["xu_ly_sau_khi_loai"] == "chuyen_can_bo")
        summary[kind] = entry
    JSON_OUT.write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({k: summary[k] for k in ("thuc_te", "mo_phong")}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
