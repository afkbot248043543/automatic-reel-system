"""Smoke tests — chalao: python3 -m unittest discover -s tests -v"""
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from automatic import core, pipeline
from automatic.db import init_db
from automatic.seed import seed_if_empty


class TestCore(unittest.TestCase):
    def test_outperformer_ratio(self):
        self.assertEqual(core.ratio(900000, 300000), 3.0)
        self.assertTrue(core.is_outperformer(900000, 300000))
        self.assertFalse(core.is_outperformer(899999, 300000))
        self.assertEqual(core.ratio(1000, 0), 0.0)
        self.assertFalse(core.is_outperformer(1000, 0))

    def test_hook_rule_count_at_least_120(self):
        self.assertGreaterEqual(core.hook_rule_count(), 120)

    def test_breakdown(self):
        bd = core.make_breakdown(
            "Hook wali pehli line hai.\nBeech ki baat yeh hai.\n"
            "Phir twist aaya.\nComment mein batao aur follow karo.")
        self.assertEqual(bd["hook"], "Hook wali pehli line hai.")
        self.assertIn("Comment", bd["cta"])
        self.assertEqual(len(bd["scenes"]), 4)
        self.assertTrue(bd["beats"])

    def test_script_generation(self):
        gen = core.generate_script("Purani haveli ka band kamra",
                                   "Darr Ki Kahani", "horror tone")
        self.assertIn("band kamra", gen["script"].lower())
        self.assertGreaterEqual(gen["word_count"], 60)
        self.assertGreaterEqual(len(core.split_lines(gen["script"])), 5)

    def test_trial_variants_distinct_hooks(self):
        variants = core.trial_variants("Nadi mein aag", "Itihas Shorts", "history")
        self.assertEqual(len(variants), 3)
        hooks = {v["hook"] for v in variants}
        self.assertEqual(len(hooks), 3)


class TestPipeline(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.conn = init_db(Path(self.tmp.name) / "test.db")
        seed_if_empty(self.conn)

    def tearDown(self):
        self.conn.close()
        self.tmp.cleanup()

    def test_seed_has_demo_reels_and_outperformers(self):
        reels = self.conn.execute("SELECT * FROM reels").fetchall()
        self.assertGreaterEqual(len(reels), 12)
        self.assertTrue(all(r["is_demo"] for r in reels))
        hot = [r for r in reels
               if core.is_outperformer(r["views"], r["creator_avg_views"])]
        self.assertGreaterEqual(len(hot), 4)

    def test_night_run_creates_draft(self):
        result = pipeline.night_run(self.conn, render=False)
        self.assertIsNotNone(result["draft_id"])
        draft = pipeline.get_draft(self.conn, result["draft_id"])
        self.assertEqual(draft["status"], "draft")
        self.assertTrue(draft["script"])
        run = self.conn.execute("SELECT * FROM runs ORDER BY id DESC").fetchone()
        self.assertIn("Night Run", run["log"])

    def test_approve_schedule_ready_and_package(self):
        draft = pipeline.create_draft(self.conn, 1, "Test topic kahani")
        self.conn.execute("UPDATE drafts SET status='approved' WHERE id=?",
                          (draft["id"],))
        self.conn.execute(
            "UPDATE drafts SET status='scheduled', scheduled_at='2000-01-01T00:00' "
            "WHERE id=?", (draft["id"],))
        self.conn.commit()
        moved = pipeline.tick_scheduler(self.conn)
        self.assertIn(draft["id"], moved)
        after = pipeline.get_draft(self.conn, draft["id"])
        self.assertEqual(after["status"], "ready")
        pkg = pipeline.make_package(self.conn, draft["id"])
        self.assertIn("caption.txt", pkg["files"])
        self.assertTrue(Path(pkg["zip"]).exists())


if __name__ == "__main__":
    unittest.main()
