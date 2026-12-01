"""Uruchamia aplikację lokalnie:  python run.py  →  http://127.0.0.1:5000"""

import argparse

from backend.app import create_app

app = create_app()

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Trzy klastry, jeden zwycięzca — serwer aplikacji")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=5000)
    parser.add_argument("--debug", action="store_true", help="tryb deweloperski z automatycznym przeładowaniem")
    args = parser.parse_args()
    app.run(host=args.host, port=args.port, debug=args.debug)
