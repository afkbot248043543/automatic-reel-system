"""HTTP server (stdlib) + JSON API."""
import csv
import io
import json
import mimetypes
import re
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, unquote, urlparse

from . import core, pipeline, publish
from .db import (DATA_DIR, PROJECT_ROOT, connect, get_breakdown, init_db,
                 now_iso, save_breakdown, set_setting)
from .seed import seed_if_empty

STATIC_DIR = PROJECT_ROOT / "static"


def _reel_dict(conn, row):
    d = dict(row)
    d["ratio"] = core.ratio(d["views"], d["creator_avg_views"])
    d["is_outperformer"] = core.is_outperformer(d["views"], d["creator_avg_views"])
    d["breakdown"] = get_breakdown(conn, d["id"])
    return d


def state_payload(conn):
    pipeline.tick_scheduler(conn)
    channels = [dict(r) for r in conn.execute("SELECT * FROM channels ORDER BY id")]
    reels = [_reel_dict(conn, r) for r in conn.execute(
        """SELECT r.*, c.name AS channel_name FROM reels r
           LEFT JOIN channels c ON c.id=r.channel_id""")]
    reels.sort(key=lambda r: r["ratio"], reverse=True)
    drafts = []
    for r in conn.execute(
            """SELECT d.*, c.name AS channel_name FROM drafts d
               LEFT JOIN channels c ON c.id=d.channel_id ORDER BY d.id DESC"""):
        d = dict(r)
        d["video_url"] = (f"/media/renders/{Path(d['video_path']).name}"
                          if d.get("video_path") else "")
        d["has_audio"] = bool(d.get("audio_path"))
        d.pop("instagram_media_id", None)  # raw ID UI mein kabhi nahi
        drafts.append(d)
    ig = publish.account_status(conn)
    publish_log = [dict(r) for r in conn.execute(
        "SELECT draft_id, event, detail, created_at FROM publish_log "
        "ORDER BY id DESC LIMIT 20")]
    last_run = conn.execute(
        "SELECT * FROM runs ORDER BY id DESC LIMIT 1").fetchone()
    stats = {
        "reels_scanned": len(reels),
        "outperformers": sum(1 for r in reels if r["is_outperformer"]),
        "drafts_waiting": sum(1 for d in drafts if d["status"] == "draft"),
        "scheduled": sum(1 for d in drafts if d["status"] == "scheduled"),
        "ready": sum(1 for d in drafts if d["status"] == "ready"),
        "hook_rules": core.hook_rule_count(),
    }
    return {"stats": stats, "channels": channels, "reels": reels,
            "drafts": drafts, "last_run": dict(last_run) if last_run else None,
            "instagram": ig,
            "instagram_connected": ig["connected"],
            "publish_log": publish_log}


class Handler(BaseHTTPRequestHandler):
    server_version = "AUTOMATIC/1.0"

    def log_message(self, fmt, *args):
        pass

    # ------------------------------------------------------------ helpers
    def _send(self, code, body, content_type="application/json"):
        if isinstance(body, (dict, list)):
            body = json.dumps(body, ensure_ascii=False).encode("utf-8")
        elif isinstance(body, str):
            body = body.encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _json_body(self):
        length = int(self.headers.get("Content-Length") or 0)
        raw = self.rfile.read(length) if length else b"{}"
        return json.loads(raw.decode("utf-8") or "{}")

    def _conn(self):
        return connect()

    # --------------------------------------------------------------- GET
    def do_GET(self):
        parsed = urlparse(self.path)
        path = unquote(parsed.path)
        try:
            if path in ("/", "/index.html"):
                return self._send(200, (STATIC_DIR / "index.html").read_bytes(),
                                  "text/html; charset=utf-8")
            if path.startswith("/static/"):
                f = STATIC_DIR / path[len("/static/"):]
                if f.is_file() and STATIC_DIR in f.resolve().parents:
                    ctype = mimetypes.guess_type(str(f))[0] or "text/plain"
                    return self._send(200, f.read_bytes(), ctype + "; charset=utf-8")
                return self._send(404, {"error": "file nahi mili"})
            if path.startswith("/media/"):
                f = (DATA_DIR / path[len("/media/"):]).resolve()
                if f.is_file() and DATA_DIR.resolve() in f.parents:
                    ctype = mimetypes.guess_type(str(f))[0] or "application/octet-stream"
                    return self._send(200, f.read_bytes(), ctype)
                return self._send(404, {"error": "media nahi mila"})
            if path == "/api/state":
                conn = self._conn()
                return self._send(200, state_payload(conn))
            if path == "/api/viral-method":
                text = core.VIRAL_METHOD_PATH.read_text(encoding="utf-8")
                return self._send(200, {"content": text,
                                        "rule_count": core.hook_rule_count(text)})
            m = re.match(r"^/api/drafts/(\d+)/script\.txt$", path)
            if m:
                conn = self._conn()
                draft = pipeline.get_draft(conn, int(m.group(1)))
                if not draft:
                    return self._send(404, {"error": "draft nahi mila"})
                body = draft["script"].encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "text/plain; charset=utf-8")
                self.send_header("Content-Disposition",
                                 f'attachment; filename="script-draft-{draft["id"]}.txt"')
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                return self.wfile.write(body)
            m = re.match(r"^/api/drafts/(\d+)/package\.zip$", path)
            if m:
                conn = self._conn()
                pkg = pipeline.make_package(conn, int(m.group(1)))
                body = Path(pkg["zip"]).read_bytes()
                self.send_response(200)
                self.send_header("Content-Type", "application/zip")
                self.send_header("Content-Disposition",
                                 f'attachment; filename="{Path(pkg["zip"]).name}"')
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                return self.wfile.write(body)
            return self._send(404, {"error": "route nahi mila: " + path})
        except Exception as exc:  # noqa: BLE001
            return self._send(500, {"error": str(exc)})

    # -------------------------------------------------------------- POST
    def do_POST(self):
        parsed = urlparse(self.path)
        path = unquote(parsed.path)
        query = parse_qs(parsed.query)
        conn = self._conn()
        try:
            # audio upload raw body
            m = re.match(r"^/api/drafts/(\d+)/audio$", path)
            if m:
                draft_id = int(m.group(1))
                filename = Path(query.get("filename", ["voice.mp3"])[0]).name
                ext = Path(filename).suffix.lower()
                if ext not in (".mp3", ".wav", ".m4a", ".ogg"):
                    return self._send(400, {"error": "Sirf mp3/wav/m4a/ogg chalega."})
                length = int(self.headers.get("Content-Length") or 0)
                data = self.rfile.read(length)
                if not data:
                    return self._send(400, {"error": "Audio file khaali hai."})
                dest = DATA_DIR / "uploads" / f"draft-{draft_id}-voice{ext}"
                dest.parent.mkdir(parents=True, exist_ok=True)
                dest.write_bytes(data)
                conn.execute("UPDATE drafts SET audio_path=?, updated_at=? WHERE id=?",
                             (str(dest), now_iso(), draft_id))
                conn.commit()
                return self._send(200, {"ok": True, "audio_path": str(dest)})

            body = self._json_body()

            if path == "/api/reels":
                cur = conn.execute(
                    """INSERT INTO reels (channel_id, url, creator, title, views,
                         creator_avg_views, likes, comments, transcript, is_demo,
                         created_at) VALUES (?,?,?,?,?,?,?,?,?,0,?)""",
                    (body.get("channel_id"), body.get("url", ""), body.get("creator", ""),
                     body.get("title", ""), int(body.get("views") or 0),
                     int(body.get("creator_avg_views") or 0),
                     int(body.get("likes") or 0), int(body.get("comments") or 0),
                     body.get("transcript", ""), now_iso()))
                conn.commit()
                return self._send(200, {"ok": True, "id": cur.lastrowid})

            if path == "/api/reels/import-csv":
                reader = csv.DictReader(io.StringIO(body.get("csv", "")))
                added = 0
                for row in reader:
                    def num(key):
                        try:
                            return int(float(str(row.get(key, "")).replace(",", "") or 0))
                        except ValueError:
                            return 0
                    conn.execute(
                        """INSERT INTO reels (channel_id, url, creator, title, views,
                             creator_avg_views, likes, comments, transcript,
                             is_demo, created_at) VALUES (?,?,?,?,?,?,?,?,?,0,?)""",
                        (body.get("channel_id"), row.get("url", ""), row.get("creator", ""),
                         row.get("title", ""), num("views"), num("creator_avg_views"),
                         num("likes"), num("comments"), row.get("transcript", ""),
                         now_iso()))
                    added += 1
                conn.commit()
                return self._send(200, {"ok": True, "added": added})

            if path == "/api/reels/metadata":
                meta = pipeline.fetch_url_metadata(body.get("url", ""))
                return self._send(200, meta)

            m = re.match(r"^/api/reels/(\d+)/breakdown$", path)
            if m:
                reel_id = int(m.group(1))
                if body.get("hook") is not None:  # editable save
                    bd = save_breakdown(conn, reel_id, {
                        "hook": body.get("hook", ""),
                        "beats": body.get("beats", []),
                        "scenes": body.get("scenes", []),
                        "cta": body.get("cta", "")})
                else:
                    reel = conn.execute("SELECT * FROM reels WHERE id=?",
                                        (reel_id,)).fetchone()
                    if not reel:
                        return self._send(404, {"error": "reel nahi mili"})
                    bd = save_breakdown(conn, reel_id, core.make_breakdown(
                        reel["transcript"], reel["title"]))
                return self._send(200, bd)

            if path == "/api/viral-method":
                core.VIRAL_METHOD_PATH.write_text(body.get("content", ""),
                                                  encoding="utf-8")
                return self._send(200, {"ok": True,
                                        "rule_count": core.hook_rule_count()})

            m = re.match(r"^/api/channels/(\d+)/brain$", path)
            if m:
                conn.execute("UPDATE channels SET brain=? WHERE id=?",
                             (body.get("brain", ""), int(m.group(1))))
                conn.commit()
                return self._send(200, {"ok": True})

            if path == "/api/scripts/generate":
                draft = pipeline.create_draft(
                    conn, body.get("channel_id"), body.get("topic", ""),
                    reel_id=body.get("reel_id"))
                return self._send(200, {"ok": True, "draft": draft,
                                        "note": "Template-based script hai "
                                                "(LLM API key nahi hai). Edit kar sakte ho."})

            m = re.match(r"^/api/drafts/(\d+)/(update|approve|reject|schedule|"
                         r"render|trial|package|publish)$", path)
            if m:
                draft_id, action = int(m.group(1)), m.group(2)
                draft = pipeline.get_draft(conn, draft_id)
                if not draft:
                    return self._send(404, {"error": "draft nahi mila"})
                if action == "update":
                    conn.execute(
                        """UPDATE drafts SET script=?, title=?, topic=?,
                             caption=?, updated_at=? WHERE id=?""",
                        (body.get("script", draft["script"]),
                         body.get("title", draft["title"]),
                         body.get("topic", draft["topic"]),
                         core.make_caption(body.get("topic", draft["topic"]),
                                           draft.get("channel_name", ""),
                                           body.get("script", draft["script"])),
                         now_iso(), draft_id))
                    conn.commit()
                    return self._send(200, {"ok": True})
                if action == "approve":
                    conn.execute("UPDATE drafts SET status='approved', updated_at=? "
                                 "WHERE id=?", (now_iso(), draft_id))
                    conn.commit()
                    return self._send(200, {"ok": True, "status": "approved"})
                if action == "reject":
                    conn.execute("UPDATE drafts SET status='rejected', updated_at=? "
                                 "WHERE id=?", (now_iso(), draft_id))
                    conn.commit()
                    return self._send(200, {"ok": True, "status": "rejected"})
                if action == "schedule":
                    when = body.get("scheduled_at", "")
                    if not when:
                        return self._send(400, {"error": "Date/time chuno pehle."})
                    conn.execute(
                        "UPDATE drafts SET status='scheduled', scheduled_at=?, "
                        "updated_at=? WHERE id=?", (when, now_iso(), draft_id))
                    conn.commit()
                    pipeline.tick_scheduler(conn)
                    result = {"ok": True}
                    # Auto-publish ON ho to abhi Instagram par schedule karo
                    # (future time) — overdue khud nahi jayega.
                    from .db import auto_publish_enabled
                    if auto_publish_enabled(conn):
                        try:
                            result["publish"] = publish.publish_draft(
                                conn, draft_id, mode="auto")
                        except publish.PublishBlocked as exc:
                            result["publish"] = {"publish_state": "blocked",
                                                 "message": str(exc)}
                    return self._send(200, result)
                if action == "publish":
                    mode = "now" if body.get("mode") == "now" else "auto"
                    try:
                        result = publish.publish_draft(conn, draft_id, mode=mode)
                    except publish.PublishBlocked as exc:
                        return self._send(400, {"error": str(exc)})
                    return self._send(200, {"ok": True, "publish": result})
                if action == "render":
                    result = pipeline.render_draft(conn, draft_id,
                                                   demo=bool(body.get("demo")))
                    return self._send(200, {"ok": True, "render": result})
                if action == "trial":
                    variants = core.trial_variants(
                        draft["topic"], draft.get("channel_name", ""))
                    created = []
                    for gen in variants:
                        d = pipeline.create_draft(
                            conn, draft["channel_id"], draft["topic"],
                            reel_id=draft.get("reel_id"), parent_id=draft_id,
                            is_demo=draft["is_demo"], is_trial=1,
                            script=gen["script"],
                            title=draft["title"] + " (Trial)")
                        created.append(d["id"])
                    return self._send(200, {"ok": True, "trial_draft_ids": created})
                if action == "package":
                    pkg = pipeline.make_package(conn, draft_id)
                    return self._send(200, {"ok": True, "package": pkg})

            if path == "/api/settings/auto-publish":
                enabled = bool(body.get("enabled"))
                set_setting(conn, "auto_publish", "1" if enabled else "0")
                result = {"ok": True, "auto_publish": enabled}
                if enabled:
                    result["sync"] = publish.auto_publish_scheduled(conn)
                return self._send(200, result)

            if path == "/api/instagram/select-account":
                set_setting(conn, "instagram_username",
                            str(body.get("username", "")))
                return self._send(200, {"ok": True,
                                        "instagram": publish.account_status(
                                            conn, force=True)})

            if path == "/api/instagram/sync":
                # Connect ke baad: status refresh + future-scheduled drafts
                # ko Instagram par schedule karo (toggle ON ho to)
                status = publish.account_status(conn, force=True)
                sync = publish.auto_publish_scheduled(conn)
                return self._send(200, {"ok": True, "instagram": status,
                                        "sync": sync})

            if path == "/api/night-run":
                result = pipeline.night_run(conn)
                return self._send(200, {"ok": True, **result})

            return self._send(404, {"error": "route nahi mila: " + path})
        except Exception as exc:  # noqa: BLE001
            return self._send(500, {"error": str(exc)})


def serve(port=8766):
    conn = init_db()
    seed_if_empty(conn)
    conn.close()
    server = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    print(f"AUTOMATIC system chal raha hai: http://127.0.0.1:{port}")
    print("Band karne ke liye Ctrl+C dabao.")
    server.serve_forever()
