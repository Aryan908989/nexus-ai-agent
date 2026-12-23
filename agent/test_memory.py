
from agent.memory import NexusMemory

memory = NexusMemory()

session_id = "nexus_test_session"

memory.save(
    session_id,
    "user",
    "List all my GitHub repositories."
)

memory.save(
    session_id,
    "assistant",
    "Found 6 GitHub repositories.",
    metadata={"tool": "github.list_repositories"}
)

print("\nSAVED MEMORIES")
print("==============")

for item in memory.get_recent(session_id):
    print(item)

print("\nSEARCH RESULTS")
print("==============")

for item in memory.search(session_id, "GitHub"):
    print(item)

print("\nSESSIONS")
print("========")

for session in memory.get_sessions():
    print(session)
