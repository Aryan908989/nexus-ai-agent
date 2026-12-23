
from agent.planner import NexusPlanner

planner = NexusPlanner()

available_tools = [
    {
        "tool_id": "github.list_repositories",
        "description": "List GitHub repositories."
    },
    {
        "tool_id": "database.list_tables",
        "description": "List database tables."
    },
    {
        "tool_id": "filesystem.list_directory",
        "description": "List directory contents."
    }
]

plan = planner.create_plan(
    "List my GitHub repositories and show my database tables.",
    available_tools
)

print("\nNEXUS EXECUTION PLAN")
print("====================")
print(plan)
