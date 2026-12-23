# ⚡ Nexus — Multi-Server AI Agent Platform

<p align="center">
  <b>An AI-powered platform that connects multiple MCP servers and enables intelligent tool-based task execution.</b>
</p>

<p align="center">
  Python • Ollama • Qwen • MCP • FastMCP • Streamlit
</p>

---

## 🚀 Overview

**Nexus** is a multi-server AI agent platform designed to go beyond traditional chatbot interactions.

It aims to understand natural-language requests, identify relevant tools, generate execution plans, and perform tasks by interacting with multiple external services through the Model Context Protocol (MCP).

The platform follows a modular architecture where different MCP servers provide capabilities such as filesystem access, GitHub operations, database interaction, and browser automation.

## ✨ Key Features

- **AI-powered planning:** Converts user instructions into structured execution plans.
- **MCP integration:** Connects to multiple MCP servers.
- **Dynamic tool discovery:** Discovers tools exposed by connected servers.
- **Filesystem integration:** Enables file and directory operations.
- **GitHub integration:** Supports repository-related operations.
- **Browser automation:** Integrates browser capabilities through Playwright MCP.
- **Database integration:** Supports database-related operations.
- **Local LLM support:** Uses Ollama to run language models locally.
- **Interactive dashboard:** Provides a Streamlit-based interface.

## 🏗️ Architecture

```text
              USER REQUEST
                   |
                   v
            STREAMLIT UI
                   |
                   v
             AI PLANNER
                   |
                   v
          MCP CLIENT MANAGER
                   |
                   v
             TOOL REGISTRY
                   |
          +--------+--------+
          |        |        |
          v        v        v
      Filesystem GitHub  Browser
         MCP      MCP      MCP
          |        |        |
          +--------+--------+
                   |
                   v
            TOOL EXECUTION
                   |
                   v
            RESULTS / OUTPUT
                   |
                   v
              USER RESPONSE
```

## 🛠️ Tech Stack

| Technology | Purpose |
|---|---|
| Python | Core development |
| Ollama | Local LLM runtime |
| Qwen | Language model |
| OpenAI SDK | LLM communication |
| Model Context Protocol | Tool integration |
| FastMCP | MCP client and server development |
| Streamlit | User interface |
| Playwright | Browser automation |
| uv | Python dependency management |

## 📁 Project Structure

```text
nexus-ai-agent/
│
├── agent/
│   ├── llm.py
│   ├── planner.py
│   └── planner_executor.py
│
├── mcp_clients/
│   ├── client_manager.py
│   ├── server_loader.py
│   └── tool_registry.py
│
├── mcp_servers/
├── integrations/
├── database/
├── config/
├── evaluation/
├── reports/
│
├── app.py
├── test