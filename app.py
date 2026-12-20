#!/usr/bin/env python3
"""AUTOMATIC — Instagram AI automation system (local).

Chalao:   python3 app.py                 -> http://127.0.0.1:8766
Night run: python3 app.py --night-run    -> pipeline ek baar chalao, log likho
"""
import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from automatic.db import init_db
from automatic.seed import seed_if_empty


def main():
    parser = argparse.ArgumentParser(description="AUTOMATIC reel system")
    parser.add_argument("--port", type=int, default=8766)
    parser.add_argument("--night-run", action="store_true",
                        help="Poora pipeline ek baar chalao (scan->draft->render)")
    parser.add_argument("--no-render", action="store_true",
                        help="Night run mein render skip karo")
    args = parser.parse_args()

    conn = init_db()
    seed_if_empty(conn)
    if args.night_run:
        from automatic import pipeline
        result = pipeline.night_run(conn, render=not args.no_render)
        print(result["log"])
        conn.close()
        return
    conn.close()
    from automatic.server import serve
    serve(args.port)


if __name__ == "__main__":
    main()
