"""SQLite fallback runner — local verification without a MySQL server.

Usage:  python etl/run_sqlite.py [--fresh]
Equivalent to: python -m etl.run --sqlite
"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from etl.run import run  # noqa: E402

if __name__ == "__main__":
    fresh = "--fresh" in sys.argv
    result = run("sqlite", fresh=fresh)
    sys.exit(0 if result is not None else 1)
