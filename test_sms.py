import os
import tempfile
import unittest

import sms


class SMSTestCase(unittest.TestCase):
    def setUp(self):
        self.conn = sms.connect(":memory:")
        sms.add_course(self.conn, "CSC101", "Intro To Computing", 3, "Computer Science", 2)
        sms.add_course(self.conn, "MTH101", "General Mathematics", 3, "Mathematics")
        self.ada = sms.add_student(self.conn, "ada", "okafor", "ada@example.com", "computer science", 100)

    def tearDown(self):
        self.conn.close()

    def new_student(self, n):
        return sms.add_student(self.conn, "Test", f"Student{'x' * n}", f"t{n}@example.com", "Law", 200)


class StudentTests(SMSTestCase):
    def test_matric_format_and_sequence(self):
        second = self.new_student(1)
        self.assertRegex(self.ada, r"^HU/\d{4}/0001$")
        self.assertTrue(second.endswith("/0002"))

    def test_matric_not_reused_after_delete(self):
        second = self.new_student(1)
        sms.delete_student(self.conn, second)
        self.assertTrue(self.new_student(2).endswith("/0003"))

    def test_names_normalised(self):
        student = sms.get_student(self.conn, self.ada)
        self.assertEqual((student["first_name"], student["last_name"], student["department"]),
                         ("Ada", "Okafor", "Computer Science"))

    def test_invalid_names_rejected(self):
        for bad in ["", "A", "   ", "R2D2", "Bob<script>", "x" * 51]:
            with self.assertRaises(ValueError):
                sms.clean_name(bad)

    def test_hyphen_and_apostrophe_names_allowed(self):
        self.assertEqual(sms.clean_name("o'neil-smith"), "O'Neil-Smith")

    def test_invalid_email_rejected(self):
        for bad in ["", "plain", "a@b", "a b@c.com", "@x.com"]:
            with self.assertRaises(ValueError):
                sms.clean_email(bad)

    def test_duplicate_email_case_insensitive(self):
        with self.assertRaises(ValueError):
            sms.add_student(self.conn, "Eve", "Smith", "ADA@Example.com", "Law", 100)

    def test_invalid_level(self):
        for bad in ["150", "abc", "", "0"]:
            with self.assertRaises(ValueError):
                sms.clean_level(bad)

    def test_unknown_student(self):
        with self.assertRaises(ValueError):
            sms.get_student(self.conn, "HU/2026/9999")

    def test_matric_lookup_ignores_case_and_spaces(self):
        self.assertEqual(sms.get_student(self.conn, f"  {self.ada.lower()} ")["matric_no"], self.ada)

    def test_search_handles_wildcards_literally(self):
        self.assertEqual(len(sms.search_students(self.conn, "ada")), 1)
        self.assertEqual(len(sms.search_students(self.conn, "%")), 0)
        with self.assertRaises(ValueError):
            sms.search_students(self.conn, "  ")

    def test_update_student_and_duplicate_email_blocked(self):
        other = self.new_student(1)
        sms.update_student(self.conn, self.ada, department="Law", level="200")
        self.assertEqual(sms.get_student(self.conn, self.ada)["level"], 200)
        with self.assertRaises(ValueError):
            sms.update_student(self.conn, other, email="ada@example.com")
        with self.assertRaises(ValueError):
            sms.update_student(self.conn, self.ada)

    def test_set_status_validation(self):
        sms.set_status(self.conn, self.ada, "suspended")
        self.assertEqual(sms.get_student(self.conn, self.ada)["status"], "Suspended")
        with self.assertRaises(ValueError):
            sms.set_status(self.conn, self.ada, "Retired")

    def test_cannot_delete_student_with_enrolments(self):
        sms.enroll(self.conn, self.ada, "CSC101", "2025/2026", "First")
        with self.assertRaises(ValueError):
            sms.delete_student(self.conn, self.ada)


class CourseTests(SMSTestCase):
    def test_course_code_rules(self):
        self.assertEqual(sms.clean_course_code(" csc 101 "), "CSC101")
        for bad in ["CS101", "CSC1011", "123ABC", ""]:
            with self.assertRaises(ValueError):
                sms.clean_course_code(bad)

    def test_duplicate_course_rejected(self):
        with self.assertRaises(ValueError):
            sms.add_course(self.conn, "csc101", "Another", 2, "Law")

    def test_bad_units_and_capacity(self):
        for units, capacity in [(0, 10), (7, 10), ("x", 10), (3, 0), (3, "y")]:
            with self.assertRaises(ValueError):
                sms.add_course(self.conn, "LAW101", "Intro To Law", units, "Law", capacity)


class EnrolmentTests(SMSTestCase):
    def test_enroll_and_duplicate_blocked(self):
        sms.enroll(self.conn, self.ada, "CSC101", "2025/2026", "First")
        with self.assertRaises(ValueError):
            sms.enroll(self.conn, self.ada, "CSC101", "2025/2026", "Second")

    def test_session_and_semester_validation(self):
        for session in ["2025", "2025/2027", "2026/2025", "abcd/efgh", ""]:
            with self.assertRaises(ValueError):
                sms.clean_session(session)
        with self.assertRaises(ValueError):
            sms.clean_semester("Third")

    def test_only_active_students_can_enrol(self):
        for status in ["Suspended", "Graduated", "Withdrawn"]:
            sms.set_status(self.conn, self.ada, status)
            with self.assertRaises(ValueError):
                sms.enroll(self.conn, self.ada, "CSC101", "2025/2026", "First")

    def test_unknown_course_rejected(self):
        with self.assertRaises(ValueError):
            sms.enroll(self.conn, self.ada, "XYZ999", "2025/2026", "First")

    def test_capacity_enforced(self):
        sms.enroll(self.conn, self.ada, "CSC101", "2025/2026", "First")
        sms.enroll(self.conn, self.new_student(1), "CSC101", "2025/2026", "First")
        with self.assertRaises(ValueError):
            sms.enroll(self.conn, self.new_student(2), "CSC101", "2025/2026", "First")
        # capacity is per session, so a new session is open again
        sms.enroll(self.conn, self.new_student(3), "CSC101", "2026/2027", "First")

    def test_unit_limit_enforced(self):
        for n in range(8):
            sms.add_course(self.conn, f"LAW{100 + n}", f"Law Course {n}", 3, "Law")
            sms.enroll(self.conn, self.ada, f"LAW{100 + n}", "2025/2026", "First")
        with self.assertRaises(ValueError):
            sms.enroll(self.conn, self.ada, "CSC101", "2025/2026", "First")
        sms.enroll(self.conn, self.ada, "CSC101", "2025/2026", "Second")

    def test_drop_rules(self):
        sms.enroll(self.conn, self.ada, "CSC101", "2025/2026", "First")
        sms.drop_enrollment(self.conn, self.ada, "CSC101", "2025/2026")
        with self.assertRaises(ValueError):
            sms.drop_enrollment(self.conn, self.ada, "CSC101", "2025/2026")
        sms.enroll(self.conn, self.ada, "CSC101", "2025/2026", "First")
        sms.record_score(self.conn, self.ada, "CSC101", "2025/2026", 60)
        with self.assertRaises(ValueError):
            sms.drop_enrollment(self.conn, self.ada, "CSC101", "2025/2026")


class GradeTests(SMSTestCase):
    def test_grade_boundaries(self):
        cases = {100: ("A", 5), 70: ("A", 5), 69.9: ("B", 4), 60: ("B", 4), 59.9: ("C", 3),
                 50: ("C", 3), 49.9: ("D", 2), 45: ("D", 2), 44.9: ("E", 1), 40: ("E", 1),
                 39.9: ("F", 0), 0: ("F", 0)}
        for score, expected in cases.items():
            self.assertEqual(sms.grade_for(score), expected, score)

    def test_invalid_scores_rejected(self):
        for bad in ["-1", "100.1", "abc", "", "nan", "inf", True]:
            with self.assertRaises(ValueError):
                sms.clean_score(bad)

    def test_score_requires_registration(self):
        with self.assertRaises(ValueError):
            sms.record_score(self.conn, self.ada, "CSC101", "2025/2026", 70)

    def test_gpa_calculation(self):
        for code, score in [("CSC101", 75), ("MTH101", 55)]:
            sms.enroll(self.conn, self.ada, code, "2025/2026", "First")
            sms.record_score(self.conn, self.ada, code, "2025/2026", score)
        _, rows, gpa = sms.transcript(self.conn, self.ada)
        self.assertEqual(len(rows), 2)
        self.assertEqual(gpa, 4.0)  # (3*5 + 3*3) / 6

    def test_gpa_ignores_ungraded_and_handles_none(self):
        _, _, gpa = sms.transcript(self.conn, self.ada)
        self.assertIsNone(gpa)
        sms.enroll(self.conn, self.ada, "CSC101", "2025/2026", "First")
        self.assertIsNone(sms.transcript(self.conn, self.ada)[2])

    def test_failed_course_counts_in_gpa(self):
        sms.enroll(self.conn, self.ada, "CSC101", "2025/2026", "First")
        sms.record_score(self.conn, self.ada, "CSC101", "2025/2026", 20)
        self.assertEqual(sms.transcript(self.conn, self.ada)[2], 0.0)

    def test_top_students_ranking(self):
        other = self.new_student(1)
        for matric, score in [(self.ada, 55), (other, 85)]:
            sms.enroll(self.conn, matric, "MTH101", "2025/2026", "First")
            sms.record_score(self.conn, matric, "MTH101", "2025/2026", score)
        ranking = sms.top_students(self.conn)
        self.assertEqual(ranking[0][0]["matric_no"], other)

    def test_class_list_and_export(self):
        sms.enroll(self.conn, self.ada, "CSC101", "2025/2026", "First")
        course, rows = sms.class_list(self.conn, "csc101")
        self.assertEqual((course["code"], len(rows)), ("CSC101", 1))
        path = os.path.join(tempfile.mkdtemp(), "students.csv")
        self.assertEqual(sms.export_students_csv(self.conn, path), 1)
        with open(path, encoding="utf-8") as file:
            self.assertEqual(len(file.readlines()), 2)


if __name__ == "__main__":
    unittest.main()
