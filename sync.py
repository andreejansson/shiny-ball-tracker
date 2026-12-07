"""Fetch a range of dex numbers from PokeAPI into the database and sprite folder."""
import threading
from concurrent.futures import ThreadPoolExecutor, as_completed

import animated
import db
import details
import evolution
import matching
import moves
import pokeapi
import thumbs
import updates

_lock = threading.Lock()
status = {"running": False, "kind": "", "done": 0, "total": 0, "errors": [],
          "changes": [], "message": ""}


def max_dex():
    try:  # always ask again, so newly released Pokémon are found
        return pokeapi.get("pokemon-species?limit=1", refresh=True)["count"]
    except OSError:
        return pokeapi.get("pokemon-species?limit=1")["count"]


def english(names, fallback):
    return next((n["name"] for n in names if n["language"]["name"] == "en"), fallback)


def pretty(slug):
    return slug.replace("-", " ").title()


def candidates(species, refresh):
    """Every form of a species as (suffix, (variety, form name)), default first."""
    prefix = species["name"] + "-"
    found = []
    for entry in sorted(species["varieties"], key=lambda v: not v["is_default"]):
        if matching.tokens(entry["pokemon"]["name"]) & (matching.NEVER | {"cap"}):
            continue  # never listed, so don't download it
        variety = pokeapi.get(entry["pokemon"]["url"], refresh)
        for i, form in enumerate(variety["forms"]):
            name = form["name"]
            suffix = "" if name == species["name"] else name.removeprefix(prefix)
            found.append((suffix, (variety, name if i else None, name)))
        # e.g. variety "gimmighoul-roaming" or "minior-red" with another form name
        slug = variety["name"]
        if slug.startswith(prefix) and slug not in [f["name"] for f in variety["forms"]]:
            found.append((slug.removeprefix(prefix), (variety, None, slug)))
    return found


def sprite_sources(variety, form_name, refresh):
    """Return (sprites, types) for one variety, or one of its extra forms."""
    if not form_name:
        return variety["sprites"], variety["types"]
    form = pokeapi.get(f"pokemon-form/{form_name}", refresh)
    return form["sprites"], form.get("types") or variety["types"]


def pick(sprites, shiny, female):
    """Best available picture: HOME render, then artwork, then the small sprite."""
    # PokeAPI names: front_default, front_female, front_shiny, front_shiny_female
    key = "front" + ("_shiny" if shiny else "") + ("_female" if female else "" if shiny else "_default")
    other = sprites.get("other") or {}
    for source in (other.get("home"), other.get("official-artwork"), sprites):
        if source and source.get(key):
            return source[key]
    return pick(sprites, shiny, False) if female else None


def has_female_look(sprites):
    return bool(((sprites.get("other") or {}).get("home") or {}).get("front_female"))


def new_entries(dex, species, forms):
    """Entries for a Pokémon the built-in list lacks: base form, split by gender."""
    name = english(species["names"], pretty(species["name"]))
    variety = forms[0][1][0]
    split = species["has_gender_differences"] and has_female_look(variety["sprites"]) \
        and not variety["name"].endswith(("-male", "-female"))
    generation = species["generation"]["url"].rstrip("/").split("/")[-1]
    return [dict(key=f"{dex:04d}|{name}" + (f"|{g}" if g else ""), dex=dex, name=name,
                 gender=g, section=generation)
            for g in (("male", "female") if split else ("",))]


def evolution_chain(url, refresh):
    """Flatten the evolution tree into [{dex, name, stage, methods}]."""
    result = []

    def walk(node, stage):
        slug = node["species"]["name"]
        dex = int(node["species"]["url"].rstrip("/").split("/")[-1])
        species = pokeapi.get(f"pokemon-species/{dex}", refresh)
        result.append(dict(dex=dex, name=english(species["names"], pretty(slug)), stage=stage,
                           methods=evolution.methods(node["evolution_details"], refresh)))
        for child in node["evolves_to"]:
            walk(child, stage + 1)

    walk(pokeapi.get(url, refresh)["chain"], 0)
    return result


def regional_dexes(species, refresh):
    result = []
    for item in species["pokedex_numbers"]:
        if item["pokedex"]["name"] == "national":
            continue
        dex = pokeapi.get(item["pokedex"]["url"], refresh)
        result.append(dict(
            name=english(dex["names"], pretty(dex["name"])),
            games=", ".join(pretty(g["name"]) for g in dex["version_groups"]),
            number=item["entry_number"]))
    return result


def resolve(entry, forms):
    """Return (variety, form name, female, slug, found) for one tracker entry."""
    label = matching.label_of(entry["name"])
    match = matching.match(label, forms)
    female = entry["gender"] == "female" or label == "Female"
    found = match is not None or label in ("Male", "Female")
    variety, form_name, slug = match or forms[0][1]
    # Frillish and friends: the female *form* has no HOME picture, the base one does.
    if label in ("Male", "Female") and form_name and has_female_look(forms[0][1][0]["sprites"]):
        variety, form_name = forms[0][1][0], None
    return variety, form_name, female, slug, found


def fetch_one(number, refresh=False, path=None):
    """Fetch one species. Returns a list of warnings."""
    species = pokeapi.get(f"pokemon-species/{number}", refresh)
    forms = candidates(species, refresh)
    entries = db.entries_for(number, path) or db.add_entries(new_entries(number, species, forms), path)
    warnings = []
    for entry in entries:
        variety, form_name, female, slug, found = resolve(entry, forms)
        if not found:
            warnings.append(f"#{number} {entry['name']}: form not found, used the default")
        sprites, types = sprite_sources(variety, form_name, refresh)
        urls = {}
        for kind, shiny in (("normal", False), ("shiny", True)):
            url = pick(sprites, shiny, female)
            try:
                urls[kind] = pokeapi.save_image(url, refresh=refresh) if url else None
                thumbs.make(urls[kind])
            except OSError as error:
                urls[kind] = None
                warnings.append(f"#{number} {entry['name']}: {kind} sprite failed ({error})")
            try:
                animated.prepare(urls[kind], refresh)
            except OSError as error:
                warnings.append(f"#{number} {entry['name']}: {kind} animation failed ({error})")
            if not url:
                warnings.append(f"#{number} {entry['name']}: PokeAPI has no {kind} sprite")
        db.save_media(entry["key"], urls["normal"], urls["shiny"],
                      [t["type"]["name"] for t in types], slug, path)
    chain = species.get("evolution_chain")
    db.save_species(number,
                    evolution_chain(chain["url"], refresh) if chain else [],
                    regional_dexes(species, refresh), path)
    return warnings


def cache_balls(path=None):
    """Ball pictures ship with the app; only a ball added later may need downloading."""
    for ball in db.ball_sources(path):
        if ball["image"].startswith("https://"):
            pokeapi.save_image(ball["image"], f"balls/{ball['id']}.png")


def refresh_one(number):
    """Download a Pokémon again, including any details already saved."""
    warnings = fetch_one(number, refresh=True)
    for entry in db.entries_for(number):
        if details.cache_file(entry["key"]).exists():
            details.get(entry["key"], refresh=True)
        if moves.cache_file(entry["key"]).exists():
            moves.get(entry["key"], refresh=True)
    return warnings


def run(kind, numbers, refresh):
    """The background job: fetch, check for updates, or apply updates."""
    work = {"fetch": lambda n: fetch_one(n, refresh),
            "check": updates.check_one,
            "update": refresh_one}[kind]
    note = ""
    try:
        if kind == "check" and len(numbers) > 1:
            try:
                animated.files(max_age=600)  # look for new animations now
                updates.load_sprite_listing()
                new = animated.new_game_folders()
                if new:
                    note = (f" PokeAPI has new game folders ({', '.join(new)}); they may hold"
                            " newer animations, which the app has to be told to use.")
            except (OSError, ValueError, KeyError) as error:
                status["errors"].append(f"File lists from GitHub: {error}")
        if kind != "check":
            try:
                cache_balls()
            except OSError as error:
                status["errors"].append(f"Ball pictures: {error}")
        with ThreadPoolExecutor(12) as pool:
            jobs = {pool.submit(work, n): n for n in numbers}
            for job in as_completed(jobs):
                number = jobs[job]
                try:
                    result = job.result()
                    if kind != "check":
                        status["errors"].extend(result)
                    elif result:
                        names = db.entries_for(number)
                        name = names[0]["name"] if names else ""
                        status["changes"].append(dict(dex=number, name=name, items=result))
                except Exception as error:  # one bad Pokémon must not stop the rest
                    status["errors"].append(f"#{number}: {error!r}")
                status["done"] += 1
        status["changes"].sort(key=lambda c: c["dex"])
        status["message"] = {
            "fetch": f"Fetched {len(numbers)} Pokémon.",
            "check": f"Checked {len(numbers)} Pokémon, {len(status['changes'])} have differences.",
            "update": f"Updated {len(numbers)} Pokémon.",
        }[kind] + note
    finally:
        status["running"] = False


def begin(kind, numbers, refresh=False):
    with _lock:
        if status["running"]:
            raise ValueError("another job is already running")
        status.update(running=True, kind=kind, done=0, total=len(numbers),
                      errors=[], changes=[], message="")
    threading.Thread(target=run, args=(kind, numbers, refresh), daemon=True).start()


def start(first, last, refresh=False, kind="fetch"):
    """Start a job over a dex range. Raises ValueError if the request can't be run."""
    if kind not in ("fetch", "check"):
        raise ValueError("unknown job")
    if not all(type(n) is int for n in (first, last)) or not 1 <= first <= last:
        raise ValueError("enter a range such as 1-151")
    highest = max_dex()
    if last > highest:
        raise ValueError(f"PokeAPI only goes up to #{highest}")
    begin(kind, list(range(first, last + 1)), bool(refresh))


def apply(numbers):
    """Download again the Pokémon that a check reported."""
    highest = max_dex()  # ask once, not once per number
    if not isinstance(numbers, list) or not numbers \
            or not all(type(n) is int and 1 <= n <= highest for n in numbers):
        raise ValueError("nothing to update")
    begin("update", sorted(set(numbers)))
