"""Compare what is saved locally with what PokeAPI has now, without changing anything."""
import copy
import hashlib
import json
import time

import animated
import db
import details
import moves
import pokeapi


def remote_size(url):
    length = pokeapi.request(url, "HEAD")[0]["Content-Length"]
    return int(length) if length else None


LISTED = ("pokemon/other/home", "pokemon/other/official-artwork")
TREE = "https://api.github.com/repos/PokeAPI/sprites/git/trees/master:sprites/"
_listing = {}  # sprite path -> git version id
_listed_at = 0


def load_sprite_listing():
    """One list per folder replaces thousands of single questions in a big check."""
    global _listed_at
    if time.time() - _listed_at < 600:
        return
    found = {}
    for folder in LISTED:
        tree = json.loads(pokeapi.download(f"{TREE}{folder}?recursive=1"))
        if tree.get("truncated"):
            raise OSError(f"incomplete file list for {folder}")
        found.update({f"{folder}/{item['path']}": item["sha"] for item in tree["tree"]})
    _listing.clear()
    _listing.update(found)
    _listed_at = time.time()


def sprite_changed(relative, local):
    version = _listing.get(relative) if time.time() - _listed_at < 600 else None
    if version:
        data = local.read_bytes()
        return hashlib.sha1(b"blob %d\0" % len(data) + data).hexdigest() != version
    size = remote_size(pokeapi.SPRITE_PREFIX + relative)
    return size is not None and size != local.stat().st_size


def changed_fields(old, new):
    if isinstance(old, dict) and isinstance(new, dict):
        return sorted(k for k in old.keys() | new.keys() if old.get(k) != new.get(k))
    return [] if old == new else ["contents"]


def compare(path, fetch):
    """A line describing how one saved API answer differs, or None."""
    saved = pokeapi.cached(path)
    if saved is None:
        return None
    fields = changed_fields(saved, pokeapi.trim(fetch(path)))
    return f"{path}: {', '.join(fields)} changed" if fields else None


def check_one(dex):
    """Return a list of differences for one National Dex number."""
    entries = db.entries_for(dex)
    species = pokeapi.cached(f"pokemon-species/{dex}")
    media = db.media_for(dex)
    if species is None or not media:
        return ["Not fetched yet"]
    found = []
    answers = {}

    def fetch(path):
        """Ask once per Pokémon, however many comparisons need the answer."""
        path = pokeapi.clean(path)
        if path not in answers:
            answers[path] = pokeapi.fetch(path)
        return copy.deepcopy(answers[path])

    paths = [f"pokemon-species/{dex}"]
    paths += [v["pokemon"]["url"] for v in species["varieties"]]
    if species.get("evolution_chain"):
        paths.append(species["evolution_chain"]["url"])
    paths += [f"pokemon-form/{m['slug']}" for m in media]
    for path in dict.fromkeys(p.removeprefix(pokeapi.API).strip("/") for p in paths):
        line = compare(path, fetch)
        if line:
            found.append(line)

    urls = {u for m in media for u in (m["normal"], m["shiny"]) if u}
    for url in sorted(urls):
        relative = url.removeprefix("/static/sprites/")
        local = pokeapi.SPRITE_DIR / relative
        if not local.exists():
            found.append(f"Sprite missing: {relative}")
            continue
        if sprite_changed(relative, local):
            found.append(f"Sprite changed: {relative}")
    for url in sorted(urls):
        line = animated.check(url)
        if line:
            found.append(line)
    if len(media) < len(entries):
        found.append("Some forms have not been fetched yet")

    for entry in entries:
        saved = details.cache_file(entry["key"])
        if saved.exists():
            old = json.loads(saved.read_bytes())
            old.pop("cry_local", None)
            fields = changed_fields(old, details.build(db.entry(entry["key"]), fetch))
            if fields:
                found.append(f"Details for {entry['name']}: {', '.join(fields)} changed")
        if moves.cache_file(entry["key"]).exists():
            if json.loads(moves.cache_file(entry["key"]).read_bytes()) != moves.build(db.entry(entry["key"]), fetch):
                found.append(f"Moves for {entry['name']} changed")
    return found
