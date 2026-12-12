"""Entry point shared by both launchers."""
from pathlib import Path
import sys
import os

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

if __name__ == "__main__":
    if sys.argv[1:2] == ["unit"]:
        try:
            os.environ["WORKBENCH_UNIT"] = sys.argv[2]
            from app import unit
        except (IndexError, OSError, ValueError, KeyError):
            sys.exit("Usage: pipe unit <name> start|cli|mcp|resident|discover")
        del sys.argv[1:3]
    if sys.argv[1:] == ["_serve"]:
        from app.resident import serve
        sys.exit(serve())
    if sys.argv[1:2] == ["test"]:
        from app.testing import main
        sys.exit(main(sys.argv[2:]))
    if sys.argv[1:] == ["setup"]:
        print(sys.version)
    else:
        from app.cli import main
        sys.exit(main(sys.argv[1:]))
