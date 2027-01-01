import sqlite3

import pytest

from storm.agents.audit import problems_in_record
from storm.agents.dispatch import DispatchLog


@pytest.fixture
def log(tmp_path):
    log = DispatchLog(tmp_path / "sent.sqlite")
    log.record("s", "Ana", "plan approved", {"plan": {}})
    log.send("s", "job-1", "crew-1", "Ana")
    log.release("s", "crew-1", "Ana")
    return log


def rows(log):
    db = sqlite3.connect(log.path)
    found = db.execute("select * from audit order by id").fetchall()
    db.close()
    return found


def change(log, statement):
    db = sqlite3.connect(log.path)
    with db:
        db.execute(statement)
    db.close()


def test_every_action_has_an_entry_in_order(log):
    assert [(row[3], row[4]) for row in rows(log)] == [("Ana", "plan approved"), ("Ana", "crew sent"), ("Ana", "crew released")]
    assert problems_in_record(rows(log)) == []


def test_repeating_a_step_after_a_crash_adds_nothing(log):
    log.release("s", "crew-1", "Ana")
    log.record("s", "Ana", "plan stopped", {})
    log.record("s", "Ana", "plan stopped", {})
    assert len(rows(log)) == 4


@pytest.mark.parametrize(
    "statement", ["update audit set who = 'Ben' where id = 1", "update audit set at = '2020' where id = 3", "delete from audit where id = 2", "delete from audit where id = 1"]
)
def test_a_changed_record_is_noticed(log, statement):
    change(log, statement)
    assert problems_in_record(rows(log))


def test_removing_the_newest_entries_is_noticed_only_with_a_kept_seal(log):
    kept = rows(log)[-1][-1]
    change(log, "delete from audit where id = 3")
    assert problems_in_record(rows(log)) == []
    assert problems_in_record(rows(log), kept)


def test_a_crew_is_not_sent_if_the_entry_cannot_be_written(log):
    change(log, "drop table audit")
    with pytest.raises(sqlite3.OperationalError):
        log.send("s", "job-2", "crew-2", "Ana")
    assert log.active("s") == {}


def test_a_crew_can_return_to_its_first_job(log):
    assert log.send("s", "job-1", "crew-1", "Ana")
    assert log.active("s") == {"job-1": "crew-1"}
