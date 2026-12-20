"""Instagram auto-publish engine (instagram-cli post-feed).

Safety rules (connector doc ke hisaab se):
- Sirf approved/scheduled/ready draft, asli voiceover wala render
  (DEMO/silent render hard-blocked), schedule time zaroori.
- Future schedule -> post-feed --publish-at (Asia/Kolkata offset).
- Overdue draft auto-publish NAHI hota — Ready mein rukta hai,
  dashboard par "Publish now dabao" dikhta hai. (Safer choice.)
- Publish now sirf user ke button dabane par.
- Uncertain outcome (timeout / unclear failure) par kabhi auto-retry nahi;
  state 'failed_uncertain' — pehle Instagram app mein check karo.
- Clear pre-publish failure (not connected, consent, 403, account choice)
  manual button se dobara try ho sakta hai.
- 429 (rate limit) par cooldown lag jata hai, retry nahi hota.
- FBID kabhi UI/API response mein nahi jata; sirf username dikhta hai.
- Dry-run: AUTOMATIC_PUBLISH_DRY_RUN=1 ya dry_run=True — command banta hai,
  execute nahi hota (tests ke liye).
"""
import json
import os
import subprocess
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

from . import core
from .db import DATA_DIR, auto_publish_enabled, get_setting, log_publish, now_iso, set_setting

INSTAGRAM_CLI = os.environ.get("INSTAGRAM_CLI", "/opt/hatch/bin/instagram-cli")
IST = ZoneInfo("Asia/Kolkata")
CAPTION_LIMIT = 2200

# Clear failures jinke baad manual retry safe hai (publish shuru hi nahi hua)
_CLEAR_FAILURE_MARKERS = (
    "not connected", "consent", "forbidden", "403", "unauthorized",
    "no account", "login required", "meta one required",
)

_account_cache = {"at": 0.0, "accounts": None, "error": ""}


class PublishBlocked(Exception):
    """Draft publish ke layak nahi hai (DEMO, no video, galat status...)."""


# --------------------------------------------------------------- accounts
def _fetch_accounts(runner=None):
    """instagram-cli accounts chalao. Internal list (fbid ke saath) return."""
    runner = runner or subprocess.run
    proc = runner([INSTAGRAM_CLI, "accounts"],
                  capture_output=True, text=True, timeout=15)
    if proc.returncode != 0:
        raise RuntimeError((proc.stderr or proc.stdout or "accounts fail")[:300])
    data = json.loads(proc.stdout or "{}")
    accounts = []
    for acc in data.get("accounts") or []:
        fbid = acc.get("user_fbid") or acc.get("fbid") or acc.get("id")
        if not fbid:
            continue
        username = (acc.get("username") or acc.get("handle")
                    or acc.get("name") or "connected account")
        accounts.append({"user_fbid": str(fbid), "username": str(username)})
    return accounts


def list_accounts(force=False, runner=None):
    """Cached (30s) account list. Failure par khaali list + error, crash nahi."""
    now = time.time()
    if (not force and runner is None and _account_cache["accounts"] is not None
            and now - _account_cache["at"] < 30):
        return _account_cache["accounts"], _account_cache["error"]
    try:
        accounts, error = _fetch_accounts(runner), ""
    except Exception as exc:  # noqa: BLE001 — status kabhi crash na kare
        accounts, error = [], str(exc)[:300]
    if runner is None:
        _account_cache.update(at=now, accounts=accounts, error=error)
    return accounts, error


def account_status(conn, force=False):
    """Public status — FBID kabhi bahar nahi jata."""
    accounts, error = list_accounts(force=force)
    return {
        "connected": bool(accounts),
        "usernames": [a["username"] for a in accounts],
        "selected_username": get_setting(conn, "instagram_username", ""),
        "auto_publish": auto_publish_enabled(conn),
        "dry_run": dry_run_enabled(),
        "error": error,
    }


def _resolve_account(conn, accounts):
    """Ek account -> wahi. Zyada -> user ki chuni hui username, warna None
    (kabhi khud se guess nahi karte ki kis account par publish karein)."""
    if not accounts:
        return None
    if len(accounts) == 1:
        return accounts[0]
    selected = get_setting(conn, "instagram_username", "")
    for acc in accounts:
        if acc["username"] == selected:
            return acc
    return None


def dry_run_enabled():
    return os.environ.get("AUTOMATIC_PUBLISH_DRY_RUN", "") == "1"


# ---------------------------------------------------------------- helpers
def truncate_caption(caption, limit=CAPTION_LIMIT):
    caption = (caption or "").strip()
    if len(caption) <= limit:
        return caption
    cut = caption[:limit]
    if " " in cut:
        cut = cut.rsplit(" ", 1)[0]
    return cut.rstrip()


def parse_schedule(value):
    """Dashboard ka datetime-local (naive, IST) ya offset wala time -> aware dt."""
    if not value:
        return None
    text = str(value).strip().replace(" ", "T")
    try:
        dt = datetime.fromisoformat(text)
    except ValueError:
        return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=IST)
    return dt.astimezone(IST)


def rfc3339_ist(dt):
    return dt.astimezone(IST).strftime("%Y-%m-%dT%H:%M:%S+05:30")


def build_command(account_id, video_path, cover_path, caption, publish_at=None):
    cmd = [INSTAGRAM_CLI, "post-feed",
           "--account-id", str(account_id),
           "--file", str(video_path),
           "--cover", str(cover_path),
           "--caption", caption]
    if publish_at is not None:
        cmd += ["--publish-at", rfc3339_ist(publish_at)]
    return cmd


def make_cover(video_path, draft_id, runner=None):
    """Video ke frame se cover JPG (data/covers/)."""
    runner = runner or subprocess.run
    cover = DATA_DIR / "covers" / f"draft-{draft_id}.jpg"
    cover.parent.mkdir(parents=True, exist_ok=True)
    for seek in ("1", "0"):
        proc = runner(["ffmpeg", "-y", "-v", "error", "-ss", seek,
                       "-i", str(video_path), "-frames:v", "1",
                       "-q:v", "3", str(cover)],
                      capture_output=True, text=True, timeout=60)
        if proc.returncode == 0 and cover.exists() and cover.stat().st_size > 0:
            return cover
    raise RuntimeError("Cover image nahi ban payi (ffmpeg fail).")


def _find_media_id(obj):
    if isinstance(obj, dict):
        for key in ("media_id", "post_id", "id"):
            if obj.get(key):
                return str(obj[key])
        for value in obj.values():
            found = _find_media_id(value)
            if found:
                return found
    elif isinstance(obj, list):
        for item in obj:
            found = _find_media_id(item)
            if found:
                return found
    return ""


def _set_state(conn, draft_id, state, error="", media_id=None, cover=None):
    fields = "publish_state=?, publish_error=?, publish_updated_at=?, updated_at=?"
    values = [state, error, now_iso(), now_iso()]
    if media_id is not None:
        fields += ", instagram_media_id=?"
        values.append(media_id)
    if cover is not None:
        fields += ", cover_path=?"
        values.append(str(cover))
    values.append(draft_id)
    conn.execute(f"UPDATE drafts SET {fields} WHERE id=?", values)
    conn.commit()


def _result(draft_id, state, message, **extra):
    return {"draft_id": draft_id, "publish_state": state,
            "message": message, **extra}


def check_eligible(draft):
    """Publish layak hai ya nahi — nahi to PublishBlocked with Hinglish wajah."""
    if draft.get("is_demo") or draft.get("render_is_demo", 1):
        raise PublishBlocked(
            "DEMO/silent render Instagram par publish nahi hoga. "
            "Pehle asli voiceover upload karke dobara render karo.")
    if draft.get("status") not in ("approved", "scheduled", "ready"):
        raise PublishBlocked(
            "Draft pehle Approve karo, phir schedule karo — tabhi publish hoga.")
    if not draft.get("video_path") or not Path(draft["video_path"]).exists():
        raise PublishBlocked("Video render nahi hai — pehle Render karo.")
    if not draft.get("scheduled_at"):
        raise PublishBlocked("Schedule time set nahi hai — pehle schedule karo.")


# ---------------------------------------------------------------- publish
def publish_draft(conn, draft_id, mode="auto", dry_run=None, runner=None,
                  account_override=None, now=None):
    """Ek draft ko Instagram par schedule/publish karo.

    mode: 'auto' (schedule action / sync se — future time par schedule,
          overdue par ruk jao) ya 'now' (user ne Publish now dabaya).
    Return: dict with publish_state + Hinglish message. PublishBlocked
    sirf eligibility par uthta hai; baaki failures state mein record hote hain.
    """
    from .pipeline import get_draft  # circular import se bacho
    draft = get_draft(conn, draft_id)
    if not draft:
        raise PublishBlocked("Draft nahi mila.")
    if draft.get("publish_state") in ("scheduled_on_instagram", "published"):
        return _result(draft_id, draft["publish_state"],
                       "Yeh pehle se Instagram par "
                       + ("scheduled hai." if draft["publish_state"]
                          == "scheduled_on_instagram" else "publish ho chuka hai.")
                       + " Dobara nahi bheja gaya.")
    if draft.get("publish_state") == "failed_uncertain" and mode == "auto":
        return _result(draft_id, "failed_uncertain",
                       "Pichla publish uncertain tha — auto-retry band hai. "
                       "Pehle Instagram app mein check karo.")
    check_eligible(draft)

    now = now or datetime.now(IST)
    when = parse_schedule(draft["scheduled_at"])
    if when is None:
        raise PublishBlocked("Schedule time samajh nahi aaya — dobara schedule karo.")
    publish_at = None
    if mode == "auto":
        if when <= now:
            _set_state(conn, draft_id, "overdue",
                       "Schedule time nikal gaya — auto-publish nahi kiya. "
                       "Dashboard se Publish now dabao.")
            log_publish(conn, draft_id, "overdue",
                        f"scheduled_at={draft['scheduled_at']} nikal gaya; "
                        "auto-publish roka gaya (safer choice).")
            return _result(draft_id, "overdue",
                           "Time nikal gaya hai — auto-publish nahi kiya. "
                           "Publish now dabao to abhi jayega.")
        publish_at = when

    # Rate-limit cooldown
    cooldown = get_setting(conn, "publish_cooldown_until", "")
    if cooldown and cooldown > now_iso():
        _set_state(conn, draft_id, "failed",
                   "Instagram rate limit (429) — kuch der ruk kar manual try karo.")
        return _result(draft_id, "failed",
                       "Instagram rate limit laga hai — thodi der baad try karo.")

    # Account resolve
    if account_override is not None:
        account = account_override
        accounts = [account] if account else []
    else:
        accounts, _err = list_accounts(force=True, runner=runner)
        account = _resolve_account(conn, accounts)
    if not accounts:
        _set_state(conn, draft_id, "not_connected",
                   "Instagram account connect nahi hai.")
        log_publish(conn, draft_id, "not_connected",
                    "Publish try hua lekin account connect nahi hai.")
        return _result(draft_id, "not_connected",
                       "Instagram connect nahi hai — connect karte hi "
                       "scheduled drafts Instagram par schedule ho jayenge.")
    if account is None:
        msg = ("Ek se zyada Instagram account connected hain — dashboard mein "
               "chuno kis par publish karna hai.")
        _set_state(conn, draft_id, "failed", msg)
        log_publish(conn, draft_id, "failed", msg)
        return _result(draft_id, "failed", msg)

    caption = truncate_caption(
        draft.get("caption") or core.make_caption(
            draft["topic"], draft.get("channel_name", ""), draft["script"]))
    cover = make_cover(draft["video_path"], draft_id, runner=runner)
    cmd = build_command(account["user_fbid"], draft["video_path"],
                        cover, caption, publish_at)

    if dry_run is None:
        dry_run = dry_run_enabled()
    if dry_run:
        log_publish(conn, draft_id, "dry_run",
                    "Dry-run: command bana, execute nahi hua. "
                    f"publish_at={rfc3339_ist(publish_at) if publish_at else 'now'}")
        return _result(draft_id, draft.get("publish_state") or "",
                       "Dry-run: command taiyaar hai, kuch publish nahi hua.",
                       dry_run=True,
                       command=[c if c != str(account["user_fbid"]) else "<account>"
                                for c in cmd])

    runner = runner or subprocess.run
    log_publish(conn, draft_id, "attempt",
                f"@{account['username']} par "
                + (f"schedule {rfc3339_ist(publish_at)}" if publish_at
                   else "publish now") + " try ho raha hai.")
    try:
        proc = runner(cmd, capture_output=True, text=True, timeout=600)
    except subprocess.TimeoutExpired:
        msg = ("Publish ka jawab time par nahi aaya — ho sakta hai reel "
               "chali gayi ho. Instagram app mein check karo; auto-retry band hai.")
        _set_state(conn, draft_id, "failed_uncertain", msg, cover=cover)
        log_publish(conn, draft_id, "failed_uncertain", msg)
        return _result(draft_id, "failed_uncertain", msg)

    output = (proc.stdout or "") + (proc.stderr or "")
    if proc.returncode == 0:
        media_id = ""
        try:
            media_id = _find_media_id(json.loads(proc.stdout or "{}"))
        except (ValueError, TypeError):
            pass
        state = "scheduled_on_instagram" if publish_at else "published"
        _set_state(conn, draft_id, state, "", media_id=media_id, cover=cover)
        if not publish_at:
            conn.execute("UPDATE drafts SET status='ready' WHERE id=?", (draft_id,))
            conn.commit()
        msg = (f"Instagram par schedule ho gaya: {rfc3339_ist(publish_at)} "
               f"(@{account['username']})." if publish_at
               else f"Instagram par publish ho gaya (@{account['username']}).")
        log_publish(conn, draft_id, state, msg)
        return _result(draft_id, state, msg)

    # Failure — clear (publish shuru nahi hua) ya uncertain?
    low = output.lower()
    if "429" in output or "too many requests" in low or "rate limit" in low:
        until = (datetime.now(timezone.utc) + timedelta(hours=1)).astimezone()
        set_setting(conn, "publish_cooldown_until",
                    until.isoformat(timespec="seconds"))
        msg = "Instagram rate limit (429) — 1 ghante ka cooldown, retry nahi hoga."
        _set_state(conn, draft_id, "failed", msg, cover=cover)
        log_publish(conn, draft_id, "failed", msg + " " + output[:300])
        return _result(draft_id, "failed", msg)
    if any(marker in low for marker in _CLEAR_FAILURE_MARKERS):
        state = "not_connected" if "not connected" in low else "failed"
        msg = ("Instagram ne publish shuru hi nahi kiya: "
               + output.strip()[:300]
               + " — theek karke manual button se dobara try kar sakte ho.")
        _set_state(conn, draft_id, state, msg, cover=cover)
        log_publish(conn, draft_id, state, msg)
        return _result(draft_id, state, msg)
    msg = ("Publish fail hua aur pakka nahi ki reel gayi ya nahi: "
           + output.strip()[:300]
           + " — pehle Instagram app mein check karo, phir hi dobara try karo.")
    _set_state(conn, draft_id, "failed_uncertain", msg, cover=cover)
    log_publish(conn, draft_id, "failed_uncertain", msg)
    return _result(draft_id, "failed_uncertain", msg)


def auto_publish_scheduled(conn, runner=None):
    """Toggle ON + account connected ho to future-scheduled drafts ko
    Instagram par schedule karo. Overdue ko haath nahi lagate."""
    if not auto_publish_enabled(conn):
        return {"attempted": 0, "results": [],
                "message": "Auto-publish band hai (toggle off)."}
    accounts, _err = list_accounts(force=True, runner=runner)
    if not accounts:
        return {"attempted": 0, "results": [],
                "message": "Instagram connect nahi hai — connect karte hi "
                           "yeh chalega."}
    rows = conn.execute(
        "SELECT id FROM drafts WHERE status IN ('approved','scheduled','ready') "
        "AND scheduled_at != '' AND is_demo=0 AND render_is_demo=0 "
        "AND publish_state NOT IN ('scheduled_on_instagram','published',"
        "'failed_uncertain')").fetchall()
    results = []
    for row in rows:
        try:
            results.append(publish_draft(conn, row["id"], mode="auto",
                                         runner=runner))
        except PublishBlocked as exc:
            results.append(_result(row["id"], "blocked", str(exc)))
    return {"attempted": len(results), "results": results,
            "message": f"{len(results)} draft(s) check hue."}
