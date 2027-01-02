"""The LangGraph workflow: from alerts and reports to crews that a person approved.

Ordinary code finds the faults, checks each plan and sends the crews. Agents read, search, propose and write.
If the model fails, every step has a simpler fallback, so the work never stops.
"""
import operator
import re
from dataclasses import asdict, dataclass, field
from functools import wraps
from typing import Annotated, TypedDict

from langgraph.config import get_config
from langgraph.graph import END, START, StateGraph
from langgraph.types import Send, interrupt

from storm.agents.dispatch import DispatchLog
from storm.agents.field import has_power
from storm.agents.model import Model, ModelUnavailable, StandIn
from storm.agents.planning import Job, can_take, describe, make_jobs, plan_by_rules, problems_in
from storm.agents.schemas import ChangeRequest, Plan, PublicUpdate, ReportFacts, SearchQuestions, Steps
from storm.agents.procedures import load_passages
from storm.agents.sources import JOBS, check_sources, with_essentials
from storm.agents.tools import Tools
from storm.agents.world import World
from storm.finder import Suspect, find_by_checking
from storm.settings import Settings
from storm.trace import current_storm, span

class State(TypedDict, total=False):
    storm: str
    report: dict  # only inside a report reader
    by_rules: bool  # only inside a report reader: too many messages, so read this one without AI
    kind: str  # only inside a procedure finder
    facts: Annotated[list[dict], operator.add]
    jobs: list[dict]
    follow_ups: list[str]  # things only a person can do for a customer
    procedures: Annotated[list[dict], operator.add]
    plan: dict
    plan_problems: list[str]
    plan_attempts: int
    note: str  # what the dispatcher asked to change
    unavailable: list[str]
    decision: dict
    crew_report: dict  # job, crew, result and devices, when a crew reports back
    keep: bool  # crews that are already working stay where they are
    closed: list[dict]  # finished jobs, and how we know
    events: Annotated[list[dict], operator.add]  # the timeline. Code writes it, and never with a customer's words
    update: str
    fallbacks: Annotated[list[str], operator.add]


@dataclass
class Services:
    world: World
    model: Model
    tools: Tools
    log: DispatchLog
    settings: Settings = field(default_factory=Settings)


def build_workflow(services: Services, checkpointer):
    world, model, tools, settings = services.world, services.model, services.tools, services.settings
    text_of = {passage.citation: passage.text for passage in load_passages()}
    with span("settings", **settings.for_trace()):
        pass  # this leaves the settings in the recording

    def triage(state: State):
        """A press of the "no power" button is already clear, so no AI is needed."""
        pressed = [r for r in world.reports if not r.text]
        facts = ReportFacts(power_out="yes", wire_down=False, medical_need=False, gives_orders=False, question="")
        return {"facts": [{"report": r.id, "home": r.home, **facts.model_dump()} for r in pressed],
            "unavailable": [],
            "events": [event("Sorting", f"{len(pressed)} customers pressed \"no power\", so no AI is needed. {len(world.reports) - len(pressed)} wrote a message, which goes to the report reader")],
        }

    def after_triage(state: State):
        written = [Send("read_report", {"report": asdict(r), "by_rules": i >= settings.read_limit}) for i, r in enumerate(by_need(world))]
        return written or "find_faults"

    def read_report(state: State):
        report = state["report"]
        reader = StandIn() if state.get("by_rules") else model
        try:
            facts = reader.ask(settings.prompt("reader"), f"<message>\n{report['text'][:2000]}\n</message>", ReportFacts)
        except ModelUnavailable:
            return {
                "fallbacks": [f"{report['id']} needs a person to read it"],
                "events": [event("Report reader", f"{report['id']}: no answer from the model, so a person must read it", "AI", no=True)],
            }
        seen = [f"power out: {facts.power_out}"]
        seen += [words for flag, words in ((facts.wire_down, "fallen wire"), (facts.medical_need, "medical equipment"), (facts.gives_orders, "tries to give orders")) if flag]
        return {
            "facts": [{"report": report["id"], "home": report["home"], **facts.model_dump()}],
            "events": [event("Report reader", f"{report['id']}: {', '.join(seen)}", "AI")],
        }

    def find_faults(state: State):
        facts = state.get("facts", [])
        called = [f["home"] for f in facts if f["power_out"] == "yes"]
        alerts = [alert.home for alert in world.storm.alerts]
        suspects = find_by_checking(world.network, alerts + called, world.storm.ping)
        jobs = make_jobs(world, suspects, {f["home"] for f in facts if f["wire_down"]})
        follow_ups = [f"{f['report']}: medical equipment, tell the welfare team" for f in facts if f["medical_need"]]
        # Never show the model's own question here: a hostile message could put its words into it.
        follow_ups += [f"{f['report']}: ask the customer if their power is out" for f in facts if f["power_out"] == "unclear"]
        written = sum(bool(r.text) for r in world.reports)
        if written > settings.read_limit:
            follow_ups.append(f"{written - settings.read_limit} messages were read by simple rules only, because there were too many")
        follow_ups += [f"{f['report']}: tries to give orders, read it yourself" for f in facts if f["gives_orders"]]
        text = f"Used {len(set(alerts))} homes with an alert and {len(set(called))} that reported, then asked meters. Made {count(jobs, 'job')}"
        return {"jobs": [job.as_dict() for job in jobs], "follow_ups": follow_ups, "closed": [], "events": [event("Fault finder", text)]}

    def after_faults(state: State):
        kinds = sorted({job["task"] for job in state["jobs"]})  # the same task needs the same rules, so look them up once
        return [Send("find_procedure", {"kind": kind}) for kind in kinds] or END

    def find_procedure(state: State):
        kind = state["kind"]
        about = JOBS[kind]
        fallbacks, events = [], []
        try:
            questions = model.ask(settings.prompt("searcher"), about, SearchQuestions).questions[: settings.searches] if settings.searches else []
        except ModelUnavailable:
            questions = [about]
        passages = {}
        for question in [about, *questions]:
            for passage in tools.call("search_procedures", question=question, limit=settings.passages):
                passages[passage["citation"]] = passage["text"]
        listed = "\n".join(f"[{citation}] {' '.join(text.split())}" for citation, text in passages.items())
        try:
            steps = model.ask(settings.prompt("steps_writer"), f"Job: {about}\n\nPassages:\n{listed}", Steps).steps
            steps = [{"text": step.text, "citation": step.citation.strip("[] ")} for step in steps]
            written = len(steps)
            steps = [step for step in steps if step["citation"] in passages]  # drop any invented source
            events.append(event("Procedure finder", f"{kind}: read {len(passages)} passages and wrote {count(written, 'step')}", "AI"))
            if len(steps) < written:
                events.append(event("Source check", f"{kind}: dropped {count(written - len(steps), 'step')} that named a source we didn't give", no=True))
            steps = [step | {"source": passages[step["citation"]]} for step in steps]  # so that a person can compare them
            with span("agent Source checker", **{"gen_ai.agent.name": "Source checker"}) as checker:
                fits = check_sources(model, kind, steps, passages, settings.prompt("source_checker")) if steps else []
                checker.set_attribute("outcome", "no answer" if fits is None else "used")
            if fits is None:
                fallbacks.append(f"Nobody checked that the sources for '{kind}' fit the job")
            else:
                kept = [step for step, ok in zip(steps, fits) if ok]
                events.append(event("Source check", f"{kind}: {len(kept)} of {count(steps, 'step')} supported by the rule they name", "AI", no=len(kept) < len(steps)))
                steps = kept
        except ModelUnavailable:
            steps = []
        if not steps:
            fallbacks.append(f"Showing the rules for '{kind}' without a summary")
            steps = [{"text": text, "citation": citation, "source": text} for citation, text in list(passages.items())[:3]]
            events.append(event("Procedure finder", f"{kind}: no usable summary, so the rules themselves are shown"))
        complete = with_essentials(kind, steps, text_of)
        if added := sum(step.get("always", False) for step in complete):
            events.append(event("Step check", f"{kind}: put {count(added, 'step')} first that no such job may leave out"))
        return {"procedures": [{"kind": kind, "steps": complete}], "fallbacks": fallbacks, "events": events}

    def plan_crews(state: State):
        busy = services.log.active(state["storm"]) if state.get("keep") else {}
        jobs = [job for job in _jobs(state) if job.id not in busy]
        unavailable = set(state.get("unavailable", [])) | set(busy.values())
        attempts = state.get("plan_attempts", 0)
        if attempts < settings.plan_attempts:
            try:
                plan = model.ask(settings.prompt("planner"), _planning_request(state, jobs, unavailable), Plan)
                problems = problems_in(plan, jobs, world.crews, unavailable, by_request=bool(state.get("note")))
                events = [event("Crew planner", f"Proposed {count(plan.assignments, 'crew')} for {count(jobs, 'job')}, {len(plan.waiting)} waiting", "AI")]
                events.append(event("Plan check", f"Sent back: {'; '.join(told(problems))}", no=True) if problems else event("Plan check", "The plan follows every rule"))
                return {"plan": with_busy(plan, busy), "plan_problems": problems, "plan_attempts": attempts + 1, "events": events}
            except ModelUnavailable:
                pass
        plan = plan_by_rules(world, jobs, unavailable)
        fallbacks = ["Crews were planned by fixed rules"]
        if state.get("note"):
            fallbacks.append(f"Check that your change was applied: {state['note']}")
        events = [event("Crew planner", f"Fixed rules gave {count(plan.assignments, 'crew')} to {count(jobs, 'job')}, {len(plan.waiting)} waiting")]
        return {"plan": with_busy(plan, busy), "plan_problems": [], "fallbacks": fallbacks, "events": events}

    def with_busy(plan: Plan, busy: dict[str, str]) -> dict:
        working = [{"job": job, "crew": crew, "reason": "Already working there."} for job, crew in busy.items()]
        return {"assignments": working + plan.model_dump()["assignments"], "waiting": plan.waiting}

    def _planning_request(state, jobs, unavailable):
        parts = [describe(world, tools, jobs, unavailable)]
        if state.get("note"):
            parts += ["", f"The dispatcher asked for this change: {state['note']}"]
        if state.get("plan_problems"):
            parts += ["", "Your last plan broke these rules. Fix them:", *(f"- {p}" for p in state["plan_problems"])]
        return "\n".join(parts)

    def after_plan(state: State):
        return "plan_crews" if state["plan_problems"] else "approve"

    def approve(state: State):
        """Stop here until a person decides. The state is saved, so the wait can last days and survive a crash."""
        decision = interrupt({key: state[key] for key in ("plan", "jobs", "procedures", "follow_ups")})
        if decision["action"] == "approve" and "plan" in decision:  # the dispatcher edited the plan
            edited = Plan.model_validate(decision["plan"])
            problems = problems_in(edited, _jobs(state), world.crews, set(state.get("unavailable", [])), by_request=True)
            if problems:
                keep_record(state, decision, "edited plan refused", edited.model_dump(), problems=problems)
                raise ValueError("The edited plan breaks a rule: " + "; ".join(problems))
            keep_record(state, decision, "plan edited and approved", edited.model_dump())
            return {"decision": decision, "plan": edited.model_dump(), "note": "", "events": [event("Dispatcher", "Edited and approved the plan", "person")]}
        gone = set(state.get("unavailable", [])) | set(decision.get("unavailable", []))
        gone -= set(decision.get("available", []))  # a crew that was held back or lost can come back
        note = decision.get("note", "") if decision["action"] == "change" else ""
        action = {"approve": "plan approved", "change": "change asked", "stop": "plan stopped"}[decision["action"]]
        keep_record(state, decision, action, state["plan"], note=note, not_used=sorted(gone))
        said = {"approve": "Approved the plan", "change": "Asked for a change", "stop": "Stopped the plan"}[decision["action"]]
        return {
            "decision": decision, "unavailable": sorted(gone), "note": note, "plan_attempts": 0, "plan_problems": [],
            "events": [event("Dispatcher", said, "person", no=decision["action"] != "approve")],
        }  # fmt: skip

    def keep_record(state: State, decision: dict, action: str, plan: dict, **more):
        """Keep what the person decided together with what they saw."""
        steps = [{"kind": p["kind"], "step": s["text"], "citation": s["citation"]} for p in state["procedures"] for s in p["steps"]]
        services.log.record(state["storm"], decision["by"], action, {"plan": plan, "steps": steps, "warnings": state.get("fallbacks", []), **more})

    def read_change(state: State):
        """Turn "keep crew-2 back" into a rule that code enforces. The planner alone can't be trusted to obey it."""
        try:
            held = model.ask(settings.prompt("change_reader"), state["note"], ChangeRequest).do_not_use
        except ModelUnavailable:
            return {}
        named = crews_named(held, world.crews)
        events = [event("Change reader", f"Understood: don't use {', '.join(named) or 'no crew in particular'}. Code enforces it", "AI")]
        return {"unavailable": sorted(set(state["unavailable"]) | set(named)), "events": events}

    def after_decision(state: State):
        return {"approve": "send_crews", "change": "read_change" if state["note"] else "plan_crews", "stop": END}[state["decision"]["action"]]

    def send_crews(state: State):
        for crew in state.get("unavailable", []):
            services.log.release(state["storm"], crew, state["decision"]["by"])
        already = services.log.active(state["storm"])
        wanted = {a["job"]: a["crew"] for a in state["plan"]["assignments"]}
        for job, crew in already.items():
            if wanted.get(job) != crew:
                services.log.release(state["storm"], crew, state["decision"]["by"])
        for job, crew in wanted.items():
            services.log.send(state["storm"], job, crew, state["decision"]["by"])
        new = [crew for job, crew in wanted.items() if already.get(job) != crew]
        return {"events": [event("Sending", f"Sent {', '.join(new)}" if new else "No new crew to send")]}

    def write_update(state: State):
        homes = sum(job["homes"] for job in state["jobs"])
        sent = [job["task"] for job in state["jobs"] if job["id"] in {a["job"] for a in state["plan"]["assignments"]}]
        facts = f"Homes without power: {homes}\nCrews sent for: {', '.join(sent) or 'none yet'}"
        try:
            text = model.ask(settings.prompt("update_writer"), facts, PublicUpdate).text
            wrong = update_problems(text, homes)
            if not wrong:
                return {"update": text, "events": [event("Update writer", "Wrote the public update. It passed the checks", "AI")]}
            events = [event("Update check", f"Replaced the text: {'; '.join(wrong)}", no=True)]
        except ModelUnavailable:
            events = [event("Update writer", "No answer from the model, so a standard text is used", no=True)]
        text = f"About {homes} homes are without power. Crews are working on it. Stay away from fallen wires and report them to us."
        return {"update": text, "fallbacks": ["The public update is a standard text"], "events": events}

    def check_report(state: State):
        """A crew says it is done. Ask the meters before believing it, and look for faults that were hidden."""
        report, by = state["crew_report"], state["crew_report"]["crew"]
        jobs = {job.id: job for job in _jobs(state)}
        job = jobs.pop(report["job"])
        services.log.release(state["storm"], by, by)
        events, closed, again, new = [], list(state.get("closed", [])), False, []
        if report["result"] == "secured":
            how = "The patrol says the place is safe. No meter can confirm that"
        else:
            homes = world.network.homes[job.device]
            suspects = find_by_checking(world.network, sorted(homes), world.storm.ping)
            if report["result"] == "found":
                new = [Suspect((d,), world.network.homes[d], True) for d in report["devices"] if d in world.network.homes]
                how = f"The crew found {count(new, 'damaged device')}"
            else:
                # A silent meter can also be a broken meter. So ask the customers when only meters speak against the crew.
                silent = [s for s in suspects if not s.confirmed or homes <= s.homes]
                out = [s for s in silent if not all(has_power(world, home) for home in s.homes)]
                again = report["result"] == "repaired" and any(homes <= s.homes for s in out)
                new = [] if again else [s for s in suspects if s not in silent or s in out]
                answering = sum(world.storm.ping(home) for home in homes)
                how = f"{answering} of {count(homes, 'meter')} answer again" if report["result"] == "repaired" else "The crew found no damage"
                if silent:
                    asked = sum(len(s.homes) for s in silent)
                    how += f". Asked {count(asked, 'customer')} whose meter is silent: {count(out, 'place')} without power"
                if again:
                    how = f"{by} says it is repaired, but meters and customers say the power is still out. The job stays open"
        events.append(event("Repair check", f"{job.task}: {how}", no=again))
        if again:
            jobs[job.id] = job
        else:
            closed.append({"task": job.task, "homes": job.homes, "how": how})
        found = [j for j in make_jobs(world, new, set()) if j.id not in jobs]
        if found:
            names = ", ".join(f"{j.task} ({count(j.homes, 'home')})" for j in found)
            events.append(event("Fault finder", f"{count(found, 'job')} added: {names}"))
        services.log.record(state["storm"], "system", "job open again" if again else "job closed", {"job": job.id, "crew": by, "how": how})
        left = sorted([*jobs.values(), *found], key=lambda j: j.urgency)
        plan = {"assignments": [a for a in state["plan"]["assignments"] if a["job"] != job.id], "waiting": [j.id for j in left if j.id not in services.log.active(state["storm"])]}
        done = {} if left else {"update": "All repairs that we know of are finished. If your power is still out, please tell us."}
        return {
            "jobs": [j.as_dict() for j in left], "closed": closed, "plan": plan, "events": events, "crew_report": {}, "keep": True,
            "note": "", "plan_attempts": 0, "plan_problems": [], **done,
        }  # fmt: skip

    def after_report(state: State):
        """Plan again only if a free crew can take an open job."""
        busy = services.log.active(state["storm"])
        away = set(state.get("unavailable", [])) | set(busy.values())
        open_jobs = [job for job in _jobs(state) if job.id not in busy]
        if not any(can_take(crew, job, away) for job in open_jobs for crew in world.crews):
            return END
        known = {item["kind"] for item in state.get("procedures", [])}
        return [Send("find_procedure", {"kind": kind}) for kind in sorted({job.task for job in open_jobs} - known)] or "plan_crews"

    def begin(state: State):
        """Start here for a new storm, when a crew reports back, or when a crew drops out after it was sent."""
        if state.get("crew_report"):
            return "check_report"
        return "plan_crews" if state.get("jobs") and state.get("unavailable") else "triage"

    graph = StateGraph(State)
    for node in (triage, read_report, find_faults, find_procedure, plan_crews, approve, read_change, send_crews, write_update, check_report):
        graph.add_node(node.__name__, traced(node, settings.version()))
    graph.add_conditional_edges(START, begin, ["triage", "plan_crews", "check_report"])
    graph.add_conditional_edges("check_report", after_report, ["find_procedure", "plan_crews", END])
    graph.add_conditional_edges("triage", after_triage, ["read_report", "find_faults"])
    graph.add_edge("read_report", "find_faults")
    graph.add_conditional_edges("find_faults", after_faults, ["find_procedure", END])
    graph.add_edge("find_procedure", "plan_crews")
    graph.add_conditional_edges("plan_crews", after_plan, ["plan_crews", "approve"])
    graph.add_conditional_edges("approve", after_decision, ["send_crews", "read_change", "plan_crews", END])
    graph.add_edge("read_change", "plan_crews")
    graph.add_edge("send_crews", "write_update")
    graph.add_edge("write_update", END)
    return graph.compile(checkpointer=checkpointer)


AGENTS = {
    "read_report": "Report reader",
    "find_procedure": "Procedure finder",
    "plan_crews": "Crew planner",
    "read_change": "Change reader",
    "write_update": "Update writer",
}


def config_for(storm: str, settings: Settings) -> dict:
    return {"configurable": {"thread_id": storm}, "max_concurrency": settings.parallel}


def event(who: str, text: str, by: str = "code", no: bool = False) -> dict:
    """One line of the timeline. `no` marks a place where something was refused, replaced or sent back."""
    return {"who": who, "by": by, "text": text, "no": no}


def count(things, name: str) -> str:
    number = things if isinstance(things, int) else len(things)
    return f"{number} {name}{'' if number == 1 else 's'}"


def told(problems: list[str]) -> list[str]:
    """The same problems without names that the model made up."""
    made_up = ("is not a job", "is not a crew")
    return [next((f"It named something that {end}" for end in made_up if p.endswith(end)), p) for p in problems]


def traced(node, settings: str):
    @wraps(node)
    def run(state: State):
        agent = AGENTS.get(node.__name__)
        about = {"gen_ai.operation.name": "invoke_agent", "gen_ai.agent.name": agent} if agent else {}
        about["settings"] = settings  # so that storms can be grouped by their settings
        current_storm.set(get_config()["configurable"]["thread_id"])  # parallel steps get only their own report, not the storm's name
        with span(f"step {node.__name__}", **about) as current:
            result = node(state)
            if agent:
                # A fallback or a refused answer is not an error, so the trace must say it in another way.
                gave_up = result.get("fallbacks") or not result
                current.set_attribute("outcome", "fallback" if gave_up else "sent back" if result.get("plan_problems") else "used")
            return result

    return run


def by_need(world: World) -> list:
    """Written reports in reading order: each home's first message before anyone's second, and homes without power first."""
    seen, order = {}, []
    for report in world.reports:
        if report.text:
            seen[report.home] = seen.get(report.home, 0) + 1
            order.append((seen[report.home], world.storm.ping(report.home), len(order), report))
    return [report for *_, report in sorted(order, key=lambda item: item[:3])]


def crews_named(names: list[str], crews) -> list[str]:
    """Match names as people write them: "Crew 2", "crew-2" and "CREW2" are the same crew."""

    def plain(name):
        return re.sub(r"[^a-z0-9]", "", name.lower())

    wanted = {plain(name) for name in names}
    return sorted(crew.id for crew in crews if plain(crew.id) in wanted)


def _jobs(state: State) -> list[Job]:
    return [Job(**{**job, "critical": tuple(job["critical"])}) for job in state["jobs"]]


def update_problems(text: str, homes: int) -> list[str]:
    problems = []
    if re.search(r"\b(\d+|few|couple of|next)\s*(minutes?|hours?|days?)\b|\b\d{1,2}(:\d\d)?\s*(am|pm)\b|\b(tonight|tomorrow|soon|shortly|by (morning|noon|evening))\b", text, re.I):
        problems.append("It hints at when power will be back")
    if re.search(r"p1rlv|crew-\d|rdt\d|r:", text):
        problems.append("It names a device, crew or address")
    if re.search(r"https?:|www\.|@|\b\w+\.(com|org|net|info|example)\b", text, re.I):
        problems.append("It contains a link or an address")
    if set(re.findall(r"\d+", text.replace(",", ""))) - {str(homes)}:
        problems.append("It contains a number that isn't the number of homes, such as a phone number or a price")
    if str(homes) not in text.replace(",", ""):
        problems.append("It leaves out how many homes are affected")
    return problems
