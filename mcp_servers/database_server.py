
import sqlite3
from pathlib import Path

from fastmcp import FastMCP

mcp = FastMCP("Nexus Database Server")

DB_PATH = Path(__file__).resolve().parent.parent / "database" / "nexus.db"


def get_connection():
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(DB_PATH)
    connection.row_factory = sqlite3.Row
    return connection


@mcp.tool()
def list_tables() -> list:
    """List all tables in the Nexus SQLite database."""

    with get_connection() as connection:
        cursor = connection.execute(
            """
            SELECT name
            FROM sqlite_master
            WHERE type = 'table'
            AND name NOT LIKE 'sqlite_%'
            """
        )

        return [row["name"] for row in cursor.fetchall()]


@mcp.tool()
def describe_table(table_name: str) -> list:
    """Get the columns and data types of a database table."""

    with get_connection() as connection:
        tables = [
            row["name"]
            for row in connection.execute(
                "SELECT name FROM sqlite_master WHERE type='table'"
            ).fetchall()
        ]

        if table_name not in tables:
            return [{"error": f"Table '{table_name}' does not exist."}]

        cursor = connection.execute(
            f'PRAGMA table_info("{table_name}")'
        )

        return [dict(row) for row in cursor.fetchall()]


@mcp.tool()
def read_query(query: str) -> list:
    """Execute a read-only SQL SELECT query."""

    if not query.strip().lower().startswith("select"):
        return [{"error": "Only SELECT queries are allowed."}]

    with get_connection() as connection:
        connection.execute("PRAGMA query_only = ON")
        cursor = connection.execute(query)

        return [dict(row) for row in cursor.fetchall()]


@mcp.tool()
def execute_write(query: str) -> str:
    """Execute an INSERT, UPDATE, or DELETE query."""

    allowed = ("insert", "update", "delete")
    normalized = query.strip().lower()

    if not normalized.startswith(allowed):
        return "Error: Only INSERT, UPDATE, and DELETE are allowed."

    try:
        with get_connection() as connection:
            connection.execute(query)
            connection.commit()

        return "Database operation completed successfully."

    except sqlite3.Error as error:
        return f"Database error: {error}"

@mcp.tool()
def initialize_database() -> str:
    """Create the initial Nexus database tables."""

    with get_connection() as connection:
        connection.execute("""
            CREATE TABLE IF NOT EXISTS tasks (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                title TEXT NOT NULL,
                description TEXT,
                status TEXT DEFAULT 'pending',
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)

        connection.execute("""
            CREATE TABLE IF NOT EXISTS agent_logs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                task_id INTEGER,
                action TEXT NOT NULL,
                result TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)

    return "Nexus database initialized successfully."
if __name__ == "__main__":
    mcp.run()
