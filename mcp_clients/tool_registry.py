
class ToolRegistry:

    def __init__(self):

        self.tools = {}

    def register_tools(self, server_name, tools):

        for tool in tools:

            tool_key = f"{server_name}.{tool.name}"

            self.tools[tool_key] = {
                "server": server_name,
                "name": tool.name,
                "description": tool.description,
                "input_schema": tool.input_schema
            }

    def get_all_tools(self):

        return self.tools

    def get_tool(self, tool_key):

        return self.tools.get(tool_key)

    def get_tools_for_llm(self):

        formatted_tools = []

        for tool_key, tool in self.tools.items():

            formatted_tools.append({
                "tool_id": tool_key,
                "name": tool["name"],
                "server": tool["server"],
                "description": tool["description"],
                "input_schema": tool["input_schema"]
            })

        return formatted_tools
