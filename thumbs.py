"""Small copies of the sprites for the grids. Needs Pillow; without it, nothing happens."""
from pathlib import Path

try:
    from PIL import Image
except ImportError:
    Image = None

STATIC = Path(__file__).parent / "static"
SIZE = 160


def paths(url):
    """(original file, thumbnail file) for a "/static/sprites/..." address."""
    relative = url.removeprefix("/static/sprites/")
    return STATIC / "sprites" / relative, (STATIC / "thumbs" / relative).with_suffix(".webp")


def url_for(url):
    """The thumbnail's address if there is one, otherwise the original."""
    if url.startswith("/static/sprites/"):
        thumb = paths(url)[1]
        if thumb.exists():
            return "/" + thumb.relative_to(STATIC.parent).as_posix()
    return url


def make(url):
    if not Image or not url or not url.startswith("/static/sprites/"):
        return
    original, thumb = paths(url)
    if thumb.exists() and thumb.stat().st_mtime >= original.stat().st_mtime:
        return
    try:
        with Image.open(original) as picture:
            small = picture.convert("RGBA")
            small.thumbnail((SIZE, SIZE))
            thumb.parent.mkdir(parents=True, exist_ok=True)
            temporary = thumb.with_suffix(".tmp")
            small.save(temporary, "WEBP", quality=85)
            temporary.replace(thumb)
    except OSError as error:
        print(f"No thumbnail for {url}: {error}")


def make_missing():
    # Only the grid pictures need one; they all live under pokemon/other/.
    for original in (STATIC / "sprites" / "pokemon" / "other").rglob("*.png"):
        make(f"/static/sprites/{original.relative_to(STATIC / 'sprites').as_posix()}")
