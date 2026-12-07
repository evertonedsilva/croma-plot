import shutil

import matplotlib.pyplot as plt
import pandas as pd
import pytest

from plotting import LABELS, Axis, plot_gradient, axis_step, fraction_bar_widths, mean_fraction_width, parse_selected_fractions, read_files, round_axis_min
from config import PlotConfig


def test_labels_have_the_same_texts_in_every_language():
    # A text missing in one language would crash the plot only in that language.
    assert LABELS["pt"].keys() == LABELS["en"].keys()


def test_axis_ticks_are_multiples_of_the_step():
    assert list(Axis(-1.2, 35, 10).ticks()) == [0, 10, 20, 30]


def test_plot_gradient_skips_gradient_that_never_leaves_zero():
    data = pd.DataFrame({"Conc B (ml)": [0.0, 1.0, 2.0], "Conc B (%)": [0.0, 0.0, 0.0]})
    plt.figure()
    line = plot_gradient(PlotConfig(), data, "Conc B (ml)", "Conc B (%)",
                         LABELS["en"], Axis(0, 2, 1), plt.gca())
    plt.close()
    assert line is None


def test_axis_step_picks_nearest_step():
    # Range 83.7 in 7 divisions is about 12: the nearest step in the list is 10.
    assert axis_step(0, 83.7, 7) == 10
    assert axis_step(15, 29.6, 7) == 2


def test_parse_selected_fractions_splits_by_comma():
    assert parse_selected_fractions("10, 11") == ["10", "11"]


def test_fraction_bar_widths():
    # Each bar goes until the next fraction starts; Waste and the last fraction get no bar.
    volumes = pd.Series([1.0, 3.0, 6.0, 10.0])
    names = pd.Series(["1", "2", "Waste", "3"])
    assert list(fraction_bar_widths(volumes, names)) == [2.0, 3.0, 0.0, 0.0]


def test_mean_fraction_width_keeps_narrow_fractions():
    # Rounding to an integer turned 0.3 ml into 0, making the frac labels invisible.
    assert mean_fraction_width(pd.Series([0.3, 0.3])) == pytest.approx(0.3)


def test_round_axis_min_rounds_negative_values_down():
    # int() rounds toward zero: -0.7 became 0 and cut the bottom of the curve.
    assert round_axis_min(-0.7) == -1


def test_read_files_plots_file_without_gradient(tmp_path):
    # A file with only absorbance and conductivity: the gradient must be skipped, not fail.
    source = tmp_path / "source"
    destination = tmp_path / "destination"
    source.mkdir()
    destination.mkdir()
    lines = [
        "10\t\t10\t",
        "Run:10_UV1_280nm\t\tRun:10_Cond\t",
        "ml\t mAU\tml\t mS/cm",
    ] + [f"{i},0\t{i * 10},0\t{i},0\t15,{i}" for i in range(10)]
    (source / "no_gradient.asc").write_text("\n".join(lines), encoding="latin-1")

    failures = read_files(PlotConfig(plot_pdf=0, plot_grad=1), source, destination)

    assert failures == []
    assert (destination / "no_gradient.png").exists()


def test_read_files_plots_file_with_only_absorbance(tmp_path):
    # Without conductivity, gradient and fractions, only the absorbance is plotted.
    source = tmp_path / "source"
    destination = tmp_path / "destination"
    source.mkdir()
    destination.mkdir()
    lines = [
        "10\t",
        "Run:10_UV1_280nm\t",
        "ml\t mAU",
    ] + [f"{i},0\t{i * 10},0" for i in range(10)]
    (source / "only_uv.asc").write_text("\n".join(lines), encoding="latin-1")

    failures = read_files(PlotConfig(plot_pdf=0), source, destination)

    assert failures == []
    assert (destination / "only_uv.png").exists()


def test_read_files_skips_bad_file_and_reports_it(tmp_path):
    # A bad file in the folder must not stop the other files from being plotted.
    source = tmp_path / "source"
    destination = tmp_path / "destination"
    source.mkdir()
    destination.mkdir()
    # "a_" comes first, so the bad file is read before the good one.
    (source / "a_bad.txt").write_text("not a chromatography file")
    shutil.copy("examples/Desalting HiPrep.txt", source / "b_good.txt")

    failures = read_files(PlotConfig(plot_pdf=0), source, destination)

    assert (destination / "b_good.png").exists()
    assert [name for name, _ in failures] == ["a_bad.txt"]


def test_read_files_uses_the_first_chosen_wavelength(tmp_path):
    # A wavelength other than the default (280) must be found and plotted:
    # creates a file with only a 254 nm curve, plots it choosing 254 nm,
    # and checks that no file failed and the PNG was saved.
    source = tmp_path / "source"
    destination = tmp_path / "destination"
    source.mkdir()
    destination.mkdir()
    lines = [
        "10\t",
        "Run:10_UV2_254nm\t",
        "ml\t mAU",
    ] + [f"{i},0\t{i * 10},0" for i in range(10)]
    (source / "only_254.asc").write_text("\n".join(lines), encoding="latin-1")

    failures = read_files(PlotConfig(plot_pdf=0, wavelengths=('254',)), source, destination)

    assert failures == []
    assert (destination / "only_254.png").exists()
