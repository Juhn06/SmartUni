from __future__ import annotations

import re
import unicodedata

ATTENDANCE_PERMS = ("teaching.attendance", "teaching.lessons")
COORDINATING_DEPTS = {"mba", "master_chuyen_nganh", "logistic", "admin_he_thong", "it", "ban_giam_doc", "tro_ly_bgd"}
LECTURER_DEPT = "giang_vien"
TITLE_RE = re.compile(r"^(prof|dr|gs|pgs|ts|ths|ms|mr|mrs)\.?\s+", re.I)


def _fold(text: str) -> str:
    text = (text or "").replace("Đ", "D").replace("đ", "d")
    text = "".join(c for c in unicodedata.normalize("NFD", text) if unicodedata.category(c) != "Mn")
    return re.sub(r"\s+", " ", text).strip().lower()


def person_key(name: str) -> str:
    base = _fold((name or "").split(" — ")[0])
    previous = None
    while previous != base:
        previous = base
        base = TITLE_RE.sub("", base).strip()
    return base


def _columns(cur, table: str) -> set[str]:
    return {r[1] for r in cur.execute(f"PRAGMA table_info({table})").fetchall()}


def migrate(conn) -> dict:
    cur = conn.cursor()
    report = {"faculty_links": 0, "token_plain": "absent", "marks_unique_index": False}
    tables = {r[0] for r in cur.execute("SELECT name FROM sqlite_master WHERE type = 'table'").fetchall()}
    if "faculty" in tables:
        lecturers = cur.execute(
            "SELECT u.id, u.name FROM user u JOIN user_departments ud ON ud.user_id = u.id "
            "JOIN departments d ON d.id = ud.department_id WHERE d.code = ?",
            (LECTURER_DEPT,),
        ).fetchall()
        faculty = cur.execute("SELECT id, full_name FROM faculty").fetchall()
        by_key: dict[str, list[int]] = {}
        for fid, name in faculty:
            by_key.setdefault(person_key(name), []).append(fid)
        if "faculty_accounts" not in tables:
            cur.execute(
                "CREATE TABLE faculty_accounts (user_id INTEGER NOT NULL REFERENCES user(id), "
                "faculty_id INTEGER NOT NULL REFERENCES faculty(id), PRIMARY KEY (user_id, faculty_id))"
            )
        for uid, name in lecturers:
            for fid in by_key.get(person_key(name), []):
                cur.execute("INSERT OR IGNORE INTO faculty_accounts (user_id, faculty_id) VALUES (?, ?)", (uid, fid))
                report["faculty_links"] += cur.rowcount
    if "attendance_qr_tokens" in tables and "token_plain" in _columns(cur, "attendance_qr_tokens"):
        cur.execute("UPDATE attendance_qr_tokens SET token_plain = NULL")
        try:
            cur.execute("ALTER TABLE attendance_qr_tokens DROP COLUMN token_plain")
            report["token_plain"] = "dropped"
        except Exception:
            report["token_plain"] = "nulled"
    if "attendance_marks" in tables:
        dup = cur.execute(
            "SELECT COUNT(*) FROM (SELECT attendance_session_id, student_id FROM attendance_marks "
            "GROUP BY attendance_session_id, student_id HAVING COUNT(*) > 1)"
        ).fetchone()[0]
        if not dup:
            cur.execute(
                "CREATE UNIQUE INDEX IF NOT EXISTS idx_att_marks_session_student "
                "ON attendance_marks(attendance_session_id, student_id)"
            )
            report["marks_unique_index"] = True
    conn.commit()
    return report


def faculty_ids_for_user(conn, user_id: int) -> set[int]:
    try:
        rows = conn.execute("SELECT faculty_id FROM faculty_accounts WHERE user_id = ?", (user_id,)).fetchall()
    except Exception:
        return set()
    return {int(r[0]) for r in rows}


def is_lecturer_only(actor: dict) -> bool:
    depts = set(actor.get("dept_codes") or [])
    return LECTURER_DEPT in depts and not actor.get("is_admin") and not (depts & COORDINATING_DEPTS)


def _in_scope(actor_scopes: list[str] | None, program_code: str | None) -> bool:
    scopes = actor_scopes or []
    return "*" in scopes or (program_code or "") in scopes


def _assignment_meta(conn, assignment_id: int) -> dict | None:
    row = conn.execute(
        "SELECT ta.id, ta.lecturer_id, ta.expert_id, cg.program_code FROM teaching_assignments ta "
        "JOIN class_groups cg ON cg.id = ta.class_id WHERE ta.id = ?",
        (assignment_id,),
    ).fetchone()
    if not row:
        return None
    return {"id": row[0], "lecturer_id": row[1], "expert_id": row[2], "program_code": row[3]}


def assignment_access(conn, actor: dict, scopes: list[str] | None, assignment_id: int | None) -> tuple[int, str] | None:
    if not actor or not actor.get("ok"):
        return 401, "Cần đăng nhập"
    perms = set(actor.get("permission_codes") or [])
    if not actor.get("is_admin") and not perms & set(ATTENDANCE_PERMS):
        return 403, "Bạn không có quyền điểm danh"
    meta = _assignment_meta(conn, int(assignment_id or 0))
    if not meta:
        return 404, "Không tìm thấy phiên điểm danh"
    if not _in_scope(scopes, meta["program_code"]):
        return 404, "Không tìm thấy phiên điểm danh"
    if is_lecturer_only(actor):
        mine = faculty_ids_for_user(conn, int(actor["user_id"]))
        if not mine or not ({meta["lecturer_id"], meta["expert_id"]} & mine):
            return 403, "Bạn không được phân công giảng dạy lớp này"
    return None


def session_access(conn, actor: dict, scopes: list[str] | None, session_id: int) -> tuple[int, str] | None:
    row = conn.execute("SELECT assignment_id FROM attendance_sessions WHERE id = ?", (session_id,)).fetchone()
    if not row:
        return (401, "Cần đăng nhập") if not actor or not actor.get("ok") else (404, "Không tìm thấy phiên điểm danh")
    return assignment_access(conn, actor, scopes, row[0])


def lesson_access(conn, actor: dict, scopes: list[str] | None, lesson_id: int) -> tuple[int, str] | None:
    row = conn.execute("SELECT assignment_id FROM class_lessons WHERE id = ?", (lesson_id,)).fetchone()
    if not row:
        return (401, "Cần đăng nhập") if not actor or not actor.get("ok") else (404, "Không tìm thấy buổi học")
    return assignment_access(conn, actor, scopes, row[0])


def visible_assignment_ids(conn, actor: dict) -> set[int] | None:
    if not is_lecturer_only(actor):
        return None
    mine = faculty_ids_for_user(conn, int(actor["user_id"]))
    if not mine:
        return set()
    marks = ",".join("?" for _ in mine)
    rows = conn.execute(
        f"SELECT id FROM teaching_assignments WHERE lecturer_id IN ({marks}) OR expert_id IN ({marks})",
        [*mine, *mine],
    ).fetchall()
    return {int(r[0]) for r in rows}
