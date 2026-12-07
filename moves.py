"""The "Moves" tab: what a Pokémon learns in each game, with the move's data in that game."""
import hashlib
import json
from concurrent.futures import ThreadPoolExecutor

import db
import pokeapi
import sync

FOLDER = pokeapi.ROOT / "data" / "moves"
FIELDS = ("power", "accuracy", "pp")


def cache_file(key):
    return FOLDER / (hashlib.sha1(key.encode()).hexdigest() + ".json")


def version_order(name):
    return pokeapi.get(f"version-group/{name}")["order"]


def move_in(move, group_order):
    """A move's values as they were in one game (PokeAPI records the older values)."""
    values = dict(type=move["type"]["name"], **{f: move[f] for f in FIELDS})
    # Each record holds what applied before its version group; the closest one wins.
    older = sorted(((version_order(p["version_group"]["name"]), p) for p in move.get("past_values", [])),
                   key=lambda item: -item[0])
    for order, past in older:
        if group_order < order:
            values.update({f: past[f] for f in FIELDS if past.get(f) is not None})
            if past.get("type"):
                values["type"] = past["type"]["name"]
    return values


def describe(move):
    text = next((e["short_effect"] for e in move["effect_entries"] if e["language"]["name"] == "en"), "")
    return " ".join(text.replace("$effect_chance", str(move.get("effect_chance"))).split())


def build(entry, fetch=pokeapi.fetch):
    forms = sync.candidates(pokeapi.get(f"pokemon-species/{entry['dex']}"), False)
    variety = sync.resolve(entry, forms)[0]
    learned = fetch(f"pokemon/{variety['id']}")["moves"]
    with ThreadPoolExecutor(8) as pool:
        data = dict(zip((m["move"]["name"] for m in learned),
                        pool.map(lambda m: pokeapi.get(m["move"]["url"]), learned)))

    groups = {}
    for item in learned:
        name = item["move"]["name"]
        move = data[name]
        for detail in item["version_group_details"]:
            group = detail["version_group"]["name"]
            order = version_order(group)
            rows = groups.setdefault(group, dict(order=order, methods={}))["methods"]
            rows.setdefault(detail["move_learn_method"]["name"], []).append(dict(
                name=sync.english(move["names"], sync.pretty(name)),
                level=detail["level_learned_at"], category=move["damage_class"]["name"],
                effect=describe(move), **move_in(move, order)))

    result = []
    for group, info in sorted(groups.items(), key=lambda g: -g[1]["order"]):
        methods = [dict(name=sync.pretty(method),
                        moves=sorted(rows, key=lambda r: (r["level"], r["name"])))
                   for method, rows in sorted(info["methods"].items(),
                                              key=lambda m: (m[0] != "level-up", m[0]))]
        result.append(dict(game=sync.pretty(group), methods=methods))
    return result


def get(key, refresh=False):
    target = cache_file(key)
    if target.exists() and not refresh:
        return json.loads(target.read_bytes())
    data = build(db.entry(key))
    pokeapi.write(target, json.dumps(data, separators=(",", ":")).encode())
    return data
