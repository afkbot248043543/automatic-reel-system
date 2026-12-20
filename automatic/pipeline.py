"""Pipeline actions: night run, export package, URL metadata (zeitgeist)."""
import json
import shutil
import subprocess
import zipfile
from pathlib import Path

from . import core
from .db import DATA_DIR, get_breakdown, now_iso, save_breakdown
from .render import render_video

ZEITGEIST = "/opt/hatch/bin/hatch-zeitgeist"


def fetch_url_metadata(url):
    """Instagram URL se caption/author/likes/comments lao (zeitgeist).

    Yeh scraping nahi hai — approved lookup tool hai. Views nahi milte,
    woh user ko khud bharna hoga.
    """
    if not Path(ZEITGEIST).exists():
        raise RuntimeError("hatch-zeitgeist available nahi hai is machine par.")
    proc = subprocess.run([ZEITGEIST, "--post-url", url, "--raw", "--no-save"],
                          capture_output=True, text=True, timeout=60)
    if proc.returncode != 0:
        raise RuntimeError("Metadata nahi mila: " + (proc.stderr or proc.stdout)[:300])
    data = json.loads(proc.stdout)
    return {
        "creator": ("@" + data["author_handle"]) if data.get("author_handle") else "",
        "title": (data.get("caption") or "").splitlines()[0][:160] if data.get("caption") else "",
        "caption": data.get("caption") or "",
        "likes": data.get("like_count") or 0,
        "comments": data.get("comment_count") or 0,
        "url": data.get("post_url") or url,
    }


def ensure_breakdown(conn, reel):
    existing = get_breakdown(conn, reel["id"])
    if existing and existing.get("hook"):
        return existing
    bd = core.make_breakdown(reel.get("transcript", ""), reel.get("title", ""))
    return save_breakdown(conn, reel["id"], bd)


def create_draft(conn, channel_id, topic, reel_id=None, parent_id=None,
                 is_demo=0, is_trial=0, script=None, title=None):
    channel = conn.execute("SELECT * FROM channels WHERE id=?",
                           (channel_id,)).fetchone()
    channel = dict(channel) if channel else {"name": "", "brain": ""}
    breakdown = None
    if reel_id:
        reel = conn.execute("SELECT * FROM reels WHERE id=?", (reel_id,)).fetchone()
        if reel:
            breakdown = ensure_breakdown(conn, dict(reel))
    if script is None:
        gen = core.generate_script(topic, channel["name"], channel.get("brain", ""),
                                   breakdown=breakdown)
        script = gen["script"]
    caption = core.make_caption(topic, channel["name"], script)
    cur = conn.execute(
        """INSERT INTO drafts (channel_id, reel_id, parent_id, topic, title,
             script, status, caption, is_demo, is_trial, created_at, updated_at)
           VALUES (?,?,?,?,?,?,'draft',?,?,?,?,?)""",
        (channel_id, reel_id, parent_id, topic, title or topic, script,
         caption, is_demo, is_trial, now_iso(), now_iso()))
    conn.commit()
    return get_draft(conn, cur.lastrowid)


def get_draft(conn, draft_id):
    row = conn.execute(
        """SELECT d.*, c.name AS channel_name FROM drafts d
           LEFT JOIN channels c ON c.id=d.channel_id WHERE d.id=?""",
        (draft_id,)).fetchone()
    return dict(row) if row else None


def render_draft(conn, draft_id, demo=False):
    draft = get_draft(conn, draft_id)
    if not draft:
        raise ValueError("Draft nahi mila.")
    audio = None
    if draft.get("audio_path") and Path(draft["audio_path"]).exists() and not demo:
        audio = draft["audio_path"]
    out = DATA_DIR / "renders" / f"draft-{draft_id}.mp4"
    render_is_demo = bool(demo or not audio)
    result = render_video(draft["script"], draft["topic"],
                          draft.get("channel_name", ""), out,
                          audio_path=audio, is_demo=render_is_demo)
    # Naya render = purani publish koshish bekaar, state reset karo
    # (lekin jo Instagram par ja chuka hai use haath mat lagao)
    conn.execute(
        """UPDATE drafts SET video_path=?, render_is_demo=?, updated_at=?,
             publish_state=CASE WHEN publish_state IN
               ('scheduled_on_instagram','published','failed_uncertain')
               THEN publish_state ELSE '' END,
             publish_error=CASE WHEN publish_state IN
               ('scheduled_on_instagram','published','failed_uncertain')
               THEN publish_error ELSE '' END
           WHERE id=?""",
        (str(out), 1 if render_is_demo else 0, now_iso(), draft_id))
    conn.commit()
    return result


def make_package(conn, draft_id):
    """Export package: MP4 + caption.txt + script.txt (+ zip)."""
    draft = get_draft(conn, draft_id)
    if not draft:
        raise ValueError("Draft nahi mila.")
    pkg_dir = DATA_DIR / "exports" / f"draft-{draft_id}"
    pkg_dir.mkdir(parents=True, exist_ok=True)
    caption = draft.get("caption") or core.make_caption(
        draft["topic"], draft.get("channel_name", ""), draft["script"])
    (pkg_dir / "caption.txt").write_text(caption, encoding="utf-8")
    (pkg_dir / "script.txt").write_text(draft["script"], encoding="utf-8")
    files = ["caption.txt", "script.txt"]
    if draft.get("video_path") and Path(draft["video_path"]).exists():
        shutil.copyfile(draft["video_path"], pkg_dir / "video.mp4")
        files.insert(0, "video.mp4")
    zip_path = DATA_DIR / "exports" / f"draft-{draft_id}-package.zip"
    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as zf:
        for name in files:
            zf.write(pkg_dir / name, arcname=name)
    return {"dir": str(pkg_dir), "zip": str(zip_path), "files": files}


def tick_scheduler(conn):
    """Due scheduled drafts ko Ready to Publish karo (fake publish nahi).

    Jo Instagram par pehle se scheduled/published hai use nahi chhedte.
    Baaki due drafts 'overdue' mark hote hain — auto-publish overdue ko
    khud nahi bhejta, user ko Publish now dabana hoga (safer choice).
    """
    moved = []
    rows = conn.execute(
        """SELECT id, is_demo, render_is_demo FROM drafts
           WHERE status='scheduled' AND scheduled_at<=?
             AND publish_state NOT IN ('scheduled_on_instagram','published')""",
        (now_iso(),)).fetchall()
    for row in rows:
        overdue = 0 if (row["is_demo"] or row["render_is_demo"]) else 1
        conn.execute(
            """UPDATE drafts SET status='ready', updated_at=?,
                 publish_state=CASE WHEN ? AND publish_state IN
                   ('','not_connected') THEN 'overdue' ELSE publish_state END
               WHERE id=?""",
            (now_iso(), overdue, row["id"]))
        moved.append(row["id"])
    if moved:
        conn.commit()
        for draft_id in moved:
            make_package(conn, draft_id)
    return moved


def night_run(conn, render=True):
    """Poora pipeline: scan -> outperformer -> breakdown -> script -> render
    -> approval queue. Log likhta hai, return karta hai."""
    log = []
    started = now_iso()
    log.append(f"[{started}] Night Run shuru — sote hue kaam wala mode.")
    reels = [dict(r) for r in conn.execute("SELECT * FROM reels").fetchall()]
    log.append(f"Scan: {len(reels)} reels database mein mili "
               f"({sum(1 for r in reels if r['is_demo'])} DEMO).")
    outperformers = [r for r in reels
                     if core.is_outperformer(r["views"], r["creator_avg_views"])]
    outperformers.sort(key=lambda r: core.ratio(r["views"], r["creator_avg_views"]),
                       reverse=True)
    log.append(f"Outperformers (>=3x): {len(outperformers)} mile.")
    for r in outperformers[:5]:
        log.append(f"  - {r['title'][:60]} "
                   f"({core.ratio(r['views'], r['creator_avg_views'])}x)")
    if not outperformers:
        log.append("Koi outperformer nahi mila — pehle reels add karo. Run khatam.")
        _save_run(conn, started, log)
        return {"log": "\n".join(log), "draft_id": None}
    # sabse best outperformer jiske liye abhi draft nahi bana, warna sabse best
    used = {row["reel_id"] for row in conn.execute(
        "SELECT reel_id FROM drafts WHERE reel_id IS NOT NULL").fetchall()}
    pick = next((r for r in outperformers if r["id"] not in used), outperformers[0])
    bd = ensure_breakdown(conn, pick)
    log.append(f"Breakdown taiyaar: reel #{pick['id']} — hook: {bd['hook'][:70]}")
    topic = pick["title"].replace("DEMO:", "").strip()
    draft = create_draft(conn, pick["channel_id"], topic, reel_id=pick["id"],
                         is_demo=pick["is_demo"])
    log.append(f"Script draft bana: draft #{draft['id']} "
               f"({len(draft['script'].split())} shabd, template-based).")
    if render:
        result = render_draft(conn, draft["id"], demo=True)
        log.append(f"Demo render taiyaar: {result['path']} "
                   f"({result['duration']}s, {result['width']}x{result['height']}, "
                   f"audio: {result['audio_mode']}).")
    log.append("Draft approval queue mein hai — subah bas Approve dabana hai.")
    log.append("Note: Night Run sirf draft banata hai, publish nahi karta. "
               "Approve + schedule ke baad auto-publish (toggle ON + Instagram "
               "connected ho to) Instagram par schedule kar dega; DEMO render "
               "kabhi publish nahi hota.")
    _save_run(conn, started, log)
    return {"log": "\n".join(log), "draft_id": draft["id"]}


def _save_run(conn, started, log):
    conn.execute("INSERT INTO runs (started_at, log) VALUES (?,?)",
                 (started, "\n".join(log)))
    conn.commit()
    log_dir = DATA_DIR / "logs"
    log_dir.mkdir(parents=True, exist_ok=True)
    stamp = started.replace(":", "-")
    (log_dir / f"night-run-{stamp}.log").write_text("\n".join(log), encoding="utf-8")
