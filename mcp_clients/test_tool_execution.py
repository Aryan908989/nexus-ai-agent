import asyncio

from fastmcp.client.transports import StdioTransport

from mcp_clients.client_manager import MCPClientManager
from mcp_clients.server_loader import MCPServerLoader


async def main():
    servers = MCPServerLoader().load_servers()
    manager = MCPClientManager()

    try:
        config = servers["database"]

        transport = StdioTransport(
            command=config["command"],
            args=config["args"]
        )

        await manager.connect_server("database", transport)

        result = await manager.execute_tool(
            "database",
            "initialize_database",
            {}
        )
        print("Initialization:", result)

        result = await manager.execute_tool(
            "database",
            "list_tables",
            {}
        )
        print("Tables:", result)

    finally:
        await manager.disconnect_all()


if __name__ == "__main__":
    asyncio.run(main())