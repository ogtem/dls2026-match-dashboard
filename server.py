import http.server
import socketserver
import json
import os
import secrets
import shutil
import subprocess
import sys
import datetime

ROOT = os.path.dirname(os.path.abspath(__file__))
RAW_JSON = os.path.join(ROOT, "dls_matches_raw.json")
DASH_DATA = os.path.join(ROOT, "dash_data")
DASHBOARD_HTML = os.path.join(ROOT, "dashboard.html")
TOKEN_FILE = os.path.join(ROOT, ".sync_token")
PORT = 8787
MAX_BODY_BYTES = 10 * 1024 * 1024  # 10 MB


def get_or_create_token():
    if os.path.exists(TOKEN_FILE):
        with open(TOKEN_FILE, encoding="utf-8") as f:
            tok = f.read().strip()
        if tok:
            return tok
    tok = secrets.token_hex(32)
    with open(TOKEN_FILE, "w", encoding="utf-8") as f:
        f.write(tok)
    return tok


SYNC_TOKEN = get_or_create_token()


def regenerate():
    """Rebuild dash_data/*.json and dls_matches.db from dls_matches_raw.json."""
    subprocess.run([sys.executable, "-I", os.path.join(ROOT, "make_dashboard_data.py")],
                    cwd=ROOT, check=True)
    subprocess.run([sys.executable, "-I", os.path.join(ROOT, "build_db.py")],
                    cwd=ROOT, check=True)


class Handler(http.server.BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def _send(self, status, content_type, body_bytes):
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body_bytes)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("Connection", "close")
        self.end_headers()
        self.wfile.write(body_bytes)
        self.close_connection = True

    def do_GET(self):
        path = self.path.split("?", 1)[0]
        try:
            if path == "/" or path == "/dashboard.html":
                with open(DASHBOARD_HTML, encoding="utf-8") as f:
                    html = f.read()
                html = html.replace("__SYNC_TOKEN__", SYNC_TOKEN)
                self._send(200, "text/html; charset=utf-8", html.encode("utf-8"))
            elif path == "/data/matches.json":
                with open(os.path.join(DASH_DATA, "matches.json"), "rb") as f:
                    self._send(200, "application/json", f.read())
            elif path == "/data/goals.json":
                with open(os.path.join(DASH_DATA, "goals.json"), "rb") as f:
                    self._send(200, "application/json", f.read())
            elif path == "/data/cards.json":
                with open(os.path.join(DASH_DATA, "cards.json"), "rb") as f:
                    self._send(200, "application/json", f.read())
            elif path == "/data/players.json":
                with open(os.path.join(DASH_DATA, "players.json"), "rb") as f:
                    self._send(200, "application/json", f.read())
            else:
                self._send(404, "text/plain", b"not found")
        except FileNotFoundError:
            self._send(404, "text/plain", b"not found")
        except Exception as e:
            self._send(500, "text/plain", str(e).encode("utf-8"))

    def do_POST(self):
        if self.path != "/api/sync":
            self._send(404, "text/plain", b"not found")
            return

        if not secrets.compare_digest(self.headers.get("X-Sync-Token", ""), SYNC_TOKEN):
            self._send(403, "text/plain", b"forbidden")
            return

        content_type = self.headers.get("Content-Type", "")
        if not content_type.split(";")[0].strip() == "application/json":
            self._send(415, "text/plain", b"Content-Type must be application/json")
            return

        try:
            length = int(self.headers.get("Content-Length", 0))
        except ValueError:
            length = 0
        if length > MAX_BODY_BYTES:
            self._send(413, "text/plain", b"payload too large")
            return

        try:
            body = self.rfile.read(length)
            new_records = json.loads(body)
            if not isinstance(new_records, list):
                raise ValueError("expected a JSON array of raw match records")

            with open(RAW_JSON, encoding="utf-8") as f:
                existing = json.load(f)
            by_mtm = {}
            for rec in existing:
                by_mtm[str(rec["MTm"])] = rec
            before = len(by_mtm)
            for rec in new_records:
                if "MTm" not in rec:
                    continue
                by_mtm[str(rec["MTm"])] = rec
            after = len(by_mtm)
            added = after - before

            merged = sorted(by_mtm.values(), key=lambda r: int(r["MTm"]))
            shutil.copyfile(RAW_JSON, RAW_JSON + ".bak")
            with open(RAW_JSON, "w", encoding="utf-8") as f:
                json.dump(merged, f, ensure_ascii=False)

            regenerate()

            result = {
                "ok": True,
                "addedRawRecords": added,
                "totalRawRecords": after,
                "syncedAt": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            }
            self._send(200, "application/json", json.dumps(result).encode("utf-8"))
            print(f"[sync] +{added} new raw records, total {after}", flush=True)
        except Exception as e:
            err = {"ok": False, "error": str(e)}
            self._send(500, "application/json", json.dumps(err).encode("utf-8"))
            print(f"[sync] ERROR: {e}", flush=True)

    def log_message(self, format, *args):
        pass


class ThreadingServer(socketserver.ThreadingMixIn, http.server.HTTPServer):
    daemon_threads = True
    allow_reuse_address = True


if __name__ == "__main__":
    with ThreadingServer(("127.0.0.1", PORT), Handler) as httpd:
        print(f"DLS Dashboard: http://127.0.0.1:{PORT}/", flush=True)
        httpd.serve_forever()
