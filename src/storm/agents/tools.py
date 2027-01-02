"""The agents' tools, offered through MCP. They can only read: no tool can send a crew or publish a message.

To use them from another MCP client: uv run python -m storm.agents.tools
"""
import asyncio
import json

from mcp import Client
from mcp.server import MCPServer
from mcp.server.mcpserver.exceptions import ToolError

from storm.agents.procedures import CombinedSearch, load_passages
from storm.agents.world import World, make_world
from storm.trace import keep_words, span


def make_server(world: World, search) -> MCPServer:
    server = MCPServer("storm-tools")

    @server.tool()
    def search_procedures(question: str, limit: int = 4) -> list[dict]:
        """Search the safety rule and the storm plan. Each passage comes with its citation."""
        return [{"citation": p.citation, "text": p.text} for p in search.search(question[:500], min(max(limit, 1), 10))]

    @server.tool()
    def list_crews(place: str) -> list[dict]:
        """List every crew with its skill, hours left and travel time to a grid node."""
        if place not in world.grid.nodes:
            raise ToolError("Unknown place")
        return [
            {"crew": c.id, "skill": c.skill, "hours_left": c.hours_left, "minutes_away": world.travel_minutes(c.at, place)}
            for c in world.crews
        ]

    @server.tool()
    def check_meter(home: str) -> str:
        """Ask one smart meter whether it has power."""
        if home not in world.grid.homes:
            raise ToolError("Unknown home")
        return "has power" if world.storm.ping(home) else "no reply"

    return server


class Tools:
    """Call the tools through an MCP client, as any other program would."""

    def __init__(self, server: MCPServer):
        self.server = server

    def call(self, name: str, **arguments):
        async def run():
            async with Client(self.server) as client:
                return await client.call_tool(name, arguments)

        about = {"gen_ai.operation.name": "execute_tool", "gen_ai.tool.name": name}
        with span(f"tool {name}", words={"arguments": json.dumps(arguments)}, **about) as current:
            result = asyncio.run(run())
            if result.is_error:  # inside the span, or a refused call would look like a success
                raise ValueError(result.content[0].text)
            answer = result.structured_content["result"]
            text = json.dumps(answer)
            current.set_attribute("characters", len(text))
            keep_words(current, result=text)
            return answer


if __name__ == "__main__":
    make_server(make_world(), CombinedSearch(load_passages())).run()
