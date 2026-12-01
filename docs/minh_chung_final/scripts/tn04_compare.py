from __future__ import annotations

import csv
import json
import sys
from collections import Counter

from common import OUT
from tn05_performance import stats

LORA = OUT / "04_k1_k3_evaluation.csv"
BASE = OUT / "04_k1_k3_evaluation_base_qwen2.5-3b.csv"
TARGET = OUT / "07_existing_test_results" / "tn04_base_vs_lora.json"


def load(path):
    with path.open(encoding="utf-8-sig") as f:
        return {r["id"]: r for r in csv.DictReader(f) if r["loai_dau_ra"] == "thuc_te"}


def error_group(r) -> str:
    reason = r.get("ly_do_nhan_tu_dong") or r["ly_do_nhan"]
    if "CHUA_CO_THONG_TIN" in r["dau_ra_mo_hinh"]:
        return "bao_khong_co_thong_tin"
    if reason.startswith("có nội dung sai"):
        return "noi_dung_sai"
    if reason.startswith("thiếu"):
        return "thieu_thong_tin_bat_buoc"
    return "khac"


def summarize(rows: dict, name: str) -> dict:
    label = lambda r: r.get("nhan_tu_dong") or r["nhan_doc_lap"]
    ok = [r for r in rows.values() if label(r) == "dung"]
    bad = [r for r in rows.values() if label(r) == "sai"]
    after = sum(1 for r in rows.values() if label(r) == "dung" and r["quyet_dinh"] == "chap_nhan")
    return {
        "mo_hinh": name, "so_cau": len(rows),
        "dat_theo_nhan_tu_dong": len(ok), "khong_dat": len(bad),
        "dat_va_qua_kiem_chung": after,
        "bi_K1_K3_loai": sum(1 for r in rows.values() if r["quyet_dinh"] == "loai"),
        "nhom_loi": dict(Counter(error_group(r) for r in bad)),
        "do_tre_mo_hinh": stats([float(r["thoi_gian_ms"]) for r in rows.values() if r["thoi_gian_ms"]]),
    }


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    lora, base = load(LORA), load(BASE)
    ids = sorted(set(lora) & set(base))
    lab = lambda r: r.get("nhan_tu_dong") or r["nhan_doc_lap"]
    both = Counter((lab(base[i]), lab(lora[i])) for i in ids)
    result = {
        "phuong_phap": "Cùng 114 câu có đáp án kiểm tra (41 câu chung + 99 tình huống, lọc câu có must/must_not), cùng phiếu dữ liệu, cùng lời nhắc, "
                       "temperature 0, max_tokens 350, cùng mức lượng tử Q4_K_M, cùng máy (cắm sạc); mọi câu buộc đi qua mô hình (không qua lớp quy tắc). "
                       "Chấm bằng cùng nhãn tự động (must/must_any/must_not, chuẩn hóa dấu thập phân) cho cả hai mô hình để so sánh công bằng.",
        "bien_khong_kiem_soat": [
            "Câu hỏi đánh giá đã được loại khỏi dữ liệu huấn luyện theo độ giống < 0,6 nhưng cùng định dạng phiếu với dữ liệu huấn luyện, nên lợi thế của LoRA một phần đến từ việc quen định dạng.",
            "Nhãn tự động dựa trên chuỗi bắt buộc, có thể phạt cách diễn đạt khác; bản LoRA có thêm nhãn thủ công trong 04_k1_k3_evaluation.csv.",
            "TN01 (LoRA) chạy một phần khi dùng pin, TN04 (gốc) chạy khi cắm sạc, nên so sánh độ trễ nghiêng có lợi cho mô hình gốc.",
            "Mô hình gốc qwen2.5:3b lấy từ thư viện Ollama, không phải đúng tệp gốc đã dùng để huấn luyện.",
        ],
        "lora_unibot_hv2_q4": summarize(lora, "unibot-hv2-q4 (Qwen2.5-3B + LoRA vòng 2, Q4_K_M)"),
        "goc_qwen2_5_3b": summarize(base, "qwen2.5:3b (Q4_K_M)"),
        "doi_chieu_tung_cau": {f"goc_{a}__lora_{b}": n for (a, b), n in sorted(both.items())},
        "ket_qua_truoc_day_trong_bao_cao": {
            "nguon": "training/BAO_CAO_KET_QUA.md (không có log gốc đi kèm)",
            "bo_41_cau": {"goc": "40/41 hướng, 14/18 nội dung", "lora_v1_q4": "39/41, 14/18", "lora_v2_q8_0": "40/41, 16/18, trung vị 21,3 s", "lora_v2_q4_k_m": "40/41, 16/18, trung vị 10,4 s"},
        },
    }
    TARGET.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
