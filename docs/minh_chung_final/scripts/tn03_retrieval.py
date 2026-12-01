from __future__ import annotations

import csv
import json
import math
import sys
from collections import defaultdict

from dotenv import load_dotenv

from common import BACKEND, OUT, db

load_dotenv(BACKEND / ".env")
sys.path.insert(0, str(BACKEND))

import admission_bot as ab

import os

CSV_OUT = OUT / os.environ.get("TN03_CSV", "06_retrieval_evaluation.csv")
JSON_OUT = OUT / os.environ.get("TN03_JSON", "06_retrieval_summary.json")
SYSTEM = os.environ.get("TN03_SYSTEM") == "1"
K = 3

PUBLIC = [
    ("Một năm trung tâm mở mấy lần nhận hồ sơ MBA?", ["c70", "f121"]),
    ("Xét tuyển gồm những công đoạn nào từ đầu đến cuối?", ["c71", "c72", "f122"]),
    ("Ai ngồi hội đồng phỏng vấn ứng viên?", ["c74", "f123", "c90"]),
    ("Cần nộp những giấy tờ gì để dự tuyển?", ["c75", "c88", "f129"]),
    ("Yêu cầu về ngoại ngữ đầu vào như thế nào?", ["c87", "f130"]),
    ("Tốt nghiệp ngành kỹ thuật có thi vào được không?", ["c86", "f132"]),
    ("Có bắt buộc phải đi làm rồi mới được học không?", ["c86", "f133"]),
    ("Khóa học kéo dài bao lâu thì xong?", ["c84", "f134"]),
    ("Lớp học vào buổi nào trong tuần?", ["c79", "c84", "f135"]),
    ("Có thể học online hoàn toàn không?", ["c84", "f136"]),
    ("Giảng viên dạy bằng tiếng gì?", ["c84", "f137"]),
    ("Học xong được cấp văn bằng gì?", ["c85", "f138"]),
    ("Bài thi viết đầu vào kiểm tra kiến thức gì?", ["c89", "f139"]),
    ("Buổi phỏng vấn kéo dài bao lâu và hỏi gì?", ["c74", "c90", "f140"]),
    ("Bao giờ thì công bố danh sách trúng tuyển?", ["c72", "c91", "f141"]),
    ("Trung tâm có hỗ trợ tài chính cho người học không?", ["c76", "c93", "f142"]),
    ("Học phí trả một lần hay chia nhiều đợt?", ["c92", "f143"]),
    ("Tôi làm marketing thì nên chọn chương trình nào?", ["c83", "f144", "c81"]),
    ("Có cơ hội đi học ở trường đối tác nước ngoài không?", ["c77", "f145"]),
    ("Chương trình về chuỗi cung ứng dành cho ai?", ["c82", "f127"]),
    ("Thạc sĩ quản trị kinh doanh liên kết với trường nào?", ["c80", "f128"]),
    ("Đăng ký tư vấn rồi thì ai liên hệ với tôi?", ["c73", "f125", "f146"]),
    ("Trung tâm có tổ chức buổi giới thiệu chương trình không?", ["c78"]),
    ("Chưa có IELTS thì có nộp hồ sơ được không?", ["c87", "f131"]),
    ("Mức học phí cụ thể là bao nhiêu?", ["c92", "f124"]),
]

STUDENT = [
    ("Muốn xem điểm thành phần từng môn thì vào mục nào?", ["c35", "f65"]),
    ("Sao môn vừa thi xong mà chưa thấy điểm?", ["c35", "f66"]),
    ("Điểm môn học được cấu thành từ những phần nào?", ["f67"]),
    ("Muốn xin chấm lại bài thi thì làm thế nào?", ["c34", "f68"]),
    ("Tôi muốn tạm dừng học một thời gian thì thủ tục ra sao?", ["c34", "f69", "c32"]),
    ("Chuyển khoản học phí xong thì nộp chứng từ ở đâu?", ["c36", "f71"]),
    ("Lịch thi kết thúc môn xem ở đâu?", ["c33", "c35", "f73"]),
    ("Tài liệu và đề cương môn học tải ở đâu?", ["c31", "c36", "f74"]),
    ("Làm sao để đặt câu hỏi cho giảng viên về bài giảng?", ["c31", "f75"]),
    ("Hệ thống có theo dõi thời gian tôi học bài không?", ["c31", "f76"]),
    ("Có công cụ nào giúp lên kế hoạch ôn tập không?", ["c31", "c32", "f77"]),
    ("Tôi chưa vào được Canvas thì làm sao?", ["c32", "f78"]),
    ("Đổi số điện thoại liên hệ ở đâu trên cổng?", ["c36", "f79"]),
    ("Phải vắng một buổi học thì báo ai?", ["c33", "f82"]),
    ("Khi nào bắt đầu làm luận văn?", ["c34", "f84"]),
    ("Cần đáp ứng gì để được xét tốt nghiệp?", ["c34", "f85"]),
    ("Học xong có được vào mạng lưới cựu học viên không?", ["c34", "f86"]),
    ("Chuyển giao diện sang tiếng Anh thế nào?", ["c32", "f87"]),
    ("Bỏ học giữa chừng thì tiền học đã đóng xử lý ra sao?", ["f90"]),
    ("Học viên MSCM gặp vấn đề học vụ thì liên hệ bộ phận nào?", ["c33", "f81"]),
]


def vector_rank(units: list[dict], question: str, cache: dict) -> list[str]:
    from rag_service import _embed_chunks

    if "vecs" not in cache:
        docs = [f"{u['title']}\n{u.get('question') or ''}\n{u['text']}" for u in units]
        cache["vecs"] = _embed_chunks(docs)
        cache["keys"] = [u["key"] for u in units]
    q = _embed_chunks([question])[0]

    def cos(a, b):
        dot = sum(x * y for x, y in zip(a, b))
        return dot / (math.sqrt(sum(x * x for x in a)) * math.sqrt(sum(y * y for y in b)) or 1)

    scored = sorted(zip(cache["keys"], (cos(q, v) for v in cache["vecs"])), key=lambda kv: kv[1], reverse=True)
    return [k for k, _ in scored[:10]]


def rrf(lexical: list[dict], vector: list[str], guard: bool) -> list[str]:
    fused: dict[str, float] = defaultdict(float)
    for rank, r in enumerate(lexical):
        fused[r["key"]] += 1.0 / (60 + rank)
    for rank, key in enumerate(vector):
        fused[key] += 1.0 / (60 + rank)
    out = [k for k, _ in sorted(fused.items(), key=lambda kv: kv[1], reverse=True)][:K]
    top = lexical[0] if lexical else None
    if guard and top and top.get("coverage", 0) >= 0.5 and top["key"] not in out:
        out = [top["key"]] + out[: K - 1]
    return out


def metrics(ranked: list[str], relevant: list[str]) -> tuple[float, float]:
    top = ranked[:K]
    recall = len(set(top) & set(relevant)) / len(relevant)
    mrr = next((1.0 / (i + 1) for i, k in enumerate(top) if k in relevant), 0.0)
    return recall, mrr


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    conn = db()
    rows = []
    purity = []
    if SYSTEM:
        print("sync_vectors:", ab.sync_vectors(os.environ["EVIDENCE_DB"]))
    for corpus, audience, cases in (("tuyen_sinh", "public", PUBLIC), ("hoc_vu", "student", STUDENT)):
        index = ab.get_index(conn, audience)
        cache: dict = {}
        known = set(index.by_key)
        for i, (q, relevant) in enumerate(cases, 1):
            missing = [k for k in relevant if k not in known]
            if missing:
                raise SystemExit(f"Nhãn không tồn tại trong kho {audience}: {missing}")
            lexical = ab._lexical_search(index, q, "", False)
            bm25 = [r["key"] for r in lexical]
            vec = vector_rank(index.units, q, cache)
            methods = {"bm25": bm25[:K], "vector": vec[:K], "rrf": rrf(lexical, vec, False), "rrf_he_thong": rrf(lexical, vec, True)}
            if SYSTEM:
                for mode in ("bm25", "hybrid"):
                    os.environ["BOT_RETRIEVAL"] = mode
                    methods[f"retrieve_{mode}"] = [h["key"] for h in ab.retrieve(conn, q, k=K, audience=audience)]
                raw_vec = ab._vector_search(q, k=10, audience=audience)
                foreign = [k for k in raw_vec if k not in known]
                purity.append({"id": f"{'T' if corpus == 'tuyen_sinh' else 'H'}{i:02d}", "collection": ab.VECTOR_COLLECTIONS[audience], "ngoai_doi_tuong": foreign})
            row = {"id": f"{'T' if corpus == 'tuyen_sinh' else 'H'}{i:02d}", "kho": corpus, "cau_hoi": q, "nhan_lien_quan": " ".join(relevant)}
            for name, ranked in methods.items():
                rec, mrr = metrics(ranked, relevant)
                row[f"{name}_top3"] = " ".join(ranked)
                row[f"{name}_recall3"] = round(rec, 3)
                row[f"{name}_mrr3"] = round(mrr, 3)
            rows.append(row)
            print(row["id"], {m: (row[f"{m}_recall3"], row[f"{m}_mrr3"]) for m in methods})
    with CSV_OUT.open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)
    summary = {}
    for corpus in ("tuyen_sinh", "hoc_vu", "tat_ca"):
        part = [r for r in rows if corpus == "tat_ca" or r["kho"] == corpus]
        summary[corpus] = {"so_cau": len(part)}
        for m in [k[: -len("_recall3")] for k in part[0] if k.endswith("_recall3")]:
            summary[corpus][m] = {
                "recall@3": round(sum(r[f"{m}_recall3"] for r in part) / len(part), 3),
                "mrr@3": round(sum(r[f"{m}_mrr3"] for r in part) / len(part), 3),
                "so_cau_co_it_nhat_1_doan_dung": sum(1 for r in part if r[f"{m}_mrr3"] > 0),
            }
    if SYSTEM:
        summary["kiem_tra_collection"] = {"so_truy_van": len(purity), "so_ket_qua_ngoai_doi_tuong": sum(len(p["ngoai_doi_tuong"]) for p in purity),
                                          "collection": sorted({p["collection"] for p in purity})}
    summary["cau_hinh"] = {
        "bm25": "admission_bot._lexical_search (BM25 k1=1.4, b=0.72, tiếng Việt không dấu, bigram, biến thể đồng nghĩa)",
        "vector": "nomic-embed-text qua Ollama, cosine, nhúng tiêu đề + câu hỏi + nội dung mỗi đơn vị",
        "rrf": "1/(60+hạng) cộng dồn từ hai danh sách, lấy 3 đầu",
        "rrf_he_thong": "RRF cộng quy tắc giữ đoạn BM25 đứng đầu khi độ phủ từ >= 0,5 (như retrieve() đang chạy)",
        "nhan": "Người soạn gán đơn vị liên quan (đoạn tài liệu và FAQ cùng nội dung) trước khi chạy",
        "kho": {"tuyen_sinh": "54 đơn vị (22 đoạn tài liệu, 27 FAQ, dữ liệu đợt tuyển sinh)", "hoc_vu": "32 đơn vị (6 đoạn, 26 FAQ)"},
    }
    JSON_OUT.write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
