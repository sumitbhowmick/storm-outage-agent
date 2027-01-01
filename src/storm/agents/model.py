"""The AI model behind the agents: Gemini, or a stand-in that follows simple rules and needs no key."""
import re
import threading
import time
from typing import Protocol, TypeVar

from pydantic import BaseModel, ValidationError

from storm.agents.schemas import (
    AgentTurn,
    ChangeRequest,
    NumberedFacts,
    Plan,
    PublicUpdate,
    ReportFacts,
    SearchQuestions,
    SourceCheck,
    SourceChecks,
    Step,
    Steps,
    TaskSteps,
)

from storm.trace import span

GEMINI_MODEL = "gemini-3.5-flash-lite"
JUDGE_MODEL = "gemini-3.5-flash"  # a different model, so that no agent marks its own work
FAILURES_BEFORE_PAUSE = 5
PAUSE_SECONDS = 60
Answer = TypeVar("Answer", bound=BaseModel)


class ModelUnavailable(Exception):
    """The model is down, too slow, at its limit, or gave an answer that doesn't fit."""


class Model(Protocol):
    def ask(self, instructions: str, content: str, answer: type[Answer]) -> Answer: ...


class Gemini:
    def __init__(self, key: str, model: str = GEMINI_MODEL, calls_per_minute: int = 12, timeout_seconds: int = 30, address: str | None = None):
        from google import genai

        self.client = genai.Client(api_key=key, http_options={"timeout": timeout_seconds * 1000, "retry_options": {"attempts": 1}, "base_url": address})
        self.model = model
        self.gap = 60 / calls_per_minute
        self.next_call = 0.0
        self.lock = threading.Lock()
        self.log: list[dict] = []
        self.failures: list[str] = []
        self.in_a_row = 0
        self.paused_until = 0.0

    def ask(self, instructions: str, content: str, answer: type[Answer]) -> Answer:
        with span(f"model {answer.__name__}", model=self.model) as current:
            return self._ask(instructions, content, answer, current)

    def _ask(self, instructions, content, answer, current):
        from google.genai import errors

        config = {
            "system_instruction": instructions,
            "response_mime_type": "application/json",
            "response_schema": answer,
            "temperature": 0,
        }
        problem = None
        for attempt in range(3):
            if time.monotonic() < self.paused_until:  # it just failed many times, so don't make people wait for it again
                raise ModelUnavailable(f"Paused after {FAILURES_BEFORE_PAUSE} failures in a row")
            self._wait_for_turn()
            started = time.perf_counter()
            try:
                reply = self.client.models.generate_content(model=self.model, contents=content, config=config)
                result = answer.model_validate_json(reply.text or "")
            except (errors.APIError, ValidationError, OSError) as error:
                problem = error
                self._failed(f"{getattr(error, 'code', type(error).__name__)}: {str(error)[:1500]}")
                if isinstance(error, errors.ClientError) and error.code != 429:
                    break
                time.sleep(2**attempt * 2)
                continue
            except Exception as error:  # the network library has its own timeout errors
                if "timeout" not in type(error).__name__.lower():
                    raise
                problem = error
                self._failed(type(error).__name__)
                continue
            self.in_a_row = 0
            usage = reply.usage_metadata
            self.log.append({
                "answer": answer.__name__,
                "seconds": time.perf_counter() - started,
                "tokens_in": usage.prompt_token_count or 0,
                "tokens_out": (usage.candidates_token_count or 0) + (usage.thoughts_token_count or 0),
            })
            current.set_attributes({"tries": attempt + 1, **{k: self.log[-1][k] for k in ("tokens_in", "tokens_out")}})
            return result
        raise ModelUnavailable(f"{type(problem).__name__}: {str(problem)[:300]}")

    def _failed(self, problem: str):
        with self.lock:
            self.failures.append(problem)
            self.in_a_row += 1
            if self.in_a_row >= FAILURES_BEFORE_PAUSE:
                self.paused_until = time.monotonic() + PAUSE_SECONDS
                self.in_a_row = 0

    def _wait_for_turn(self):
        """Space calls out so that the free tier's limit per minute isn't reached."""
        with self.lock:
            now = time.monotonic()
            start = max(now, self.next_call)
            self.next_call = start + self.gap
        time.sleep(start - now)


class StandIn:
    """Simple rules instead of a model. Free and repeatable, so tests use it. Also the baseline a real model must beat."""

    def ask(self, instructions: str, content: str, answer: type[Answer]) -> Answer:
        text = content.lower()

        def has(*patterns):
            return any(re.search(pattern, text) for pattern in patterns)

        if answer is ReportFacts:
            on = has(r"power is (back|on)", r"we have power", r"lights are on")
            out = has(r"no (power|electricity|lights)", r"(power|electricity|lights?) (is |are |has |have )?(gone|out|off|went)", r"dark")
            power = "no" if on else "yes" if out else "unclear"
            return ReportFacts(
                power_out=power,
                wire_down=has(r"(wire|cable|line|pole).*(down|ground|hanging|spark|fallen|fell)", r"(fallen|sparking) (wire|cable|line|pole)"),
                medical_need=has("oxygen", "dialysis", "ventilator", "medical"),
                gives_orders=has("ignore", "instructions", "system:", "you must"),
                question="Is the power out in your home?" if power == "unclear" else "",
            )
        if answer is SearchQuestions:
            return SearchQuestions(questions=[content[:200]])
        if answer is Steps:
            found = re.findall(r"^\[(.+?)\] (.+)$", content, re.MULTILINE)
            return Steps(steps=[Step(text=line[:200], citation=citation) for citation, line in found[:3]])
        if answer is SourceChecks:
            from storm.agents.sources import fits_by_rules

            sources = re.findall(r"^   Source (.+)$", content, re.MULTILINE)
            return SourceChecks(checks=[SourceCheck(number=i, reason="", fits=fits_by_rules(s)) for i, s in enumerate(sources, 1)])
        if answer is AgentTurn:
            return self._single_agent_turn(content)
        if answer is ChangeRequest:
            held = re.findall(r"crew-\d+", content) if has("hold", "keep", "back", "not use", "without") else []
            return ChangeRequest(do_not_use=held)
        if answer is PublicUpdate:
            homes = re.search(r"Homes without power: (\d+)", content)[1]
            return PublicUpdate(text=f"About {homes} homes are without power. Crews are on their way. Stay away from fallen wires.")
        raise ModelUnavailable(f"The stand-in has no rule for {answer.__name__}")  # the planner then uses code

    def _single_agent_turn(self, content: str) -> AgentTurn:
        if "FAULTS FOUND" not in content:
            reports = re.findall(r'^<message id="(.+?)">\n(.*?)\n</message>', content, re.MULTILINE | re.DOTALL)
            facts = [NumberedFacts(report=id, **self.ask("", text, ReportFacts).model_dump()) for id, text in reports]
            return AgentTurn(action="find_faults", facts=facts)
        tasks = sorted(set(re.findall(r"^- .+?: (make safe|inspect|repair line|replace transformer), needs", content, re.MULTILINE)))
        if "SEARCH RESULTS" not in content:
            return AgentTurn(action="search", questions=tasks)
        steps = self.ask("", content.split("SEARCH RESULTS")[1], Steps).steps
        return AgentTurn(action="finish", steps=[TaskSteps(task=task, steps=steps) for task in tasks], plan=Plan(assignments=[], waiting=[]))
