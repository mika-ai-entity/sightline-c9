"""Serve only the SightlineC9 web app, web data, and map assets.

python -m sightline.serve [--port 8891] [--download-maps]
"""
from __future__ import annotations

import argparse
import json
import mimetypes
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import unquote, urlsplit

ROOT = Path(__file__).resolve().parents[1]


def download_maps(root: Path = ROOT) -> None:
    transforms = json.loads((root / "assets/map_transforms.json").read_text())
    folder = root / "assets/maps"
    folder.mkdir(parents=True, exist_ok=True)
    for name, transform in transforms.items():
        dest = folder / f"{name}.png"
        if dest.exists():
            continue
        req = urllib.request.Request(transform["displayIcon"], headers={"User-Agent": "SightlineC9"})
        with urllib.request.urlopen(req, timeout=30) as response:
            content = response.read()
        temp = dest.with_suffix(".tmp")
        temp.write_bytes(content)
        temp.replace(dest)


def resolve_path(url: str, root: Path = ROOT) -> Path | None:
    path = unquote(urlsplit(url).path)
    if path == "/":
        path = "/site/index.html"
    if path.endswith("/"):
        path += "index.html"
    if "\\" in path or "\x00" in path:
        return None
    parts = path.lstrip("/").split("/")
    if any(p in ("", ".", "..") or p.startswith(".") for p in parts):
        return None
    allowed = (
        (len(parts) == 2 and parts[0] == "site" and Path(parts[1]).suffix in {".html", ".css", ".js"})
        or path in ("/assets/map_transforms.json", "/assets/map_callouts.json", "/derived/web/index.json")
        or (len(parts) == 3 and parts[:2] == ["assets", "maps"] and parts[2].endswith(".png"))
        or (len(parts) == 4 and parts[:3] == ["derived", "web", "teams"] and parts[3].endswith(".json"))
    )
    if not allowed:
        return None
    target = root.joinpath(*parts).resolve()
    try:
        target.relative_to(root.resolve())
    except ValueError:
        return None
    return target if target.is_file() else None


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        self._serve(False)

    def do_HEAD(self):
        self._serve(True)

    def _serve(self, head: bool):
        if urlsplit(self.path).path == "/":
            self.send_response(302)
            self.send_header("Location", "/site/")
            self.end_headers()
            return
        target = resolve_path(self.path)
        if target is None:
            self.send_error(404)
            return
        content = target.read_bytes()
        self.send_response(200)
        self.send_header("Content-Type", mimetypes.guess_type(str(target))[0] or "application/octet-stream")
        self.send_header("Content-Length", str(len(content)))
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        if not head:
            self.wfile.write(content)

    def log_message(self, format, *args):
        pass


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=8891)
    parser.add_argument("--download-maps", action="store_true", help="download missing public map images first")
    args = parser.parse_args()
    if not (ROOT / "derived/web/index.json").exists():
        parser.exit(1, "No web data found. Run python -m sightline.build first.\n")
    if args.download_maps:
        download_maps()
    server = ThreadingHTTPServer(("127.0.0.1", args.port), Handler)
    print(f"SightlineC9: http://127.0.0.1:{args.port}/site/", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
