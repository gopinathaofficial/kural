"""Postgres checkpointer helpers."""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager

from langgraph.checkpoint.postgres import PostgresSaver
from psycopg import Connection
from psycopg.rows import dict_row

from kural.config import Settings, get_settings


@contextmanager
def checkpointer_for(settings: Settings | None = None) -> Iterator[PostgresSaver]:
    cfg = settings or get_settings()
    conn = Connection.connect(cfg.psycopg_dsn, autocommit=True, row_factory=dict_row)
    try:
        saver = PostgresSaver(conn)
        saver.setup()
        yield saver
    finally:
        conn.close()
