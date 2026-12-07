import glob
import os

import pytest
from matplotlib.testing.compare import compare_images

from chroma_plot import read_files
from config import PlotConfig

REFERENCE_DIR = "tests/reference"
# File names without folder and extension, e.g. "Desalting HiPrep".
EXAMPLE_NAMES = [
    os.path.splitext(os.path.basename(p))[0]
    for p in glob.glob("examples/*.txt") + glob.glob("examples/*.asc")
]


# Safety net for refactoring: draws every example with the default settings
# and checks the result still looks like the saved reference image.
@pytest.mark.parametrize("name", EXAMPLE_NAMES)
def test_plot_matches_reference_image(name, tmp_path):
    # PNG only: the reference images are PNG.
    read_files(PlotConfig(plot_pdf=0), "examples", tmp_path)

    expected = os.path.join(REFERENCE_DIR, f"{name}.png")
    actual = os.path.join(tmp_path, f"{name}.png")
    # compare_images returns None when the images match.
    # Small tolerance: ignores tiny pixel differences between machines.
    assert compare_images(expected, actual, tol=2) is None
