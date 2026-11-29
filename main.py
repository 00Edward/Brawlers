"""Start Mono Brawl:  python main.py

Errors are also written to game.log.
"""

import logging
import os
import sys

ROOT = os.path.dirname(os.path.abspath(__file__))


def main():
    handlers = []
    try:
        handlers.append(logging.FileHandler(os.path.join(ROOT, "game.log"), "w", "utf-8"))
    except OSError:
        pass
    if sys.stderr is not None:  # there is no console under pythonw.exe
        handlers.append(logging.StreamHandler())
    logging.basicConfig(level=logging.INFO, handlers=handlers,
                        format="%(asctime)s %(levelname)s: %(message)s")
    sys.path.insert(0, ROOT)
    try:
        from game.app import run
        run()
    except Exception:
        logging.exception("Mono Brawl stopped because of an error")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
