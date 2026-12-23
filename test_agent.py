import asyncio

from agent.orchestrator import NexusAgent


async def main():

    agent = NexusAgent(session_id="nexus_main_session")

    try:
        await agent.connect()

        print("\n========== NEXUS AI AGENT ==========")
        print("Type 'exit' to quit.\n")

        while True:

            user_input = input("You: ").strip()

            if user_input.lower() == "exit":
                break

            if not user_input:
                continue

            response = await agent.run(user_input)

            print("\nNexus:", response)

    finally:
        await agent.close()


if __name__ == "__main__":
    asyncio.run(main())