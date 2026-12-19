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


def init():
    with conn() as c:
        c.executescript(SCHEMA)


def create_circuit(data: dict) -> dict:
    cid = uuid.uuid4().hex[:12]
    row = {**data, "id": cid, "created_at": _now(), "updated_at": _now()}
    with conn() as c:
        c.execute(
            "INSERT INTO circuits VALUES (:id,:name,:n,:m,:anf,:created_at,:updated_at)",
            {**row, "anf": json.dumps(data["anf"])},
        )
    return row


def get_circuit(cid: str):
    with conn() as c:
        r = c.execute("SELECT * FROM circuits WHERE id=?", (cid,)).fetchone()
    return _circuit_row(r) if r else None


def list_circuits(limit=50, offset=0):
    with conn() as c:
        rs = c.execute(
            "SELECT * FROM circuits ORDER BY updated_at DESC LIMIT ? OFFSET ?",
            (limit, offset),
        ).fetchall()
    return [_circuit_row(r) for r in rs]


def update_circuit(cid: str, data: dict):
    with conn() as c:
        r = c.execute(
            "UPDATE circuits SET name=:name,n=:n,m=:m,anf=:anf,updated_at=:u WHERE id=:id",
            {**data, "anf": json.dumps(data["anf"]), "u": _now(), "id": cid},
        )
        if r.rowcount == 0:
            return None

        # Читаем обновлённую запись в том же соединении и транзакции.
        updated = c.execute(
            "SELECT * FROM circuits WHERE id=?", (cid,)
        ).fetchone()
        return _circuit_row(updated) if updated else None


def delete_circuit(cid: str) -> bool:
    with conn() as c:
        r = c.execute("DELETE FROM circuits WHERE id=?", (cid,))
        return r.rowcount > 0


def _circuit_row(r):
    d = dict(r)
    d["anf"] = json.loads(d["anf"])
    return d


def save_benchmark(case_key: str, payload: dict) -> str:
    bid = uuid.uuid4().hex[:12]
    with conn() as c:
        c.execute(
            "INSERT INTO benchmarks VALUES (?,?,?,?)",
            (bid, case_key, json.dumps(payload, ensure_ascii=False), _now()),
        )
    return bid
