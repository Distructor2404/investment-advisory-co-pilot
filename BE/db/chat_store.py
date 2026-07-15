import uuid
from datetime import datetime, timezone

import psycopg
from psycopg.rows import dict_row

CREATE_TABLES_SQL = """
CREATE TABLE IF NOT EXISTS chat_threads (
    id          TEXT PRIMARY KEY,
    client_id   TEXT NOT NULL,
    title       TEXT NOT NULL DEFAULT '',
    created_at  TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at  TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS idx_chat_threads_client
    ON chat_threads (client_id, updated_at DESC);

CREATE TABLE IF NOT EXISTS chat_messages (
    id          TEXT PRIMARY KEY,
    thread_id   TEXT NOT NULL REFERENCES chat_threads(id) ON DELETE CASCADE,
    role        TEXT NOT NULL,
    content     TEXT NOT NULL DEFAULT '',
    created_at  TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS idx_chat_messages_thread
    ON chat_messages (thread_id, created_at ASC);
"""


class ChatStore:
    def __init__(self, db_url: str):
        self.conn = psycopg.connect(db_url, autocommit=True, row_factory=dict_row)
        self._ensure_tables()

    def _ensure_tables(self):
        with self.conn.cursor() as cur:
            cur.execute(CREATE_TABLES_SQL)

    # ── Threads ──────────────────────────────────────────────

    def ensure_thread(self, thread_id: str, client_id: str, title: str = ""):
        with self.conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO chat_threads (id, client_id, title)
                VALUES (%s, %s, %s)
                ON CONFLICT (id) DO UPDATE SET updated_at = now()
                RETURNING id
                """,
                (thread_id, client_id, title),
            )
            return cur.fetchone()

    def update_thread_title(self, thread_id: str, title: str):
        with self.conn.cursor() as cur:
            cur.execute(
                "UPDATE chat_threads SET title = %s, updated_at = now() WHERE id = %s AND title = ''",
                (title, thread_id),
            )

    def get_threads(self, client_id: str) -> list[dict]:
        with self.conn.cursor() as cur:
            cur.execute(
                """
                SELECT id, client_id, title, created_at, updated_at
                FROM chat_threads
                WHERE client_id = %s
                ORDER BY updated_at DESC
                LIMIT 50
                """,
                (client_id,),
            )
            rows = cur.fetchall()
            for r in rows:
                for k in ("created_at", "updated_at"):
                    if isinstance(r[k], datetime):
                        r[k] = r[k].isoformat()
            return rows

    def delete_thread(self, thread_id: str, client_id: str) -> bool:
        with self.conn.cursor() as cur:
            cur.execute(
                "DELETE FROM chat_threads WHERE id = %s AND client_id = %s",
                (thread_id, client_id),
            )
            return cur.rowcount > 0

    # ── Messages ─────────────────────────────────────────────

    def add_message(self, thread_id: str, role: str, content: str) -> dict:
        msg_id = str(uuid.uuid4())
        with self.conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO chat_messages (id, thread_id, role, content)
                VALUES (%s, %s, %s, %s)
                RETURNING id, thread_id, role, content, created_at
                """,
                (msg_id, thread_id, role, content),
            )
            row = cur.fetchone()
            cur.execute(
                "UPDATE chat_threads SET updated_at = now() WHERE id = %s",
                (thread_id,),
            )
            if row and isinstance(row["created_at"], datetime):
                row["created_at"] = row["created_at"].isoformat()
            return row

    def get_messages(self, thread_id: str) -> list[dict]:
        with self.conn.cursor() as cur:
            cur.execute(
                """
                SELECT id, thread_id, role, content, created_at
                FROM chat_messages
                WHERE thread_id = %s
                ORDER BY created_at ASC
                """,
                (thread_id,),
            )
            rows = cur.fetchall()
            for r in rows:
                if isinstance(r["created_at"], datetime):
                    r["created_at"] = r["created_at"].isoformat()
            return rows

    def close(self):
        try:
            self.conn.close()
        except Exception:
            pass
