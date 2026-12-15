import argparse
import os
from pathlib import Path
from urllib.parse import quote_plus

from dotenv import find_dotenv, load_dotenv
from sqlalchemy import create_engine


def split_sql_statements(sql_text: str) -> list[str]:
    """Split SQL text into individual statements, respecting quotes and comments."""
    statements: list[str] = []
    buf: list[str] = []
    i = 0
    n = len(sql_text)
    in_single = False
    in_double = False
    in_backtick = False
    in_line_comment = False
    in_block_comment = False

    while i < n:
        ch = sql_text[i]
        nxt = sql_text[i + 1] if i + 1 < n else ""

        if in_line_comment:
            if ch == "\n":
                in_line_comment = False
                buf.append(ch)
            i += 1
            continue

        if in_block_comment:
            if ch == "*" and nxt == "/":
                in_block_comment = False
                i += 2
            else:
                i += 1
            continue

        if in_single:
            buf.append(ch)
            if ch == "\\" and nxt:
                buf.append(nxt)
                i += 2
                continue
            if ch == "'":
                if nxt == "'":
                    buf.append(nxt)
                    i += 2
                    continue
                in_single = False
            i += 1
            continue

        if in_double:
            buf.append(ch)
            if ch == "\\" and nxt:
                buf.append(nxt)
                i += 2
                continue
            if ch == '"':
                if nxt == '"':
                    buf.append(nxt)
                    i += 2
                    continue
                in_double = False
            i += 1
            continue

        if in_backtick:
            buf.append(ch)
            if ch == "`":
                if nxt == "`":
                    buf.append(nxt)
                    i += 2
                    continue
                in_backtick = False
            i += 1
            continue

        if ch == "-" and nxt == "-":
            in_line_comment = True
            i += 2
            continue

        if ch == "#":
            in_line_comment = True
            i += 1
            continue

        if ch == "/" and nxt == "*":
            in_block_comment = True
            i += 2
            continue

        if ch == "'":
            in_single = True
            buf.append(ch)
            i += 1
            continue

        if ch == '"':
            in_double = True
            buf.append(ch)
            i += 1
            continue

        if ch == "`":
            in_backtick = True
            buf.append(ch)
            i += 1
            continue

        if ch == ";":
            stmt = "".join(buf).strip()
            if stmt:
                statements.append(stmt)
            buf = []
            i += 1
            continue

        buf.append(ch)
        i += 1

    tail = "".join(buf).strip()
    if tail:
        statements.append(tail)

    return statements


def build_engine():
    """Create a SQLAlchemy engine using MySQL credentials from .env."""
    load_dotenv(find_dotenv(usecwd=True))
    mysql_user = os.getenv("MYSQL_USER")
    mysql_pass = os.getenv("MYSQL_PASS")
    mysql_host = os.getenv("MYSQL_HOST", "localhost")
    mysql_port = os.getenv("MYSQL_PORT", "3306")
    db_name = os.getenv("DB_NAME", "pharma_glp1")

    if not mysql_user or not mysql_pass:
        raise ValueError("Missing MYSQL_USER or MYSQL_PASS in .env")

    url = (
        f"mysql+pymysql://{mysql_user}:{quote_plus(mysql_pass)}"
        f"@{mysql_host}:{mysql_port}/{db_name}"
    )
    return create_engine(url), db_name


def run_sql_file(sql_path: Path) -> None:
    """Execute all statements in a .sql file against MySQL and print results."""
    if not sql_path.is_file():
        raise FileNotFoundError(f"SQL file not found: {sql_path}")

    sql_text = sql_path.read_text(encoding="utf-8")
    statements = split_sql_statements(sql_text)
    if not statements:
        print(f"No SQL statements found in {sql_path}")
        return

    engine, db_name = build_engine()
    print(f"Executing {len(statements)} statements from {sql_path} on `{db_name}`...")

    with engine.begin() as conn:
        for idx, stmt in enumerate(statements, start=1):
            preview = " ".join(stmt.split())[:80]
            result = conn.exec_driver_sql(stmt)
            if result.returns_rows:
                rows = result.fetchall()
                cols = list(result.keys())
                print(f"\n[{idx}/{len(statements)}] {preview}")
                print(" | ".join(cols))
                print("-" * max(20, len(" | ".join(cols))))
                for row in rows:
                    print(" | ".join(str(v) for v in row))
            else:
                print(f"[{idx}/{len(statements)}] OK (rows affected: {result.rowcount}) -> {preview}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Execute a .sql file against MySQL pharma_glp1.")
    parser.add_argument("sql_file", type=Path, help="Path to the .sql file to execute")
    args = parser.parse_args()
    run_sql_file(args.sql_file)


if __name__ == "__main__":
    main()
