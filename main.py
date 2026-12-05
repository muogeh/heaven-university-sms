"""Heaven University Student Management System: command-line interface."""

import argparse
import sqlite3
import sys

import sms


def print_table(headers, rows):
    if not rows:
        return
    widths = [max(len(str(h)), *(len(str(r[i])) for r in rows)) for i, h in enumerate(headers)]
    line = "  ".join(str(h).ljust(widths[i]) for i, h in enumerate(headers))
    print(line)
    print("-" * len(line))
    for row in rows:
        print("  ".join(str(cell).ljust(widths[i]) for i, cell in enumerate(row)))


def show_students(rows):
    if not rows:
        print("No students found.")
        return
    print_table(["Matric No", "Name", "Department", "Level", "Status"],
                [(r["matric_no"], f"{r['first_name']} {r['last_name']}", r["department"],
                  r["level"], r["status"]) for r in rows])
    print(f"\n{len(rows)} student(s)")


def cmd_add_student(conn, a):
    matric = sms.add_student(conn, a.first_name, a.last_name, a.email, a.department, a.level)
    print(f"Student registered with matric number {matric}")


def cmd_list_students(conn, a):
    show_students(sms.list_students(conn, a.department, a.level, a.status))


def cmd_find(conn, a):
    show_students(sms.search_students(conn, a.term))


def cmd_update_student(conn, a):
    sms.update_student(conn, a.matric, first_name=a.first_name, last_name=a.last_name,
                       email=a.email, department=a.department, level=a.level)
    print(f"Updated {sms.clean_matric(a.matric)}")


def cmd_set_status(conn, a):
    sms.set_status(conn, a.matric, a.status)
    print(f"{sms.clean_matric(a.matric)} is now {sms.clean_status(a.status)}")


def cmd_delete_student(conn, a):
    sms.delete_student(conn, a.matric)
    print(f"Deleted {sms.clean_matric(a.matric)}")


def cmd_add_course(conn, a):
    code = sms.add_course(conn, a.code, a.title, a.units, a.department, a.capacity)
    print(f"Course {code} added")


def cmd_list_courses(conn, a):
    rows = sms.list_courses(conn, a.department)
    if not rows:
        print("No courses found.")
        return
    print_table(["Code", "Title", "Units", "Department", "Capacity"],
                [(r["code"], r["title"], r["units"], r["department"], r["capacity"]) for r in rows])


def cmd_enroll(conn, a):
    sms.enroll(conn, a.matric, a.code, a.session, a.semester)
    print(f"{sms.clean_matric(a.matric)} registered for {sms.clean_course_code(a.code)} "
          f"({sms.clean_session(a.session)}, {sms.clean_semester(a.semester)} semester)")


def cmd_drop(conn, a):
    sms.drop_enrollment(conn, a.matric, a.code, a.session)
    print(f"{sms.clean_matric(a.matric)} dropped {sms.clean_course_code(a.code)}")


def cmd_grade(conn, a):
    score, letter, points = sms.record_score(conn, a.matric, a.code, a.session, a.score)
    print(f"Recorded {score} ({letter}, {points} points)")


def cmd_transcript(conn, a):
    student, rows, gpa = sms.transcript(conn, a.matric)
    print(f"{sms.UNIVERSITY}: Transcript")
    print(f"{student['first_name']} {student['last_name']} | {student['matric_no']} | "
          f"{student['department']} | {student['level']} level | {student['status']}\n")
    if not rows:
        print("No course registrations yet.")
        return
    table = []
    for r in rows:
        grade = "-" if r["score"] is None else f"{r['score']:g} ({sms.grade_for(r['score'])[0]})"
        table.append((r["session"], r["semester"], r["course_code"], r["title"], r["units"], grade))
    print_table(["Session", "Semester", "Code", "Title", "Units", "Score"], table)
    print(f"\nCumulative GPA: {gpa:.2f} / 5.00" if gpa is not None else "\nCumulative GPA: no graded courses yet")


def cmd_class_list(conn, a):
    course, rows = sms.class_list(conn, a.code, a.session)
    print(f"{course['code']}: {course['title']} ({course['units']} units)")
    if not rows:
        print("No students registered.")
        return
    print_table(["Matric No", "Name", "Session", "Score"],
                [(r["matric_no"], f"{r['first_name']} {r['last_name']}", r["session"],
                  "-" if r["score"] is None else f"{r['score']:g}") for r in rows])
    print(f"\n{len(rows)} student(s) registered (capacity {course['capacity']})")


def cmd_top(conn, a):
    ranking = sms.top_students(conn, a.limit)
    if not ranking:
        print("No graded students yet.")
        return
    print_table(["Rank", "Matric No", "Name", "GPA", "Graded Units"],
                [(i, s["matric_no"], f"{s['first_name']} {s['last_name']}", f"{gpa:.2f}", units)
                 for i, (s, gpa, units) in enumerate(ranking, 1)])


def cmd_export(conn, a):
    print(f"Exported {sms.export_students_csv(conn, a.file)} student(s) to {a.file}")


def cmd_seed(conn, a):
    """Load sample data so the system can be tried straight away."""
    if conn.execute("SELECT COUNT(*) FROM students").fetchone()[0]:
        print("The database already has students. Seed data was not added.")
        return
    for code, title, units, dept in [("CSC101", "Introduction To Computer Science", 3, "Computer Science"),
                                     ("CSC102", "Programming Fundamentals", 3, "Computer Science"),
                                     ("MTH101", "General Mathematics I", 3, "Mathematics"),
                                     ("GST101", "Use Of English", 2, "General Studies")]:
        sms.add_course(conn, code, title, units, dept, 50)
    people = [("Ada", "Okafor", "ada.okafor@example.com", "Computer Science", 100),
              ("Musa", "Ibrahim", "musa.ibrahim@example.com", "Computer Science", 100),
              ("Grace", "Adeyemi", "grace.adeyemi@example.com", "Mathematics", 100)]
    scores = {"CSC101": [78, 65, 52], "CSC102": [71, 58, 44], "GST101": [66, 73, 49]}
    matrics = [sms.add_student(conn, f, l, e, d, lv) for f, l, e, d, lv in people]
    for code, marks in scores.items():
        for matric, mark in zip(matrics, marks):
            sms.enroll(conn, matric, code, "2025/2026", "First")
            sms.record_score(conn, matric, code, "2025/2026", mark)
    print(f"Seeded 4 courses and {len(matrics)} students: {', '.join(matrics)}")


def build_parser():
    p = argparse.ArgumentParser(description=f"{sms.UNIVERSITY} Student Management System")
    p.add_argument("--db", default=sms.DB_FILE, help=f"database file (default: {sms.DB_FILE})")
    sub = p.add_subparsers(dest="command", required=True)

    def add(name, func, help_text):
        s = sub.add_parser(name, help=help_text)
        s.set_defaults(func=func)
        return s

    s = add("add-student", cmd_add_student, "register a new student")
    for arg in ("first_name", "last_name", "email", "department", "level"):
        s.add_argument(arg)
    s = add("list-students", cmd_list_students, "list students")
    s.add_argument("--department"); s.add_argument("--level"); s.add_argument("--status")
    s = add("find", cmd_find, "search by name, matric number or email")
    s.add_argument("term")
    s = add("update-student", cmd_update_student, "change a student's details")
    s.add_argument("matric")
    for flag in ("first-name", "last-name", "email", "department", "level"):
        s.add_argument(f"--{flag}")
    s = add("set-status", cmd_set_status, "set Active, Graduated, Suspended or Withdrawn")
    s.add_argument("matric"); s.add_argument("status")
    s = add("delete-student", cmd_delete_student, "delete a student with no enrolment records")
    s.add_argument("matric")
    s = add("add-course", cmd_add_course, "add a course")
    for arg in ("code", "title", "units", "department"):
        s.add_argument(arg)
    s.add_argument("--capacity", default=100)
    s = add("list-courses", cmd_list_courses, "list courses")
    s.add_argument("--department")
    s = add("enroll", cmd_enroll, "register a student for a course")
    for arg in ("matric", "code", "session", "semester"):
        s.add_argument(arg)
    s = add("drop", cmd_drop, "drop an ungraded course registration")
    for arg in ("matric", "code", "session"):
        s.add_argument(arg)
    s = add("grade", cmd_grade, "record a score (0-100)")
    for arg in ("matric", "code", "session", "score"):
        s.add_argument(arg)
    s = add("transcript", cmd_transcript, "show a student's results and GPA")
    s.add_argument("matric")
    s = add("class-list", cmd_class_list, "show students registered for a course")
    s.add_argument("code"); s.add_argument("--session")
    s = add("top", cmd_top, "rank students by GPA")
    s.add_argument("--limit", type=int, default=5)
    s = add("export", cmd_export, "export students to CSV")
    s.add_argument("file", nargs="?", default="students.csv")
    add("seed", cmd_seed, "load sample data")
    return p


def main(argv=None):
    args = build_parser().parse_args(argv)
    conn = sms.connect(args.db)
    try:
        args.func(conn, args)
    except ValueError as error:
        print(f"Error: {error}")
        return 1
    except sqlite3.Error as error:
        print(f"Database error: {error}")
        return 1
    finally:
        conn.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
