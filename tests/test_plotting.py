import dataclasses
import re
import shutil
from pathlib import Path

import matplotlib.colors
import matplotlib.pyplot as plt
import pandas as pd
import pytest

import gui_rules
import plotting
import reader
from plotting import (LABEL_TRANSLATIONS, ABS_COLORS, Axis, chroma_plotting, plot_absorbance, plot_gradient, plot_conductivity,
                      axis_step, fraction_bar_widths,
                      mean_fraction_width, parse_selected_fractions, check_and_process_files_to_plot, round_axis_min,
                      absorbance_axis_label, values_range, elution_axis_label,
                      absorbance_axis, FileData, automatic_axis, GRADIENT_AXIS, draw,
                      axis_order, settings_problem, curves_axis, plot_curves, plot_fractions, no_curve_message,
                      fraction_name)
from config import PlotConfig


def test_labels_have_the_same_texts_in_every_language():
    # A text missing in one language would crash the plot only in that language.
    assert LABEL_TRANSLATIONS["pt"].keys() == LABEL_TRANSLATIONS["en"].keys()


def test_axis_ticks_are_multiples_of_the_step():
    assert list(Axis(-1.2, 35, 10).ticks()) == [0, 10, 20, 30]


def test_axis_cannot_be_changed():
    # GRADIENT_AXIS is shared by every plot: changing it would change all the plots after.
    with pytest.raises(dataclasses.FrozenInstanceError):
        GRADIENT_AXIS.min = 0


def test_axis_step_picks_nearest_step():
    # Range 83.7 in 7 divisions is about 12: the nearest step in the list is 10.
    assert axis_step(0, 83.7, 7) == 10
    assert axis_step(15, 29.6, 7) == 2


@pytest.mark.parametrize("axis_max, step", [(70_000, 10_000), (150_000, 20_000), (1_000_000_000, 100_000_000)])
def test_axis_step_of_a_very_long_axis_goes_on_above_the_list(axis_max, step):
    assert axis_step(0, axis_max, 7) == step
    assert len(Axis(0, axis_max, step).ticks()) <= 10


def test_parse_selected_fractions_splits_by_comma():
    assert parse_selected_fractions("10, 11") == ["10", "11"]


def test_fraction_bar_widths():
    # Each bar goes until the next fraction starts; the last fraction gets no bar.
    assert list(fraction_bar_widths(pd.Series([1.0, 3.0, 6.0, 10.0]))) == [2.0, 3.0, 4.0, 0.0]
    # Not rounded: in CV or in hours the fractions are narrow (0.003 would have no bar).
    assert list(fraction_bar_widths(pd.Series([0.0, 0.003, 0.0186]))) == pytest.approx([0.003, 0.0156, 0.0])


@pytest.mark.parametrize("name, non_fraction", [("12", False), ("A1", False), ("1.A.12", False), ("Waste", True),
                                                ("Out 1", True), ("Injection", True)])
def test_is_non_fraction_is_true_with_more_than_3_characters_that_are_not_digits(name, non_fraction):
    assert plotting.is_non_fraction(name) == non_fraction


def test_mean_fraction_width_keeps_narrow_fractions():
    # Rounding to an integer turned 0.3 ml into 0, making the frac labels invisible.
    assert mean_fraction_width(pd.Series([0.3, 0.3])) == pytest.approx(0.3)


def test_round_axis_min_rounds_negative_values_down():
    # int() rounds toward zero: -0.7 became 0 and cut the bottom of the curve.
    assert round_axis_min(-0.7) == -1


def test_check_and_process_files_to_plot_keeps_the_dots_of_the_file_name(tmp_path):
    # Only the extension is taken out of the name: "run.1" and "run.2" must not both become "run".
    source = tmp_path / "source"
    destination = tmp_path / "destination"
    source.mkdir()
    destination.mkdir()
    shutil.copy("examples/Desalting HiPrep.txt", source / "run.1.txt")
    shutil.copy("examples/Desalting HiPrep.txt", source / "run.2.txt")

    failures, _ = plot_folder(PlotConfig(x_unit="ml", plot_pdf=False), source, destination)

    assert failures == []
    assert sorted(path.name for path in destination.iterdir()) == ["run.1.png", "run.2.png"]


def test_check_and_process_files_to_plot_keeps_the_extension_in_a_folder_with_txt_and_asc(tmp_path):
    # "a.txt" and "a.asc" must not both become "a.png": the second would replace the first. In a folder with both
    # kinds, every image keeps the extension of its file.
    source = tmp_path / "source"
    destination = tmp_path / "destination"
    source.mkdir()
    destination.mkdir()
    shutil.copy("examples/Desalting HiPrep.txt", source / "a.txt")
    shutil.copy("examples/Desalting HiPrep.txt", source / "a.asc")

    failures, _ = plot_folder(PlotConfig(x_unit="ml", plot_pdf=False), source, destination)

    assert failures == []
    assert sorted(path.name for path in destination.iterdir()) == ["a.asc.png", "a.txt.png"]


def test_check_and_process_files_to_plot_plots_the_files_with_the_extension_in_upper_case(tmp_path):
    # "a.TXT" and "a.asc" are also a folder with both kinds: every image keeps the extension of its file.
    source = tmp_path / "source"
    destination = tmp_path / "destination"
    source.mkdir()
    destination.mkdir()
    shutil.copy("examples/Desalting HiPrep.txt", source / "a.TXT")
    shutil.copy("examples/Desalting HiPrep.txt", source / "a.asc")

    failures, _ = plot_folder(PlotConfig(x_unit="ml", plot_pdf=False), source, destination)

    assert failures == []
    assert sorted(path.name for path in destination.iterdir()) == ["a.TXT.png", "a.asc.png"]


def keep_plots(monkeypatch):
    """A list that gets (title, [(label, limits) of each y axis that is shown], number of lines) of each plot saved."""
    plots = []
    save_plot = plotting.save_plot

    def save_and_keep(cfg, legend_items, file_name, *args):
        axes = [one for one in plt.gcf().axes if one.yaxis.get_visible()]
        plots.append((file_name, [(one.get_ylabel(), one.get_ylim()) for one in axes],
                      sum(len(one.get_lines()) for one in axes)))
        save_plot(cfg, legend_items, file_name, *args)

    monkeypatch.setattr(plotting, "save_plot", save_and_keep)
    return plots


def test_each_curve_can_have_its_own_plot(tmp_path, monkeypatch):
    source, destination = tmp_path / "source", tmp_path / "destination"
    source.mkdir()
    destination.mkdir()
    write_asc(source, "run.asc", [("UV1_280nm", "ml", "mAU"), ("Cond", "ml", "mS/cm"), ("Conc", "ml", "%"),
                                  ("Fractions", "ml", "num"), ("UV2_254nm", "min", "mAU")])
    # The gradient is in Y2 in the plot of all the curves: its limits go with it.
    cfg = PlotConfig(x_unit="ml", plot_pdf=False, separate_curves=True, y2_max_auto=False, y2_max=50)
    table = window_table(cfg, source)
    table["user_y3_label"] = "My cond"
    plots = keep_plots(monkeypatch)

    assert check_and_process_files_to_plot(cfg, source, destination, table) == (
        [], [("run.asc", "Run:10_UV2_254nm is in min, not ml")])
    assert sorted(path.name for path in destination.iterdir()) == [
        f"run - Run_10_{name}.png" for name in ("Conc", "Cond", "Fractions", "UV1_280nm")]
    shown = {title: ([label for label, _ in axes], lines) for title, axes, lines in plots}
    assert shown == {"run - Run:10_UV1_280nm": (["Absorbance 280nm (mAU)"], 1), "run - Run:10_Cond": (["My cond"], 1),
                     "run - Run:10_Conc": (["Gradient (%)"], 1), "run - Run:10_Fractions": (["Fractions (num)"], 0)}
    assert next(axes[0][1] for title, axes, _ in plots if title.endswith("Conc")) == (-1, 50)


def test_each_column_of_the_free_x_axis_can_have_its_own_plot(tmp_path, monkeypatch):
    path = free_x_file(tmp_path)
    cfg = custom_config(free_x=True, separate_curves=True, x1_column=("Time min", "min"), y1_columns=("UV (mAU)",),
                        x3_column=("Time min", "min"), y3_columns=("Temp C",), y3_min_auto=False, y3_min=7)
    table = mark_axes(cfg, columns_table_of(path))
    # Two curves with the same name: each one has the letter of its column, so no file is lost.
    table["user_y3"] = table["column_id"] == "D"
    table.loc[table["user_y3"], "user_x_column"] = "A"
    table["user_full_name_column"] = "My curve"
    plots = keep_plots(monkeypatch)

    assert check_and_process_files_to_plot(cfg, tmp_path, tmp_path, table) == ([], [])
    assert [title for title, _, _ in plots] == ["free_x - My curve - Col B", "free_x - My curve - Col D"]
    assert all(len(axes) == 1 and lines == 1 for _, axes, lines in plots)
    assert plots[1][1][0][1][0] == 7
    assert (tmp_path / "free_x - My curve - Col D.png").exists()


def test_a_curve_that_cannot_be_plotted_alone_does_not_stop_the_others(tmp_path):
    path = write_asc(tmp_path, "run.asc", [("UV1_280nm", "ml", "mAU"), ("Cond", "ml", "mS/cm")])
    path.write_text(re.sub(r"\t[^\t\n]*$", "\tA1", path.read_text(encoding="latin-1"), flags=re.M).replace(
        "\tA1", "\t", 2).replace("\tA1", "\tmS/cm", 1), encoding="latin-1")
    cfg = PlotConfig(x_unit="ml", plot_pdf=False, plot_grad=False, plot_frac=False, separate_curves=True)
    table = window_table(cfg, tmp_path)
    table["user_data_type"] = "numeric"
    failures, warnings = check_and_process_files_to_plot(cfg, tmp_path, tmp_path, table)
    assert failures == [("run.asc", "Run:10_Cond: nothing to plot: Run:10_Cond has no numbers to plot")]
    assert warnings == []
    assert [path.name for path in tmp_path.glob("*.png")] == ["run - Run_10_UV1_280nm.png"]


def test_the_plot_can_be_saved_only_as_pdf(tmp_path):
    path = write_asc(tmp_path, "uv.asc", [("UV1_280nm", "ml", "mAU")])
    plot_file(PlotConfig(x_unit="ml", plot_png=False), path, tmp_path)
    assert (tmp_path / "uv.pdf").read_bytes().startswith(b"%PDF")
    assert not (tmp_path / "uv.png").exists()


def test_the_title_of_the_plot_is_the_name_of_the_file_without_the_extension(tmp_path, monkeypatch):
    cfg = PlotConfig(x_unit="ml", plot_pdf=False, plot_cond=False, plot_grad=False, plot_frac=False)

    figure = plot_and_keep_figure(monkeypatch, cfg, "examples/HisTrap 280&254nm.asc", tmp_path)
    plt.close(figure)

    assert figure.axes[0].get_title() == "HisTrap 280&254nm"


def test_check_and_process_files_to_plot_skips_bad_file_and_reports_it(tmp_path):
    # A bad file in the folder must not stop the other files from being plotted.
    source = tmp_path / "source"
    destination = tmp_path / "destination"
    source.mkdir()
    destination.mkdir()
    # "a_" comes first, so the bad file is read before the good one.
    (source / "a_bad.txt").write_text("not a chromatography file")
    shutil.copy("examples/Desalting HiPrep.txt", source / "b_good.txt")

    failures, _ = plot_folder(PlotConfig(x_unit="ml", plot_pdf=False), source, destination)

    assert (destination / "b_good.png").exists()
    assert [name for name, _ in failures] == ["a_bad.txt"]


def test_check_and_process_files_to_plot_closes_the_figure_of_a_file_that_fails(tmp_path, monkeypatch):
    # The error comes after the figure is made: it must not stay open.
    source = tmp_path / "source"
    destination = tmp_path / "destination"
    source.mkdir()
    destination.mkdir()
    shutil.copy("examples/Desalting HiPrep.txt", source / "fails.txt")

    def fail(*args):
        raise ValueError("failed after the figure")

    monkeypatch.setattr(plotting, "save_plot", fail)
    plt.close('all')

    failures, _ = plot_folder(PlotConfig(x_unit="ml", plot_pdf=False), source, destination)

    assert failures == [("fails.txt", "failed after the figure")]
    assert plt.get_fignums() == []


def test_missing_wavelengths_are_the_chosen_ones_that_the_file_does_not_have():
    # Digits only ("254 nm" -> "254"), each one once. A wavelength turned off in the file is not missing.
    cfg = PlotConfig(wavelengths=('280', '254 nm', '254'), all_wavelengths=False)
    assert plotting.missing_wavelengths(cfg, {'280', '260'}) == ['254']
    # "Plot All Unique UV" does not choose any wavelength.
    assert plotting.missing_wavelengths(dataclasses.replace(cfg, all_wavelengths=True), {'280'}) == []


def test_plot_all_found_plots_the_wavelengths_of_the_list_of_the_window(tmp_path, monkeypatch):
    # "UV280" is in the list of the window (280): "Plot All Unique UV" plots it too.
    path = write_asc(tmp_path, "uv280.asc", [("UV280", "ml", "mAU")])
    cfg = PlotConfig(x_unit="ml", plot_pdf=False, all_wavelengths=True, plot_frac=False, plot_cond=False,
                     plot_grad=False)

    figure = plot_and_keep_figure(monkeypatch, cfg, path, tmp_path)
    plt.close(figure)

    assert len(figure.axes[0].get_lines()) == 1


def test_plot_all_uv_found_plots_the_uv_curves_with_no_wavelength(tmp_path, monkeypatch):
    # The curves found as UV only by their unit (mAU) have no wavelength: each one is plotted with its name.
    cfg = PlotConfig(x_unit="ml", plot_pdf=False, all_wavelengths=True, plot_frac=False, plot_cond=False,
                     plot_grad=False)

    figure = plot_and_keep_figure(monkeypatch, cfg, "examples/Superdex only unit.asc", tmp_path)
    plt.close(figure)

    assert [line.get_label() for line in figure.axes[0].get_lines()] == ["Untitled", "Untitled 2"]
    assert figure.axes[0].get_ylabel() == "Absorbance (mAU)"


def test_without_plot_all_uv_found_the_uv_curves_with_no_wavelength_are_not_plotted(tmp_path):
    cfg = PlotConfig(x_unit="ml", plot_pdf=False, all_wavelengths=False, plot_frac=False, plot_cond=False,
                     plot_grad=False)
    with pytest.raises(ValueError, match="nothing to plot"):
        plot_file(cfg, "examples/Superdex only unit.asc", tmp_path)


def test_absorbance_axis_label_with_one_or_more_wavelengths():
    # One curve keeps the old label; more curves use the short "Abs." with every wavelength.
    # The units are the ones of the curves (user_unit), each one once.
    labels = LABEL_TRANSLATIONS['en']
    assert absorbance_axis_label(labels, ['280'], ['mAU']) == "Absorbance 280nm (mAU)"
    assert absorbance_axis_label(labels, ['280', '260'], ['mAU', 'mAU']) == "Abs. 280/260nm (mAU)"
    assert absorbance_axis_label(labels, ['280', '260'], ['mAU', 'AU']) == "Abs. 280/260nm (mAU/AU)"
    # A curve with no wavelength ("") has no number to show.
    assert absorbance_axis_label(labels, ['280', ''], ['mAU', 'mAU']) == "Absorbance (mAU)"
    # A curve with no unit (NO_UNIT) has none to show.
    assert absorbance_axis_label(labels, ['280'], [reader.NO_UNIT]) == "Absorbance 280nm"


# The names of the absorbance curves a and b, as table_names gives them.
AB_NAMES = {"a (mAU)": ("a", "mAU"), "b (mAU)": ("b", "mAU")}


def test_plot_absorbance_draws_one_line_per_curve_with_palette_colors():
    # With more than one curve, each line gets the next palette color and its wavelength in the legend.
    data = pd.DataFrame({"a (ml)": [0, 1, 2], "a (mAU)": [1, 2, 3], "b (ml)": [0, 1, 2], "b (mAU)": [3, 2, 1]})
    curves = [('280', "a (ml)", "a (mAU)"), ('260', "b (ml)", "b (mAU)")]
    plt.figure()
    lines = plot_absorbance(PlotConfig(), data, curves, LABEL_TRANSLATIONS['en'], Axis(0, 2, 1), Axis(0, 4, 1), plt.gca(),
                            names=AB_NAMES)
    plt.close()
    assert [line.get_color() for line in lines] == ABS_COLORS[:2]
    assert [line.get_label() for line in lines] == ["280 nm", "260 nm"]


def test_plot_absorbance_with_one_curve_keeps_elution_legend():
    data = pd.DataFrame({"a (ml)": [0, 1, 2], "a (mAU)": [1, 2, 3]})
    plt.figure()
    lines = plot_absorbance(PlotConfig(), data, [('280', "a (ml)", "a (mAU)")], LABEL_TRANSLATIONS['en'], Axis(0, 2, 1), Axis(0, 4, 1),
                            plt.gca(), names=AB_NAMES)
    plt.close()
    assert [line.get_label() for line in lines] == ["Elution"]


@pytest.mark.parametrize("raw_col_names, label", [(False, "Absorbance 280nm (AU)"), (True, "a (AU)")])
def test_plot_absorbance_takes_the_unit_of_the_table_with_or_without_use_column_labels(raw_col_names, label):
    # "Use File Y Names" changes only the name: the unit is always the user_unit of the table.
    data = pd.DataFrame({"a (ml)": [0, 1, 2], "a (mAU)": [1, 2, 3]})
    plt.figure()
    plot_absorbance(PlotConfig(raw_col_names=raw_col_names), data, [('280', "a (ml)", "a (mAU)")],
                    LABEL_TRANSLATIONS['en'], Axis(0, 2, 1), Axis(0, 4, 1), plt.gca(), names={"a (mAU)": ("a", "AU")})
    label_shown = plt.gca().get_ylabel()
    plt.close()
    assert label_shown == label


@pytest.mark.parametrize("plot, column, raw_col_names, label", [
    (plot_conductivity, "c (uS/cm)", False, "Conductivity (uS/cm)"),
    (plot_conductivity, "c (uS/cm)", True, "c (uS/cm)"),
    (plot_gradient, "c (uS/cm)", False, "Gradient (uS/cm)"),
    (plot_gradient, "c (uS/cm)", True, "c (uS/cm)"),
])
def test_conductivity_and_gradient_take_the_unit_of_the_table_with_or_without_use_column_labels(
        plot, column, raw_col_names, label):
    data = pd.DataFrame({"c (ml)": [0.0, 1.0, 2.0], column: [10.0, 20.0, 30.0]})
    plt.figure()
    plot(PlotConfig(raw_col_names=raw_col_names), data, [("c (ml)", column)], LABEL_TRANSLATIONS['en'], Axis(0, 2, 1),
         Axis(0, 40, 10), plt.gca(), {column: ("c", "uS/cm")})
    label_shown = plt.gca().get_ylabel()
    plt.close()
    assert label_shown == label


def test_values_range_covers_every_curve_inside_the_x_range():
    # The y axis must fit all curves; the point at x = 9 is outside the range and ignored.
    data = pd.DataFrame({"a (ml)": [0, 1, 9], "a (mAU)": [5, 10, 999], "b (ml)": [0, 1, 9], "b (mAU)": [-2, 20, 999]})
    curves = [('280', "a (ml)", "a (mAU)"), ('260', "b (ml)", "b (mAU)")]
    assert values_range(data, curves, 0, 2) == (-2, 20)


def test_chroma_plotting_returns_the_missing_wavelength_as_a_warning(tmp_path):
    # The warnings are shown on screen at the end, not only in the terminal:
    # 260 is chosen but the file has only 280, so chroma_plotting returns that warning.
    path = write_asc(tmp_path, "only_280.asc", [("UV1_280nm", "ml", "mAU")])
    cfg = PlotConfig(x_unit="ml", plot_pdf=False, wavelengths=('260', '280'), all_wavelengths=False, plot_frac=False,
                     plot_cond=False, plot_grad=False)

    assert plot_file(cfg, path, tmp_path) == ["260 nm missing"]


def test_chroma_plotting_returns_a_warning_for_each_missing_curve(tmp_path):
    # Fractions, conductivity and gradient are chosen (the default) but the file has only absorbance.
    path = write_asc(tmp_path, "only_280.asc", [("UV1_280nm", "ml", "mAU")])

    assert plot_file(PlotConfig(x_unit="ml", plot_pdf=False), path, tmp_path) == [
        "no fraction data", "no conductivity data", "no gradient data"]


def test_check_and_process_files_to_plot_returns_the_warnings_of_each_file(tmp_path):
    # check_and_process_files_to_plot collects the warnings of every file, with the file name, for the window
    # at the end.
    source = tmp_path / "source"
    destination = tmp_path / "destination"
    source.mkdir()
    destination.mkdir()
    write_asc(source, "only_280.asc", [("UV1_280nm", "ml", "mAU")])
    cfg = PlotConfig(x_unit="ml", plot_pdf=False, wavelengths=('260', '280'), all_wavelengths=False, plot_frac=False,
                     plot_cond=False, plot_grad=False)

    failures, warnings = plot_folder(cfg, source, destination)

    assert failures == []
    assert warnings == [("only_280.asc", "260 nm missing")]


def test_histrap_example_draws_one_line_for_each_of_its_two_wavelengths(tmp_path, monkeypatch):
    cfg = PlotConfig(x_unit="ml", plot_pdf=False, wavelengths=('280', '254'), all_wavelengths=False, plot_cond=False,
                     plot_grad=False, plot_frac=False)

    figure = plot_and_keep_figure(monkeypatch, cfg, "examples/HisTrap 280&254nm.asc", tmp_path)
    plt.close(figure)

    assert len(figure.axes) == 1
    # Sorted by number, whatever the order they were chosen in.
    assert [line.get_label() for line in figure.axes[0].get_lines()] == ["254 nm", "280 nm"]
    assert figure.axes[0].get_ylabel() == "Abs. 254/280nm (mAU)"


def test_absorbance_axis_label_shows_wavelengths_not_found():
    # No chosen wavelength was plotted: the label tells which ones were not found.
    assert absorbance_axis_label(LABEL_TRANSLATIONS['en'], [], [], ['280', '260']) == "No 280/260nm found"
    assert absorbance_axis_label(LABEL_TRANSLATIONS['pt'], [], [], ['280', '260']) == "280/260nm não encontrado"


@dataclasses.dataclass
class AxesConfig(PlotConfig):
    """A PlotConfig with the curves marked in the lists of Y1, Y2 and Y3 ("<full name> (<unit>)") and the x
    column of the ones of each axis ((full_name, unit); () = none), and the Type of Y1, Y2 and Y3 ("cat" = Text
    Values), which mark_axes writes in the table."""
    y1_columns: tuple = ()
    y2_columns: tuple = ()
    y3_columns: tuple = ()
    x1_column: tuple = ()
    x2_column: tuple = ()
    x3_column: tuple = ()
    y1_type: str = "num"
    y2_type: str = "num"
    y3_type: str = "num"


def mark_axes(cfg, table):
    """Put the curves of the lists of cfg ("<full name> (<unit>)", as the files have them) in the custom y axes of the
    table (of the columns with the free x axis, else of the curves), and with the free x axis give them the x
    column of the axis, in the files that have it; return the table."""
    suffix = reader.COLUMN if cfg.free_x else reader.CURVE
    if cfg.free_x:
        table["user_x_column"] = ""
    for number in (1, 2, 3):
        for name in getattr(cfg, f"y{number}_columns", ()):
            table.loc[named(table, name, suffix), f"user_y{number}"] = True
        x_column = getattr(cfg, f"x{number}_column", ())
        if cfg.free_x and x_column:
            x_rows = table[gui_rules.named_rows(table, x_column, reader.COLUMN)]
            x_of_file = dict(zip(x_rows["file"], x_rows["column_id"]))
            x_columns = [x_of_file.get(file, "") for file in table["file"]]
            in_axis = table[f"user_y{number}"].astype(bool)
            table["user_x_column"] = table["user_x_column"].where(~in_axis, x_columns)
        if getattr(cfg, f"y{number}_type", "num") == "cat":
            table.loc[table[f"user_y{number}"], ["user_data_type", "user_draw_as"]] = ["categorical", "bar"]
    return table


def names(table, suffix=reader.CURVE):
    """"<full name> (<unit>)" of each row of the table of the curves (suffix CURVE) or of the columns (COLUMN), as
    the files have them (see mark_axes and column_key)."""
    full_names = reader.column_key(table, suffix)
    return [f"{full_name} ({unit})" for full_name, unit in zip(full_names, table["unit"])]


def named(table, name, suffix=reader.CURVE):
    """Which rows of the table of the curves (suffix CURVE) or of the columns (COLUMN) are the curve of name,
    "<full name> (<unit>)", in all its files (see named_rows)."""
    return gui_rules.named_rows(table, reader.split_column_name(name), suffix)


def window_table(cfg, folder, correct_all=False):
    """The table that the window gives to the plot for the folder: every column with the free x axis, else only the
    curves, with the user_x_unit of the x unit chosen and the names that go with it, as the window writes them (see
    write_x_units), and the units of "Use File Units" unmarked, as when the folder is chosen (see
    write_typed_units), and the curves of the custom y axes (see mark_axes), and only the curves chosen by the options
    on (see enable_by_options). correct_all: "Correct All X Units To" is marked."""
    table = reader.scan_folder(folder)[2]
    gui_rules.fill_typed_units(table, [], use_file_units=False)
    table.loc[gui_rules.text_rows(table, True), "user_selected_fractions"] = cfg.selected_fractions
    if cfg.free_x:
        return mark_axes(cfg, table)
    gui_rules.fill_x_units(table, cfg.x_unit, correct_all)
    gui_rules.fill_full_names(table)
    return reader.curves_of(enable_by_options(cfg, mark_axes(cfg, table)))


def enable_by_options(cfg, table):
    """Turn on (user_enabled) only the curves that the options of cfg choose, as the window does (see
    screen_choice_rows); return the table. In the custom mode every curve is on: the axes choose them."""
    if cfg.custom_y_axes:
        return table
    wavelengths = [re.sub(r'\D', '', wavelength) for wavelength in cfg.wavelengths]
    table["user_enabled"] = gui_rules.screen_choice_rows(table, wavelengths, cfg.all_wavelengths, cfg.plot_grad,
                                                         cfg.plot_cond, cfg.plot_frac)
    return table


def plot_file(cfg, path, destination, table=None, correct_all=False):
    """Run chroma_plotting with the table that the window makes from the folder of the file (unless given)."""
    if table is None:
        table = window_table(cfg, Path(path).parent, correct_all)
    return chroma_plotting(cfg, path, destination, table)


def plot_folder(cfg, source, destination):
    """Run check_and_process_files_to_plot with the table that the window makes from the source folder."""
    return check_and_process_files_to_plot(cfg, source, destination, window_table(cfg, source))


def plot_and_keep_figure(monkeypatch, cfg, path, destination, table=None, correct_all=False):
    """Run chroma_plotting without closing the figure, so the test can look at it."""
    close = plt.close
    monkeypatch.setattr(plt, "close", lambda *args: None)
    plot_file(cfg, path, destination, table, correct_all)
    figure = plt.gcf()
    monkeypatch.setattr(plt, "close", close)
    return figure


def test_without_the_chosen_absorbance_the_conductivity_goes_to_y1(tmp_path, monkeypatch):
    # The file has 254 nm but 280 nm was chosen: the 254 nm curve is not used, the
    # conductivity takes the left axis (Y1) and the x axis comes from it (0 to 18 ml).
    lines = [
        "10\t\t10\t",
        "Run:10_UV2_254nm\t\tRun:10_Cond\t",
        "ml\t mAU\tml\t mS/cm",
    ] + [f"{i},0\t{i * 10},0\t{i * 2},0\t15,{i}" for i in range(10)]
    path = tmp_path / "254_and_cond.asc"
    path.write_text("\n".join(lines), encoding="latin-1")
    cfg = PlotConfig(x_unit="ml", plot_pdf=False, wavelengths=('280',), all_wavelengths=False, plot_frac=False,
                     plot_grad=False)

    figure = plot_and_keep_figure(monkeypatch, cfg, path, tmp_path)
    plt.close(figure)

    assert len(figure.axes) == 1
    assert figure.axes[0].get_ylabel() == "Conductivity (mS/cm)"
    assert len(figure.axes[0].get_lines()) == 1
    assert figure.axes[0].get_xlim() == (0, 18)
    assert (tmp_path / "254_and_cond.png").exists()
    assert plot_file(cfg, path, tmp_path) == ["280 nm missing"]


def test_with_no_wavelength_chosen_only_the_other_curves_are_plotted_without_warnings(tmp_path, monkeypatch):
    # The file has 280 nm, but the user chose no wavelength: only the conductivity, on Y1. Nothing was
    # asked and left out, so there is no warning.
    path = write_asc(tmp_path, "280_and_cond.asc", [("UV1_280nm", "ml", "mAU"), ("Cond", "ml", "mS/cm")])
    cfg = PlotConfig(x_unit="ml", plot_pdf=False, wavelengths=(), all_wavelengths=False, plot_frac=False,
                     plot_grad=False)

    figure = plot_and_keep_figure(monkeypatch, cfg, path, tmp_path)
    plt.close(figure)

    assert [axes.get_ylabel() for axes in figure.axes] == ["Conductivity (mS/cm)"]
    assert plot_file(cfg, path, tmp_path) == []


def test_without_absorbance_and_conductivity_the_gradient_goes_to_y1(tmp_path, monkeypatch):
    path = write_asc(tmp_path, "254_and_grad.asc", [("UV2_254nm", "ml", "mAU"), ("Conc", "ml", "%")])
    cfg = PlotConfig(x_unit="ml", plot_pdf=False, wavelengths=('280',), all_wavelengths=False, plot_frac=False,
                     plot_cond=False)

    figure = plot_and_keep_figure(monkeypatch, cfg, path, tmp_path)
    plt.close(figure)

    assert len(figure.axes) == 1
    assert figure.axes[0].get_ylabel() == "Gradient (%)"


def test_without_absorbance_conductivity_on_y1_and_gradient_on_y2(tmp_path, monkeypatch):
    path = write_asc(tmp_path, "cond_and_grad.asc",
                     [("UV2_254nm", "ml", "mAU"), ("Cond", "ml", "mS/cm"), ("Conc", "ml", "%")])
    cfg = PlotConfig(x_unit="ml", plot_pdf=False, wavelengths=('280',), all_wavelengths=False, plot_frac=False)

    figure = plot_and_keep_figure(monkeypatch, cfg, path, tmp_path)
    plt.close(figure)

    assert [axes.get_ylabel() for axes in figure.axes] == ["Conductivity (mS/cm)", "Gradient (%)"]


def test_without_absorbance_the_fraction_bars_start_at_the_bottom_of_y1(tmp_path, monkeypatch):
    # The bars take their height from the curve on Y1, here the conductivity.
    lines = [
        "10\t\t10\t",
        "Run:10_Cond\t\tRun:10_Fraction\t",
        "ml\t mS/cm\tml\t Fraction",
    ] + [f"{i},0\t15,{i}\t{i},0\t{i}" for i in range(10)]
    path = tmp_path / "cond_and_frac.asc"
    path.write_text("\n".join(lines), encoding="latin-1")
    cfg = PlotConfig(x_unit="ml", plot_pdf=False, wavelengths=('280',), plot_grad=False)

    figure = plot_and_keep_figure(monkeypatch, cfg, path, tmp_path)
    plt.close(figure)

    y1 = figure.axes[0]
    assert y1.get_ylabel() == "Conductivity (mS/cm)"
    assert len(y1.patches) > 0
    assert all(bar.get_y() == y1.get_ylim()[0] for bar in y1.patches)


@pytest.mark.parametrize("names_all, marks_all, marks_selected, shown_names, bars", [
    (True, True, False, ["1", "2", "3"], 3),
    (False, True, False, ["2"], 3),
    (True, False, True, ["1", "2", "3"], 1),   # the names of all, the marks only of the selected one
    (False, True, True, ["2"], 4),   # the selected one again, over the others
])
def test_the_names_and_the_marks_of_the_fractions_are_chosen_apart(names_all, marks_all, marks_selected, shown_names, bars):
    data = pd.DataFrame({"x": [0.0, 1.0, 2.0], "names": ["1", "2", "3"]})
    axes = plt.figure().gca()
    cfg = PlotConfig(fraction_names_auto=names_all, frac_marks_all=marks_all, frac_marks_selected=marks_selected,
                     frac_names_selected=not names_all, selected_fractions='2')
    plot_fractions(cfg, data, "x", "names", "Fractions", Axis(0, 4, 1), Axis(0, 10, 1), axes)
    plt.close()
    assert ([text.get_text() for text in axes.texts], len(axes.patches)) == (shown_names, bars)


def test_the_selected_fractions_have_their_own_marks_and_names():
    data = pd.DataFrame({"x": [0.0, 1.0, 2.0], "names": ["1", "2", "3"]})
    axes = plt.figure().gca()
    cfg = PlotConfig(frac_marks_selected=True, selected_fractions='2', selected_draw_as="point", selected_dot_size=4,
                     selected_bar_height=0.5, selected_label_size=5, cat_label_size=3, frac_names_selected=True)
    plot_fractions(cfg, data, "x", "names", "Fractions", Axis(0, 4, 1), Axis(0, 10, 1), axes)
    plt.close()
    dots, = axes.get_lines()
    assert (dots.get_markersize(), list(dots.get_ydata())) == (pytest.approx(4), [5])
    assert {bar.get_height() for bar in axes.patches} == {2}
    assert [text.get_fontsize() for text in axes.texts] == [3, 5, 3]
    # The name is above its own mark.
    assert axes.texts[1].get_position()[1] > 5 > axes.texts[0].get_position()[1]


def test_the_selected_fractions_come_from_the_table(tmp_path, monkeypatch):
    path = write_asc(tmp_path, "uv_and_frac.asc", [("UV1_280nm", "ml", "mAU"), ("Fraction", "ml", "Fraction")])
    cfg = PlotConfig(x_unit="ml", plot_pdf=False, fraction_names_auto=False, frac_names_selected=True,
                     selected_fractions='30')
    table = window_table(cfg, tmp_path)
    table.loc[gui_rules.text_rows(table, True), "user_selected_fractions"] = "20"
    figure = plot_and_keep_figure(monkeypatch, cfg, path, tmp_path, table)
    plt.close(figure)
    assert [text.get_text() for text in figure.axes[0].texts] == ["20"]


def draw_selected_fraction(**settings):
    """The axes with only the mark of the fraction "2", 1 wide on an x axis of 4, and the width of the axes in points."""
    data = pd.DataFrame({"x": [0.0, 1.0, 2.0], "names": ["1", "2", "3"]})
    axes = plt.figure().gca()
    cfg = PlotConfig(frac_marks_all=False, frac_marks_selected=True, selected_fractions='2', **settings)
    plot_fractions(cfg, data, "x", "names", "Fractions", Axis(0, 4, 1), Axis(0, 10, 1), axes)
    axes_points = axes.get_window_extent().width * 72 / axes.figure.dpi
    plt.close()
    return axes, axes_points


def test_the_dots_and_the_line_of_the_selected_fractions_in_percentage_are_a_part_of_the_interval():
    axes, axes_points = draw_selected_fraction(selected_draw_as="point", selected_dot_size=0.5,
                                               selected_dot_percent=True)
    assert axes.get_lines()[0].get_markersize() == pytest.approx(0.5 * axes_points / 4)
    axes, axes_points = draw_selected_fraction(selected_draw_as="line", selected_line_size=0.5,
                                               selected_line_percent=True)
    assert axes.get_lines()[0].get_linewidth() == pytest.approx(0.5 * axes_points / 4)


@pytest.mark.parametrize("marks_all, bars_in_legend", [(False, 1), (True, 3)])
def test_the_selected_fractions_are_in_the_legend_without_the_marks_of_all(marks_all, bars_in_legend):
    data = pd.DataFrame({"x": [0.0, 1.0, 2.0], "names": ["1", "2", "3"]})
    axes = plt.figure().gca()
    cfg = PlotConfig(frac_marks_all=marks_all, frac_marks_selected=True, selected_fractions='2')
    bars = plot_fractions(cfg, data, "x", "names", "Fractions", Axis(0, 4, 1), Axis(0, 10, 1), axes)
    plt.close()
    assert (bars.get_label(), len(bars)) == ("Fractions", bars_in_legend)


@pytest.mark.parametrize("selected, x_values", [("2", [1, 1.5]), ("3", [2, 3])])
def test_the_line_of_one_selected_fraction_is_as_wide_as_its_bar(selected, x_values):
    # The fraction 3 is the last one, with no width: its line has the mean interval.
    data = pd.DataFrame({"x": [0.0, 1.0, 2.0], "names": ["1", "2", "3"]})
    axes = plt.figure().gca()
    cfg = PlotConfig(frac_marks_all=False, frac_marks_selected=True, selected_fractions=selected,
                     selected_draw_as="line", selected_bar_width=0.5)
    plot_fractions(cfg, data, "x", "names", "Fractions", Axis(0, 4, 1), Axis(0, 10, 1), axes)
    plt.close()
    assert list(axes.get_lines()[0].get_xdata()) == x_values


def test_the_bars_of_the_selected_fractions_are_in_percentage_or_in_points():
    axes, _ = draw_selected_fraction(selected_bar_width=0.5)
    assert axes.patches[0].get_width() == pytest.approx(0.5)
    axes, axes_points = draw_selected_fraction(selected_bar_width=10, selected_bar_percent=False)
    assert axes.patches[0].get_width() == pytest.approx(10 * 4 / axes_points)


def test_without_absorbance_the_fraction_names_are_above_the_bars_inside_y1(tmp_path, monkeypatch):
    # The conductivity on Y1 starts far from zero (here 14): the names go above the top of the bars,
    # which start at the bottom of the axis. Counted from zero, they fell outside the plot.
    lines = [
        "10\t\t10\t",
        "Run:10_Cond\t\tRun:10_Fraction\t",
        "ml\t mS/cm\tml\t Fraction",
    ] + [f"{i},0\t{15 + i},0\t{i},0\t{i}" for i in range(10)]
    path = tmp_path / "cond_far_from_zero.asc"
    path.write_text("\n".join(lines), encoding="latin-1")
    cfg = PlotConfig(x_unit="ml", plot_pdf=False, wavelengths=('280',), plot_grad=False)

    figure = plot_and_keep_figure(monkeypatch, cfg, path, tmp_path)
    plt.close(figure)

    y1 = figure.axes[0]
    y_bottom, y_top = y1.get_ylim()
    bars_top = max(bar.get_y() + bar.get_height() for bar in y1.patches)
    assert y_bottom > 10  # the base of the axis is not zero
    assert len(y1.texts) > 0
    assert all(max(bars_top, y_bottom) <= text.get_position()[1] <= y_top for text in y1.texts)


def test_fraction_name_distance_is_a_percentage_of_the_bar_height(tmp_path, monkeypatch):
    # "Name Label Distance (% Mark Height)": with 0.5, the lowest name is half of the height of a bar
    # above the top of the bars.
    lines = [
        "10\t\t10\t",
        "Run:10_Cond\t\tRun:10_Fraction\t",
        "ml\t mS/cm\tml\t Fraction",
    ] + [f"{i},0\t{15 + i},0\t{i},0\t{i}" for i in range(10)]
    path = tmp_path / "cond_far_from_zero.asc"
    path.write_text("\n".join(lines), encoding="latin-1")
    cfg = PlotConfig(x_unit="ml", plot_pdf=False, wavelengths=('280',), plot_grad=False, cat_label_distance=0.5)

    figure = plot_and_keep_figure(monkeypatch, cfg, path, tmp_path)
    plt.close(figure)

    y1 = figure.axes[0]
    bar = y1.patches[0]
    bars_top = bar.get_y() + bar.get_height()
    assert min(text.get_position()[1] for text in y1.texts) == pytest.approx(bars_top + 0.5 * bar.get_height())


def test_fraction_labels_and_axis_numbers_have_each_one_size(tmp_path, monkeypatch):
    # "Name Label Size" (cat_label_size) is only for the names of the fractions; the numbers
    # of the axes have their own size (tick_label_size).
    lines = [
        "10\t\t10\t",
        "Run:10_Cond\t\tRun:10_Fraction\t",
        "ml\t mS/cm\tml\t Fraction",
    ] + [f"{i},0\t15,{i}\t{i},0\t{i}" for i in range(10)]
    path = tmp_path / "cond_and_frac.asc"
    path.write_text("\n".join(lines), encoding="latin-1")
    cfg = PlotConfig(x_unit="ml", plot_pdf=False, wavelengths=('280',), plot_grad=False, tick_label_size=6, cat_label_size=3)

    figure = plot_and_keep_figure(monkeypatch, cfg, path, tmp_path)
    plt.close(figure)

    y1 = figure.axes[0]
    assert {text.get_fontsize() for text in y1.texts} == {3}
    assert {label.get_fontsize() for label in y1.get_xticklabels() + y1.get_yticklabels()} == {6}


def test_file_with_only_fractions_is_plotted_with_y1_from_0_to_1(tmp_path, monkeypatch):
    # No absorbance, conductivity or gradient: the bars go on Y1, from 0 to 1, and the x
    # axis follows the fractions. Typed Y limits are ignored: the fractions have no y value.
    lines = [
        "10\t",
        "Run:10_Fraction\t",
        "ml\t Fraction",
    ] + [f"{i},0\t{i}" for i in range(10)]
    path = tmp_path / "only_frac.asc"
    path.write_text("\n".join(lines), encoding="latin-1")
    cfg = PlotConfig(x_unit="ml", plot_pdf=False, wavelengths=('280',), y1_min_auto=False, y1_min=-5,
                     y1_max_auto=False, y1_max=50)

    figure = plot_and_keep_figure(monkeypatch, cfg, path, tmp_path)
    plt.close(figure)

    y1 = figure.axes[0]
    assert len(figure.axes) == 1
    assert y1.get_ylabel() == "Fractions (num)"
    assert y1.get_ylim() == (0, 1)
    assert y1.get_xlim() == (0, 9)
    assert len(y1.patches) > 0
    assert (tmp_path / "only_frac.png").exists()


def test_absorbance_axis_adds_a_margin_above_and_below():
    # 10 % above the highest value; below, 1 % of the axis range.
    axis = absorbance_axis(0, 100)
    assert axis.max == pytest.approx(110)
    assert axis.min == pytest.approx(-1.1)


def test_absorbance_axis_keeps_negative_values_inside():
    # Only negative values (a baseline below zero): the top still goes 10 % of the range above the highest one.
    axis = absorbance_axis(-10, -5)
    assert axis.max == pytest.approx(-4.5)
    assert axis.min == pytest.approx(-10.055)


@pytest.mark.parametrize("value", [0, 50])
def test_absorbance_axis_of_a_flat_curve_has_1_above_and_a_little_below_it(value):
    axis = absorbance_axis(value, value)
    assert (axis.min, axis.max) == (value - 0.1, value + 1)


def test_the_typed_limits_of_each_y_axis_apply_to_it_in_the_standard_mode(tmp_path, monkeypatch):
    # The absorbance on Y1, the gradient on Y2 and the conductivity on Y3.
    cfg = PlotConfig(x_unit="ml", plot_pdf=False, y1_min_auto=False, y1_min=-5, y1_max_auto=False, y1_max=50,
                     y2_min_auto=False, y2_min=-1, y2_max_auto=False, y2_max=99,
                     y3_min_auto=False, y3_min=10, y3_max_auto=False, y3_max=20)

    figure = plot_and_keep_figure(monkeypatch, cfg, custom_file(tmp_path), tmp_path)
    plt.close(figure)

    assert [axes.get_ylim() for axes in figure.axes] == [(-5, 50), (-1, 99), (10, 20)]


# A file whose x goes from 0 to 9 and whose absorbance goes from 0 to 90: the automatic y axis is -0.99 to 99.
@pytest.mark.parametrize("limits, message", [
    ({"x_min_auto": False, "xmin": 20}, "X min (20) is not less than the automatic X max (9)"),
    ({"x_max_auto": False, "xmax": -5}, "the automatic X min (0) is not less than X max (-5)"),
    ({"y1_min_auto": False, "y1_min": 500}, "Y1 min (500) is not less than the automatic Y1 max (99)"),
    ({"y1_max_auto": False, "y1_max": -50}, "the automatic Y1 min (-0.99) is not less than Y1 max (-50)"),
])
def test_a_typed_limit_on_the_wrong_side_of_the_automatic_one_is_not_plotted(tmp_path, limits, message):
    # The axis would be upside down: the file is not plotted, and the message goes to the report.
    path = write_asc(tmp_path, "only_280.asc", [("UV1_280nm", "ml", "mAU")])
    cfg = PlotConfig(x_unit="ml", plot_pdf=False, plot_frac=False, plot_cond=False, plot_grad=False, **limits)
    with pytest.raises(ValueError, match=re.escape(message)):
        plot_file(cfg, path, tmp_path)


@pytest.mark.parametrize("limits, message", [
    ({"x_min_auto": False, "xmin": 20}, "X min (20) is not less than the automatic X max (9)"),
    ({"y1_min_auto": False, "y1_min": 500}, "Y1 min (500) is not less than the automatic Y1 max (99)"),
])
def test_a_typed_limit_of_the_custom_axes_on_the_wrong_side_of_the_automatic_one_is_not_plotted(
        tmp_path, limits, message):
    path = write_asc(tmp_path, "only_280.asc", [("UV1_280nm", "ml", "mAU")])
    cfg = custom_config(y1_columns=tuple(names(curves_table_of(path))), **limits)
    with pytest.raises(ValueError, match=re.escape(message)):
        plot_file(cfg, path, tmp_path)


def test_automatic_y_min_of_the_absorbance_ignores_the_manual_y_max(tmp_path, monkeypatch):
    # Absorbance from 0 to 90: the automatic axis goes to 99, so its bottom margin is
    # 1 % of 99 (-0.99), even when the user typed another Y max.
    path = write_asc(tmp_path, "only_280.asc", [("UV1_280nm", "ml", "mAU")])
    cfg = PlotConfig(x_unit="ml", plot_pdf=False, y1_max_auto=False, y1_max=50)

    figure = plot_and_keep_figure(monkeypatch, cfg, path, tmp_path)
    plt.close(figure)

    assert figure.axes[0].get_ylim() == pytest.approx((-0.99, 50))


def file_data(data, curves=(), cond=(), grad=(), x_axis=Axis(0, 2, 1)):
    """FileData of a small test table."""
    return FileData(data=data, curves=list(curves), cond=list(cond), grad=list(grad), x_axis=x_axis)


def test_automatic_axis_of_the_absorbance_fits_its_values():
    # Absorbance up to 90 inside the x range: the axis goes to 99 (10 % above).
    data = pd.DataFrame({"a (ml)": [0, 1, 2], "a (mAU)": [0, 45, 90]})
    file = file_data(data, curves=[('280', "a (ml)", "a (mAU)")])
    assert automatic_axis(file, 'abs').max == pytest.approx(99)


def test_automatic_axis_of_the_absorbance_without_values_in_the_x_range_is_none():
    # The caller warns and uses 0 to 1.
    data = pd.DataFrame({"a (ml)": [0, 1, 2], "a (mAU)": [0, 45, 90]})
    file = file_data(data, curves=[('280', "a (ml)", "a (mAU)")], x_axis=Axis(5, 9, 1))
    assert automatic_axis(file, 'abs') is None


def test_automatic_axis_of_the_gradient_is_0_to_100_percent():
    assert automatic_axis(file_data(pd.DataFrame()), 'grad') == GRADIENT_AXIS


def test_automatic_axis_of_an_empty_conductivity_is_0_to_1():
    # Like the absorbance with no values: the axis is shown, empty.
    data = pd.DataFrame({"c (ml)": [0.0, 1.0, 2.0], "c (mS/cm)": [float('nan')] * 3})
    axis = automatic_axis(file_data(data, cond=[("c (ml)", "c (mS/cm)")]), 'cond')
    assert (axis.min, axis.max) == (0, 1)


def test_automatic_axis_of_a_flat_conductivity_takes_1_as_its_range():
    # Like the absorbance: a flat curve would give an axis from 5 to 5, with no ticks.
    data = pd.DataFrame({"c (ml)": [0.0, 1.0, 2.0], "c (mS/cm)": [5.0] * 3})
    axis = automatic_axis(file_data(data, cond=[("c (ml)", "c (mS/cm)")]), 'cond')
    assert axis.min == 5
    assert axis.max == pytest.approx(5.4)


def test_chroma_plotting_plots_a_file_with_an_empty_conductivity_and_warns(tmp_path):
    # The conductivity column is in the file, but has no value.
    lines = [
        "10\t\t10\t",
        "Run:10_UV1_280nm\t\tRun:10_Cond\t",
        "ml\t mAU\tml\t mS/cm",
    ] + [f"{i},0\t{i * 10},0\t{i},0\t" for i in range(10)]
    path = tmp_path / "empty_cond.asc"
    path.write_text("\n".join(lines), encoding="latin-1")

    warnings = plot_file(PlotConfig(x_unit="ml", plot_pdf=False, plot_grad=False, plot_frac=False), path, tmp_path)

    assert warnings == ["conductivity empty"]
    assert (tmp_path / "empty_cond.png").exists()


def test_automatic_axis_of_the_fractions_is_0_to_1():
    # The fractions have no y value: the axis only holds the bars.
    axis = automatic_axis(file_data(pd.DataFrame()), 'frac')
    assert (axis.min, axis.max) == (0, 1)


def test_draw_fractions_sets_the_y_label_and_draws_no_line():
    figure, axes = plt.subplots()
    draw(PlotConfig(), file_data(pd.DataFrame()), LABEL_TRANSLATIONS['pt'], 'frac', axes, Axis(0, 1, 0.2))
    plt.close(figure)
    assert axes.get_lines() == []
    assert axes.get_ylabel() == "Frações (num)"
    assert axes.get_ylim() == (0, 1)


def test_draw_puts_the_chosen_curve_on_the_given_axes():
    data = pd.DataFrame({"Cond (ml)": [0.0, 1.0, 2.0], "Cond (mS/cm)": [10.0, 20.0, 30.0]})
    file = file_data(data, cond=[("Cond (ml)", "Cond (mS/cm)")])
    file.names = {"Cond (mS/cm)": ("Cond", "mS/cm")}
    figure, current, given = two_axes()
    draw(PlotConfig(), file, LABEL_TRANSLATIONS['en'], 'cond', given, Axis(0, 40, 10))
    plt.close(figure)
    assert current.get_lines() == []
    assert given.get_ylabel() == "Conductivity (mS/cm)"


def test_elution_axis_label_uses_the_file_unit_written_as_ml_uppercase():
    # The unit is the one of the plot; only "ml" is shown as "mL", the usual spelling.
    assert elution_axis_label(LABEL_TRANSLATIONS['en'], 'ml') == "Elution (mL)"
    assert elution_axis_label(LABEL_TRANSLATIONS['en'], 'min') == "Elution (min)"
    assert elution_axis_label(LABEL_TRANSLATIONS['pt'], 'min') == "Eluição (min)"


def test_elution_axis_label_without_unit_is_only_the_name():
    # No unit (NO_UNIT): the label has no "(NaN)".
    assert elution_axis_label(LABEL_TRANSLATIONS['en'], reader.NO_UNIT) == "Elution"
    assert elution_axis_label(LABEL_TRANSLATIONS['pt'], reader.NO_UNIT) == "Eluição"


def write_asc(folder, name, curves):
    """Small old-format file; curves are (curve name, x unit, value unit)."""
    header = "\t\t".join(f"Run:10_{curve}" for curve, _, _ in curves) + "\t"
    units = "\t".join(f"{x_unit}\t {value_unit}" for _, x_unit, value_unit in curves)
    rows = ["\t".join(f"{i},0\t{i * 10},0" for _ in curves) for i in range(10)]
    path = folder / name
    path.write_text("\n".join(["10\t" * len(curves) * 2, header, units] + rows), encoding="latin-1")
    return path


@pytest.mark.parametrize("raw_col_names", [False, True])
@pytest.mark.parametrize("custom", [False, True])
def test_the_axes_have_their_default_labels_or_the_ones_of_the_user(tmp_path, monkeypatch, custom, raw_col_names):
    path = write_asc(tmp_path, "run.asc", [("UV1_280nm", "ml", "mAU"), ("UV2_254nm", "ml", "mAU"),
                                           ("Cond", "ml", "mS/cm")])
    cfg = PlotConfig(x_unit="ml", plot_pdf=False, raw_col_names=raw_col_names, custom_y_axes=custom)
    table = window_table(PlotConfig(x_unit="ml"), tmp_path)
    table["user_y1"], table["user_y2"] = table["user_kind"] == "UV", table["user_kind"] == "Cond"

    def labels():
        figure = plot_and_keep_figure(monkeypatch, cfg, path, tmp_path, table)
        plt.close(figure)
        return [figure.axes[0].get_xlabel(), *(axes.get_ylabel() for axes in figure.axes)]

    assert labels() == plotting.default_labels(cfg, table, "run.asc")[:3]
    table[["user_x_label", "user_y2_label"]] = ["My x", "My y2"]
    assert labels() == ["My x", plotting.default_labels(cfg, table, "run.asc")[1], "My y2"]


@pytest.mark.parametrize("custom, free_x", [(False, False), (True, False), (True, True)])
def test_join_files_makes_one_plot_with_the_curves_of_all_the_files(tmp_path, monkeypatch, custom, free_x):
    source, destination = tmp_path / "source", tmp_path / "destination"
    source.mkdir()
    destination.mkdir()
    for name in ("a.asc", "b.asc"):
        write_asc(source, name, [("UV1_280nm", "ml", "mAU"), ("Cond", "ml", "mS/cm")])
    table = reader.scan_folder(source)[2]
    table["user_y1"] = table["column_id"] == "B"
    table = table if free_x else reader.curves_of(table)
    drawn = []
    save_plot = plotting.save_plot

    def keep_legend(cfg, legend_items, *args):
        drawn.append(([item.get_label()[:3] for item in legend_items], plt.gcf().axes[0].get_ylabel()))
        save_plot(cfg, legend_items, *args)

    monkeypatch.setattr(plotting, "save_plot", keep_legend)
    cfg = PlotConfig(x_unit="ml", plot_pdf=False, join_files=True, custom_y_axes=custom, free_x=free_x)
    y_label = plotting.default_labels(cfg, table, "a.asc")[1]
    assert check_and_process_files_to_plot(cfg, source, destination, table) == ([], [("source", "no fraction data"),
                                                                                     ("source", "no gradient data")]
                                                                                if not custom else [])
    assert drawn == [(["a: ", "b: "] * (1 if custom else 2), y_label)]
    assert [path.name for path in destination.iterdir()] == ["source.png"]


NO_AXES = ["", "", "", ""]


@pytest.mark.parametrize("kinds, units, user_axes, y_labels", [
    # Only curves with no type: an axis for each unit; the ones of the same unit are together.
    (["", "", "", ""], ["a", "b", "a", "b"], NO_AXES, ["C1 / C3 (a)", "C2 / C4 (b)"]),
    # With no axis left, on the third one.
    (["", "", "", ""], ["a", "b", "c", "d"], NO_AXES, ["C1 (a)", "C2 (b)", "C3 (c) / C4 (d)"]),
    # After the ones with a type; the fractions have no axis with them.
    (["", "UV", "Cond", ""], ["a", "mAU", "mS", "d"], NO_AXES,
     ["Absorbance (mAU)", "Conductivity (mS)", "C1 (a) / C4 (d)"]),
    (["", "Fraction", "UV_extra", ""], ["a", "num", "a", "a"], NO_AXES, ["C1 / C3 / C4 (a)"]),
    # On the axis that the user chose: with another curve, with no curve left on the second one, or of the same type.
    (["", "UV", "Cond", ""], ["a", "mAU", "mS", "d"], ["Y1", "", "Y3", "Y3"],
     ["Absorbance (mAU) / C1 (a)", "Conductivity (mS) / C4 (d)"]),
    (["", "", "", ""], ["a", "a", "a", "a"], ["", "Y2", "Y2", "Y3"], ["C1 (a)", "C2 / C3 (a)", "C4 (a)"]),
    # The fractions have no axis only for them while there are other curves.
    (["", "Fraction", "", ""], ["a", "num", "a", "a"], ["", "Y3", "", ""], ["C1 / C3 / C4 (a)"]),
    # A curve on two axes.
    (["", "UV", "Cond", ""], ["a", "mAU", "mS", "d"], ["Y1", "Y1 Y2", "Y3", "Y3"],
     ["Absorbance (mAU) / C1 (a)", "Absorbance (mAU)", "Conductivity (mS) / C4 (d)"]),
])
def test_each_curve_is_on_its_y_axis_or_on_the_one_that_the_user_chose(tmp_path, monkeypatch, kinds, units, user_axes,
                                                                       y_labels):
    path = write_asc(tmp_path, "run.asc", [(f"C{number}", "ml", "mAU") for number in (1, 2, 3, 4)])
    table = reader.curves_of(reader.scan_folder(tmp_path)[2])
    table = table.assign(user_kind=kinds, user_unit=units, user_wavelength="",
                         user_full_name_curve=["C1", "C2", "C3", "C4"],
                         **{f"user_y{number}": [f"Y{number}" in axes for axes in user_axes] for number in (1, 2, 3)})
    cfg = PlotConfig(x_unit="ml", plot_pdf=False, plot_frac=False, plot_cond=False, plot_grad=False)
    figure = plot_and_keep_figure(monkeypatch, cfg, path, tmp_path, table)
    plt.close(figure)
    assert [axes.get_ylabel() for axes in figure.axes] == y_labels
    assert [label for label in plotting.default_labels(cfg, table, "run.asc")[1:] if label] == y_labels
    assert plot_file(cfg, path, tmp_path, table) == []


def test_no_curve_message_gives_the_warnings_of_the_file_as_the_reason():
    assert no_curve_message(["280 nm is in min, not ml", "no fraction data"]) == \
        "nothing to plot: 280 nm is in min, not ml; no fraction data"


def test_no_curve_message_without_warnings_is_only_nothing_to_plot():
    assert no_curve_message([]) == "nothing to plot"


FREE_X_COLUMNS = ["Time (min)", "UV (mAU)", "Cond (mS/cm)", "pH (pH)"]


def test_find_free_x_pairs_gives_the_pairs_with_the_two_columns_in_the_file():
    warnings = []
    pairs = [("Time (min)", "UV (mAU)"), ("Cond (mS/cm)", "pH (pH)")]
    assert plotting.find_free_x_pairs(pairs, FREE_X_COLUMNS, warnings.append, {}) == pairs
    # An axis with no column: nothing to plot there, and nothing to warn.
    assert plotting.find_free_x_pairs([], FREE_X_COLUMNS, warnings.append, {}) == []
    assert warnings == []


def test_find_free_x_pairs_leave_out_the_ones_with_a_column_that_is_not_in_the_file():
    warnings = []
    # Each column is in the warnings once, by its label if it has one.
    pairs = [("E", "UV (mAU)"), ("E", "pH (pH)"), ("Time (min)", "Temp (C)"), ("Time (min)", "UV (mAU)")]
    assert plotting.find_free_x_pairs(pairs, FREE_X_COLUMNS, warnings.append, {"E": "Volume (ml)"}) == [
        ("Time (min)", "UV (mAU)")]
    assert warnings == ["Volume (ml) missing", "Temp (C) missing"]


@pytest.mark.parametrize("names_and_units, label", [
    ([("Time", "min"), ("Volume", "ml")], "Time / Volume (min/ml)"),
    ([("Time", "min"), ("Time", "min")], "Time (min)"),   # each name and unit once
    ([("Col A", "NaN")], "Col A"),   # no unit to show
])
def test_free_x_axis_label_joins_the_names_and_the_units_of_the_x_columns(names_and_units, label):
    assert plotting.free_x_axis_label(names_and_units) == label


def free_x_file(folder):
    """File with the x axis only in the 1st column (Time, min) and the others values."""
    rows = [[f"{i},0", f"{i * 10},0", f"{i * 2},0", f"{20 + i},0"] for i in range(10)]
    lines = ["Time\tUV\tCond\tTemp", "min\tmAU\tmS/cm\tC"] + ["\t".join(row) for row in rows]
    path = folder / "free_x.asc"
    path.write_text("\n".join(lines), encoding="latin-1")
    return path


@pytest.mark.parametrize("unit_changes", [
    {},
    # The changes of the unit of the x axis are not used: every column keeps its name and its values.
    {"x_unit": "min", "convert_x_unit": True, "conversion_factor": 0.5},
    {"x_unit": "ml"},
])
def test_free_x_plots_each_y_column_against_the_x_column_of_its_pair(tmp_path, monkeypatch, unit_changes):
    # The columns chosen are the full names and the units of the table of the columns (see column_key): all the words
    # of the header of an x axis column (Time, Cond), the full name of the curve of a value column (UV, Temp).
    cfg = custom_config(free_x=True, x1_column=("Time min", "min"), y1_columns=("UV (mAU)",),
                        x2_column=("Time min", "min"), y2_columns=("Cond mS/cm (mS/cm)", "Temp (C)"), **unit_changes)
    path = free_x_file(tmp_path)
    figure = plot_and_keep_figure(monkeypatch, cfg, path, tmp_path, mark_axes(cfg, columns_table_of(path)))
    plt.close(figure)

    y1, y2 = figure.axes
    assert y1.get_xlabel() == "Time (min)"
    assert [y1.get_ylabel(), y2.get_ylabel()] == ["UV (mAU)", "Cond / Temp (mS/cm/C)"]
    assert [line.get_label() for line in y2.get_lines()] == ["Cond", "Temp"]
    uv, = y1.get_lines()
    assert list(uv.get_xdata()) == list(range(10))
    assert list(uv.get_ydata()) == [i * 10 for i in range(10)]


def test_free_x_finds_a_column_with_no_unit_by_its_name_in_the_lists(tmp_path, monkeypatch):
    # The table names a column with no unit with NO_UNIT ("Level (NaN)"); the plot shows the unit of the x axis.
    rows = [[f"{i},0", f"{i * 10},0", f"{i * 3},0"] for i in range(10)]
    path = tmp_path / "no_unit.asc"
    path.write_text("\n".join(["Time\tUV\tLevel", "min\tmAU\t"] + ["\t".join(row) for row in rows]), encoding="latin-1")
    cfg = custom_config(free_x=True, x_unit="ml", x1_column=("Level", "NaN"), y1_columns=("UV (mAU)",),
                        x2_column=("Time min", "min"), y2_columns=("Level (NaN)",))
    figure = plot_and_keep_figure(monkeypatch, cfg, path, tmp_path, mark_axes(cfg, columns_table_of(path)))
    plt.close(figure)

    y1, y2 = figure.axes
    assert y1.get_xlabel() == "Level / Time (ml/min)"
    assert [y1.get_ylabel(), y2.get_ylabel()] == ["UV (mAU)", "Level (ml)"]


def test_free_x_names_the_x_columns_by_the_user_unit_of_the_table(tmp_path, monkeypatch):
    # The x axis reads the user_unit too: a column used as x and as y has one unit.
    cfg = custom_config(free_x=True, x1_column=("Time min", "min"), y1_columns=("UV (mAU)",))
    path = free_x_file(tmp_path)
    table = mark_axes(cfg, columns_table_of(path))
    table.loc[named(table, "Time min (min)", reader.COLUMN), "user_unit"] = "h"
    figure = plot_and_keep_figure(monkeypatch, cfg, path, tmp_path, table)
    plt.close(figure)

    assert figure.axes[0].get_xlabel() == "Time (h)"


def test_free_x_takes_the_x_column_of_each_file_from_the_table(tmp_path, monkeypatch):
    # The UV is against Time, but in this file the user chose Cond (user_x_column): the plot takes Cond.
    cfg = custom_config(free_x=True, x1_column=("Time min", "min"), y1_columns=("UV (mAU)",))
    path = free_x_file(tmp_path)
    table = mark_axes(cfg, columns_table_of(path))
    table.loc[named(table, "UV (mAU)", reader.COLUMN), "user_x_column"] = "C"
    figure = plot_and_keep_figure(monkeypatch, cfg, path, tmp_path, table)
    plt.close(figure)

    assert figure.axes[0].get_xlabel() == "Cond (mS/cm)"


def test_column_labels_of_the_columns_name_a_value_column_by_the_full_name_of_its_curve():
    # For the warnings. The header of a value column can be only its unit ("mAU"): it is named by the full name of its
    # curve (see column_key), and an x axis column by its header.
    rows = [("a.asc", "", "UV 280", "ml", "UV 280 ml", "", "A", "", "", "", False),
            ("a.asc", "UV 280", "Col B", "mAU", "mAU", "UV 280 ml", "B", "UV", "280", "ml", True)]
    table = reader.make_table(rows, ["column_id"])
    assert plotting.column_labels(table, "a.asc", reader.COLUMN) == {"A": "UV 280 ml (ml)", "B": "UV 280 ml (mAU)"}


def test_a_row_turned_off_is_not_used_in_any_axis():
    # user_enabled False ("Enable" of Manual Edit): the row is left out of the y axes and of the x axes.
    table = reader.make_table([("a.asc", "", "Time", "min", "Time", "", "A", "", "", "", False),
                               ("a.asc", "UV", "UV", "mAU", "UV", "UV", "B", "UV", "", "min", True)], ["column_id"])
    table["user_y1"] = [False, True]
    assert plotting.free_x_pairs(table, "a.asc", 1) == [("A", "B")]
    # Only the x column is off: the curve has none.
    table["user_enabled"] = [False, True]
    assert plotting.free_x_pairs(table, "a.asc", 1) == [("", "B")]
    table["user_enabled"] = False
    assert plotting.axis_columns(table, "a.asc", 1) == []
    # The standard mode: the curves by kind.
    assert list(plotting.file_curves(table, "a.asc", ["A", "B"], "min")) == []


def test_free_name_and_unit_reads_the_user_unit_of_the_row():
    # The user_unit starts as the unit of the files; a typed unit replaces it.
    table = reader.make_table([("a.asc", "", "Cond", "mS/cm", "Cond", "", "B", "", "", "", False),
                               ("a.asc", "", "UV", "mAU", "UV", "", "D", "", "", "", False)], ["name_column"])
    table.loc[named(table, "UV (mAU)", reader.COLUMN), "user_unit"] = "AU"
    assert plotting.free_name_and_unit(PlotConfig(), table, "a.asc", "B") == ("Cond", "mS/cm")
    assert plotting.free_name_and_unit(PlotConfig(), table, "a.asc", "D") == ("UV", "AU")


def test_free_name_and_unit_reads_the_user_full_name_column_of_the_row():
    # The name is the one of the table (e.g. edited), not the name of the files.
    table = reader.make_table([("a.asc", "", "UV", "mAU", "UV", "", "D", "", "", "", False)], ["name_column"])
    table["user_full_name_column"] = "My UV"
    assert plotting.free_name_and_unit(PlotConfig(), table, "a.asc", "D") == ("My UV", "mAU")


def edited_curves_table():
    """Table of the curves of a.asc: a UV 280 that the user made Cond, a curve with no kind that the user made
    Fraction, a Cond that the user left with no kind ("") and a UV 254 whose wavelength the user erased."""
    rows = [("a.asc", "UV 1_280", "UV 1_280", "mAU", "mAU", "UV 1_280", "B", "UV", "280", "ml", True),
            ("a.asc", "Frac", "Frac", "num", "num", "Frac", "D", "", "", "ml", True),
            ("a.asc", "Cond", "Cond", "mS/cm", "mS/cm", "Cond", "F", "Cond", "", "ml", True),
            ("a.asc", "UV 1_254", "UV 1_254", "mAU", "mAU", "UV 1_254", "H", "UV", "254", "ml", True)]
    table = reader.make_table(rows, ["name_curve"])
    edits = {"UV 1_280 (mAU)": ("Cond", ""), "Frac (num)": ("Fraction", ""), "Cond (mS/cm)": ("", ""),
             "UV 1_254 (mAU)": ("UV", "")}
    for name, (kind, wavelength) in edits.items():
        table.loc[named(table, name), ["user_kind", "user_wavelength"]] = [kind, wavelength]
    return table


# The columns of a.asc of edited_curves_table, as the reading with column_ids gives them.
EDITED_COLUMNS = ["A", "B", "C", "D", "E", "F", "G", "H"]


def test_file_curves_gives_every_curve_of_the_file_with_the_kind_of_the_user():
    # The kind of the files does not count.
    curves = plotting.file_curves(edited_curves_table(), "a.asc", EDITED_COLUMNS, "ml")
    assert {(row.user_kind, curve) for row, curve in curves} == {
        ("Cond", ("A", "B", "ml")), ("Fraction", ("C", "D", "ml")), ("", ("E", "F", "ml")), ("UV", ("G", "H", "ml"))}


def test_table_names_gives_the_user_full_name_and_the_user_unit_of_each_curve_of_the_file():
    table = reader.make_table([("a.asc", "UV", "UV", "mAU", "mAU", "UV x", "B", "UV", "", "ml", True),
                               ("b.asc", "UV", "UV", "mAU", "mAU", "UV x", "B", "UV", "", "ml", True)], ["file"])
    table.loc[table["file"] == "a.asc", ["user_full_name_curve", "user_unit"]] = ["My UV", "AU"]
    assert plotting.table_names(table, "a.asc") == {"B": ("My UV", "AU")}


def test_free_x_with_none_of_the_chosen_columns_in_the_file_is_an_error(tmp_path):
    cfg = custom_config(free_x=True, x1_column=("Volume", "ml"), y1_columns=("UV (mAU)",))
    path = free_x_file(tmp_path)
    with pytest.raises(ValueError, match="none of the chosen columns"):
        chroma_plotting(cfg, path, tmp_path, mark_axes(cfg, columns_table_of(path)))


def test_find_free_x_pairs_warn_of_a_y_column_with_no_x_column():
    warnings = []
    assert plotting.find_free_x_pairs([("", "B")], ["A", "B"], warnings.append, {"B": "UV (mAU)"}) == []
    assert warnings == ["no x column for UV (mAU)"]


def test_a_file_with_only_the_254_nm_in_min_and_the_280_nm_in_ml_asked_says_why_nothing_is_plotted(tmp_path):
    # The 254 nm is not asked for, so it is ignored; the 280 nm is not in the file in any unit.
    path = write_asc(tmp_path, "only_254_in_min.asc", [("UV1_254nm", "min", "mAU")])
    cfg = PlotConfig(x_unit="ml", plot_pdf=False, wavelengths=('280',), all_wavelengths=False)

    with pytest.raises(ValueError) as error:
        plot_file(cfg, path, tmp_path)

    assert str(error.value) == ("nothing to plot: 280 nm missing; no fraction data; no conductivity data; "
                                "no gradient data")


def test_without_a_master_unit_a_file_in_minutes_is_not_plotted(tmp_path):
    # The unit of the plot is the one of the config, never searched in the file: with none (""),
    # the plot has no unit (NaN), so the curve in min is not found and there is nothing to plot.
    path = write_asc(tmp_path, "minutes.asc", [("UV1_280nm", "min", "mAU")])

    with pytest.raises(ValueError, match="nothing to plot"):
        plot_file(PlotConfig(plot_pdf=False), path, tmp_path)
    assert not (tmp_path / "minutes.png").exists()


def test_curve_in_another_unit_is_skipped(tmp_path, monkeypatch):
    # UV in ml and conductivity in min cannot share the x axis: only the UV is plotted.
    path = write_asc(tmp_path, "mixed.asc", [("UV1_280nm", "ml", "mAU"), ("Cond", "min", "mS/cm")])

    figure = plot_and_keep_figure(monkeypatch, PlotConfig(x_unit="ml", plot_pdf=False, plot_cond=True), path, tmp_path)
    plt.close(figure)

    assert len(figure.axes) == 1  # no conductivity axis
    assert figure.axes[0].get_xlabel() == "Elution (mL)"


def test_wavelength_in_another_unit_is_warned_as_such_not_as_missing(tmp_path):
    # 280 nm is in ml and 254 nm in min: the plot is in ml, so 254 nm is skipped, but the
    # warning says it is in another unit; "254 nm missing" would be wrong, it is in the file.
    path = write_asc(tmp_path, "ml_and_min.asc", [("UV1_280nm", "ml", "mAU"), ("UV2_254nm", "min", "mAU")])
    cfg = PlotConfig(x_unit="ml", plot_pdf=False, wavelengths=('280', '254'), plot_frac=False, plot_cond=False, plot_grad=False)

    assert plot_file(cfg, path, tmp_path) == ["254 nm is in min, not ml"]


@pytest.mark.parametrize("curve_name, option, expected", [
    ("Cond", "plot_cond", "conductivity is in min, not ml"),
    ("Conc", "plot_grad", "gradient is in min, not ml"),
    ("Fractions", "plot_frac", "fraction is in min, not ml"),
])
def test_curve_in_another_unit_is_warned_as_such_not_as_missing(tmp_path, curve_name, option, expected):
    # The plot is in ml (x_unit), as the UV; the other curve is in min and is skipped, but the
    # warning says it is in another unit: "no ... data" would be wrong, it is in the file.
    path = write_asc(tmp_path, "ml_and_min.asc", [("UV1_280nm", "ml", "mAU"), (curve_name, "min", "mS/cm")])
    options = {"plot_frac": False, "plot_cond": False, "plot_grad": False, option: True}
    cfg = PlotConfig(x_unit="ml", plot_pdf=False, wavelengths=('280',), **options)

    assert plot_file(cfg, path, tmp_path) == [expected]


def test_x_unit_of_the_config_is_the_unit_of_the_plot_even_if_the_first_curve_is_in_another(tmp_path):
    # The first curve (280 nm) is in ml, but with x_unit "min" the plot is in min:
    # the 280 nm curve is the one that is skipped, and the warning says so.
    path = write_asc(tmp_path, "ml_and_min.asc", [("UV1_280nm", "ml", "mAU"), ("UV2_254nm", "min", "mAU")])
    cfg = PlotConfig(plot_pdf=False, wavelengths=('280', '254'), plot_frac=False, plot_cond=False, plot_grad=False, x_unit="min")

    assert plot_file(cfg, path, tmp_path) == ["280 nm is in ml, not min"]


def test_correct_all_x_replaces_the_unit_that_the_files_have(tmp_path, monkeypatch):
    # The file says "ml" but the user knows it is in "min": the typed unit replaces the one read.
    path = write_asc(tmp_path, "wrong_unit.asc", [("UV1_280nm", "ml", "mAU")])
    cfg = PlotConfig(plot_pdf=False, plot_frac=False, plot_cond=False, plot_grad=False, x_unit="min")
    # Without Correct All X, the curve in "ml" does not fit the unit "min" of the plot: nothing to plot.
    with pytest.raises(ValueError, match="nothing to plot: 280 nm is in ml, not min"):
        plot_file(cfg, path, tmp_path)

    figure = plot_and_keep_figure(monkeypatch, cfg, path, tmp_path, correct_all=True)
    plt.close(figure)
    assert figure.axes[0].get_xlabel() == "Elution (min)"
    assert len(figure.axes[0].get_lines()) == 1


def curves_table_of(path):
    """The curves of the table that the window makes from the folder of the file."""
    return reader.curves_of(reader.scan_folder(path.parent)[2])


def columns_table_of(path):
    """The table that the window makes from the folder of the file, with every column."""
    return reader.scan_folder(path.parent)[2]


def test_custom_y_axes_with_the_table_find_the_curve_by_its_full_name_and_name_it_by_the_table(tmp_path,
                                                                                               monkeypatch):
    path = write_asc(tmp_path, "in_ml.asc", [("UV1_280nm", "ml", "mAU")])
    table = curves_table_of(path)
    assert names(table) == ["Run:10_UV1_280nm ml (mAU)"]
    cfg = custom_config(y1_columns=tuple(names(table)))

    figure = plot_and_keep_figure(monkeypatch, cfg, path, tmp_path, mark_axes(cfg, table))
    plt.close(figure)

    assert [line.get_label() for line in figure.axes[0].get_lines()] == ["Run:10_UV1_280nm"]
    assert figure.axes[0].get_ylabel() == "Run:10_UV1_280nm (mAU)"


def test_custom_y_axes_name_the_curve_by_the_user_full_name_curve_of_the_table(tmp_path, monkeypatch):
    # A name edited in "Manual Edit" is the one of the plot.
    path = write_asc(tmp_path, "in_ml.asc", [("UV1_280nm", "ml", "mAU")])
    table = curves_table_of(path)
    table["user_full_name_curve"] = "My UV"
    cfg = custom_config(y1_columns=tuple(names(table)))

    figure = plot_and_keep_figure(monkeypatch, cfg, path, tmp_path, mark_axes(cfg, table))
    plt.close(figure)

    assert [line.get_label() for line in figure.axes[0].get_lines()] == ["My UV"]


def test_the_standard_plot_draws_the_curves_on_whatever_the_options(tmp_path, monkeypatch):
    # Only 280 nm is picked, but Manual Edit turned the 254 on and the 280 off: only the 254 is plotted.
    path = write_asc(tmp_path, "two_uv.asc", [("UV1_280nm", "ml", "mAU"), ("UV2_254nm", "ml", "mAU")])
    cfg = PlotConfig(plot_pdf=False, plot_frac=False, plot_cond=False, plot_grad=False, x_unit="ml",
                     wavelengths=('280',), all_wavelengths=False)
    table = window_table(cfg, tmp_path)
    table["user_enabled"] = table["user_wavelength"] == "254"

    figure = plot_and_keep_figure(monkeypatch, cfg, path, tmp_path, table)
    plt.close(figure)

    assert figure.axes[0].get_ylabel() == "Absorbance 254nm (mAU)"
    # The 280 is off, not missing.
    assert plot_file(cfg, path, tmp_path, table) == []


def test_custom_y_axes_use_the_user_unit_of_the_table(tmp_path, monkeypatch):
    path = write_asc(tmp_path, "in_ml.asc", [("UV1_280nm", "ml", "mAU")])
    table = curves_table_of(path)
    table["user_unit"] = "AU"
    cfg = custom_config(y1_columns=tuple(names(table)))

    figure = plot_and_keep_figure(monkeypatch, cfg, path, tmp_path, mark_axes(cfg, table))
    plt.close(figure)

    assert figure.axes[0].get_ylabel() == "Run:10_UV1_280nm (AU)"


@pytest.mark.parametrize("x_unit, expected", [
    ("min", "Run:10_UV1_280nm ml"),   # another unit: the word of the unit found stays in the name
    ("ml", "Run:10_UV1_280nm"),       # the same unit: the name is not changed
])
def test_correct_all_x_with_the_table_names_the_curve_by_its_full_name_only_with_another_unit(
        tmp_path, monkeypatch, x_unit, expected):
    # The table is the one of the window, with the user_x_unit of Correct All X.
    path = write_asc(tmp_path, "in_ml.asc", [("UV1_280nm", "ml", "mAU")])
    cfg = custom_config(x_unit=x_unit, y1_columns=tuple(names(curves_table_of(path))))

    figure = plot_and_keep_figure(monkeypatch, cfg, path, tmp_path, correct_all=True)
    plt.close(figure)

    assert [line.get_label() for line in figure.axes[0].get_lines()] == [expected]


def test_custom_y_axes_convert_from_the_user_x_unit_of_the_table(tmp_path, monkeypatch):
    # The file says "ml", but Correct All X says "min" (user_x_unit): the curve is converted from min to s, with
    # 2 s/min, so 9 (min) are 18 s.
    path = write_asc(tmp_path, "in_ml.asc", [("UV1_280nm", "ml", "mAU")])
    table = curves_table_of(path)
    table["user_x_unit"] = "min"
    cfg = custom_config(x_unit="min", convert_x_unit=True, convert_to_unit="s", conversion_factor=2,
                        y1_columns=tuple(names(table)))

    figure = plot_and_keep_figure(monkeypatch, cfg, path, tmp_path, mark_axes(cfg, table))
    plt.close(figure)

    assert figure.axes[0].get_xlabel() == "Elution (s)"
    assert figure.axes[0].get_lines()[0].get_xdata().max() == pytest.approx(18.0)


def test_conversion_of_the_x_unit_multiplies_the_x_axis_by_the_factor(tmp_path, monkeypatch):
    # The files are in "ml" (x_unit); they are plotted in "min" with 2 min/ml: 9 ml are 18 min.
    path = write_asc(tmp_path, "in_ml.asc", [("UV1_280nm", "ml", "mAU")])
    cfg = PlotConfig(plot_pdf=False, plot_frac=False, plot_cond=False, plot_grad=False, x_unit="ml",
                     convert_x_unit=True, convert_to_unit="min", conversion_factor=2)

    figure = plot_and_keep_figure(monkeypatch, cfg, path, tmp_path)
    plt.close(figure)

    line = figure.axes[0].get_lines()[0]
    assert figure.axes[0].get_xlabel() == "Elution (min)"
    assert line.get_xdata().max() == pytest.approx(18.0)


def test_conversion_of_the_x_unit_keeps_a_file_that_is_already_in_the_unit_to_convert_to(tmp_path, monkeypatch):
    path = write_asc(tmp_path, "in_min.asc", [("UV1_280nm", "min", "mAU")])
    cfg = PlotConfig(plot_pdf=False, plot_frac=False, plot_cond=False, plot_grad=False, x_unit="ml",
                     convert_x_unit=True, convert_to_unit="min", conversion_factor=0.5)

    figure = plot_and_keep_figure(monkeypatch, cfg, path, tmp_path)
    plt.close(figure)

    assert figure.axes[0].get_lines()[0].get_xdata().max() == pytest.approx(9.0)


def test_conversion_of_the_x_unit_starts_from_the_user_x_unit_of_the_table(tmp_path, monkeypatch):
    # The file says "ml", but Correct All X says "min" (user_x_unit): the curve is converted from min to s, with
    # 2 s/min, so 9 (min) are 18 s.
    path = write_asc(tmp_path, "in_ml.asc", [("UV1_280nm", "ml", "mAU")])
    table = curves_table_of(path)
    table["user_x_unit"] = "min"
    cfg = PlotConfig(plot_pdf=False, plot_frac=False, plot_cond=False, plot_grad=False, x_unit="min",
                     convert_x_unit=True, convert_to_unit="s", conversion_factor=2)

    figure = plot_and_keep_figure(monkeypatch, cfg, path, tmp_path, table)
    plt.close(figure)

    assert figure.axes[0].get_xlabel() == "Elution (s)"
    assert figure.axes[0].get_lines()[0].get_xdata().max() == pytest.approx(18.0)


def test_conversion_of_the_x_unit_skips_a_file_in_another_unit(tmp_path):
    path = write_asc(tmp_path, "in_cv.asc", [("UV1_280nm", "ml", "mAU"), ("UV2_254nm", "CV", "mAU")])
    cfg = PlotConfig(plot_pdf=False, wavelengths=('280', '254'), plot_frac=False, plot_cond=False, plot_grad=False,
                     x_unit="ml", convert_x_unit=True, convert_to_unit="min", conversion_factor=0.5)

    assert plot_file(cfg, path, tmp_path) == ["254 nm is in CV, not min"]


# A factor of zero would make every x value 0.
@pytest.mark.parametrize("factor", [0, -0.5, float("inf")])
def test_settings_problem_is_the_conversion_factor_that_is_not_greater_than_zero(factor):
    assert "greater than zero" in settings_problem(PlotConfig(x_unit="ml", convert_x_unit=True, conversion_factor=factor))


@pytest.mark.parametrize("x_unit, convert_to_unit", [("NaN", "min"), ("ml", "NaN")])
def test_settings_problem_is_converting_from_or_to_no_unit(x_unit, convert_to_unit):
    # "NaN" means no unit: there is nothing to convert from or to.
    cfg = PlotConfig(x_unit=x_unit, convert_x_unit=True, convert_to_unit=convert_to_unit, conversion_factor=0.5)
    assert "NaN" in settings_problem(cfg)


def test_settings_problem_is_none_with_a_good_factor_or_without_conversion():
    assert settings_problem(PlotConfig(x_unit="ml", convert_x_unit=True, conversion_factor=0.5)) is None
    # With the conversion off the factor does not matter.
    assert settings_problem(PlotConfig(x_unit="ml", convert_x_unit=False, conversion_factor=-1)) is None


def test_check_and_process_files_to_plot_plots_nothing_when_the_conversion_factor_is_not_valid(tmp_path):
    source = tmp_path / "source"
    source.mkdir()
    write_asc(source, "in_ml.asc", [("UV1_280nm", "ml", "mAU")])
    cfg = PlotConfig(plot_pdf=False, x_unit="ml", convert_x_unit=True, conversion_factor=-1)

    failures, warnings = plot_folder(cfg, source, tmp_path)

    assert failures == [("Settings", "the conversion factor must be greater than zero")]
    assert warnings == []
    assert not list(tmp_path.glob("*.png"))


def test_x_unit_of_the_config_is_the_unit_of_a_file_without_unit(tmp_path, monkeypatch):
    # An old export with no units line: the unit is the one of the config, not always "ml".
    lines = ["10\t\t10\t", "Run:10_UV1_280nm\t\tRun:10_Cond\t"] + [f"{i},0\t{i * 10},0\t{i},0\t15,{i}" for i in range(1, 11)]
    path = tmp_path / "no_units.asc"
    path.write_text("\n".join(lines), encoding="latin-1")

    figure = plot_and_keep_figure(monkeypatch, PlotConfig(plot_pdf=False, plot_frac=False, x_unit="min"), path, tmp_path)
    plt.close(figure)
    assert figure.axes[0].get_xlabel() == "Elution (min)"

    # No unit chosen and none in the file: the plot goes without unit, and the label shows none.
    figure = plot_and_keep_figure(monkeypatch, PlotConfig(plot_pdf=False, plot_frac=False), path, tmp_path)
    plt.close(figure)
    assert figure.axes[0].get_xlabel() == "Elution"


def test_empty_wavelength_column_is_warned_as_empty_and_still_plotted(tmp_path, monkeypatch):
    # The 280 nm column is in the file but has no values: the warning says "empty" (not
    # "in the given range") and the empty curve stays on the plot, so the user sees it is there.
    lines = ["10\t", "Run:10_UV1_280nm\t", "ml\t mAU"] + [f"{i},0\t" for i in range(10)]
    path = tmp_path / "empty_280.asc"
    path.write_text("\n".join(lines), encoding="latin-1")
    cfg = PlotConfig(x_unit="ml", plot_pdf=False, wavelengths=('280',), plot_frac=False, plot_cond=False, plot_grad=False)

    figure = plot_and_keep_figure(monkeypatch, cfg, path, tmp_path)
    plt.close(figure)

    assert len(figure.axes[0].get_lines()) == 1
    assert plot_file(cfg, path, tmp_path) == ["280 nm empty"]


def test_only_the_empty_wavelength_is_warned_when_the_other_has_values(tmp_path):
    lines = ["10\t\t10\t", "Run:10_UV1_280nm\t\tRun:10_UV2_254nm\t", "ml\t mAU\tml\t mAU"] \
        + [f"{i},0\t\t{i},0\t{i * 10},0" for i in range(10)]
    path = tmp_path / "empty_280_with_254.asc"
    path.write_text("\n".join(lines), encoding="latin-1")
    cfg = PlotConfig(x_unit="ml", plot_pdf=False, wavelengths=('280', '254'), plot_frac=False, plot_cond=False, plot_grad=False)

    assert plot_file(cfg, path, tmp_path) == ["280 nm empty"]


def test_curve_with_values_outside_the_x_range_is_warned_as_not_in_the_given_range(tmp_path):
    # The column has values (0 to 9 ml), but the x range chosen (20 to 30 ml) has none of them.
    path = write_asc(tmp_path, "data_280.asc", [("UV1_280nm", "ml", "mAU")])
    cfg = PlotConfig(x_unit="ml", plot_pdf=False, wavelengths=('280',), plot_frac=False, plot_cond=False, plot_grad=False,
                     x_min_auto=False, xmin=20, x_max_auto=False, xmax=30)

    assert plot_file(cfg, path, tmp_path) == ["no absorbance values in the given range"]


def test_axis_order_with_every_curve_keeps_absorbance_left():
    # Absorbance on the left axis (Y1), then gradient (Y2) and conductivity (Y3), as before.
    assert axis_order({'abs', 'cond', 'grad'}) == ['abs', 'grad', 'cond']


def test_axis_order_without_absorbance_moves_conductivity_to_the_left():
    # Y1 takes the absorbance, else the conductivity, else the gradient.
    assert axis_order({'cond', 'grad'}) == ['cond', 'grad']
    assert axis_order({'grad'}) == ['grad']


def test_axis_order_fills_the_right_axes_with_what_is_left():
    # After Y1, the gradient comes before the conductivity.
    assert axis_order({'abs', 'cond'}) == ['abs', 'cond']
    assert axis_order({'abs', 'grad'}) == ['abs', 'grad']


def test_axis_order_without_curves_is_empty():
    # Nothing chosen is in the file: no curve gets an axis.
    assert axis_order(set()) == []


def test_axis_order_puts_the_fractions_on_y1_only_when_they_are_alone():
    # With other curves, the fraction bars are drawn on Y1 and get no axis of their own.
    assert axis_order({'frac'}) == ['frac']
    assert axis_order({'abs', 'frac'}) == ['abs']
    assert axis_order({'cond', 'grad', 'frac'}) == ['cond', 'grad']


def two_axes():
    """Figure with two axes; the first one is the current axes (plt.gca())."""
    figure, (first, second) = plt.subplots(1, 2)
    plt.sca(first)
    return figure, first, second


def test_plot_absorbance_draws_on_the_given_axes():
    # The curve goes to the axes received, not to the current one: needed to put it on any y axis.
    data = pd.DataFrame({"a (ml)": [0, 1, 2], "a (mAU)": [1, 2, 3]})
    figure, current, given = two_axes()
    plot_absorbance(PlotConfig(), data, [('280', "a (ml)", "a (mAU)")], LABEL_TRANSLATIONS['en'], Axis(0, 2, 1), Axis(0, 4, 1), given,
                    names=AB_NAMES)
    plt.close(figure)
    assert current.get_lines() == []
    assert len(given.get_lines()) == 1
    assert given.get_ylabel() == "Absorbance 280nm (mAU)"


def test_curves_axis_fits_every_curve_of_the_axis_inside_the_x_range():
    # Two curves on one axis: the axis covers both. The point at x = 9 is outside the x range and does not count.
    data = pd.DataFrame({"pH (ml)": [0, 1, 9], "pH (pH)": [5.0, 7.0, 99.0],
                         "Temp (ml)": [0, 1, 9], "Temp (C)": [2.0, 20.0, 99.0]})
    curves = [("pH", "pH (ml)", "pH (pH)"), ("Temp", "Temp (ml)", "Temp (C)")]
    axis = curves_axis(data, curves, Axis(0, 2, 1))
    assert axis.min < 2.0 and 20.0 < axis.max < 99.0


def test_curves_axis_has_10_percent_of_the_range_above_and_1_percent_of_the_axis_below():
    data = pd.DataFrame({"pH (ml)": [0, 1, 2], "pH (pH)": [0.0, 50.0, 100.0]})
    axis = curves_axis(data, [("pH", "pH (ml)", "pH (pH)")], Axis(0, 2, 1))
    assert axis.max == pytest.approx(110)
    assert axis.min == pytest.approx(-1.1)


def test_curves_axis_of_a_flat_curve_still_has_a_range():
    data = pd.DataFrame({"P (ml)": [0, 1, 2], "P (MPa)": [0.3, 0.3, 0.3]})
    axis = curves_axis(data, [("P", "P (ml)", "P (MPa)")], Axis(0, 2, 1))
    assert axis.min < 0.3 < axis.max


def test_plot_curves_draws_every_curve_on_the_given_axes_with_its_name_and_color():
    data = pd.DataFrame({"pH (ml)": [0, 1, 2], "pH (pH)": [5.0, 6.0, 7.0],
                         "Temp (ml)": [0, 1, 2], "Temp (C)": [20.0, 21.0, 22.0]})
    curves = [("pH", "pH (ml)", "pH (pH)"), ("Temp", "Temp (ml)", "Temp (C)")]
    figure, current, given = two_axes()
    lines = plot_curves(PlotConfig(), data, curves, ["k", "tab:gray"], "pH / Temp (pH/C)",
                        Axis(0, 2, 1), Axis(0, 25, 5), given)
    plt.close(figure)
    assert current.get_lines() == []
    assert [line.get_label() for line in lines] == ["pH", "Temp"]
    assert [line.get_color() for line in lines] == ["k", "tab:gray"]
    assert given.get_ylabel() == "pH / Temp (pH/C)"
    assert given.get_ylim() == (0, 25)


def test_plot_fractions_draws_on_the_given_axes_with_the_given_legend_name():
    data = pd.DataFrame({"Frac (ml)": [1.0, 2.0, 3.0], "Frac (num)": ["1", "2", "3"]})
    figure, current, given = two_axes()
    bars = plot_fractions(PlotConfig(), data, "Frac (ml)", "Frac (num)", "Injections",
                          Axis(0, 4, 1), Axis(0, 1, 0.2), given)
    plt.close(figure)
    assert len(current.patches) == 0 and len(current.texts) == 0
    assert len(given.patches) > 0 and len(given.texts) > 0
    assert bars.get_label() == "Injections"


def plot_fractions_warnings(cfg, x_axis=Axis(0, 4, 1)):
    """The warnings that plot_fractions gives for a file with the fractions A1, 2 and 3."""
    data = pd.DataFrame({"Frac (ml)": [1.0, 2.0, 3.0], "Frac (num)": ["A1", "2", "3"]})
    figure, axes = plt.subplots()
    warnings = []
    plot_fractions(cfg, data, "Frac (ml)", "Frac (num)", "Fractions", x_axis, Axis(0, 1, 0.2), axes,
                   warn=warnings.append)
    plt.close(figure)
    return warnings


def test_plot_fractions_warns_about_the_selected_fractions_that_are_not_in_the_file():
    cfg = PlotConfig(fraction_names_auto=False, frac_names_selected=True, selected_fractions='A1, 7, B9')
    assert plot_fractions_warnings(cfg) == ["Fractions not found: 7, B9"]


def test_plot_fractions_does_not_warn_when_all_the_selected_fractions_are_in_the_file():
    cfg = PlotConfig(fraction_names_auto=False, frac_names_selected=True, selected_fractions='A1, 3')
    assert plot_fractions_warnings(cfg) == []


def test_plot_fractions_does_not_warn_about_the_typed_list_when_all_the_names_are_shown():
    # With "Show All" the typed list is not used.
    cfg = PlotConfig(fraction_names_auto=True, selected_fractions='7')
    assert plot_fractions_warnings(cfg) == []


def test_plot_fractions_does_not_warn_about_a_selected_fraction_outside_the_x_range():
    # The fraction 3 is in the file; it only is not in the range of the x axis (0 to 2.5).
    cfg = PlotConfig(fraction_names_auto=False, frac_names_selected=True, selected_fractions='3')
    assert plot_fractions_warnings(cfg, Axis(0, 2.5, 1)) == []


@pytest.mark.parametrize("value, name", [(2.0, "2"), (7.25, "7.25"), ("A1", "A1"), ("2", "2")])
def test_fraction_name_is_text_without_the_zero_of_whole_numbers(value, name):
    assert fraction_name(value) == name


def test_plot_fractions_finds_the_selected_fractions_when_all_the_names_are_numbers():
    # Names that are only numbers are read as 1.0, 2.0...: the typed "2" must still be found and shown as "2".
    data = pd.DataFrame({"Frac (ml)": [1.0, 2.0, 3.0], "Frac (num)": [1.0, 2.0, 3.0]})
    figure, axes = plt.subplots()
    warnings = []
    cfg = PlotConfig(fraction_names_auto=False, frac_names_selected=True, selected_fractions='2')
    plot_fractions(cfg, data, "Frac (ml)", "Frac (num)", "Fractions", Axis(0, 4, 1), Axis(0, 1, 0.2), axes, warn=warnings.append)
    plt.close(figure)
    assert warnings == []
    assert [text.get_text() for text in axes.texts] == ["2"]


def test_plot_fractions_hides_the_non_fractions_unless_told_otherwise():
    # The fractions hide the names as "Waste"; the categorical curves of the custom y axes hide nothing.
    data = pd.DataFrame({"Frac (ml)": [1.0, 2.0, 3.0], "Frac (num)": ["1", "Waste", "3"]})
    figure, (default_axes, nothing_hidden) = plt.subplots(1, 2)
    plot_fractions(PlotConfig(), data, "Frac (ml)", "Frac (num)", "Fractions", Axis(0, 4, 1), Axis(0, 1, 0.2),
                   default_axes)
    plot_fractions(PlotConfig(), data, "Frac (ml)", "Frac (num)", "Fractions", Axis(0, 4, 1), Axis(0, 1, 0.2),
                   nothing_hidden, hide_non_fractions=False)
    plt.close(figure)
    assert "Waste" not in [text.get_text() for text in default_axes.texts]
    assert "Waste" in [text.get_text() for text in nothing_hidden.texts]


def test_plot_fractions_draws_waste_only_when_it_is_selected():
    data = pd.DataFrame({"x": [1.0, 2.0, 3.0], "names": ["1", "Waste", "3"]})
    axes = plt.figure().gca()
    cfg = PlotConfig(frac_names_selected=True, frac_marks_selected=True, selected_fractions='Waste')
    plot_fractions(cfg, data, "x", "names", "Fractions", Axis(0, 4, 1), Axis(0, 1, 0.2), axes)
    plt.close()
    assert [text.get_text() for text in axes.texts] == ["1", "Waste", "3"]
    # The bars of "Show All" (1 and 3), then the one of the selected Waste.
    assert [bar.get_x() for bar in axes.patches] == [1, 3, 2]


def test_plot_gradient_draws_on_the_given_axes():
    data = pd.DataFrame({"Conc B (ml)": [0.0, 1.0, 2.0], "Conc B (%)": [0.0, 50.0, 100.0]})
    figure, current, given = two_axes()
    plot_gradient(PlotConfig(), data, [("Conc B (ml)", "Conc B (%)")], LABEL_TRANSLATIONS['en'], Axis(0, 2, 1), Axis(-1, 101, 10),
                  given, {"Conc B (%)": ("Conc B", "%")})
    plt.close(figure)
    assert current.get_lines() == []
    assert len(given.get_lines()) == 1
    assert given.get_ylabel() == "Gradient (%)"


def test_plot_conductivity_draws_on_the_given_axes():
    data = pd.DataFrame({"Cond (ml)": [0.0, 1.0, 2.0], "Cond (mS/cm)": [10.0, 20.0, 30.0]})
    figure, current, given = two_axes()
    plot_conductivity(PlotConfig(), data, [("Cond (ml)", "Cond (mS/cm)")], LABEL_TRANSLATIONS['en'], Axis(0, 2, 1),
                      Axis(0, 40, 10), given, {"Cond (mS/cm)": ("Cond", "mS/cm")})
    plt.close(figure)
    assert current.get_lines() == []
    assert len(given.get_lines()) == 1
    assert given.get_ylabel() == "Conductivity (mS/cm)"


def test_gradient_that_never_leaves_zero_is_plotted_only_when_the_user_turns_it_on(tmp_path, monkeypatch):
    # The options leave it off: it has no axis and no warning, and the window does not show its label.
    lines = [
        "10\t\t10\t",
        "Run:10_UV1_280nm\t\tRun:10_Conc\t",
        "ml\t mAU\tml\t %",
    ] + [f"{i},0\t{i * 10},0\t{i},0\t0,0" for i in range(10)]
    path = tmp_path / "flat_gradient.asc"
    path.write_text("\n".join(lines), encoding="latin-1")
    cfg = PlotConfig(x_unit="ml", plot_pdf=False, plot_frac=False, plot_cond=False)

    figure = plot_and_keep_figure(monkeypatch, cfg, path, tmp_path)
    plt.close(figure)

    assert len(figure.axes) == 1
    assert plot_file(cfg, path, tmp_path) == []
    table = window_table(cfg, tmp_path)
    assert plotting.default_labels(cfg, table, path.name)[2] == ""
    table["user_enabled"] = True
    figure = plot_and_keep_figure(monkeypatch, cfg, path, tmp_path, table)
    plt.close(figure)
    assert [axes.get_ylabel() for axes in figure.axes] == ["Absorbance 280nm (mAU)", "Gradient (%)"]


def test_raw_col_names_label_the_curves_with_the_header_of_their_columns(tmp_path, monkeypatch):
    # The legends and the y axes show the name of the header, not the translated text. Only the name: with "Use File
    # Units" unmarked, the units are the fixed ones, not the ones of the header.
    path = write_asc(tmp_path, "raw.asc", [("UV1_280nm", "ml", "mAU"), ("UV2_260nm", "ml", "mAU"),
                                           ("Cond", "ml", "uS/cm"), ("Conc", "ml", "%B")])
    cfg = PlotConfig(x_unit="ml", plot_pdf=False, plot_frac=False, lang="pt", wavelengths=('280', '260'),
                     all_wavelengths=False, raw_col_names=True)

    figure = plot_and_keep_figure(monkeypatch, cfg, path, tmp_path)
    plt.close(figure)

    # Y1 has the absorbance, Y2 the gradient and Y3 the conductivity.
    assert [axes.get_ylabel() for axes in figure.axes] == [
        "Run:10_UV2_260nm / Run:10_UV1_280nm (mAU)", "Run:10_Conc (%)", "Run:10_Cond (mS/cm)"]
    assert [line.get_label() for axes in figure.axes for line in axes.get_lines()] == [
        "Run:10_UV2_260nm", "Run:10_UV1_280nm", "Run:10_Conc", "Run:10_Cond"]


def test_raw_col_names_name_a_curve_corrected_by_correct_all_x_by_its_full_name(tmp_path, monkeypatch):
    # The file says "ml" and Correct All X says "min": the name keeps the word of the unit of the file, as in the
    # custom y axes. A curve already in "min" would keep its name.
    path = write_asc(tmp_path, "raw.asc", [("UV1_280nm", "ml", "mAU")])
    cfg = PlotConfig(x_unit="min", plot_pdf=False, plot_frac=False, plot_cond=False, plot_grad=False,
                     raw_col_names=True)

    figure = plot_and_keep_figure(monkeypatch, cfg, path, tmp_path, correct_all=True)
    plt.close(figure)

    assert figure.axes[0].get_ylabel() == "Run:10_UV1_280nm ml (mAU)"


def test_extra_colors_go_on_after_the_absorbance_curves_in_the_order_of_the_kinds():
    # The first curve of each kind keeps its own color: only the others take colors of ABS_COLORS.
    assert plotting.extra_colors(2, {'cond': 2, 'grad': 1, 'frac': 3}) == {
        'cond': [ABS_COLORS[2]], 'grad': [], 'frac': [ABS_COLORS[3], ABS_COLORS[4]]}
    # They repeat if there are more curves than colors.
    assert plotting.extra_colors(len(ABS_COLORS), {'cond': 2}) == {'cond': [ABS_COLORS[0]]}


def two_of_a_kind_file(folder, unit, second_values):
    """File with 280 nm, Cond and a second curve (Other) in unit, all in ml: Cond goes up to 90, Other has
    second_values. Only the user can make Other of a kind."""
    lines = ["10\t\t10\t\t10\t", "Run:10_UV1_280nm\t\tRun:10_Cond\t\tRun:10_Other\t",
             f"ml\t mAU\tml\t mS/cm\tml\t {unit}"]
    lines += [f"{i},0\t{i * 10},0\t{i},0\t{i * 10},0\t{i},0\t{value},0" for i, value in enumerate(second_values)]
    path = folder / "two.asc"
    path.write_text("\n".join(lines), encoding="latin-1")
    return path


def table_with_kind(cfg, path, name, kind):
    """The table that the window gives for the folder of the file, with the curve of name ("<full name> (<unit>)")
    made of kind by the user, who has to turn it on first (its Signal is locked while "Enable" is unmarked)."""
    table = window_table(cfg, path.parent)
    table.loc[named(table, name), ["user_enabled", "user_kind", "user_data_type", "user_draw_as"]] = [
        True, kind, *reader.drawing_of_kind(kind)]
    return table


def test_two_conductivities_share_the_axis_with_their_names_and_the_next_color(tmp_path, monkeypatch):
    path = two_of_a_kind_file(tmp_path, "mS/cm", [i * 20 for i in range(10)])
    cfg = PlotConfig(x_unit="ml", plot_pdf=False, plot_frac=False, plot_grad=False, wavelengths=('280',),
                     all_wavelengths=False)
    table = table_with_kind(cfg, path, "Run:10_Other ml (mS/cm)", "Cond")

    figure = plot_and_keep_figure(monkeypatch, cfg, path, tmp_path, table)
    plt.close(figure)

    conductivity = figure.axes[1]
    # The first one keeps the brown; the second one takes the color after the one of the absorbance curve.
    assert [line.get_color() for line in conductivity.get_lines()] == ['tab:brown', ABS_COLORS[1]]
    assert [line.get_label() for line in conductivity.get_lines()] == ["Run:10_Cond", "Run:10_Other"]
    assert conductivity.get_ylabel() == "Conductivity (mS/cm)"
    # The scale covers both: Other goes up to 180.
    assert conductivity.get_ylim()[1] > 180


def test_two_uv_curves_with_the_same_wavelength_are_both_plotted_with_their_names(tmp_path, monkeypatch):
    path = write_asc(tmp_path, "two_280.asc", [("UV1_280nm", "ml", "mAU"), ("UV2_280nm", "ml", "mAU"),
                                               ("UV3_254nm", "ml", "mAU")])
    cfg = PlotConfig(**UV_ONLY)
    table = table_with_kind(cfg, path, "Run:10_UV2_280nm ml (mAU)", "UV")
    table.loc[named(table, "Run:10_UV2_280nm ml (mAU)"), "user_wavelength"] = "280"

    figure = plot_and_keep_figure(monkeypatch, cfg, path, tmp_path, table)
    plt.close(figure)

    assert [line.get_label() for line in figure.axes[0].get_lines()] == ["254 nm", "Run:10_UV1_280nm", "Run:10_UV2_280nm"]
    assert figure.axes[0].get_ylabel() == "Abs. 254/280nm (mAU)"


def drawn_table(cfg, path, name, data_type, draw_as):
    """The table that the window gives for the folder of the file, with the curve of name drawn as the user chose."""
    table = window_table(cfg, path.parent)
    table.loc[named(table, name), ["user_data_type", "user_draw_as"]] = [data_type, draw_as]
    return table


UV_ONLY = dict(plot_pdf=False, plot_frac=False, plot_cond=False, plot_grad=False, x_unit="ml")


@pytest.mark.parametrize("custom", [False, True])
def test_a_numeric_curve_is_drawn_as_the_table_says(tmp_path, monkeypatch, custom):
    # The same in the standard and in the custom mode.
    path = write_asc(tmp_path, "uv.asc", [("UV1_280nm", "ml", "mAU")])
    name = "Run:10_UV1_280nm ml (mAU)"
    cfg = custom_config(y1_columns=(name,)) if custom else PlotConfig(**UV_ONLY)

    def axes_with(draw_as):
        figure = plot_and_keep_figure(monkeypatch, cfg, path, tmp_path, drawn_table(cfg, path, name, "numeric", draw_as))
        plt.close(figure)
        return figure.axes[0]

    line, = axes_with("line").get_lines()
    assert (line.get_linestyle(), line.get_marker()) == ('-', 'None')
    points, = axes_with("point").get_lines()
    assert (points.get_linestyle(), points.get_marker()) == ('None', 'o')
    assert list(points.get_ydata()) == list(line.get_ydata())

    axes = axes_with("bar")
    bars, = axes.collections
    # A bar for each value, from 0 to it and around its x; the bars are in the legend.
    assert [bar.vertices[:, 1].max() for bar in bars.get_paths()] == list(line.get_ydata())
    assert [bar.vertices[:, 0].min() + 0.4 for bar in bars.get_paths()] == pytest.approx(list(line.get_xdata()))
    assert axes.get_lines() == [] and axes.get_legend().get_texts()


def test_the_color_the_size_and_the_style_of_a_line_come_from_the_table(tmp_path, monkeypatch):
    path = write_asc(tmp_path, "two.asc", [("UV1_280nm", "ml", "mAU"), ("UV2_254nm", "ml", "mAU")])
    cfg = PlotConfig(**UV_ONLY)
    table = window_table(cfg, tmp_path)
    chosen = named(table, "Run:10_UV2_254nm ml (mAU)")
    table.loc[chosen, ["user_color", "user_line_size", "user_line_style"]] = ["#123456", 2.5, "dashed"]
    figure = plot_and_keep_figure(monkeypatch, cfg, path, tmp_path, table)
    plt.close(figure)

    first, second = figure.axes[0].get_lines()
    assert (first.get_color(), first.get_linewidth(), first.get_linestyle()) == ("#123456", 2.5, '--')
    # The other curve keeps its automatic color, the second one, and the size and the style of the start.
    assert (second.get_color(), second.get_linewidth(), second.get_linestyle()) == (ABS_COLORS[1], 1, '-')


def test_every_line_style_and_every_marker_can_be_drawn():
    axes = plt.figure().gca()
    for line_style in plotting.LINE_STYLES:
        plotting.plot_line_or_points([0, 1], [0, 1], plotting.CurveStyle(line_style=line_style), axes, 'r', "UV")
    for marker in plotting.MARKERS:
        style = plotting.CurveStyle(draw_as="point", marker=marker)
        assert plotting.plot_line_or_points([0, 1], [0, 1], style, axes, 'r', "UV").get_marker() == marker
    axes.figure.canvas.draw()
    plt.close()
    assert (len(plotting.LINE_STYLES), len(plotting.MARKERS)) == (14, 21)


def test_the_marker_of_the_points_of_a_curve_comes_from_the_table(tmp_path, monkeypatch):
    path = write_asc(tmp_path, "uv.asc", [("UV1_280nm", "ml", "mAU")])
    cfg = PlotConfig(**UV_ONLY)
    table = drawn_table(cfg, path, "Run:10_UV1_280nm ml (mAU)", "numeric", "point")
    table["user_marker"] = "^"
    figure = plot_and_keep_figure(monkeypatch, cfg, path, tmp_path, table)
    plt.close(figure)
    assert figure.axes[0].get_lines()[0].get_marker() == "^"


@pytest.mark.parametrize("custom", [False, True])
def test_the_size_of_the_bars_of_a_curve_comes_from_the_table(tmp_path, monkeypatch, custom):
    # The names of a categorical curve, in the standard and in the custom mode: the values are 1 ml apart.
    path = write_asc(tmp_path, "uv.asc", [("UV1_280nm", "ml", "mAU")])
    name = "Run:10_UV1_280nm ml (mAU)"
    cfg = custom_config(y1_columns=(name,)) if custom else PlotConfig(**UV_ONLY)
    table = drawn_table(cfg, path, name, "categorical", "bar")
    table["user_bar_size"] = 40
    figure = plot_and_keep_figure(monkeypatch, cfg, path, tmp_path, table)
    plt.close(figure)
    assert figure.axes[0].patches[0].get_width() == pytest.approx(0.4)


ONLY_SELECTED = dict(frac_marks_all=False, fraction_names_auto=False, frac_names_selected=True, frac_marks_selected=True)


@pytest.mark.parametrize("custom", [False, True])
@pytest.mark.parametrize("options, names", [(ONLY_SELECTED, [f"{i * 10}" for i in range(10)]),
                                            ({"text_options": ONLY_SELECTED}, ["20", "50"])])
def test_a_curve_of_text_that_is_not_a_fraction_has_only_the_options_of_text_values(tmp_path, monkeypatch, options,
                                                                                    names, custom):
    path = write_asc(tmp_path, "uv.asc", [("UV1_280nm", "ml", "mAU")])
    name = "Run:10_UV1_280nm ml (mAU)"
    cfg = custom_config(y1_columns=(name,), **options) if custom else PlotConfig(**UV_ONLY, **options)
    table = drawn_table(cfg, path, name, "categorical", "bar")
    table["user_selected_fractions"] = "20,50"
    figure = plot_and_keep_figure(monkeypatch, cfg, path, tmp_path, table)
    plt.close(figure)
    assert [text.get_text() for text in figure.axes[0].texts] == names
    bars = figure.axes[0].patches
    assert len(bars) == len(names)
    # The bars keep their width: the space to the next value, chosen or not.
    assert bars[0].get_width() == pytest.approx(0.8)


def test_a_curve_of_text_with_no_marks_is_not_in_the_legend_and_keeps_the_colors_of_the_others(tmp_path, monkeypatch):
    path = write_asc(tmp_path, "three.asc", [("UV1_280nm", "ml", "mAU"), ("UV2_254nm", "ml", "mAU"),
                                             ("UV3_214nm", "ml", "mAU")])
    text, first, second = (f"Run:10_UV{number}nm ml (mAU)" for number in ("1_280", "2_254", "3_214"))
    cfg = custom_config(y1_columns=(text, first), y2_columns=(second,), text_options={"frac_marks_all": False})
    table = mark_axes(cfg, drawn_table(cfg, path, text, "categorical", "bar"))
    figure = plot_and_keep_figure(monkeypatch, cfg, path, tmp_path, table)
    plt.close(figure)
    lines = [line for axes in figure.axes for line in axes.get_lines()]
    assert len(lines) == 2 and lines[0].get_color() != lines[1].get_color()
    legend_names = [text.get_text() for axes in figure.axes if axes.get_legend()
                    for text in axes.get_legend().get_texts()]
    assert legend_names == ["Run:10_UV2_254nm", "Run:10_UV3_214nm"]


def test_the_size_of_the_bars_of_a_numeric_curve_is_a_percentage_of_the_distance_of_its_values():
    x_values = pd.Series([0.0, 2.0, 4.0])
    bars = plotting.plot_value_bars(x_values, x_values, plt.figure().gca(), 'r', "UV", bar_size=50).get_paths()
    plt.close()
    assert [bars[1].vertices[:, 0].min(), bars[1].vertices[:, 0].max()] == [1.5, 2.5]


def test_a_color_chosen_for_the_fractions_is_the_one_of_their_bars_and_names():
    data = pd.DataFrame({"x": [0.0, 1.0, 2.0], "names": ["A1", "A2", "A3"]})
    axes = plt.figure().gca()
    plot_fractions(PlotConfig(), data, "x", "names", "Fractions", Axis(0, 4, 1), Axis(0, 10, 1), axes,
                   style=plotting.CurveStyle("categorical", "bar", "#123456"))
    plt.close()
    assert {matplotlib.colors.to_hex(bar.get_facecolor()[:3]) for bar in axes.patches} == {"#123456"}
    assert {text.get_color() for text in axes.texts} == {"#123456"}


def test_the_bars_of_a_curve_with_many_values_touch_each_other():
    # With a space between them, bars thinner than a pixel would show white stripes.
    x_values = pd.Series(range(plotting.MAX_SPACED_BARS + 1), dtype=float)
    bars = plotting.plot_value_bars(x_values, x_values + 1, plt.figure().gca(), 'r', "UV").get_paths()
    plt.close()
    assert len(bars) == len(x_values)
    assert all(bar.vertices[:, 0].max() == after.vertices[:, 0].min() for bar, after in zip(bars, bars[1:]))


@pytest.mark.parametrize("draw_as, linestyle", [("point", 'None'), ("line", '-')])
def test_fractions_as_points_or_a_line_are_at_the_height_of_their_bars_with_their_names(draw_as, linestyle):
    data = pd.DataFrame({"x": [0.0, 1.0, 2.0], "names": ["A1", "A2", "A3"]})
    axes = plt.figure().gca()
    plot_fractions(PlotConfig(cat_bar_height=0.2, cat_bar_width=1), data, "x", "names", "Fractions", Axis(0, 4, 1), Axis(0, 10, 1), axes,
                   style=plotting.CurveStyle("categorical", draw_as))
    plt.close()
    drawn, = axes.get_lines()
    assert drawn.get_linestyle() == linestyle
    assert list(drawn.get_ydata()) == [2, 2, 2]
    assert list(drawn.get_xdata()) == [0.5, 1.5, 2]
    assert [text.get_text() for text in axes.texts] == ["A1", "A2", "A3"]
    assert not axes.patches


@pytest.mark.parametrize("options, x_min", [
    (dict(fraction_names_auto=False, frac_names_selected=True, selected_fractions="A3"), 0), ({}, 2)])
def test_the_name_of_the_last_fraction_alone_has_the_size_of_the_other_ones(options, x_min):
    # The last fraction has no width: alone, by the selected names or by the x range, its name had size 0.
    data = pd.DataFrame({"x": [0.0, 0.01, 0.02], "names": ["A1", "A2", "A3"]})
    x_axis = Axis(x_min / 100, x_min / 100 + 1, 1)

    def name_size(data):
        axes = plt.figure().gca()
        plot_fractions(PlotConfig(**options), data, "x", "names", "Fractions", x_axis, Axis(0, 10, 1), axes)
        plt.close()
        text, = axes.texts
        return text.get_fontsize()

    assert name_size(data) == pytest.approx(0.01 * 500)
    # The only fraction of a file: the largest size, as there is no interval.
    assert name_size(data[2:]) == 8


def test_a_line_with_no_name_has_no_bar_and_ends_the_fraction_before_it():
    data = pd.DataFrame({"x": [0.0, 1.0, 3.0, 4.0], "names": ["A1", None, "A2", None]})
    axes = plt.figure().gca()
    limits = Axis(0, 5, 1), Axis(0, 10, 1)
    plot_fractions(PlotConfig(cat_bar_width=1), data, "x", "names", "Fractions", *limits, axes)
    assert [text.get_text() for text in axes.texts] == ["A1", "A2"]
    assert [(bar.get_x(), bar.get_width()) for bar in axes.patches] == [(0, 1), (3, 1)]
    # With no name at all, there is nothing to draw.
    assert plot_fractions(PlotConfig(), data.assign(names=None), "x", "names", "Fractions", *limits, axes) is None
    plt.close()


def test_the_sizes_of_all_the_fractions_are_in_points_or_in_percentage_of_the_interval():
    data = pd.DataFrame({"x": [0.0, 1.0, 2.0], "names": ["1", "2", "3"]})

    def draw(**style):
        axes = plt.figure().gca()
        plot_fractions(PlotConfig(), data, "x", "names", "Fractions", Axis(0, 4, 1), Axis(0, 10, 1), axes,
                       style=plotting.CurveStyle("categorical", **style))
        plt.close()
        return axes, axes.get_window_extent().width * 72 / axes.figure.dpi

    axes, axes_points = draw(draw_as="bar", bar_size=10, bar_unit="pt")
    assert [bar.get_width() for bar in axes.patches] == pytest.approx([10 * 4 / axes_points] * 2 + [0])
    # In points, the point has the size typed.
    assert draw(draw_as="point", line_size=5)[0].get_lines()[0].get_markersize() == 5
    axes, axes_points = draw(draw_as="point", line_size=50, line_unit="%")
    assert axes.get_lines()[0].get_markersize() == pytest.approx(0.5 * axes_points / 4)
    axes, axes_points = draw(draw_as="line", line_size=50, line_unit="%")
    assert axes.get_lines()[0].get_linewidth() == pytest.approx(0.5 * axes_points / 4)


def test_a_numeric_curve_with_only_names_is_left_out_with_a_warning(tmp_path):
    path = write_asc(tmp_path, "frac.asc", [("UV1_280nm", "ml", "mAU"), ("Fraction", "ml", "Fraction")])
    path.write_text(re.sub(r"\t[^\t\n]*$", "\tA1", path.read_text(encoding="latin-1"), flags=re.M).replace(
        "\tA1", "\tFraction", 1).replace("\tA1", "\tFraction", 1), encoding="latin-1")
    cfg = PlotConfig(plot_pdf=False, plot_cond=False, plot_grad=False, x_unit="ml")
    table = window_table(cfg, tmp_path)
    fraction = table["user_kind"] == "Fraction"
    assert list(table.loc[fraction, "user_data_type"]) == ["categorical"]
    table.loc[fraction, "user_data_type"] = "numeric"
    assert [warning.split(" has ")[1] for warning in plot_file(cfg, path, tmp_path, table)] == ["no numbers to plot"]


def test_an_axis_can_have_a_numeric_and_a_categorical_curve(tmp_path, monkeypatch):
    path = write_asc(tmp_path, "two.asc", [("UV1_280nm", "ml", "mAU"), ("UV2_254nm", "ml", "mAU")])
    uv, other = "Run:10_UV1_280nm ml (mAU)", "Run:10_UV2_254nm ml (mAU)"
    cfg = custom_config(y1_columns=(uv, other))
    figure = plot_and_keep_figure(monkeypatch, cfg, path, tmp_path,
                                  mark_axes(cfg, drawn_table(cfg, path, other, "categorical", "bar")))
    plt.close(figure)
    axes = figure.axes[0]
    # The axis is the one of the numeric curve; the other one has its bars and its names.
    assert len(axes.get_lines()) == 1 and axes.patches and axes.texts
    assert axes.get_ylim()[1] > 1


def test_two_fractions_are_drawn_on_y1_the_second_one_with_the_next_color(tmp_path, monkeypatch):
    path = write_asc(tmp_path, "fractions.asc", [("UV1_280nm", "ml", "mAU"), ("Fraction", "ml", "Fraction"),
                                                 ("Other", "ml", "Fraction")])
    cfg = PlotConfig(x_unit="ml", plot_pdf=False, plot_cond=False, plot_grad=False, wavelengths=('280',),
                     all_wavelengths=False)
    # "Fraction" on the units line is not a unit but the name of both curves: the reading gives only one of them as
    # the fraction, and the user makes both fractions.
    table = table_with_kind(cfg, path, "Fraction (NaN)", "Fraction")

    figure = plot_and_keep_figure(monkeypatch, cfg, path, tmp_path, table)
    plt.close(figure)

    colors = {matplotlib.colors.to_hex(bar.get_facecolor()[:3]) for bar in figure.axes[0].patches}
    assert colors == {matplotlib.colors.to_hex('b'), matplotlib.colors.to_hex(ABS_COLORS[1])}


# Custom y axes: the curves chosen for Y1, Y2 and Y3 ("<full name> (<unit>)" of the table of the curves, see
# mark_axes), each one on its axis.
UV = "Run:10_UV1_280nm ml (mAU)"
COND = "Run:10_Cond ml (mS/cm)"
CONC = "Run:10_Conc ml (%)"
FRACTION = "Fraction (NaN)"   # "Fraction" on the units line is not a unit: it is the name of the curve


def custom_file(folder):
    """File with 280 nm, conductivity and gradient, all in ml."""
    return write_asc(folder, "custom.asc", [("UV1_280nm", "ml", "mAU"), ("Cond", "ml", "mS/cm"), ("Conc", "ml", "%")])


@pytest.mark.parametrize("changes", [
    {"plot_frac": True},
    {"plot_frac": False},
    {"convert_x_unit": True, "convert_to_unit": "min", "conversion_factor": 0.5},
    {"custom_y_axes": True},
])
def test_the_standard_and_custom_modes_read_the_file_always_the_same_way(tmp_path, monkeypatch, changes):
    # With the columns named by their letters (column_ids), as the column_id of the table; nothing else in the
    # reading: the table says which curve is a fraction and the unit of each x axis.
    calls = []

    def stop_after_reading(path, **kwargs):
        calls.append(kwargs)
        raise ValueError("stop")

    monkeypatch.setattr(plotting, "read_export_file", stop_after_reading)
    with pytest.raises(ValueError):
        chroma_plotting(PlotConfig(x_unit="ml", plot_pdf=False, **changes), "any.asc", tmp_path)
    assert calls == [{"column_ids": True, "options": reader.ImportOptions()}]


def custom_config(**changes):
    """Custom y axes on, in ml, PNG only; changes replace some fields (see AxesConfig)."""
    return AxesConfig(**{"x_unit": "ml", "plot_pdf": False, "custom_y_axes": True, **changes})


def test_custom_y_axes_plot_only_the_chosen_curves_each_one_on_its_axis(tmp_path, monkeypatch):
    # The absorbance is in the file but not chosen: it is not plotted.
    figure = plot_and_keep_figure(monkeypatch, custom_config(y1_columns=(COND,), y2_columns=(CONC,)),
                                  custom_file(tmp_path), tmp_path)
    plt.close(figure)

    assert [axes.get_ylabel() for axes in figure.axes] == ["Run:10_Cond (mS/cm)", "Run:10_Conc (%)"]
    assert [len(axes.get_lines()) for axes in figure.axes] == [1, 1]


def test_custom_y_axes_put_several_curves_on_one_axis_with_their_names_and_units(tmp_path, monkeypatch):
    # In the order of the table (the order of the columns in the file), whatever the order of the clicks.
    figure = plot_and_keep_figure(monkeypatch, custom_config(y1_columns=(COND, UV)), custom_file(tmp_path), tmp_path)
    plt.close(figure)

    assert [line.get_label() for line in figure.axes[0].get_lines()] == ["Run:10_UV1_280nm", "Run:10_Cond"]
    assert figure.axes[0].get_ylabel() == "Run:10_UV1_280nm / Run:10_Cond (mAU/mS/cm)"


def test_custom_y_axes_give_each_curve_the_user_unit_of_its_row(tmp_path, monkeypatch):
    # Only the absorbance has a typed unit: the conductivity keeps the unit of the file, already in its user_unit.
    path = custom_file(tmp_path)
    table = curves_table_of(path)
    table.loc[named(table, UV), "user_unit"] = "AU"

    cfg = custom_config(y1_columns=(UV, COND))
    figure = plot_and_keep_figure(monkeypatch, cfg, path, tmp_path, mark_axes(cfg, table))
    plt.close(figure)

    assert figure.axes[0].get_ylabel() == "Run:10_UV1_280nm / Run:10_Cond (AU/mS/cm)"


def test_custom_y_axes_put_y3_further_right(tmp_path, monkeypatch):
    cfg = custom_config(y1_columns=(UV,), y2_columns=(COND,), y3_columns=(CONC,), second_y_axis_distance=40)
    figure = plot_and_keep_figure(monkeypatch, cfg, custom_file(tmp_path), tmp_path)
    plt.close(figure)

    assert len(figure.axes) == 3
    assert figure.axes[2].spines['right'].get_position() == ('outward', 40)


def test_custom_y_axes_hide_an_empty_y1_and_keep_y2_on_the_right(tmp_path, monkeypatch):
    # The user may want the curve on the right on purpose: Y2 stays there, and the empty Y1 shows no numbers
    # and no label, only its line, so the box of the graphic stays closed.
    figure = plot_and_keep_figure(monkeypatch, custom_config(y2_columns=(COND,)), custom_file(tmp_path), tmp_path)
    plt.close(figure)

    y1, y2 = figure.axes
    assert not y1.yaxis.get_visible()
    assert all(axes.spines['left'].get_visible() for axes in figure.axes)
    assert y2.yaxis.get_visible() and y2.get_ylabel() == "Run:10_Cond (mS/cm)"


@pytest.mark.parametrize("values, warning", [([float('nan')] * 3, "Cond empty"),
                                             ([float('nan'), float('nan'), 5.0], "Cond has no values in the given range")])
def test_an_axis_with_no_values_to_show_does_not_stop_the_other_ones(values, warning):
    data = pd.DataFrame({"A": [0.0, 1.0, 2.0], "B": [0.0, 10.0, 20.0], "C": [0.0, 1.0, 2.0], "D": values})
    # The typed limits of the axis with no values are not used.
    cfg = PlotConfig(x_max_auto=False, xmax=1.5, y2_min_auto=False, y2_min=5)
    styles = {"B": plotting.CurveStyle(), "D": plotting.CurveStyle()}
    warnings = []
    plotting.draw_y_axes(cfg, data, [[("UV", "A", "B", "mAU")], [("Cond", "C", "D", "mS/cm")], []], "Elution", styles,
                         warnings.append, [""] * 4)
    figure = plt.gcf()
    plt.close(figure)
    assert warnings == [warning]
    assert [len(axes.get_lines()) for axes in figure.axes] == [1, 1]
    assert figure.axes[1].get_ylim() == (0, 1)


def test_custom_y_axes_style_the_numbers_of_the_x_axis_even_with_y1_empty(tmp_path, monkeypatch):
    # The numbers of the x axis shown in the figure take Ticks Size and the bold of the graphic, whatever the
    # y axes with curves.
    cfg = custom_config(y2_columns=(COND,), tick_label_size=6, font_weight='bold')
    figure = plot_and_keep_figure(monkeypatch, cfg, custom_file(tmp_path), tmp_path)
    plt.close(figure)

    numbers = figure.axes[0].get_xticklabels()
    assert {label.get_fontsize() for label in numbers} == {6}
    assert {label.get_fontweight() for label in numbers} == {'bold'}


def test_custom_y_axes_show_y1_when_it_has_a_curve(tmp_path, monkeypatch):
    figure = plot_and_keep_figure(monkeypatch, custom_config(y1_columns=(UV,), y2_columns=(COND,)),
                                  custom_file(tmp_path), tmp_path)
    plt.close(figure)

    assert figure.axes[0].yaxis.get_visible()
    assert all(axes.spines['left'].get_visible() for axes in figure.axes)


def test_custom_y_axes_apply_the_typed_limits_of_each_axis_to_it(tmp_path, monkeypatch):
    cfg = custom_config(y1_columns=(UV,), y2_columns=(COND,), y3_columns=(CONC,),
                        y1_min_auto=False, y1_min=-5, y1_max_auto=False, y1_max=50,
                        y2_min_auto=False, y2_min=-1, y2_max_auto=False, y2_max=99,
                        y3_min_auto=False, y3_min=10, y3_max_auto=False, y3_max=20)
    figure = plot_and_keep_figure(monkeypatch, cfg, custom_file(tmp_path), tmp_path)
    plt.close(figure)

    assert [axes.get_ylim() for axes in figure.axes] == [(-5, 50), (-1, 99), (10, 20)]


def test_custom_y_axes_can_have_only_the_min_or_only_the_max_typed(tmp_path, monkeypatch):
    # Y1 has only the min typed and Y2 only the max: the other limit stays automatic.
    cfg = custom_config(y1_columns=(UV,), y2_columns=(COND,), y1_min_auto=False, y1_min=-3, y2_max_auto=False, y2_max=200)
    figure = plot_and_keep_figure(monkeypatch, cfg, custom_file(tmp_path), tmp_path)
    plt.close(figure)

    assert figure.axes[0].get_ylim()[0] == -3 and figure.axes[0].get_ylim()[1] != 200
    assert figure.axes[1].get_ylim()[1] == 200 and figure.axes[1].get_ylim()[0] != -3


def test_custom_y_axes_plot_only_the_curves_of_the_file_with_no_warning_for_the_others(tmp_path):
    # pH is not in this file, so it is in no axis of it in the table: nothing to warn.
    assert plot_file(custom_config(y1_columns=(UV, "pH (pH)")), custom_file(tmp_path), tmp_path) == []
    assert (tmp_path / "custom.png").exists()


def test_custom_y_axes_leave_out_with_no_warning_a_curve_not_in_the_axis_in_this_file(tmp_path, monkeypatch):
    # COND is chosen for Y1 and Y2, but in this file only for Y2 (user_y1 False).
    path = custom_file(tmp_path)
    cfg = custom_config(y1_columns=(UV, COND), y2_columns=(COND,))
    table = window_table(cfg, tmp_path)
    table.loc[named(table, COND), "user_y1"] = False
    figure = plot_and_keep_figure(monkeypatch, cfg, path, tmp_path, table)
    plt.close(figure)

    assert [len(axes.get_lines()) for axes in figure.axes] == [1, 1]
    assert plot_file(cfg, path, tmp_path, table) == []


def test_custom_y_axes_warn_about_a_chosen_curve_in_another_unit(tmp_path):
    path = write_asc(tmp_path, "mixed.asc", [("UV1_280nm", "ml", "mAU"), ("Cond", "min", "mS/cm")])
    cfg = custom_config(y1_columns=(UV,), y2_columns=("Run:10_Cond min (mS/cm)",))
    assert plot_file(cfg, path, tmp_path) == ["Run:10_Cond min (mS/cm) is in min, not ml"]


def test_custom_y_axes_with_none_of_the_chosen_curves_in_the_file_is_not_plotted(tmp_path):
    with pytest.raises(ValueError, match="none of the chosen curves"):
        plot_file(custom_config(y1_columns=("pH (pH)",)), custom_file(tmp_path), tmp_path)
    assert not (tmp_path / "custom.png").exists()


def test_custom_y_axes_plot_curves_that_the_program_does_not_know(tmp_path, monkeypatch):
    # Any curve of the file can be chosen, not only UV, Cond, Conc or Frac: here pH and pressure.
    # The file is written as an export: a line with the curve names and a line with the units.
    lines = [
        "UV 1_280\t\tpH\t\tPreC pressure\t",
        "ml\tmAU\tml\tpH\tml\tMPa",
    ] + [f"{i},0\t{i * 10},0\t{i},0\t7,{i}\t{i},0\t0,3{i}" for i in range(10)]
    path = tmp_path / "ph_and_pressure.asc"
    path.write_text("\n".join(lines), encoding="latin-1")
    cfg = custom_config(y1_columns=("pH ml (pH)",), y2_columns=("PreC pressure ml (MPa)",))

    figure = plot_and_keep_figure(monkeypatch, cfg, path, tmp_path)
    plt.close(figure)

    assert [axes.get_ylabel() for axes in figure.axes] == ["pH (pH)", "PreC pressure (MPa)"]
    assert [len(axes.get_lines()) for axes in figure.axes] == [1, 1]


def test_custom_y_axis_label_has_no_parentheses_for_a_curve_without_unit(tmp_path, monkeypatch):
    # "Text" is not a unit (see is_accepted_unit): the column is only "Foo Text", and so is the label of its axis.
    lines = [
        "UV 1_280\t\tFoo\tFoo Text",
        "ml\tmAU\tml\t",
    ] + [f"{i},0\t{i * 10},0\t{i},0\t{i}" for i in range(10)]
    path = tmp_path / "no_unit.asc"
    path.write_text("\n".join(lines), encoding="latin-1")
    cfg = custom_config(y1_columns=("Foo Text",))

    figure = plot_and_keep_figure(monkeypatch, cfg, path, tmp_path)
    plt.close(figure)

    assert figure.axes[0].get_ylabel() == "Foo Text"


def test_custom_y_axis_label_of_curves_with_and_without_unit_shows_only_the_units_found(tmp_path, monkeypatch):
    lines = [
        "UV 1_280\t\tFoo\tFoo Text",
        "ml\tmAU\tml\t",
    ] + [f"{i},0\t{i * 10},0\t{i},0\t{i}" for i in range(10)]
    path = tmp_path / "mixed_units.asc"
    path.write_text("\n".join(lines), encoding="latin-1")
    cfg = custom_config(y1_columns=("UV 1_280 ml (mAU)", "Foo Text"))

    figure = plot_and_keep_figure(monkeypatch, cfg, path, tmp_path)
    plt.close(figure)

    # In the order of the table (the order of the columns in the file).
    assert figure.axes[0].get_ylabel() == "UV 1_280 / Foo Text (mAU)"


def test_custom_categorical_axis_draws_bars_with_names_like_the_fractions(tmp_path, monkeypatch):
    # Y1 numeric (280 nm) and Y2 categorical (the fractions): Y2 has bars and names, from 0 to 1.
    path = write_asc(tmp_path, "uv_and_frac.asc", [("UV1_280nm", "ml", "mAU"), ("Fraction", "ml", "Fraction")])
    cfg = custom_config(y1_columns=(UV,), y2_columns=(FRACTION,), y2_type="cat")

    figure = plot_and_keep_figure(monkeypatch, cfg, path, tmp_path)
    plt.close(figure)

    y1, y2 = figure.axes
    assert len(y1.get_lines()) == 1 and len(y1.patches) == 0
    assert len(y2.get_lines()) == 0 and len(y2.patches) > 0 and len(y2.texts) > 0
    assert y2.get_ylim() == (0, 1)
    # With "Use File Units" unmarked, the fraction has the fixed unit, as in the standard mode.
    assert y2.get_ylabel() == "Fraction (num)"


def test_custom_categorical_axis_of_the_fractions_has_the_options_of_the_fractions(tmp_path, monkeypatch):
    path = write_asc(tmp_path, "uv_and_frac.asc", [("UV1_280nm", "ml", "mAU"), ("Fraction", "ml", "Fraction")])
    cfg = custom_config(y1_columns=(UV,), y2_columns=(FRACTION,), y2_type="cat",
                        selected_fractions='20', **ONLY_SELECTED)

    figure = plot_and_keep_figure(monkeypatch, cfg, path, tmp_path)
    plt.close(figure)

    y2 = figure.axes[1]
    assert [text.get_text() for text in y2.texts] == ["20"]
    assert len(y2.patches) == 1


def test_custom_categorical_axis_hides_the_names_with_no_fraction_names_marked(tmp_path, monkeypatch):
    path = write_asc(tmp_path, "uv_and_frac.asc", [("UV1_280nm", "ml", "mAU"), ("Fraction", "ml", "Fraction")])
    cfg = custom_config(y1_columns=(UV,), y2_columns=(FRACTION,), y2_type="cat",
                        fraction_names_auto=False)

    figure = plot_and_keep_figure(monkeypatch, cfg, path, tmp_path)
    plt.close(figure)

    assert len(figure.axes[1].texts) == 0
    assert len(figure.axes[1].patches) == 10


def test_standard_fractions_hide_the_names_with_no_fraction_names_marked(tmp_path, monkeypatch):
    path = write_asc(tmp_path, "uv_and_frac.asc", [("UV1_280nm", "ml", "mAU"), ("Fraction", "ml", "Fraction")])
    cfg = PlotConfig(x_unit="ml", plot_pdf=False, plot_cond=False, plot_grad=False, fraction_names_auto=False)

    figure = plot_and_keep_figure(monkeypatch, cfg, path, tmp_path)
    plt.close(figure)

    assert len(figure.axes[0].texts) == 0


def test_custom_categorical_axis_with_marks_is_in_the_legend(tmp_path, monkeypatch):
    # Even with no "Show Selected" marked, which keeps the fractions of the standard plot out of the legend.
    path = write_asc(tmp_path, "uv_and_frac.asc", [("UV1_280nm", "ml", "mAU"), ("Fraction", "ml", "Fraction")])
    cfg = custom_config(y1_columns=(UV,), y2_columns=(FRACTION,), y2_type="cat")

    figure = plot_and_keep_figure(monkeypatch, cfg, path, tmp_path)
    plt.close(figure)

    legend_names = [text.get_text() for axes in figure.axes if axes.get_legend()
                    for text in axes.get_legend().get_texts()]
    assert legend_names == ["Run:10_UV1_280nm", "Fraction"]


def test_standard_plot_follows_the_y_axes_lists_and_puts_the_other_curves_on_their_axes(tmp_path, monkeypatch):
    # The gradient is marked in Y1; the absorbance and the conductivity in none: they have the axes of their kinds.
    cfg = AxesConfig(x_unit="ml", plot_pdf=False, plot_frac=False, y1_columns=(CONC,))
    figure = plot_and_keep_figure(monkeypatch, cfg, custom_file(tmp_path), tmp_path)
    plt.close(figure)

    assert [axes.get_ylabel() for axes in figure.axes] == ["Absorbance 280nm (mAU) / Gradient (%)", "Conductivity (mS/cm)"]
