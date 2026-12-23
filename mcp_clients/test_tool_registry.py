import asyncio

from fastmcp.client.transports import StdioTransport

from mcp_clients.client_manager import MCPClientManager
from mcp_clients.server_loader import MCPServerLoader
from mcp_clients.tool_registry import ToolRegistry


async def main():
    loader = MCPServerLoader()
    servers = loader.load_servers()

    manager = MCPClientManager()
    registry = ToolRegistry()

    try:
        for name, config in servers.items():
            transport = StdioTransport(
                command=config["command"],
                args=config["args"]
            )

            await manager.connect_server(name, transport)

            tools = await manager.discover_tools(name)
            registry.register_tools(name, tools)

        print("\nNEXUS TOOL REGISTRY")
        print("=" * 50)

        for tool_id, tool in registry.get_all_tools().items():
            print(f"\nTool: {tool_id}")
            print(f"Description: {tool['description']}")
            print(f"Input schema: {tool['input_schema']}")

    finally:
        await manager.disconnect_all()


if __name__ == "__main__":
    asyncio.run(main())