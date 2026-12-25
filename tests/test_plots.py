import glob
import os

import pytest
from matplotlib.testing.compare import compare_images

from update_reference_images import plot_example, CUSTOM_EXAMPLE, CUSTOM_REFERENCE_DIR, NO_HEADER_EXAMPLE

REFERENCE_DIR = "tests/reference"
EXAMPLE_PATHS = [path for path in glob.glob("examples/*.txt") + glob.glob("examples/*.asc")
                 if not path.endswith(NO_HEADER_EXAMPLE)]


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


def test_the_example_with_no_header_has_nothing_to_plot_with_the_default_settings(tmp_path):
    with pytest.raises(ValueError, match="nothing to plot"):
        plot_example(os.path.join("examples", NO_HEADER_EXAMPLE), tmp_path)


def test_custom_plot_matches_reference_image(tmp_path):
    plot_example(CUSTOM_EXAMPLE, tmp_path, custom=True)
    image = f"{example_name(CUSTOM_EXAMPLE)}.png"
    assert compare_images(os.path.join(CUSTOM_REFERENCE_DIR, image), os.path.join(tmp_path, image), tol=2) is None
