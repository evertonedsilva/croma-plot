import glob
import os

import pytest
from matplotlib.testing.compare import compare_images

from update_reference_images import plot_example

REFERENCE_DIR = "tests/reference"
EXAMPLE_PATHS = glob.glob("examples/*.txt") + glob.glob("examples/*.asc")


def example_name(path):
    """File name without folder and extension, e.g. "Desalting HiPrep"."""
    return os.path.splitext(os.path.basename(path))[0]


# Safety net for refactoring: draws every example with the default settings (in its own x unit)
# and checks the result still looks like the saved reference image.
@pytest.mark.parametrize("path", EXAMPLE_PATHS, ids=example_name)
def test_plot_matches_reference_image(path, tmp_path):
    # PNG only: the reference images are PNG.
    plot_example(path, tmp_path)

    name = example_name(path)
    expected = os.path.join(REFERENCE_DIR, f"{name}.png")
    actual = os.path.join(tmp_path, f"{name}.png")
    # compare_images returns None when the images match.
    # Small tolerance: ignores tiny pixel differences between machines.
    assert compare_images(expected, actual, tol=2) is None
