"""Shared test helpers: a temporary studio root and a live server."""
import os, sys, tempfile, threading, shutil, json, urllib.request
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


def temp_root():
    """A throwaway studio data folder; DECK_STUDIO_DATA points the modules at it."""
    folder = Path(tempfile.mkdtemp(prefix='deck-test-'))
    os.environ['DECK_STUDIO_DATA'] = str(folder)
    return folder


class LiveServer:
    def __init__(self):
        from studio import serve
        self.server = serve.make_server(0)
        self.port = self.server.server_port
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()

    def request(self, method, path, body=None, headers=None):
        url = f'http://127.0.0.1:{self.port}{path}'
        data = json.dumps(body).encode() if body is not None else None
        req = urllib.request.Request(url, data=data, method=method)
        req.add_header('Host', f'127.0.0.1:{self.port}')
        if method != 'GET':
            req.add_header('Origin', f'http://127.0.0.1:{self.port}')
            req.add_header('Content-Type', 'application/json')
        for k, v in (headers or {}).items():
            req.add_header(k, v)
        try:
            with urllib.request.urlopen(req) as r:
                return r.status, r.read()
        except urllib.error.HTTPError as e:
            return e.code, e.read()

    def close(self):
        self.server.shutdown(); self.server.server_close()
