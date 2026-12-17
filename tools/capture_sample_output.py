"""Regenerate docs/sample_output/*.txt by running the real programs.

    python tools/capture_sample_output.py

Each scenario rebuilds the database (main.py --reset) and feeds a scripted
answer sequence to main.py through stdin, then saves the console output.
WARNING: this resets playarena.db to the seed data.
"""

import os
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT_DIR = os.path.join(ROOT, "docs", "sample_output")

# file name -> lines typed into main.py (each list ends with "0" = Exit,
# except the EOF scenario which deliberately stops early)
SCENARIOS = {
    "01_add_student.txt": [
        "1", "Ravi Shankar", "ravi.s@example.com", "9876500099", "1999-05-20", "Chennai",   # valid adult
        "1", "Bad Phone", "bad.phone@example.com", "98765", # bad phone
        "1", "Tiny Tot", "tiny@example.com", "9876500100", "2023-03-01",                    # under 5
        "1", "Young Kid", "young@example.com", "9876500101", "2015-06-10", "Madurai", "", "",  # minor, no EC
        "1", "Young Kid", "young@example.com", "9876500101", "2015-06-10", "Madurai",
        "K. Parent", "9876500102",                                                          # minor with EC
        "1", "Copy Cat", "arjun.k@example.com", "9876500103", "2000-01-01", "Trichy",      # duplicate email
        "1", "Bad Date", "bad.date@example.com", "9876500104", "2010-02-30",                # invalid date
        "abc",                                                                              # bad menu choice
        "0",
    ],
    "02_view_students.txt": ["2", "0"],
    "03_update_student_phone.txt": [
        "3", "1", "9123456780",       # valid
        "3", "1", "91234-5678",       # bad phone
        "3", "one",                   # non-numeric id
        "3", "999",                   # unknown id
        "0",
    ],
    "04_delete_student.txt": [
        "4", "5", "no",               # cancelled
        "4", "5", "YES",              # deleted with cascade
        "4", "5",                     # already gone
        "4", "-3",                    # invalid id
        "0",
    ],
    "05_enroll_student.txt": [
        "5", "5", "3", "2000", "2",       # success: Rahul V -> Badminton, Rs.2000 UPI
        "5", "2", "3",                    # duplicate (Meera S already in batch 3) - fails before amount?
        "1000", "1",
        "5", "11", "6", "6500", "1",      # batch 6 is Full -> BatchFullError
        "5", "11", "4", "7000", "1",      # batch 4 Closed  -> BatchFullError
        "5", "5", "2", "5000", "1",       # batch 2 ended 2026-11-30 -> treated as closed
        "5", "6", "1", "lots",            # non-numeric amount
        "5", "6", "1", "0", "1",          # amount 0 -> CHECK fails on payment -> ROLLBACK
        "5", "6", "1", "3000", "Cheque",  # bad mode -> CHECK fails on payment -> ROLLBACK
        "5", "6", "1", "9000", "1",       # more than fee -> ROLLBACK
        "5", "6", "1", "3000", "3",       # success after the rollbacks (proves nothing was left behind)
        "0",
    ],
    "05b_enroll_until_batch_full.txt": [
        "5", "1", "5", "8000", "1",
        "5", "2", "5", "4000", "2",
        "5", "3", "5", "4000", "2",
        "5", "4", "5", "8000", "3",
        "5", "6", "5", "8000", "3",
        "5", "7", "5", "8000", "1",       # 6th of 6 -> batch becomes Full
        "5", "9", "5", "8000", "1",       # now rejected: full
        "0",
    ],
    "06_record_payment.txt": [
        "6", "3", "1000", "1",            # Kavin R partial payment
        "6", "3", "5000", "2",            # overpayment
        "6", "2", "100", "2",             # already fully paid
        "6", "5", "100", "1",             # cancelled enrollment
        "6", "3", "abc",                  # non-numeric
        "6", "3", "-50",                  # negative
        "6", "3", "500", "Cheque",        # bad mode
        "6", "3", "2000", "Card",         # clears the balance
        "6", "777",                       # unknown enrollment
        "0",
    ],
    "07_reports.txt": [
        "7", "1", "2", "3", "4", "3", "4", "", "5", "6", "7", "6", "7", "42", "7", "x", "9", "0",
        "0",
    ],
    "08_unknown_option_and_eof.txt": [
        "9", "", "hello",
        "1", "Half Way", "half@example.com",   # input ends here -> EOFError handled
    ],
}


def run(cmd, stdin_text=""):
    env = dict(os.environ, PYTHONIOENCODING="utf-8")
    result = subprocess.run(cmd, input=stdin_text, capture_output=True, text=True,
                            cwd=ROOT, env=env, encoding="utf-8")
    return result.stdout + (("\n[stderr]\n" + result.stderr) if result.stderr else "") \
        + f"\n[exit code {result.returncode}]\n"


def save(name, header, text):
    path = os.path.join(OUT_DIR, name)
    with open(path, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(header + "\n\n" + text)
    print(f"wrote {os.path.relpath(path, ROOT)}")


def main():
    os.makedirs(OUT_DIR, exist_ok=True)
    py = sys.executable
    for name, lines in SCENARIOS.items():
        stdin_text = "\n".join(lines) + "\n"
        out = run([py, "main.py", "--reset"], stdin_text)
        save(name, f"$ python main.py --reset   (stdin: {lines!r})", out)
    save("queries_output.txt", "$ python run_queries.py", run([py, "run_queries.py"]))
    save("constraint_demo.txt", "$ python run_queries.py --constraint-demo",
         run([py, "run_queries.py", "--constraint-demo"]))
    run([py, "main.py", "--reset"], "0\n")     # leave a clean seeded database behind


if __name__ == "__main__":
    main()
