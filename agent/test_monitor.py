
from agent.monitor import NexusMonitor

monitor = NexusMonitor()

monitor.record_request(
    "List my GitHub repositories",
    ["github"]
)

monitor.record_tool_execution(
    server="github",
    tool="list_repositories",
    success=True,
    duration=1.25
)

monitor.record_response(
    "Found 6 GitHub repositories."
)

print("RUNTIME SUMMARY")
print("================")

print(monitor.get_summary())

print("\nReport saved:")
print(monitor.save_report())
