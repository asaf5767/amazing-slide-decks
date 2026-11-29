"""Start the studio on a free local port and open it in the browser.

    python -m studio.start [--port N] [--no-browser]"""
import argparse
import webbrowser

from studio.serve import make_server


def main(argv=None):
    parser = argparse.ArgumentParser()
    parser.add_argument('--port', type=int, default=8790)
    parser.add_argument('--no-browser', action='store_true')
    args = parser.parse_args(argv)
    try:
        server = make_server(args.port)
    except OSError:
        server = make_server(0)
    url = f'http://127.0.0.1:{server.server_port}/'
    print(f'Deck studio: {url}', flush=True)
    if not args.no_browser:
        webbrowser.open(url)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == '__main__':
    main()
