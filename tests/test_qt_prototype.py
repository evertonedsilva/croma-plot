"""Tests of the new window: its files and plots with no window, and then the window, clicked as the user does."""
import os
import shutil

import pytest

pytest.importorskip("PySide6")
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")  # no window on the screen

from PySide6.QtWidgets import QApplication  # noqa: E402

import plotting  # noqa: E402
import qt_prototype  # noqa: E402
from qt_prototype import Folder, ImportOptionsDialog, PlotOptions, PrototypeWindow  # noqa: E402
from reader import ImportOptions  # noqa: E402

# An example with UV, gradient, conductivity and fractions.
FULL_EXAMPLE = "HiTrap Chelating HP 5mL.txt"
ALL_ON = PlotOptions(x_unit="ml")
WITH_UNITS = "UV 1_280\t\tCond\t\nml\tmAU\tml\tmS/cm\n" + "\n".join(f"{i},0\t{i * 10},0\t{i},0\t{i},5" for i in range(10))
TWO_WAVELENGTHS = "UV 1_280\t\tUV 2_254\t\nml\tmAU\tml\tmAU\n" + "\n".join(f"{i},0\t{i * 10},0\t{i},0\t{i},5" for i in range(10))
WITHOUT_UNITS = "Run:10_UV1_280nm\tRun:10_UV1_280nm\n" + "\n".join(f"{i},0\t{i * 10},0" for i in range(10))


@pytest.fixture(scope="module")
def full_folder(tmp_path_factory):
    folder = tmp_path_factory.mktemp("full")
    shutil.copy(os.path.join("examples", FULL_EXAMPLE), folder)
    return str(folder)


@pytest.fixture
def run(full_folder):
    return Folder(full_folder).runs[FULL_EXAMPLE]


def y_labels(run):
    return " ".join(axes.get_ylabel() for axes in run.figure.axes)


def bars(run):
    """How many bars the plot has: only the fractions have them."""
    return sum(len(axes.patches) for axes in run.figure.axes)


def test_every_kind_of_curve_is_plotted_with_all_the_switches_on(run):
    run.draw(ALL_ON)

    assert len(run.curves) == 3
    assert all(name in y_labels(run) for name in ("Absorbance", "Gradient", "Conductivity"))
    assert bars(run) > 0


@pytest.mark.parametrize("option, name", [("uv", "Abs"), ("gradient", "Gradient"), ("conductivity", "Conductivity")])
def test_a_switch_off_takes_its_curve_out_of_the_plot(run, option, name):
    run.draw(PlotOptions(x_unit="ml", **{option: False}))

    assert len(run.curves) == 2
    assert name not in y_labels(run)


def test_the_switch_of_the_fractions_off_takes_out_their_bars_and_names(run):
    run.draw(PlotOptions(x_unit="ml", fractions=False))

    assert len(run.curves) == 3
    assert bars(run) == 0
    assert not any(axes.texts for axes in run.figure.axes)


def test_with_all_the_switches_off_there_is_a_message_and_the_plot_comes_back(run):
    run.draw(PlotOptions(uv=False, gradient=False, conductivity=False, fractions=False, x_unit="ml"))
    assert run.figure is None
    assert "nothing to plot" in run.problem
    assert run.curves == []

    run.draw(ALL_ON)
    assert run.figure is not None
    assert run.problem == ""


def test_a_selected_fraction_has_one_more_bar_and_stays_selected_with_the_switch_off_and_on(run):
    run.draw(ALL_ON)
    before = bars(run)
    run.selected = {run.fractions[3].name}
    run.draw(ALL_ON)
    assert bars(run) == before + 1

    run.draw(PlotOptions(x_unit="ml", fractions=False))
    run.draw(ALL_ON)
    assert bars(run) == before + 1


def test_the_tubes_have_their_colors_before_the_plot(run):
    # The tints come from the file, not from the curves in the plot.
    assert run.figure is None
    assert max(fraction.tint for fraction in run.fractions) == 1


def test_the_same_options_do_not_draw_the_plot_again(run):
    run.draw(ALL_ON)
    figure = run.figure
    run.draw(ALL_ON)
    assert run.figure is figure


def test_the_figure_has_the_size_and_the_language_of_the_options(run):
    run.draw(PlotOptions(x_unit="ml", width_cm=10, height_cm=8, lang="pt"))

    width, height = run.figure.get_size_inches()
    assert (round(width / 0.3937, 2), round(height / 0.3937, 2)) == (10, 8)
    assert run.figure.axes[0].get_xlabel() == "Eluição (mL)"


def test_a_folder_with_no_x_unit_is_plotted(tmp_path):
    (tmp_path / "run.asc").write_text(WITHOUT_UNITS, encoding="latin-1")
    folder = Folder(str(tmp_path))
    run = folder.runs["run.asc"]
    run.draw(PlotOptions(x_unit=folder.x_unit("—")))
    assert run.problem == ""
    assert len(run.curves) == 1


# The window.

@pytest.fixture(scope="module")
def app():
    return QApplication.instance() or QApplication([])


@pytest.fixture
def folders(tmp_path):
    source, destination = tmp_path / "source", tmp_path / "destination"
    source.mkdir()
    destination.mkdir()
    return source, destination


@pytest.fixture
def window(app, folders, monkeypatch):
    """The window with no folder yet. window.messages has the texts of the messages shown."""
    window = PrototypeWindow()
    window.messages = []
    for name in ("warn", "inform", "show_report"):
        monkeypatch.setattr(qt_prototype, name, lambda parent, title, message: window.messages.append(message))
    monkeypatch.setattr(qt_prototype, "show_balloon", lambda widget, problem: window.messages.append(problem))
    yield window
    window.plot_card.redraw_timer.stop()
    window.deleteLater()


def choose(monkeypatch, window, folders, text=WITH_UNITS, name="run.asc"):
    """Write a file with the text in the Source folder and choose the two folders."""
    source, destination = folders
    (source / name).write_text(text, encoding="latin-1")
    for button, folder in ((window.options.source_button, source), (window.options.destination_button, destination)):
        monkeypatch.setattr(qt_prototype.QFileDialog, "getExistingDirectory", lambda *args, folder=folder: str(folder))
        button.click()


def saved(folders):
    return sorted(path.name for path in folders[1].iterdir())


def preview(window):
    """The run in the preview, after the change of an option."""
    window.plot_card.redraw_timer.stop()
    window.plot_card.redraw()
    return window.plot_card.view.run


def test_plot_with_no_folder_warns(window):
    window.plot_button.click()
    assert window.messages == ["Choose the Source and Destination folders"]


def test_canceling_the_choice_of_a_folder_changes_nothing(window, monkeypatch):
    monkeypatch.setattr(qt_prototype.QFileDialog, "getExistingDirectory", lambda *args: "")
    window.options.source_button.click()
    window.options.destination_button.click()
    assert window.folder is None and window.destination == "" and window.messages == []


def test_choosing_the_source_shows_the_first_file(window, folders, monkeypatch):
    (folders[0] / "other.txt").write_text(WITH_UNITS, encoding="latin-1")
    choose(monkeypatch, window, folders)

    assert window.messages == ["2 files were read successfully"]
    assert window.tabs.names == ["other.txt", "run.asc"]
    assert window.plot_card.view.run.file == "other.txt"
    assert len(window.plot_card.view.run.curves) == 2
    assert window.options.source_field.text() == str(folders[0])


def test_an_empty_folder_and_a_file_that_cannot_be_read_are_told(window, folders, monkeypatch):
    monkeypatch.setattr(qt_prototype.QFileDialog, "getExistingDirectory", lambda *args: str(folders[0]))
    window.options.source_button.click()
    assert "Empty folder" in window.messages[-1]
    assert window.plot_card.view.run.problem == window.NO_FILES

    (folders[0] / "bad.txt").write_text("only\ntext\nhere", encoding="latin-1")
    window.options.refresh_button.click()
    assert "Not read" in window.messages[-1] and "bad.txt" in window.messages[-1]


@pytest.mark.parametrize("join", [False, True])
def test_plot_saves_the_plots_with_the_values_read_with_the_folder(window, folders, monkeypatch, join):
    choose(monkeypatch, window, folders)
    monkeypatch.setattr(plotting, "read_export_file", lambda *args, **kwargs: pytest.fail("the file was read again"))
    if join:
        window.options.join.click()
    window.plot_button.click()

    name = "source" if join else "run"
    assert saved(folders) == [f"{name}.pdf", f"{name}.png"]


def test_the_formats_choose_the_files_and_the_last_one_stays(window, folders, monkeypatch):
    choose(monkeypatch, window, folders)
    window.options.pdf.click()
    window.options.png.click()
    assert window.options.png.isChecked()
    assert "output" in window.messages[-1]
    window.plot_button.click()
    assert saved(folders) == ["run.png"]


def test_one_plot_per_curve_and_join_all_files_are_never_both_on(window, folders, monkeypatch):
    choose(monkeypatch, window, folders)
    join, separate = window.options.join, window.options.separate
    separate.click()
    join.click()
    assert (join.isChecked(), separate.isChecked()) == (True, False)
    separate.click()
    assert (join.isChecked(), separate.isChecked()) == (False, True)
    window.options.pdf.click()
    window.plot_button.click()
    assert saved(folders) == ["run - Cond.png", "run - UV 1_280.png"]


def test_pick_found_ones_plots_only_the_marked_wavelengths(window, folders, monkeypatch):
    choose(monkeypatch, window, folders, TWO_WAVELENGTHS)
    options = window.options
    assert len(preview(window).curves) == 2
    assert not options.wavelengths.isEnabled()

    options.pick.click()
    assert options.wavelengths.isEnabled() and not options.uv.isChecked()
    assert options.wavelengths.chosen == ["280"]
    assert len(preview(window).curves) == 1

    next(action for action in options.wavelengths.menu().actions() if action.text() == "254").trigger()
    assert options.wavelengths.chosen == ["280", "254"]
    assert len(preview(window).curves) == 2

    options.wavelengths.menu().actions()[0].trigger()  # "—"
    window.plot_button.click()
    assert "Choose a wavelength" in window.messages[-1]

    options.uv.click()
    assert not options.pick.isChecked() and not options.wavelengths.isEnabled()


def test_a_wrong_size_goes_back_to_the_default_and_plot_warns_while_it_is_typed(window, folders, monkeypatch):
    choose(monkeypatch, window, folders)
    window.options.width_field.setText("abc")
    window.plot_button.click()
    assert window.messages[-1] == "Width (cm) must be a number"
    assert saved(folders) == []

    window.options.width_field.editingFinished.emit()
    assert window.options.width_field.text() == "17"

    window.options.width_field.setText("12")
    window.options.width_field.editingFinished.emit()
    assert round(preview(window).figure.get_size_inches()[0] / 0.3937, 2) == 12


def test_the_language_changes_the_preview(window, folders, monkeypatch):
    choose(monkeypatch, window, folders)
    window.options.portuguese.click()
    assert preview(window).figure.axes[0].get_xlabel() == "Eluição (mL)"


def test_refresh_reads_the_folder_again_with_the_open_file_and_the_selected_fractions(window, folders, monkeypatch):
    with_fractions = "UV 1_280\t\tFraction\t\nml\tmAU\tml\tFraction\n" + "\n".join(
        f"{i},0\t{i * 10},0\t{i},0\tA{i}" for i in range(10))
    (folders[0] / "a.txt").write_text(WITH_UNITS, encoding="latin-1")
    choose(monkeypatch, window, folders, with_fractions)
    window.tabs.current = 1
    window.show_file()
    window.plot_card.toggle_fraction(2)

    (folders[0] / "run.asc").write_text(with_fractions.replace("280", "254"), encoding="latin-1")
    window.options.refresh_button.click()
    assert window.plot_card.view.run.file == "run.asc"
    assert window.plot_card.selected_field.text() == "A2"
    assert window.options.wavelengths.found == ["254", "280"]


def test_the_x_unit_box_chooses_the_files_that_are_plotted(window, folders, monkeypatch):
    (folders[0] / "time.txt").write_text(WITH_UNITS.replace("ml", "min"), encoding="latin-1")
    choose(monkeypatch, window, folders)
    assert [window.x_unit_box.itemText(i) for i in range(window.x_unit_box.count())] == ["ml", "min", "—"]
    assert window.plot_card.view.run.problem == ""

    window.x_unit_box.setCurrentText("min")
    assert "not min" in preview(window).problem


def test_import_options_read_the_folder_again_with_them(window, folders, monkeypatch):
    choose(monkeypatch, window, folders, WITH_UNITS.replace("\t", "~"))
    # The separator is not found by itself: the file has no curve.
    assert window.plot_card.view.run.curves == []

    def click(dialog):
        dialog.separator_choice.setCurrentText("Other")
        dialog.separator_field.setText("~")
        dialog.ok_button.click()
        return dialog.result()

    monkeypatch.setattr(ImportOptionsDialog, "exec", click)
    window.options.import_button.click()
    assert window.import_options == ImportOptions(separator="~")
    assert window.messages[-1] == "1 file was read successfully"
    assert len(window.plot_card.view.run.curves) == 2


def test_import_options_with_a_problem_stay_open(app, window):
    dialog = ImportOptionsDialog(window, ImportOptions())
    dialog.header_choice.setCurrentText("Custom")
    dialog.header_field.setText("")
    dialog.ok_button.click()
    assert dialog.options == ImportOptions() and not dialog.result()
    assert "Header lines" in window.messages[-1]


def test_plot_saves_what_the_preview_shows(window, folders, monkeypatch):
    """The settings and the table of PLOT are the ones of the preview, with the selected fractions of each file."""
    shutil.copy(os.path.join("examples", FULL_EXAMPLE), folders[0])
    choose(monkeypatch, window, folders)
    window.plot_card.toggle_fraction(3)
    window.options.gradient.click()
    calls = []
    monkeypatch.setattr(plotting, "save_plot", lambda cfg, items, name, *args: calls.append(
        (name, sum(len(axes.patches) for axes in plotting.plt.gcf().axes), len(plotting.plt.gcf().axes))))
    window.plot_button.click()
    monkeypatch.undo()

    run = preview(window)
    assert calls[0] == ("HiTrap Chelating HP 5mL", bars(run), len(run.figure.axes))
