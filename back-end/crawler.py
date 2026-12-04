from datetime import datetime, timezone
from collections import deque, defaultdict
from pathlib import Path
import json
import os
import pickle
import time
import urllib.parse
from urllib.parse import urljoin, urlparse, urlunparse
import urllib.request
from urllib.error import HTTPError

# Twitch API 
TOKEN_URL = "https://id.twitch.tv/oauth2/token"
GAMES_URL = "https://api.igdb.com/v4/games"
STREAMS_URL = "https://api.twitch.tv/helix/streams"

# OpenCritic API 
LOCAL_OPENCRITIC_URL = os.environ.get("OPENCRITIC_LOCAL_URL", "http://localhost:8000").rstrip("/")
USE_LOCAL_OPENCRITIC = os.environ.get("USE_LOCAL_OPENCRITIC", "1").strip() == "1"
API_KEY = os.environ.get("OPENCRITIC_RAPIDAPI_KEY", "").strip()
API_HOST = "opencritic-api.p.rapidapi.com"

# Opencritic and Twitch cache 
BACKEND_DIR = Path(__file__).resolve().parent
DATA_DIR = BACKEND_DIR / "data"
IGDB_DIR = DATA_DIR / "igdb"
CACHES_DIR = DATA_DIR / "caches"
OPENCRITIC_CACHE_PATH = CACHES_DIR / "opencritic_cache.json"
TWITCH_CACHE_PATH = CACHES_DIR / "twitch_viewers_cache.json"

# Create new cache directory if it doesn't exist 
for directory in (IGDB_DIR, CACHES_DIR):
    directory.mkdir(parents=True, exist_ok=True)

# Load env file to fetch client secrets for twitch
def loadenvFile(path: str | Path | None = None) -> None:
    candidate_paths = (
        [Path(path)]
        if path is not None
        else [
            BACKEND_DIR / ".env",
            BACKEND_DIR.parent / ".env",
            Path(".env"),
        ]
    )
    for env_path in candidate_paths:
        if not env_path.exists():
            continue
        with env_path.open("r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if not line or line.startswith("#") or "=" not in line:
                    continue
                key, value = line.split("=", 1)
                key = key.strip().removeprefix("export ").strip()
                value = value.strip().strip('"').strip("'")
                os.environ.setdefault(key, value)
                

def getTwitchToken(clientID: str, clientSecret: str) -> str:
    # Payload for twitch API. Credentials obtained from Twitch developer program
    payload = urllib.parse.urlencode({
        "client_id": clientID, 
        "client_secret": clientSecret, 
        "grant_type": "client_credentials",
    }).encode("utf-8")
    
    req = urllib.request.Request(TOKEN_URL, data=payload, method="POST")
    with urllib.request.urlopen(req, timeout=15) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    
    token = data.get("access_token")
    if not token:
        raise RuntimeError(f"No access_token in response: {data}")
    return token

def queryIGDBGames(clientID: str, accessToken: str, apicalypseQuery: str) -> list[dict]:
    req = urllib.request.Request(
        GAMES_URL,
        data=apicalypseQuery.encode("utf-8"),
        headers={
            "Client-ID": clientID,
            "Authorization": f"Bearer {accessToken}",
            "Accept": "application/json",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=20) as resp:
            parsed = json.loads(resp.read().decode("utf-8"))
        return parsed if isinstance(parsed, list) else []
    except HTTPError as exc:
        body = exc.read().decode("utf-8", errors="replace")
        print(f"[IGDB 400] Query: {apicalypseQuery}\nResponse: {body}", flush=True)
        raise

def fetchIGDBGamesPlayed(
    client_id: str,
    access_token: str,
    base_fields: str,
    target_total: int = 100_000,
    page_size: int = 500,
    delay_sec: float = 0.25,
) -> list[dict]:
    all_games: list[dict] = []
    offset = 0
    clean_base = base_fields.strip().rstrip(";").strip()

    while len(all_games) < target_total:
        current_limit = min(page_size, target_total - len(all_games))
        query = f"{clean_base}; limit {current_limit}; offset {offset};"
        batch = queryIGDBGames(client_id, access_token, query)
        if not batch:
            break

        all_games.extend(batch)
        print(f"Fetched {len(all_games)} / {target_total} IGDB records (offset={offset})", flush=True)

        if len(batch) < current_limit:
            break

        offset += len(batch)
        time.sleep(delay_sec)

    return all_games

def queryLocalOpenCritic(path: str, params: dict | None = None) -> dict | list:
    query = f"?{urllib.parse.urlencode(params)}" if params else ""
    url = f"{LOCAL_OPENCRITIC_URL}{path}{query}"
    req = urllib.request.Request(
        url,
        headers={"Accept": "application/json"},
        method="GET",
    )
    with urllib.request.urlopen(req, timeout=20) as resp:
        return json.loads(resp.read().decode("utf-8"))
    
def queryOpenCritic(path: str, param: dict | None = None) -> dict | list:
    api_key = os.environ.get("OPENCRITIC_RAPIDAPI_KEY", API_KEY).strip()
    query = f"?{urllib.parse.urlencode(param)}" if param else ""
    url = f"https://{API_HOST}{path}{query}"
    req = urllib.request.Request(
        url,
        headers={
            "X-RapidAPI-Key": api_key,
            "X-RapidAPI-Host": API_HOST,
            "Accept": "application/json",
        },
        method="GET",
    )
    with urllib.request.urlopen(req, timeout=15) as resp:
        return json.loads(resp.read().decode("utf-8"))

def extractOpenCriticgamePayloads(gamePayload: dict) -> float | None:
    if not isinstance(gamePayload, dict):
        return None
    for field in ("top_critic_score", "topCriticScore", "median_score", "medianScore", "score"):
        rawScore = gamePayload.get(field)
        if isinstance(rawScore, (int, float)) and not isinstance(rawScore, bool) and rawScore >= 0:
            return float(rawScore)
    return None

# Pick best match from extracted and normalized IGDB library 
def PickBestMatch(results: list, title: str) -> dict | None:
    target = title.strip().lower()
    dict_items = [item for item in results if isinstance(item, dict)]
    if not dict_items:
        return None
    for item in dict_items:
        name = str(item.get("name") or "").strip().lower()
        if name == target:
            return item
    return dict_items[0]

# Fetch opencritic score from best matched game title. 
def fetchOpenCriticScore(title: str | None, cache: dict, delay_sec: float = 0.2) -> float | None:
    if not title:
        return None

    key = title.strip().lower()
    if key in cache:
        return cache[key]

    # Query local opencritic api to extract floating point critical reception
    try:
        if USE_LOCAL_OPENCRITIC:
            search_res = queryLocalOpenCritic("/games/search", {"query": title})
            score: float | None = None
            
            if isinstance(search_res, dict):
                candidates = search_res.get("results") or []
            elif isinstance(search_res, list):
                candidates = search_res
            else:
                candidates = []
                
            if candidates:
                bestMatch = PickBestMatch(candidates, title) or {}
                score = extractOpenCriticgamePayloads(bestMatch)
                game_id = bestMatch.get("id")
                if score is None and game_id is not None: 
                    detail_res = queryLocalOpenCritic("/games/details", {"game": game_id})
                    if isinstance(detail_res, dict):
                        score = extractOpenCriticgamePayloads(detail_res)
            
            final_score = score if score is not None else -1.0
            cache[key] = final_score
            time.sleep(delay_sec)
            return final_score

        # Fallback to RapidAPI if local scraper fails
        api_key = os.environ.get("OPENCRITIC_RAPIDAPI_KEY", API_KEY).strip()
        if not api_key:
            return None
        search_res = queryOpenCritic("/game/search", {"criteria": title})
        score = None
        if isinstance(search_res, list) and search_res:
            top_match = search_res[0] if isinstance(search_res[0], dict) else {}
            score = extractOpenCriticgamePayloads(top_match)
            game_id = top_match.get("id")
            if score is None and game_id is not None:
                detail_res = queryOpenCritic(f"/game/{game_id}")
                if isinstance(detail_res, dict):
                    score = extractOpenCriticgamePayloads(detail_res)

        final_score = score if score is not None else -1.0
        cache[key] = final_score
        return final_score
    except Exception as exc:
        print(f"[OpenCritic warning] '{title}': {exc}", flush=True)
        cache[key] = -1.0
        return -1.0
    
# Format game release date in Unix for readability 
def formatUnixDate(ts: int | None) -> str | None: 
    if ts is None: 
        return None
    return datetime.fromtimestamp(ts, tz=timezone.utc).strftime("%Y-%m-%d")

# Get game cover 
def buildIGDBCoverURL(game: dict, size: str = "t_cover_big") -> str | None:
    cover = game.get("cover")
    if isinstance(cover, dict):
        image_id = cover.get("image_id")
        if image_id:
            return f"https://images.igdb.com/igdb/image/upload/{size}/{image_id}.jpg"
        raw_url = cover.get("url")
        if isinstance(raw_url, str) and raw_url:
            url = f"https:{raw_url}" if raw_url.startswith("//") else raw_url
            if "/t_thumb/" in url:
                url = url.replace("/t_thumb/", f"/{size}/", 1)
            return url
    return None

# Normalize game entry to match dataset 
def normalizeIGDBGame(game: dict) -> dict:
    developers: list[str] = []
    publishers: list[str] = []
    
    # Get Game Covers
    cover = game.get("cover") 
    if not isinstance(cover, dict): 
        cover = {}
    image_id = cover.get("image_id")
    raw_cover_url = cover.get("url")

    cover_url: str | None = None
    if isinstance(image_id, str) and image_id:
        cover_url = f"https://images.igdb.com/igdb/image/upload/t_cover_big/{image_id}.jpg"
    elif isinstance(raw_cover_url, str) and raw_cover_url:
        cover_url = f"https:{raw_cover_url}" if raw_cover_url.startswith("//") else raw_cover_url
        if "/t_thumb/" in cover_url:
            cover_url = cover_url.replace("/t_thumb/", "/t_cover_big/", 1)
    
    # Get involved companies from nested JSON 
    for entry in game.get("involved_companies") or []:
        if not isinstance(entry, dict):
            continue
        
        company = entry.get("company")
        if isinstance(company, dict):
            company_name = company.get("name")
            if not isinstance(company_name, str):
                company_name = None
        elif company is not None:
            company_name = f"Company#{company}"
        else:
            company_name = None
        
        if entry.get("developer") and company_name is not None:
            developers.append(company_name)
        if entry.get("publisher") and company_name is not None:
            publishers.append(company_name)
            
    return {
    "GameID": game.get("id"),
    "Game Title": game.get("name"),
    "Release Date": formatUnixDate(game.get("first_release_date")),
    "Developer": list(dict.fromkeys(developers)),
    "Publisher": list(dict.fromkeys(publishers)),
    "Platforms": [p["name"] for p in (game.get("platforms") or []) if "name" in p],
    "Genres": [g["name"]for g in (game.get("genres") or []) if "name" in g],
    "Critical Reception": None,
    "Community User Review": game.get("rating"),
    "URL": game.get("url"),
    "Cover Image": image_id,
    "Cover URL": cover_url
    }
    
# Get Live viewcount for games 
def getLiveViewCount(clientID: str, accessToken: str, gameID: str, maxPages: int = 1) -> int:
    totalViewers = 0
    cursor: str | None = None 
    pages = 0
    
    while pages < maxPages: 
        params: dict[str, str| int] = {
            "game_id": gameID, 
            "first": 100,
        }
        if cursor:
            params["after"] = cursor
            
        url = f"{STREAMS_URL}?{urllib.parse.urlencode(params)}"
        req = urllib.request.Request(
            url,
            headers={
                "Client-ID": clientID,
                "Authorization": f"Bearer {accessToken}",
            },
            method="GET",
        )
        
        with urllib.request.urlopen(req, timeout=25) as resp:
            payload = json.loads(resp.read().decode("utf-8"))

        streams = payload.get("data") or []
        if not streams: 
            break
        
        for stream in streams:
            totalViewers += int(stream.get("viewer_count") or 0)
            
        cursor = (payload.get("pagination") or {}).get("cursor")
        pages += 1
        if not cursor:
            break
        
    return totalViewers

# Save game records 
def append_games_jsonl(records: list[dict], path: Path = IGDB_DIR / "games.jsonl") -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as f:
        for rec in records:
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")


def load_json_cache(path: Path) -> dict:
    if not path.exists():
        return {}
    with path.open("r", encoding="utf-8") as f:
        data = json.load(f)
    return data if isinstance(data, dict) else {}


def save_json_cache(cache: dict, path: Path) -> None:
    with path.open("w", encoding="utf-8") as f:
        json.dump(cache, f, indent=2, ensure_ascii=False)

def build_game_adjacency(games: list[dict], max_neighbors_per_node: int = 15, log_every: int = 1000,) -> dict[str, list[str]]:
    # Build a directed adjacency list connecting games that share developers or genres.
    by_dev: dict[str, list[str]] = defaultdict(list)
    by_genre: dict[str, list[str]] = defaultdict(list)
    nodes: list[str] = []
    titles: dict[str, str] = {}

    for game in games:
        node = str(game.get("URL") or game.get("GameID") or game.get("Game Title"))
        nodes.append(node)
        titles.setdefault(node, str(game.get("Game Title") or node))
        for dev in game.get("Developer") or []:
            by_dev[dev].append(node)
        for genre in game.get("Genres") or []:
            by_genre[genre].append(node)

    unique_nodes = list(dict.fromkeys(nodes))
    adjacency: dict[str, list[str]] = {}
    total_games = len(unique_nodes)
    for count, node in enumerate(unique_nodes, start=1):
        adjacency[node] = []
        if total_games <= 25 or count % log_every == 0 or count == total_games:
            print(
                f"Added game {count}/{total_games} to adjacency matrix: {titles[node]}",
                flush=True,
            )

    for group in list(by_dev.values()) + list(by_genre.values()):
        if len(group) > 1:
            for src in group:
                if len(adjacency[src]) >= max_neighbors_per_node:
                    continue
                for dst in group:
                    if src != dst and dst not in adjacency[src]:
                        adjacency[src].append(dst)
                        if len(adjacency[src]) >= max_neighbors_per_node:
                            break
    return adjacency

def runDataPipeline(
    client_id: str,
    client_secret: str,
    base_fields: str = (
        "fields id, name, first_release_date, platforms.name, "
        "genres.name, rating, url, involved_companies.developer, "
        "involved_companies.publisher, involved_companies.company, cover.image_id, cover.url"
    ),
    target_total: int = 10,
    max_enrichment_games: int = 10,
    cache_save_interval: int = 50,
) -> None:
    loadenvFile()

    opencritic_cache = load_json_cache(OPENCRITIC_CACHE_PATH)
    twitch_cache = load_json_cache(TWITCH_CACHE_PATH)

    token = getTwitchToken(client_id, client_secret)
    raw_games = fetchIGDBGamesPlayed(
        client_id=client_id,
        access_token=token,
        base_fields=base_fields,
        target_total=target_total,
    )
    normalized_games = [normalizeIGDBGame(g) for g in raw_games]

    for idx, game in enumerate(normalized_games[:max_enrichment_games], start=1):
        gid = game.get("GameID")
        if gid is not None:
            tw_key = str(gid)
            if tw_key not in twitch_cache:
                try:
                    twitch_cache[tw_key] = getLiveViewCount(
                        client_id, token, tw_key, maxPages=1
                    )
                except Exception as exc:
                    print(f"[Twitch warning] game_id={tw_key}: {exc}", flush=True)
                    twitch_cache.setdefault(tw_key, 0)
            game["Twitch Live Viewers"] = twitch_cache[tw_key]

        game["Critical Reception"] = fetchOpenCriticScore(
            game.get("Game Title"),
            opencritic_cache,
        )

        if idx % cache_save_interval == 0:
            save_json_cache(twitch_cache, TWITCH_CACHE_PATH)
            save_json_cache(opencritic_cache, OPENCRITIC_CACHE_PATH)

    games_path = IGDB_DIR / "games.jsonl"
    games_path.parent.mkdir(parents=True, exist_ok=True)
    with games_path.open("w", encoding="utf-8") as f:
        for rec in normalized_games:
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")

    save_json_cache(twitch_cache, TWITCH_CACHE_PATH)
    save_json_cache(opencritic_cache, OPENCRITIC_CACHE_PATH)

    # Build and save adjacencyMatrix + visited into backend/data/crawl/crawlState.pkl
    crawl_dir = DATA_DIR / "crawl"
    crawl_dir.mkdir(parents=True, exist_ok=True)
    adjacency = build_game_adjacency(normalized_games)
    visited = set(adjacency.keys())

    with (crawl_dir / "crawlState.pkl").open("wb") as f:
        pickle.dump({"visited": visited, "adjacencyMatrix": adjacency}, f)
    print(f"\nCrawl completed. Data saved to {crawl_dir}")


if __name__ == "__main__":
    loadenvFile()
    tw_client_id = os.environ.get("TWITCH_CLIENT_ID", "").strip()
    tw_client_secret = os.environ.get("TWITCH_CLIENT_SECRET", "").strip()
    if not tw_client_id or not tw_client_secret:
        raise SystemExit(
            "Missing Twitch credentials. Set TWITCH_CLIENT_ID and "
            "TWITCH_CLIENT_SECRET in back-end/.env or the project .env file."
        )
    runDataPipeline(tw_client_id, tw_client_secret, target_total=100_000, max_enrichment_games=100_000, cache_save_interval=100)
        
        

        
        
        
    
