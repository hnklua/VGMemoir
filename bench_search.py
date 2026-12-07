import importlib.util
from pathlib import Path
import statistics
import time

PROJECT_ROOT = Path(__file__).resolve().parent


def load_pagerank():
    index_path = PROJECT_ROOT / "back-end" / "vgsearch" / "index.py"
    spec = importlib.util.spec_from_file_location("vgsearch_index", index_path)
    if spec is None or spec.loader is None:
        raise ImportError(f"Could not load {index_path}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.PageRank


def main():
    PageRank = load_pagerank()
    backend_dir = PROJECT_ROOT / "back-end"

    t_init_start = time.perf_counter()
    engine = PageRank(
        indexDir=str(backend_dir / "index"),
        crawlDir=str(backend_dir / "data" / "igdb" / "games.jsonl"),
        statePath=str(backend_dir / "data" / "crawl" / "crawlState.pkl"),
    )
    engine.initializeRecords()
    engine.computePagerank()
    init_s = time.perf_counter() - t_init_start
    print(f"Startup (init + PageRank): {init_s:.2f} s\n")

    test_queries = [
        ("title", "hollow"),
        ("title", "zelda"),
        ("genre", "rpg"),
        ("title", "ratchet"),
        ("genre", "adventure"),
    ]

    latencies = []
    for field, q in test_queries:
        t0 = time.perf_counter()
        res = engine.search(field, q, limit=10)
        dt_ms = (time.perf_counter() - t0) * 1000.0
        latencies.append(dt_ms)
        count = len(res) if hasattr(res, "__len__") else 0
        print(f"field={field!r} q={q!r} -> {dt_ms:.2f} ms ({count} results)")

    print(
        f"\nAvg: {statistics.mean(latencies):.2f} ms | "
        f"Median: {statistics.median(latencies):.2f} ms | "
        f"Min: {min(latencies):.2f} ms | Max: {max(latencies):.2f} ms"
    )


if __name__ == "__main__":
    main()