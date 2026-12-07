# Shiny Ball Tracker

A self-hosted website for tracking shiny Pokémon caught in a matching Poké Ball. It is a
small Python (Flask) app with a SQLite database and plain HTML, CSS and JavaScript (no
build step). It ships with a full list of Pokémon (#1–1025, including Unown, Vivillon and
Alcremie forms) and suggested matching balls. Pictures and Pokémon facts are downloaded from
[PokeAPI](https://pokeapi.co/) when you ask for them.

## Quick start

You need **Python 3.10 or newer**. Pick one of the three ways below and run the commands from
the project folder.

**With [uv](https://docs.astral.sh/uv/) (recommended, works on Linux, macOS, Windows and
WSL).** uv installs the right packages into a private `.venv` folder for you:

```bash
curl -LsSf https://astral.sh/uv/install.sh | sh
```

Then open a new terminal (or run `source $HOME/.local/bin/env`) so the `uv` command is found:

```bash
uv run app.py
```

**With a plain virtual environment** (on Debian/Ubuntu, first
`sudo apt install python3-venv`):

```bash
python3 -m venv .venv
```

```bash
.venv/bin/pip install -r requirements.txt
```

```bash
.venv/bin/python app.py
```

(On Windows, use `.venv\Scripts\pip` and `.venv\Scripts\python`.)

**With Debian/Ubuntu packages, no virtual environment:**

```bash
sudo apt install python3-flask python3-pil python3-waitress
```

```bash
python3 app.py
```

Then open <http://localhost:5000>. Stop the server with Ctrl+C.

On first start the app creates `data/tracker.db` and fills it with the built-in Pokémon
list. Go to **Settings → Fetch** and enter `1-1025` to download pictures and details for
everything (about 2 GB with animated sprites, and it takes a while), or a smaller range such
as `1-151` to start with. Until a Pokémon is fetched, its card shows the picture of its
default form, loaded straight from PokeAPI's image repository.

### Settings

| Variable | Default | Meaning |
|---|---|---|
| `TRACKER_HOST` | `127.0.0.1` | Address to listen on. `0.0.0.0` makes it reachable from other devices |
| `TRACKER_PORT` | `5000` | Port |

For example: `TRACKER_PORT=8080 uv run app.py`.

The app serves pages with [Waitress](https://docs.pylonsproject.org/projects/waitress/) when it
is installed, and falls back to Flask's built-in server when it isn't. Run it as **one**
process (`python app.py`), not with several gunicorn workers: background downloads and
backups run inside that process.

> **There is no login.** Anyone who can reach the port can change your progress. Keep the
> default `127.0.0.1` unless you put a password in front of it (see the proxy examples
> below) or only trusted devices can reach it.

## Ways to run it

### Windows with WSL
Follow the quick start inside your WSL distribution, then open <http://localhost:5000>
in your Windows browser (WSL forwards localhost). Clone into your Linux home folder
(for example `~/shiny-ball-tracker`), not under `/mnt/c`: the downloaded pictures are
tens of thousands of files, and Windows drives are much slower from WSL. To start the tracker in the background
whenever you log in to Windows:

```bash
deploy/wsl-autostart.sh install
```

The script uses whatever you set up: `.venv`, then uv, then the system Python. Output goes to
`data/server.log`, and `deploy/wsl-autostart.sh remove` undoes it. If you have
[systemd enabled in WSL](https://learn.microsoft.com/windows/wsl/systemd), you can use the
systemd service below instead.

### Linux server with systemd and a reverse proxy
This runs the app as its own user, starts it at boot, and puts a web server with a password
in front of it.

1. Put the project in `/opt/shiny-ball-tracker` and create a user that owns it:

   ```bash
   sudo git clone <this repository's URL> /opt/shiny-ball-tracker
   ```

   ```bash
   sudo useradd --system --home-dir /opt/shiny-ball-tracker --shell /usr/sbin/nologin tracker
   ```

2. Install the packages into a virtual environment:

   ```bash
   sudo apt install python3-venv
   ```

   ```bash
   cd /opt/shiny-ball-tracker && sudo python3 -m venv .venv && sudo .venv/bin/pip install -r requirements.txt
   ```

   ```bash
   sudo mkdir -p /opt/shiny-ball-tracker/data && sudo chown -R tracker: /opt/shiny-ball-tracker
   ```

3. Install the service. If you used other paths or another user name, edit the file first:

   ```bash
   sudo cp deploy/shiny-ball-tracker.service /etc/systemd/system/
   ```

   ```bash
   sudo systemctl daemon-reload && sudo systemctl enable --now shiny-ball-tracker
   ```

   Logs: `journalctl -u shiny-ball-tracker -f`.
4. Put a reverse proxy in front. Each file explains how to install it and add a password:
   - [`deploy/nginx.conf`](deploy/nginx.conf) for **nginx**
   - [`deploy/haproxy.cfg`](deploy/haproxy.cfg) for **HAProxy**
   - [`deploy/Caddyfile`](deploy/Caddyfile) for **Caddy**, the simplest if you want
     HTTPS, since it gets certificates by itself

The service listens on `127.0.0.1` only, so the proxy is the only way in.

### Docker or Podman
First create the folders the container saves into, so they belong to you and not to root:

```bash
mkdir -p data static/sprites/pokemon static/sprites/cries static/sprites/items static/thumbs static/anim
```

```bash
docker compose up -d
```

The container runs as user and group 1000, the first user on most Linux and WSL systems. If
`id -u` shows another number, start it with `TRACKER_UID=$(id -u) TRACKER_GID=$(id -g) docker compose up -d`.

This builds the image and serves it on <http://localhost:5000>. Your progress (`data/`) and
the downloaded pictures are kept in folders next to `compose.yaml`, so rebuilding the image
loses nothing. To reach it from other devices, change the port line in `compose.yaml`, and
put a password in front of it first.

### Other options
- **On a desktop computer without WSL** (Windows, macOS, Linux), `uv run app.py` is all you
  need. Use your system's own way to start it at login if you want that.
- **Access from your phone or anywhere** without opening ports: run it on a home server and
  use [Tailscale](https://tailscale.com/). `tailscale serve 5000` publishes it, with HTTPS,
  only to your own devices, which also solves the missing login.

## Using it

### Collection
- Pick a tab: All, a generation, Unown, Vivillon or Alcremie.
- Search by name, dex number or type, filter by status or matching ball.
- On a card, **✓** marks the shiny complete and **⏳** marks it in progress.
- A gold card is complete but not in a matching ball (see the popup below). The status
  menu's **Not in a matching ball** lists them.
- A finished tab turns green, with confetti when you complete it.
- Unown, Vivillon and Alcremie can only be completed once every form in their tab is.

### A Pokémon's popup
Click a card.
- **Overview:** choose the ball you used, see matching balls (and edit those
  suggestions), mark it, and see how it evolves, including regional forms. Once it is
  complete, tick **Not in a matching ball** if you settled for another ball for now (for
  example when the matching one was only in an event you missed). It still counts as
  complete.
- **Details:** stats, abilities, cry, games, locations, Pokédex entries and all sprites.
- **Moves:** what it learns in each game.
- Switch shiny/normal, click the picture to enlarge it or compare ♂/♀, and use the arrows
  (or ← →) to move to the next Pokémon.

### HOME order
Boxes of 30 in National Dex order, for sorting Pokémon HOME. Each Unown, Vivillon and
Alcremie form has its own slot.

### Balls
For each ball: how many missing shinies match it, how many match only that ball, and how
many you have picked it for. Click one to list them.

### Top of the page
**Animated sprites** switches to moving pictures (Legends Z-A, then Scarlet/Violet, then
Showdown). The title takes you back to the full collection.

### Settings
- **Fetch** a dex range. "Download again" also replaces what is already saved. Pokémon
  released after the built-in list are added automatically when you fetch their numbers.
- **Check for updates** lists what differs from PokeAPI and downloads only when you ask.
  A check over a range also looks for new animations. GitHub allows only 60 such requests
  an hour, so don't run big checks repeatedly.
- **Export / Restore** your progress as a file.
- Hide female variants or regional forms.

### Game icons
The Details tab shows an icon for each game, from `static/games/` (see Credits). Games
without an icon file get a coloured tile. To add or replace one, put an image file in
`static/games/` named after the game, for example `HOME_Sword_icon.png` or `Emerald.png`.
The app picks it up automatically.

## Your data and backups
Your marks are in `data/tracker.db`. The server copies it to `data/backups/` at start and
every six hours, only when something changed, and keeps the last 10. Use
**Settings → Export** for a portable backup file.

To go back to a copy, stop the server, then:

```bash
cp data/backups/tracker-<date>.db data/tracker.db
```

Everything else in `data/` and the downloaded pictures in `static/sprites/`, `static/thumbs/`
and `static/anim/` can be deleted at any time and fetched again.

### Updating the app
After `git pull`, restart the server. If `seed/defaults.json` changed, also run
`python3 seed.py update` (or `uv run seed.py update`) to load the new list and ball
suggestions. It backs up first and keeps your progress and your own suggestion edits.

## Where the data comes from
- **Ball suggestions, shiny locks and which forms are tracked** come from the community
  spreadsheet [Legal Matching Pokéballs](https://docs.google.com/spreadsheets/d/1bvIx7Q2Lxp7efHRrUh48WkuwirNlKardwSHVz_R8kA0) (see Credits). PokeAPI has no such
  information, so it ships with the app in `seed/defaults.json`: one line per entry, with
  readable ball names such as `"balls": ["moon", "dusk"]`.
- **Everything else** (pictures, types, stats, moves, evolutions, Pokédex entries) comes
  from [PokeAPI](https://pokeapi.co/) when you fetch. PokeAPI serves the facts itself; its
  pictures live in the [PokeAPI/sprites](https://github.com/PokeAPI/sprites) repository on
  GitHub, which is where PokeAPI's own image links point. Image downloads have no limit;
  only GitHub's file listings, used to find animations and to check for updates, are limited
  to 60 an hour.

### Updating the list from the spreadsheet (optional)
To pick up changes made to the spreadsheet since `seed/defaults.json` was last updated:

```bash
python3 import_data.py
```

This downloads the current public spreadsheet, backs up your database and updates it. Your
progress and your own suggestion edits are kept. You can also pass the path of a downloaded
`.xlsx` copy. To save the result as the built-in list for new installs (for example to
contribute it back to this repository):

```bash
python3 seed.py export
```

## Files
| Path | What it is |
|---|---|
| `app.py` | Web server and routes |
| `db.py` | Database, progress rules, backups |
| `seed.py`, `seed/defaults.json` | Built-in Pokémon list and ball suggestions |
| `import_data.py`, `matching.py` | Optional update from the spreadsheet; matching names to PokeAPI forms |
| `pokeapi.py`, `sync.py`, `updates.py` | Downloading, background jobs, update checks |
| `details.py`, `moves.py`, `evolution.py` | Popup information |
| `thumbs.py`, `animated.py` | Small and animated pictures |
| `templates/`, `static/css/`, `static/js/` | The website |
| `static/sprites/balls/` | Ball pictures, named by ball (`love.png`), kept in the repository |
| `static/games/` | Game icons (see Credits) |
| `deploy/` | WSL autostart, systemd service, nginx/HAProxy/Caddy examples |
| `Dockerfile`, `compose.yaml` | Container setup |
| `tests/` | Run with `python3 -m unittest discover tests` |

## Credits
- Pokémon data and sprites: [PokeAPI](https://pokeapi.co/) and
  [PokeAPI/sprites](https://github.com/PokeAPI/sprites).
- Ball suggestions: the [Legal Matching Pokéballs](https://docs.google.com/spreadsheets/d/1bvIx7Q2Lxp7efHRrUh48WkuwirNlKardwSHVz_R8kA0) spreadsheet, compiled by
  [u/OracleLink](https://www.reddit.com/user/OracleLink), with the original spreadsheet design
  by [u/adamlutz](https://www.reddit.com/user/adamlutz).
- Ball pictures in `static/sprites/balls/` come from the same spreadsheet.
- Game icons in `static/games/`: [Bulbagarden Archives](https://archives.bulbagarden.net/),
  from the categories [Pokémon HOME game icons](https://archives.bulbagarden.net/wiki/Category:Pok%C3%A9mon_HOME_game_icons)
  and [Nintendo DS game icons](https://archives.bulbagarden.net/wiki/Category:Nintendo_DS_game_icons).

Pokémon and Pokémon character names are trademarks of Nintendo, Creatures Inc. and GAME FREAK
inc. This is an unofficial fan project and is not affiliated with or endorsed by them.
