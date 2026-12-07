"""Animated sprites: Legends Z-A first, then Scarlet/Violet, then Showdown.

Fetch on the Settings page caches them; anything missing is made when first shown. The large originals are
shrunk to the size the page needs (needs Pillow; without it the original is used).
"""
import io
import json
import os
import re
import threading
import time
from pathlib import Path

try:
    from PIL import Image, ImageSequence
except ImportError:
    Image = None

import pokeapi

ROOT = Path(__file__).parent
MANIFEST = ROOT / "data" / "animated_manifest.json"
OUTPUT = ROOT / "static" / "anim"
SIZES = (160, 320)  # grids, popup
SOURCES = (("versions/generation-ix/legends-za", "webp"),
           ("versions/generation-ix/scarlet-violet", "webp"),
           ("other/showdown", "gif"))
TREE = "https://api.github.com/repos/PokeAPI/sprites/git/trees/master:sprites/pokemon/"
MAX_AGE = 7 * 24 * 3600
CACHED = ROOT / "data" / "animated_cached.json"  # which upstream version each saved file is
VERSIONS = "https://api.github.com/repos/PokeAPI/sprites/git/trees/master:sprites/pokemon/versions"
# Game folders that existed when SOURCES was chosen. Anything else is news.
KNOWN_GENERATIONS = {"i", "ii", "iii", "iv", "v", "vi", "vii", "viii", "ix"}
KNOWN_GEN_IX = {"champions", "legends-za", "scarlet-violet"}
NAMES = {"legends-za": "Legends Z-A", "scarlet-violet": "Scarlet/Violet", "showdown": "Showdown"}

_files = None
_failed_at = 0  # last failed listing, so one page load doesn't retry for every sprite
_lock = threading.Lock()
_converting = threading.Semaphore(os.cpu_count() or 4)
_record_lock = threading.Lock()


def _list_remote():
    """{path: version id} of every animated sprite upstream."""
    found = {}
    for folder, extension in SOURCES:
        tree = json.loads(pokeapi.download(f"{TREE}{folder}?recursive=1"))
        if tree.get("truncated"):
            raise OSError(f"incomplete file list for {folder}")
        found.update({f"{folder}/{item['path']}": item["sha"] for item in tree["tree"]
                      if item["path"].endswith("." + extension)})
    return found


def _saved_list():
    try:
        saved = json.loads(MANIFEST.read_bytes())
    except (OSError, ValueError):
        return {}
    return saved if isinstance(saved, dict) else {}


def files(max_age=MAX_AGE):
    """Every animated sprite that exists. The list is saved and renewed weekly."""
    global _files, _failed_at
    with _lock:
        old = not MANIFEST.exists() or time.time() - MANIFEST.stat().st_mtime >= max_age
        if _files is None or (old and max_age < MAX_AGE):
            current = _saved_list()
            waiting = max_age == MAX_AGE and time.time() - _failed_at < 600
            if (old or not current) and not waiting:
                try:
                    current = _list_remote()
                    pokeapi.write(MANIFEST, json.dumps(current).encode())
                except (OSError, ValueError) as error:
                    _failed_at = time.time()
                    if max_age < MAX_AGE:
                        raise OSError(f"could not list animated sprites ({error})")
                    print(f"Could not list animated sprites: {error}")
            if not current:
                return {}  # try again next time
            _files = current
        return _files


def new_game_folders():
    """Game folders PokeAPI has added since, which may hold newer animations."""
    def folders(url):
        return [item["path"] for item in json.loads(pokeapi.download(url))["tree"]]

    generations = folders(VERSIONS)
    found = [g for g in generations if g.removeprefix("generation-") not in KNOWN_GENERATIONS]
    found += [f"generation-ix/{g}" for g in folders(f"{VERSIONS}/generation-ix")
              if g not in KNOWN_GEN_IX]
    return found


def _cached_files(relative):
    if relative.endswith(".gif") or not Image:
        return [pokeapi.SPRITE_DIR / relative]
    return [OUTPUT / str(size) / relative for size in SIZES]


def _records():
    try:
        return json.loads(CACHED.read_bytes())
    except (OSError, ValueError):
        return {}


def _record(relative, replace=False):
    """Remember which upstream version was just saved."""
    version = files().get(relative.removeprefix("pokemon/"))
    with _record_lock:
        records = _records()
        if version and (replace or relative not in records):
            records[relative] = version
            pokeapi.write(CACHED, json.dumps(records).encode())


def check(still):
    """A line saying why one picture's animation needs downloading, or None."""
    relative = find(still)
    if not relative:
        return None
    name = relative.rsplit("generation-ix/", 1)[-1].removeprefix("pokemon/other/")
    source = NAMES[name.split("/")[0]]
    if not all(path.exists() for path in _cached_files(relative)):
        return f"Animation not downloaded: {source} {name.split('/', 1)[1]}"
    saved = _records().get(relative)
    if saved is None:
        _record(relative)  # saved before versions were noted: take it as current
    elif saved != files().get(relative.removeprefix("pokemon/")):
        return f"Animation changed: {source} {name.split('/', 1)[1]}"
    return None


def find(still):
    """The animated file matching a saved still picture, or "".

    The name keeps the form and the female/shiny folders, so there is never a
    fallback to another form's or gender's animation.
    """
    match = re.fullmatch(
        r"/static/sprites/pokemon/(?:other/(?:home|official-artwork)/)?((?:shiny/)?(?:female/)?[\w-]+)\.png",
        still or "")
    if not match:
        return ""
    available = files()
    for folder, extension in SOURCES:
        path = f"{folder}/{match[1]}.{extension}"
        if path in available:
            return f"pokemon/{path}"
    return ""


def shrink(data, size):
    frames, durations = [], []
    with Image.open(io.BytesIO(data)) as picture:
        for frame in ImageSequence.Iterator(picture):
            small = frame.convert("RGBA")  # also loads this frame's duration
            durations.append(frame.info.get("duration", 33))
            small.thumbnail((size, size))
            frames.append(small)
    result = io.BytesIO()
    frames[0].save(result, "WEBP", save_all=True, append_images=frames[1:],
                   duration=durations, loop=0, quality=75, method=2)
    return result.getvalue()


def prepare(still, refresh=False):
    """Cache both sizes of one picture's animation ahead of time, if it has one."""
    relative = find(still)
    if not relative:
        return
    if relative.endswith(".gif") or not Image:
        pokeapi.save_image(pokeapi.SPRITE_PREFIX + relative, refresh=refresh)
        _record(relative, refresh)
        return
    targets = [(size, OUTPUT / str(size) / relative) for size in SIZES]
    original = pokeapi.SPRITE_DIR / relative  # only there if it has been enlarged
    unchanged = _records().get(relative) == files().get(relative.removeprefix("pokemon/"))
    if refresh and unchanged and all(target.exists() for _, target in targets):
        return  # large files, and we already have this version
    if refresh:
        original.unlink(missing_ok=True)
    else:
        targets = [(size, target) for size, target in targets if not target.exists()]
    if not targets:
        _record(relative)
        return
    # One download serves both sizes.
    data = original.read_bytes() if original.exists() \
        else pokeapi.download(pokeapi.SPRITE_PREFIX + relative)
    with _converting:
        for size, target in targets:
            pokeapi.write(target, shrink(data, size))
    _record(relative, True)


def sized(relative, size):
    """The file to send for one animated sprite, as a path below static/."""
    if size not in SIZES or relative.removeprefix("pokemon/") not in files():
        raise KeyError(relative)
    # Showdown GIFs are already small; shrinking them would only make them bigger.
    if relative.endswith(".gif") or not Image:
        pokeapi.save_image(pokeapi.SPRITE_PREFIX + relative)
        return f"sprites/{relative}"
    target = OUTPUT / str(size) / relative
    if not target.exists():
        with _converting:
            if not target.exists():
                original = pokeapi.SPRITE_DIR / relative
                data = original.read_bytes() if original.exists() \
                    else pokeapi.download(pokeapi.SPRITE_PREFIX + relative)
                pokeapi.write(target, shrink(data, size))
    return target.relative_to(ROOT / "static").as_posix()
