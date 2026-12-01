from __future__ import annotations

from pathlib import Path

from common import BACKEND, DB, db

QR_SECOND_LOGIN = "QrTestHv2"
QR_SECOND_NAME = "Học viên thử QR thứ hai"
LOCKED_LOGIN = "RbacLocked"
REVOKE_LOGIN = "RbacRevoke"
MAIN_CLASS_ID = 5


def guard() -> None:
    real = (BACKEND / "db" / "website.db").resolve()
    if not DB or Path(DB).resolve() == real:
        raise SystemExit("Từ chối chạy: EVIDENCE_DB phải là bản sao, không phải backend/db/website.db")


def _ensure_user(conn, login: str, name: str, dept_code: str, locked: int = 0) -> int:
    row = conn.execute("SELECT id FROM user WHERE email = ?", (login,)).fetchone()
    if row:
        uid = int(row[0])
        conn.execute("UPDATE user SET password = ?, is_locked = ?, must_change_password = 0 WHERE id = ?", ("123!", locked, uid))
    else:
        cur = conn.execute(
            "INSERT INTO user (name, email, password, is_admin, is_locked, must_change_password) VALUES (?,?,?,0,?,0)",
            (name, login, "123!", locked),
        )
        uid = int(cur.lastrowid)
    dept = conn.execute("SELECT id FROM departments WHERE code = ?", (dept_code,)).fetchone()
    if dept and not conn.execute("SELECT 1 FROM user_departments WHERE user_id = ? AND department_id = ?", (uid, dept[0])).fetchone():
        conn.execute("INSERT INTO user_departments (user_id, department_id) VALUES (?,?)", (uid, dept[0]))
    return uid


def prepare() -> dict:
    guard()
    with db() as conn:
        uid = _ensure_user(conn, QR_SECOND_LOGIN, QR_SECOND_NAME, "hoc_vien")
        row = conn.execute("SELECT id FROM class_students WHERE portal_user_id = ?", (uid,)).fetchone()
        if row:
            student_id = int(row[0])
        else:
            cur = conn.execute(
                "INSERT INTO class_students (class_id, full_name, email, student_code, lifecycle_status, portal_user_id) VALUES (?,?,?,?,?,?)",
                (MAIN_CLASS_ID, QR_SECOND_NAME, "qr.hv2@smartuni.test", "QRTEST002", "active", uid),
            )
            student_id = int(cur.lastrowid)
        locked = _ensure_user(conn, LOCKED_LOGIN, "Cán bộ thử khóa tài khoản", "mba")
        revoke = _ensure_user(conn, REVOKE_LOGIN, "Cán bộ thử thu hồi quyền", "mba")
        for user in (locked, revoke):
            if not conn.execute("SELECT 1 FROM user_program_scopes WHERE user_id = ?", (user,)).fetchone():
                conn.execute("INSERT INTO user_program_scopes (user_id, program_code) VALUES (?, ?)", (user, "MBA"))
        conn.commit()
    return {"qr_second_user": uid, "qr_second_student": student_id, "locked_user": locked, "revoke_user": revoke}


if __name__ == "__main__":
    print(prepare())
