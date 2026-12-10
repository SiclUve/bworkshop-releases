"""
Petit serveur local pour la visionneuse :
- /          -> dossier app/ du projet
- /cache/... -> données de développement (~/.minimap-ressource/cache), jamais versionnées

Usage : python tools/serve.py [port]   (défaut 8765), écoute sur 127.0.0.1 seulement.
"""
import functools
import http.server
import os
import sys

import gamedata as g

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
APP = os.path.join(ROOT, "app")


class Handler(http.server.SimpleHTTPRequestHandler):
    def translate_path(self, path):
        clean = path.split("?", 1)[0].split("#", 1)[0]
        if clean.startswith("/cache/"):
            rel = clean[len("/cache/"):]
            base = g.CACHE
        else:
            rel = clean.lstrip("/")
            base = APP
        full = os.path.normpath(os.path.join(base, *rel.split("/")))
        if not full.startswith(os.path.normpath(base)):
            return os.path.join(APP, "404")
        return full

    def end_headers(self):
        self.send_header("Cache-Control", "no-cache")
        super().end_headers()

    def log_message(self, *args):
        pass


def main() -> int:
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 8765
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", port), Handler)
    print(f"Minimap Ressource : http://127.0.0.1:{port}/")
    srv.serve_forever()
    return 0


if __name__ == "__main__":
    sys.exit(main())
