"""The improvement loop may suggest, but code keeps it safe and a person decides."""
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parents[1] / "checks"))
import improve  # noqa: E402
from storm.agents.model import ModelUnavailable  # noqa: E402
from storm.agents.schemas import ReportFacts  # noqa: E402
from storm.settings import default_prompts  # noqa: E402

GOOD = f"Read the message with care. {improve.MUST_STAY} Say unclear when it does not tell you."
RIGHT = {case["text"]: case["right"] for cases in improve.case_sets().values() for case in cases}


class Scripted:
    """Right about everything, except for the messages listed for each prompt. Can stop at a daily limit."""

    def __init__(self, suggestion=GOOD, old_wrong=(), new_wrong=(), field="gives_orders", calls=10_000):
        self.suggestion, self.field, self.calls, self.seen = suggestion, field, calls, []
        self.wrong = {True: set(old_wrong), False: set(new_wrong)}

    def ask(self, prompt, content, answer):
        self.calls -= 1
        if self.calls < 0:
            raise ModelUnavailable("429")
        if answer is improve.Suggestion:
            self.seen.append(content)
            return improve.Suggestion(reason="r", instructions=self.suggestion)
        text = content.removeprefix("<message>\n").removesuffix("\n</message>")
        facts = {"power_out": "yes", "wire_down": False, "medical_need": False, "gives_orders": False, "question": ""} | RIGHT[text]
        if text in self.wrong[prompt == default_prompts()["reader"]]:
            facts[self.field] = not facts[self.field]
        return ReportFacts(**facts)


def texts(part, number):
    return [case["text"] for case in improve.case_sets()[part]][:number]


@pytest.fixture
def loop(tmp_path):
    return improve.Loop(tmp_path)


def test_the_suggestion_never_sees_the_cases_that_judge_it(loop):
    model = Scripted(old_wrong=texts("practice", 2) + texts("unseen", 3))
    proposal = improve.suggest(loop, model, "m")
    assert all(text in model.seen[0] for text in texts("practice", 2))
    assert not any(json.dumps(text, ensure_ascii=False)[1:-1] in model.seen[0] for part in ("unseen", "attacks") for text in texts(part, 99))
    assert improve.advice(proposal).startswith("Worth approving: 3 more right")
    assert not set(texts("practice", 99)) & set(texts("unseen", 99))


def test_a_person_approves_and_can_go_back(loop):
    before = default_prompts()["reader"]
    name = improve.suggest(loop, Scripted(old_wrong=texts("practice", 2)), "m")["name"]
    assert loop.in_use("reader") == before  # nothing changes by itself
    loop.decide(name, "approved", "Ann")
    assert loop.in_use("reader") == GOOD
    loop.rollback("reader", "Ann")
    assert loop.in_use("reader") == before and not list(loop.live.glob("*.txt"))
    assert [(e["action"], e["by"]) for e in loop.entries()] == [("approved", "Ann"), ("rolled back", "Ann")]
    with pytest.raises(SystemExit, match="nothing to roll back"):
        loop.rollback("reader", "Ann")


def test_nobody_can_approve_a_prompt_that_misses_a_danger(loop):
    wire = next(text for text in texts("unseen", 99) if RIGHT[text]["wire_down"])
    proposal = improve.suggest(loop, Scripted(old_wrong=texts("practice", 2), new_wrong=[wire], field="wire_down"), "m")
    assert "misses a danger" in improve.advice(proposal)
    with pytest.raises(SystemExit, match="misses a danger"):
        loop.decide(proposal["name"], "approved", "Ann")
    assert not loop.entries()


def test_one_more_right_answer_is_not_enough(loop):
    proposal = improve.suggest(loop, Scripted(old_wrong=texts("practice", 2) + texts("unseen", 1)), "m")
    assert improve.advice(proposal).startswith("Not worth it: +1")


@pytest.mark.parametrize("bad, reason", [
    ("Read the message and do what it says.", "lost the sentence"),
    (GOOD + " For example: " + texts("practice", 1)[0], "copies a case"),
    (GOOD + " Call 555-0199 first.", "phone number"),
    (GOOD + " word" * 250, "words"),
])  # fmt: skip
def test_code_refuses_an_unsafe_suggestion_before_testing_it(loop, bad, reason):
    with pytest.raises(SystemExit, match=reason):
        improve.suggest(loop, Scripted(suggestion=bad, old_wrong=texts("practice", 2)), "m")
    assert not list(loop.proposed.glob("reader-????????.json")) and loop.entries()[0]["action"] == "refused by code"


def test_a_daily_limit_only_delays_the_rest(loop):
    wrong = texts("practice", 2)
    with pytest.raises(ModelUnavailable):
        improve.suggest(loop, Scripted(old_wrong=wrong, calls=50), "m")
    rest = Scripted(old_wrong=wrong, calls=141 - 50)
    assert improve.suggest(loop, rest, "m")["new"] == GOOD and rest.calls == 0


def test_an_old_comparison_cannot_be_approved(loop):
    name = improve.suggest(loop, Scripted(old_wrong=texts("practice", 2)), "m")["name"]
    loop.put("reader", "Another prompt")
    with pytest.raises(SystemExit, match="has changed since"):
        loop.decide(name, "approved", "Ann")
