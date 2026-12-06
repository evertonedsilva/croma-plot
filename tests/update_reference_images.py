"""Regenerate the reference images used by test_plots.py.

Run only when a change to the plots is intentional:
    python tests/update_reference_images.py
"""
import os
import sys
from pathlib import Path

import matplotlib

# Needed here too: conftest.py only applies when running pytest.
matplotlib.use("Agg")

# Project folder: this file is in croma-plot/tests, so go up two levels.
ROOT = Path(__file__).resolve().parent.parent
if not (ROOT / "chroma_plot.py").exists():
    raise RuntimeError(f"Wrong ROOT: {ROOT}. Was this file moved? Adjust the .parent calls.")
# Lets this script import chroma_plot and config from the project folder.
sys.path.insert(0, str(ROOT))

from chroma_plot import read_files  # noqa: E402
from config import PlotConfig  # noqa: E402

REFERENCE_DIR = os.path.join(ROOT, "tests", "reference")

if __name__ == "__main__":
    os.makedirs(REFERENCE_DIR, exist_ok=True)
    read_files(PlotConfig(plot_pdf=0), os.path.join(ROOT, "exemples"), REFERENCE_DIR)
    print("Reference images saved in", REFERENCE_DIR)
