from fastapi import APIRouter, HTTPException
from .. import db, schemas
from ..services import synthesis

router = APIRouter(prefix="/api/circuits", tags=["invert"])


@router.post("/{cid}/invert", response_model=schemas.InvertOut)
def invert(cid: str, opts: schemas.InvertOptions):
    c = db.get_circuit(cid)
    if not c:
        raise HTTPException(404, "схема не найдена")
    try:
        res = synthesis.invert(
            c["n"],
            c["m"],
            c["anf"],
            {**opts.model_dump(), "algorithms": opts.algorithms},
        )
    except synthesis.CollisionError as e:
        raise HTTPException(422, str(e))
    return {"circuit_id": cid, **res}
