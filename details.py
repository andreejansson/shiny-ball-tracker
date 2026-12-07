"""The "Details" tab: built from PokeAPI on first view, then kept in data/details/."""
import hashlib
import json

import db
import pokeapi
import sync

FOLDER = pokeapi.ROOT / "data" / "details"
IMAGE_ENDINGS = (".png", ".gif", ".webp")


def cache_file(key):
    return FOLDER / (hashlib.sha1(key.encode()).hexdigest() + ".json")


def english_only(items):
    return [i for i in items if i["language"]["name"] == "en"]


def gallery(node, path=()):
    """Every picture in a PokeAPI sprite tree as (group, label, repository path)."""
    if isinstance(node, dict):
        for key, value in node.items():
            yield from gallery(value, path + (key,))
    elif isinstance(node, str) and node.startswith(pokeapi.SPRITE_PREFIX) \
            and node.endswith(IMAGE_ENDINGS):
        words = [p for p in path if p not in ("other", "versions")]
        group = words[0] if len(words) > 1 else "default"
        label = " ".join(words[1:] if len(words) > 1 else words)
        yield group, label.replace("_", " ").replace("-", " "), node.removeprefix(pokeapi.SPRITE_PREFIX)


def build(entry, fetch):
    """Collect the details for one entry. `fetch(path)` returns fresh API data."""
    dex = entry["dex"]
    species = fetch(f"pokemon-species/{dex}")
    forms = sync.candidates(pokeapi.get(f"pokemon-species/{dex}"), False)
    variety_ref, form_name, female = sync.resolve(entry, forms)[:3]
    variety = fetch(f"pokemon/{variety_ref['id']}")
    sprites = fetch(f"pokemon-form/{form_name}")["sprites"] if form_name else variety["sprites"]

    encounters = {}
    for area in fetch(f"pokemon/{variety['id']}/encounters"):
        for version in area["version_details"]:
            place = sync.pretty(area["location_area"]["name"].removesuffix("-area"))
            encounters.setdefault(sync.pretty(version["version"]["name"]), set()).add(place)

    entries = {}
    for flavor in english_only(species["flavor_text_entries"]):
        entries[sync.pretty(flavor["version"]["name"])] = " ".join(flavor["flavor_text"].split())

    pictures = [dict(group=g, label=l, path=p) for g, l, p in gallery(sprites)
                if ("female" in l.split() or "-female" in p) == female or not entry["gender"]]
    return dict(
        genus=next((g["genus"] for g in english_only(species.get("genera", []))), ""),
        height=variety["height"] / 10, weight=variety["weight"] / 10,
        stats=[[sync.pretty(s["stat"]["name"]), s["base_stat"]] for s in variety["stats"]],
        abilities=[dict(name=sync.pretty(a["ability"]["name"]), hidden=a["is_hidden"])
                   for a in variety["abilities"]],
        gender_rate=species["gender_rate"], capture_rate=species["capture_rate"],
        happiness=species["base_happiness"], hatch_counter=species["hatch_counter"],
        egg_groups=[sync.pretty(g["name"]) for g in species["egg_groups"]],
        cry=(variety.get("cries") or {}).get("latest"),
        dex_entries=entries,
        encounters={game: sorted(places) for game, places in encounters.items()},
        gallery=pictures)


def get(key, refresh=False):
    """Details for one entry. Raises KeyError for an unknown one."""
    target = cache_file(key)
    if target.exists() and not refresh:
        return json.loads(target.read_bytes())
    entry = db.entry(key)
    data = build(entry, pokeapi.fetch)
    if data["cry"]:
        try:
            name = data["cry"].rsplit("/", 1)[-1]
            data["cry_local"] = pokeapi.save_image(data["cry"], f"cries/{name}", refresh)
        except OSError:
            pass  # the page falls back to the online file
    pokeapi.write(target, json.dumps(data).encode())
    return data
