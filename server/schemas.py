"""DTO — единственный контракт между фронтом и бэком."""

from __future__ import annotations
from typing import Literal, Optional
from pydantic import BaseModel, Field, model_validator

Algo = Literal["dnf", "qm", "exact"]
CostModel = Literal["gates", "binary", "transistors"]


class CircuitCreate(BaseModel):
    name: str = Field(min_length=1, max_length=64)
    n: int = Field(ge=1, le=3)
    m: int = Field(ge=1, le=4)
    anf: list[list[int]] = Field(description="m строк по 2^n бит (0/1)")

    @model_validator(mode="after")
    def _check(self):
        if len(self.anf) != self.m:
            raise ValueError(f"ожидается {self.m} строк, получено {len(self.anf)}")
        for i, row in enumerate(self.anf):
            if len(row) != 2**self.n:
                raise ValueError(f"строка {i}: нужна длина {2**self.n}")
            if any(v not in (0, 1) for v in row):
                raise ValueError(f"строка {i}: только 0 и 1")
        return self


class CircuitUpdate(CircuitCreate):
    pass


class CircuitOut(CircuitCreate):
    id: str
    created_at: str
    updated_at: str


class Collision(BaseModel):
    y: str
    x: list[str]


class AnalysisOut(BaseModel):
    injective: bool
    reason: Optional[str] = None
    collisions: list[Collision] = []
    unreachable_count: int
    affine: bool
    rank_gf2: Optional[int] = None
    forward_table: list[dict] = []  # [{x, y, bits}]
    inverse_table: list[dict] = []  # [{y, x}]


class InvertOptions(BaseModel):
    algorithms: list[Algo] = ["dnf", "qm", "exact"]
    cost_model: CostModel = "gates"
    use_dc: bool = True
    per_output_order: bool = True
    limit: int = Field(default=6, ge=1, le=8)


class AlgoResult(BaseModel):
    algorithm: Algo
    status: Literal["ok", "unsupported", "limit", "capped", "error"]
    cost: Optional[int] = None
    gates: Optional[int] = None
    binary: Optional[int] = None
    nots: Optional[int] = None
    depth: Optional[int] = None
    transistors: Optional[int] = None
    time_ms: float = 0
    verify_pass: Optional[int] = None
    verify_total: Optional[int] = None
    optimal: Optional[bool] = None
    netlist: Optional[list[dict]] = None  # [{name, op, in}]
    outputs: Optional[list[str]] = None
    terms: Optional[list] = None  # кубы для карты Карно
    states: Optional[int] = None


class InvertOut(BaseModel):
    circuit_id: str
    results: list[AlgoResult]
    recommended: Optional[Algo] = None


class BenchmarkRequest(BaseModel):
    case_key: Literal["2-2", "2-3"] = "2-3"  # 3-3 — только фоном


class BenchmarkRow(BaseModel):
    key: str
    label: str
    count: int
    total: int
    avg: float
    ref: Optional[float] = None
    ref_match: Optional[bool] = None
    optimal_pct: Optional[float] = None
    wires: Optional[int] = None


class BenchmarkOut(BaseModel):
    case_key: str
    total: int
    duration_s: float
    rows: list[BenchmarkRow]
    exact_distribution: dict[str, int] = {}
    excess_distribution: dict[str, int] = {}
    finding: str = ""


class ErrorOut(BaseModel):
    detail: str
