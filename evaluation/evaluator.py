
import json
from pathlib import Path
from datetime import datetime, timezone


class NexusEvaluator:

    def __init__(self, report_dir="reports/evaluation"):
        self.report_dir = Path(report_dir)
        self.report_dir.mkdir(parents=True, exist_ok=True)
        self.results = []

    def evaluate_tool_selection(self, expected, selected):

        expected = set(expected)
        selected = set(selected)

        true_positive = len(expected & selected)
        false_positive = len(selected - expected)
        false_negative = len(expected - selected)

        precision = (
            true_positive / (true_positive + false_positive)
            if true_positive + false_positive else 0
        )

        recall = (
            true_positive / (true_positive + false_negative)
            if true_positive + false_negative else 0
        )

        f1 = (
            2 * precision * recall / (precision + recall)
            if precision + recall else 0
        )

        return {
            "expected": sorted(expected),
            "selected": sorted(selected),
            "precision": round(precision, 3),
            "recall": round(recall, 3),
            "f1_score": round(f1, 3)
        }

    def evaluate_execution(self, execution_results):

        total = len(execution_results)
        successful = sum(
            1 for result in execution_results
            if result.get("success", False)
        )

        return {
            "total_steps": total,
            "successful_steps": successful,
            "failed_steps": total - successful,
            "success_rate": round(
                successful / total if total else 0,
                3
            )
        }

    def evaluate_response(self, response):

        return {
            "response_present": bool(response and response.strip()),
            "response_length": len(response or ""),
            "empty_response": not bool(response and response.strip())
        }

    def add_result(
        self,
        test_name,
        tool_selection,
        execution,
        response
    ):

        result = {
            "test_name": test_name,
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "tool_selection": tool_selection,
            "execution": execution,
            "response": response
        }

        self.results.append(result)

        return result

    def generate_report(self):

        report = {
            "generated_at": datetime.now(timezone.utc).isoformat(),
            "total_tests": len(self.results),
            "results": self.results
        }

        report_path = (
            self.report_dir / "evaluation_report.json"
        )

        with open(report_path, "w", encoding="utf-8") as file:
            json.dump(report, file, indent=4)

        return report_path

    def print_summary(self):

        print("\n========== NEXUS EVALUATION ==========")

        for result in self.results:

            print(f"\nTest: {result['test_name']}")

            print(
                "Tool F1:",
                result["tool_selection"]["f1_score"]
            )

            print(
                "Execution success:",
                result["execution"]["success_rate"]
            )

            print(
                "Response present:",
                result["response"]["response_present"]
            )

        report_path = self.generate_report()

        print("\nReport saved:", report_path)
