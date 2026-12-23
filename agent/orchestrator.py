
import json
import re
import uuid
import time

from fastmcp.client.transports import StdioTransport

from agent.llm import LLMClient
from agent.memory import NexusMemory
from agent.monitor import NexusMonitor
from agent.planner import NexusPlanner

from mcp_clients.client_manager import MCPClientManager
from mcp_clients.server_loader import MCPServerLoader
from mcp_clients.tool_registry import ToolRegistry


SYSTEM_PROMPT = """
You are Nexus, a multi-server AI agent.

Use available tools to complete user requests.
Never invent tool results.
Use previous conversation context when relevant.
Never claim an operation succeeded unless it did.
"""


class NexusAgent:

    def __init__(self, session_id=None):

        self.llm = LLMClient()
        self.manager = MCPClientManager()
        self.loader = MCPServerLoader()
        self.registry = ToolRegistry()

        self.planner = NexusPlanner()
        self.memory = NexusMemory()
        self.monitor = NexusMonitor()

        self.session_id = session_id or str(uuid.uuid4())

        self.messages = []
        self.tool_map = {}

    async def connect(self):

        servers = self.loader.load_servers()

        for name, config in servers.items():

            transport = StdioTransport(
                command=config["command"],
                args=config["args"]
            )

            await self.manager.connect_server(name, transport)

            tools = await self.manager.discover_tools(name)
            self.registry.register_tools(name, tools)

        self._prepare_tools()

        print("\n========== NEXUS ==========")
        print("Session:", self.session_id)
        print("MCP servers:", len(servers))
        print("Registered tools:", len(self.tool_map))

    def _prepare_tools(self):

        self.tool_map.clear()

        for tool_id, tool in self.registry.get_all_tools().items():

            function_name = tool_id.replace(".", "__")

            self.tool_map[function_name] = {
                "server": tool["server"],
                "name": tool["name"]
            }

    def _get_llm_tools(self):

        formatted_tools = []

        for tool_id, tool in self.registry.get_all_tools().items():

            function_name = tool_id.replace(".", "__")

            formatted_tools.append({
                "type": "function",
                "function": {
                    "name": function_name,
                    "description": tool["description"] or "",
                    "parameters": tool["input_schema"]
                }
            })

        return formatted_tools

    def _select_tools(self, user_input):

        text = user_input.lower()

        rules = {
            "github": [
                "github", "repository", "repositories",
                "repo", "repos", "issue", "issues",
                "pull request", "commit", "branch"
            ],
            "database": [
                "database", "sql", "sqlite", "table",
                "tables", "query", "record", "insert",
                "update", "delete"
            ],
            "filesystem": [
                "file", "files", "folder", "folders",
                "directory", "directories", "project structure"
            ],
            "playwright": [
                "browser", "website", "webpage", "navigate",
                "click", "screenshot", "browse", "http://",
                "https://", ".com", ".org", ".net",
                "page title"
            ]
        }

        selected_servers = {
            server
            for server, keywords in rules.items()
            if any(keyword in text for keyword in keywords)
        }

        return [
            tool
            for tool in self._get_llm_tools()
            if self.tool_map[tool["function"]["name"]]["server"]
            in selected_servers
        ]

    async def _execute_tool(self, function_name, arguments=None):

        if function_name not in self.tool_map:
            raise ValueError(f"Unknown tool: {function_name}")

        tool = self.tool_map[function_name]

        start_time = time.perf_counter()

        try:

            result = await self.manager.execute_tool(
                server_name=tool["server"],
                tool_name=tool["name"],
                arguments=arguments or {}
            )

            if result.is_error:
                raise RuntimeError(str(result))

            if result.structured_content is not None:
                output = json.dumps(
                    result.structured_content,
                    ensure_ascii=False,
                    default=str
                )
            else:
                output = "\n".join(
                    getattr(item, "text", str(item))
                    for item in result.content
                )

            duration = round(time.perf_counter() - start_time, 3)

            self.monitor.record_tool_execution(
                server=tool["server"],
                tool=tool["name"],
                success=True,
                duration=duration
            )

            self.monitor.save_report()

            return output

        except Exception as error:

            duration = round(time.perf_counter() - start_time, 3)

            self.monitor.record_tool_execution(
                server=tool["server"],
                tool=tool["name"],
                success=False,
                duration=duration,
                error=str(error)
            )

            self.monitor.save_report()

            raise

    def _load_memory(self):

        history = self.memory.get_recent(
            self.session_id,
            limit=10
        )

        self.messages = [
            {"role": "system", "content": SYSTEM_PROMPT}
        ]

        for item in history:

            self.messages.append({
                "role": item["role"],
                "content": item["content"]
            })

    def _save_memory(self, role, content, metadata=None):

        self.memory.save(
            session_id=self.session_id,
            role=role,
            content=content,
            metadata=metadata
        )

    def _extract_url(self, user_input):

        match = re.search(
            r"https?://[^\s]+|(?:www\.)?[a-zA-Z0-9-]+\."
            r"(?:com|org|net|io|dev|in)(?:/[^\s]*)?",
            user_input,
            re.IGNORECASE
        )

        if not match:
            return None

        url = match.group(0).rstrip(".,!?")

        if not url.startswith(("http://", "https://")):
            url = "https://" + url

        return url

    def _format_github_repositories(self, raw_result):

        try:
            data = json.loads(raw_result)

            if isinstance(data, dict):
                for key in ("repositories", "repos", "items"):
                    if isinstance(data.get(key), list):
                        data = data[key]
                        break

            if not isinstance(data, list):
                return raw_result

            if not data:
                return "No GitHub repositories were returned."

            lines = [
                f"GitHub repositories ({len(data)} total):",
                ""
            ]

            for index, repo in enumerate(data, start=1):

                if not isinstance(repo, dict):
                    lines.append(f"{index}. {repo}")
                    continue

                name = repo.get("full_name") or repo.get("name", "Unnamed")
                url = repo.get("html_url") or repo.get("url", "")
                visibility = (
                    "Private" if repo.get("private") else "Public"
                )
                description = repo.get("description") or "No description"

                lines.append(f"{index}. {name}")
                lines.append(f"   Visibility: {visibility}")
                lines.append(f"   Description: {description}")

                if url:
                    lines.append(f"   URL: {url}")

                lines.append("")

            return "\n".join(lines)

        except (json.JSONDecodeError, TypeError):
            return raw_result

    def _finish(self, answer, metadata=None):

        self._save_memory("assistant", answer, metadata)

        self.monitor.record_response(answer)
        self.monitor.save_report()

        return answer

    async def _summarize(self, user_input, result):

        response = self.llm.client.chat.completions.create(
            model=self.llm.model,
            messages=[
                {
                    "role": "system",
                    "content": (
                        "Answer using only the supplied tool results. "
                        "Be concise and accurate."
                    )
                },
                {
                    "role": "user",
                    "content": (
                        f"Request: {user_input}\n\n"
                        f"Results:\n{result}"
                    )
                }
            ],
            temperature=0,
            max_tokens=1024
        )

        return (
            response.choices[0].message.content
            or "The operation completed, but no summary was generated."
        )

    async def _browse(self, user_input, url):

        navigate = "playwright__browser_navigate"
        snapshot = "playwright__browser_snapshot"

        if navigate not in self.tool_map:
            return "Browser navigation tool is unavailable."

        print(f"\n[Nexus] Opening {url}")

        result = await self._execute_tool(
            navigate,
            {"url": url}
        )

        if snapshot in self.tool_map:

            snapshot_result = await self._execute_tool(
                snapshot,
                {}
            )

            result += "\n\n" + snapshot_result

        return await self._summarize(user_input, result)

    async def _list_filesystem(self):

        allowed_tool = "filesystem__list_allowed_directories"
        list_tool = "filesystem__list_directory"

        if allowed_tool not in self.tool_map:
            return "Allowed directories tool unavailable."

        if list_tool not in self.tool_map:
            return "Directory listing tool unavailable."

        allowed = await self._execute_tool(allowed_tool, {})

        project_path = r"C:\Projects\nexus-ai-agent"

        if "nexus-ai-agent" not in allowed.lower():
            return f"Project directory is not allowed:\n{allowed}"

        result = await self._execute_tool(
            list_tool,
            {"path": project_path}
        )

        return "NEXUS PROJECT DIRECTORY\n\n" + result

    async def run(self, user_input, max_iterations=5):

        self._load_memory()

        self.messages.append({
            "role": "user",
            "content": user_input
        })

        self._save_memory("user", user_input)

        selected_tools = self._select_tools(user_input)

        selected_servers = sorted({
            self.tool_map[tool["function"]["name"]]["server"]
            for tool in selected_tools
        })

        print("\n[Nexus Router] Selected servers:", selected_servers)

        self.monitor.record_request(user_input, selected_servers)
        self.monitor.save_report()

        try:

            # GitHub repository listing: return raw complete list.
            if (
                "github" in selected_servers
                and any(word in user_input.lower() for word in [
                    "list all my github repositories",
                    "list my github repositories",
                    "show all my github repositories",
                    "show my github repositories"
                ])
            ):

                function_name = "github__list_repositories"

                if function_name not in self.tool_map:
                    return self._finish(
                        "GitHub repository listing tool is unavailable."
                    )

                print("\n[Nexus] Fetching all GitHub repositories.")

                raw_result = await self._execute_tool(
                    function_name,
                    {}
                )

                answer = self._format_github_repositories(raw_result)

                print(f"\n[Nexus] Retrieved repository data.")

                return self._finish(
                    answer,
                    {"server": "github"}
                )

            # Browser execution

            url = (
                self._extract_url(user_input)
                if "playwright" in selected_servers
                else None
            )

            if url:

                answer = await self._browse(user_input, url)

                return self._finish(
                    answer,
                    {"server": "playwright"}
                )

            # Filesystem execution

            filesystem_request = (
                "filesystem" in selected_servers
                and any(
                    word in user_input.lower()
                    for word in [
                        "list", "show", "directory",
                        "folders", "project structure"
                    ]
                )
            )

            if filesystem_request:

                answer = await self._list_filesystem()

                return self._finish(
                    answer,
                    {"server": "filesystem"}
                )

            # Normal LLM tool execution

            for _ in range(max_iterations):

                request_args = {
                    "model": self.llm.model,
                    "messages": self.messages,
                    "temperature": 0,
                    "max_tokens": 1024
                }

                if selected_tools:
                    request_args["tools"] = selected_tools
                    request_args["tool_choice"] = "auto"

                response = self.llm.client.chat.completions.create(
                    **request_args
                )

                message = response.choices[0].message

                self.messages.append(
                    message.model_dump(exclude_none=True)
                )

                if not message.tool_calls:

                    answer = message.content or "Empty response."

                    return self._finish(answer)

                for tool_call in message.tool_calls:

                    function_name = tool_call.function.name

                    try:

                        arguments = json.loads(
                            tool_call.function.arguments
                        )

                        print(f"\n[Nexus] Executing: {function_name}")

                        result = await self._execute_tool(
                            function_name,
                            arguments
                        )

                    except Exception as error:

                        result = json.dumps({
                            "error": str(error)
                        })

                    self.messages.append({
                        "role": "tool",
                        "tool_call_id": tool_call.id,
                        "content": result
                    })

            return self._finish(
                "Maximum agent iterations reached."
            )

        except Exception as error:

            return self._finish(
                f"Nexus execution error: {error}"
            )

    async def close(self):

        await self.manager.disconnect_all()

        print("\n========== NEXUS RUNTIME SUMMARY ==========")
        print(json.dumps(self.monitor.get_summary(), indent=4))
        print("Runtime report:", self.monitor.save_report())
