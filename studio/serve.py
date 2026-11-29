"""Loopback-only HTTP server for the deck studio UI and its JSON API.

Same trust model as the video studio: exactly one Host header naming this server, no
cross-site fetches, and every write must carry this server's own Origin."""
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse, parse_qs
import json
import mimetypes
from pathlib import Path

from studio.paths import ROOT

UI = ROOT / 'ui'
MAX_BODY = 160_000_000


class ApiError(Exception):
    def __init__(self, status, key, details=None):
        super().__init__(key)
        self.status, self.key, self.details = status, key, details or {}


ROUTES_GET = {}
ROUTES_POST = {}


def get(path):
    def wrap(fn):
        ROUTES_GET[path] = fn
        return fn
    return wrap


def post(path):
    def wrap(fn):
        ROUTES_POST[path] = fn
        return fn
    return wrap


@get('/api/decks')
def list_decks(query):
    from studio import deck
    return deck.list_all()


class Handler(SimpleHTTPRequestHandler):
    server_version = 'DeckStudio'

    def log_message(self, *args):
        pass

    def trusted(self, write=False):
        hosts = self.headers.get_all('Host', [])
        port = self.server.server_port
        allowed = {f'127.0.0.1:{port}', f'localhost:{port}'}
        if len(hosts) != 1 or hosts[0] not in allowed:
            self.send_error(403)
            return False
        origin = self.headers.get('Origin')
        if (self.headers.get('Sec-Fetch-Site') == 'cross-site' or
                (origin is not None and origin != 'http://' + hosts[0]) or
                (write and origin != 'http://' + hosts[0])):
            self.send_error(403)
            return False
        return True

    def send_json(self, status, payload):
        body = json.dumps(payload, ensure_ascii=False).encode('utf-8')
        self.send_response(status)
        self.send_header('Content-Type', 'application/json; charset=utf-8')
        self.send_header('Content-Length', str(len(body)))
        self.send_header('Cache-Control', 'no-store')
        self.end_headers()
        self.wfile.write(body)

    def send_bytes(self, status, body, mime, headers=None):
        self.send_response(status)
        self.send_header('Content-Type', mime)
        for name, value in (headers or {}).items():
            self.send_header(name, value)
        self.send_header('Content-Length', str(len(body)))
        self.send_header('Cache-Control', 'no-store')
        self.send_header('X-Content-Type-Options', 'nosniff')
        self.end_headers()
        self.wfile.write(body)

    def _dispatch(self, routes, query, body=None):
        route = urlparse(self.path)
        for prefix, fn in routes.items():
            if route.path == prefix or (prefix.endswith('/') and route.path.startswith(prefix)):
                try:
                    args = (query,) if body is None else (query, body)
                    result = fn(*args, path=route.path) if prefix.endswith('/') else fn(*args)
                except ApiError as error:
                    self.send_json(error.status, {'error': error.key, **error.details})
                    return True
                if isinstance(result, tuple):  # (bytes, mime)
                    self.send_bytes(200, *result)
                else:
                    self.send_json(200, result)
                return True
        return False

    def do_GET(self):
        if not self.trusted():
            return
        route = urlparse(self.path)
        query = {k: v[0] for k, v in parse_qs(route.query).items()}
        if self._dispatch(ROUTES_GET, query):
            return
        self.serve_ui(route.path)

    def do_POST(self):
        if not self.trusted(write=True):
            return
        length = int(self.headers.get('Content-Length') or 0)
        if length > MAX_BODY:
            self.send_json(413, {'error': 'too-large'})
            return
        try:
            body = json.loads(self.rfile.read(length) or b'{}')
        except ValueError:
            self.send_json(400, {'error': 'bad-json'})
            return
        if not isinstance(body, dict):
            self.send_json(400, {'error': 'bad-json'})
            return
        route = urlparse(self.path)
        query = {k: v[0] for k, v in parse_qs(route.query).items()}
        if not self._dispatch(ROUTES_POST, query, body):
            self.send_json(404, {'error': 'not-found'})

    def serve_ui(self, path):
        name = 'index.html' if path in ('', '/') else path.lstrip('/')
        target = (UI / name).resolve()
        if not str(target).startswith(str(UI.resolve())) or not target.is_file():
            self.send_error(404)
            return
        mime = mimetypes.guess_type(target.name)[0] or 'application/octet-stream'
        if mime.startswith('text/') or mime in ('application/javascript',):
            mime += '; charset=utf-8'
        self.send_bytes(200, target.read_bytes(), mime)


def make_server(port=0):
    # Route modules register themselves on import.
    from studio import api  # noqa: F401
    return ThreadingHTTPServer(('127.0.0.1', port), Handler)
