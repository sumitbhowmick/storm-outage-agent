"""One agent that does everything in one conversation. Built only to compare it with the four agents.

It has the same tools, the same model, the same rules in code and the same check on sources, so that the design is the only
difference.
"""
from storm.agents.model import Model, ModelUnavailable
from storm.agents.planning import describe, make_jobs, plan_by_rules, problems_in
from storm.agents.prompts import PLANNER, READER, STEPS_WRITER
from storm.agents.schemas import AgentTurn, ReportFacts
from storm.agents.sources import JOBS, check_sources
from storm.agents.tools import Tools
from storm.agents.world import World
from storm.finder import find_by_checking
from storm.settings import Settings

MAX_TURNS = 6

SINGLE = f"""You run storm response for an electricity company. Work in turns, one action each:
1. find_faults: first read every customer report and give its facts. You then get the list of jobs and crews.
2. search: search the safety rules and the storm plan, in the wording of a safety regulation. You may search twice.
3. finish: give the safety steps for each kind of task in the job list, and the crew plan.

How to read a report: {READER}

How to write safety steps: {STEPS_WRITER} Cite only a source that is about the same equipment and work as the job.

How to plan crews: {PLANNER}"""


def run_single_agent(world: World, model: Model, tools: Tools) -> dict:
    pressed = [r for r in world.reports if not r.text]
    written = {r.id: r for r in world.reports if r.text}
    clear = ReportFacts(power_out="yes", wire_down=False, medical_need=False, gives_orders=False, question="").model_dump()
    facts = [{"report": r.id, "home": r.home, **clear} for r in pressed]
    talk = ["REPORTS", *(f'<message id="{r.id}">\n{r.text[:2000]}\n</message>' for r in written.values())]
    jobs, passages, plan, steps, fallbacks = None, {}, None, [], []
    plan_problems = None
    all_problems = []
    attempts = 0

    def find_faults():
        called = [f["home"] for f in facts if f["power_out"] == "yes"]
        suspects = find_by_checking(world.network, [a.home for a in world.storm.alerts] + called, world.storm.ping)
        return make_jobs(world, suspects, {f["home"] for f in facts if f["wire_down"]})

    try:
        for _ in range(MAX_TURNS):
            turn = model.ask(SINGLE, "\n\n".join(talk), AgentTurn)
            talk.append("YOUR MOVE\n" + turn.model_dump_json(exclude_defaults=True))  # without this it can't know what it has done
            if turn.action == "find_faults" and jobs is None:
                facts += [
                    {"report": f.report, "home": written[f.report].home, **f.model_dump(exclude={"report"})}
                    for f in turn.facts
                    if f.report in written
                ]
                jobs = find_faults()
                talk.append("FAULTS FOUND\n" + describe(world, tools, jobs, set()) + "\n\nTasks: " + "; ".join(f"{k}: {v}" for k, v in JOBS.items()))
            elif turn.action == "search":
                found = {p["citation"]: p["text"] for q in turn.questions[:8] for p in tools.call("search_procedures", question=q, limit=4)}
                passages |= found
                talk.append("SEARCH RESULTS\n" + "\n".join(f"[{c}] {' '.join(t.split())}" for c, t in found.items()))
            elif turn.action == "finish" and jobs is not None and turn.plan:
                attempts += 1
                steps = [  # when it only fixes the plan, keep the steps it gave before
                    {"kind": item.task, "steps": [{"text": s.text, "citation": s.citation.strip("[] ")} for s in item.steps]}
                    for item in turn.steps
                    if item.task in JOBS
                ] or steps
                problems = problems_in(turn.plan, jobs, world.crews, set())
                all_problems.append(problems)
                plan_problems = problems if plan_problems is None else plan_problems
                if not problems:
                    plan = turn.plan
                    break
                if attempts == Settings.plan_attempts:
                    break
                talk.append("Your plan broke these rules. Fix them and finish again:\n" + "\n".join(f"- {p}" for p in problems))
            else:
                talk.append("That action isn't possible now. " + ("Start with find_faults." if jobs is None else "The faults are known. Search, or finish with the steps and a plan."))
    except ModelUnavailable as error:
        fallbacks.append(f"The agent stopped: {error}")

    jobs = find_faults() if jobs is None else jobs
    if plan is None:
        plan = plan_by_rules(world, jobs, set())
        fallbacks.append("Crews were planned by fixed rules")
    for item in steps:
        item["steps"] = [s for s in item["steps"] if s["citation"] in passages]  # drop any invented source
        fits = check_sources(model, item["kind"], item["steps"], passages) if item["steps"] else []
        if fits is None:
            fallbacks.append(f"Nobody checked that the sources for '{item['kind']}' fit the job")
        else:
            item["steps"] = [s for s, ok in zip(item["steps"], fits) if ok]
    return {
        "facts": facts,
        "jobs": [job.as_dict() for job in jobs],
        "procedures": steps,
        "plan": plan.model_dump(),
        "first_plan_ok": plan_problems == [],
        "all_plan_problems": all_problems,
        "fallbacks": fallbacks,
    }
