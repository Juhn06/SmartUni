from __future__ import annotations

import os
import sys
from datetime import date, timedelta

from dotenv import load_dotenv

from common import BACKEND, Report, api_call, body, db, user_id

load_dotenv(BACKEND / ".env")
sys.path.insert(0, str(BACKEND))

import admission_bot as ab

MARK = "kbzeta"
QUERY = f"quy định {MARK} về nộp đơn phúc khảo"
CONTENT = f"Quy định {MARK}: học viên chương trình MMS nộp đơn phúc khảo {MARK} cho bộ phận chương trình trong thời hạn thông báo."


def found(audience: str, program: str) -> bool:
    for mode in ("bm25", "hybrid"):
        os.environ["BOT_RETRIEVAL"] = mode
        if any(MARK in (h.get("text") or "") for h in ab.retrieve(db(), QUERY, program=program, k=6, audience=audience)):
            return True
    return False


def state(doc_id: int) -> str:
    with db() as conn:
        r = conn.execute("SELECT status, review_status, effective_from, effective_to, audience, program_code FROM bot_kb_docs WHERE id = ?", (doc_id,)).fetchone()
    return str(dict(r)) if r else "đã xóa"


def verdict(ok: bool) -> str:
    return "PASS" if ok else "FAIL"


def main() -> None:
    rep = Report("06_kb_lifecycle_tests.csv")
    staff, approver = user_id("LinhLT"), user_id("Admin")
    with db() as conn:
        for (doc_id,) in conn.execute("SELECT id FROM bot_kb_docs WHERE content LIKE ?", (f"%{MARK}%",)).fetchall():
            api_call("DELETE", f"/ops/student-support/docs/{doc_id}", user=approver)
    if os.environ.get("BOT_SYNC") == "1":
        ab.sync_vectors(os.environ["EVIDENCE_DB"])

    r, ms = api_call("POST", "/ops/student-support/docs", user=staff, json={"title": f"Quy định {MARK}", "content": CONTENT, "program_code": "MMS"})
    doc_id = (r.json() or {}).get("id")
    rep.add(id="KB01", nhom="Kho tri thức", dieu_kien="LinhLT (Điều phối MMS, không có quyền duyệt) tạo tài liệu kho học viên cho MMS",
            dau_vao=f"POST /ops/student-support/docs; truy xuất '{QUERY}' (học viên MMS)", mong_doi="Tài liệu ở trạng thái chờ duyệt, bot không truy xuất",
            thuc_te=f"HTTP {r.status_code}; {state(doc_id)}; bot truy xuất được: {found('student', 'MMS')}",
            ket_qua=verdict(r.status_code in (200, 201) and "pending" in state(doc_id) and not found("student", "MMS")), thoi_gian_ms=ms,
            ly_do="LIVE_DOC_SQL chỉ nạp tài liệu đã duyệt", minh_chung="")

    r, ms = api_call("POST", f"/ops/student-support/docs/{doc_id}/review", user=approver, json={"action": "approve"})
    if os.environ.get("BOT_SYNC") == "1":
        ab.sync_vectors(os.environ["EVIDENCE_DB"])
    rep.add(id="KB02", nhom="Kho tri thức", dieu_kien="Admin duyệt tài liệu", dau_vao=f"POST /ops/student-support/docs/{doc_id}/review approve; truy xuất cho học viên MMS",
            mong_doi="Bot truy xuất được ngay sau khi duyệt", thuc_te=f"HTTP {r.status_code}; {state(doc_id)}; truy xuất được: {found('student', 'MMS')}",
            ket_qua=verdict(r.status_code == 200 and found("student", "MMS")), thoi_gian_ms=ms,
            ly_do="Duyệt tăng botkb.version, chỉ mục BM25 dựng lại ở lần truy xuất kế tiếp", minh_chung="")

    rep.add(id="KB03", nhom="Kho tri thức", dieu_kien="Tài liệu MMS đã duyệt; học viên MBA hỏi cùng câu", dau_vao="retrieve(audience=student, program=MBA)",
            mong_doi="Không truy xuất tài liệu của chương trình khác", thuc_te=f"truy xuất được: {found('student', 'MBA')}",
            ket_qua=verdict(not found("student", "MBA")), thoi_gian_ms="", ly_do="Lọc cứng theo chương trình với đối tượng học viên", minh_chung="")

    rep.add(id="KB04", nhom="Kho tri thức", dieu_kien="Tài liệu kho học viên đã duyệt; khách công khai hỏi UniBot tuyển sinh", dau_vao="retrieve(audience=public)",
            mong_doi="Không truy xuất tài liệu của đối tượng khác", thuc_te=f"truy xuất được: {found('public', '')}",
            ket_qua=verdict(not found("public", "")), thoi_gian_ms="", ly_do="Chỉ mục và collection tách theo audience", minh_chung="")

    r, ms = api_call("PUT", f"/ops/student-support/docs/{doc_id}", user=staff, json={"content": CONTENT + " Bổ sung: nộp kèm bảng điểm."})
    edited_found = found("student", "MMS")
    rep.add(id="KB05", nhom="Kho tri thức", dieu_kien="LinhLT sửa nội dung tài liệu đã duyệt", dau_vao=f"PUT /ops/student-support/docs/{doc_id}",
            mong_doi="Tài liệu quay về chờ duyệt, bot ngừng truy xuất", thuc_te=f"HTTP {r.status_code}; {state(doc_id)}; truy xuất được: {edited_found}",
            ket_qua=verdict(r.status_code == 200 and "pending" in state(doc_id) and not edited_found), thoi_gian_ms=ms,
            ly_do="Sửa nội dung đặt lại review_status = pending", minh_chung="")
    api_call("POST", f"/ops/student-support/docs/{doc_id}/review", user=approver, json={"action": "approve"})

    yesterday = (date.today() - timedelta(days=1)).isoformat()
    r, ms = api_call("PUT", f"/ops/student-support/docs/{doc_id}", user=approver, json={"effective_from": (date.today() - timedelta(days=10)).isoformat(), "effective_to": yesterday})
    rep.add(id="KB06", nhom="Kho tri thức", dieu_kien="Tài liệu hết hiệu lực từ hôm qua (người có quyền duyệt đặt ngày)", dau_vao=f"effective_to = {yesterday}",
            mong_doi="Bot không truy xuất", thuc_te=f"HTTP {r.status_code}; {state(doc_id)}; truy xuất được: {found('student', 'MMS')}",
            ket_qua=verdict(r.status_code == 200 and not found("student", "MMS")), thoi_gian_ms=ms, ly_do="LIVE_DOC_SQL lọc ngày hiệu lực", minh_chung="")

    api_call("PUT", f"/ops/student-support/docs/{doc_id}", user=approver, json={"effective_from": "", "effective_to": ""})
    back = found("student", "MMS")
    r, ms = api_call("PUT", f"/ops/student-support/docs/{doc_id}", user=approver, json={"status": "inactive"})
    rep.add(id="KB07", nhom="Kho tri thức", dieu_kien="Tài liệu được bỏ ngày hết hạn (truy xuất lại được), sau đó bị thu hồi", dau_vao="status = inactive",
            mong_doi="Bot không truy xuất sau khi thu hồi", thuc_te=f"trước khi thu hồi truy xuất được: {back}; HTTP {r.status_code}; {state(doc_id)}; sau khi thu hồi: {found('student', 'MMS')}",
            ket_qua=verdict(back and r.status_code == 200 and not found("student", "MMS")), thoi_gian_ms=ms, ly_do="Tài liệu inactive bị loại khỏi chỉ mục", minh_chung="")

    r, ms = api_call("POST", f"/ops/student-support/docs/{doc_id}/review", user=staff, json={"action": "approve"})
    rep.add(id="KB08", nhom="Kho tri thức", dieu_kien="LinhLT tự duyệt tài liệu", dau_vao=f"POST /ops/student-support/docs/{doc_id}/review",
            mong_doi="Từ chối", thuc_te=f"HTTP {r.status_code} {body(r, 80)}", ket_qua=verdict(r.status_code == 403), thoi_gian_ms=ms,
            ly_do="Chỉ Ban giám đốc, Trợ lý BGĐ, Admin được duyệt", minh_chung="")
    api_call("DELETE", f"/ops/student-support/docs/{doc_id}", user=approver)
    rep.save()


if __name__ == "__main__":
    main()
