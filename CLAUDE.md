# Shiny Ball Tracker: notes for Claude

Self-hosted shiny / matching-ball tracker. See README.md for features, setup and file layout.

## Constraints
- Python 3.10+, Flask, SQLite, ES modules, no build step, no Node.
- Runtime dependencies are only Flask, Pillow and Waitress (`pyproject.toml` and
  `requirements.txt` list them; keep the two in sync, and run `uv lock` after changing them so
  `uv.lock` matches). The app must keep working with the
  Debian/Ubuntu packages (`python3-flask python3-pil python3-waitress`), so don't add
  dependencies without a good reason. Pillow and Waitress are optional at runtime.
- `seed/defaults.json` is the built-in Pokémon list and ball suggestions. A new database is
  filled from it (`seed.ensure()` in `app.main()`). The app must start without the
  spreadsheet; `import_data.py` (downloads the public Google Sheet, or takes an .xlsx) is
  optional. The seed holds only what PokeAPI can't provide; don't add sprite URLs to it.
- Ball ids are readable slugs from the ball name (`db.ball_slug`: "Love Ball" -> `love`),
  matching `static/sprites/balls/<id>.png`. `db.LEGACY_BALLS` maps the old imgur ids used by
  older databases and backup files; keep it.
- `data/tracker.db` holds the user's real progress. Never test against it with writes; back it
  up (`python3 -c "import db; db.backup()"`) before schema or import changes.
- Run as one process: `sync.status` and the backup thread live in it. Don't suggest
  multi-worker servers.

## Running and testing
- `python3 app.py` (or `uv run app.py`) on 127.0.0.1:5000 by default (`TRACKER_HOST`,
  `TRACKER_PORT`). It is not in debug mode, so restart after Python or template changes.
  A server may already be running; check the port before starting another, or use another
  port.
- `python3 -m unittest discover tests` (temporary databases only).
- Fresh-install check: copy the code without `data/` and the downloaded picture folders to a
  temporary folder and start it on another port.
- UI checks: a temporary `static/_smoke.html` that iframes `/` and stubs `fetch` for PUT/POST,
  run in a headless Chromium-based browser with `--dump-dom --virtual-time-budget`. Delete the
  harness afterwards.

## Rules in the code
- Unown/Vivillon/Alcremie dex entries need all forms complete (`db.FORM_TABS`, mirrored
  in `static/js/cards.js`).
- GitHub allows 60 unauthenticated API calls an hour; don't repeat range checks when testing.
- Don't fetch from Bulbagarden by automated means (it refuses). Game icons are added by hand.

## Preferences
- Show examples before building larger visual changes.
- No encounter counter (hunts are expected to be automated with external tools).
- Remove Windows `Zone.Identifier` files when they appear.
