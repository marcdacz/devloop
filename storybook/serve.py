"""Serve the local static Storybook without stale scene or shell caches."""
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path


class FreshHandler(SimpleHTTPRequestHandler):
    def send_head(self):
        # Never return a stale 304 for a rebuild made within the same second.
        if 'If-Modified-Since' in self.headers:
            del self.headers['If-Modified-Since']
        return super().send_head()

    def end_headers(self):
        self.send_header('Cache-Control', 'no-store, max-age=0')
        super().end_headers()


if __name__ == '__main__':
    directory = Path(__file__).resolve().parent / 'storybook-static'
    if not (directory / 'index.html').is_file():
        raise SystemExit('Build Storybook first with npm run build')
    handler = partial(FreshHandler, directory=str(directory))
    ThreadingHTTPServer(('127.0.0.1', 6006), handler).serve_forever()
