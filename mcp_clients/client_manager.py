
from fastmcp import Client


class MCPClientManager:

    def __init__(self):

        self.clients = {}

    async def connect_server(self, name, transport):

        if name in self.clients:
            raise ValueError(f"{name} is already connected.")

        client = Client(transport)

        await client.__aenter__()

        self.clients[name] = client

        print(f"Connected to MCP server: {name}")

        return client

    async def discover_tools(self, server_name):

        if server_name not in self.clients:
            raise ValueError(f"{server_name} is not connected.")

        client = self.clients[server_name]

        tools = await client.list_tools()

        return tools

    async def discover_all_tools(self):

        all_tools = {}

        for server_name, client in self.clients.items():

            tools = await client.list_tools()

            all_tools[server_name] = tools

        return all_tools

    async def execute_tool(self, server_name, tool_name, arguments=None):

        if server_name not in self.clients:
            raise ValueError(f"{server_name} is not connected.")

        if arguments is None:
            arguments = {}

        client = self.clients[server_name]

        result = await client.call_tool(tool_name, arguments)

        return result

    async def disconnect_server(self, server_name):

        if server_name in self.clients:

            client = self.clients.pop(server_name)

            await client.__aexit__(None, None, None)

            print(f"Disconnected from MCP server: {server_name}")

    async def disconnect_all(self):

        for server_name in list(self.clients.keys()):

            await self.disconnect_server(server_name)
