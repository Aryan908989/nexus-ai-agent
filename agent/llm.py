
import os

from dotenv import load_dotenv
from openai import OpenAI

load_dotenv(override=True)


class LLMClient:

    def __init__(self):
        self.client = OpenAI(
            base_url=os.getenv(
                "BASE_URL",
                "http://localhost:11434/v1"
            ),
            api_key=os.getenv("API_KEY", "ollama"),
            timeout=180.0,
        )

        self.model = os.getenv("MODEL", "qwen:latest")

    def generate_completion(
        self,
        messages,
        temperature=0,
        max_tokens=1024,
    ):
        return self.client.chat.completions.create(
            model=self.model,
            messages=messages,
            temperature=temperature,
            max_tokens=max_tokens,
            extra_body={
                "think": False,
                "options": {
                    "num_predict": max_tokens,
                },
            },
        )

    def generate_response(
        self,
        messages,
        temperature=0,
        max_tokens=1024,
    ):
        response = self.generate_completion(
            messages=messages,
            temperature=temperature,
            max_tokens=max_tokens,
        )

        if not response.choices:
            raise RuntimeError("Ollama returned no completion choices.")

        content = response.choices[0].message.content

        if isinstance(content, list):
            content = "".join(
                item.text
                for item in content
                if getattr(item, "text", None)
            )

        return content.strip() if content else ""
