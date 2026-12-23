
import asyncio

from fastmcp.client.transports import StdioTransport

from mcp_clients.client_manager import MCPClientManager
from mcp_clients.server_loader import MCPServerLoader


async def main():
    servers = MCPServerLoader().load_servers()
    manager = MCPClientManager()

    config = servers["playwright"]

    transport = StdioTransport(
        command=config["command"],
        args=config["args"]
    )

    await manager.connect_server("playwright", transport)

    try:
        result = await manager.execute_tool(
            "playwright",
            "browser_navigate",
            {"url": "https://example.com"}
        )

        print("\nBROWSER RESULT")
        print(result)

        input("\nPress Enter to close the browser...")

    finally:
        await manager.disconnect_all()


if __name__ == "__main__":
    asyncio.run(main())
