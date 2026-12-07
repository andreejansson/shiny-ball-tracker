"""Turn PokeAPI evolution chains into readable steps, one method list per Pokémon."""
import pokeapi


def pretty(slug):
    return slug.replace("-", " ").title()


def describe(d):
    """One evolution_details record as a sentence. Returns (text, item slug)."""
    item = (d.get("item") or d.get("held_item") or {}).get("name")
    trigger = d["trigger"]["name"]
    if d.get("item"):
        parts = [f"Use {pretty(item)}"]
    elif d.get("min_level"):
        parts = [f"Level {d['min_level']}"]
    else:
        parts = [pretty(trigger).capitalize()]
    for field, text in (("held_item", "holding {}"), ("known_move", "knowing {}"),
                        ("known_move_type", "knowing a {} move"), ("location", "at {}"),
                        ("party_species", "with {} in party"), ("trade_species", "for {}"),
                        ("party_type", "with a {} type in party"),
                        ("used_move", "after using {}")):
        if d.get(field):
            parts.append(text.format(pretty(d[field]["name"])))
    if d.get("min_happiness") or d.get("min_affection"):
        parts.append("with high friendship")
    if d.get("min_beauty"):
        parts.append("with high beauty")
    if d.get("time_of_day"):
        parts.append(f"({d['time_of_day']})")
    if d.get("near_special_rock"):
        parts.append("near the special rock")
    if d.get("needs_overworld_rain"):
        parts.append("while raining")
    if d.get("turn_upside_down"):
        parts.append("holding the console upside down")
    if d.get("gender") in (1, 2):
        parts.append("(female only)" if d["gender"] == 1 else "(male only)")
    return " ".join(parts), item


def item_icon(slug, refresh):
    try:
        url = pokeapi.get(f"item/{slug}", refresh)["sprites"]["default"]
        return pokeapi.save_image(url, refresh=refresh) if url else None
    except OSError:
        return None  # the text still says which item it is


def methods(details, refresh):
    """All ways to reach one stage.

    `src` and `dst` are the form names it evolves from and into (None = the usual form),
    `area` is set when it only happens in one region, and `current` marks up-to-date ones.
    """
    result = []
    for d in details:
        text, item = describe(d)
        group = (d.get("version_group") or {}).get("name", "")
        order = pokeapi.get(f"version-group/{group}", refresh)["order"] if group else 0
        result.append(dict(text=text, game=pretty(group), order=order,
                           src=(d.get("required_pokemon_form") or {}).get("name"),
                           dst=(d.get("evolved_pokemon_form") or {}).get("name"),
                           area=pretty((d.get("region") or {}).get("name", "")),
                           current=bool(d.get("is_default")),
                           icon=item_icon(item, refresh) if item else None))
    return sorted(result, key=lambda m: -m["order"])
