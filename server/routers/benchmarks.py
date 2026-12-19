from fastapi import APIRouter
from .. import db, schemas
from ..services import benchmark

router = APIRouter(prefix="/api/benchmarks", tags=["benchmarks"])


@router.post("", response_model=schemas.BenchmarkOut)
def run(req: schemas.BenchmarkRequest):
    res = benchmark.run_benchmark(req.case_key)
    db.save_benchmark(req.case_key, res)
    return res
