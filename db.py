"""SQLite access. Uses only the standard library."""
import json
import re
import sqlite3
import unicodedata
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path

import animated
import pokeapi
import thumbs

DB_PATH = Path(__file__).parent / "data" / "tracker.db"
KEEP_BACKUPS = 10
# A species here can only be completed once every form in its tab is. Mirrored in cards.js.
FORM_TABS = {201: "unown", 666: "vivillon", 869: "alcremie"}
# Balls used to be named after their picture on imgur. Old databases and backup files
# still use these ids; they are turned into the readable ones (see ball_slug) on load.
LEGACY_BALLS = {
    "bxys1sd": "poke", "rAI9Gyi": "heal", "JOd7Boe": "timer", "lKAfx6k": "fast",
    "a9HBljD": "love", "SF5CZ6U": "great", "XzidFHI": "net", "zpybKax": "quick",
    "VQL4lPa": "friend", "JDgAgAO": "moon", "beHgI95": "ultra", "XIu6jDl": "nest",
    "RqSOGo6": "repeat", "ef1o2lD": "lure", "XI18XGu": "dream", "nNTmuH8": "master",
    "XNzvO0H": "dive", "EkqYYOB": "luxury", "rJhTvoD": "level", "IIajvuS": "beast",
    "0ArMZjJ": "premier", "N2Wqr43": "dusk", "lpOVjtL": "safari", "NkILW1J": "heavy",
    "GyNf8BH": "sport", "eru43o1": "strange", "aeqHLEh": "cherish",
}
BALL_PICTURES = Path(__file__).parent / "static" / "sprites" / "balls"

# `progress` is kept apart from `pokemon` so that re-importing never erases it.
SCHEMA = """
CREATE TABLE IF NOT EXISTS balls (
    id TEXT PRIMARY KEY, name TEXT NOT NULL, image TEXT NOT NULL, position INTEGER);
CREATE TABLE IF NOT EXISTS pokemon (
    key TEXT PRIMARY KEY, dex INTEGER, name TEXT, gender TEXT, section TEXT,
    position INTEGER, normal_sprite TEXT, shiny_sprite TEXT,
    normal_balls TEXT, shiny_balls TEXT, shiny_locked INTEGER, note TEXT);
CREATE TABLE IF NOT EXISTS progress (
    key TEXT PRIMARY KEY, complete INTEGER NOT NULL DEFAULT 0, ball_id TEXT);
CREATE TABLE IF NOT EXISTS media (
    key TEXT PRIMARY KEY, normal TEXT, shiny TEXT, types TEXT, slug TEXT);
CREATE TABLE IF NOT EXISTS species (dex INTEGER PRIMARY KEY, evolution TEXT, dexes TEXT);
CREATE TABLE IF NOT EXISTS ball_edits (
    key TEXT, variant TEXT, balls TEXT, PRIMARY KEY (key, variant));
"""


@contextmanager
def connect(path=None):
    path = Path(path or DB_PATH)
    path.parent.mkdir(exist_ok=True)
    con = sqlite3.connect(path, timeout=30)
    con.row_factory = sqlite3.Row
    try:
        with con:  # commits on success, rolls back on error
            con.executescript(SCHEMA)
            columns = [c["name"] for c in con.execute("PRAGMA table_info(progress)")]
            for column in ("in_progress", "placeholder"):  # added after the first release
                if column not in columns:
                    con.execute(f"ALTER TABLE progress ADD COLUMN {column} INTEGER NOT NULL DEFAULT 0")
            yield con
    finally:
        con.close()


def ball_slug(name):
    """"Poké Ball" -> "poke", "Love Ball" -> "love"."""
    plain = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", "-", re.sub(r"\s*ball$", "", plain)).strip("-")


def current_ball(ball_id):
    return LEGACY_BALLS.get(ball_id, ball_id) if isinstance(ball_id, str) else ball_id


def migrate_ball_ids(path=None, before=None):
    """Rename old imgur ball ids everywhere. Returns True if anything changed.

    before(path) runs first when there is something to rename, e.g. db.backup.
    """
    def renamed(text):
        return json.dumps([current_ball(b) for b in json.loads(text or "[]")])

    with connect(path) as con:
        if not any(r["id"] in LEGACY_BALLS for r in con.execute("SELECT id FROM balls")):
            return False
    if before:
        before(path)
    with connect(path) as con:
        for old, new in LEGACY_BALLS.items():
            con.execute("UPDATE balls SET id = ? WHERE id = ?", (new, old))
            con.execute("UPDATE progress SET ball_id = ? WHERE ball_id = ?", (new, old))
        for r in con.execute("SELECT key, normal_balls, shiny_balls FROM pokemon").fetchall():
            con.execute("UPDATE pokemon SET normal_balls = ?, shiny_balls = ? WHERE key = ?",
                        (renamed(r["normal_balls"]), renamed(r["shiny_balls"]), r["key"]))
        for r in con.execute("SELECT key, variant, balls FROM ball_edits").fetchall():
            con.execute("UPDATE ball_edits SET balls = ? WHERE key = ? AND variant = ?",
                        (renamed(r["balls"]), r["key"], r["variant"]))
    return True


def form_order(item):
    """Position of a form inside its species, as Pokémon HOME sorts them."""
    if item["dex"] not in FORM_TABS or item["section"].isdigit() or not item["slug"]:
        return 0
    if item["section"] == "alcremie":  # one entry per sweet; all share a slug
        sweets = ("Strawberry", "Berry", "Love", "Star", "Clover", "Flower", "Ribbon")
        return next((i for i, s in enumerate(sweets) if f"({s}" in item["name"]), len(sweets))
    form = pokeapi.cached(f"pokemon-form/{item['slug']}")
    return form["form_order"] if form else 0


def load_all(path=None):
    with connect(path) as con:
        balls = [dict(r) for r in con.execute(
            "SELECT id, name, image FROM balls ORDER BY position")]
        for ball in balls:
            if (BALL_PICTURES / f"{ball['id']}.png").exists():
                ball["image"] = f"/static/sprites/balls/{ball['id']}.png"
        edits = {(r["key"], r["variant"]): json.loads(r["balls"])
                 for r in con.execute("SELECT * FROM ball_edits")}
        rows = con.execute(
            "SELECT p.*, COALESCE(g.complete, 0) AS complete, g.ball_id, "
            "COALESCE(g.in_progress, 0) AS in_progress, COALESCE(g.placeholder, 0) AS placeholder, "
            "m.normal, m.shiny, m.types, m.slug FROM pokemon p "
            "LEFT JOIN progress g USING (key) LEFT JOIN media m USING (key) "
            "ORDER BY p.dex, p.position")
        pokemon = []
        for row in rows:
            item = dict(row)
            for kind in ("normal", "shiny"):
                item[f"{kind}_sprite"] = item.pop(kind) or item[f"{kind}_sprite"]
                field = f"{kind}_balls"
                edit = edits.get((item["key"], kind))
                item[field] = json.loads(item[field]) if edit is None else edit
                item[f"{kind}_edited"] = edit is not None
            for kind in ("normal", "shiny"):
                item[f"{kind}_thumb"] = thumbs.url_for(item[f"{kind}_sprite"])
                item[f"{kind}_anim"] = animated.find(item[f"{kind}_sprite"])
            item["in_progress"] = bool(item["in_progress"])
            item["placeholder"] = bool(item["placeholder"])
            item["types"] = json.loads(item["types"] or "[]")
            item["form_order"] = form_order(item)
            item["complete"] = bool(item["complete"])
            item["shiny_locked"] = bool(item["shiny_locked"])
            pokemon.append(item)
        species = {r["dex"]: {"evolution": json.loads(r["evolution"]),
                              "dexes": json.loads(r["dexes"])}
                   for r in con.execute("SELECT * FROM species")}
    icons = [f.name for f in (Path(__file__).parent / "static" / "games").glob("*") if f.suffix.lower() in (".png", ".jpg", ".jpeg", ".webp")]
    return {"balls": balls, "pokemon": pokemon, "species": species, "game_icons": icons}


def backup(path=None, folder=None, keep=KEEP_BACKUPS):
    """Copy the database if your own marks changed since the newest copy.

    Returns the new file, or None when nothing needed saving.
    """
    path = Path(path or DB_PATH)
    folder = Path(folder or path.parent / "backups")
    folder.mkdir(parents=True, exist_ok=True)
    saved = sorted(folder.glob("tracker-*.db"))
    if saved and export_data(saved[-1]) == export_data(path):
        return None
    target = folder / f"tracker-{datetime.now():%Y%m%d-%H%M%S-%f}.db"
    temporary = target.with_suffix(".tmp")
    with connect(path) as con:
        copy = sqlite3.connect(temporary)
        try:
            con.backup(copy)
        finally:
            copy.close()
    temporary.replace(target)
    for old in sorted(folder.glob("tracker-*.db"))[:-keep]:
        old.unlink()
    return target


def _is_form_species(con, key):
    row = con.execute("SELECT dex, section FROM pokemon WHERE key = ?", (key,)).fetchone()
    return bool(row) and row["dex"] in FORM_TABS and row["section"].isdigit()


def ball_sources(path=None):
    with connect(path) as con:
        return [dict(r) for r in con.execute("SELECT id, image FROM balls")]


def entries_for(dex, path=None):
    """Generation entries and special forms already listed for a dex number."""
    with connect(path) as con:
        return [dict(r) for r in con.execute(
            "SELECT key, name, gender FROM pokemon WHERE dex = ? ORDER BY position", (dex,))]


def add_entries(entries, path=None):
    """Add Pokémon that aren't in the built-in list (e.g. newly released ones)."""
    with connect(path) as con:
        for i, e in enumerate(entries):
            con.execute(
                "INSERT OR IGNORE INTO pokemon VALUES "
                "(:key, :dex, :name, :gender, :section, :position, '', '', '[]', '[]', 0, '')",
                dict(e, position=100000 + e["dex"] * 10 + i))
    return entries


def entry(key, path=None):
    with connect(path) as con:
        row = con.execute("SELECT key, dex, name, gender FROM pokemon WHERE key = ?", (key,)).fetchone()
    if not row:
        raise KeyError(key)
    return dict(row)


def media_for(dex, path=None):
    with connect(path) as con:
        return [dict(r) for r in con.execute(
            "SELECT m.* FROM media m JOIN pokemon p USING (key) WHERE p.dex = ?", (dex,))]


def export_data(path=None):
    """Everything you entered yourself, for a backup file."""
    with connect(path) as con:
        return {"progress": [dict(r) for r in con.execute("SELECT * FROM progress")],
                "ball_edits": [dict(r, balls=json.loads(r["balls"]))
                               for r in con.execute("SELECT * FROM ball_edits")]}


def import_data(backup, path=None):
    """Restore a backup. Returns (restored, skipped)."""
    if not isinstance(backup, dict) or not isinstance(backup.get("progress"), list):
        raise ValueError("this is not a tracker backup file")
    restored = skipped = 0
    # Forms go first: Unown and friends can only be completed after their forms.
    with connect(path) as con:
        ordered = sorted(backup["progress"], key=lambda r: isinstance(r, dict)
                         and _is_form_species(con, str(r.get("key"))))
    rows = [("progress", r) for r in ordered]
    rows += [("balls", r) for r in backup.get("ball_edits", [])]
    for kind, row in rows:
        try:
            if kind == "progress":
                save_progress(row["key"], bool(row["complete"]), current_ball(row.get("ball_id")),
                              path, bool(row.get("in_progress")), bool(row.get("placeholder")))
            else:
                balls = row["balls"]
                if isinstance(balls, list):
                    balls = [current_ball(b) for b in balls]
                save_suggestions(row["key"], row["variant"], balls, path)
            restored += 1
        except (KeyError, ValueError, TypeError):
            skipped += 1
    return restored, skipped


def save_media(key, normal, shiny, types, slug, path=None):
    # COALESCE keeps the old picture if a refresh fails.
    with connect(path) as con:
        con.execute(
            "INSERT INTO media VALUES (?, ?, ?, ?, ?) ON CONFLICT(key) DO UPDATE SET "
            "normal = COALESCE(excluded.normal, normal), shiny = COALESCE(excluded.shiny, shiny), "
            "types = excluded.types, slug = excluded.slug",
            (key, normal, shiny, json.dumps(types), slug))


def save_species(dex, evolution, dexes, path=None):
    with connect(path) as con:
        con.execute("INSERT OR REPLACE INTO species VALUES (?, ?, ?)",
                    (dex, json.dumps(evolution), json.dumps(dexes)))


def save_suggestions(key, variant, ball_ids, path=None):
    """Override the suggested balls. ball_ids=None goes back to the built-in suggestions."""
    if variant not in ("normal", "shiny"):
        raise ValueError("variant must be normal or shiny")
    with connect(path) as con:
        if not con.execute("SELECT 1 FROM pokemon WHERE key = ?", (key,)).fetchone():
            raise KeyError(key)
        if ball_ids is None:
            con.execute("DELETE FROM ball_edits WHERE key = ? AND variant = ?", (key, variant))
            return
        known = {r["id"] for r in con.execute("SELECT id FROM balls")}
        if not isinstance(ball_ids, list) or not all(
                isinstance(b, str) and b in known for b in ball_ids):
            raise ValueError("unknown ball")
        con.execute("INSERT OR REPLACE INTO ball_edits VALUES (?, ?, ?)",
                    (key, variant, json.dumps(ball_ids)))


def save_progress(key, complete, ball_id, path=None, in_progress=False, placeholder=False):
    """Store one entry's progress. Raises KeyError or ValueError on bad input.

    placeholder: complete, but not in a matching ball, so a better one is wanted.
    """
    if not all(isinstance(v, bool) for v in (complete, in_progress, placeholder)):
        raise ValueError("complete, in_progress and placeholder must be true or false")
    in_progress = in_progress and not complete  # a finished one is no longer in progress
    placeholder = placeholder and complete
    if ball_id is not None and not isinstance(ball_id, str):
        raise ValueError("ball_id must be text or null")
    with connect(path) as con:
        row = con.execute("SELECT dex, section FROM pokemon WHERE key = ?", (key,)).fetchone()
        if not row:
            raise KeyError(key)
        tab = FORM_TABS.get(row["dex"])
        if tab and complete and row["section"].isdigit():
            left = con.execute(
                "SELECT COUNT(*) FROM pokemon p LEFT JOIN progress g USING (key) "
                "WHERE p.section = ? AND p.shiny_locked = 0 AND COALESCE(g.complete, 0) = 0",
                (tab,)).fetchone()[0]
            if left:
                raise ValueError(f"complete all {tab.title()} forms first ({left} left)")
        if tab and not complete and row["section"] == tab:
            con.execute(
                "UPDATE progress SET complete = 0, placeholder = 0 WHERE key IN "
                "(SELECT key FROM pokemon WHERE dex = ? AND section != ?)", (row["dex"], tab))
        if ball_id and not con.execute("SELECT 1 FROM balls WHERE id = ?", (ball_id,)).fetchone():
            raise ValueError("unknown ball")
        con.execute(
            "INSERT INTO progress (key, complete, ball_id, in_progress, placeholder) "
            "VALUES (?, ?, ?, ?, ?) ON CONFLICT(key) DO UPDATE SET complete = excluded.complete, "
            "ball_id = excluded.ball_id, in_progress = excluded.in_progress, "
            "placeholder = excluded.placeholder",
            (key, int(complete), ball_id or None, int(in_progress), int(placeholder)))
