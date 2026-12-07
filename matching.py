"""Match a list label such as "Rattata (Alola)" to a PokeAPI form."""
import re
import unicodedata

# Labels that mean "the ordinary form".
DEFAULT_LABELS = {"", "all", "both", "all drives", "no plate", "plates", "confined",
                  "teal mask", "chest"}
SPELLING = {"pharoah": "pharaoh", "pa'u": "pau", "!": "exclamation", "?": "question"}
NEVER = {"mega", "gmax", "totem"}


def label_of(name):
    found = re.search(r"\(([^)]*)\)\s*$", name)
    return found.group(1) if found else ""


def tokens(text):
    text = SPELLING.get(text.lower(), text.lower())
    text = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode()
    return frozenset(re.findall(r"[a-z0-9]+", text.replace("'", "")))


def match(label, candidates):
    """candidates: [(suffix, value)] with the default form first.

    Returns the value, or None when nothing fits.
    """
    if label.lower() in DEFAULT_LABELS:
        return candidates[0][1]
    wanted = tokens(label)
    usable = [(tokens(s), v) for s, v in candidates if not tokens(s) & NEVER]
    for found, value in usable:
        if found == wanted:
            return value
    wider = [(len(f), i, v) for i, (f, v) in enumerate(usable) if wanted < f]
    if wider:
        return min(wider, key=lambda item: item[:2])[2]
    narrower = [(-len(f), i, v) for i, (f, v) in enumerate(usable) if f and f < wanted]
    return min(narrower, key=lambda item: item[:2])[2] if narrower else None
