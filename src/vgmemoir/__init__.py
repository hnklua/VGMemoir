from contextlib import asynccontextmanager
from contextlib import asynccontextmanager
import importlib.util
from pathlib import Path
from fastapi import FastAPI, Query, Response
from fastapi.middleware.cors import CORSMiddleware

# src/vgmemoir/__init__.py -> src/vgmemoir -> src -> VGMemoir (repo root)
PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent


def load_pagerank_class():
    index_path = PROJECT_ROOT / "back-end" / "vgsearch" / "index.py"
    spec = importlib.util.spec_from_file_location("vgsearch_index", index_path)
    if spec is None or spec.loader is None:
        raise ImportError(f"Unable to load PageRank from {index_path}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.PageRank


PageRank = load_pagerank_class()


@asynccontextmanager
async def main(app: FastAPI):
    backend_dir = PROJECT_ROOT / "back-end"
    engine = PageRank(
        indexDir=str(backend_dir / "index"),
        crawlDir=str(backend_dir / "data" / "igdb" / "games.jsonl"),
        statePath=str(backend_dir / "data" / "crawl" / "crawlState.pkl"),
    )
    engine.initializeRecords()
    engine.computePagerank()
    app.state.engine = engine
    yield


app = FastAPI(title="VGMemoir API", lifespan=main)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/search")
def search(
    field: str = "title",
    q: str = "",
    limit: int = Query(default=10, ge=1, le=100),
    page: int = Query(default=1, ge=1),
    minValue: float | None = None,
):
    engine = getattr(app.state, "engine", None)
    if engine is None:
        return {
            "results": [],
            "page": page,
            "limit": limit,
            "has_next": False,
        }

    items = engine.search(field, q, limit=limit, page=page, minValue=minValue)
    return {
        "results": items,
        "page": page,
        "limit": limit,
        "has_next": len(items) == limit,
    }
