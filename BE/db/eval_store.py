import logging
import os
import uuid
from datetime import datetime

import psycopg
from psycopg.rows import dict_row

logger = logging.getLogger("app.eval_store")

SEED_SQL_PATH = os.path.join(os.path.dirname(__file__), "seed_eval_cases.sql")

RESULTS_DDL = """
CREATE TABLE IF NOT EXISTS eval_results (
    id              TEXT PRIMARY KEY,
    run_id          TEXT NOT NULL,
    case_id         INTEGER NOT NULL,
    client_id       TEXT NOT NULL,
    query           TEXT NOT NULL,
    expected_answer TEXT NOT NULL,
    actual_answer   TEXT NOT NULL DEFAULT '',
    passed          BOOLEAN NOT NULL,
    reason          TEXT NOT NULL DEFAULT '',
    created_at      TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS idx_eval_results_run ON eval_results (run_id, created_at);
"""


class EvalStore:
    def __init__(self, db_url: str):
        self.conn = psycopg.connect(db_url, autocommit=True, row_factory=dict_row)
        self._init()

    def _init(self):
        with self.conn.cursor() as cur:
            with open(SEED_SQL_PATH, "r") as f:
                cur.execute(f.read())
            cur.execute(RESULTS_DDL)
            cur.execute("SELECT COUNT(*) AS n FROM eval_cases")
            count = cur.fetchone()["n"]
        logger.info("eval_store.ready", extra={"event": "eval_store", "cases": count})

    def get_cases(self) -> list[dict]:
        with self.conn.cursor() as cur:
            cur.execute(
                """
                SELECT id, client_id, query, expected_answer, category
                FROM eval_cases
                ORDER BY id
                """
            )
            return cur.fetchall()

    def save_result(
        self,
        run_id: str,
        case_id: int,
        client_id: str,
        query: str,
        expected_answer: str,
        actual_answer: str,
        passed: bool,
        reason: str,
    ) -> None:
        with self.conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO eval_results
                    (id, run_id, case_id, client_id, query, expected_answer,
                     actual_answer, passed, reason)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
                """,
                (
                    str(uuid.uuid4()),
                    run_id,
                    case_id,
                    client_id,
                    query,
                    expected_answer,
                    actual_answer,
                    passed,
                    reason,
                ),
            )

    def close(self):
        try:
            self.conn.close()
        except Exception:
            pass
