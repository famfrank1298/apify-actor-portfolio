"""Run unit tests for all self-contained Actors in the portfolio."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

ACTORS = [
    "neogov-governmentjobs-scraper",
    "usaspending-recompete-radar",
    "vendor-statuspage-mcp",
]


def main() -> int:
    root = Path(__file__).resolve().parent
    failed = False
    for actor in ACTORS:
        actor_dir = root / "actors" / actor
        print(f"\n=== Running tests for {actor} ===")
        proc = subprocess.run(
            [sys.executable, "-m", "unittest", "discover", "-s", "tests", "-v"],
            cwd=str(actor_dir),
            check=False,
        )
        if proc.returncode != 0:
            failed = True
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
