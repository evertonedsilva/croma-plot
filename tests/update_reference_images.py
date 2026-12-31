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
from reader import (new_column_names, read_columns_and_text, find_elution_unit, scan_folder, curves_of,  # noqa: E402
                    NO_UNIT)
from config import PlotConfig  # noqa: E402
from gui_rules import fill_typed_units, screen_choice_rows  # noqa: E402

REFERENCE_DIR = os.path.join(ROOT, "tests", "reference")
# The example of the custom mode, whose image is in its own folder: it has the name of the standard one.
CUSTOM_EXAMPLE = os.path.join(ROOT, "examples", "Desalting HiPrep.txt")
CUSTOM_REFERENCE_DIR = os.path.join(REFERENCE_DIR, "custom")
# The example with no image: with no header its curves have no type, and the default settings plot nothing.
NO_HEADER_EXAMPLE = "Superdex 200 No Header.asc"


def plot_example(path, destination, custom=False):
    """Plot one example file (PNG only) in its own x unit: the unit of its first x axis.

    The examples are in ml or in min, and the plot needs a unit, as the window always sends one. The plot also gets
    the curves of the table of the folder, as the window sends them: with the units of "Use File Units" unmarked.
    custom: the custom mode, with the UV in Y1, the conductivity in Y2 and the gradient in Y3.
    """
    unit = find_elution_unit(new_column_names(read_columns_and_text(path)[0])) or NO_UNIT
    curves = curves_of(scan_folder(Path(path).parent)[3])
    fill_typed_units(curves, [], use_file_units=False)
    cfg = PlotConfig(plot_pdf=False, x_unit=unit, custom_y_axes=custom)
    if custom:
        for number, kind in enumerate(("UV", "Cond", "Conc"), start=1):
            curves[f"user_y{number}"] = curves["user_kind"] == kind
    else:
        # Only the curves that the options choose are on, as the window does.
        curves["user_enabled"] = screen_choice_rows(curves, cfg.wavelengths, cfg.all_wavelengths,
                                                    cfg.plot_grad, cfg.plot_cond, cfg.plot_frac)
    chroma_plotting(cfg, path, destination, curves)


if __name__ == "__main__":
    os.makedirs(CUSTOM_REFERENCE_DIR, exist_ok=True)
    for path in glob.glob(os.path.join(ROOT, "examples", "*.txt")) + glob.glob(os.path.join(ROOT, "examples", "*.asc")):
        if not path.endswith(NO_HEADER_EXAMPLE):
            plot_example(path, REFERENCE_DIR)
    plot_example(CUSTOM_EXAMPLE, CUSTOM_REFERENCE_DIR, custom=True)
    print("Reference images saved in", REFERENCE_DIR)
