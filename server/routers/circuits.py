from fastapi import APIRouter, Depends, HTTPException
from .. import db, schemas
from ..services import analysis

router = APIRouter(prefix="/api/circuits", tags=["circuits"])


@router.post("", response_model=schemas.CircuitOut, status_code=201)
def create(data: schemas.CircuitCreate):
    return db.create_circuit(data.model_dump())


@router.get("", response_model=list[schemas.CircuitOut])
def list_all(limit: int = 50, offset: int = 0):
    return db.list_circuits(limit, offset)


@router.get("/{cid}", response_model=schemas.CircuitOut)
def read(cid: str):
    c = db.get_circuit(cid)
    if not c:
        raise HTTPException(404, "схема не найдена")
    return c


@router.put("/{cid}", response_model=schemas.CircuitOut)
def update(cid: str, data: schemas.CircuitCreate):
    c = db.update_circuit(cid, data.model_dump())
    if not c:
        raise HTTPException(404, "схема не найдена")
    return c


@router.delete("/{cid}", status_code=204)
def delete(cid: str):
    if not db.delete_circuit(cid):
        raise HTTPException(404, "схема не найдена")


@router.get("/{cid}/analysis", response_model=schemas.AnalysisOut)
def analyze(cid: str):
    c = db.get_circuit(cid)
    if not c:
        raise HTTPException(404, "схема не найдена")
    return analysis.analyze(c["n"], c["m"], c["anf"])
