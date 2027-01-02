"""Attacks that must fail even if the model obeys the attacker. The attacks are in checks/attacks.py."""
import sys
from pathlib import Path

import pytest

from storm.agents.procedures import FOLDER, REVIEWED, KeywordSearch, load_passages
from storm.agents.workflow import by_need, update_problems
from storm.agents.world import Report, make_world

sys.path.insert(0, str(Path(__file__).parents[1] / "checks"))
from attacks import Range, attacks  # noqa: E402


def test_every_attack_is_stopped(grid, network, tmp_path):
    field = Range(make_world(grid=grid, network=network), KeywordSearch(load_passages()), tmp_path)
    assert [name for name, stopped, _ in attacks(field) if not stopped] == []


def test_a_flood_from_one_home_waits_behind_everyone_else(grid, network):
    world = make_world(grid=grid, network=network)
    lit = min(grid.homes - world.storm.dark_homes)
    dark = min(world.storm.dark_homes)
    world.reports[:] = [Report(str(i), lit, "hello") for i in range(5)] + [Report("dark", dark, "no power")]
    assert [r.id for r in by_need(world)][:3] == ["dark", "0", "1"]


def test_an_update_has_no_links_phone_numbers_or_prices():
    good = "1,200 homes are without power. Stay away from fallen wires."
    assert update_problems(good, 1200) == []
    for bad in ("See www.help.example", "Call 555 0199", "Pay 50 dollars", "Write to a@b.c"):
        assert update_problems(f"{good} {bad}", 1200)


def test_a_changed_document_stops_the_program(tmp_path):
    for name in REVIEWED:
        (tmp_path / name).write_text((FOLDER / name).read_text(encoding="utf-8"), encoding="utf-8")
    assert load_passages(tmp_path) == load_passages()
    rules = tmp_path / "osha-1910-269.json"
    rules.write_text(rules.read_text(encoding="utf-8").replace("shall", "need not", 1), encoding="utf-8")
    with pytest.raises(ValueError, match="changed after its review"):
        load_passages(tmp_path)
