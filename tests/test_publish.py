"""Instagram auto-publish tests — koi asli publish nahi hota (fake runner)."""
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from automatic import pipeline, publish
from automatic.db import auto_publish_enabled, init_db
from automatic.seed import seed_if_empty

FAKE_ACCOUNT = {"user_fbid": "999888777", "username": "testuser"}


class FakeRunner:
    """ffmpeg -> cover file banao; instagram-cli -> scripted jawab."""

    def __init__(self, post_feed_rc=0, post_feed_out='{"media_id": "m123"}',
                 post_feed_err=""):
        self.calls = []
        self.post_feed_rc = post_feed_rc
        self.post_feed_out = post_feed_out
        self.post_feed_err = post_feed_err

    def __call__(self, cmd, **kwargs):
        self.calls.append(list(cmd))
        if cmd[0] == "ffmpeg":
            Path(cmd[-1]).parent.mkdir(parents=True, exist_ok=True)
            Path(cmd[-1]).write_bytes(b"\xff\xd8fakejpg")
            return subprocess.CompletedProcess(cmd, 0, "", "")
        if cmd[1] == "accounts":
            return subprocess.CompletedProcess(
                cmd, 0, json.dumps({"accounts": [
                    {"user_fbid": FAKE_ACCOUNT["user_fbid"],
                     "username": FAKE_ACCOUNT["username"]}]}), "")
        if cmd[1] == "post-feed":
            return subprocess.CompletedProcess(
                cmd, self.post_feed_rc, self.post_feed_out, self.post_feed_err)
        raise AssertionError("unexpected command: " + str(cmd))

    @property
    def post_feed_calls(self):
        return [c for c in self.calls if len(c) > 1 and c[1] == "post-feed"]


class TestPublish(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.conn = init_db(Path(self.tmp.name) / "test.db")
        seed_if_empty(self.conn)
        self._orig_data_dir = publish.DATA_DIR
        publish.DATA_DIR = Path(self.tmp.name) / "data"
        self.video = Path(self.tmp.name) / "reel.mp4"
        self.video.write_bytes(b"fake mp4 bytes")

    def tearDown(self):
        publish.DATA_DIR = self._orig_data_dir
        self.conn.close()
        self.tmp.cleanup()

    def make_draft(self, scheduled_at="2999-01-01T10:00", render_is_demo=0,
                   is_demo=0, status="scheduled", caption=""):
        draft = pipeline.create_draft(self.conn, 1, "Test kahani topic")
        self.conn.execute(
            """UPDATE drafts SET status=?, scheduled_at=?, video_path=?,
                 render_is_demo=?, is_demo=?, caption=? WHERE id=?""",
            (status, scheduled_at, str(self.video), render_is_demo, is_demo,
             caption or draft["caption"], draft["id"]))
        self.conn.commit()
        return draft["id"]

    def test_auto_publish_default_on(self):
        self.assertTrue(auto_publish_enabled(self.conn))

    def test_caption_truncation(self):
        long = "shabd " * 600
        out = publish.truncate_caption(long)
        self.assertLessEqual(len(out), 2200)
        self.assertEqual(publish.truncate_caption("chhota caption"),
                         "chhota caption")

    def test_dry_run_command_shape(self):
        draft_id = self.make_draft(caption="x" * 3000)
        runner = FakeRunner()
        result = publish.publish_draft(
            self.conn, draft_id, mode="auto", dry_run=True, runner=runner,
            account_override=FAKE_ACCOUNT)
        self.assertTrue(result["dry_run"])
        self.assertEqual(runner.post_feed_calls, [])  # execute nahi hua
        cmd = result["command"]
        self.assertEqual(cmd[1], "post-feed")
        self.assertIn("--file", cmd)
        self.assertIn("--cover", cmd)
        self.assertIn("covers", cmd[cmd.index("--cover") + 1])
        caption = cmd[cmd.index("--caption") + 1]
        self.assertLessEqual(len(caption), 2200)
        self.assertEqual(cmd[cmd.index("--publish-at") + 1],
                         "2999-01-01T10:00:00+05:30")
        self.assertNotIn(FAKE_ACCOUNT["user_fbid"], cmd)  # dry-run mein masked

    def test_demo_guard_blocks(self):
        for kwargs in ({"render_is_demo": 1}, {"is_demo": 1}):
            draft_id = self.make_draft(**kwargs)
            runner = FakeRunner()
            with self.assertRaises(publish.PublishBlocked):
                publish.publish_draft(
                    self.conn, draft_id, mode="now", runner=runner,
                    account_override=FAKE_ACCOUNT)
            self.assertEqual(runner.post_feed_calls, [])

    def test_not_connected_recorded(self):
        draft_id = self.make_draft()
        result = publish.publish_draft(
            self.conn, draft_id, mode="auto", runner=FakeRunner(),
            account_override=[])
        self.assertEqual(result["publish_state"], "not_connected")
        draft = pipeline.get_draft(self.conn, draft_id)
        self.assertEqual(draft["publish_state"], "not_connected")

    def test_overdue_auto_does_not_publish(self):
        draft_id = self.make_draft(scheduled_at="2000-01-01T10:00",
                                   status="ready")
        runner = FakeRunner()
        result = publish.publish_draft(
            self.conn, draft_id, mode="auto", runner=runner,
            account_override=FAKE_ACCOUNT)
        self.assertEqual(result["publish_state"], "overdue")
        self.assertEqual(runner.post_feed_calls, [])

    def test_schedule_success_and_no_double_publish(self):
        draft_id = self.make_draft()
        runner = FakeRunner()
        result = publish.publish_draft(
            self.conn, draft_id, mode="auto", runner=runner,
            account_override=FAKE_ACCOUNT)
        self.assertEqual(result["publish_state"], "scheduled_on_instagram")
        draft = pipeline.get_draft(self.conn, draft_id)
        self.assertEqual(draft["instagram_media_id"], "m123")
        again = publish.publish_draft(
            self.conn, draft_id, mode="auto", runner=runner,
            account_override=FAKE_ACCOUNT)
        self.assertEqual(again["publish_state"], "scheduled_on_instagram")
        self.assertEqual(len(runner.post_feed_calls), 1)  # dobara nahi gaya

    def test_publish_now_no_publish_at(self):
        draft_id = self.make_draft(scheduled_at="2000-01-01T10:00",
                                   status="ready")
        runner = FakeRunner()
        result = publish.publish_draft(
            self.conn, draft_id, mode="now", runner=runner,
            account_override=FAKE_ACCOUNT)
        self.assertEqual(result["publish_state"], "published")
        self.assertNotIn("--publish-at", runner.post_feed_calls[0])

    def test_uncertain_failure_never_auto_retries(self):
        draft_id = self.make_draft()
        runner = FakeRunner(post_feed_rc=1, post_feed_out="",
                            post_feed_err="connection reset by peer")
        result = publish.publish_draft(
            self.conn, draft_id, mode="auto", runner=runner,
            account_override=FAKE_ACCOUNT)
        self.assertEqual(result["publish_state"], "failed_uncertain")
        again = publish.publish_draft(
            self.conn, draft_id, mode="auto", runner=runner,
            account_override=FAKE_ACCOUNT)
        self.assertEqual(again["publish_state"], "failed_uncertain")
        self.assertEqual(len(runner.post_feed_calls), 1)

    def test_account_status_hides_fbid(self):
        with patch.object(publish, "list_accounts",
                          return_value=([FAKE_ACCOUNT], "")):
            status = publish.account_status(self.conn)
        self.assertTrue(status["connected"])
        self.assertEqual(status["usernames"], ["testuser"])
        self.assertNotIn(FAKE_ACCOUNT["user_fbid"], json.dumps(status))


if __name__ == "__main__":
    unittest.main()
