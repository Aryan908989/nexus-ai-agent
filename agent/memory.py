
import sqlite3
import json
from datetime import datetime, timezone
from pathlib import Path


class NexusMemory:

    def __init__(self, db_path=None):
        if db_path is None:
            project_root = Path(__file__).resolve().parent.parent
            db_path = project_root / "database" / "nexus_memory.db"

        self.db_path = str(db_path)
        self._initialize()

    def _connect(self):
        return sqlite3.connect(self.db_path)

    def _initialize(self):
        with self._connect() as conn:
            conn.execute("""
                CREATE TABLE IF NOT EXISTS memories (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    session_id TEXT NOT NULL,
                    role TEXT NOT NULL,
                    content TEXT NOT NULL,
                    metadata TEXT,
                    created_at TEXT NOT NULL
                )
            """)

            conn.execute("""
                CREATE INDEX IF NOT EXISTS idx_memory_session
                ON memories(session_id, id)
            """)

    def save(self, session_id, role, content, metadata=None):

        with self._connect() as conn:
            cursor = conn.execute("""
                INSERT INTO memories (
                    session_id,
                    role,
                    content,
                    metadata,
                    created_at
                )
                VALUES (?, ?, ?, ?, ?)
            """, (
                session_id,
                role,
                content,
                json.dumps(metadata or {}, default=str),
                datetime.now(timezone.utc).isoformat()
            ))

            return cursor.lastrowid

    def get_recent(self, session_id, limit=10):

        with self._connect() as conn:
            rows = conn.execute("""
                SELECT role, content, metadata, created_at
                FROM memories
                WHERE session_id = ?
                ORDER BY id DESC
                LIMIT ?
            """, (session_id, limit)).fetchall()

        rows.reverse()

        return [
            {
                "role": role,
                "content": content,
                "metadata": json.loads(metadata or "{}"),
                "created_at": created_at
            }
            for role, content, metadata, created_at in rows
        ]

    def search(self, session_id, keyword, limit=10):

        with self._connect() as conn:
            rows = conn.execute("""
                SELECT role, content, metadata, created_at
                FROM memories
                WHERE session_id = ?
                AND content LIKE ?
                ORDER BY id DESC
                LIMIT ?
            """, (
                session_id,
                f"%{keyword}%",
                limit
            )).fetchall()

        return [
            {
                "role": role,
                "content": content,
                "metadata": json.loads(metadata or "{}"),
                "created_at": created_at
            }
            for role, content, metadata, created_at in rows
        ]

    def clear_session(self, session_id):

        with self._connect() as conn:
            conn.execute("""
                DELETE FROM memories
                WHERE session_id = ?
            """, (session_id,))

    def get_sessions(self):

        with self._connect() as conn:
            rows = conn.execute("""
                SELECT session_id, COUNT(*), MAX(created_at)
                FROM memories
                GROUP BY session_id
                ORDER BY MAX(created_at) DESC
            """).fetchall()

        return [
            {
                "session_id": session_id,
                "message_count": count,
                "last_activity": last_activity
            }
            for session_id, count, last_activity in rows
        ]
