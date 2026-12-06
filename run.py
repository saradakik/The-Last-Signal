"""Start THE LAST SIGNAL mission console.

    python run.py                 start the console and open the browser
    python run.py --port 9000     choose another port
    python run.py --no-browser    do not open the browser automatically
"""
import argparse
import sys

import server


def main(argv=None):
    parser = argparse.ArgumentParser(description="THE LAST SIGNAL mission console")
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--no-browser", action="store_true")
    args = parser.parse_args(argv)
    return server.serve(args.host, args.port, open_browser=not args.no_browser)


if __name__ == "__main__":
    sys.exit(main())
