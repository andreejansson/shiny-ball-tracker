"""Small PokeAPI client that keeps every answer and sprite on disk."""
import gzip
import http.client
import json
import threading
import time
import urllib.error
import urllib.parse
from pathlib import Path

ROOT = Path(__file__).parent
API = "https://pokeapi.co/api/v2/"
SPRITE_PREFIX = "https://raw.githubusercontent.com/PokeAPI/sprites/master/sprites/"
JSON_CACHE = ROOT / "data" / "api_cache"
SPRITE_DIR = ROOT / "static" / "sprites"


_local = threading.local()  # each thread keeps its connections open


def request(url, method="GET", attempts=3):
    """(headers, body) for a URL, reusing the connection and accepting gzip."""
    headers = {"User-Agent": "shiny-ball-tracker"}
    if method == "GET":
        headers["Accept-Encoding"] = "gzip"
    connections = _local.__dict__.setdefault("connections", {})
    attempt = redirects = 0
    while True:
        parts = urllib.parse.urlsplit(url)
        if parts.scheme != "https":
            raise OSError(f"not an https address: {url}")
        connection = connections.get(parts.netloc)
        if connection is None:
            connection = connections[parts.netloc] = http.client.HTTPSConnection(
                parts.netloc, timeout=30)
        try:
            connection.request(method, parts.path + (f"?{parts.query}" if parts.query else ""),
                               headers=headers)
            response = connection.getresponse()
            body = response.read()
        except (OSError, http.client.HTTPException) as error:
            connections.pop(parts.netloc).close()
            attempt += 1
            if attempt >= attempts:
                raise OSError(f"{url}: {error}") from error
            time.sleep(attempt - 1)  # a kept connection may just have timed out
            continue
        if response.status in (301, 302, 307, 308) and redirects < 5:
            url = urllib.parse.urljoin(url, response.headers["Location"])
            redirects += 1
            continue
        if response.status >= 400:
            attempt += 1
            if response.status == 404 or attempt >= attempts:
                raise urllib.error.HTTPError(url, response.status, response.reason,
                                             response.headers, None)
            time.sleep(attempt)
            continue
        if response.headers.get("Content-Encoding") == "gzip":
            body = gzip.decompress(body)
        return response.headers, body


def download(url):
    return request(url)[1]


def write(path, data):
    """Write through a temporary file so a failure never leaves half a file."""
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(f"{path.name}.{time.monotonic_ns()}.tmp")
    temporary.write_bytes(data)
    temporary.replace(path)


def clean(path):
    return path.removeprefix(API).strip("/")


def cache_path(path):
    return JSON_CACHE / (clean(path).replace("/", "_").replace("?", "_") + ".json")


def trim(result):
    """These parts are large and unused here; dropping them shrinks the cache a lot."""
    if isinstance(result, dict):
        for unused in ("moves", "game_indices", "held_items", "flavor_text_entries", "genera",
                       "learned_by_pokemon"):
            result.pop(unused, None)
        (result.get("sprites") or {}).pop("versions", None)
    return result


def fetch(path, trimmed=False):
    """Ask PokeAPI now, without touching the cache."""
    result = json.loads(download(API + clean(path)))
    return trim(result) if trimmed else result


def cached(path):
    saved = cache_path(path)
    return json.loads(saved.read_bytes()) if saved.exists() else None


def get(path, refresh=False):
    """Fetch e.g. "pokemon-species/25", using the saved copy unless refreshing."""
    result = None if refresh else cached(path)
    if result is None:
        result = fetch(path, trimmed=True)
        write(cache_path(path), json.dumps(result, separators=(",", ":")).encode())
    return result


def save_image(url, relative=None, refresh=False):
    """Save an image under static/sprites and return the address the page uses."""
    relative = relative or url.removeprefix(SPRITE_PREFIX)
    if "://" in relative or ".." in relative:
        raise ValueError(f"unexpected image address: {url}")
    target = SPRITE_DIR / relative
    if refresh or not target.exists():
        write(target, download(url))
    return f"/static/sprites/{relative}"
