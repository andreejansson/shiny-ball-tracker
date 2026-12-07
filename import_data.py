#!/usr/bin/env python3
"""Optional: update the list from the "Legal Matching Pokéballs" spreadsheet.

You don't need this to run the tracker; the built-in list in seed/defaults.json is used.
Use it to pick up changes made to the spreadsheet since:

    python3 import_data.py              # downloads the current public spreadsheet
    python3 import_data.py file.xlsx    # or use a downloaded copy
    python3 seed.py export              # optional: save the result as the built-in list

Your progress is kept, and the database is backed up first. The reader expects the
layout of version 2.1; if the spreadsheet's layout changes, this may fail.
"""
import io
import re
import sys
import urllib.error
import urllib.request
import zipfile
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import db
from seed import entry, save

NS = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"
REL = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id"


def read_workbook(path):
    """Return {sheet name: {(column, row): text or formula}}."""
    with zipfile.ZipFile(path) as z:
        shared = ["".join(t.text or "" for t in si.iter(NS + "t"))
                  for si in ET.fromstring(z.read("xl/sharedStrings.xml"))]
        targets = {r.get("Id"): r.get("Target")
                   for r in ET.fromstring(z.read("xl/_rels/workbook.xml.rels"))}
        sheets = {}
        for sheet in ET.fromstring(z.read("xl/workbook.xml")).iter(NS + "sheet"):
            target = targets[sheet.get(REL)].lstrip("/").removeprefix("xl/")
            cells = {}
            for c in ET.fromstring(z.read("xl/" + target)).iter(NS + "c"):
                col, row = re.match(r"([A-Z]+)(\d+)", c.get("r")).groups()
                f, v = c.find(NS + "f"), c.find(NS + "v")
                if f is not None and f.text:
                    cells[col, int(row)] = "=" + f.text
                elif v is not None and v.text:
                    cells[col, int(row)] = shared[int(v.text)] if c.get("t") == "s" else v.text
            sheets[sheet.get("name")] = cells
    return sheets


def image_url(cells, value):
    """Resolve =image("..."&B1&".png") formulas to a plain URL."""
    match = re.match(r"=image\((.*)\)$", value or "", re.I)
    if not match:
        return None
    parts = []
    for part in match.group(1).split("&"):
        part = part.strip()
        if part.startswith('"'):
            parts.append(part.strip('"'))
        else:
            col, row = re.match(r"\$?([A-Z]+)\$?(\d+)", part).groups()
            parts.append(cells[col, int(row)])
    return "".join(parts)


def ball_id(url):
    return Path(url).stem if url and "i.imgur.com" in url else None


def next_col(col, step=1):
    return chr(ord(col) + step)


def ball_list(cells, col, rows):
    return [b for r in rows if (b := ball_id(image_url(cells, cells.get((col, r)))))]


def read_ball_key(intro):
    """The Intro tab pairs each ball picture with its name in the next column."""
    balls = []
    for (col, row), value in intro.items():
        if value.endswith(" Ball"):
            picture = image_url(intro, intro.get((next_col(col, -1), row)))
            if ball_id(picture):
                balls.append((ball_id(picture), value, picture))
    return balls


def read_generation(cells, generation):
    # Each block: a header row (dex number, name), 3 normal rows, 3 shiny rows.
    headers = sorted(((row, col) for (col, row), v in cells.items()
                      if re.fullmatch(r"\d{4}", v)))
    found = []
    for row, col in headers:
        name_col = next_col(col)
        raw = cells[name_col, row].strip()
        gendered = "*" in raw
        name = re.sub(r"^\d+ - ", "", raw.replace("*", "").strip())
        texts = [cells.get((col, r), "") for r in range(row + 1, row + 7)]
        locked = any("Not available" in t for t in texts[3:])
        note = next((" ".join(t.split()) for t in texts
                     if t and not t.startswith("=") and "Not available" not in t), "")
        # Entries that point to another tab have no picture, so use the default one.
        default = "https://pokejungle.net/sprites/{}/" + cells[col, row] + ".png"
        found.append(entry(
            f"{cells[col, row]}|{name}", int(cells[col, row]), name, str(generation),
            image_url(cells, cells.get((name_col, row + 1))) or default.format("normal"),
            image_url(cells, cells.get((name_col, row + 4))) or default.format("shiny"),
            ball_list(cells, col, range(row + 1, row + 4)),
            ball_list(cells, col, range(row + 4, row + 7)),
            gender="both" if gendered else "", locked=locked, note=note))
    return found


def read_vivillon(cells):
    found = []
    for header in (2, 6, 10):
        for col in "BDFHJLN":
            form = cells.get((col, header), "")
            url = image_url(cells, cells.get((next_col(col), header + 1)))
            if not url or "Shiny" in form:
                continue
            normal = url.replace("/shiny/", "/normal/")
            balls = ball_list(cells, col, range(header + 1, header + 4))
            found.append(entry(f"vivillon|{form}", 666, f"Vivillon ({form})", "vivillon",
                               normal, normal.replace("/normal/", "/shiny/"), balls, balls))
    return found


def read_alcremie(cells):
    # Shiny Alcremie looks the same for every cream, so only the sweet matters.
    shiny_row = next(r for (c, r), v in cells.items() if c == "A" and "Shiny" in v)
    found = []
    for col in "BDFHJLN":
        sweet = cells[next_col(col), 2]
        found.append(entry(
            f"alcremie|{sweet}", 869, f"Alcremie ({sweet})", "alcremie",
            image_url(cells, cells[next_col(col), 3]),
            image_url(cells, cells[next_col(col), shiny_row]),
            ball_list(cells, col, (3, 4)),
            ball_list(cells, col, (shiny_row, shiny_row + 1))))
    return found


def exists(url):
    request = urllib.request.Request(url, method="HEAD",
                                     headers={"User-Agent": "shiny-ball-tracker"})
    try:
        with urllib.request.urlopen(request, timeout=20):
            return True
    except urllib.error.HTTPError as error:
        return error.code != 404
    except OSError:
        return True  # offline: assume it exists rather than fail the import


def split_genders(entries):
    """Turn each starred entry into a male and a female entry."""
    def variant(url, female):
        base = re.sub(r"-f\.png$", ".png", url)
        return re.sub(r"\.png$", "-f.png", base) if female else base

    wanted = {variant(e[k], True) for e in entries if e["gender"]
              for k in ("normal_sprite", "shiny_sprite") if "pokejungle" in e[k]}
    with ThreadPoolExecutor(8) as pool:
        available = dict(zip(wanted, pool.map(exists, wanted)))

    result, missing = [], []
    for e in entries:
        if not e["gender"]:
            result.append(e)
            continue
        for gender in ("male", "female"):
            copy = dict(e, gender=gender, key=f"{e['key']}|{gender}")
            for k in ("normal_sprite", "shiny_sprite"):
                url = variant(e[k], gender == "female")
                if gender == "female" and not available.get(url):
                    missing.append(url)
                    url = variant(e[k], False)
                copy[k] = url
            result.append(copy)
    if missing:
        print(f"Note: {len(missing)} female sprites not found, using the default:")
        print("  " + "\n  ".join(missing))
    return result


def type_suggestions(intro):
    """Read the Intro tab's "ball by type" list, used for Arceus."""
    names = {ball: name for ball, name, _ in read_ball_key(intro)}
    pairs = []
    for row in sorted(r for c, r in intro if c == "O"):
        icon = re.search(r"/(\w+?)IC_SV", intro["O", row])
        ball = ball_id(image_url(intro, intro.get(("Q", row))))
        if icon and ball:
            pairs.append(f"{icon.group(1)}: {names[ball]}")
    return "Suggested balls by type. " + ", ".join(pairs)


def rewrite_notes(entries, intro):
    """Replace notes that mention spreadsheet tabs with ones that fit the site."""
    for e in entries:
        if "Intro tab" in e["note"]:
            e["note"] = type_suggestions(intro)
        elif "Forms tab" in e["note"]:
            e["note"] = f"See the {e['name']} filter for ball suggestions for each form."


def unown_forms(entries):
    """One "Unown" entry in the dex, and its 28 letters in a tab of their own."""
    base = next(e for e in entries if e["name"] == "Unown (All)")
    base.update(key="0201|Unown", name="Unown", note="")
    forms = []
    for letter in [*"ABCDEFGHIJKLMNOPQRSTUVWXYZ", "!", "?"]:
        slug = {"A": "", "!": "-exclamation", "?": "-question"}.get(letter, "-" + letter.lower())
        copy = dict(base, key=f"unown|{letter}", name=f"Unown ({letter})", section="unown")
        for k in ("normal_sprite", "shiny_sprite"):
            copy[k] = re.sub(r"\.png$", f"{slug}.png", base[k])
        forms.append(copy)
    return entries + forms


def parse(path):
    sheets = read_workbook(path)
    balls = read_ball_key(sheets["Intro"])
    entries = []
    for generation in range(1, 10):
        entries += read_generation(sheets[f"Gen {generation}"], generation)
    entries += read_vivillon(sheets["Vivillon"]) + read_alcremie(sheets["Alcremie"])
    rewrite_notes(entries, sheets["Intro"])
    entries = unown_forms(entries)
    # The sheet names balls by their imgur picture; the tracker uses readable ids.
    ids = {picture: db.ball_slug(name) for picture, name, _ in balls}
    for e in entries:
        for k in ("normal_balls", "shiny_balls"):
            e[k] = [ids[b] for b in e[k]]
    return [(ids[picture], name, url) for picture, name, url in balls], entries


SHEET = ("https://docs.google.com/spreadsheets/d/"
         "1bvIx7Q2Lxp7efHRrUh48WkuwirNlKardwSHVz_R8kA0/export?format=xlsx")


def download_sheet():
    print("Downloading the spreadsheet from Google Sheets...")
    request = urllib.request.Request(SHEET, headers={"User-Agent": "shiny-ball-tracker"})
    with urllib.request.urlopen(request, timeout=60) as response:
        return io.BytesIO(response.read())


def main():
    if len(sys.argv) > 2 or sys.argv[1:2] in (["-h"], ["--help"]):
        raise SystemExit(__doc__)
    source = sys.argv[1] if len(sys.argv) == 2 else download_sheet()
    balls, entries = parse(source)
    entries = split_genders(entries)
    db.backup()
    db.migrate_ball_ids()  # keep older databases' progress pointing at the right balls
    save(balls, entries)
    print(f"Imported {len(entries)} entries and {len(balls)} balls.")


if __name__ == "__main__":
    main()
