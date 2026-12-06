from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from .index import PageRank


@asynccontextmanager
async def main(app: FastAPI):
    # Initalize Pagerank search
    engine = PageRank(indexDir="index", crawlDir="data/igdb/games.jsonl", statePath="data/crawl/crawlState.pkl")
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
    limit: int = 10, 
    minValue: float | None = None,
):
    engine = getattr(app.state, "engine", None)
    if engine is None:
        return {"results": []}
    return {"results": engine.search(field, q, limit=limit, minValue=minValue)}