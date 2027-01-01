"""What happens outside the control room in the simulation: crews work, and customers answer a message.

Crews tell the truth about what they see. But a crew can believe that a repair worked when it didn't.
"""
from storm.agents.planning import Job
from storm.agents.world import World
from storm.simulator import after_repair


def work(world: World, job: Job, succeeds: bool = True) -> dict:
    """Let a crew do its job. This changes the simulated grid. Returns what the crew reports."""
    if job.task == "make safe":
        return {"result": "secured"}
    there = damage_near(world, job.device)
    same_place = {d for d in there if world.network.homes[d] == world.network.homes[job.device]}
    if job.task == "inspect" or not same_place:
        return {"result": "found", "devices": sorted(there)} if there else {"result": "nothing found"}
    if succeeds:
        world.storm = after_repair(world.network, world.storm, same_place)
    return {"result": "repaired"}


def damage_near(world: World, device: str) -> set[str]:
    """What a crew sees when it follows the line: damage at the device, or else below it, or else above it."""
    network, opened = world.network, {fault.device for fault in world.storm.faults}
    if at := {d for d in opened if network.homes[d] == network.homes[device]}:
        return at
    above = [d for d in network.path_up(device)[1:] if d in opened]
    if above:
        return {above[-1]}
    below = {d for d in opened if network.homes[d] < network.homes[device]}
    return {d for d in below if not opened & set(network.path_up(d)[1:])}


def has_power(world: World, home: str) -> bool:
    """A customer answers the message "Is your power back?". In the simulation everyone answers, and truthfully."""
    return home not in world.storm.dark_homes
