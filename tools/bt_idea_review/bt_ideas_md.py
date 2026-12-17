"""Run the upstream bt_ideas_md benchmark from a Zeus checkout."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "python" / "src"))
from zeus.idea_scoring.pairwise.bt_ideas_md import main


if __name__ == "__main__":
    main()
