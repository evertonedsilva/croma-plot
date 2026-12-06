import glob
import os

import pytest
from matplotlib.testing.compare import compare_images

from chroma_plot import read_files
from config import PlotConfig

REFERENCE_DIR = "tests/reference"
# File names without folder and ".txt", e.g. "Desalting HiPrep 2610".
EXAMPLE_NAMES = [
    os.path.splitext(os.path.basename(p))[0] for p in glob.glob("exemples/*.txt")
]


# Safety net for refactoring: draws every example with the default settings
# and checks the result still looks like the saved reference image.
@pytest.mark.parametrize("name", EXAMPLE_NAMES)
def test_plot_matches_reference_image(name, tmp_path):
    # PNG only: the reference images are PNG.
    read_files(PlotConfig(plot_pdf=0), "exemples", tmp_path)

    expected = os.path.join(REFERENCE_DIR, f"{name}.png")
    actual = os.path.join(tmp_path, f"{name}.png")
    # compare_images returns None when the images match.
    # tol=0 requires identical images; may need a tolerance on other machines.
    assert compare_images(expected, actual, tol=0) is None
