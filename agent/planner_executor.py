
import json


class PlannerExecutor:

    def __init__(self, manager, registry):
        self.manager = manager
        self.registry = registry

        self.tool_map = {}

        for tool_id, tool in registry.get_all_tools().items():
            self.tool_map[tool_id] = {
                "server": tool["server"],
                "name": tool["name"]
            }

    async def execute_plan(self, plan):

        results = []

        print("\n========== NEXUS PLAN EXECUTION ==========")
        print("Goal:", plan["goal"])

        for step in plan["steps"]:

            tool_id = step["tool_id"]
            arguments = step.get("arguments", {})

            print(
                f"\n[Step {step['step']}] "
                f"{step['description']}"
            )

            if tool_id not in self.tool_map:
                result = {
                    "step": step["step"],
                    "tool": tool_id,
                    "success": False,
                    "result": "Tool not registered."
                }

                results.append(result)
                break

            tool = self.tool_map[tool_id]

            try:
                output = await self.manager.execute_tool(
                    server_name=tool["server"],
                    tool_name=tool["name"],
                    arguments=arguments
                )

                if output.is_error:
                    raise RuntimeError(str(output))

                if output.structured_content is not None:
                    content = json.dumps(
                        output.structured_content,
                        default=str
                    )
                else:
                    content = "\n".join(
                        getattr(item, "text", str(item))
                        for item in output.content
                    )

                results.append({
                    "step": step["step"],
                    "tool": tool_id,
                    "success": True,
                    "result": content
                })

                print("[Nexus] Step completed.")

            except Exception as error:

                results.append({
                    "step": step["step"],
                    "tool": tool_id,
                    "success": False,
                    "result": str(error)
                })

                print("[Nexus] Step failed:", error)
                break

        return results
