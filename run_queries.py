"""Run every statement in queries.sql and print the results as tables.

    python run_queries.py                    # fresh in-memory DB from schema.sql + seed.sql
    python run_queries.py --db               # run against playarena.db (UPDATE/DELETE persist!)
    python run_queries.py --constraint-demo  # run the deliberately failing INSERT from schema.sql
"""

import argparse
import os
import sqlite3
import sys

from app import db

QUERIES_PATH = os.path.join(db.BASE_DIR, "queries.sql")


def split_statements(sql_text):
    """Yield (comment_header, statement) pairs using sqlite3.complete_statement."""
    header, buffer = [], ""
    for line in sql_text.splitlines():
        stripped = line.strip()
        if not buffer and stripped.startswith("--"):
            text = stripped.lstrip("-").strip()
            if text:
                header.append(text)
            continue
        if not buffer and not stripped:
            continue
        buffer += line + "\n"
        if sqlite3.complete_statement(buffer):
            yield header, buffer.strip()
            header, buffer = [], ""


def print_table(cursor):
    cols = [d[0] for d in cursor.description]
    rows = [["" if v is None else str(v) for v in row] for row in cursor.fetchall()]
    widths = [max([len(c)] + [len(r[i]) for r in rows]) for i, c in enumerate(cols)]
    line = "  ".join(c.ljust(w) for c, w in zip(cols, widths))
    print(line)
    print("  ".join("-" * w for w in widths))
    for r in rows:
        print("  ".join(v.ljust(w) for v, w in zip(r, widths)))
    print(f"({len(rows)} row(s))")


def run_queries(conn):
    with open(QUERIES_PATH, encoding="utf-8") as fh:
        text = fh.read()
    for header, stmt in split_statements(text):
        title = next((h for h in header if h.startswith(("Query", "Report"))), "Statement")
        print("=" * 70)
        print(title)
        print("=" * 70)
        try:
            cur = conn.execute(stmt)
        except sqlite3.Error as exc:
            print(f"ERROR: {type(exc).__name__}: {exc}")
            continue
        if cur.description:
            print_table(cur)
        else:
            print(f"{cur.rowcount} row(s) affected")
        print()


def constraint_demo():
    with open(db.SCHEMA_PATH, encoding="utf-8") as fh:
        text = fh.read()
    block = text.split("-- DEMO-START", 1)[1].split("-- DEMO-END", 1)[0]
    stmt = "\n".join(l.strip()[2:].strip() for l in block.strip().splitlines())
    conn = db.get_connection(":memory:")
    db.build_database(conn)
    print("Running deliberately failing statement from schema.sql:")
    print(stmt)
    try:
        conn.execute(stmt)
    except sqlite3.IntegrityError as exc:
        print(f"\nsqlite3.IntegrityError: {exc}")
        print("Batch rows with capacity 40:",
              conn.execute("SELECT COUNT(*) FROM batch WHERE capacity = 40").fetchone()[0])
        return 0
    print("Unexpected: the INSERT succeeded!")
    return 1


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--db", action="store_true", help="use playarena.db instead of a fresh in-memory copy")
    parser.add_argument("--constraint-demo", action="store_true")
    args = parser.parse_args()
    if args.constraint_demo:
        return constraint_demo()
    if args.db:
        db.init_db()
        conn = db.get_connection()
        print(f"Running queries.sql against {db.DB_PATH}\n")
    else:
        conn = db.get_connection(":memory:")
        db.build_database(conn)
        print("Running queries.sql against a fresh in-memory database (schema.sql + seed.sql)\n")
    try:
        run_queries(conn)
    finally:
        conn.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
