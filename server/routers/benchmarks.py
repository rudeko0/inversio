"""Роутер перебора: запускает тяжёлую задачу в thread pool."""

from __future__ import annotations

import asyncio

from fastapi import APIRouter

from .. import db, schemas
from ..services import benchmark

router = APIRouter(prefix="/api/benchmarks", tags=["benchmarks"])


@router.post("", response_model=schemas.BenchmarkOut)
async def run(req: schemas.BenchmarkRequest):
    # offload в thread pool, чтобы не блокировать event loop
    res = await asyncio.to_thread(benchmark.run_benchmark, req.case_key)
    db.save_benchmark(req.case_key, res)
    return res
