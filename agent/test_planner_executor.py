
import asyncio

from agent.planner import NexusPlanner
from agent.planner_executor import PlannerExecutor

from mcp_clients.client_manager import MCPClientManager
from mcp_clients.server_loader import MCPServerLoader
from mcp_clients.tool_registry import ToolRegistry

from fastmcp.client.transports import StdioTransport


async def main():

    manager = MCPClientManager()
    loader = MCPServerLoader()
    registry = ToolRegistry()

    try:
        servers = loader.load_servers()

        for name, config in servers.items():

            transport = StdioTransport(
                command=config["command"],
                args=config["args"]
            )

            await manager.connect_server(name, transport)

            tools = await manager.discover_tools(name)
            registry.register_tools(name, tools)

        planner = NexusPlanner()

        available_tools = []

        for tool_id, tool in registry.get_all_tools().items():

            if tool["server"] in {"github", "database"}:
                available_tools.append({
                     "tool_id": tool_id,
                 "description": tool["description"] or ""
        })
        user_request = (
            "List all my GitHub repositories "
            "and show all tables in my database."
        )

        plan = planner.create_plan(
            user_request,
            available_tools
        )

        print("\nGENERATED PLAN")
        print(plan)

        executor = PlannerExecutor(manager, registry)

        results = await executor.execute_plan(plan)

        print("\nFINAL EXECUTION RESULTS")
        print("=======================")

        for result in results:
            print(result)

    finally:
        await manager.disconnect_all()


if __name__ == "__main__":
    asyncio.run(main())
