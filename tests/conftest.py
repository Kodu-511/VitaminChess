import sys
from pathlib import Path

# make the vitaminchess package importable without installing it
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "chess"))
