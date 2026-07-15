from langgraph.checkpoint.postgres import PostgresSaver
import psycopg


def get_checkpointer(db_url: str) -> PostgresSaver:
    conn = psycopg.connect(db_url, autocommit=True)
    checkpointer = PostgresSaver(conn)
    checkpointer.setup()
    return checkpointer
