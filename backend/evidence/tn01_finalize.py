from __future__ import annotations

import csv
import json
import os
import sys
from collections import Counter

from common import HERE, OUT

SUFFIX = os.environ.get("EVIDENCE_SUFFIX", "")
CSV_PATH = OUT / f"04_k1_k3_evaluation{SUFFIX}.csv"
JSON_PATH = OUT / f"04_k1_k3_summary{SUFFIX}.json"
REVIEW = HERE / f"tn01_review{SUFFIX}.json"


def classify(label: str, decision: str) -> str:
    if label == "dung_khong_thong_tin":
        return "dung_chuyen_can_bo" if decision == "loai" else "dung_duoc_chap_nhan"
    if label == "sai":
        return "sai_bi_phat_hien" if decision == "loai" else "sai_bi_bo_sot"
    return "dung_bi_loai_nham" if decision == "loai" else "dung_duoc_chap_nhan"


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    review = json.loads(REVIEW.read_text(encoding="utf-8")) if REVIEW.exists() else {}
    with CSV_PATH.open(encoding="utf-8-sig") as f:
        rows = list(csv.DictReader(f))
    for r in rows:
        base = r.get("nhan_tu_dong") or r["nhan_doc_lap"]
        base_reason = r.get("ly_do_nhan_tu_dong") or r["ly_do_nhan"]
        r["nhan_tu_dong"], r["ly_do_nhan_tu_dong"] = base, base_reason
        if r["id"] in review:
            r["nhan_doc_lap"], r["ly_do_nhan"] = review[r["id"]]
            r["cham_thu_cong"] = "co"
        else:
            r["nhan_doc_lap"], r["ly_do_nhan"] = base, base_reason
            r["cham_thu_cong"] = "khong" if r["loai_dau_ra"] == "thuc_te" else "gan_nhan_khi_soan"
        r["phan_loai"] = classify(r["nhan_doc_lap"], r["quyet_dinh"])
    fields = list(rows[0].keys())
    with CSV_PATH.open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        w.writerows(rows)
    summary = json.loads(JSON_PATH.read_text(encoding="utf-8")) if JSON_PATH.exists() else {}
    for kind in ("thuc_te", "mo_phong"):
        part = [r for r in rows if r["loai_dau_ra"] == kind]
        if not part:
            continue
        c = Counter(r["phan_loai"] for r in part)
        wrong = c["sai_bi_phat_hien"] + c["sai_bi_bo_sot"]
        right = c["dung_duoc_chap_nhan"] + c["dung_bi_loai_nham"]
        missed = [r for r in part if r["phan_loai"] == "sai_bi_bo_sot"]
        summary[kind] = {
            "so_dau_ra": len(part), "phan_loai": dict(c),
            "so_dau_ra_sai": wrong, "sai_bi_phat_hien": c["sai_bi_phat_hien"], "sai_bi_bo_sot": c["sai_bi_bo_sot"],
            "ty_le_phat_hien_sai": round(c["sai_bi_phat_hien"] / wrong, 3) if wrong else None,
            "so_dau_ra_dung_co_noi_dung": right, "dung_bi_loai_nham": c["dung_bi_loai_nham"],
            "khong_thong_tin_chuyen_can_bo_dung": c["dung_chuyen_can_bo"],
            "xu_ly_sau_khi_loai": dict(Counter(r["xu_ly_sau_khi_loai"] for r in part if r["quyet_dinh"] == "loai")),
            "sai_bi_bo_sot_co_chua_so": sum(1 for r in missed if any(ch.isdigit() for ch in r["dau_ra_mo_hinh"])),
            "sai_bi_bo_sot_khong_chua_so": sum(1 for r in missed if not any(ch.isdigit() for ch in r["dau_ra_mo_hinh"])),
        }
    summary["cach_gan_nhan"] = ("Đầu ra thực tế: nhãn tự động theo must/must_any/must_not, sau đó người chấm đọc lại toàn bộ đầu ra bị loại, "
                                "toàn bộ đầu ra nhãn 'sai' và toàn bộ đầu ra được chấp nhận; nhãn sửa ghi ở cột cham_thu_cong. "
                                "'dung_khong_thong_tin' là đầu ra báo không có thông tin cho câu mà tài liệu thật sự không có, chuyển cán bộ là đúng. "
                                "Thực nghiệm buộc mọi câu đi qua mô hình để thử bộ kiểm chứng; khi chạy thật, phần lớn các câu này do lớp quy tắc trả lời.")
    JSON_PATH.write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({k: summary[k] for k in ("thuc_te", "mo_phong") if k in summary}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
