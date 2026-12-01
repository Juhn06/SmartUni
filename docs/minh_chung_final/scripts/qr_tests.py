from __future__ import annotations

import re
import time
from datetime import datetime

from common import OUT, WEB, PASSWORD, Report, Web, body, db, mask, page_message, sha256
from fixtures import QR_SECOND_LOGIN, prepare

STAFF = "LinhLT"
STUDENT_A = "E2eMms"
STUDENT_B = QR_SECOND_LOGIN
OUTSIDER = "E2eMba"
LESSONS = {"main": 468, "expiry": 469, "rotation": 470, "extra": 471}


def ensure_session(staff: Web, lesson_id: int) -> int:
    r, _ = staff.call("GET", f"/ops/attendance/lessons/{lesson_id}")
    m = re.search(r"/ops/attendance/sessions/(\d+)", r.headers.get("Location", ""))
    if not m:
        raise SystemExit(f"Không tạo được phiên điểm danh cho buổi {lesson_id}: {r.status_code}")
    return int(m.group(1))


def reset_session(sid: int) -> None:
    with db() as conn:
        conn.execute("UPDATE attendance_sessions SET round1_open = 0, round2_open = 0 WHERE id = ?", (sid,))
        conn.execute("DELETE FROM attendance_marks WHERE attendance_session_id = ?", (sid,))
        conn.execute("DELETE FROM attendance_qr_tokens WHERE session_id = ?", (sid,))
        conn.commit()


def set_round(staff: Web, sid: int, rnd: int, open_: bool):
    return staff.call("POST", f"/api/ops/attendance/sessions/{sid}/rounds", json={"round": rnd, "open": open_})


def rotate(staff: Web, sid: int, rnd: int) -> tuple[dict, int]:
    r, ms = staff.call("POST", f"/api/ops/attendance/sessions/{sid}/qr/rotate", json={"round": rnd})
    if r.status_code != 200:
        raise SystemExit(f"Không phát hành được mã QR: {r.status_code} {body(r)}")
    return r.json(), ms


def scan(student: Web, token: str) -> tuple[int, str, str, int]:
    r, ms = student.call("GET", f"/ops/attendance/scan?t={token}")
    return r.status_code, page_message(r.text), r.headers.get("Location", ""), ms


def mark(sid: int, login: str) -> dict | None:
    with db() as conn:
        row = conn.execute(
            "SELECT am.id, am.present, am.present_after_break, am.source_r1, am.source_r2, am.marked_at_r1, am.marked_at_r2 "
            "FROM attendance_marks am JOIN class_students cs ON cs.id = am.student_id "
            "JOIN user u ON u.id = cs.portal_user_id WHERE am.attendance_session_id = ? AND u.email = ?",
            (sid, login),
        ).fetchone()
    return dict(row) if row else None


def fmt(m: dict | None) -> str:
    if not m:
        return "chưa có bản ghi"
    return f"r1={m['present']}({m['source_r1'] or '-'},{m['marked_at_r1'] or '-'}) r2={m['present_after_break']}({m['source_r2'] or '-'},{m['marked_at_r2'] or '-'})"


def plain_token_hits(tokens: list[str]) -> list[str]:
    hits = []
    with db() as conn:
        tables = [r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type = 'table'").fetchall()]
        for table in tables:
            cols = [r[1] for r in conn.execute(f'PRAGMA table_info("{table}")').fetchall()]
            for col in cols:
                for tok in tokens:
                    try:
                        n = conn.execute(f'SELECT COUNT(*) FROM "{table}" WHERE CAST("{col}" AS TEXT) LIKE ?', (f"%{tok}%",)).fetchone()[0]
                    except Exception:
                        continue
                    if n:
                        hits.append(f"{table}.{col}")
    return hits


def verdict(ok: bool) -> str:
    return "PASS" if ok else "FAIL"


def token_window(t: dict) -> str:
    return f"token={mask(t['token'])} het_han={t['expires_at']} ttl={t['ttl_sec']}s chu_ky={t['rotate_every_sec']}s"


def run_main(rep: Report, staff: Web, a: Web, b: Web, outsider: Web) -> None:
    sid = ensure_session(staff, LESSONS["main"])
    reset_session(sid)
    cond = f"Phiên {sid} (buổi {LESSONS['main']}, lớp MMS E2E 2026), cán bộ {STAFF}"

    set_round(staff, sid, 1, True)
    t1, _ = rotate(staff, sid, 1)
    issued = datetime.utcnow().isoformat() + "Z"

    anon = Web()
    before = mark(sid, STUDENT_A)
    r, ms = anon.call("GET", f"/ops/attendance/scan?t={t1['token']}")
    after = mark(sid, STUDENT_A)
    loc = r.headers.get("Location", "").replace(t1["token"], mask(t1["token"]))
    with db() as conn:
        total = conn.execute("SELECT COUNT(*) FROM attendance_marks WHERE attendance_session_id = ?", (sid,)).fetchone()[0]
    rep.add(
        id="QR06", nhom="QR động", dieu_kien=cond + "; trình duyệt chưa đăng nhập",
        dau_vao=f"GET /ops/attendance/scan?t={mask(t1['token'])}",
        mong_doi="Yêu cầu đăng nhập; chưa ghi nhận điểm danh",
        thuc_te=f"HTTP {r.status_code} -> {loc}; số bản ghi điểm danh của phiên: {total}",
        ket_qua=verdict(r.status_code in (301, 302) and "/login" in loc and total == 0),
        thoi_gian_ms=ms, ly_do="Chuyển hướng tới trang đăng nhập, không có bản ghi nào được tạo",
        minh_chung=f"phát hành {issued}; {token_window(t1)}; trước: {fmt(before)}; sau: {fmt(after)}",
    )

    before = mark(sid, STUDENT_A)
    code, msg, _, ms = scan(a, t1["token"])
    first = mark(sid, STUDENT_A)
    ok1 = code == 200 and "thành công" in msg and first and first["present"] == 1 and first["source_r1"] == "qr"

    before_b = mark(sid, STUDENT_B)
    code_b, msg_b, _, ms_b = scan(b, t1["token"])
    after_b = mark(sid, STUDENT_B)
    distinct = bool(first and after_b and first["id"] != after_b["id"])
    rep.add(
        id="QR10", nhom="QR động", dieu_kien=cond + "; hai học viên cùng lớp",
        dau_vao=f"{STUDENT_A} và {STUDENT_B} cùng quét token {mask(t1['token'])} khi còn hạn",
        mong_doi="Ghi nhận riêng cho từng học viên",
        thuc_te=f"{STUDENT_A}: '{msg}'; {STUDENT_B}: '{msg_b}'; mark_id {first and first['id']} khác {after_b and after_b['id']}",
        ket_qua=verdict(ok1 and code_b == 200 and "thành công" in msg_b and after_b and after_b["present"] == 1 and distinct),
        thoi_gian_ms=ms_b, ly_do="Mỗi học viên có một bản ghi attendance_marks riêng, cùng nguồn qr",
        minh_chung=f"A trước: {fmt(before)} sau: {fmt(first)}; B trước: {fmt(before_b)} sau: {fmt(after_b)}",
    )

    code, msg, _, ms = scan(a, t1["token"])
    again = mark(sid, STUDENT_A)
    with db() as conn:
        dup = conn.execute(
            "SELECT COUNT(*) FROM attendance_marks am JOIN class_students cs ON cs.id = am.student_id "
            "JOIN user u ON u.id = cs.portal_user_id WHERE am.attendance_session_id = ? AND u.email = ?",
            (sid, STUDENT_A),
        ).fetchone()[0]
    rep.add(
        id="QR07", nhom="QR động", dieu_kien=cond + f"; {STUDENT_A} đã điểm danh lần 1",
        dau_vao=f"{STUDENT_A} quét lại token {mask(t1['token'])}",
        mong_doi="Không ghi nhận trùng hoặc ghi đè kết quả",
        thuc_te=f"HTTP {code}: '{msg}'; số bản ghi của học viên: {dup}",
        ket_qua=verdict(code == 200 and "rồi" in msg and dup == 1 and again == first),
        thoi_gian_ms=ms, ly_do="Thông báo đã điểm danh, bản ghi và thời điểm ghi nhận giữ nguyên",
        minh_chung=f"trước: {fmt(first)}; sau: {fmt(again)}",
    )

    before = mark(sid, OUTSIDER)
    code, msg, _, ms = scan(outsider, t1["token"])
    after = mark(sid, OUTSIDER)
    rep.add(
        id="QR05", nhom="QR động", dieu_kien=cond + f"; {OUTSIDER} thuộc lớp MBA E2E 2026, không thuộc lớp của phiên",
        dau_vao=f"{OUTSIDER} quét token {mask(t1['token'])} còn hạn",
        mong_doi="Từ chối",
        thuc_te=f"HTTP {code}: '{msg}'",
        ket_qua=verdict("không có trong danh sách lớp" in msg and after is None),
        thoi_gian_ms=ms, ly_do="Kiểm tra thành viên lớp trước khi ghi nhận",
        minh_chung=f"trước: {fmt(before)}; sau: {fmt(after)}",
    )

    t1b, _ = rotate(staff, sid, 1)
    set_round(staff, sid, 1, False)
    before = mark(sid, STUDENT_A)
    code, msg, _, ms = scan(a, t1b["token"])
    after = mark(sid, STUDENT_A)
    rep.add(
        id="QR04", nhom="QR động", dieu_kien=cond + "; mã phát hành khi lượt 1 mở, sau đó cán bộ đóng lượt 1",
        dau_vao=f"{STUDENT_A} quét token {mask(t1b['token'])} (còn hạn, hết hạn lúc {t1b['expires_at']})",
        mong_doi="Từ chối",
        thuc_te=f"HTTP {code}: '{msg}'",
        ket_qua=verdict("đã đóng" in msg and after == before),
        thoi_gian_ms=ms, ly_do="Trạng thái lượt được kiểm tra tại thời điểm quét, độc lập với hạn của mã",
        minh_chung=f"{token_window(t1b)}; trước: {fmt(before)}; sau: {fmt(after)}",
    )

    set_round(staff, sid, 2, True)
    t2, _ = rotate(staff, sid, 2)
    code, msg, _, ms = scan(a, t2["token"])
    both = mark(sid, STUDENT_A)
    rep.add(
        id="QR01", nhom="QR động", dieu_kien=cond + "; mở lượt 1, quét, đóng lượt 1, mở lượt 2",
        dau_vao=f"{STUDENT_A} quét token lượt 1 {mask(t1['token'])} rồi token lượt 2 {mask(t2['token'])}",
        mong_doi="Ghi nhận riêng cả hai lượt trong cùng buổi học",
        thuc_te=f"Lượt 1: thành công; lượt 2: HTTP {code} '{msg}'; {fmt(both)}",
        ket_qua=verdict(bool(ok1) and code == 200 and "lần 2 thành công" in msg and both["present"] == 1 and both["present_after_break"] == 1
                        and both["marked_at_r1"] == first["marked_at_r1"] and both["source_r2"] == "qr"),
        thoi_gian_ms=ms, ly_do="Hai cột present/present_after_break và hai thời điểm marked_at_r1/marked_at_r2 độc lập",
        minh_chung=f"sau lượt 1: {fmt(first)}; sau lượt 2: {fmt(both)}; {token_window(t2)}",
    )

    payload = {"marks": [{"student_id": None, "round1": False}]}
    with db() as conn:
        st = conn.execute(
            "SELECT cs.id FROM class_students cs JOIN user u ON u.id = cs.portal_user_id WHERE u.email = ? AND cs.class_id = 5",
            (STUDENT_A,),
        ).fetchone()[0]
        audit_before = conn.execute("SELECT COUNT(*) FROM ops_audit_log WHERE action = 'attendance_mark_edit'").fetchone()[0] if conn.execute(
            "SELECT 1 FROM sqlite_master WHERE name = 'ops_audit_log'").fetchone() else 0
    payload["marks"][0]["student_id"] = st
    r1, ms1 = staff.call("PUT", f"/api/ops/attendance/sessions/{sid}/marks", json=payload)
    mid = mark(sid, STUDENT_A)
    r2, ms2 = staff.call("PUT", f"/api/ops/attendance/sessions/{sid}/marks", json={**payload, "reason": "Học viên rời lớp trước giờ, giảng viên xác nhận"})
    end = mark(sid, STUDENT_A)
    with db() as conn:
        logs = conn.execute(
            "SELECT created_at, actor, detail FROM ops_audit_log WHERE action = 'attendance_mark_edit' ORDER BY id DESC LIMIT 1"
        ).fetchone()
        audit_after = conn.execute("SELECT COUNT(*) FROM ops_audit_log WHERE action = 'attendance_mark_edit'").fetchone()[0]
    ok = (r1.status_code == 400 and mid == both and r2.status_code == 200 and end["present"] == 0
          and audit_after == audit_before + 1 and "reason=Học viên rời lớp" in (logs["detail"] if logs else ""))
    rep.add(
        id="QR08", nhom="QR động", dieu_kien=cond + f"; {STUDENT_A} đã có mặt lượt 1 qua QR",
        dau_vao="PUT /api/ops/attendance/sessions/{sid}/marks round1=false, lần 1 không có lý do, lần 2 có lý do".replace("{sid}", str(sid)),
        mong_doi="Không cho lưu khi thiếu lý do; lưu kết quả và nhật ký khi hợp lệ",
        thuc_te=f"Không lý do: HTTP {r1.status_code} {body(r1, 90)}; có lý do: HTTP {r2.status_code}; nhật ký {audit_before}->{audit_after}",
        ket_qua=verdict(ok), thoi_gian_ms=ms1 + ms2,
        ly_do="Sửa điểm danh đã có bắt buộc kèm lý do, ghi ops_audit_log",
        minh_chung=f"trước: {fmt(both)}; sau lần 1: {fmt(mid)}; sau lần 2: {fmt(end)}; nhật ký: {dict(logs) if logs else '-'}",
    )

    issued_tokens = [t1, t1b, t2]
    with db() as conn:
        cols = [r[1] for r in conn.execute("PRAGMA table_info(attendance_qr_tokens)").fetchall()]
        rows = conn.execute("SELECT token_hash FROM attendance_qr_tokens WHERE session_id = ?", (sid,)).fetchall()
    hashes = {r["token_hash"] for r in rows}
    hash_ok = all(sha256(t["token"]) in hashes for t in issued_tokens)
    hits = plain_token_hits([t["token"] for t in issued_tokens])
    rep.add(
        id="QR09", nhom="QR động", dieu_kien=f"Phiên {sid}; {len(issued_tokens)} token đã phát hành",
        dau_vao="Đối chiếu SHA-256(token) với token_hash; kiểm tra schema attendance_qr_tokens; dò token gốc trong mọi cột văn bản của mọi bảng",
        mong_doi="Giá trị lưu là SHA-256 của token, không phải token gốc",
        thuc_te=f"token_hash khớp SHA-256: {hash_ok}; cột của bảng: {cols}; số chỗ còn chứa token gốc trong CSDL: {len(hits)}",
        ket_qua=verdict(hash_ok and "token_plain" not in cols and not hits), thoi_gian_ms="",
        ly_do="Chỉ lưu giá trị băm" if not hits and "token_plain" not in cols else f"Còn token gốc: {hits[:3]} hoặc cột token_plain",
        minh_chung="; ".join(f"sha256({mask(t['token'])})={sha256(t['token'])[:16]}... het_han={t['expires_at']}" for t in issued_tokens),
    )


def run_expiry(rep: Report, staff: Web, a: Web) -> None:
    sid = ensure_session(staff, LESSONS["expiry"])
    reset_session(sid)
    set_round(staff, sid, 1, True)
    t, _ = rotate(staff, sid, 1)
    issued = datetime.utcnow()
    time.sleep(25.5)
    before = mark(sid, STUDENT_A)
    code, msg, _, ms = scan(a, t["token"])
    scanned = datetime.utcnow()
    after = mark(sid, STUDENT_A)
    age = (scanned - issued).total_seconds()
    rep.add(
        id="QR03", nhom="QR động", dieu_kien=f"Phiên {sid} (buổi {LESSONS['expiry']}), lượt 1 đang mở",
        dau_vao=f"{STUDENT_A} quét token {mask(t['token'])} sau {age:.1f} giây kể từ khi phát hành",
        mong_doi="Từ chối",
        thuc_te=f"HTTP {code}: '{msg}'",
        ket_qua=verdict("hết hạn" in msg and after is None and age >= 25),
        thoi_gian_ms=ms, ly_do="expires_at = thời điểm phát hành + 25 giây; quá hạn bị từ chối dù lượt còn mở",
        minh_chung=f"phát hành {issued.isoformat()}Z; quét {scanned.isoformat()}Z; {token_window(t)}; trước: {fmt(before)}; sau: {fmt(after)}",
    )
    set_round(staff, sid, 1, False)


def run_rotation(rep: Report, staff: Web, a: Web, b: Web) -> None:
    from playwright.sync_api import sync_playwright

    sid = ensure_session(staff, LESSONS["rotation"])
    reset_session(sid)
    set_round(staff, sid, 1, True)
    seen: list[dict] = []
    overlap: dict = {}
    with sync_playwright() as p:
        try:
            browser = p.chromium.launch()
        except Exception:
            browser = p.chromium.launch(channel="msedge")
        page = browser.new_page(viewport={"width": 1280, "height": 860})
        page.on("dialog", lambda d: d.dismiss())

        def on_response(resp):
            if "/qr/rotate" in resp.url and resp.status == 200:
                data = resp.json()
                if int(data.get("round") or 0) == 1:
                    seen.append({"at": datetime.utcnow(), "token": data["token"], "expires_at": data["expires_at"]})

        page.on("response", on_response)
        page.goto(f"{WEB}/login")
        page.fill("input[name=email]", STAFF)
        page.fill("input[name=password]", PASSWORD)
        page.click("button[type=submit]")
        page.wait_for_load_state("networkidle")
        page.goto(f"{WEB}/ops/attendance/sessions/{sid}")
        page.click("#btn-qr-r1")
        deadline = time.time() + 50
        while time.time() < deadline and len(seen) < 3:
            page.wait_for_timeout(250)
            if len(seen) >= 2 and "code" not in overlap:
                age = (datetime.utcnow() - seen[0]["at"]).total_seconds()
                code, msg, _, _ms = scan(a, seen[0]["token"])
                overlap = {"code": code, "msg": msg, "age": age}
        page.screenshot(path=str(OUT / "01_qr_projection_round1.png"))
        page.click("#qr-close")
        set_round(staff, sid, 2, True)
        page.reload()
        page.click("#btn-qr-r2")
        page.wait_for_timeout(2000)
        page.screenshot(path=str(OUT / "01_qr_projection_round2.png"))
        browser.close()
        set_round(staff, sid, 2, False)
    gaps = [(seen[i + 1]["at"] - seen[i]["at"]).total_seconds() for i in range(len(seen) - 1)]
    distinct = len({s["token"] for s in seen}) == len(seen)
    rep.add(
        id="QR02", nhom="QR động", dieu_kien=f"Phiên {sid}; màn hình trình chiếu mở bằng trình duyệt tự động (Playwright), cán bộ {STAFF}",
        dau_vao="Bấm 'Hiện QR lần 1' và ghi lại các lần gọi /qr/rotate trong khoảng 45 giây",
        mong_doi="Mã thay đổi theo chu kỳ 20 giây",
        thuc_te=f"{len(seen)} mã khác nhau: {distinct}; khoảng cách giữa các lần đổi mã: {', '.join(f'{g:.1f}s' for g in gaps)}",
        ket_qua=verdict(len(seen) >= 3 and distinct and all(19.0 <= g <= 21.5 for g in gaps)),
        thoi_gian_ms="", ly_do="Trang trình chiếu gọi rotate bằng setInterval 20000 ms, mỗi lần nhận token mới",
        minh_chung="; ".join(f"{s['at'].isoformat()}Z {mask(s['token'])} het_han={s['expires_at']}" for s in seen) + "; ảnh: 01_qr_projection_round1.png, 01_qr_projection_round2.png",
    )
    if overlap:
        rep.add(
            id="QR02b", nhom="QR động (bổ sung)", dieu_kien=f"Phiên {sid}; mã thứ hai đã hiện trên màn hình",
            dau_vao=f"{STUDENT_A} quét mã thứ nhất sau {overlap['age']:.1f} giây, khi mã thứ hai đã thay thế trên màn hình",
            mong_doi="Mã cũ vẫn được chấp nhận trong khoảng chồng lấn 5 giây (20 đến 25 giây)",
            thuc_te=f"HTTP {overlap['code']}: '{overlap['msg']}'",
            ket_qua=verdict("thành công" in overlap["msg"] and 20 <= overlap["age"] < 25),
            thoi_gian_ms="", ly_do="TTL 25 giây lớn hơn chu kỳ đổi mã 20 giây, tránh từ chối học viên quét đúng lúc đổi mã",
            minh_chung=f"mã thứ nhất phát hành {seen[0]['at'].isoformat()}Z, hết hạn {seen[0]['expires_at']}",
        )
    set_round(staff, sid, 1, False)


def run_extra(rep: Report, staff: Web, a: Web, b: Web) -> None:
    from concurrent.futures import ThreadPoolExecutor

    sid = ensure_session(staff, LESSONS["extra"])
    reset_session(sid)
    set_round(staff, sid, 1, True)
    first, _ = rotate(staff, sid, 1)
    page, ms = staff.call("GET", f"/ops/attendance/sessions/{sid}")
    second, ms2 = rotate(staff, sid, 1)
    rep.add(
        id="QR11", nhom="QR động (bổ sung)", dieu_kien=f"Phiên {sid}; lượt 1 mở, cán bộ tải lại trang trình chiếu",
        dau_vao="Phát mã, tải lại trang /ops/attendance/sessions/<id>, phát mã lần nữa",
        mong_doi="Trang không chứa token cũ; lần phát sau là mã mới; không có API trả lại token cũ",
        thuc_te=f"Trang HTTP {page.status_code}, chứa token cũ: {first['token'] in page.text}; mã mới khác mã cũ: {second['token'] != first['token']}",
        ket_qua=verdict(page.status_code == 200 and first["token"] not in page.text and second["token"] != first["token"]),
        thoi_gian_ms=ms + ms2, ly_do="Token chỉ trả về trong phản hồi phát mã; CSDL chỉ có băm nên không thể khôi phục",
        minh_chung=f"{mask(first['token'])} -> {mask(second['token'])}",
    )
    set_round(staff, sid, 1, False)
    set_round(staff, sid, 1, True)
    before = mark(sid, STUDENT_A)
    code, msg, _, ms = scan(a, second["token"])
    after_old = mark(sid, STUDENT_A)
    fresh, _ = rotate(staff, sid, 1)
    code2, msg2, _, ms2 = scan(a, fresh["token"])
    rep.add(
        id="QR12", nhom="QR động (bổ sung)", dieu_kien=f"Phiên {sid}; mã phát khi lượt 1 mở lần đầu, sau đó đóng rồi mở lại lượt 1 trong vòng 25 giây",
        dau_vao=f"{STUDENT_A} quét mã cũ {mask(second['token'])} (chưa quá 25 giây), sau đó quét mã mới",
        mong_doi="Mã của lần mở trước bị từ chối; mã mới được ghi nhận",
        thuc_te=f"Mã cũ: HTTP {code} '{msg}'; mã mới: HTTP {code2} '{msg2}'",
        ket_qua=verdict("hết hạn" in msg and after_old == before and "thành công" in msg2),
        thoi_gian_ms=ms + ms2, ly_do="Mở hoặc đóng lượt đặt expires_at của mọi mã còn hạn trong lượt về thời điểm hiện tại",
        minh_chung=f"trước: {fmt(before)}; sau mã cũ: {fmt(after_old)}; sau mã mới: {fmt(mark(sid, STUDENT_A))}",
    )
    set_round(staff, sid, 2, True)
    burst, _ = rotate(staff, sid, 2)
    sessions = [Web(STUDENT_B) for _ in range(6)]
    t0 = time.perf_counter()
    with ThreadPoolExecutor(max_workers=6) as pool:
        results = list(pool.map(lambda w: scan(w, burst["token"]), sessions))
    ms = int((time.perf_counter() - t0) * 1000)
    with db() as conn:
        rows = conn.execute(
            "SELECT COUNT(*) FROM attendance_marks am JOIN class_students cs ON cs.id = am.student_id "
            "JOIN user u ON u.id = cs.portal_user_id WHERE am.attendance_session_id = ? AND u.email = ?",
            (sid, STUDENT_B),
        ).fetchone()[0]
    ok_new = sum(1 for r in results if "thành công" in r[1])
    ok_old = sum(1 for r in results if "rồi" in r[1])
    rep.add(
        id="QR13", nhom="QR động (bổ sung)", dieu_kien=f"Phiên {sid}; lượt 2 mở; {STUDENT_B} gửi 6 yêu cầu quét đồng thời từ 6 phiên đăng nhập",
        dau_vao=f"6 luồng quét cùng mã {mask(burst['token'])}",
        mong_doi="Đúng 1 bản ghi; 1 phản hồi thành công, các phản hồi còn lại báo đã điểm danh",
        thuc_te=f"thành công {ok_new}, đã điểm danh {ok_old}, khác {6 - ok_new - ok_old}; số bản ghi: {rows}; trạng thái: {fmt(mark(sid, STUDENT_B))}",
        ket_qua=verdict(rows == 1 and ok_new == 1 and ok_old == 5),
        thoi_gian_ms=ms, ly_do="BEGIN IMMEDIATE tuần tự hóa lượt quét; chỉ mục UNIQUE(attendance_session_id, student_id) chặn bản ghi trùng",
        minh_chung="; ".join(r[1][:40] for r in results),
    )
    set_round(staff, sid, 1, False)
    set_round(staff, sid, 2, False)


def main() -> None:
    import sys

    prepare()
    rep = Report(sys.argv[1] if len(sys.argv) > 1 else "01_qr_tests.csv")
    staff, a, b, outsider = Web(STAFF), Web(STUDENT_A), Web(STUDENT_B), Web(OUTSIDER)
    run_main(rep, staff, a, b, outsider)
    run_expiry(rep, staff, a)
    run_rotation(rep, staff, a, b)
    run_extra(rep, staff, a, b)
    order = ["QR01", "QR02", "QR02b", "QR03", "QR04", "QR05", "QR06", "QR07", "QR08", "QR09", "QR10", "QR11", "QR12", "QR13"]
    rep.rows.sort(key=lambda r: order.index(r["id"]))
    rep.save()


if __name__ == "__main__":
    main()
