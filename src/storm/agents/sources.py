"""Check that each safety step is really supported by the rule it cites, and that the rule is about this kind of job."""
import re

from storm.agents.model import Model, ModelUnavailable
from storm.agents.schemas import SourceChecks

JOBS = {
    "make safe": "A wire has fallen in a public place. A patrol keeps people away until the line is isolated.",
    "inspect": "A fault is suspected but not confirmed. A patrol inspects the line and equipment from the ground.",
    "repair line": "A line crew repairs a broken overhead distribution line or a blown fuse.",
    "replace transformer": "A transformer crew replaces a damaged pole-mounted distribution transformer.",
}

CHECKER = """You check safety steps written for a power grid crew. For each numbered step, decide if its source fits.
It fits only if both are true:
1. The source says what the step says. A step that changes, reverses or goes beyond the source doesn't fit.
   Compare the order of actions closely: "A before B" and "B before A" are opposites.
2. The source is about the same kind of equipment and work as the job. Watch for look-alikes, such as a current transformer
   (a measuring device) and a distribution transformer, or a test laboratory and a line in the street.
Judge each step on its own. Give the reason first, in one short sentence, then the decision."""


def check_sources(model: Model, kind: str, steps: list[dict], passages: dict[str, str]) -> list[bool] | None:
    """Return one decision per step, or None if the check could not be made."""
    return check_many(model, [step | {"kind": kind} for step in steps], passages)


def check_many(model: Model, steps: list[dict], passages: dict[str, str]) -> list[bool] | None:
    """The same for steps from different kinds of job, in one call."""
    listed = "\n\n".join(
        f"{i}. Job: {JOBS[step['kind']]}\n   Step: {step['text']}\n   Source {step['citation']}: {' '.join(passages[step['citation']].split())}"
        for i, step in enumerate(steps, 1)
    )
    try:
        checks = model.ask(CHECKER, listed, SourceChecks).checks
    except ModelUnavailable:
        return None
    decisions = {check.number: check.fits for check in checks}
    return [decisions.get(i, False) for i in range(1, len(steps) + 1)]


OTHER_WORK = re.compile(r"current transformer|capacitor|boiler|under test|enclosed space|microwave|chlorine", re.IGNORECASE)


def fits_by_rules(source: str) -> bool:
    """The stand-in's check: reject sources that name equipment or work these crews never deal with."""
    return not OTHER_WORK.search(source)
