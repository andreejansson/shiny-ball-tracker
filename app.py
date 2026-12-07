#!/usr/bin/env python3
"""Web server for the tracker. Run with: python3 app.py (or: uv run app.py)

Settings, from the environment:
    TRACKER_HOST   address to listen on (default 127.0.0.1; 0.0.0.0 for every interface)
    TRACKER_PORT   port (default 5000)
"""
import os
import re
import sqlite3
import sys
import threading
import time

from flask import Flask, jsonify, render_template, request, send_from_directory

import animated
import db
import details
import moves
import pokeapi
import seed
import sync
import thumbs

app = Flask(__name__)


@app.get("/")
def index():
    return render_template("index.html")


@app.get("/api/data")
def data():
    return jsonify(db.load_all())


@app.put("/api/progress/<path:key>")
def progress(key):
    # get_json() only accepts application/json, so other websites can't post forms here.
    body = request.get_json()
    if not isinstance(body, dict):
        return jsonify(error="expected a JSON object"), 400
    try:
        db.save_progress(key, body.get("complete"), body.get("ball_id"),
                         in_progress=body.get("in_progress", False),
                         placeholder=body.get("placeholder", False))
    except KeyError:
        return jsonify(error="unknown Pokémon"), 404
    except ValueError as error:
        return jsonify(error=str(error)), 400
    return "", 204


@app.put("/api/suggestions/<path:key>")
def suggestions(key):
    body = request.get_json()
    if not isinstance(body, dict):
        return jsonify(error="expected a JSON object"), 400
    try:
        db.save_suggestions(key, body.get("variant"), body.get("balls"))
    except KeyError:
        return jsonify(error="unknown Pokémon"), 404
    except ValueError as error:
        return jsonify(error=str(error)), 400
    return "", 204


@app.get("/api/sync")
def sync_status():
    return jsonify(sync.status)


@app.post("/api/sync")
def sync_start():
    body = request.get_json()
    if not isinstance(body, dict):
        return jsonify(error="expected a JSON object"), 400
    try:
        if "update" in body:
            sync.apply(body["update"])
        else:
            sync.start(body.get("first"), body.get("last"), body.get("refresh"),
                       body.get("kind", "fetch"))
    except ValueError as error:
        return jsonify(error=str(error)), 400
    except OSError:
        return jsonify(error="could not reach PokeAPI"), 502
    return jsonify(sync.status), 202


@app.get("/api/details/<path:key>")
def pokemon_details(key):
    try:
        return jsonify(details.get(key))
    except KeyError:
        return jsonify(error="unknown Pokémon"), 404
    except OSError:
        return jsonify(error="could not reach PokeAPI"), 502


@app.get("/api/moves/<path:key>")
def pokemon_moves(key):
    try:
        return jsonify(moves.get(key))
    except KeyError:
        return jsonify(error="unknown Pokémon"), 404
    except OSError:
        return jsonify(error="could not reach PokeAPI"), 502


@app.get("/remote/<path:relative>")
def remote_sprite(relative):
    """Gallery pictures: saved the first time they are viewed."""
    if not re.fullmatch(r"pokemon/[\w./-]+\.(png|gif|webp)", relative) or ".." in relative:
        return "", 404
    try:
        pokeapi.save_image(pokeapi.SPRITE_PREFIX + relative)
    except OSError:
        return "", 502
    return send_from_directory(pokeapi.SPRITE_DIR, relative)


@app.get("/anim/<int:size>/<path:relative>")
def animated_sprite(size, relative):
    try:
        path = animated.sized(relative, size)
    except KeyError:
        return "", 404
    except OSError:
        return "", 502
    return send_from_directory(app.static_folder, path, max_age=86400)


@app.get("/api/export")
def export_backup():
    response = jsonify(db.export_data())
    response.headers["Content-Disposition"] = "attachment; filename=shiny-tracker-backup.json"
    return response


@app.post("/api/import")
def import_backup():
    try:
        restored, skipped = db.import_data(request.get_json())
    except ValueError as error:
        return jsonify(error=str(error)), 400
    return jsonify(restored=restored, skipped=skipped)


def keep_backups():
    """Back up at start and a few times a day, since the server may run for weeks."""
    while True:
        try:
            saved = db.backup()
            if saved:
                print(f"Backed up your progress to {saved}")
        except (OSError, sqlite3.Error) as error:
            print(f"Backup failed: {error}")
        time.sleep(6 * 3600)


def main():
    # Print each line right away, also when output goes to a log file (wsl-autostart, Docker).
    sys.stdout.reconfigure(line_buffering=True)
    if seed.ensure():
        print("New database: filled it with the built-in Pokémon list.")
    elif db.migrate_ball_ids(before=db.backup):
        print("Renamed balls to their readable ids (a backup was made first).")
    threading.Thread(target=keep_backups, daemon=True).start()
    # Make thumbnails for sprites saved before thumbnails existed.
    threading.Thread(target=thumbs.make_missing, daemon=True).start()
    host = os.environ.get("TRACKER_HOST", "127.0.0.1")
    port = int(os.environ.get("TRACKER_PORT", "5000"))
    print(f"Shiny Ball Tracker on http://{'localhost' if host in ('127.0.0.1', '0.0.0.0') else host}:{port}")
    # One process only: background jobs and their status live in this process.
    try:
        from waitress import serve
    except ImportError:
        app.run(host=host, port=port, threaded=True)
    else:
        serve(app, host=host, port=port, threads=8)


if __name__ == "__main__":
    main()
