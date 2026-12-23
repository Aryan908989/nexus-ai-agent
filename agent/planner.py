
import json
import re

from agent.llm import LLMClient


class NexusPlanner:

    def __init__(self):
        self.llm = LLMClient()

    def _extract_json(self, content):

        content = content.strip()

        content = re.sub(
            r"^```(?:json)?\s*",
            "",
            content,
            flags=re.IGNORECASE
        )

        content = re.sub(r"\s*```$", "", content)

        start = content.find("{")

        if start == -1:
            raise ValueError("No JSON object found in planner response.")

        decoder = json.JSONDecoder()
        plan, _ = decoder.raw_decode(content[start:])

        return plan

    def _validate_plan(self, plan, available_ids):

        if not isinstance(plan, dict):
            raise ValueError("Plan must be a JSON object.")

        if not isinstance(plan.get("steps"), list):
            raise ValueError("Plan steps must be a list.")

        plan.setdefault("goal", "Complete user request")

        for index, step in enumerate(plan["steps"], start=1):

            if not isinstance(step, dict):
                raise ValueError(f"Step {index} must be an object.")

            tool_id = step.get("tool_id")

            if tool_id not in available_ids:
                raise ValueError(
                    f"Unavailable tool selected: {tool_id}"
                )

            arguments = step.get("arguments", {})

            if not isinstance(arguments, dict):
                raise ValueError(
                    f"Arguments for step {index} must be an object."
                )

            step["step"] = index
            step["arguments"] = arguments
            step.setdefault("description", "Execute tool")

        return plan

    def create_plan(self, user_request, available_tools):

        tools = [
            {
                "tool_id": tool["tool_id"],
                "description": tool.get("description", "")
            }
            for tool in available_tools
        ]

        if not tools:
            return {
                "goal": user_request,
                "steps": []
            }

        available_ids = {
            tool["tool_id"] for tool in tools
        }

        prompt = f"""
You are Nexus, an AI agent planner.

Create a short executable plan for the user's request.

AVAILABLE TOOLS:
{json.dumps(tools, separators=(",", ":"))}

USER REQUEST:
{user_request}

RULES:
- Select tools only from AVAILABLE TOOLS.
- Use exact tool IDs.
- Never invent tool arguments.
- Arguments must be JSON objects.
- Use multiple steps only when necessary.
- Return an empty steps list if no tool is needed.
- Return valid JSON only.
- No explanations, markdown or reasoning.

OUTPUT FORMAT:
{{
  "goal": "Short goal",
  "steps": [
    {{
      "step": 1,
      "tool_id": "server.tool_name",
      "arguments": {{}},
      "description": "Action description"
    }}
  ]
}}
"""

        last_error = None

        for attempt in range(2):

            try:

                print(
                    f"[NEXUS PLANNER] Attempt {attempt + 1}/2"
                )

                response = self.llm.client.chat.completions.create(
                    model=self.llm.model,
                    messages=[
                        {
                            "role": "system",
                            "content": (
                                "You are a fast tool planner. "
                                "Do not think or explain. "
                                "Return compact valid JSON only."
                            )
                        },
                        {
                            "role": "user",
                            "content": prompt
                        }
                    ],
                    temperature=0,
                    max_tokens=512,
                    extra_body={
                        "think": False,
                        "options": {
                            "num_predict": 512
                        }
                    }
                )

                if not response.choices:
                    raise ValueError("Ollama returned no choices.")

                choice = response.choices[0]
                message = choice.message
                content = message.content

                print(
                    "[NEXUS PLANNER] Finish reason:",
                    choice.finish_reason
                )

                print(
                    "[NEXUS PLANNER] Raw response:",
                    repr(content)
                )

                if isinstance(content, list):
                    content = "".join(
                        item.text
                        for item in content
                        if getattr(item, "text", None)
                    )

                if not content or not content.strip():
                    raise ValueError(
                        "Empty planner response. "
                        f"Finish reason: {choice.finish_reason}"
                    )

                plan = self._extract_json(content)

                plan = self._validate_plan(
                    plan,
                    available_ids
                )

                print(
                    "[NEXUS PLANNER] Plan created successfully."
                )

                return plan

            except Exception as error:

                last_error = error

                print(
                    f"[NEXUS PLANNER] Attempt "
                    f"{attempt + 1} failed: {error}"
                )

        raise RuntimeError(
            f"Planner failed after 2 attempts: {last_error}"
        )
