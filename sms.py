"""Heaven University Student Management System: core logic (database, rules, reports)."""

import csv
import math
import re
import sqlite3
from datetime import date

DB_FILE = "heaven_university.db"
UNIVERSITY = "Heaven University"
LEVELS = (100, 200, 300, 400, 500)
STATUSES = ("Active", "Graduated", "Suspended", "Withdrawn")
SEMESTERS = ("First", "Second")
MAX_UNITS_PER_SEMESTER = 24
# (minimum score, letter, grade points on a 5.0 scale)
GRADE_SCALE = [(70, "A", 5), (60, "B", 4), (50, "C", 3), (45, "D", 2), (40, "E", 1), (0, "F", 0)]

EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
COURSE_RE = re.compile(r"^[A-Z]{3}\d{3}$")
SESSION_RE = re.compile(r"^(\d{4})/(\d{4})$")

SCHEMA = """
CREATE TABLE IF NOT EXISTS students (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    matric_no  TEXT NOT NULL UNIQUE,
    first_name TEXT NOT NULL,
    last_name  TEXT NOT NULL,
    email      TEXT NOT NULL,
    department TEXT NOT NULL,
    level      INTEGER NOT NULL CHECK (level IN (100, 200, 300, 400, 500)),
    status     TEXT NOT NULL DEFAULT 'Active'
               CHECK (status IN ('Active', 'Graduated', 'Suspended', 'Withdrawn')),
    created_at TEXT NOT NULL
);
CREATE UNIQUE INDEX IF NOT EXISTS idx_students_email ON students (lower(email));
CREATE TABLE IF NOT EXISTS matric_counters (
    year        INTEGER PRIMARY KEY,
    last_number INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS courses (
    code       TEXT PRIMARY KEY,
    title      TEXT NOT NULL,
    units      INTEGER NOT NULL CHECK (units BETWEEN 1 AND 6),
    department TEXT NOT NULL,
    capacity   INTEGER NOT NULL DEFAULT 100 CHECK (capacity > 0)
);
CREATE TABLE IF NOT EXISTS enrollments (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    student_id  INTEGER NOT NULL REFERENCES students (id),
    course_code TEXT    NOT NULL REFERENCES courses (code),
    session     TEXT    NOT NULL,
    semester    TEXT    NOT NULL CHECK (semester IN ('First', 'Second')),
    score       REAL CHECK (score IS NULL OR (score >= 0 AND score <= 100)),
    UNIQUE (student_id, course_code, session)
);
"""


# ---------- validation helpers ----------

def clean_name(value, label="Name"):
    value = " ".join((value or "").split())
    if not 2 <= len(value) <= 50:
        raise ValueError(f"{label} must be 2 to 50 characters.")
    if not value[0].isalpha() or not all(c.isalpha() or c in " -'" for c in value):
        raise ValueError(f"{label} may contain only letters, spaces, hyphens and apostrophes.")
    return value.title()


def clean_email(value):
    value = (value or "").strip()
    if len(value) > 120 or not EMAIL_RE.match(value):
        raise ValueError(f"'{value}' is not a valid email address.")
    return value


def clean_department(value):
    value = " ".join((value or "").split())
    if not 2 <= len(value) <= 60:
        raise ValueError("Department must be 2 to 60 characters.")
    return value.title()


def clean_level(value):
    try:
        level = int(str(value).strip())
    except ValueError:
        raise ValueError(f"Level must be one of {', '.join(map(str, LEVELS))}.")
    if level not in LEVELS:
        raise ValueError(f"Level must be one of {', '.join(map(str, LEVELS))}.")
    return level


def clean_status(value):
    value = (value or "").strip().title()
    if value not in STATUSES:
        raise ValueError(f"Status must be one of: {', '.join(STATUSES)}.")
    return value


def clean_course_code(value):
    value = (value or "").replace(" ", "").upper()
    if not COURSE_RE.match(value):
        raise ValueError("Course code must be 3 letters followed by 3 digits, e.g. CSC101.")
    return value


def clean_session(value):
    match = SESSION_RE.match((value or "").strip())
    if not match or int(match.group(2)) != int(match.group(1)) + 1:
        raise ValueError("Session must look like 2025/2026 (consecutive years).")
    return match.group(0)


def clean_semester(value):
    value = (value or "").strip().title()
    if value not in SEMESTERS:
        raise ValueError("Semester must be First or Second.")
    return value


def clean_matric(value):
    value = (value or "").strip().upper()
    if not value:
        raise ValueError("Matric number cannot be empty.")
    return value


def clean_score(value):
    if isinstance(value, bool):
        raise ValueError("Score must be a number between 0 and 100.")
    try:
        score = float(str(value).strip())
    except ValueError:
        raise ValueError(f"'{value}' is not a valid score.")
    if math.isnan(score) or math.isinf(score) or not 0 <= score <= 100:
        raise ValueError("Score must be a number between 0 and 100.")
    return round(score, 1)


def grade_for(score):
    """Return (letter, grade points) for a score."""
    for minimum, letter, points in GRADE_SCALE:
        if score >= minimum:
            return letter, points
    return "F", 0


# ---------- database ----------

def connect(db_path=DB_FILE):
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    conn.executescript(SCHEMA)
    return conn


# ---------- students ----------

def next_matric(conn, year=None):
    """Issue the next matric number for the year. Numbers are never reused, even after a delete."""
    year = year or date.today().year
    row = conn.execute("SELECT last_number FROM matric_counters WHERE year = ?", (year,)).fetchone()
    number = (row["last_number"] if row else 0) + 1
    if number > 9999:
        raise ValueError(f"No matric numbers left for {year}.")
    conn.execute("INSERT INTO matric_counters (year, last_number) VALUES (?, ?) "
                 "ON CONFLICT(year) DO UPDATE SET last_number = excluded.last_number", (year, number))
    return f"HU/{year}/{number:04d}"


def add_student(conn, first_name, last_name, email, department, level):
    values = (clean_name(first_name, "First name"), clean_name(last_name, "Last name"),
              clean_email(email), clean_department(department), clean_level(level))
    if conn.execute("SELECT 1 FROM students WHERE lower(email) = lower(?)", (values[2],)).fetchone():
        raise ValueError(f"A student with the email {values[2]} already exists.")
    try:
        matric = next_matric(conn)
        conn.execute(
            "INSERT INTO students (matric_no, first_name, last_name, email, department, level, created_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?)", (matric, *values, date.today().isoformat()))
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    return matric


def get_student(conn, matric):
    row = conn.execute("SELECT * FROM students WHERE matric_no = ?", (clean_matric(matric),)).fetchone()
    if row is None:
        raise ValueError(f"No student with matric number {clean_matric(matric)}.")
    return row


def list_students(conn, department=None, level=None, status=None):
    query, params = "SELECT * FROM students WHERE 1=1", []
    if department:
        query += " AND lower(department) = lower(?)"
        params.append(clean_department(department))
    if level:
        query += " AND level = ?"
        params.append(clean_level(level))
    if status:
        query += " AND status = ?"
        params.append(clean_status(status))
    return conn.execute(query + " ORDER BY last_name, first_name, matric_no", params).fetchall()


def search_students(conn, term):
    term = (term or "").strip().lower()
    if not term:
        raise ValueError("Search term cannot be empty.")
    return conn.execute(
        "SELECT * FROM students WHERE instr(lower(first_name || ' ' || last_name || ' ' || "
        "matric_no || ' ' || email), ?) > 0 ORDER BY last_name, first_name", (term,)).fetchall()


def update_student(conn, matric, **fields):
    student = get_student(conn, matric)
    cleaners = {"first_name": lambda v: clean_name(v, "First name"),
                "last_name": lambda v: clean_name(v, "Last name"),
                "email": clean_email, "department": clean_department, "level": clean_level}
    updates = {key: cleaners[key](value) for key, value in fields.items()
               if value is not None and key in cleaners}
    if not updates:
        raise ValueError("Nothing to update.")
    if "email" in updates and conn.execute(
            "SELECT 1 FROM students WHERE lower(email) = lower(?) AND id != ?",
            (updates["email"], student["id"])).fetchone():
        raise ValueError(f"A student with the email {updates['email']} already exists.")
    assignments = ", ".join(f"{key} = ?" for key in updates)
    conn.execute(f"UPDATE students SET {assignments} WHERE id = ?", (*updates.values(), student["id"]))
    conn.commit()


def set_status(conn, matric, status):
    student = get_student(conn, matric)
    conn.execute("UPDATE students SET status = ? WHERE id = ?", (clean_status(status), student["id"]))
    conn.commit()


def delete_student(conn, matric):
    student = get_student(conn, matric)
    count = conn.execute("SELECT COUNT(*) FROM enrollments WHERE student_id = ?",
                         (student["id"],)).fetchone()[0]
    if count:
        raise ValueError(f"{student['matric_no']} has {count} enrolment record(s) and cannot be "
                         "deleted. Change the status to Withdrawn instead.")
    conn.execute("DELETE FROM students WHERE id = ?", (student["id"],))
    conn.commit()


# ---------- courses ----------

def add_course(conn, code, title, units, department, capacity=100):
    code = clean_course_code(code)
    title = " ".join((title or "").split())
    if not 3 <= len(title) <= 80:
        raise ValueError("Course title must be 3 to 80 characters.")
    try:
        units, capacity = int(units), int(capacity)
    except ValueError:
        raise ValueError("Units and capacity must be whole numbers.")
    if not 1 <= units <= 6:
        raise ValueError("Units must be between 1 and 6.")
    if capacity < 1:
        raise ValueError("Capacity must be at least 1.")
    if conn.execute("SELECT 1 FROM courses WHERE code = ?", (code,)).fetchone():
        raise ValueError(f"Course {code} already exists.")
    conn.execute("INSERT INTO courses (code, title, units, department, capacity) VALUES (?, ?, ?, ?, ?)",
                 (code, title.title(), units, clean_department(department), capacity))
    conn.commit()
    return code


def get_course(conn, code):
    row = conn.execute("SELECT * FROM courses WHERE code = ?", (clean_course_code(code),)).fetchone()
    if row is None:
        raise ValueError(f"No course with code {clean_course_code(code)}.")
    return row


def list_courses(conn, department=None):
    query, params = "SELECT * FROM courses WHERE 1=1", []
    if department:
        query += " AND lower(department) = lower(?)"
        params.append(clean_department(department))
    return conn.execute(query + " ORDER BY code", params).fetchall()


# ---------- enrolment and grades ----------

def enroll(conn, matric, code, session, semester):
    student = get_student(conn, matric)
    course = get_course(conn, code)
    session, semester = clean_session(session), clean_semester(semester)
    if student["status"] != "Active":
        raise ValueError(f"{student['matric_no']} is {student['status']} and cannot register for courses.")
    if conn.execute("SELECT 1 FROM enrollments WHERE student_id = ? AND course_code = ? AND session = ?",
                    (student["id"], course["code"], session)).fetchone():
        raise ValueError(f"{student['matric_no']} is already registered for {course['code']} in {session}.")
    taken = conn.execute("SELECT COUNT(*) FROM enrollments WHERE course_code = ? AND session = ?",
                         (course["code"], session)).fetchone()[0]
    if taken >= course["capacity"]:
        raise ValueError(f"{course['code']} is full ({course['capacity']} students) for {session}.")
    units = conn.execute(
        "SELECT COALESCE(SUM(c.units), 0) FROM enrollments e JOIN courses c ON c.code = e.course_code "
        "WHERE e.student_id = ? AND e.session = ? AND e.semester = ?",
        (student["id"], session, semester)).fetchone()[0]
    if units + course["units"] > MAX_UNITS_PER_SEMESTER:
        raise ValueError(f"Registering {course['code']} would bring the semester load to "
                         f"{units + course['units']} units. The maximum is {MAX_UNITS_PER_SEMESTER}.")
    cursor = conn.execute(
        "INSERT INTO enrollments (student_id, course_code, session, semester) VALUES (?, ?, ?, ?)",
        (student["id"], course["code"], session, semester))
    conn.commit()
    return cursor.lastrowid


def _get_enrollment(conn, matric, code, session):
    student = get_student(conn, matric)
    course = get_course(conn, code)
    row = conn.execute("SELECT * FROM enrollments WHERE student_id = ? AND course_code = ? AND session = ?",
                       (student["id"], course["code"], clean_session(session))).fetchone()
    if row is None:
        raise ValueError(f"{student['matric_no']} is not registered for {course['code']} in {clean_session(session)}.")
    return row


def drop_enrollment(conn, matric, code, session):
    row = _get_enrollment(conn, matric, code, session)
    if row["score"] is not None:
        raise ValueError("A course with a recorded score cannot be dropped.")
    conn.execute("DELETE FROM enrollments WHERE id = ?", (row["id"],))
    conn.commit()


def record_score(conn, matric, code, session, score):
    row = _get_enrollment(conn, matric, code, session)
    score = clean_score(score)
    conn.execute("UPDATE enrollments SET score = ? WHERE id = ?", (score, row["id"]))
    conn.commit()
    return score, *grade_for(score)


# ---------- reports ----------

def compute_gpa(rows):
    """GPA from rows with 'units' and 'score'. Ungraded rows are ignored. None if nothing graded."""
    graded = [r for r in rows if r["score"] is not None]
    total_units = sum(r["units"] for r in graded)
    if total_units == 0:
        return None
    points = sum(r["units"] * grade_for(r["score"])[1] for r in graded)
    return round(points / total_units, 2)


def transcript(conn, matric):
    student = get_student(conn, matric)
    rows = conn.execute(
        "SELECT e.session, e.semester, e.course_code, c.title, c.units, e.score "
        "FROM enrollments e JOIN courses c ON c.code = e.course_code "
        "WHERE e.student_id = ? ORDER BY e.session, e.semester, e.course_code",
        (student["id"],)).fetchall()
    return student, rows, compute_gpa(rows)


def class_list(conn, code, session=None):
    course = get_course(conn, code)
    query = ("SELECT s.matric_no, s.first_name, s.last_name, s.department, e.session, e.score "
             "FROM enrollments e JOIN students s ON s.id = e.student_id WHERE e.course_code = ?")
    params = [course["code"]]
    if session:
        query += " AND e.session = ?"
        params.append(clean_session(session))
    return course, conn.execute(query + " ORDER BY s.last_name, s.first_name", params).fetchall()


def top_students(conn, limit=5):
    """Active students ranked by cumulative GPA (graded units only)."""
    ranking = []
    for student in conn.execute("SELECT * FROM students WHERE status = 'Active'").fetchall():
        _, rows, gpa = transcript(conn, student["matric_no"])
        if gpa is not None:
            ranking.append((student, gpa, sum(r["units"] for r in rows if r["score"] is not None)))
    ranking.sort(key=lambda item: (-item[1], -item[2], item[0]["matric_no"]))
    return ranking[:max(1, int(limit))]


def export_students_csv(conn, path):
    rows = list_students(conn)
    with open(path, "w", newline="", encoding="utf-8") as file:
        writer = csv.writer(file)
        writer.writerow(["Matric No", "First Name", "Last Name", "Email", "Department", "Level", "Status"])
        for r in rows:
            writer.writerow([r["matric_no"], r["first_name"], r["last_name"], r["email"],
                             r["department"], r["level"], r["status"]])
    return len(rows)
