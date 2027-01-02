from dataclasses import replace

import pytest

from storm import settings as module
from storm.settings import Settings, change, default_prompts, load_settings


def test_the_file_matches_the_defaults():
    """Except for the prompts, because approved prompts live in a folder of their own."""
    assert replace(load_settings(), prompts="") == Settings()


def test_the_environment_wins_over_the_file(tmp_path, monkeypatch):
    file = tmp_path / "settings.toml"
    file.write_text("passages = 6\ntries = 2")
    monkeypatch.setenv("STORM_PASSAGES", "8")
    found = load_settings(file)
    assert (found.passages, found.tries) == (8, 2)
    assert found.version() != Settings().version()


@pytest.mark.parametrize("wrong", [{"pasages": 4}, {"passages": 0}, {"passages": "many"}, {"prompts": "no-such-folder"}])
def test_a_wrong_setting_stops_the_program(wrong):
    with pytest.raises(ValueError):
        change(Settings(), wrong)


def test_a_changed_prompt_gives_another_version(tmp_path, monkeypatch):
    monkeypatch.setattr(module, "ROOT", tmp_path)
    (tmp_path / "mine").mkdir()
    (tmp_path / "mine/planner.txt").write_text("Plan well.")
    mine = Settings(prompts="mine")
    assert mine.prompt("planner") == "Plan well." and mine.prompt("reader") == default_prompts()["reader"]
    first = mine.version()
    (tmp_path / "mine/planner.txt").write_text("Plan better.")
    assert mine.version() != first
    (tmp_path / "mine/planer.txt").write_text("A name with a mistake.")
    with pytest.raises(ValueError, match="planer"):
        Settings(prompts="mine")
