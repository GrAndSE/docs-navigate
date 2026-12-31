"""Serve the docs on this computer and open them in the browser."""
import argparse
import mimetypes
import os
import sys
import threading
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, quote, unquote, urlsplit

from docs_navigate import views
from docs_navigate.docs import Docs

STATIC = Path(__file__).parent / "static"
DEFAULT_PORT = 8765
LOCAL_HOSTS = {"localhost", "127.0.0.1", "::1"}
HTML = "text/html; charset=utf-8"
# Windows can have another type for .css in its registry, and the browser would refuse the styles.
mimetypes.add_type("text/css", ".css")
mimetypes.add_type("text/javascript", ".js")
# The pages of the app run only its own script. A file from a docs folder runs none.
APP_POLICY = "default-src 'self'; img-src * data:; script-src 'self'"
FILE_POLICY = "default-src 'self'; img-src * data:; script-src 'none'"


def find_repos(arguments):
    """Turn the paths from the command line into {name: path of the docs folder}.

    A path is a repository with a docs folder, or a docs folder itself. The name
    is the name of the repository folder. "name=path" gives another name.
    """
    repos = {}
    for argument in arguments or ["."]:
        name, equals, rest = argument.partition("=")
        if not equals or not name or any(char in name for char in "/\\:."):
            name, rest = "", argument
        path = Path(rest).expanduser().resolve()
        if not path.is_dir():
            raise SystemExit(f"{rest}: no such folder")
        root = path / "docs" if (path / "docs").is_dir() else path
        name = name or (path.parent.name if path.name == "docs" else path.name) or "docs"
        if name in repos or name.startswith("_") or name == "search":
            raise SystemExit(f'{rest}: the name "{name}" is taken, so give another: othername={rest}')
        repos[name] = root
    return repos


def respond(docs, target):
    """Answer a request for target, the path and query of an address.

    Returns (status, headers, body), with headers as a dict and body as bytes.
    """
    parts = urlsplit(target)
    path, query = unquote(parts.path), parse_qs(parts.query)
    segments = [segment for segment in path.split("/") if segment]

    def page(html, status=200):
        return status, {"Content-Type": HTML}, html.encode("utf-8")

    def redirect(address):
        return 302, {"Location": address}, b""

    def file(location):
        kind = mimetypes.guess_type(location.name)[0] or "application/octet-stream"
        if kind.startswith("text/"):
            kind += "; charset=utf-8"
        return 200, {"Content-Type": kind, "Content-Security-Policy": FILE_POLICY}, location.read_bytes()

    if any(segment.startswith(".") or "\\" in segment for segment in segments):
        return page(views.missing_view(docs, path), 404)
    if not segments:
        return redirect(f"/{quote(next(iter(docs.repos)))}/") if len(docs.repos) == 1 else page(views.home_view(docs))
    if segments[0] == "_static":
        location = STATIC / segments[-1]
        if len(segments) == 2 and location.is_file():
            return file(location)
        return page(views.missing_view(docs, path), 404)
    if segments == ["search"]:
        return page(views.search_view(docs, query.get("q", [""])[0].strip()))

    repo, inner = segments[0], "/".join(segments[1:])
    if repo not in docs.repos:
        return page(views.missing_view(docs, path), 404)
    if (repo, inner) in docs.pages:
        return page(views.page_view(docs, docs.pages[repo, inner]))
    root = docs.repos[repo].resolve()
    location = (root / inner).resolve()
    if location != root and root not in location.parents:
        return page(views.missing_view(docs, path), 404)  # a link that leads out of the docs folder
    if location.is_dir():
        if not path.endswith("/"):
            return redirect(quote(path) + "/")
        return page(views.folder_view(docs, repo, inner, query.get("status", [None])[0]))
    if location.is_file():
        return file(location)
    return page(views.missing_view(docs, path), 404)


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        # Another site must not be able to read the docs through this server, so
        # a request has to name this computer, unless the owner chose another host.
        host = self.headers.get("Host", "")
        host = host[1:].partition("]")[0] if host.startswith("[") else host.partition(":")[0]
        if self.server.local_only and host not in LOCAL_HOSTS:
            self.send_error(403, "Open the docs at the address the app printed")
            return
        try:
            status, headers, body = respond(Docs(self.server.repos), self.path)
        except Exception as error:  # show the problem in the browser and keep running
            status, headers = 500, {"Content-Type": "text/plain; charset=utf-8"}
            body = f"docs-navigate could not show this page: {error!r}".encode("utf-8")
        self.send_response(status)
        for name, value in headers.items():
            self.send_header(name, value)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        if "Content-Security-Policy" not in headers:
            self.send_header("Content-Security-Policy", APP_POLICY)
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(body)

    do_HEAD = do_GET

    def log_message(self, *args):
        pass


class Server(ThreadingHTTPServer):
    daemon_threads = True
    # On Windows this option would let two servers take the same port.
    allow_reuse_address = os.name != "nt"


def start(repos, host="127.0.0.1", port=DEFAULT_PORT):
    """Return a server for repos. If the default port is taken, any free one is used."""
    try:
        server = Server((host, port), Handler)
    except OSError:
        if port != DEFAULT_PORT:
            raise
        server = Server((host, 0), Handler)
    server.repos = repos
    server.local_only = host in LOCAL_HOSTS
    return server


def main(arguments=None):
    parser = argparse.ArgumentParser(
        prog="docs-navigate",
        description="Browse the docs folders of one or more repositories in the browser.",
    )
    parser.add_argument(
        "paths", nargs="*", metavar="PATH",
        help="a repository with a docs folder, or a docs folder; name=PATH gives it another name "
             "(default: the current folder)",
    )
    parser.add_argument("--port", type=int, default=DEFAULT_PORT, help=f"port to use (default: {DEFAULT_PORT})")
    parser.add_argument("--host", default="127.0.0.1", help="address to listen on (default: this computer only)")
    parser.add_argument("--no-browser", action="store_true", help="don't open the browser")
    options = parser.parse_args(arguments)

    repos = find_repos(options.paths)
    try:
        server = start(repos, options.host, options.port)
    except OSError as error:
        raise SystemExit(f"can't use port {options.port}: {error}")
    host = {"0.0.0.0": "localhost", "::": "localhost", "::1": "[::1]"}.get(options.host, options.host)
    address = f"http://{host}:{server.server_address[1]}/"
    for name, root in repos.items():
        print(f"{name}: {root}")
    print(f"Docs are at {address}  (Ctrl+C to stop)", flush=True)
    if not options.no_browser:
        threading.Timer(0.3, webbrowser.open, [address]).start()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print()
    finally:
        server.server_close()


if __name__ == "__main__":
    sys.exit(main())
