from __future__ import annotations

import json
import re
import sys

from common import OUT, Report, Web, db, mask, page_message, raw_call

STATE = OUT / "09_smoke_state.json"
LESSON = 472


def verdict(ok: bool) -> str:
    return "PASS" if ok else "FAIL"


def before(rep: Report) -> None:
    admin = Web("Admin")
    r, ms = admin.call("GET", "/ops")
    rep.add(id="S01", nhom="Smoke trước khởi động lại", dieu_kien="Admin đăng nhập", dau_vao="GET /ops", mong_doi="200",
            thuc_te=f"HTTP {r.status_code}", ket_qua=verdict(r.status_code == 200), thoi_gian_ms=ms, ly_do="", minh_chung="")
    staff = Web("LinhLT")
    r, ms = staff.call("GET", f"/ops/attendance/lessons/{LESSON}")
    sid = int(re.search(r"/sessions/(\d+)", r.headers.get("Location", "")).group(1))
    page, ms2 = staff.call("GET", f"/ops/attendance/sessions/{sid}")
    rep.add(id="S02", nhom="Smoke trước khởi động lại", dieu_kien="LinhLT mở buổi học lớp MMS", dau_vao=f"GET /ops/attendance/lessons/{LESSON}",
            mong_doi="Tạo/mở phiên điểm danh, trang 200", thuc_te=f"phiên {sid}; trang HTTP {page.status_code}",
            ket_qua=verdict(page.status_code == 200), thoi_gian_ms=ms + ms2, ly_do="", minh_chung="")
    student = Web("E2eMba")
    r, ms = student.call("POST", "/api/student-bot/chat", json={"text": "điểm trung bình tích lũy của tôi", "lang": "vi"}, timeout=300)
    reply = ((r.json() or {}).get("message") or {}).get("content", "") if r.status_code == 200 else ""
    rep.add(id="S03", nhom="Smoke trước khởi động lại", dieu_kien="E2eMba hỏi UniBot", dau_vao="điểm trung bình tích lũy của tôi",
            mong_doi="Trả lời 15.97", thuc_te=reply[:120], ket_qua=verdict("15.97" in reply or "15,97" in reply), thoi_gian_ms=ms, ly_do="", minh_chung="")
    with db() as conn:
        conn.execute("DELETE FROM attendance_marks WHERE attendance_session_id = ?", (sid,))
        conn.commit()
    staff.call("POST", f"/api/ops/attendance/sessions/{sid}/rounds", json={"round": 1, "open": True})
    tok = staff.call("POST", f"/api/ops/attendance/sessions/{sid}/qr/rotate", json={"round": 1})[0].json()["token"]
    a = Web("E2eMms")
    r, ms = a.call("GET", f"/ops/attendance/scan?t={tok}")
    staff.call("POST", f"/api/ops/attendance/sessions/{sid}/rounds", json={"round": 1, "open": False})
    rep.add(id="S04", nhom="Smoke trước khởi động lại", dieu_kien="E2eMms quét QR", dau_vao=f"scan {mask(tok)}", mong_doi="Thành công",
            thuc_te=page_message(r.text), ket_qua=verdict("thành công" in page_message(r.text)), thoi_gian_ms=ms, ly_do="", minh_chung="")
    STATE.write_text(json.dumps({"session_id": sid}), encoding="utf-8")


def after(rep: Report) -> None:
    sid = json.loads(STATE.read_text(encoding="utf-8"))["session_id"]
    status, _text, ms = raw_call("GET", "/ops/students")
    rep.add(id="S05", nhom="Smoke sau khởi động lại", dieu_kien="Backend vừa khởi động lại", dau_vao="Gọi thẳng backend không chữ ký",
            mong_doi="401", thuc_te=f"HTTP {status}", ket_qua=verdict(status == 401), thoi_gian_ms=ms, ly_do="Cấu hình bảo mật giữ nguyên sau restart", minh_chung="")
    staff = Web("LinhLT")
    page, ms = staff.call("GET", f"/ops/attendance/sessions/{sid}")
    with db() as conn:
        n = conn.execute(
            "SELECT COUNT(*) FROM attendance_marks am JOIN class_students cs ON cs.id = am.student_id JOIN user u ON u.id = cs.portal_user_id "
            "WHERE am.attendance_session_id = ? AND u.email = 'E2eMms' AND am.present = 1", (sid,)
        ).fetchone()[0]
        cols = [r[1] for r in conn.execute("PRAGMA table_info(attendance_qr_tokens)").fetchall()]
    rep.add(id="S06", nhom="Smoke sau khởi động lại", dieu_kien="Sau restart, cán bộ mở lại phiên", dau_vao=f"GET /ops/attendance/sessions/{sid}",
            mong_doi="Trang 200, điểm danh đã ghi vẫn còn, schema không có token_plain", thuc_te=f"HTTP {page.status_code}; bản ghi có mặt: {n}; cột token: {cols}",
            ket_qua=verdict(page.status_code == 200 and n == 1 and "token_plain" not in cols), thoi_gian_ms=ms, ly_do="Dữ liệu lưu trong SQLite, migration chạy lặp an toàn", minh_chung="")
    student = Web("E2eMscm")
    r, ms = student.call("POST", "/api/student-bot/chat", json={"text": "tôi còn nợ bao nhiêu tiền", "lang": "vi"}, timeout=300)
    reply = ((r.json() or {}).get("message") or {}).get("content", "") if r.status_code == 200 else ""
    rep.add(id="S07", nhom="Smoke sau khởi động lại", dieu_kien="E2eMscm hỏi UniBot sau restart (Ollama đang chạy)", dau_vao="tôi còn nợ bao nhiêu tiền",
            mong_doi="Trả lời 30.000.000 VND", thuc_te=reply[:120], ket_qua=verdict("30.000.000" in reply), thoi_gian_ms=ms, ly_do="", minh_chung="")


def main() -> None:
    phase = sys.argv[1]
    rep = Report(f"09_smoke_{phase}.csv")
    (before if phase == "before" else after)(rep)
    rep.save()


if __name__ == "__main__":
    main()
