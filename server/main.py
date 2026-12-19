from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from pathlib import Path
from . import db
from .routers import circuits, analysis, benchmarks

app = FastAPI(title="INVERSIO")

# CORS (если фронт и бэк на разных портах, но у нас они вместе, так что не критично)
app.add_middleware(
    CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"]
)

# 1. Роутеры API
app.include_router(circuits.router)
app.include_router(analysis.router)
app.include_router(benchmarks.router)

# 2. Статика (абсолютный путь)
BASE_DIR = Path(__file__).resolve().parent.parent
WEB_DIR = BASE_DIR / "web"

if WEB_DIR.is_dir():
    # html=True позволяет отдавать index.html по запросу "/"
    app.mount("/", StaticFiles(directory=str(WEB_DIR), html=True), name="static")
else:
    raise RuntimeError(
        f"Папка web не найдена по пути {WEB_DIR}. Проверьте структуру проекта."
    )


@app.on_event("startup")
def init_db():
    db.init()
