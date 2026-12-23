import json
from pathlib import Path


class MCPServerLoader:

    def __init__(self, config_path="config/mcp_servers.json"):
        self.config_path = Path(config_path)

    def load_servers(self):
        with open(self.config_path, "r", encoding="utf-8") as file:
            config = json.load(file)

        return config["servers"]