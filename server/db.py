"""Единственное место, где есть SQL.

Таблицы:
- circuits: схемы пользователя. Поле `anf` хранит JSON-сериализованные
  коэффициенты Жегалкина — список списков 0/1, по одному списку на выход,
  длина каждого списка равна 2^n.
- runs: история запусков синтеза для каждой схемы (payload — JSON с результатами).
- benchmarks: результаты полных переборов (payload — JSON с таблицей и гистограммами).
"""

from __future__ import annotations

import json
import sqlite3
import uuid
from contextlib import contextmanager
from datetime import datetime, timezone

from .config import DB_PATH


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


@contextmanager
def conn():
    c = sqlite3.connect(DB_PATH)
    c.row_factory = sqlite3.Row
    try:
        yield c
        c.commit()
    except Exception:
        c.rollback()
        raise
    finally:
        c.close()


SCHEMA = """
CREATE TABLE IF NOT EXISTS circuits (
    id TEXT PRIMARY KEY, name TEXT NOT NULL,
    n INTEGER NOT NULL, m INTEGER NOT NULL,
    anf TEXT NOT NULL, created_at TEXT, updated_at TEXT
);
CREATE TABLE IF NOT EXISTS runs (
    id TEXT PRIMARY KEY, circuit_id TEXT NOT NULL,
    payload TEXT NOT NULL, created_at TEXT,
    FOREIGN KEY (circuit_id) REFERENCES circuits(id)
);
CREATE TABLE IF NOT EXISTS benchmarks (
    id TEXT PRIMARY KEY, case_key TEXT NOT NULL,
    payload TEXT NOT NULL, created_at TEXT
);
"""
# ... остальное без изменений
