import logging
import os

import pandas as pd
import psycopg
from psycopg.rows import dict_row

logger = logging.getLogger("app.portfolio_db")

SEED_SQL_PATH = os.path.join(os.path.dirname(__file__), "seed_portfolios.sql")

_db_url: str | None = None


def init_portfolios(db_url: str) -> None:
    """Create the portfolios table and (idempotently) seed it from seed_portfolios.sql.

    The seed script uses ON CONFLICT (client_id, symbol) DO NOTHING, so running it on
    every startup safely inserts any newly added holdings without duplicating existing rows.
    """
    global _db_url
    _db_url = db_url

    with psycopg.connect(db_url, autocommit=True) as conn:
        with conn.cursor() as cur:
            before = _count(cur)

            with open(SEED_SQL_PATH, "r") as f:
                sql = f.read()
            cur.execute(sql)

            after = _count(cur)
            logger.info(
                "portfolios.seed_applied",
                extra={
                    "event": "portfolio_db",
                    "rows_before": before,
                    "rows_after": after,
                    "rows_inserted": after - before,
                },
            )


def _table_exists(cur) -> bool:
    cur.execute("SELECT to_regclass('public.portfolios')")
    return cur.fetchone()[0] is not None


def _count(cur) -> int:
    if not _table_exists(cur):
        return 0
    cur.execute("SELECT COUNT(*) FROM portfolios")
    return cur.fetchone()[0]


def load_portfolios_df() -> pd.DataFrame:
    """Load all portfolio rows from Postgres into a DataFrame."""
    if _db_url is None:
        raise RuntimeError("Portfolio DB not initialised. Call init_portfolios(db_url) first.")
    with psycopg.connect(_db_url, row_factory=dict_row) as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT client_id, symbol, security_name, asset_class,
                       quantity, purchase_date, purchase_price, sector
                FROM portfolios
                ORDER BY client_id, id
                """
            )
            rows = cur.fetchall()
    df = pd.DataFrame(rows)
    if not df.empty:
        df["quantity"] = pd.to_numeric(df["quantity"])
        df["purchase_price"] = pd.to_numeric(df["purchase_price"])
        df["purchase_date"] = df["purchase_date"].astype(str)
    return df
