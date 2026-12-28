"""Runs the game from the folder npm installed it in (see celltide.js)."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

if __name__ == "__main__":
    from celltide.__main__ import main

    main()
