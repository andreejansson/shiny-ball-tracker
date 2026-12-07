"""Run with: python3 -m unittest discover tests

Every test uses a temporary database; your own data/tracker.db is never opened.
"""
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import db  # noqa: E402
import seed  # noqa: E402

BALLS = [("love", "Love Ball", "love.png")]


def entry(key, dex, name, section):
    return seed.entry(key, dex, name, section, "", "", [], ["love"])


ENTRIES = [entry("0001|Bulbasaur", 1, "Bulbasaur", "1"),
           entry("0201|Unown", 201, "Unown", "2"),
           entry("unown|A", 201, "Unown (A)", "unown"),
           entry("unown|B", 201, "Unown (B)", "unown")]


class Tracker(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)
        self.path = self.folder / "tracker.db"
        seed.save(BALLS, ENTRIES, self.path)

    def progress(self, key):
        rows = db.export_data(self.path)["progress"]
        return next((r for r in rows if r["key"] == key), None)

    def mark(self, key, complete=True, ball=None, started=False):
        db.save_progress(key, complete, ball, self.path, started)

    def test_reimport_keeps_progress(self):
        self.mark("0001|Bulbasaur", ball="love")
        seed.save(BALLS, ENTRIES, self.path)
        self.assertEqual(self.progress("0001|Bulbasaur")["ball_id"], "love")

    def test_bad_input_is_refused(self):
        with self.assertRaises(KeyError):
            self.mark("nope")
        with self.assertRaises(ValueError):
            self.mark("0001|Bulbasaur", ball="nope")
        with self.assertRaises(ValueError):
            self.mark("0001|Bulbasaur", complete="yes")

    def test_complete_is_never_also_in_progress(self):
        self.mark("0001|Bulbasaur", started=True)
        self.assertFalse(self.progress("0001|Bulbasaur")["in_progress"])

    def test_placeholder_only_while_complete(self):
        db.save_progress("0001|Bulbasaur", True, "love", self.path, placeholder=True)
        self.assertTrue(self.progress("0001|Bulbasaur")["placeholder"])
        backup = db.export_data(self.path)
        self.mark("0001|Bulbasaur", complete=False)
        self.assertFalse(self.progress("0001|Bulbasaur")["placeholder"])
        db.import_data(backup, self.path)
        self.assertTrue(self.progress("0001|Bulbasaur")["placeholder"])
        db.save_progress("0001|Bulbasaur", False, None, self.path, placeholder=True)
        self.assertFalse(self.progress("0001|Bulbasaur")["placeholder"])

    def test_species_needs_all_its_forms(self):
        self.mark("unown|A")
        with self.assertRaises(ValueError):
            self.mark("0201|Unown")
        self.mark("unown|B")
        self.mark("0201|Unown")
        db.save_progress("0201|Unown", True, None, self.path, placeholder=True)
        self.mark("unown|B", complete=False)
        self.assertFalse(self.progress("0201|Unown")["complete"])
        self.assertFalse(self.progress("0201|Unown")["placeholder"])

    def test_restore_works_in_any_order(self):
        for key in ("unown|A", "unown|B", "0201|Unown"):
            self.mark(key)
        backup = db.export_data(self.path)
        backup["progress"].sort(key=lambda r: r["key"])  # the species comes first
        for key in ("unown|A", "unown|B"):
            self.mark(key, complete=False)
        self.assertEqual(db.import_data(backup, self.path), (3, 0))
        self.assertTrue(self.progress("0201|Unown")["complete"])

    def test_new_database_is_filled_from_the_seed(self):
        fresh = self.folder / "fresh.db"
        self.assertTrue(seed.ensure(fresh))
        self.assertFalse(seed.ensure(fresh))  # never twice
        with db.connect(fresh) as con:
            self.assertGreater(con.execute("SELECT COUNT(*) FROM balls").fetchone()[0], 20)
            self.assertGreater(con.execute("SELECT COUNT(*) FROM pokemon").fetchone()[0], 1000)
            ball = con.execute("SELECT id FROM balls LIMIT 1").fetchone()[0]
        db.save_progress("0001|Bulbasaur", True, ball, fresh)
        with self.assertRaises(ValueError):  # forms are listed, so the rule applies
            db.save_progress("0201|Unown", True, None, fresh)

    def test_old_imgur_ball_ids_are_renamed(self):
        old = self.folder / "old.db"
        seed.save([("a9HBljD", "Love Ball", "x.png")],
                  [seed.entry("0001|Bulbasaur", 1, "Bulbasaur", "1", "", "", ["a9HBljD"], [])],
                  old)
        db.save_progress("0001|Bulbasaur", True, "a9HBljD", old)
        db.save_suggestions("0001|Bulbasaur", "shiny", ["a9HBljD"], old)
        self.assertTrue(db.migrate_ball_ids(old))
        self.assertFalse(db.migrate_ball_ids(old))
        data = db.export_data(old)
        self.assertEqual(data["progress"][0]["ball_id"], "love")
        self.assertEqual(data["ball_edits"][0]["balls"], ["love"])
        with db.connect(old) as con:
            self.assertEqual(con.execute("SELECT normal_balls FROM pokemon").fetchone()[0],
                             '["love"]')

    def test_restore_accepts_old_imgur_ball_ids(self):
        backup = {"progress": [{"key": "0001|Bulbasaur", "complete": 1, "ball_id": "a9HBljD"}],
                  "ball_edits": [{"key": "0001|Bulbasaur", "variant": "normal",
                                  "balls": ["a9HBljD"]}]}
        self.assertEqual(db.import_data(backup, self.path), (2, 0))
        self.assertEqual(self.progress("0001|Bulbasaur")["ball_id"], "love")

    def test_ball_names_become_ids(self):
        self.assertEqual(db.ball_slug("Poké Ball"), "poke")
        self.assertEqual(db.ball_slug("Love Ball"), "love")
        self.assertEqual(set(db.LEGACY_BALLS.values()),
                         {b[0] for b in seed.read()[0]})

    def test_backup_only_when_changed_and_old_ones_go(self):
        copies = self.folder / "backups"
        self.assertIsNotNone(db.backup(self.path, keep=2))
        self.assertIsNone(db.backup(self.path, keep=2))
        self.mark("unown|A")
        db.backup(self.path, keep=2)
        self.mark("unown|B")
        newest = db.backup(self.path, keep=2)
        self.assertEqual(len(list(copies.glob("tracker-*.db"))), 2)
        self.assertEqual(db.export_data(newest), db.export_data(self.path))


if __name__ == "__main__":
    unittest.main()
