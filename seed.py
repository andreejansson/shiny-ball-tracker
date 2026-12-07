#!/usr/bin/env python3
"""The built-in Pokémon list and ball suggestions (seed/defaults.json).

A new database is filled from the seed file the first time the app starts, so no
spreadsheet is needed. Your own progress is stored apart and is never touched.

    python3 seed.py update    load a newer seed/defaults.json (e.g. after git pull) into
                              data/tracker.db; your progress and ball edits are kept
    python3 seed.py export    write seed/defaults.json from data/tracker.db
                              (after importing a newer spreadsheet with import_data.py)

The file only holds what PokeAPI can't tell: which entries to track, the matching balls,
shiny locks and notes. One line per entry:

    {"key": "0025|Pikachu|female", "dex": 25, "name": "Pikachu", "section": "1",
     "gender": "female", "balls": ["fast", "level"]}

"balls" is used for both the normal and the shiny one; when they differ there are
"normal" and "shiny" lists instead. "gender", "locked" (shiny locked) and "note" are left
out when empty. Pictures come from PokeAPI; until a Pokémon is fetched the card shows
the picture of its default form.
"""
import json
import sys
from pathlib import Path

import db
import pokeapi

SEED_FILE = Path(__file__).parent / "seed" / "defaults.json"
HOME = pokeapi.SPRITE_PREFIX + "pokemon/other/home/"


def entry(key, dex, name, section, normal, shiny, normal_balls, shiny_balls,
          gender="", locked=False, note=""):
    return dict(key=key, dex=dex, name=name, gender=gender, section=section,
                normal_sprite=normal, shiny_sprite=shiny,
                normal_balls=normal_balls, shiny_balls=shiny_balls,
                shiny_locked=locked, note=note)


def save(balls, entries, path=None):
    """Replace the ball list and Pokémon list. balls: [(id, name, image)]."""
    with db.connect(path) as con:
        con.execute("DELETE FROM balls")
        con.execute("DELETE FROM pokemon WHERE dex <= ?", (max(e["dex"] for e in entries),))
        con.executemany("INSERT INTO balls VALUES (?, ?, ?, ?)",
                        [(*ball, i) for i, ball in enumerate(balls)])
        for position, e in enumerate(entries):
            row = dict(e, position=position,
                       normal_balls=json.dumps(e["normal_balls"]),
                       shiny_balls=json.dumps(e["shiny_balls"]))
            con.execute(f"INSERT INTO pokemon ({', '.join(row)}) "
                        f"VALUES ({', '.join(':' + k for k in row)})", row)


def read(seed_file=SEED_FILE):
    """(balls, entries) from the seed file, in the shape save() takes."""
    data = json.loads(Path(seed_file).read_text(encoding="utf-8"))
    balls = [(b["id"], b["name"], f"/static/sprites/balls/{b['id']}.png") for b in data["balls"]]
    entries = []
    for p in data["pokemon"]:
        normal = p.get("normal", p.get("balls", []))
        shiny = p.get("shiny", p.get("balls", []))
        entries.append(entry(p["key"], p["dex"], p["name"], p["section"],
                             f"{HOME}{p['dex']}.png", f"{HOME}shiny/{p['dex']}.png",
                             normal, shiny, p.get("gender", ""), p.get("locked", False),
                             p.get("note", "")))
    return balls, entries


def ensure(path=None, seed_file=SEED_FILE):
    """Fill an empty database from the seed file. Returns True if it did."""
    with db.connect(path) as con:
        if con.execute("SELECT 1 FROM pokemon LIMIT 1").fetchone():
            return False
    save(*read(seed_file), path)
    return True


def update(path=None, seed_file=SEED_FILE):
    """Load the seed file into an existing database, keeping progress."""
    db.migrate_ball_ids(path)
    balls, entries = read(seed_file)
    save(balls, entries, path)
    return len(balls), len(entries)


def compact(row):
    item = {"key": row["key"], "dex": row["dex"], "name": row["name"],
            "section": row["section"]}
    if row["gender"]:
        item["gender"] = row["gender"]
    normal, shiny = json.loads(row["normal_balls"]), json.loads(row["shiny_balls"])
    if normal == shiny:
        item["balls"] = normal
    else:
        item.update(normal=normal, shiny=shiny)
    if row["shiny_locked"]:
        item["locked"] = True
    if row["note"]:
        item["note"] = row["note"]
    return item


def export(path=None, seed_file=SEED_FILE):
    """Write the ball list and the listed Pokémon (not your progress) to the seed."""
    db.migrate_ball_ids(path)
    with db.connect(path) as con:
        balls = [{"id": r["id"], "name": r["name"]} for r in con.execute(
            "SELECT id, name FROM balls ORDER BY position")]
        # Entries added from PokeAPI (position >= 100000) are found again by fetching.
        pokemon = [compact(r) for r in con.execute(
            "SELECT * FROM pokemon WHERE position < 100000 ORDER BY position")]

    def block(items):  # one item per line keeps changes easy to review
        return ",\n".join("  " + json.dumps(i, ensure_ascii=False) for i in items)

    text = f'{{"balls": [\n{block(balls)}\n], "pokemon": [\n{block(pokemon)}\n]}}\n'
    seed_file = Path(seed_file)
    seed_file.parent.mkdir(parents=True, exist_ok=True)
    seed_file.write_text(text, encoding="utf-8")
    return len(balls), len(pokemon)


if __name__ == "__main__":
    if sys.argv[1:] == ["export"]:
        print("Wrote {} balls and {} Pokémon to {}".format(*export(), SEED_FILE))
    elif sys.argv[1:] == ["update"]:
        print("Backed up to", db.backup() or "(no changes since the last backup)")
        print("Loaded {} balls and {} Pokémon from {}".format(*update(), SEED_FILE))
    else:
        raise SystemExit(__doc__)
