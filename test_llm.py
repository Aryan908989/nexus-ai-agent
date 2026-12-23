
from agent.llm import LLMClient


llm = LLMClient()

response = llm.generate_response([
    {
        "role": "user",
        "content": "Introduce yourself in one sentence."
    }
])

print(response)
