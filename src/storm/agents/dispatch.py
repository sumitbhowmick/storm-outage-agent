"""Record which crew was sent where. Sending the same order twice has no effect."""
import sqlite3
from pathlib import Path


class DispatchLog:
    def __init__(self, path: Path | str):
        self.path = str(path)
        with self._open() as db:
            db.execute(
                "create table if not exists sent (storm text, job text, crew text, approved_by text, active integer default 1, "
                "primary key (storm, job, crew))"
            )
            db.execute("create unique index if not exists one_crew_per_job on sent (storm, job) where active")
            db.execute("create unique index if not exists one_job_per_crew on sent (storm, crew) where active")
        db.close()

    def _open(self):
        return sqlite3.connect(self.path, timeout=10)

    def send(self, storm: str, job: str, crew: str, approved_by: str) -> bool:
        """Return False if this order was already sent."""
        db = self._open()
        try:
            with db:
                repeated = db.execute("select 1 from sent where storm=? and job=? and crew=? and active", (storm, job, crew)).fetchone()
                if not repeated:
                    db.execute("insert into sent (storm, job, crew, approved_by) values (?, ?, ?, ?)", (storm, job, crew, approved_by))
                return not repeated
        finally:
            db.close()

    def release(self, storm: str, crew: str):
        """Free a crew's job, because the crew dropped out."""
        db = self._open()
        with db:
            db.execute("update sent set active = 0 where storm=? and crew=?", (storm, crew))
        db.close()

    def active(self, storm: str) -> dict[str, str]:
        db = self._open()
        rows = db.execute("select job, crew from sent where storm=? and active", (storm,)).fetchall()
        db.close()
        return dict(rows)
