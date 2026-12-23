
import json
from pathlib import Path
from datetime import datetime, timezone


class NexusMonitor:

    def __init__(self, report_dir="reports/runtime"):
        self.report_dir = Path(report_dir)
        self.report_dir.mkdir(parents=True, exist_ok=True)
        self.events = []

    def record(self, event_type, details=None):

        event = {
            "event": event_type,
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "details": details or {}
        }

        self.events.append(event)
        return event

    def record_request(self, user_input, selected_servers):
        return self.record("request", {
            "input": user_input,
            "selected_servers": selected_servers
        })

    def record_tool_execution(
        self,
        server,
        tool,
        success,
        duration=None,
        error=None
    ):
        return self.record("tool_execution", {
            "server": server,
            "tool": tool,
            "success": success,
            "duration_seconds": duration,
            "error": error
        })

    def record_response(self, response):
        return self.record("response", {
            "response_present": bool(response and response.strip()),
            "response_length": len(response or "")
        })

    def get_summary(self):

        tool_events = [
            event for event in self.events
            if event["event"] == "tool_execution"
        ]

        successful = sum(
            event["details"]["success"]
            for event in tool_events
        )

        failed = len(tool_events) - successful

        return {
            "total_events": len(self.events),
            "total_tool_calls": len(tool_events),
            "successful_tool_calls": successful,
            "failed_tool_calls": failed,
            "success_rate": round(
                successful / len(tool_events), 3
            ) if tool_events else 0
        }

    def save_report(self):

        report = {
            "generated_at": datetime.now(timezone.utc).isoformat(),
            "summary": self.get_summary(),
            "events": self.events
        }

        path = self.report_dir / "runtime_report.json"

        with open(path, "w", encoding="utf-8") as file:
            json.dump(report, file, indent=4)

        return path
