"""Serve only the generated static demo on loopback."""

from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

site = Path(__file__).resolve().parents[1] / "build/demo"
if not (site / "jupyter-lite.json").is_file():
    raise SystemExit("Run integration/build_site.py first.")


class Server(ThreadingHTTPServer):
    # Lab loads many extension chunks at once.
    request_queue_size = 128


with Server(
    ("127.0.0.1", 8860), partial(SimpleHTTPRequestHandler, directory=site)
) as server:
    print("http://127.0.0.1:8860/lab/index.html", flush=True)
    server.serve_forever()
