"""The local studio server: loopback only, standard library only.

    python -m slidestudio            start and open the browser
    python -m slidestudio --no-open  start without opening a browser (tests)
"""
import base64
import binascii
import json
import mimetypes
import sys
import threading
import webbrowser
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, quote, urlparse

from slidestudio import claude_author, projects
from slidestudio.projects import ProjectError

ROOT = Path(__file__).parent
STATIC = {'/': 'ui/index.html', '/ui/app.js': 'ui/app.js', '/ui/app.css': 'ui/app.css'}
SAMPLE = ROOT / 'fixtures' / 'pulse'
MAX_BODY = 90 * 1024 * 1024
CSP = ("default-src 'self'; img-src 'self' data:; style-src 'self'; script-src 'self'; "
       "frame-src 'self'; connect-src 'self'; frame-ancestors 'self'")


class Handler(BaseHTTPRequestHandler):
    server_version = 'SlideStudio'

    def log_message(self, fmt, *args):  # keep the terminal quiet; errors still surface in the UI
        pass

    def _send(self, status, body, ctype, extra=None):
        self.send_response(status)
        self.send_header('Content-Type', ctype)
        self.send_header('Content-Length', str(len(body)))
        self.send_header('Cache-Control', 'no-store')
        self.send_header('X-Content-Type-Options', 'nosniff')
        for k, v in (extra or {}).items():
            self.send_header(k, v)
        self.end_headers()
        self.wfile.write(body)

    def _json(self, data, status=200):
        self._send(status, json.dumps(data, ensure_ascii=False).encode('utf-8'), 'application/json; charset=utf-8')

    def _error(self, message, status=400):
        self._json({'error': message}, status)

    def _body(self):
        length = int(self.headers.get('Content-Length') or 0)
        if length > MAX_BODY:
            raise ProjectError('הבקשה גדולה מדי', 413)
        try:
            return json.loads(self.rfile.read(length) or b'{}')
        except ValueError:
            raise ProjectError('בקשה לא תקינה') from None

    def _same_origin(self):
        # Browsers send Origin on cross-site POSTs; refuse anything that is not this studio.
        origin = self.headers.get('Origin')
        return origin is None or origin == f'http://{self.headers.get("Host", "")}'

    def _host_ok(self):
        # Only answer to our own loopback address (guards against DNS rebinding).
        port = self.server.server_address[1]
        return self.headers.get('Host') in (f'127.0.0.1:{port}', f'localhost:{port}')

    def do_GET(self):
        if not self._host_ok():
            return self._error('כתובת לא מוכרת', 403)
        url = urlparse(self.path)
        query = {k: v[-1] for k, v in parse_qs(url.query).items()}
        try:
            if url.path in STATIC:
                path = ROOT / STATIC[url.path]
                ctype = mimetypes.guess_type(path.name)[0] or 'text/plain'
                return self._send(200, path.read_bytes(), f'{ctype}; charset=utf-8', {'Content-Security-Policy': CSP})
            parts = url.path.strip('/').split('/')
            if parts == ['api', 'claude']:
                return self._json(claude_author.available())
            if parts[:2] == ['api', 'projects'] and len(parts) == 3:
                return self._json(projects.public(projects.load(parts[2])))
            if parts[0] == 'deck' and len(parts) == 2:
                project = projects.load(parts[1])
                if not project['deck']:
                    raise ProjectError('המצגת עוד לא נבנתה', 409)
                only = query['only'].split(',') if query.get('only') else None
                slide = int(query['slide']) if query.get('slide', '').isdigit() else None
                html = projects.export_html(project, only=only, embed=query.get('embed') == '1',
                                            static=query.get('static') == '1', slide=slide, mode=query.get('mode'))
                extra = {}
                if query.get('download') == '1':
                    name = f'{project["deck"]["title"]}.html'
                    extra['Content-Disposition'] = f"attachment; filename=\"deck.html\"; filename*=UTF-8''{quote(name)}"
                return self._send(200, html.encode('utf-8'), 'text/html; charset=utf-8', extra)
            if parts[0] == 'preview' and len(parts) == 2:
                project = projects.load(parts[1])
                if not project['storyboard']:
                    raise ProjectError('אין לוח', 409)
                html = projects.storyboard_preview(project, mode=query.get('mode'))
                return self._send(200, html.encode('utf-8'), 'text/html; charset=utf-8')
            return self._error('לא נמצא', 404)
        except ProjectError as error:
            return self._error(str(error), error.status)

    def do_POST(self):
        if not self._host_ok() or not self._same_origin():
            return self._error('בקשה ממקור לא מוכר', 403)
        parts = urlparse(self.path).path.strip('/').split('/')
        try:
            body = self._body()
            if parts == ['api', 'projects']:
                files = []
                for item in body.get('files') or []:
                    try:
                        files.append((item['name'], base64.b64decode(item['data'], validate=True)))
                    except (KeyError, TypeError, binascii.Error):
                        raise ProjectError('אחד הקבצים לא הגיע שלם') from None
                project = projects.create(files, body.get('brief', ''), body.get('mode', 'stage'), body.get('author', 'rules'))
                return self._json(projects.public(project), 201)
            if parts == ['api', 'sample']:
                files = [(p.name, p.read_bytes()) for p in sorted(SAMPLE.iterdir()) if p.suffix != '.json']
                project = projects.create(files, body.get('brief', ''), body.get('mode', 'stage'), body.get('author', 'rules'))
                return self._json(projects.public(project), 201)
            if parts[:2] == ['api', 'projects'] and len(parts) == 4:
                pid, action = parts[2], parts[3]
                if action == 'storyboard':
                    project = projects.edit_storyboard(pid, body.get('beat'), body.get('headline'), body.get('purpose'))
                elif action == 'draft':
                    project = projects.draft(pid, body.get('author'))
                elif action == 'cancel':
                    project = projects.cancel(pid)
                elif action == 'approve':
                    project = projects.approve(pid)
                elif action == 'slide':
                    project = projects.edit_slide(pid, body.get('slide'), body.get('fields'))
                elif action == 'mode':
                    project = projects.set_mode(pid, body.get('mode'))
                else:
                    return self._error('לא נמצא', 404)
                return self._json(projects.public(project))
            return self._error('לא נמצא', 404)
        except ProjectError as error:
            return self._error(str(error), error.status)


def serve(port=0):
    server = ThreadingHTTPServer(('127.0.0.1', port), Handler)
    server.daemon_threads = True
    return server


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    port = int(argv[argv.index('--port') + 1]) if '--port' in argv else 0
    server = serve(port)
    url = f'http://127.0.0.1:{server.server_address[1]}/'
    print(f'Slide Studio: {url}', flush=True)
    if '--no-open' not in argv:
        threading.Timer(.4, lambda: webbrowser.open(url)).start()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
