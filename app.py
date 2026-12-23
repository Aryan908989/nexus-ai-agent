
import asyncio
import html
import json
import uuid
from pathlib import Path

import streamlit as st

from agent.llm import LLMClient
from agent.planner import NexusPlanner
from agent.planner_executor import PlannerExecutor

from mcp_clients.client_manager import MCPClientManager
from mcp_clients.server_loader import MCPServerLoader
from mcp_clients.tool_registry import ToolRegistry

from fastmcp.client.transports import StdioTransport


# =========================================================
# CONFIGURATION
# =========================================================

st.set_page_config(
    page_title="Nexus | AI Agent Platform",
    page_icon="⚡",
    layout="wide",
    initial_sidebar_state="expanded",
)

ROOT = Path(__file__).resolve().parent
RUNTIME_FILE = ROOT / "reports" / "runtime" / "runtime_report.json"
EVALUATION_FILE = ROOT / "reports" / "evaluation" / "evaluation_report.json"

CONNECT_TIMEOUT = 12
DISCOVERY_TIMEOUT = 8

if "page" not in st.session_state:
    st.session_state.page = "Dashboard"

if "chat_history" not in st.session_state:
    st.session_state.chat_history = []

if "session_id" not in st.session_state:
    st.session_state.session_id = str(uuid.uuid4())


# =========================================================
# DATA HELPERS
# =========================================================

def load_json(path):
    try:
        with path.open("r", encoding="utf-8") as file:
            return json.load(file)
    except (OSError, json.JSONDecodeError):
        return {}


def get_runtime_data():
    data = load_json(RUNTIME_FILE)
    summary = data.get("summary", {})
    events = data.get("events", [])

    tool_events = [
        event for event in events
        if event.get("event") == "tool_execution"
    ]

    total = summary.get("total_tool_calls", len(tool_events))
    successful = summary.get("successful_tool_calls", 0)
    failed = summary.get(
        "failed_tool_calls",
        max(0, total - successful)
    )

    rate = summary.get(
        "success_rate",
        successful / total if total else 0
    )

    if rate <= 1:
        rate *= 100

    return tool_events, total, successful, failed, rate


tool_events, total, successful, failed, success_rate = get_runtime_data()
evaluation = load_json(EVALUATION_FILE)


# =========================================================
# REQUEST CLASSIFICATION
# =========================================================

def is_simple_conversation(message):

    integration_terms = (
        "github", "repository", "repositories", "repo", "repos",
        "pull request", "issue",
        "database", "sqlite", "sql", "table", "tables", "records",
        "browser", "website", "webpage", "url", "navigate", "visit",
        "file", "files", "folder", "folders", "directory",
        "directories", "read file", "write file", "create file",
        "delete file", "search files",
    )

    request = message.lower()

    return not any(term in request for term in integration_terms)


def select_servers(request, available_servers):

    request = request.lower()
    selected = set()

    categories = {
        "github": [
            "github", "repository", "repositories",
            "repo", "repos", "pull request", "issues"
        ],
        "database": [
            "database", "sql", "sqlite",
            "table", "tables", "records"
        ],
        "playwright": [
            "browser", "website", "webpage",
            "open url", "visit", "navigate", "page title"
        ],
        "filesystem": [
            "file", "folder", "directory",
            "read file", "write file", "project structure"
        ],
    }

    for server, keywords in categories.items():
        if any(word in request for word in keywords):
            selected.add(server)

    return selected.intersection(available_servers.keys())


# =========================================================
# GITHUB RESULT FORMATTER
# =========================================================

def extract_repositories(output):

    data = output.structured_content

    if data is None:
        raw_text = "\n".join(
            getattr(item, "text", str(item))
            for item in output.content
        )

        try:
            data = json.loads(raw_text)
        except json.JSONDecodeError:
            return []

    if isinstance(data, dict):
        for key in ("repositories", "repos", "items", "result"):
            if key in data:
                data = data[key]
                break

    if isinstance(data, str):
        try:
            data = json.loads(data)
        except json.JSONDecodeError:
            return []

    if isinstance(data, dict):
        data = [data]

    if not isinstance(data, list):
        return []

    repositories = []

    for repo in data:
        if not isinstance(repo, dict):
            continue

        url = repo.get("html_url") or repo.get("url") or ""

        if "api.github.com/repos/" in url:
            url = url.replace(
                "api.github.com/repos/",
                "github.com/"
            )

        repositories.append({
            "name": repo.get("name", "Unnamed repository"),
            "url": url,
            "private": bool(repo.get("private", False)),
            "description": repo.get("description"),
        })

    return repositories


def format_repositories(repositories):

    if not repositories:
        return "No repositories were returned by GitHub."

    lines = [
        "### Your GitHub Repositories",
        f"**Found {len(repositories)} repositories.**",
        "",
    ]

    for index, repo in enumerate(repositories, start=1):

        visibility = "Private" if repo["private"] else "Public"

        lines.append(
            f"**{index}. {repo['name']}** · {visibility}"
        )

        if repo["url"]:
            lines.append(f"[🔗 Open Repository]({repo['url']})")

        if repo.get("description"):
            lines.append(str(repo["description"]))

        lines.append("")

    return "\n".join(lines)


# =========================================================
# MCP CONNECTION
# =========================================================

async def connect_one_server(name, config):

    client = None

    try:
        transport = StdioTransport(
            command=config["command"],
            args=config.get("args", []),
        )

        client = MCPClientManager()

        await asyncio.wait_for(
            client.connect_server(name, transport),
            timeout=CONNECT_TIMEOUT,
        )

        tools = await asyncio.wait_for(
            client.discover_tools(name),
            timeout=DISCOVERY_TIMEOUT,
        )

        return name, client, tools, None

    except Exception as error:

        if client:
            try:
                await client.disconnect_all()
            except Exception:
                pass

        return name, None, [], str(error)


async def connect_required_servers(servers, selected_servers):

    tasks = [
        connect_one_server(name, config)
        for name, config in servers.items()
        if name in selected_servers
    ]

    if not tasks:
        return [], {}, {}

    outcomes = await asyncio.gather(
        *tasks,
        return_exceptions=True,
    )

    managers = {}
    discovered = {}
    errors = {}

    for outcome in outcomes:

        if isinstance(outcome, Exception):
            errors["unknown"] = str(outcome)
            continue

        name, manager, tools, error = outcome

        if error:
            errors[name] = error
            continue

        managers[name] = manager
        discovered[name] = tools

    return list(managers.keys()), managers, discovered


# =========================================================
# NEXUS AGENT
# =========================================================

async def run_nexus_agent(user_request):

    # -----------------------------------------------------
    # SIMPLE CONVERSATION
    # -----------------------------------------------------

    if is_simple_conversation(user_request):

        llm = LLMClient()

        response = await asyncio.to_thread(
            llm.generate_response,
            [
                {
                    "role": "system",
                    "content": (
                        "You are Nexus, a helpful AI assistant. "
                        "Respond naturally and briefly. "
                        "Never claim to have executed tools."
                    ),
                },
                {
                    "role": "user",
                    "content": user_request,
                },
            ],
        )

        return {
            "response": response,
            "plan": {"goal": "Conversation", "steps": []},
            "results": [],
            "connected_servers": [],
            "tool_count": 0,
        }

    # -----------------------------------------------------
    # LOAD SERVER CONFIGURATION
    # -----------------------------------------------------

    loader = MCPServerLoader()
    registry = ToolRegistry()

    servers = loader.load_servers()

    if not servers:
        raise RuntimeError("No MCP servers are configured.")

    selected_servers = select_servers(
        user_request,
        servers,
    )

    if not selected_servers:
        raise RuntimeError(
            "No configured MCP server matches this request."
        )

    # -----------------------------------------------------
    # CONNECT IN PARALLEL
    # -----------------------------------------------------

    connected, managers, discovered = await connect_required_servers(
        servers,
        selected_servers,
    )

    if not connected:
        raise RuntimeError(
            "Could not connect to required MCP servers."
        )

    try:

        # -------------------------------------------------
        # REGISTER DISCOVERED TOOLS
        # -------------------------------------------------

        for name, tools in discovered.items():
            registry.register_tools(name, tools)

        all_tools = registry.get_all_tools()

        if not all_tools:
            raise RuntimeError("No MCP tools were discovered.")

        # -------------------------------------------------
        # GITHUB FAST PATH
        # -------------------------------------------------

        request = user_request.lower()

        is_repo_listing = (
            "github" in connected
            and any(word in request for word in [
                "list", "show", "give", "get", "all", "my"
            ])
            and any(word in request for word in [
                "repo", "repository"
            ])
        )

        if is_repo_listing:

            candidates = [
                (tool_id, tool)
                for tool_id, tool in all_tools.items()
                if tool["server"] == "github"
                and "list" in tool["name"].lower()
                and (
                    "repo" in tool["name"].lower()
                    or "repository" in (
                        tool.get("description") or ""
                    ).lower()
                )
            ]

            if candidates:

                tool_id, tool = candidates[0]

                output = await managers["github"].execute_tool(
                    server_name="github",
                    tool_name=tool["name"],
                    arguments={},
                )

                if output.is_error:
                    raise RuntimeError(str(output))

                repositories = extract_repositories(output)

                return {
                    "response": format_repositories(repositories),
                    "plan": {
                        "goal": "List GitHub repositories",
                        "steps": [{
                            "step": 1,
                            "tool_id": tool_id,
                            "arguments": {},
                            "description": "List GitHub repositories",
                        }],
                    },
                    "results": [{
                        "step": 1,
                        "tool": tool_id,
                        "success": True,
                        "result": repositories,
                    }],
                    "connected_servers": connected,
                    "tool_count": len(all_tools),
                }

        # -------------------------------------------------
        # PLANNING
        # -------------------------------------------------

        available_tools = [
            {
                "tool_id": tool_id,
                "description": tool.get("description") or "",
            }
            for tool_id, tool in all_tools.items()
        ]

        planner = NexusPlanner()

        plan = await asyncio.to_thread(
            planner.create_plan,
            user_request,
            available_tools,
        )

        # -------------------------------------------------
        # TOOL EXECUTION
        # -------------------------------------------------

        class MultiServerExecutor:

            def __init__(self, managers):
                self.managers = managers

            async def execute_tool(
                self,
                server_name,
                tool_name,
                arguments=None,
            ):

                if server_name not in self.managers:
                    raise ValueError(
                        f"Server {server_name} is not connected."
                    )

                return await self.managers[
                    server_name
                ].execute_tool(
                    server_name,
                    tool_name,
                    arguments,
                )

        combined_manager = MultiServerExecutor(managers)

        executor = PlannerExecutor(
            combined_manager,
            registry,
        )

        results = await executor.execute_plan(plan)

        # -------------------------------------------------
        # FINAL RESPONSE
        # -------------------------------------------------

        llm = LLMClient()

        final_response = await asyncio.to_thread(
            llm.generate_response,
            [
                {
                    "role": "system",
                    "content": (
                        "You are Nexus, a multi-server AI agent. "
                        "Answer using actual execution results. "
                        "Never claim an operation succeeded if it failed. "
                        "Be concise and clear."
                    ),
                },
                {
                    "role": "user",
                    "content": (
                        f"User request:\n{user_request}\n\n"
                        f"Execution plan:\n"
                        f"{json.dumps(plan, indent=2, default=str)}\n\n"
                        f"Execution results:\n"
                        f"{json.dumps(results, indent=2, default=str)}"
                    ),
                },
            ],
        )

        return {
            "response": final_response,
            "plan": plan,
            "results": results,
            "connected_servers": connected,
            "tool_count": len(all_tools),
        }

    finally:

        await asyncio.gather(
            *[
                manager.disconnect_all()
                for manager in managers.values()
            ],
            return_exceptions=True,
        )


def execute_nexus(user_request):

    return asyncio.run(
        run_nexus_agent(user_request)
    )


# =========================================================
# GLOBAL CSS
# =========================================================

st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&display=swap');

* { font-family: 'Inter', sans-serif; }

.stApp { background:#090510; color:#f5efff; }
[data-testid="stHeader"] { background:#090510; }
[data-testid="stSidebar"] { background:#10091d; border-right:1px solid #33204d; }
.block-container { padding:1.5rem 2rem 3rem; max-width:1700px; }

h1,h2,h3,h4 { color:#f7f1ff !important; }
p { color:#a99ab9; }

.brand { font-size:28px; font-weight:800; letter-spacing:2px; color:white; }
.brand span { color:#bd79ff; }

.nav-title {
    color:#79688d;
    font-size:10px;
    letter-spacing:2px;
    font-weight:800;
    margin:24px 0 12px;
}

[data-testid="stSidebar"] .stButton button {
    background:transparent;
    border:1px solid transparent;
    color:#a99abf;
    text-align:left;
    justify-content:flex-start;
    padding:11px 15px;
    border-radius:9px;
}

[data-testid="stSidebar"] .stButton button:hover {
    background:#211333;
    border:1px solid #6635a0;
    color:white;
}

[data-testid="stSidebar"] .stButton button[kind="primary"] {
    background:linear-gradient(100deg,#6927b8,#a43ee5);
    border:1px solid #b66aff;
    color:white;
}

.stButton > button {
    background:linear-gradient(110deg,#7735d6,#b14bff);
    color:white;
    border:1px solid #9a5bdf;
    border-radius:9px;
    font-weight:600;
}

[data-testid="stMetric"] {
    background:linear-gradient(145deg,#1b102b,#100a1c);
    border:1px solid #38234f;
    padding:17px;
    border-radius:14px;
}

[data-testid="stMetricValue"] {
    color:white;
    font-size:28px;
    font-weight:800;
}

.card {
    background:linear-gradient(145deg,#1c102d,#11091e);
    border:1px solid #39234e;
    border-radius:14px;
    padding:18px;
    min-height:145px;
    margin-bottom:12px;
}

.panel {
    background:linear-gradient(145deg,#1a1028,#10091c);
    border:1px solid #39234e;
    border-radius:14px;
    padding:20px;
    min-height:260px;
}

.tool-card {
    background:#1a1029;
    border:1px solid #39234e;
    border-radius:12px;
    padding:15px;
    min-height:130px;
}

.tool-name {
    color:white;
    font-size:12px;
    font-weight:700;
}

.tool-desc {
    color:#9988ae;
    font-size:10px;
    margin-top:7px;
}

.status-pill {
    display:inline-block;
    background:#163a30;
    border:1px solid #276c54;
    color:#5ae5ae;
    padding:6px 12px;
    border-radius:20px;
    font-size:10px;
}

.log-item {
    padding:11px 0;
    border-bottom:1px solid #30203f;
    font-size:11px;
    color:#b8a9c9;
}

div[data-testid="stChatMessage"] {
    background:#1a1029;
    border:1px solid #39234e;
    border-radius:12px;
}

hr { border-color:#33204d; }
</style>
""", unsafe_allow_html=True)


# =========================================================
# SIDEBAR
# =========================================================

with st.sidebar:

    st.markdown(
        '<div class="brand">⚡ <span>NEXUS</span></div>',
        unsafe_allow_html=True,
    )

    st.caption("MULTI-SERVER AI PLATFORM")
    st.divider()

    pages = [
        ("◈", "Dashboard"),
        ("✳", "AI Agents"),
        ("⌘", "Workflows"),
        ("⛓", "MCP Servers"),
        ("◉", "AI Chat"),
        ("▥", "Analytics"),
        ("◇", "Memory"),
        ("⚙", "Settings"),
    ]

    for icon, name in pages:

        active = st.session_state.page == name

        if st.button(
            f"{icon}    {name}",
            key=f"nav_{name}",
            use_container_width=True,
            type="primary" if active else "secondary",
        ):
            st.session_state.page = name
            st.rerun()

    st.divider()
    st.markdown("### SYSTEM STATUS")
    st.markdown("🟢 Ollama configured")
    st.markdown("🟢 Agent engine configured")
    st.markdown("🟢 Memory module available")
    st.markdown("🟢 MCP server loader available")


# =========================================================
# DASHBOARD
# =========================================================

def dashboard():

    st.title("Welcome to Nexus")
    st.caption("Your multi-server AI platform.")

    c1, c2, c3, c4 = st.columns(4)

    c1.metric("TOOL EXECUTIONS", total)
    c2.metric("SUCCESSFUL CALLS", successful)
    c3.metric("SUCCESS RATE", f"{success_rate:.1f}%")
    c4.metric("FAILED CALLS", failed)

    st.subheader("AI Agent Network")

    agents = [
        ("🔬", "Research Agent", "Information retrieval"),
        ("📊", "Analysis Agent", "Data analysis"),
        ("✍️", "Writing Agent", "Content generation"),
        ("⚙️", "Decision Agent", "Task orchestration"),
    ]

    cols = st.columns(4)

    for col, (icon, name, description) in zip(cols, agents):

        with col:

            st.markdown(f"""
            <div class="tool-card">
                <div style="font-size:25px">{icon}</div>
                <div class="tool-name">{name}</div>
                <div class="tool-desc">{description}</div>
            </div>
            """, unsafe_allow_html=True)

    st.subheader("Recent Platform Activity")

    if tool_events:

        for event in reversed(tool_events[-6:]):

            details = event.get("details", {})
            status = "SUCCESS" if details.get("success") else "FAILED"

            st.write(
                f"{details.get('server', 'unknown')}."
                f"{details.get('tool', 'unknown')} — {status}"
            )

    else:
        st.caption("No tool executions recorded yet.")


# =========================================================
# OTHER PAGES
# =========================================================

def agent_page():

    st.title("AI Agent Network")

    agents = [
        ("🔬", "Research Agent", "Information retrieval"),
        ("📊", "Analysis Agent", "Data analysis"),
        ("✍️", "Writing Agent", "Content generation"),
        ("⚙️", "Decision Agent", "Task orchestration"),
    ]

    cols = st.columns(2)

    for index, (icon, name, description) in enumerate(agents):

        with cols[index % 2]:

            st.markdown(f"""
            <div class="card">
                <h3>{icon} {name}</h3>
                <p>{description}</p>
                <span class="status-pill">PLATFORM MODULE</span>
            </div>
            """, unsafe_allow_html=True)


def workflows_page():

    st.title("Workflow Management")

    stages = [
        ("01", "Research"),
        ("02", "Analysis"),
        ("03", "Writing"),
        ("04", "Decision"),
    ]

    cols = st.columns(4)

    for col, (number, name) in zip(cols, stages):

        with col:

            st.markdown(f"""
            <div class="card">
                <h3>{number} · {name}</h3>
                <span class="status-pill">WORKFLOW STAGE</span>
            </div>
            """, unsafe_allow_html=True)


def mcp_page():

    st.title("MCP Server Connections")

    try:
        servers = MCPServerLoader().load_servers()
    except Exception as error:
        st.error(str(error))
        return

    if not servers:
        st.warning("No MCP servers configured.")
        return

    for name, config in servers.items():

        st.markdown(f"""
        <div class="card">
            <h3>🔌 {html.escape(str(name))} MCP Server</h3>
            <p>Command: {html.escape(str(config.get("command", "")))}</p>
            <span class="status-pill">CONFIGURED</span>
        </div>
        """, unsafe_allow_html=True)


def chat_page():

    st.title("Nexus AI Assistant")
    st.caption("Give tasks to your multi-server AI agent.")

    for message in st.session_state.chat_history:

        with st.chat_message(message["role"]):
            st.markdown(message["content"])

    prompt = st.chat_input("Ask Nexus to perform a task...")

    if not prompt:
        return

    st.session_state.chat_history.append({
        "role": "user",
        "content": prompt,
    })

    with st.chat_message("user"):
        st.markdown(prompt)

    with st.chat_message("assistant"):

        try:

            with st.spinner("Nexus is processing your request..."):

                result = execute_nexus(prompt)

            answer = result.get("response") or "No response generated."

            st.markdown(answer)

            if result["connected_servers"]:

                st.caption(
                    f"Connected to {len(result['connected_servers'])} "
                    f"MCP server(s) · "
                    f"Discovered {result['tool_count']} tool(s)"
                )

            details = {
                "connected_servers": result["connected_servers"],
                "plan": result["plan"],
                "results": result["results"],
            }

            if result["plan"]["steps"]:

                with st.expander("Execution details"):

                    st.markdown("**Connected MCP servers**")
                    st.write(result["connected_servers"])

                    st.markdown("**Generated plan**")
                    st.json(result["plan"])

                    st.markdown("**Tool execution results**")
                    st.json(result["results"])

            st.session_state.chat_history.append({
                "role": "assistant",
                "content": answer,
                "details": details,
            })

        except Exception as error:

            message = (
                f"Nexus execution failed: "
                f"{type(error).__name__}: {error}"
            )

            st.error(message)

            st.session_state.chat_history.append({
                "role": "assistant",
                "content": message,
            })


def analytics_page():

    st.title("Platform Analytics")

    a, b, c = st.columns(3)

    a.metric("Tool Executions", total)
    b.metric("Successful Calls", successful)
    c.metric("Failed Calls", failed)

    st.metric("Success Rate", f"{success_rate:.1f}%")

    if tool_events:

        rows = []

        for event in tool_events:

            details = event.get("details", {})

            rows.append({
                "Server": details.get("server"),
                "Tool": details.get("tool"),
                "Success": details.get("success"),
                "Duration": details.get("duration_seconds"),
            })

        st.dataframe(
            rows,
            use_container_width=True,
            hide_index=True,
        )

    else:
        st.info("No execution analytics available yet.")

    if evaluation:
        st.subheader("Evaluation Report")
        st.json(evaluation)


def memory_page():

    st.title("Agent Memory")

    st.metric("Current Session", st.session_state.session_id[:12])

    if st.session_state.chat_history:

        for message in st.session_state.chat_history:

            st.markdown(
                f"**{message['role'].title()}:** "
                f"{message['content']}"
            )

    else:
        st.caption("No messages in this session yet.")


def settings_page():

    st.title("Platform Settings")

    st.subheader("LLM Configuration")

    st.code(
        "Provider: Ollama\n"
        "Endpoint: http://localhost:11434/v1\n"
        "Model: Configured through .env"
    )

    st.subheader("Project Directory")
    st.code(str(ROOT))

    st.subheader("Session ID")
    st.code(st.session_state.session_id)

    if st.button("Clear current chat"):
        st.session_state.chat_history = []
        st.rerun()

    if st.button("Create new session"):
        st.session_state.session_id = str(uuid.uuid4())
        st.session_state.chat_history = []
        st.rerun()


# =========================================================
# PAGE ROUTER
# =========================================================

page_functions = {
    "Dashboard": dashboard,
    "AI Agents": agent_page,
    "Workflows": workflows_page,
    "MCP Servers": mcp_page,
    "AI Chat": chat_page,
    "Analytics": analytics_page,
    "Memory": memory_page,
    "Settings": settings_page,
}

page_functions[st.session_state.page]()


# =========================================================
# FOOTER
# =========================================================

st.divider()

st.markdown("""
<div style="
    text-align:center;
    color:#79688d;
    font-size:10px;
    letter-spacing:2px;
    padding:10px;
">
    ⚡ NEXUS · MULTI-SERVER AI AGENT PLATFORM
</div>
""", unsafe_allow_html=True)
