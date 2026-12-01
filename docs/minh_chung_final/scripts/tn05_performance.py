from __future__ import annotations

import csv
import json
import re
import sys
from pathlib import Path

from common import OUT

LOGS = OUT / "07_existing_test_results"
TARGET = LOGS / "tn05_performance.json"
LAYER = {"personal": "quy_tac", "faq": "faq", "smart": "llm", "llm": "llm", "extractive": "trich_xuat",
         "fallback": "chuyen_can_bo", "handoff": "chuyen_can_bo", "greeting": "giao_tiep", "smalltalk": "giao_tiep"}


def stats(values: list[float]) -> dict:
    v = sorted(values)
    if not v:
        return {"so_mau": 0}
    n = len(v)
    median = v[n // 2] if n % 2 else (v[n // 2 - 1] + v[n // 2]) / 2
    p95 = v[min(n - 1, max(0, int(round(0.95 * n + 0.5)) - 1))]
    return {"so_mau": n, "trung_vi_ms": round(median, 1), "p95_ms": round(p95, 1), "min_ms": round(v[0], 1), "max_ms": round(v[-1], 1)}


def by_layer(pairs: list[tuple[str, float]]) -> dict:
    groups: dict = {}
    for layer, ms in pairs:
        groups.setdefault(layer, []).append(ms)
    return {k: stats(v) for k, v in sorted(groups.items())}


def from_unibot50() -> dict:
    data = json.loads((OUT / "03_unibot_independent_50.json").read_text(encoding="utf-8"))
    pairs = [(r["lop_xu_ly"], float(r["thoi_gian_ms"])) for r in data["chi_tiet"]]
    return {"nguon": "03_unibot_independent_50.json", "pham_vi_do": "Toàn bộ vòng HTTP: frontend 8037 -> backend 8036 -> bot, tính tại máy khách",
            "dieu_kien": "chạy pin; mô hình đã nạp sẵn (keep-alive 30 phút); bộ đệm câu trả lời trong tiến trình không trúng vì câu hỏi mới",
            "theo_lop": by_layer(pairs)}


def from_student_log() -> dict | None:
    logs = sorted(LOGS.glob("student_bot_*.log"))
    if not logs:
        return None
    pairs = []
    for line in logs[-1].read_text(encoding="utf-8").splitlines():
        m = re.search(r"bot chọn (\w+), ([\d.]+)s", line)
        if m:
            pairs.append((LAYER.get(m.group(1), m.group(1)), float(m.group(2)) * 1000))
    return {"nguon": logs[-1].name, "pham_vi_do": "Hàm route() + compose_reply() trong tiến trình, không qua HTTP",
            "dieu_kien": "cắm sạc; mô hình đã nạp sẵn; bộ đệm câu trả lời bắt đầu rỗng, câu hỏi lặp lại giữa các tài khoản có phiếu dữ liệu khác nhau nên không trúng bộ đệm",
            "theo_lop": by_layer(pairs)}


def from_tn01(path: Path) -> dict | None:
    if not path.exists():
        return None
    with path.open(encoding="utf-8-sig") as f:
        rows = [r for r in csv.DictReader(f) if r["loai_dau_ra"] == "thuc_te" and r["thoi_gian_ms"]]
    model = rows[0]["ghi_chu"].split(";")[0].replace("model=", "") if rows else ""
    return {"nguon": path.name, "pham_vi_do": "Một lần gọi chat.completions tới Ollama (chỉ thời gian mô hình sinh câu trả lời)",
            "mo_hinh": model, "theo_lop": {"llm_goi_truc_tiep": stats([float(r["thoi_gian_ms"]) for r in rows])}}


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    sources = [from_unibot50(), from_student_log()]
    for name in sorted(OUT.glob("04_k1_k3_evaluation*.csv")):
        sources.append(from_tn01(name))
    result = {"don_vi": "mili giây", "p95": "giá trị tại hạng ceil(0,95 × n)", "nguon_do": [s for s in sources if s]}
    TARGET.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
