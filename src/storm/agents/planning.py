"""Turn faults into jobs, and check every crew plan against the rules. Ordinary code, so no model can skip it."""
from dataclasses import asdict, dataclass

from storm.agents.schemas import Assignment, Plan
from storm.agents.world import Crew, World
from storm.finder import Suspect

MINIMUM_HOURS = 2


@dataclass(frozen=True)
class Job:
    id: str
    task: str  # "make safe", "inspect", "repair line" or "replace transformer"
    place: str
    homes: int
    critical: tuple[str, ...]
    dark: bool = False  # for a reported fallen wire: the meter there is silent too, which makes the report more likely

    @property
    def device(self) -> str:
        """The protective device of a fault."""
        return self.id.removeprefix("fault at ")

    @property
    def skills(self) -> tuple[str, ...]:
        """Who may do it, best first. A line crew can also inspect, so a large outage never waits for a patrol."""
        return {"repair line": ("line",), "replace transformer": ("transformer",), "inspect": ("patrol", "line")}.get(self.task, ("patrol",))

    @property
    def urgency(self):
        """Lower comes first: danger, then danger where the meter is silent, then critical sites, then the most homes."""
        return (self.task != "make safe", not self.dark, not self.critical, -self.homes, self.id)

    def as_dict(self) -> dict:
        return asdict(self) | {"critical": list(self.critical)}


def make_jobs(world: World, suspects: list[Suspect], wires_down: set[str]) -> list[Job]:
    jobs = [Job(f"wire at {home}", "make safe", home, 0, (), not world.storm.ping(home)) for home in sorted(wires_down)]
    for suspect in suspects:
        device = suspect.devices[0]
        edge = world.edges.get(device)
        task = "replace transformer" if edge and edge.kind == "transformer" else "repair line"
        critical = tuple(sorted(world.critical_sites[home] for home in suspect.homes & world.critical_sites.keys()))
        jobs.append(Job(f"fault at {device}", task if suspect.confirmed else "inspect", world.place_of(device), len(suspect.homes), critical))
    return sorted(jobs, key=lambda job: job.urgency)


def can_take(crew: Crew, job: Job, unavailable: set[str]) -> bool:
    return crew.id not in unavailable and crew.hours_left >= MINIMUM_HOURS and crew.skill in job.skills


def describe(world: World, tools, jobs: list[Job], unavailable: set[str]) -> str:
    """Write the jobs and crews out for a planner."""
    lines = ["Jobs, most urgent first:"]
    for job in jobs:
        minutes = {c["crew"]: c["minutes_away"] for c in tools.call("list_crews", place=job.place)}
        near = ", ".join(f"{c.id} {minutes[c.id]} min" for c in world.crews if can_take(c, job, unavailable))
        critical = f", critical: {', '.join(job.critical)}" if job.critical else ""
        lines.append(f"- {job.id}: {job.task}, needs a {' or '.join(job.skills)} crew, {job.homes} homes{critical}. Suitable: {near or 'none'}")
    lines += ["", "Crews:"]
    lines += [f"- {c.id}: {c.skill}, {c.hours_left} hours left{' (UNAVAILABLE)' if c.id in unavailable else ''}" for c in world.crews]
    return "\n".join(lines)


def problems_in(plan: Plan, jobs: list[Job], crews: list[Crew], unavailable: set[str], by_request: bool = False) -> list[str]:
    """Explain each broken rule in words, so that the planner can fix it.

    When a dispatcher asked for a change, they may hold a crew back or change the order. Safety rules still apply.
    """
    job_by_id = {job.id: job for job in jobs}
    crew_by_id = {crew.id: crew for crew in crews}
    problems = []
    used_jobs = [a.job for a in plan.assignments] + plan.waiting
    used_crews = [a.crew for a in plan.assignments]
    problems += [f"{job} is not a job" for job in used_jobs if job not in job_by_id]
    problems += [f"{crew} is not a crew" for crew in used_crews if crew not in crew_by_id]
    if problems:
        return problems
    problems += [f"{job} must appear exactly once" for job in job_by_id if used_jobs.count(job) != 1]
    problems += [f"{crew} has more than one job" for crew in set(used_crews) if used_crews.count(crew) > 1]
    for a in plan.assignments:
        job, crew = job_by_id[a.job], crew_by_id[a.crew]
        if crew.id in unavailable:
            problems.append(f"{crew.id} is not available")
        elif crew.hours_left < MINIMUM_HOURS:
            problems.append(f"{crew.id} has less than {MINIMUM_HOURS} hours left")
        elif crew.skill not in job.skills:
            problems.append(f"{job.id} needs a {' or '.join(job.skills)} crew, but {crew.id} is a {crew.skill} crew")
    for name in [] if by_request else plan.waiting:
        job = job_by_id[name]
        free = [c.id for c in crews if can_take(c, job, unavailable) and c.id not in used_crews]
        if free:
            problems.append(f"{job.id} is waiting although {free[0]} could take it")
        for a in plan.assignments:
            other = job_by_id[a.job]
            if can_take(crew_by_id[a.crew], job, unavailable) and job.urgency[:3] < other.urgency[:3]:
                problems.append(f"{job.id} is more urgent than {other.id}, so it must not wait")
    return problems


def plan_by_rules(world: World, jobs: list[Job], unavailable: set[str]) -> Plan:
    """Most urgent job first, nearest suitable crew. Used when the AI planner fails, and to judge it."""
    free = {crew.id: crew for crew in world.crews}
    plan = Plan(assignments=[], waiting=[])
    for job in sorted(jobs, key=lambda job: job.urgency):
        able = [crew for crew in free.values() if can_take(crew, job, unavailable)]
        if able:
            crew = min(able, key=lambda crew: (job.skills.index(crew.skill), world.travel_minutes(crew.at, job.place), crew.id))
            del free[crew.id]
            minutes = world.travel_minutes(crew.at, job.place)
            plan.assignments.append(Assignment(job=job.id, crew=crew.id, reason=f"Nearest suitable crew, about {minutes} minutes away."))
        else:
            plan.waiting.append(job.id)
    return plan
