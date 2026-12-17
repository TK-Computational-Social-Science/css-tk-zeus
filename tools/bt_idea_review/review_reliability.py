"""Run the upstream review_reliability benchmark from a Zeus checkout."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "python" / "src"))
from zeus.idea_scoring.pairwise.review_reliability import main


if __name__ == "__main__":
    main()
