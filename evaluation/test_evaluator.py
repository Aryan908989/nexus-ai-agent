
from evaluation.evaluator import NexusEvaluator


evaluator = NexusEvaluator()

# Test 1: GitHub routing

selection = evaluator.evaluate_tool_selection(
    expected=["github"],
    selected=["github"]
)

execution = evaluator.evaluate_execution([
    {"success": True},
    {"success": True}
])

response = evaluator.evaluate_response(
    "Here are your GitHub repositories."
)

evaluator.add_result(
    "GitHub repository listing",
    selection,
    execution,
    response
)

# Test 2: Multi-server routing

selection = evaluator.evaluate_tool_selection(
    expected=["github", "database"],
    selected=["github", "database"]
)

execution = evaluator.evaluate_execution([
    {"success": True},
    {"success": True}
])

response = evaluator.evaluate_response(
    "Retrieved GitHub repositories and database tables."
)

evaluator.add_result(
    "Multi-server execution",
    selection,
    execution,
    response
)

# Test 3: Browser routing

selection = evaluator.evaluate_tool_selection(
    expected=["playwright"],
    selected=["playwright"]
)

execution = evaluator.evaluate_execution([
    {"success": True}
])

response = evaluator.evaluate_response(
    "Example Domain"
)

evaluator.add_result(
    "Browser navigation",
    selection,
    execution,
    response
)

evaluator.print_summary()
