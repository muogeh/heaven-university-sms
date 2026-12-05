# Heaven University Student Management System

A Python command-line system for managing students, courses, course registration, scores and GPA at a university. It stores data in SQLite, validates all input, and uses only the Python standard library.

## Features
- **Students:** register, list (filter by department, level or status), search, update details, change status, delete
- **Matric numbers:** generated automatically as `HU/<year>/0001`, `HU/<year>/0002` and so on; never reused, even after a delete
- **Courses:** add and list courses with units (1 to 6) and a capacity per session
- **Registration:** register a student for a course in a session and semester, or drop an ungraded course
- **Results:** record scores (0 to 100) with automatic letter grades and grade points
- **Transcript:** all results for a student with the cumulative GPA on a 5.0 scale
- **Reports:** class list for a course, top students ranked by GPA, CSV export of all students
- **Sample data:** one command loads demo students and courses
- 32 unit tests

## Requirements
Python 3.8 or newer. No packages to install.

## Quick start
```bash
python3 main.py seed                       # load sample data
python3 main.py list-students
python3 main.py transcript HU/2026/0001    # use a matric number shown by list-students
python3 main.py top
```

The database is created automatically as `heaven_university.db` in the folder you run from. Use `--db other.db` before the command for a separate database.

## Commands
```bash
# Students
python3 main.py add-student Ada Okafor ada@example.com "Computer Science" 100
python3 main.py list-students --department "Computer Science" --level 100 --status Active
python3 main.py find ada
python3 main.py update-student HU/2026/0001 --email new@example.com --level 200
python3 main.py set-status HU/2026/0001 Suspended
python3 main.py delete-student HU/2026/0004

# Courses
python3 main.py add-course CSC101 "Introduction to Computer Science" 3 "Computer Science" --capacity 50
python3 main.py list-courses

# Registration and results
python3 main.py enroll HU/2026/0001 CSC101 2025/2026 First
python3 main.py grade HU/2026/0001 CSC101 2025/2026 78
python3 main.py drop HU/2026/0001 MTH101 2025/2026

# Reports
python3 main.py transcript HU/2026/0001
python3 main.py class-list CSC101 --session 2025/2026
python3 main.py top --limit 10
python3 main.py export students.csv
```

Put names with spaces in quotes. Run `python3 main.py --help` or `python3 main.py <command> --help` for details.

## Example output
```
Heaven University: Transcript
Ada Okafor | HU/2026/0001 | Computer Science | 100 level | Active

Session    Semester  Code    Title                             Units  Score
----------------------------------------------------------------------------
2025/2026  First     CSC101  Introduction To Computer Science  3      78 (A)
2025/2026  First     CSC102  Programming Fundamentals          3      71 (A)
2025/2026  First     GST101  Use Of English                    2      66 (B)

Cumulative GPA: 4.75 / 5.00
```

## Rules and validation
- **Names:** 2 to 50 characters; letters, spaces, hyphens and apostrophes only; stored in title case
- **Email:** must be valid and unique (case-insensitive)
- **Level:** 100, 200, 300, 400 or 500
- **Status:** Active, Graduated, Suspended or Withdrawn. Only Active students can register for courses
- **Course code:** three letters and three digits, for example `CSC101`
- **Session:** two consecutive years, for example `2025/2026`. **Semester:** First or Second
- **A student cannot register twice** for the same course in the same session
- **Capacity:** a course accepts no more students than its capacity in a session
- **Unit load:** at most 24 units per student per semester
- **Scores:** 0 to 100 only (no negatives, text, NaN or infinity); a course with a score cannot be dropped
- **Deleting:** a student with registration records cannot be deleted; set the status to Withdrawn instead
- All errors print a clear message and exit with code 1, without changing the database

## Grading scale
| Score | Grade | Points |
|---|---|---|
| 70 to 100 | A | 5 |
| 60 to 69 | B | 4 |
| 50 to 59 | C | 3 |
| 45 to 49 | D | 2 |
| 40 to 44 | E | 1 |
| 0 to 39 | F | 0 |

GPA = sum of (units x points) / sum of units, counting graded courses only. Failed courses count. A student with no graded courses has no GPA.

## Run the tests
```bash
python3 -m unittest -v
```

## Project structure
- `sms.py`: database, validation, rules and reports
- `main.py`: command-line interface
- `test_sms.py`: unit tests (validation, matric numbers, registration limits, grades, GPA, reports)

## Known limitations
- Single-user, local SQLite database with no login system
- Scores can be corrected by recording them again, and there is no change history
- Each course has a fixed unit value and no prerequisites
- No carry-over or repeat-course handling
- Console only

## Skills practised
SQLite, SQL joins and constraints, foreign keys, input validation, argparse, transactions, GPA calculation, unit testing, separating logic from interface
