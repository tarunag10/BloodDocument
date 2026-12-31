#!/usr/bin/env python3
"""HTTP API smoke checks for the BloodDocument server.

Usage: python3 scripts/api_smoke.py [path/to/blooddocument]
Starts `blooddocument serve --port <free> --data ""` (in-memory seeded corpus),
exercises the documented endpoints and stops the server.
"""
import json
import pathlib
import socket
import subprocess
import sys
import time
import urllib.error
import urllib.request

ROOT = pathlib.Path(__file__).resolve().parents[1]
BINARY = pathlib.Path(sys.argv[1] if len(sys.argv) > 1 else ROOT / "blooddocument").resolve()


def free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def request(url: str, method: str = "GET", body: dict | None = None):
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(url, data=data, method=method,
                                 headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=10) as r:
            return r.status, json.loads(r.read().decode() or "null")
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read().decode() or "null")


def main() -> int:
    port = free_port()
    base = f"http://127.0.0.1:{port}"
    proc = subprocess.Popen([str(BINARY), "serve", "--port", str(port), "--data", ""],
                            cwd=ROOT, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        for _ in range(100):
            try:
                status, health = request(base + "/api/health")
                if status == 200:
                    break
            except Exception:
                time.sleep(0.1)
        else:
            raise SystemExit("server did not become healthy")
        assert health["ok"] is True and health["docs"] == 6, health

        status, stats = request(base + "/api/stats")
        assert status == 200 and stats["docs"] == 6 and stats["terms"] > 0, stats

        status, created = request(base + "/api/index", "POST",
                                  {"title": "Curl Note",
                                   "text": "a quick curl test of the inverted index and phrase search"})
        assert status == 201 and created["doc_id"] >= 6, (status, created)
        doc_id = created["doc_id"]

        status, found = request(base + f"/api/search?q=curl%20test&k=2")
        assert status == 200 and found["hits"], found
        assert found["hits"][0]["doc_id"] == doc_id, found["hits"][0]

        status, doc = request(base + f"/api/documents/{doc_id}")
        assert status == 200 and doc["title"] == "Curl Note", doc

        status, missing = request(base + "/api/documents/999")
        assert status == 404 and missing["code"] == "not_found", (status, missing)

        status, bad = request(base + "/api/documents/abc")
        assert status == 400 and bad["code"] == "invalid_id", (status, bad)

        status, deleted = request(base + f"/api/documents/{doc_id}", "DELETE")
        assert status == 204, (status, deleted)
        status, gone = request(base + f"/api/documents/{doc_id}")
        assert status == 404, (status, gone)

        # UI shell is served at /
        with urllib.request.urlopen(base + "/", timeout=10) as r:
            html = r.read().decode()
        assert "<html" in html.lower() and "blooddocument" in html.lower()
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=10)
        except subprocess.TimeoutExpired:
            proc.kill()
    print("HTTP API smoke checks passed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
