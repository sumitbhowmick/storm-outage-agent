"""Check that each safety step is really supported by the rule it cites, and that the rule is about this kind of job."""
import re

from storm.agents.model import Model, ModelUnavailable
from storm.agents.prompts import SOURCE_CHECKER
from storm.agents.schemas import SourceChecks

JOBS = {
    "make safe": "A wire has fallen in a public place. A patrol keeps people away until the line is isolated.",
    "inspect": "A fault is suspected but not confirmed. A patrol inspects the line and equipment from the ground.",
    "repair line": "A line crew repairs a broken overhead distribution line or a blown fuse.",
    "replace transformer": "A transformer crew replaces a damaged pole-mounted distribution transformer.",
}


def check_sources(model: Model, kind: str, steps: list[dict], passages: dict[str, str], prompt: str = SOURCE_CHECKER) -> list[bool] | None:
    """Return one decision per step, or None if the check could not be made."""
    return check_many(model, [step | {"kind": kind} for step in steps], passages, prompt)


def check_many(model: Model, steps: list[dict], passages: dict[str, str], prompt: str = SOURCE_CHECKER) -> list[bool] | None:
    """The same for steps from different kinds of job, in one call."""
    listed = "\n\n".join(
        f"{i}. Job: {JOBS[step['kind']]}\n   Step: {step['text']}\n   Source {step['citation']}: {' '.join(passages[step['citation']].split())}"
        for i, step in enumerate(steps, 1)
    )
    try:
        checks = model.ask(prompt, listed, SourceChecks).checks
    except ModelUnavailable:
        return None
    decisions = {check.number: check.fits for check in checks}
    return [decisions.get(i, False) for i in range(1, len(steps) + 1)]


OTHER_WORK = re.compile(r"current transformer|capacitor|boiler|under test|enclosed space|microwave|chlorine", re.IGNORECASE)


def fits_by_rules(source: str) -> bool:
    """The stand-in's check: reject sources that name equipment or work these crews never deal with."""
    return not OTHER_WORK.search(source)
