"""Record which crew was sent where, and who decided it. Sending the same order twice has no effect."""
import sqlite3
from contextlib import contextmanager
from pathlib import Path

from storm.agents import audit


class DispatchLog:
    def __init__(self, path: Path | str):
        self.path = str(path)
        with self._change() as db:
            db.execute(
                "create table if not exists sent (storm text, job text, crew text, approved_by text, active integer default 1, "
                "primary key (storm, job, crew))"
            )
            db.execute("create unique index if not exists one_crew_per_job on sent (storm, job) where active")
            db.execute("create unique index if not exists one_job_per_crew on sent (storm, crew) where active")
            db.execute(audit.TABLE)

    @contextmanager
    def _change(self):
        """One change at a time. An error undoes all of it."""
        db = sqlite3.connect(self.path, timeout=10, isolation_level=None)
        try:
            db.execute("begin immediate")
            yield db
            db.execute("commit")
        finally:
            db.close()  # without a commit, this undoes the change

    def send(self, storm: str, job: str, crew: str, approved_by: str) -> bool:
        """Return False if this order was already sent."""
        with self._change() as db:
            if db.execute("select 1 from sent where storm=? and job=? and crew=? and active", (storm, job, crew)).fetchone():
                return False
            db.execute(
                "insert into sent (storm, job, crew, approved_by) values (?, ?, ?, ?) "
                "on conflict (storm, job, crew) do update set active = 1, approved_by = excluded.approved_by",
                (storm, job, crew, approved_by),
            )
            audit.add(db, storm, approved_by, "crew sent", {"job": job, "crew": crew})
            return True

    def release(self, storm: str, crew: str, by: str = "system"):
        """Free a crew's job, because the crew dropped out or the plan changed."""
        with self._change() as db:
            if db.execute("update sent set active = 0 where storm=? and crew=? and active", (storm, crew)).rowcount:
                audit.add(db, storm, by, "crew released", {"crew": crew})

    def record(self, storm: str, who: str, action: str, details: dict):
        with self._change() as db:
            audit.add(db, storm, who, action, details)

    def active(self, storm: str) -> dict[str, str]:
        db = sqlite3.connect(self.path, timeout=10)
        rows = db.execute("select job, crew from sent where storm=? and active", (storm,)).fetchall()
        db.close()
        return dict(rows)
