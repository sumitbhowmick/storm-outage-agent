import pytest
from langgraph.types import Command
from test_workflow import APPROVE, CONFIG, start, world  # noqa: F401

from storm.agents.field import work
from storm.agents.workflow import _jobs
from storm.agents.world import make_world


def report(workflow, services, job, crew, succeeds=True):
    found = work(services.world, job, succeeds)
    return workflow.invoke({"crew_report": {"job": job.id, "crew": crew, **found}}, CONFIG)


def one_sent(services, state, task):
    sent = services.log.active("storm-1")
    return next((job, sent[job.id]) for job in _jobs(state) if job.id in sent and job.task == task)


def run_to_the_end(workflow, services, fails=()):
    state, rounds = workflow.invoke(Command(resume=APPROVE), CONFIG), 0
    fails = set(fails)
    while True:
        if workflow.get_state(CONFIG).interrupts:
            state = workflow.invoke(Command(resume=APPROVE), CONFIG)
            continue
        sent = services.log.active("storm-1")
        if not sent:
            return state
        job = next(job for job in _jobs(state) if job.id in sent)
        state = report(workflow, services, job, sent[job.id], succeeds=rounds not in fails)
        if state["closed"] and "answer again" in state["closed"][-1]["how"] and job.id not in [j["id"] for j in state["jobs"]]:
            assert job.device not in {fault.device for fault in services.world.storm.faults}, "closed too early"
        rounds += 1
        assert rounds < 100


def test_a_job_closes_only_when_the_meters_answer(start):  # noqa: F811
    workflow, services, _ = start()
    state = workflow.invoke(Command(resume=APPROVE), CONFIG)
    job, crew = one_sent(services, state, "repair line")

    state = report(workflow, services, job, crew, succeeds=False)
    assert job.id in [j["id"] for j in state["jobs"]] and not state["closed"]
    assert state["__interrupt__"], "a second try needs a new approval"

    state = workflow.invoke(Command(resume=APPROVE), CONFIG)
    dark = len(services.world.storm.dark_homes)
    job, crew = one_sent(services, state, "repair line")
    state = report(workflow, services, job, crew)
    assert job.id not in [j["id"] for j in state["jobs"]] and "answer again" in state["closed"][-1]["how"]
    assert len(services.world.storm.dark_homes) < dark


def test_crews_at_work_stay_where_they_are(start):  # noqa: F811
    workflow, services, _ = start()
    state = workflow.invoke(Command(resume=APPROVE), CONFIG)
    before = services.log.active("storm-1")
    job, crew = one_sent(services, state, "repair line")
    state = report(workflow, services, job, crew, succeeds=False)
    if workflow.get_state(CONFIG).interrupts:
        workflow.invoke(Command(resume=APPROVE), CONFIG)
    after = services.log.active("storm-1")
    assert {j: c for j, c in before.items() if j != job.id}.items() <= after.items()


@pytest.mark.parametrize("seed", range(8))
@pytest.mark.parametrize("faults", [5, 15])
def test_every_storm_ends_and_no_job_closes_too_early(start, grid, network, faults, seed):  # noqa: F811
    storm = make_world(faults, seed, grid, network)
    workflow, services, state = start(world=storm)
    if not state.get("__interrupt__"):
        return
    state = run_to_the_end(workflow, services, fails={1, 4})
    assert state["jobs"] == [] and state["closed"] and "please tell us" in state["update"]


def test_a_hidden_fault_appears_after_the_first_repair(start, grid, network):  # noqa: F811
    for seed in range(30):
        storm = make_world(15, seed, grid, network)
        opened = {f.device for f in storm.storm.faults}
        hidden = {d for d in opened if opened & set(network.path_up(d)[1:])}
        if hidden:
            workflow, services, _ = start(world=storm)
            run_to_the_end(workflow, services)
            assert not hidden & {f.device for f in storm.storm.faults}
            return
    raise AssertionError("No storm with a hidden fault")


def test_a_broken_meter_does_not_send_crews_out_forever(start, grid, network):  # noqa: F811
    storm = make_world(5, 3, grid, network)  # two homes with power share a transformer, and neither meter ever answers
    workflow, services, _ = start(world=storm)
    state = run_to_the_end(workflow, services)
    assert any("Asked" in job["how"] for job in state["closed"])


def test_the_timeline_never_repeats_a_customers_words(start, world):  # noqa: F811
    _, _, state = start()
    told = " ".join(event["text"] for event in state["events"])
    assert {"Sorting", "Report reader", "Fault finder", "Crew planner"} <= {event["who"] for event in state["events"]}
    assert not any(report.text in told for report in world.reports if report.text)
