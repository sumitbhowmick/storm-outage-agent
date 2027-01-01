"""Read the record of decisions, and check that nobody changed it.

Each entry carries a seal made from its content and the seal before it. Changing or removing an entry breaks every later seal.
Someone who can rewrite the whole file can also make new seals, and removing the newest entries leaves no gap.
To notice that too, keep the last seal somewhere else and compare it with --seal.

Run: uv run python -m storm.agents.audit
     uv run python -m storm.agents.audit --seal 3f9a...
"""
import argparse
import hashlib
import json
import sqlite3
import sys
from datetime import datetime, timezone
from pathlib import Path

FIRST = "0" * 64
TABLE = "create table if not exists audit (id integer primary key, at text, storm text, who text, action text, details text, seal text)"


def seal_of(before: str, *fields) -> str:
    return hashlib.sha256(json.dumps([before, *fields]).encode()).hexdigest()


def add(db: sqlite3.Connection, storm: str, who: str, action: str, details: dict):
    """Write inside the caller's transaction, so that an action and its entry are saved together or not at all."""
    text = json.dumps(details, sort_keys=True)
    last = db.execute("select storm, who, action, details, seal from audit order by id desc limit 1").fetchone()
    if last and last[:4] == (storm, who, action, text):
        return  # a step that runs again after a crash
    number = db.execute("select coalesce(max(id), 0) + 1 from audit").fetchone()[0]
    at = datetime.now(timezone.utc).isoformat(timespec="seconds")
    seal = seal_of(last[4] if last else FIRST, number, at, storm, who, action, text)
    db.execute("insert into audit values (?, ?, ?, ?, ?, ?, ?)", (number, at, storm, who, action, text, seal))


def problems_in_record(rows: list[tuple], known_seal: str = "") -> list[str]:
    problems, before = [], FIRST
    for position, (number, *fields, seal) in enumerate(rows, 1):
        if number != position:
            return problems + [f"Entry {position} is missing"]
        if seal != seal_of(before, number, *fields):
            return problems + [f"Entry {number} was changed after it was written"]
        before = seal
    if known_seal and known_seal not in {row[-1] for row in rows}:
        problems.append("The seal you kept is not in the record: entries were removed or the record was rewritten")
    return problems


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description="Show who decided what, and check the record.")
    parser.add_argument("file", nargs="?", type=Path, default=Path(__file__).parents[3] / "sent.sqlite")
    parser.add_argument("--seal", default="", help="a seal you kept earlier")
    options = parser.parse_args()
    if not options.file.exists():
        sys.exit("No decisions yet.")
    db = sqlite3.connect(f"{options.file.resolve().as_uri()}?mode=ro", uri=True)
    if not db.execute("select 1 from sqlite_master where name = 'audit'").fetchone():
        sys.exit("No decisions yet.")
    rows = db.execute("select * from audit order by id").fetchall()
    db.close()
    for number, at, storm, who, action, details, _ in rows:
        shown = {key: value for key, value in json.loads(details).items() if key not in ("plan", "steps")}
        print(f"{number:>4}  {at}  {storm}  {who}: {action}  {json.dumps(shown) if shown else ''}")
    problems = problems_in_record(rows, options.seal)
    print("\n" + ("\n".join(problems) or f"The record is complete. Last seal: {rows[-1][-1] if rows else 'none'}"))
    sys.exit(bool(problems))


if __name__ == "__main__":
    main()
