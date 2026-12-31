"""Tests of the main window: its files and plots with no window, and then the window, clicked as the user does."""
import os
import shutil

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")  # no window on the screen

from PySide6.QtWidgets import QApplication  # noqa: E402

import chroma_plot_gui  # noqa: E402
import manual_windows  # noqa: E402
import plotting  # noqa: E402
import qt_widgets  # noqa: E402
from chroma_plot_gui import ImportOptionsDialog, MainWindow  # noqa: E402
from config import PlotConfig  # noqa: E402
from folder_model import DEFAULT_CHOICE, Folder  # noqa: E402
from manual_windows import (AxisLabelsByFile, ManualEdit, ManualFormat, MarksFormat, NamesFormat,  # noqa: E402
                            PickValuesDialog)
from reader import ImportOptions, NO_UNIT  # noqa: E402


# An example with UV, gradient, conductivity and fractions.
FULL_EXAMPLE = "HiTrap Chelating HP 5mL.txt"
WITH_UNITS = "UV 1_280\t\tCond\t\nml\tmAU\tml\tmS/cm\n" + "\n".join(f"{i},0\t{i * 10},0\t{i},0\t{i},5" for i in range(10))
TWO_WAVELENGTHS = "UV 1_280\t\tUV 2_254\t\nml\tmAU\tml\tmAU\n" + "\n".join(f"{i},0\t{i * 10},0\t{i},0\t{i},5" for i in range(10))
WITH_FRACTIONS = "UV 1_280\t\tFraction\t\nml\tmAU\tml\tFraction\n" + "\n".join(
    f"{i},0\t{i * 10},0\t{i},0\t{'Waste' if i == 9 else f'A{i}'}" for i in range(10))
WITHOUT_UNITS = "Run:10_UV1_280nm\tRun:10_UV1_280nm\n" + "\n".join(f"{i},0\t{i * 10},0" for i in range(10))
NO_NAMES = "\n".join(f"{i},0\t{i * 10},0" for i in range(10))


@pytest.fixture(scope="module")
def full_path(tmp_path_factory):
    folder = tmp_path_factory.mktemp("full")
    shutil.copy(os.path.join("examples", FULL_EXAMPLE), folder)
    return str(folder)


def draw(folder, uv=True, gradient=True, conductivity=True, fractions=True, **settings):
    """The run of the example, with the switches of the curves as given."""
    folder.choose_curves(((), uv, gradient, conductivity, fractions))
    cfg = PlotConfig(x_unit="ml", all_wavelengths=uv, plot_grad=gradient, plot_cond=conductivity, plot_frac=fractions,
                     **{"frac_marks_selected": True, **settings})
    run = folder.runs[FULL_EXAMPLE]
    run.draw(folder, cfg)
    return run


@pytest.fixture
def folder(full_path):
    folder = Folder(full_path)
    folder.write_x_units("ml", False)
    return folder


def y_labels(run):
    return " ".join(axes.get_ylabel() for axes in run.figure.axes)


def bars(run):
    """How many bars the plot has: only the fractions have them."""
    return sum(len(axes.patches) for axes in run.figure.axes)


def test_every_kind_of_curve_is_plotted_with_all_the_switches_on(folder):
    run = draw(folder)
    assert len(run.curves) == 3
    assert all(name in y_labels(run) for name in ("Absorbance", "Gradient", "Conductivity"))
    assert bars(run) > 0


@pytest.mark.parametrize("option, name", [("uv", "Abs"), ("gradient", "Gradient"), ("conductivity", "Conductivity")])
def test_a_switch_off_takes_its_curve_out_of_the_plot(folder, option, name):
    run = draw(folder, **{option: False})
    assert len(run.curves) == 2
    assert name not in y_labels(run)


def test_the_switch_of_the_fractions_off_takes_out_their_bars_and_names(folder):
    run = draw(folder, fractions=False)
    assert len(run.curves) == 3
    assert bars(run) == 0
    assert not any(axes.texts for axes in run.figure.axes)


def test_with_all_the_switches_off_there_is_a_message_and_the_plot_comes_back(folder):
    run = draw(folder, False, False, False, False)
    assert run.figure is None
    assert "No curve of this file is on" in run.problem
    assert run.curves == []

    draw(folder)
    assert run.figure is not None
    assert run.problem == ""


def test_a_selected_fraction_has_one_more_bar_and_stays_selected_with_the_switch_off_and_on(folder):
    run = draw(folder)
    before = bars(run)
    run.selected = {run.fractions[3].name}
    draw(folder)
    assert bars(run) == before + 1

    draw(folder, fractions=False)
    draw(folder)
    assert bars(run) == before + 1


def test_the_tubes_have_their_colors_before_the_plot(folder):
    # The tints come from the file, not from the curves in the plot.
    run = folder.runs[FULL_EXAMPLE]
    assert run.figure is None
    assert max(fraction.tint for fraction in run.fractions) == 1


def test_the_same_settings_and_table_do_not_draw_the_plot_again(folder):
    run = draw(folder)
    figure = run.figure
    run.draw(folder, PlotConfig(x_unit="ml", frac_marks_selected=True, wavelengths=("280",)))
    run.draw(folder, run.drawn_with[0])
    assert run.figure is figure
    folder.write_label(0, "Volume")
    run.draw(folder, run.drawn_with[0])
    assert run.figure is not figure and run.figure.axes[0].get_xlabel() == "Volume"


def test_the_fraction_under_the_cursor_follows_the_conversion_of_the_x_axis(folder):
    run = draw(folder)
    fraction = run.fractions[5]
    middle = (fraction.start + fraction.end) / 2
    assert run.fraction_at(middle) == 5
    draw(folder, convert_x_unit=True, convert_to_unit="min", conversion_factor=2)
    assert run.x_unit == "min"
    assert run.fraction_at(middle * 2) == 5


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
    window = MainWindow()
    window.messages = []
    for name in ("warn", "inform", "show_report"):
        monkeypatch.setattr(qt_widgets, name, lambda parent, title, message: window.messages.append(message))
    monkeypatch.setattr(qt_widgets, "show_balloon", lambda widget, problem: window.messages.append(problem))
    yield window
    window.plot_card.redraw_timer.stop()
    window.deleteLater()


def choose(monkeypatch, window, folders, text=WITH_UNITS, name="run.asc"):
    """Write a file with the text in the Source folder and choose the two folders."""
    source, destination = folders
    (source / name).write_text(text, encoding="latin-1")
    for button, folder in ((window.options.source_button, source), (window.options.destination_button, destination)):
        monkeypatch.setattr(chroma_plot_gui.QFileDialog, "getExistingDirectory", lambda *args, folder=folder: str(folder))
        button.click()


def click_choice(box, text):
    """Choose the text in a box, as a click does."""
    box.setCurrentText(text)
    box.textActivated.emit(text)


def box_texts(box):
    return [box.itemText(position) for position in range(box.count())]


def click_item(button, label):
    """Click on a curve, or on a command, of the list of a button."""
    next(action for action in button.menu().actions() if action.text() == label).trigger()


def type_in(field, text):
    field.setText(text)
    field.setModified(True)
    field.editingFinished.emit()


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
    monkeypatch.setattr(chroma_plot_gui.QFileDialog, "getExistingDirectory", lambda *args: "")
    window.options.source_button.click()
    window.options.destination_button.click()
    assert window.folder.path == "" and window.destination == "" and window.messages == []


def test_choosing_the_source_shows_the_first_file(window, folders, monkeypatch):
    (folders[0] / "other.txt").write_text(WITH_UNITS, encoding="latin-1")
    choose(monkeypatch, window, folders)

    assert window.messages == ["2 files were read successfully"]
    assert window.tabs.names == ["other.txt", "run.asc"]
    assert window.plot_card.view.run.file == "other.txt"
    assert len(window.plot_card.view.run.curves) == 2
    assert window.options.source_field.text() == str(folders[0])


def test_an_empty_folder_and_a_file_that_cannot_be_read_are_told(window, folders, monkeypatch):
    monkeypatch.setattr(chroma_plot_gui.QFileDialog, "getExistingDirectory", lambda *args: str(folders[0]))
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
    (folders[0] / "a.txt").write_text(WITH_UNITS, encoding="latin-1")
    choose(monkeypatch, window, folders, WITH_FRACTIONS)
    window.tabs.current = 1
    window.show_file()
    window.plot_card.toggle_fraction(2)

    (folders[0] / "run.asc").write_text(WITH_FRACTIONS.replace("280", "254"), encoding="latin-1")
    window.options.refresh_button.click()
    assert window.plot_card.view.run.file == "run.asc"
    assert window.plot_card.selected_field.text() == "A2"
    assert window.options.wavelengths.found == ["254", "280"]


def test_the_x_unit_box_chooses_the_files_that_are_plotted(window, folders, monkeypatch):
    (folders[0] / "time.txt").write_text(WITH_UNITS.replace("ml", "min"), encoding="latin-1")
    choose(monkeypatch, window, folders)
    assert box_texts(window.axes.x_unit_box) == ["ml", "min", "—"]
    assert window.plot_card.view.run.problem == ""

    click_choice(window.axes.x_unit_box, "min")
    run = preview(window)
    assert run.problem == "The x axis of this file is in ml, and the plots are in min."
    # The button of the message shows the file again.
    button = window.plot_card.view.unit_button
    assert button.text() == "Show the files in ml" and not button.isHidden()
    button.click()
    assert preview(window).problem == "" and button.isHidden()
    assert window.axes.x_unit_box.currentText() == "ml"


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


# The blocks under the plot.

def test_a_folder_with_no_x_unit_is_plotted_with_the_unit_locked(window, folders, monkeypatch):
    choose(monkeypatch, window, folders, WITHOUT_UNITS)
    axes = window.axes
    assert (axes.correct_x.isChecked(), axes.correct_x.isEnabled(), axes.x_unit_box.isEnabled()) == (True, False, False)
    assert axes.correct_x_field.text() == NO_UNIT
    assert preview(window).figure.axes[0].get_xlabel() == "Elution"
    type_in(axes.correct_x_field, "ml")
    assert preview(window).figure.axes[0].get_xlabel() == "Elution (mL)"


def test_correct_all_x_units_and_the_box_has_its_unit_again_after_it(window, folders, monkeypatch):
    (folders[0] / "time.txt").write_text(WITH_UNITS.replace("ml", "min"), encoding="latin-1")
    choose(monkeypatch, window, folders)
    axes = window.axes
    click_choice(axes.x_unit_box, "min")
    axes.correct_x.click()
    type_in(axes.correct_x_field, "CV")
    assert preview(window).figure.axes[0].get_xlabel() == "Elution (CV)"
    axes.correct_x.click()
    assert axes.x_unit_box.currentText() == "min"
    assert set(window.folder.table["user_x_unit"]) == {"ml", "min", ""}


def test_the_conversion_changes_the_x_axis_and_a_wrong_factor_is_told(window, folders, monkeypatch):
    choose(monkeypatch, window, folders)
    axes = window.axes
    axes.convert.click()
    run = preview(window)
    assert run.figure.axes[0].get_xlabel() == "Elution (min)"
    assert run.curves[0].x.max() == 18
    type_in(axes.factor_field, "abc")
    assert "factor must be a number" in preview(window).problem
    window.plot_button.click()
    assert "factor must be a number" in window.messages[-1] and saved(folders) == []


def test_the_unit_of_the_conversion_factor_follows_the_two_units(window, folders, monkeypatch):
    choose(monkeypatch, window, folders)
    axes = window.axes
    assert axes.factor_unit.text() == "min/ml"
    axes.convert.click()
    type_in(axes.convert_field, "s")
    assert axes.factor_unit.text() == "s/ml"
    axes.correct_x.click()
    type_in(axes.correct_x_field, "CV")
    assert axes.factor_unit.text() == "s/CV"
    type_in(axes.convert_field, "")
    assert axes.factor_unit.text() == ""


def test_typed_limits_are_the_ones_of_the_plot_and_have_to_be_in_order(window, folders, monkeypatch):
    choose(monkeypatch, window, folders)
    limits = window.axes.x_limits
    assert not limits.fields[0].isEnabled()
    for custom in limits.custom:
        custom.click()
    for field, text in zip(limits.fields, ("2", "6")):
        type_in(field, text)
    assert preview(window).figure.axes[0].get_xlim() == (2, 6)
    type_in(limits.fields[1], "1")
    assert window.messages[-1] == "X min has to be less than X max"
    assert limits.fields[1].text() == "160"

    y_limits = window.axes.columns[0].limits
    y_limits.custom[1].click()
    type_in(y_limits.fields[1], "500")
    assert preview(window).figure.axes[0].get_ylim()[1] == 500


def test_the_lists_of_the_y_axes_start_with_the_curves_of_the_plot_and_change_them(window, folders, monkeypatch):
    choose(monkeypatch, window, folders)
    y1, y2, y3 = (column.curves for column in window.axes.columns)
    assert ["280" in y1.text(), "Cond" in y2.text(), "Select here" in y3.text()] == [True] * 3

    click_item(y2, "Cond (mS/cm)")
    assert not window.options.conductivity.isChecked()
    assert len(preview(window).curves) == 1

    click_item(y1, "Cond (mS/cm)")
    assert window.options.conductivity.isChecked()
    run = preview(window)
    assert len(run.figure.axes) == 1 and len(run.curves) == 2

    click_item(y1, "—")
    assert not window.options.uv.isChecked() and not window.options.conductivity.isChecked()
    assert "No curve of this file is on" in preview(window).problem


def test_a_switch_of_the_curves_changes_the_lists(window, folders, monkeypatch):
    choose(monkeypatch, window, folders)
    window.options.conductivity.click()
    assert "Select here" in window.axes.columns[1].curves.text()


def test_a_curve_with_no_type_can_be_plotted_from_the_lists(window, folders, monkeypatch):
    choose(monkeypatch, window, folders, NO_NAMES)
    assert "type of the curves of this file is not known" in preview(window).problem
    y1 = window.axes.columns[0].curves
    click_item(y1, y1.menu().actions()[1].text())
    assert len(preview(window).curves) == 1


def test_the_unit_and_the_type_of_a_y_axis(window, folders, monkeypatch):
    choose(monkeypatch, window, folders)
    y1 = window.axes.columns[0]
    y1.correct.click()
    type_in(y1.unit_field, "AU")
    assert "(AU)" in y_labels(preview(window))
    y1.correct.click()
    assert "(mAU)" in y_labels(preview(window))

    y1.text.click()
    run = preview(window)
    assert len(run.curves) == 1 and bars(run) > 0
    y1.numeric.click()
    assert len(preview(window).curves) == 2


def test_the_names_and_the_units_of_the_file(window, folders, monkeypatch):
    choose(monkeypatch, window, folders, WITH_UNITS.replace("mS/cm", "S/m"))
    assert "Conductivity (mS/cm)" in y_labels(preview(window))
    window.axes.file_units.click()
    assert "Conductivity (S/m)" in y_labels(preview(window))
    window.axes.file_names.click()
    assert "Cond (S/m)" in y_labels(preview(window))


def test_any_columns_as_x_or_y_starts_as_the_pairs_and_each_mode_keeps_its_axes(window, folders, monkeypatch):
    choose(monkeypatch, window, folders)
    axes = window.axes
    axes.any_columns.click()
    y1 = axes.columns[0]
    assert y1.x_box.currentText() == DEFAULT_CHOICE and DEFAULT_CHOICE in y1.curves.text()
    assert not window.options.uv.isEnabled()
    assert len(preview(window).curves) == 2

    labels = box_texts(y1.x_box)[2:]
    _, _, cond_x, cond = labels  # the columns in the order of the file: x, y, x, y
    click_item(y1.curves, cond)
    assert y1.x_box.currentText() == cond_x
    run = preview(window)
    assert len(run.curves) == 1 and window.folder.with_groups

    # The absorbance against the conductivity.
    click_choice(y1.x_box, cond)
    assert preview(window).curves[0].x.max() == 9.5

    axes.pairs.click()
    assert len(preview(window).curves) == 2 and window.options.uv.isEnabled()
    axes.any_columns.click()
    assert y1.x_box.currentText() == cond and len(preview(window).curves) == 1
    window.plot_button.click()
    assert saved(folders) == ["run.pdf", "run.png"]

    click_item(y1.curves, DEFAULT_CHOICE)
    assert not window.folder.with_groups and len(preview(window).curves) == 2


def test_a_group_with_no_x_column_is_told(window, folders, monkeypatch):
    choose(monkeypatch, window, folders)
    window.axes.any_columns.click()
    y1 = window.axes.columns[0]
    click_item(y1.curves, box_texts(y1.x_box)[3])
    click_choice(y1.x_box, "—")
    assert "choose a column for X1" in preview(window).problem


def test_the_marks_of_the_fractions(window, folders, monkeypatch):
    choose(monkeypatch, window, folders, WITH_FRACTIONS)
    window.plot_card.toggle_fraction(2)
    fractions = window.fractions

    def heights():
        axes = preview(window).figure.axes[0]
        low, high = axes.get_ylim()
        return sorted({round(bar.get_height() / (high - low), 3) for bar in axes.patches})

    assert heights() == [0.025, 0.2]
    fractions.marks_low.click()
    assert heights() == [0.2] and bars(preview(window)) == 1
    fractions.marks_all.click()
    fractions.marks_selected.click()
    type_in(window.text_values.mark_height, "30")
    assert heights() == [0.3] and bars(preview(window)) == 9
    fractions.names_all.click()
    assert not any(axes.texts for axes in preview(window).figure.axes)
    fractions.names_selected.click()
    assert [text.get_text() for text in preview(window).figure.axes[0].texts] == ["A2"]


def test_the_selected_fractions_can_be_typed_and_used_in_all_the_files(window, folders, monkeypatch):
    (folders[0] / "other.txt").write_text(WITH_FRACTIONS.replace("A3", "B3"), encoding="latin-1")
    choose(monkeypatch, window, folders, WITH_FRACTIONS)
    field = window.fractions.selected_field
    type_in(field, "A1, B3, A3, Waste")
    assert window.messages[-1] == "Not in this file: A3"
    assert field.text() == "A1,B3,Waste"
    assert [button.isChecked() for button in window.plot_card.buttons[:4]] == [False, True, False, True]
    window.fractions.all_files_button.click()
    assert window.folder.runs["run.asc"].selected_names() == ["A1", "Waste"]


def test_the_format_of_the_plot(window, folders, monkeypatch):
    choose(monkeypatch, window, folders)
    card = window.format
    card.title_italic.click()
    type_in(card.title_size, "20")
    type_in(card.label_size, "14")
    card.graphic_bold.click()
    card.set_line_size.click()
    type_in(card.line_size, "3")
    type_in(card.legend_columns, "1")
    axes = preview(window).figure.axes
    title = next(one.title for one in axes if one.get_title())
    assert (title.get_size(), title.get_style()) == (20, "italic")
    assert (axes[0].xaxis.label.get_size(), axes[0].xaxis.label.get_weight()) == (14, "normal")
    assert axes[0].get_lines()[0].get_linewidth() == 3
    type_in(card.ticks_size, "500")
    assert card.ticks_size.text() == "8" and "between" in window.messages[-1]


def test_the_labels_of_the_axes_show_the_defaults_and_can_be_edited(window, folders, monkeypatch):
    (folders[0] / "other.txt").write_text(WITH_UNITS.replace("280", "254"), encoding="latin-1")
    choose(monkeypatch, window, folders)
    x, y1, y2, y3 = window.format.label_fields
    assert (x.text(), y1.text(), y2.text()) == ("Elution (mL)", "", "Conductivity (mS/cm)")
    assert y1.placeholderText() and not y3.isEnabled()

    # A field that was only visited changes nothing.
    y1.editingFinished.emit()
    assert "254" in y_labels(preview(window))
    type_in(y1, "My UV")
    assert "My UV" in y_labels(preview(window))
    window.options.portuguese.click()
    preview(window)
    assert (x.text(), y1.text()) == ("Eluição (mL)", "My UV")
    type_in(y1, "")
    assert "Absorbância 254nm" in y_labels(preview(window))


def test_the_selected_values_of_the_curves_of_text(window, folders, monkeypatch):
    choose(monkeypatch, window, folders)
    window.axes.columns[1].text.click()  # the conductivity as text
    card = window.text_values
    assert not card.pick_button.isEnabled()
    card.marks_all.click()
    card.marks_selected.click()
    window.plot_button.click()
    assert window.messages[-1] == "Values list is empty"

    def click(dialog):
        dialog.mark(chroma_plot_gui.Qt.Unchecked)
        for item in dialog.items()[1:3]:
            item.setCheckState(chroma_plot_gui.Qt.Checked)
        dialog.ok_button.click()
        return dialog.result()

    monkeypatch.setattr(PickValuesDialog, "exec", click)
    card.pick_button.click()
    assert card.selected_field.text() == "1.5,2.5"
    assert bars(preview(window)) == 2


def test_the_options_stay_when_another_folder_is_chosen(window, folders, monkeypatch, tmp_path):
    choose(monkeypatch, window, folders)
    window.options.conductivity.click()
    window.format.set_line_size.click()
    type_in(window.format.line_size, "4")
    another = tmp_path / "another"
    another.mkdir()
    (another / "new.txt").write_text(WITH_UNITS, encoding="latin-1")
    window.read_folder(str(another))
    run = preview(window)
    assert len(run.curves) == 1 and run.figure.axes[0].get_lines()[0].get_linewidth() == 4


def test_data_shows_the_first_rows_of_the_open_file_with_the_letters_and_the_headers(window, folders, monkeypatch):
    many = "UV 1_280\t\nml\tmAU\n" + "\n".join(f"{i},0\t{i},5" for i in range(50))
    (folders[0] / "other.txt").write_text(WITH_FRACTIONS, encoding="latin-1")
    choose(monkeypatch, window, folders, many)
    data = window.data
    assert not data.body.isHidden()  # it starts open

    def texts(line):
        return [data.table.item(line, column).text() for column in range(data.table.columnCount())]

    assert data.table.horizontalHeaderItem(3).text() == "D: Fraction" and texts(9) == ["9.0", "90.0", "9.0", "Waste"]
    window.tabs.current = 1
    window.show_file()
    assert [data.table.horizontalHeaderItem(column).text() for column in (0, 1)] == ["A: UV 1_280 ml", "B: mAU"]
    assert data.table.rowCount() == 40 and texts(1) == ["1.0", "1.5"]
    assert "run.asc" in data.hint.text()
    data.button.click()
    assert data.body.isHidden()


def test_data_shows_the_file_chosen_in_its_list_and_the_plot_stays(window, folders, monkeypatch):
    (folders[0] / "other.txt").write_text(WITH_FRACTIONS, encoding="latin-1")
    choose(monkeypatch, window, folders)
    data, run = window.data, preview(window)
    assert box_texts(data.file_box) == ["other.txt", "run.asc"] and data.file_box.currentText() == "other.txt"
    click_choice(data.file_box, "run.asc")
    assert "run.asc" in data.hint.text() and data.table.horizontalHeaderItem(0).text() == "A: UV 1_280 ml"
    assert preview(window) is run and window.tabs.current == 0
    window.show_file()  # as after a window to edit by hand: the same file is open
    assert data.file_box.currentText() == "run.asc"
    window.tabs.current = 1
    window.show_file()
    window.tabs.current = 0
    window.show_file()
    assert data.file_box.currentText() == "other.txt" and "other.txt" in data.hint.text()


def test_the_options_of_the_y_axes_are_in_a_group_that_starts_closed(window):
    axes = window.axes
    assert not axes.body.isHidden() and axes.custom.body.isHidden()
    assert all(axes.custom.body.isAncestorOf(widget) for widget in (*axes.columns, axes.distance_field))
    axes.custom.button.click()
    assert not axes.custom.body.isHidden()
    axes.custom.button.click()
    assert axes.custom.body.isHidden() and not axes.body.isHidden()


# The windows to edit by hand.

def with_window(monkeypatch, kind, steps, ok=True):
    """The next window of the kind (a class) that opens is given to steps, and then closed with OK or Cancel."""
    def run(window):
        steps(window)
        (window.ok_button if ok else window.cancel_button).click()
        return window.result()

    monkeypatch.setattr(kind, "exec", run)


def line_of(window, name):
    """(its rows, values and fields) of the curve with the name in "Manual Curve Edit"."""
    return next(line for line in window.lines.values()
                if next(iter(line[2].values())).text() == name)


def cell(window, name, place):
    """The widget of the row of a curve in a column of "Manual Curve Edit" ("switch", "axes", "group", "pick"...)."""
    first = next(iter(line_of(window, name)[2].values()))
    line = window.rows.getItemPosition(window.rows.indexOf(first))[0]
    return window.rows.itemAtPosition(line, 0 if place == "switch" else window.places[place]).widget()


def shown_text(button):
    return button.text().removesuffix("   ▾")


def curve_names(window):
    return [next(iter(fields.values())).text() for _, _, fields in window.lines.values()]


def test_the_windows_with_no_folder_warn(window):
    for button in (window.options.edit_button, window.format.format_button, window.format.by_file_button):
        button.click()
    assert window.messages == ["Choose a Source folder with curves first"] * 3


def test_manual_curve_edit_changes_a_curve_and_cancel_changes_nothing(window, folders, monkeypatch):
    choose(monkeypatch, window, folders)

    def steps(manual):
        assert curve_names(manual) == ["UV 1_280 ml", "Cond ml"]
        _, _, fields = line_of(manual, "UV 1_280 ml")
        fields["user_wavelength"].setText("254")
        fields["user_unit"].setText("AU")

    with_window(monkeypatch, ManualEdit, steps, ok=False)
    window.options.edit_button.click()
    assert "Absorbance 280nm (mAU)" in y_labels(preview(window))
    with_window(monkeypatch, ManualEdit, steps)
    window.options.edit_button.click()
    assert "Absorbance 254nm (AU)" in y_labels(preview(window))
    assert window.options.wavelengths.found == ["254"]
    # The units typed by hand stay, until "Use File Units" is clicked.
    window.options.gradient.click()
    assert "(AU)" in y_labels(preview(window))
    window.axes.file_units.click()
    assert "(mAU)" in y_labels(preview(window))


def test_manual_curve_edit_by_file_and_its_buttons(window, folders, monkeypatch):
    (folders[0] / "bad.txt").write_text("only\ntext\nhere", encoding="latin-1")
    (folders[0] / "other.txt").write_text(WITH_UNITS, encoding="latin-1")
    choose(monkeypatch, window, folders)

    def steps(manual):
        manual.file_button.click()
        assert len(manual.lines) == 4
        assert any("Not read" in label.text() for label in manual.findChildren(manual_windows.QLabel))
        first = next(iter(manual.lines.values()))[2]
        first["user_full_name_curve"].setText("Mine")
        manual.curve_button.click()
        assert "As in Files" in curve_names(manual)
        manual.suggest_button.click()
        assert curve_names(manual) == ["UV 1_280", "Cond"]
        manual.reset_button.click()
        assert curve_names(manual) == ["UV 1_280 ml", "Cond ml"]
        manual.file_button.click()
        # The switch of a file turns all its curves off, and on again.
        file = next(switch for switch in manual.findChildren(qt_widgets.Switch) if switch.text() == "File: other.txt")
        file.click()
        assert not manual.all_switch.isChecked()
        assert not next(iter(manual.lines.values()))[2]["user_unit"].isEnabled()

    with_window(monkeypatch, ManualEdit, steps)
    window.options.edit_button.click()
    assert "No curve of this file is on" in window.folder.runs["other.txt"].problem
    assert not window.folder.table.loc[window.folder.table["file"] == "other.txt", "user_enabled"].any()


def test_the_type_of_manual_curve_edit_follows_the_kind_and_can_be_chosen(window, folders, monkeypatch):
    choose(monkeypatch, window, folders)

    def steps(manual):
        fields, pick = line_of(manual, "Cond ml")[2], cell(manual, "Cond ml", "pick")
        kind, data_type = fields["user_kind"], fields["user_data_type"]
        assert (data_type.currentText(), pick.isEnabled(), fields["user_wavelength"].isEnabled()) == ("Numeric", False, False)
        kind.setCurrentText("Fraction")
        assert (data_type.currentText(), pick.isEnabled()) == ("Text", True)
        kind.setCurrentText("Conductivity")
        assert (data_type.currentText(), pick.isEnabled()) == ("Numeric", False)
        kind.setCurrentText("Fraction")

        with_window(monkeypatch, PickValuesDialog, lambda dialog: dialog.items()[2].setCheckState(chroma_plot_gui.Qt.Checked))
        pick.click()
        assert fields["user_selected_fractions"].text() == "2.5"

    with_window(monkeypatch, ManualEdit, steps)
    window.options.edit_button.click()
    run = window.plot_card.view.run
    assert len(run.fractions) == 10 and run.selected_names() == ["2.5"]
    assert window.fractions.selected_field.text() == "2.5" and len(window.plot_card.buttons) == 10


def test_manual_curve_edit_chooses_the_y_axes(window, folders, monkeypatch):
    choose(monkeypatch, window, folders)

    def steps(manual):
        axes = cell(manual, "Cond ml", "axes")
        assert [shown_text(cell(manual, name, "axes")) for name in curve_names(manual)] == ["Y1", "Y2"]
        click_item(axes, "Y1")
        assert shown_text(axes) == "Y1, Y2"
        click_item(axes, "Y2")
        assert shown_text(axes) == "Y1"

    with_window(monkeypatch, ManualEdit, steps)
    window.options.edit_button.click()
    run = preview(window)
    assert len(run.figure.axes) == 1 and len(run.curves) == 2


@pytest.mark.parametrize("chosen, warned", [("ml", True), ("min", False)])
def test_manual_curve_edit_chooses_the_x_unit_and_tells_the_curves_left_out(window, folders, monkeypatch, chosen, warned):
    choose(monkeypatch, window, folders)
    window.messages.clear()

    def steps(manual):
        line_of(manual, "Cond ml")[2]["user_x_unit"].setText("min")
        assert any("X unit is min, not ml" in label.text() for label, *_ in manual.obs)
        assert manual.x_units() == ["ml", "min", "—"]
        manual.x_unit_box.addItem("min")
        manual.x_unit_box.setCurrentText(chosen)

    with_window(monkeypatch, ManualEdit, steps)
    window.options.edit_button.click()
    assert window.axes.x_unit_box.currentText() == chosen
    assert [text.splitlines()[1:] for text in window.messages] == ([["run.asc: Cond ml (min)"]] if warned else [])


def test_the_groups_of_manual_curve_edit(window, folders, monkeypatch):
    choose(monkeypatch, window, folders)
    window.axes.any_columns.click()
    for column, label in zip(window.axes.columns, ("Col B (mAU)", "Col D (mS/cm)")):
        click_item(column.curves, label)

    def steps(manual):
        group = cell(manual, "UV 1_280", "group")
        assert shown_text(group) == "Col B (mAU)" and shown_text(cell(manual, "UV 1_280", "axes")) == "Y1"
        assert not cell(manual, "Col B", "group").isEnabled()
        # Only an X: it is not a curve.
        assert not line_of(manual, "UV 1_280")[2]["user_kind"].isEnabled()
        assert line_of(manual, "Col B")[2]["user_kind"].isEnabled()
        group.menu().aboutToShow.emit()
        click_item(group, "Col D (mS/cm)")
        assert shown_text(group) == "Col B (mAU) +1" and shown_text(cell(manual, "Cond", "group")) == "—"
        click_item(cell(manual, "UV 1_280", "axes"), "Y2")
        assert [shown_text(cell(manual, name, "axes")) for name in ("UV 1_280", "Col B", "Col D")] == ["Y2"] * 3

    with_window(monkeypatch, ManualEdit, steps)
    window.options.edit_button.click()
    assert "+1" in window.axes.columns[1].curves.text() and len(preview(window).curves) == 2


def test_manual_curve_format_changes_how_a_curve_is_drawn(window, folders, monkeypatch):
    choose(monkeypatch, window, folders)

    def steps(manual):
        name, data_type, draw_as, color, size, style = manual.lines[0]
        name.setText("My curve")
        name.textEdited.emit("My curve")
        monkeypatch.setattr(manual_windows.QColorDialog, "getColor", lambda *args: manual_windows.QColor("#123456"))
        click_item(color, "Choose...")
        size_field = size.findChildren(manual_windows.QLineEdit)[0]
        size_field.setText("2.5")
        size_field.textEdited.emit("2.5")
        style.setCurrentIndex(style.findData("dotted"))
        style.activated.emit(style.currentIndex())
        # Another drawing has its own size and styles.
        other = manual.lines[1]
        click_choice(other[2], "Point")
        assert other[4].findChildren(manual_windows.QLineEdit)[0].text() == "3" and other[5].findData("^") >= 0
        click_choice(other[2], "Bar")
        assert not other[5].isEnabled()
        click_choice(other[2], "Line")

    with_window(monkeypatch, ManualFormat, steps)
    window.format.format_button.click()
    window.axes.file_names.click()
    run = preview(window)
    line = run.figure.axes[0].get_lines()[0]
    assert (line.get_color(), line.get_linewidth(), line.get_label()) == ("#123456", 2.5, "My curve")
    assert line.get_linestyle() not in ("-", "None")


def test_manual_curve_format_does_not_close_with_a_wrong_size_and_locks_the_curves_off(window, folders, monkeypatch):
    choose(monkeypatch, window, folders)
    manual = ManualFormat(window, window.folder)
    size = manual.lines[0][4].findChildren(manual_windows.QLineEdit)[0]
    size.setText("0")
    size.textEdited.emit("0")
    manual.ok_button.click()
    assert "UV 1_280 (mAU): Size must be above 0" in window.messages[-1] and not manual.result()
    switch = manual.rows.itemAtPosition(1, 0).widget()
    switch.click()
    assert not size.isEnabled() and not manual.lines[0][5].isEnabled()
    manual.ok_button.click()
    assert manual.result()


def test_manual_curve_format_follows_a_curve_with_another_size_in_each_file(window, folders, monkeypatch):
    (folders[0] / "other.txt").write_text(WITH_UNITS, encoding="latin-1")
    choose(monkeypatch, window, folders)
    manual = ManualFormat(window, window.folder)
    manual.file_button.click()
    size = manual.lines[0][4].findChildren(manual_windows.QLineEdit)[0]
    size.setText("2.5")
    size.textEdited.emit("2.5")
    manual.curve_button.click()
    size = manual.lines[0][4].findChildren(manual_windows.QLineEdit)[0]
    assert size.text() == "As in Files"
    manual.all_switch.setChecked(True)
    switch = manual.rows.itemAtPosition(1, 0).widget()
    switch.click()
    assert size.text() == "As in Files" and not manual.all_switch.isChecked()
    switch.click()
    # Another drawing has the same size in all the files.
    click_choice(manual.lines[0][2], "Point")
    assert size.text() == "3"


def test_the_formats_of_the_selected_values(window, folders, monkeypatch):
    choose(monkeypatch, window, folders, WITH_FRACTIONS)
    window.plot_card.toggle_fraction(2)
    formats = window.fractions.formats
    assert not formats.names_button.isEnabled() and formats.marks_button.isEnabled()
    window.fractions.names_selected.click()

    def marks(dialog):
        dialog.fields["selected_bar_height"].setText("50")
        assert not dialog.fields["selected_line_size"].isEnabled()
        dialog.units["bar_unit"].setCurrentText("pt")
        assert dialog.fields["selected_bar_width"].text() == "10"

    with_window(monkeypatch, MarksFormat, marks)
    formats.marks_button.click()
    with_window(monkeypatch, NamesFormat, lambda dialog: dialog.fields["selected_label_size"].setText("5"))
    formats.names_button.click()
    axes = preview(window).figure.axes[0]
    low, high = axes.get_ylim()
    assert round(max(bar.get_height() for bar in axes.patches) / (high - low), 2) == 0.5
    assert [text.get_fontsize() for text in axes.texts if text.get_text() == "A2"] == [5]

    dialog = NamesFormat(window, formats.values)
    dialog.fields["selected_label_size"].setText("abc")
    dialog.ok_button.click()
    assert "Size must be a number" in window.messages[-1] and not dialog.result()


def test_the_labels_of_the_axes_by_file(window, folders, monkeypatch):
    (folders[0] / "other.txt").write_text(WITH_UNITS, encoding="latin-1")
    choose(monkeypatch, window, folders)

    def steps(dialog):
        x, y1, _, y3 = dialog.fields["run.asc"]
        assert (x.text(), y3.isEnabled()) == ("Elution (mL)", False)
        x.setText("My X")
        names = next(switch for switch in dialog.findChildren(qt_widgets.Switch) if switch.text() == "Use File Y Names")
        names.click()
        assert (x.text(), y1.text()) == ("My X", "UV 1_280 (mAU)")

    with_window(monkeypatch, AxisLabelsByFile, steps)
    window.format.by_file_button.click()
    assert window.axes.file_names.isChecked()
    assert preview(window).file == "other.txt" and preview(window).figure.axes[0].get_xlabel() == "Elution (mL)"
    window.tabs.current = 1
    window.show_file()
    assert window.plot_card.view.run.figure.axes[0].get_xlabel() == "My X"
    assert window.format.label_fields[0].text() == "" and window.format.label_fields[0].placeholderText()
