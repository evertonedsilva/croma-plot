"""Regenerate the reference images used by test_plots.py.

Run only when a change to the plots is intentional:
    python tests/update_reference_images.py
"""
import glob
import os
import sys
from pathlib import Path

import matplotlib

# Needed here too: conftest.py only applies when running pytest.
matplotlib.use("Agg")

# Project folder: this file is in chroma-plot/tests, so go up two levels.
ROOT = Path(__file__).resolve().parent.parent
if not (ROOT / "plotting.py").exists():
    raise RuntimeError(f"Wrong ROOT: {ROOT}. Was this file moved? Adjust the .parent calls.")
# Lets this script import plotting and config from the project folder.
sys.path.insert(0, str(ROOT))

from plotting import chroma_plotting  # noqa: E402
from reader import read_export_file, find_elution_unit, scan_folder, curves_of, NO_UNIT  # noqa: E402
from config import PlotConfig  # noqa: E402
from chroma_plot_gui import fill_typed_units, screen_choice_rows  # noqa: E402

REFERENCE_DIR = os.path.join(ROOT, "tests", "reference")


def plot_example(path, destination):
    """Plot one example file (PNG only) in its own x unit: the unit of its first x axis.

    The examples are in ml or in min, and the plot needs a unit, as the window always sends one. The plot also gets
    the curves of the table of the folder, as the window sends them: with the units of "Use File Units" unmarked.
    """
    unit = find_elution_unit(read_export_file(path, nrows=0).columns) or NO_UNIT
    curves = curves_of(scan_folder(Path(path).parent)[3])
    fill_typed_units(curves, [], use_file_units=False)
    cfg = PlotConfig(plot_pdf=False, x_unit=unit)
    # Only the curves that the options choose are on, as the window does.
    curves["user_enabled"] = screen_choice_rows(curves, cfg.wavelengths, cfg.all_wavelengths,
                                                cfg.plot_grad, cfg.plot_cond, cfg.plot_frac)
    chroma_plotting(cfg, path, destination, curves)


if __name__ == "__main__":
    os.makedirs(REFERENCE_DIR, exist_ok=True)
    for path in glob.glob(os.path.join(ROOT, "examples", "*.txt")) + glob.glob(os.path.join(ROOT, "examples", "*.asc")):
        plot_example(path, REFERENCE_DIR)
    print("Reference images saved in", REFERENCE_DIR)
