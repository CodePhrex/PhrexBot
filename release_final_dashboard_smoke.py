"""Exercise the packaged read-only dashboard against a temporary synthetic database."""
import http.client
from http.server import HTTPServer
import json
from pathlib import Path
import sqlite3
import tempfile
import threading

from ci_sentinel_dashboard import make_handler


def smoke():
    assets = Path(__file__).resolve().parent / "sentinel_ui"
    with tempfile.TemporaryDirectory() as tmp:
        db = Path(tmp) / "fixture.sqlite3"
        connection = sqlite3.connect(db)
        try:
            connection.execute("""CREATE TABLE ci_incidents (
                repository TEXT, run_id INTEGER, attempt INTEGER,
                head_sha TEXT, conclusion TEXT, received_at TEXT)""")
            connection.commit()
        finally:
            connection.close()
        before = db.read_bytes()
        with HTTPServer(("127.0.0.1", 0), make_handler(db, 0)) as server:
            port = server.server_port
            server.RequestHandlerClass = make_handler(db, port)
            thread = threading.Thread(target=server.serve_forever, daemon=True)
            thread.start()
            try:
                def request(path, host=None):
                    client = http.client.HTTPConnection("127.0.0.1", port, timeout=5)
                    try:
                        headers = {} if host is None else {"Host": host}
                        client.request("GET", path, headers=headers)
                        response = client.getresponse()
                        return response.status, response.read(), response.getheader("Content-Type")
                    finally:
                        client.close()
                for route, name, mime in (
                    ("/", "sentinel.html", "text/html"),
                    ("/sentinel.js", "sentinel.js", "application/javascript"),
                    ("/sentinel.css", "sentinel.css", "text/css"),
                ):
                    status, data, kind = request(route)
                    if status != 200 or data != (assets / name).read_bytes() or not data or not kind.startswith(mime):
                        raise ValueError("Packaged dashboard asset check failed")
                status, data, _ = request("/api/incidents")
                expected = {"incidents": [], "truncated": False,
                            "repair_adapter": "not_verified", "read_only": True}
                if status != 200 or json.loads(data) != expected:
                    raise ValueError("Synthetic dashboard incident snapshot failed")
                if request("/", host="unexpected.invalid")[0] != 403:
                    raise ValueError("Dashboard host restriction failed")
                if request("/nonexistent")[0] != 404:
                    raise ValueError("Unexpected dashboard route served")
            finally:
                server.shutdown()
                thread.join(timeout=5)
        if db.read_bytes() != before:
            raise ValueError("Dashboard changed synthetic database")
    print("Packaged read-only dashboard smoke passed; no worker activated.")


if __name__ == "__main__":
    smoke()
