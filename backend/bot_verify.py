from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass, field
from datetime import date

FOREIGN_SCRIPT_RE = re.compile(r"[぀-ヿ㐀-鿿가-힯]")
NO_INFO_MARK_RE = re.compile(r"\[?\s*CHUA_CO_THONG_TIN\s*\]?", re.IGNORECASE)
COURSE_CODE_RE = re.compile(r"\b([A-Z]{2,6}\d{2,4})\b")
DATE_RE = re.compile(r"(?<![\d/])(\d{1,2})/(\d{1,2})(?:/(\d{4}|\d{2}))?(?![\d/])")
ISO_DATE_RE = re.compile(r"(?<!\d)(\d{4})-(\d{2})-(\d{2})(?!\d)")
TIME_RE = re.compile(r"(?<!\d)(\d{1,2})[:h](\d{2})(?!\d)")
IDENT_RE = re.compile(r"\b(?=[\w.\-]*[A-Za-z])(?=[\w.\-]*\d)[\w]+(?:[.\-][\w]+)+\b|\b(?=\w*[A-Za-z])(?=\w*\d)\w+\b")
NUMBER_RE = re.compile(r"(?<![\w.,])(\d{1,3}(?:([.,])\d{3})(?:\2\d{3})*|\d+(?:[.,]\d+)?)(?![\w]|[.,]\d)")
MONEY_UNIT_RE = re.compile(r"^\s*(triệu|trieu|tr\b|million|nghìn|ngàn|nghin|ngan|k\b|tỷ|ty\b|billion|vnd|vnđ|đồng|dong|usd|\$|đ\b)", re.IGNORECASE)
FRACTION_NOUN_RE = re.compile(r"^\s*(môn|mon|giai đoạn|giai doan|buổi|buoi|khoản|khoan|mục|muc|câu|cau|courses?|stages?|sessions?)\b", re.IGNORECASE)
PERCENT_RE = re.compile(r"^\s*%")
MULTIPLIERS = {"triệu": 1e6, "trieu": 1e6, "tr": 1e6, "million": 1e6, "nghìn": 1e3, "ngàn": 1e3, "nghin": 1e3, "ngan": 1e3,
               "k": 1e3, "tỷ": 1e9, "ty": 1e9, "billion": 1e9}
NO_INFO_PHRASES = (
    "khong cung cap thong tin", "khong co thong tin", "chua co thong tin", "khong tim thay thong tin",
    "no information", "not have any information", "don t have information", "do not have information",
    "information is not available", "not provided in",
)


def fold(text: str) -> str:
    text = (text or "").replace("đ", "d").replace("Đ", "D")
    text = "".join(c for c in unicodedata.normalize("NFD", text) if unicodedata.category(c) != "Mn")
    return re.sub(r"\s+", " ", text.lower())


def _has(folded: str, phrases) -> bool:
    return any(re.search(rf"(?<![a-z0-9]){re.escape(p)}(?![a-z0-9])", folded) for p in phrases)


@dataclass(frozen=True)
class Quantity:
    kind: str
    value: object
    raw: str
    start: int


def _parse_number(raw: str) -> float:
    if re.fullmatch(r"\d{1,3}(?:([.,])\d{3})(?:\1\d{3})*", raw):
        return float(re.sub(r"[.,]", "", raw))
    return float(raw.replace(",", "."))


def _year(y: str | None) -> int | None:
    if not y:
        return None
    n = int(y)
    return n + 2000 if n < 100 else n


def extract(text: str) -> list[Quantity]:
    text = text or ""
    found: list[Quantity] = []
    masked = list(text)

    def blank(start: int, end: int) -> None:
        for i in range(start, end):
            masked[i] = " "

    for m in ISO_DATE_RE.finditer(text):
        found.append(Quantity("date", (int(m.group(3)), int(m.group(2)), int(m.group(1))), m.group(0), m.start()))
        blank(m.start(), m.end())
    for m in DATE_RE.finditer("".join(masked)):
        d, mo = int(m.group(1)), int(m.group(2))
        if not m.group(3) and FRACTION_NOUN_RE.match(text[m.end():m.end() + 14]):
            found.append(Quantity("number", float(d), m.group(1), m.start()))
            found.append(Quantity("number", float(mo), m.group(2), m.start() + len(m.group(1)) + 1))
            blank(m.start(), m.end())
            continue
        if 1 <= d <= 31 and 1 <= mo <= 12:
            found.append(Quantity("date", (d, mo, _year(m.group(3))), m.group(0), m.start()))
            blank(m.start(), m.end())
    for m in TIME_RE.finditer("".join(masked)):
        found.append(Quantity("time", (int(m.group(1)), int(m.group(2))), m.group(0), m.start()))
        blank(m.start(), m.end())
    current = "".join(masked)
    for m in COURSE_CODE_RE.finditer(current):
        blank(m.start(), m.end())
    current = "".join(masked)
    for m in IDENT_RE.finditer(current):
        if not re.fullmatch(r"[\d.,]+", m.group(0)):
            blank(m.start(), m.end())
    current = "".join(masked)
    for m in NUMBER_RE.finditer(current):
        raw = m.group(1)
        value = _parse_number(raw)
        after = current[m.end():m.end() + 12]
        before = current[max(0, m.start() - 1):m.start()]
        unit = MONEY_UNIT_RE.match(after)
        if PERCENT_RE.match(after):
            found.append(Quantity("percent", round(value, 2), raw + "%", m.start()))
        elif unit or before == "$":
            word = (unit.group(1).lower() if unit else "$")
            found.append(Quantity("money", round(value * MULTIPLIERS.get(word, 1.0)), raw, m.start()))
        else:
            found.append(Quantity("number", round(value, 2), raw, m.start()))
    return sorted(found, key=lambda q: q.start)


@dataclass
class Evidence:
    dates: set = field(default_factory=set)
    day_months: set = field(default_factory=set)
    times: set = field(default_factory=set)
    money: set = field(default_factory=set)
    percents: set = field(default_factory=set)
    numbers: set = field(default_factory=set)

    def add_text(self, text: str) -> "Evidence":
        for q in extract(text):
            self.add(q)
        return self

    def add(self, q: Quantity) -> None:
        if q.kind == "date":
            d, m, y = q.value
            self.day_months.add((d, m))
            if y:
                self.dates.add((d, m, y))
        elif q.kind == "time":
            self.times.add(q.value)
        elif q.kind == "money":
            self.money.add(q.value)
            self.numbers.add(float(q.value))
        elif q.kind == "percent":
            self.percents.add(q.value)
        else:
            self.numbers.add(float(q.value))
            if q.value >= 1000:
                self.money.add(round(q.value))

    def supports(self, q: Quantity) -> bool:
        if q.kind == "date":
            d, m, y = q.value
            return (d, m, y) in self.dates if y else (d, m) in self.day_months
        if q.kind == "time":
            return q.value in self.times
        if q.kind == "money":
            return q.value in self.money
        if q.kind == "percent":
            return q.value in self.percents
        return float(q.value) in self.numbers


def check_numbers(answer: str, evidence: Evidence) -> list[str]:
    return [f"'{q.raw}' ({q.kind}) không có trong dữ liệu nguồn" for q in extract(answer) if not evidence.supports(q)]


def usability(answer: str, words: int) -> str:
    if NO_INFO_MARK_RE.search(answer or "") or _has(fold(answer), NO_INFO_PHRASES):
        return "no_info"
    if FOREIGN_SCRIPT_RE.search(answer or ""):
        return "foreign_script"
    if words < 3:
        return "too_short"
    return "ok"


ATTRS = (
    ("final", ("diem tong ket", "tong ket", "final grade", "final score", "overall")),
    ("exam", ("diem thi", "exam score", "exam grade", "thi cuoi ky")),
    ("study", ("diem qua trinh", "qua trinh", "coursework", "process score")),
    ("attendance", ("chuyen can", "di hoc", "attendance", "ty le di hoc")),
)
FEE_ATTRS = (
    ("remaining", ("con no", "con lai", "con thieu", "con ", "remaining", "still owe", "owe", "outstanding")),
    ("paid", ("da dong", "da nop", "paid")),
    ("original", ("hoc phi goc", "goc", "original")),
    ("discount", ("duoc giam", "giam", "reduced", "reduction", "discount")),
    ("due", ("phai dong", "can dong", "due")),
)
STATUS_WORDS = (
    ("exempt", ("mien", "cong nhan", "exempt", "recognized")),
    ("failed", ("chua dat", "khong dat", "truot", "rot", "failed", "not passed")),
    ("current", ("dang hoc", "currently studying", "in progress")),
    ("ungraded", ("chua cong bo", "chua duoc cong bo", "chua co diem", "chua duoc cham", "not published", "no grade yet", "not been published")),
    ("passed", ("da qua", "da dat", "passed", "da hoc xong", "hoan thanh", "completed")),
)
STATUS_OK = {
    "exempt": {"exempt"},
    "failed": {"failed"},
    "current": {"current"},
    "ungraded": {"current", "upcoming"},
    "passed": {"done"},
}
LESSON_WORDS = ("buoi hoc", "bai hoc", "session", "class", "len lop")
EXAM_WORDS = ("thi", "exam", "final", "retake")
NEXT_WORDS = ("tiep theo", "sap toi", "ke tiep", "gan nhat", "next", "upcoming")
MAX_WORDS = ("cao nhat", "highest", "lon nhat")
MIN_WORDS = ("thap nhat", "lowest", "it nhat", "nho nhat")
SPLIT_RE = re.compile(r"(?<!\d)[.;!?](?!\d)|\n|(?<=\))\s*,")


def _progress_kind(course: dict) -> str:
    p = (course.get("progress") or "").lower()
    label = fold(course.get("progress_label") or "")
    if "mien" in label or "cong nhan" in label or p in ("exempt", "waived"):
        return "exempt"
    if p == "failed" or "chua dat" in label:
        return "failed"
    if p in ("studying", "current"):
        return "current"
    if p in ("not_started", "scheduled", "upcoming"):
        return "upcoming"
    if p in ("completed", "done", "recognized"):
        return "done"
    return p or "unknown"


def _num(v) -> float | None:
    if v in (None, ""):
        return None
    try:
        return round(float(str(v).replace("%", "").replace(",", ".")), 2)
    except ValueError:
        return None


@dataclass
class Facts:
    courses: list = field(default_factory=list)
    fees: list = field(default_factory=list)
    events: list = field(default_factory=list)
    gpa: float | None = None
    admission: dict = field(default_factory=dict)
    today: date = field(default_factory=date.today)


def build_facts(data: dict, today: date | None = None) -> Facts:
    facts = Facts(today=today or date.today())
    for c in data.get("courses") or []:
        code = (c.get("course_code") or "").strip()
        name = (c.get("course_name") or "").strip()
        facts.courses.append({
            "code": code, "name": name, "keys": [k for k in (fold(code), fold(name)) if k],
            "final": _num(c.get("final_score")), "exam": _num(c.get("exam_score")), "study": _num(c.get("study_score")),
            "attendance": _num(c.get("attendance")), "semester": c.get("semester"), "status": _progress_kind(c),
        })
    for r in data.get("fees") or []:
        title = fold(r.get("title") or "")
        keys = []
        m = re.search(r"ky (\d)", title)
        if m:
            keys += [f"ky {m.group(1)}", f"semester {m.group(1)}", f"term {m.group(1)}"] + (["first semester"] if m.group(1) == "1" else ["second semester"] if m.group(1) == "2" else [])
        if "ghi danh" in title or "inscription" in title:
            keys += ["ghi danh", "inscription", "enrollment fee", "registration fee"]
        reduced = -float(r.get("amount_adjust") or 0) if float(r.get("amount_adjust") or 0) < 0 else 0.0
        original = float(r.get("amount_due") or 0)
        facts.fees.append({
            "keys": keys, "original": original, "discount": reduced,
            "due": float(r.get("actual_due") if r.get("actual_due") is not None else original),
            "paid": float(r.get("amount_paid") or 0), "remaining": float(r.get("remaining") or 0),
            "discount_pct": round(100 * reduced / original) if original and reduced else 0,
            "due_date": str(r.get("due_date") or "")[:10], "overdue": int(r.get("days_overdue") or 0) > 0 and float(r.get("remaining") or 0) > 0,
        })
    for i in data.get("schedule") or []:
        when = str(i.get("starts_at") or "")[:10]
        if not when:
            continue
        y, m, d = (int(x) for x in when.split("-"))
        title = i.get("title") or ""
        kind = i.get("kind") or ("lesson" if fold(title).startswith("buoi hoc") else "exam")
        codes = set(COURSE_CODE_RE.findall(title))
        facts.events.append({"date": (d, m, y), "iso": when, "kind": "exam" if kind == "exam" else kind, "codes": codes,
                             "retake": "retake" in fold(title), "title": title})
    facts.gpa = _num(data.get("gpa"))
    facts.admission = data.get("admission") or {}
    return facts


def _mentioned_courses(folded_clause: str, raw_clause: str, facts: Facts) -> list[dict]:
    codes = set(COURSE_CODE_RE.findall(raw_clause))
    out = []
    for c in facts.courses:
        if c["code"] and c["code"] in codes:
            out.append(c)
        elif c["name"] and fold(c["name"]) in folded_clause:
            out.append(c)
    return out


def _mentioned_fees(folded_clause: str, facts: Facts) -> list[dict]:
    return [f for f in facts.fees if any(_has(folded_clause, [k]) for k in f["keys"])]


def _attr_before(folded_clause: str, pos: int, table) -> str | None:
    window = folded_clause[max(0, pos - 90):pos]
    best, where = None, -1
    for name, keys in table:
        for k in keys:
            i = window.rfind(k)
            if i > where:
                best, where = name, i
    return best


def _fold_positions(raw: str) -> tuple[str, list[int]]:
    folded_chars, index = [], []
    for i, ch in enumerate(raw):
        f = fold(ch)
        for c in f:
            folded_chars.append(c)
            index.append(i)
    return "".join(folded_chars), index


def _upcoming(facts: Facts, kind: str) -> list[dict]:
    iso = facts.today.isoformat()
    return sorted([e for e in facts.events if e["kind"] == kind and e["iso"] >= iso], key=lambda e: e["iso"])


def check_relations(answer: str, facts: Facts) -> list[str]:
    problems: list[str] = []
    whole = fold(answer)
    for raw in [c for c in SPLIT_RE.split(answer or "") if c and c.strip()]:
        clause, pos_map = _fold_positions(raw)
        courses = _mentioned_courses(clause, raw, facts)
        fees = _mentioned_fees(clause, facts)
        quantities = extract(raw)
        if len(courses) == 1:
            c = courses[0]
            for q in quantities:
                fpos = next((j for j, i in enumerate(pos_map) if i >= q.start), len(clause))
                if re.search(r"(ky|semester|term|lan|buoi|session)\s*$", clause[max(0, fpos - 12):fpos]):
                    continue
                attr = _attr_before(clause, fpos, ATTRS)
                if q.kind == "percent":
                    if c["attendance"] is not None and q.value != c["attendance"]:
                        problems.append(f"{c['code']}: chuyên cần {q.raw} khác dữ liệu {c['attendance']}%")
                elif q.kind == "number" and attr in ("final", "exam", "study") and q.value <= 20:
                    if c[attr] is None or float(q.value) != c[attr]:
                        problems.append(f"{c['code']}: {attr} {q.raw} khác dữ liệu {c[attr]}")
                elif q.kind == "date":
                    d, m, y = q.value
                    own = [e for e in facts.events if c["code"] in e["codes"]]
                    if own and not any(e["date"][:2] == (d, m) and (y is None or e["date"][2] == y) for e in own):
                        problems.append(f"{c['code']}: ngày {q.raw} không thuộc lịch của môn này")
            for status, keys in STATUS_WORDS:
                if _has(clause, keys):
                    if status == "passed" and _has(clause, ("chua dat", "khong dat", "chua hoc xong", "chua qua")):
                        continue
                    if status == "ungraded" and c["status"] == "failed":
                        problems.append(f"{c['code']}: nói chưa có điểm nhưng môn đã có điểm (chưa đạt)")
                    elif c["status"] not in STATUS_OK[status] and not (status == "passed" and c["status"] == "exempt"):
                        problems.append(f"{c['code']}: trạng thái '{status}' mâu thuẫn dữ liệu '{c['status']}'")
                    break
            if _has(clause, ("chua co du lieu chuyen can", "khong co du lieu chuyen can", "no attendance")) and c["attendance"] is not None:
                problems.append(f"{c['code']}: nói không có chuyên cần nhưng dữ liệu là {c['attendance']}%")
            if _has(clause, ("chua co lich thi", "khong co lich thi", "no exam", "not scheduled")) and any(
                c["code"] in e["codes"] and e["kind"] == "exam" and e["iso"] >= facts.today.isoformat() for e in facts.events
            ):
                problems.append(f"{c['code']}: nói chưa có lịch thi nhưng có lịch thi sắp tới")
        if len(fees) == 1 and not courses:
            f = fees[0]
            first_key = min((m.start() for k in f["keys"] for m in re.finditer(re.escape(k), clause)), default=0)
            for q in quantities:
                fpos = next((j for j, i in enumerate(pos_map) if i >= q.start), len(clause))
                if fpos < first_key:
                    continue
                attr = _attr_before(clause[first_key:], fpos - first_key, FEE_ATTRS)
                if q.kind in ("money", "number") and float(q.value) >= 1000 and attr:
                    if round(float(q.value)) != round(f[attr]):
                        problems.append(f"khoản {f['keys'][0]}: {attr} {q.raw} khác dữ liệu {int(f[attr])}")
                elif q.kind == "percent" and _has(clause, ("giam", "reduced", "discount", "hoc bong")):
                    if q.value != f["discount_pct"]:
                        problems.append(f"khoản {f['keys'][0]}: giảm {q.raw} khác dữ liệu {f['discount_pct']}%")
        written = _num(facts.admission.get("written_score"))
        if written is not None and _has(clause, ("thi viet", "written")) and not _has(clause, ("phong van", "interview", "xet tuyen", "average")):
            for q in quantities:
                if q.kind == "number" and q.value <= 20 and float(q.value) != written:
                    problems.append(f"điểm thi viết {q.raw} khác dữ liệu {written}")
        if _has(clause, ("trung binh tich luy", "gpa", "diem trung binh hien tai")) and facts.gpa is not None and not courses:
            for q in quantities:
                fpos = next((j for j, i in enumerate(pos_map) if i >= q.start), len(clause))
                if re.search(r"(thang|scale|tren|out of)\s*$", clause[max(0, fpos - 10):fpos]):
                    continue
                if q.kind == "number" and q.value <= 20 and float(q.value) != facts.gpa:
                    problems.append(f"điểm trung bình tích lũy {q.raw} khác dữ liệu {facts.gpa}")
        problems += _existence_claims(clause, facts)
        problems += _ordinal_claims(clause, raw, quantities, courses, facts)
    if _has(whole, ("khong co bang dai hoc", "do not have a degree")) and facts.admission.get("degree_major"):
        problems.append("nói không có bằng đại học nhưng hồ sơ có")
    return sorted(set(problems))


def _existence_claims(clause: str, facts: Facts) -> list[str]:
    out = []
    has_failed = any(c["status"] == "failed" for c in facts.courses)
    has_exempt = any(c["status"] == "exempt" for c in facts.courses)
    unpaid = any(f["remaining"] > 0 for f in facts.fees)
    overdue = any(f["overdue"] for f in facts.fees)
    upcoming_exam = bool(_upcoming(facts, "exam"))
    if has_failed and _has(clause, ("khong co mon nao bi truot", "khong co mon nao truot", "khong co mon nao chua dat",
                                    "khong bi truot mon nao", "no failed course", "have not failed", "did not fail", "didn t fail")):
        out.append("nói không trượt môn nào nhưng có môn chưa đạt")
    if has_failed and re.search(r"(^| )no(,|\s)", clause) and _has(clause, ("failed", "fail")):
        out.append("nói không trượt môn nào nhưng có môn chưa đạt")
    if has_exempt and _has(clause, ("khong co mon nao duoc mien", "khong duoc mien mon nao", "no exempted course", "not exempted from any")):
        out.append("nói không có môn miễn nhưng có môn được miễn")
    if unpaid and _has(clause, ("khong co khoan phi nao phai dong", "da dong du tat ca", "khong con khoan nao", "khong con no", "no outstanding", "fully paid")):
        out.append("nói đã đóng đủ nhưng còn khoản chưa đóng")
    if overdue and _has(clause, ("khong co khoan phi nao qua han", "khong co khoan nao qua han", "no overdue")):
        out.append("nói không có khoản quá hạn nhưng có khoản quá hạn")
    if facts.fees and any(f["discount_pct"] == 0 for f in facts.fees) and _has(clause, ("giam", "reduced", "discount")) and _has(
        clause, ("cac khoan", "tat ca cac khoan", "moi khoan", "all fees", "all charges")
    ) and "%" in clause:
        out.append("mức giảm áp dụng cho từng khoản học phí, không phải cho mọi khoản phí")
    if upcoming_exam and _has(clause, ("chua co lich thi nao", "khong co lich thi nao", "no upcoming exam")):
        out.append("nói không có lịch thi nhưng có lịch thi sắp tới")
    return out


def _ordinal_claims(clause: str, raw: str, quantities: list[Quantity], courses: list[dict], facts: Facts) -> list[str]:
    out = []
    dates = [q for q in quantities if q.kind == "date"]
    if dates and _has(clause, NEXT_WORDS):
        if _has(clause, LESSON_WORDS) and not _has(clause, EXAM_WORDS):
            want = _upcoming(facts, "lesson")
            if want and dates[0].value[:2] != want[0]["date"][:2]:
                out.append(f"buổi học tiếp theo là {want[0]['iso']}, không phải {dates[0].raw}")
        elif _has(clause, EXAM_WORDS) and (not courses or _has(clause, ("tiep theo cua ban", "sap toi cua ban", "your next", "next exam", "bai thi tiep theo", "lich thi sap toi"))):
            want = _upcoming(facts, "exam")
            if want and dates[0].value[:2] != want[0]["date"][:2]:
                out.append(f"lịch thi gần nhất là {want[0]['iso']}, không phải {dates[0].raw}")
        elif _has(clause, LESSON_WORDS) and _has(clause, EXAM_WORDS):
            lesson = _upcoming(facts, "lesson")
            if lesson and _has(clause, ("buoi hoc tiep theo", "bai hoc tiep theo", "next class")) and dates[0].value[:2] != lesson[0]["date"][:2]:
                out.append(f"buổi học tiếp theo là {lesson[0]['iso']}, không phải {dates[0].raw}")
    if _has(clause, ("khoan tiep theo", "khoan can dong tiep theo", "next payment", "next fee")):
        unpaid = sorted([f for f in facts.fees if f["remaining"] > 0], key=lambda f: f["due_date"] or "9999")
        named = _mentioned_fees(clause, facts)
        if unpaid and named and named[0] is not unpaid[0]:
            out.append(f"khoản cần đóng tiếp theo là {unpaid[0]['keys'][0]}")
    for words, pick in ((MAX_WORDS, max), (MIN_WORDS, min)):
        if not _has(clause, words):
            continue
        claimed_kinds = {q.kind for q in quantities if q.kind in ("number", "percent")}
        attr = "attendance" if _has(clause, ("chuyen can", "di hoc", "attendance")) or claimed_kinds == {"percent"} else "exam" if _has(clause, ("diem thi",)) else "final"
        values = [c[attr] for c in facts.courses if c[attr] is not None]
        if not values:
            continue
        target = pick(values)
        claimed = [q for q in quantities if q.kind in ("number", "percent")]
        if claimed and all(float(q.value) != target for q in claimed):
            out.append(f"giá trị {'cao' if pick is max else 'thấp'} nhất của {attr} là {target}")
        if len(courses) == 1 and courses[0][attr] != target and not claimed:
            out.append(f"môn {'cao' if pick is max else 'thấp'} nhất về {attr} không phải {courses[0]['code']}")
        if len(courses) >= 1 and claimed and courses[-1][attr] is not None and courses[-1][attr] != target and any(float(q.value) == courses[-1][attr] for q in claimed):
            out.append(f"môn {courses[-1]['code']} không có {attr} {'cao' if pick is max else 'thấp'} nhất")
    return out


def check_course_codes(answer: str, known_codes: set[str]) -> list[str]:
    known = {c.upper() for c in known_codes}
    return [f"mã môn {code} không thuộc dữ liệu của tài khoản" for code in COURSE_CODE_RE.findall(answer or "") if code.upper() not in known]
