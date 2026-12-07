import os
import pickle
import jsonlines
import numpy as np
from whoosh.fields import Schema, TEXT, ID, NUMERIC
from whoosh.qparser import QueryParser, MultifieldParser, OrGroup
from whoosh.index import create_in, open_dir, exists_in
from scipy.sparse import csr_matrix

class PageRank: 
    def __init__(self, indexDir="index", crawlDir="data/igdb/games.jsonl", statePath="data/crawl/crawlState.pkl"):
        self.indexDir = indexDir
        self.crawlDir = crawlDir
        self.statePath = statePath
        self.damping = 0.85
        self.PRCache: dict[str, float] | None = None
        
        # Game Schema
        self.schema = Schema(
            gameID=ID(stored=True, unique=True),
            title=TEXT(stored=True),
            ReleaseDate=TEXT(stored=True),
            Developer=TEXT(stored=True),
            Publisher=TEXT(stored=True),
            Platforms=TEXT(stored=True),
            Genres=TEXT(stored=True),
            CriticalReception=NUMERIC(numtype=float, stored=True), # type: ignore 
            CommunityUserReviews=NUMERIC(numtype=float, stored=True), #type: ignore
            url=ID(stored=True),
            CoverImage=ID(stored=True),
            CoverURL=ID(stored=True),
            TwitchLiveViewCount=NUMERIC(numtype=int, stored=True),
        )
        
        # Create directory for whoosh index 
        if not os.path.exists(self.indexDir):
            os.mkdir(self.indexDir)
            self.index = create_in(self.indexDir, self.schema)
        else:
            if exists_in(self.indexDir):
                self.index = open_dir(self.indexDir)
            else:
                self.index = create_in(self.indexDir, self.schema)
                
    # Initalize Index
    def initializeRecords(self):
        # Check if records have been previously indexed
        if self.index.doc_count() > 0:
            print(
                f"Index already populated with {self.index.doc_count()} documents. Skipping Indexing"
            )
            return

        recordCount = 0
        writer = self.index.writer(limitmb=256)

        # Reconstruct file path to json
        files: list[str] = []
        if os.path.isfile(self.crawlDir):
            files.append(self.crawlDir)
        elif os.path.isdir(self.crawlDir):
            for filename in sorted(os.listdir(self.crawlDir)):
                filepath = os.path.join(self.crawlDir, filename)
                if os.path.isfile(filepath) and filename.endswith(".jsonl"):
                    files.append(filepath)

        try:
            # Read json files and write to index
            for filepath in files:
                with jsonlines.open(filepath) as reader:
                    for record in reader:
                        critRaw = record.get("Critical Reception")
                        commRaw = record.get("Community User Review")
                        twRaw = record.get("Twitch Live Viewers")
                        writer.add_document(
                            gameID=str(record.get("GameID") or ""),
                            title=str(record.get("Game Title") or ""),
                            ReleaseDate=str(record.get("Release Date") or ""),
                            Developer=",".join(record.get("Developer") or []),
                            Publisher=",".join(record.get("Publisher") or []),
                            Platforms=",".join(record.get("Platforms") or []),
                            Genres=",".join(record.get("Genres") or []),
                            CriticalReception=float(critRaw) if critRaw is not None else -1.0,
                            CommunityUserReviews=float(commRaw) if commRaw is not None else 0.0,
                            url=str(record.get("URL") or ""),
                            CoverImage=str(record.get("Cover Image") or ""),
                            CoverURL=str(record.get("Cover URL") or ""),
                            TwitchLiveViewCount=int(twRaw) if twRaw is not None else 0,
                        )
                        recordCount += 1
            writer.commit()
        except Exception:
            writer.cancel()
            raise

        print(f"Successfully indexed {recordCount} records!")
        
    # Compute Pagerank 
    def computePagerank(self, itr: int = 45, force: bool = False) -> dict[str, float]:
        if self.PRCache is not None and not force:
            return self.PRCache

        pages: list[str] = []
        with self.index.searcher() as searcher:
            for fields in searcher.reader().all_stored_fields():
                pageID = fields.get("url")
                if pageID:
                    pages.append(pageID)

        pages = list(dict.fromkeys(pages))
        n = len(pages)
        if n == 0:
            self.PRCache = {}
            return self.PRCache

        with open(self.statePath, "rb") as file:
            crawlState = pickle.load(file)

        linksMap = crawlState.get("adjacencyMatrix", {})
        pageToIdx = {page: i for i, page in enumerate(pages)}

        rows: list[int] = []
        cols: list[int] = []
        vals: list[float] = []
        dangling_indices: list[int] = []

        for srcPage, srcIdx in pageToIdx.items():
            rawLinks = linksMap.get(srcPage, [])
            # Purge duplicate valid outgoing targets while preserving order
            validLinks = list(dict.fromkeys(link for link in rawLinks if link in pageToIdx))
            if validLinks:
                weight = 1.0 / len(validLinks)
                for tgtPage in validLinks:
                    rows.append(srcIdx)
                    cols.append(pageToIdx[tgtPage])
                    vals.append(weight)
            else:
                dangling_indices.append(srcIdx)

        P_csr = csr_matrix((vals, (rows, cols)), shape=(n, n), dtype=np.float64)
        dangling_mask = np.zeros(n, dtype=bool)
        if dangling_indices:
            dangling_mask[dangling_indices] = True

        d = self.damping
        teleport_base = (1.0 - d) / n
        ranks = np.full(n, 1.0 / n, dtype=np.float64)

        for _ in range(itr):
            # CSR handles non dangling links through spare matrix multiplication. Keeping memory usage in check. 
            dangling_mass = float(np.asarray(ranks, dtype=np.float64)[dangling_mask].sum()) if np.any(dangling_mask) else 0.0
            # Dangling nodes and teleportion distrubted to every node
            ranks = d * (ranks @ P_csr) + (d * dangling_mass / n) + teleport_base

        rankValues = np.asarray(ranks, dtype=np.float64).tolist()
        self.PRCache = {page: float(rank) for page, rank in zip(pages, rankValues)}
        return self.PRCache
        
    # Query logic 
    def search(self, fieldName, queryString, limit = 10, page=1, minValue=None):
        # Page results and result limits 
        page = max(1, int(page or 1))
        limit = max(1, int(limit or 10))
        offset = (page - 1) * limit
        
        # Computer pagerank scores 
        prScores = self.computePagerank(itr=45)
        maxPR = max(prScores.values(), default=1.0) or 1.0
        
        # Get results so later pages have reanked and duplicate items are purged
        candidateLimit = max((offset + limit) * 3, 50)
        
        with self.index.searcher() as searcher:
            if fieldName in self.schema:
                parser = QueryParser(fieldName, self.index.schema, group=OrGroup)  # type: ignore[arg-type]
            else:
                parser = MultifieldParser(["title", "Genres", "Developer", "Platforms"], self.index.schema, group=OrGroup)
            query = parser.parse(queryString)
            results = searcher.search(query, limit=candidateLimit)
             
            # Format results and assign pagerank score (This feels like it doesn't work for this project)
            formattedResults = []
            for hit in results: 
                url = hit["url"] or ""
                prNorm = prScores.get(url, 0.0) / maxPR
                combined_score = float(hit.score or 0.0) * (1.0 + 2.0 * prNorm)
                formattedResults.append({
                        "gameID": hit.get("gameID"),
                        "title": hit.get("title"),
                        "ReleaseDate": hit.get("ReleaseDate"),
                        "Developer": hit.get("Developer"),
                        "Publisher": hit.get("Publisher"),
                        "Platforms": hit.get("Platforms"),
                        "genres": hit.get("Genres"),
                        "platforms": hit.get("Platforms"),
                        "criticalReception": hit.get("CriticalReception"),
                        "twitchLiveViewers": hit.get("TwitchLiveViewCount"),
                        "CommunityUserReviews": hit.get("CommunityUserReviews"),
                        "url": url,
                        "coverURL": hit.get("CoverURL"),
                        "pageRank": prScores.get(url, 0.0),
                        "score": combined_score,
                    }
                )
                
        formattedResults.sort(key=lambda item: item["score"], reverse=True)
        
        seenKeys = set()
        cleanResults = []
        
        for item in formattedResults:
            dedup_key = item["gameID"] or item["url"]
            if dedup_key and dedup_key not in seenKeys:
                seenKeys.add(dedup_key)
                cleanResults.append(item)

        return cleanResults[offset : offset + limit]
    
# Main Loop 
if __name__ == "__main__":
    # Search engine 
    searchEngine = PageRank(indexDir="back-end/index", crawlDir="back-end/data/igdb/games.jsonl", statePath="back-end/data/crawl/crawlState.pkl")
    # Initalize documents 
    searchEngine.initializeRecords()
    
    while True:
        # Query for Search Criteria from user
        print("\nSearch Criteria:")
        print("1. By Game Title")
        print("2. By Genre")
        print("3. By Critical Reception (min score)")
        print("4. By User Reviews (min score)")
        print("5. By Twitch Viewership (min viewers)")
        print("Type 'exit' to quit.")

        searchCondition = input("Enter Search Criteria: ").strip().lower()
        if searchCondition in {"exit", "quit"}:
            print("Exiting search engine.")
            break
        if not searchCondition:
            continue

        fieldName = "title"
        query = ""
        minValue: float | None = None
        criteriaLabel = ""

        match searchCondition:
            case "1" | "game title" | "title":
                fieldName = "title"
                criteriaLabel = "Game Title"
                query = input("Enter game title query: ").strip()
            case "2" | "genre" | "by genre":
                fieldName = "Genres"
                criteriaLabel = "Genre"
                query = input("Enter genre query (e.g., RPG, Shooter): ").strip()
            case "3" | "critical reception" | "by critical reception":
                fieldName = "CriticalReception"
                criteriaLabel = "Critical Reception >="
                rawVal = input("Enter minimum critical score (e.g., 80): ").strip()
                if rawVal.lower() in {"exit", "quit"}:
                    print("Exiting search engine.")
                    break
                try:
                    minValue = float(rawVal)
                    query = str(minValue)
                except ValueError:
                    print("Please enter a valid number for critical reception.")
                    continue
            case "4" | "user reviews" | "by user reviews":
                fieldName = "CommunityUserReviews"
                criteriaLabel = "User Reviews >="
                rawVal = input("Enter minimum user score (e.g., 75): ").strip()
                if rawVal.lower() in {"exit", "quit"}:
                    print("Exiting search engine.")
                    break
                try:
                    minValue = float(rawVal)
                    query = str(minValue)
                except ValueError:
                    print("Please enter a valid number for user reviews.")
                    continue
            case "5" | "twitch viewership" | "by twitch viewership":
                fieldName = "TwitchLiveViewCount"
                criteriaLabel = "Twitch Viewers >="
                rawVal = input("Enter minimum Twitch live viewers (e.g., 100): ").strip()
                if rawVal.lower() in {"exit", "quit"}:
                    print("Exiting search engine.")
                    break
                try:
                    minValue = float(int(rawVal))
                    query = str(int(rawVal))
                except ValueError:
                    print("Please enter a valid whole number for Twitch viewers.")
                    continue
            case _:
                print("Invalid option. Choose 1–5 or type 'exit'.")
                continue

        if query.lower() in {"exit", "quit"}:
            print("Exiting search engine.")
            break
        if not query:
            print("Empty input—returning to menu.")
            continue

        results = searchEngine.search(fieldName, query, limit=10, minValue=minValue)

        print(f"\nResults for [{criteriaLabel}] '{query}' (Top {len(results)})")
        print("=" * 70)
        if not results:
            print("No matching documents found.")
        else:
            for idx, row in enumerate(results, start=1):
                critic = row.get("criticalReception")
                critic_str = "N/A" if critic is None or critic < 0 else f"{critic:.2f}"
                user_score = row.get("userScore", row.get("CommunityUserReviews", 0.0))
                print(f"{idx}. {row['title']} ({row.get('ReleaseDate') or 'N/A'})")
                print(
                    f"   PR: {row['pageRank']:.6f} | Score: {row['score']:.4f} | "
                    f"Critic: {critic_str} | User: {user_score:.1f} | Twitch: {row['twitchLiveViewers']}"
                )
                print(
                    f"   Genres: {row.get('genres') or 'N/A'} | "
                    f"Platforms: {row.get('platforms') or 'N/A'}"
                )
                print(f"   URL: {row.get('url') or 'N/A'}")
                print(f"   Cover: {row.get('coverURL') or 'N/A'}")
                     
        