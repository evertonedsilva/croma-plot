import pytest

import chroma_plot_gui
import gui_rules
import reader


def test_font_choices_lists_each_font_once_in_alphabetical_order():
    # Upper or lower case does not change the order: "calibri" comes between "Arial" and "Times".
    assert gui_rules.font_choices(["Times New Roman", "Arial", "calibri", "Arial"]) == [
        "Arial", "calibri", "Times New Roman"]


def test_installed_fonts_are_the_fonts_that_matplotlib_finds():
    # DejaVu Sans comes with matplotlib, so it is on every computer.
    fonts = gui_rules.installed_fonts()
    assert "DejaVu Sans" in fonts
    assert fonts == gui_rules.font_choices(fonts)


def test_default_font_is_arial_when_it_is_installed_else_the_first_font():
    default_font = gui_rules.default_font
    assert default_font(["Arial", "Calibri"]) == "Arial"
    assert default_font(["Calibri", "Verdana"]) == "Calibri"
    # No font found: Arial, the default of the plot settings.
    assert default_font([]) == "Arial"


def test_default_wavelengths_marks_only_the_preferred_wavelength():
    # When the Source folder is chosen only one wavelength is marked; the user marks the others.
    # 280 first; if missing, 220; then 254; if none of them, the lowest wavelength.
    default_wavelengths = gui_rules.default_wavelengths
    assert default_wavelengths(['220', '254', '280']) == ['280']
    assert default_wavelengths(['220', '254', '260']) == ['220']
    assert default_wavelengths(['254', '260']) == ['254']
    assert default_wavelengths(['300', '260']) == ['260']
    assert default_wavelengths([]) == []


def test_kept_wavelengths_keeps_marked_the_ones_still_in_the_list_in_their_order():
    # After "Manual Edit": 254 is gone, 280 and 220 stay marked; 300, new, is not marked.
    assert gui_rules.kept_wavelengths(['280', '254', '220'], ['220', '280', '300']) == ['280', '220']
    assert gui_rules.kept_wavelengths(['254'], ['280']) == []


def test_toggle_choice_marks_at_the_end_and_unmarks():
    # The order of the clicks is the order of the curves in the plot.
    toggle_choice = gui_rules.toggle_choice
    chosen = ['280']
    assert toggle_choice(chosen, '254') == ['280', '254']
    assert toggle_choice(['280', '254'], '280') == ['254']
    assert toggle_choice(['280'], '280') == []
    assert chosen == ['280']  # the list given is not changed
    # Any item, e.g. the curves of a y axis.
    assert toggle_choice([], "pH (num)") == ["pH (num)"]


def test_choice_button_text_shows_the_first_item_and_how_many_more():
    # Only the first item, so long names do not make the button too wide.
    choice_button_text = gui_rules.choice_button_text
    assert choice_button_text(['280', '254', '215']) == "280   Selected +2 ▼"
    # Only one chosen.
    assert choice_button_text(['280']) == "280   Select more ▼"
    # None chosen: the empty option "—".
    assert choice_button_text([]) == "—   Select here ▼"
    # A name longer than 26 characters is cut with "…", so "Select ..." always fits in the button.
    long_name = "Conductivity Temperature Corrected (mS/cm)"
    assert choice_button_text([long_name]) == "Conductivity Temperature …   Select more ▼"
    # 26 characters: not cut.
    assert choice_button_text(["a" * 26]) == "a" * 26 + "   Select more ▼"


def test_curve_label_shows_the_name_and_the_unit():
    curve_label = gui_rules.curve_label
    assert curve_label("Cond", "mS/cm") == "Cond (mS/cm)"
    # A curve with no unit (find_curves gives NO_UNIT) shows "-", only on the screen: the column keeps its name.
    assert curve_label("Run Log Text", "NaN") == "Run Log Text (-)"


def y_axis(**changes):
    """One custom y axis as the window shows it: nothing chosen, the unit of the files (no correction), automatic
    limits."""
    axis = {"chosen": [], "has_x": True, "correct_all_checked": False, "unit": "",
            "limits": {"min": (True, 0.0), "max": (True, 100.0)}}
    axis.update(changes)
    return axis


def test_custom_axes_settings_without_the_free_x_axis_need_no_curve_chosen():
    parameters, problem = gui_rules.custom_axes_settings(False, [y_axis(limits={"min": (False, 2.0), "max": (True, 9.0)})])
    assert parameters == {"custom_y_axes": False, "free_x": False, "y1_min_auto": False, "y1_min": 2.0,
                          "y1_max_auto": True, "y1_max": 9.0}
    assert problem is None


def test_custom_axes_settings_send_the_limits_of_each_axis():
    # The curves, the typed unit and the type are not sent here: they are in the table of the folder.
    y_axes = [
        y_axis(chosen=["Cond (mS/cm)", "pH (pH)"]),
        y_axis(chosen=["Fraction (Fraction)"], limits={"min": (False, 2.0), "max": (True, 100.0)}),
        y_axis(chosen=["UV 1_280 (mAU)"], correct_all_checked=True, unit="  AU ",
               limits={"min": (True, 0.0), "max": (False, 305.0)}),
    ]
    parameters, problem = gui_rules.custom_axes_settings(True, y_axes)
    assert problem is None
    assert parameters == {
        "custom_y_axes": True,
        "y1_min_auto": True, "y1_min": 0.0, "y1_max_auto": True, "y1_max": 100.0,
        "y2_min_auto": False, "y2_min": 2.0, "y2_max_auto": True, "y2_max": 100.0,
        "y3_min_auto": True, "y3_min": 0.0, "y3_max_auto": False, "y3_max": 305.0,
        # The x columns are not sent: they are in the table of the folder (user_x_column).
        "free_x": True,
    }
    # The PlotConfig takes all of them.
    assert chroma_plot_gui.PlotConfig(**parameters).y2_min == 2.0


def test_custom_axes_settings_with_free_x_and_no_column_say_what_is_missing():
    _, problem = gui_rules.custom_axes_settings(True, [y_axis(), y_axis(), y_axis()])
    assert problem == "choose a column for Y1, Y2 or Y3"


def test_custom_axes_settings_with_free_x_and_a_curve_with_no_x_column_say_what_is_missing():
    y_axes = [y_axis(chosen=["UV (mAU)"]), y_axis(chosen=["Cond (mS/cm)"], has_x=False), y_axis(has_x=False)]
    assert gui_rules.custom_axes_settings(True, y_axes)[1] == "choose a column for X2"


def two_curves_table():
    """The table of a folder with two curves: Cond (mS/cm) and UV (mAU)."""
    rows = [("a.asc", "Cond", "Cond", "mS/cm", "mS/cm", "Cond", "B", "Cond", "", "ml", True),
            ("a.asc", "UV", "UV", "mAU", "mAU", "UV", "D", "", "", "ml", True)]
    return reader.make_table(rows, ["name_curve", "unit"])


def names(table):
    """"<full name> (<unit>)" of each row of the table, as the files have them."""
    return [f"{full_name} ({unit})" for full_name, unit in zip(table["full_name_curve"], table["unit"])]


def named(table, name):
    """Which rows of the table are the curve of name, "<full name> (<unit>)", in all its files (see named_rows)."""
    return gui_rules.named_rows(table, reader.split_column_name(name), reader.CURVE)


def typed_units(table):
    """The user_unit of each curve of the table, by "<full name> (<unit>)"."""
    return dict(zip(names(table), table["user_unit"]))


def fill_units_of_axes(table, y_axes, **options):
    """Put the curves chosen in each axis ("<full name> (<unit>)") in it (see set_curve_axis), then run
    fill_typed_units."""
    for number, axis in enumerate(y_axes, start=1):
        for name in axis["chosen"]:
            gui_rules.set_curve_axis(table, reader.split_column_name(name), number, True, reader.CURVE)
    gui_rules.fill_typed_units(table, y_axes, **options)


def test_fill_typed_units_gives_the_typed_unit_to_the_curves_of_an_axis_with_correct_all_on():
    y_axes = [y_axis(chosen=["Cond (mS/cm)"], correct_all_checked=True, unit="  AU "), y_axis(), y_axis()]
    table = two_curves_table()
    fill_units_of_axes(table, y_axes, use_file_units=True)
    assert typed_units(table) == {"Cond (mS/cm)": "AU", "UV (mAU)": "mAU"}


def test_fill_typed_units_ignores_the_typed_unit_while_the_correct_all_button_is_off():
    y_axes = [y_axis(chosen=["Cond (mS/cm)"], correct_all_checked=False, unit="AU"), y_axis(), y_axis()]
    table = two_curves_table()
    fill_units_of_axes(table, y_axes, use_file_units=True)
    assert typed_units(table) == {"Cond (mS/cm)": "mS/cm", "UV (mAU)": "mAU"}


def test_fill_typed_units_ignores_an_empty_typed_unit():
    y_axes = [y_axis(chosen=["Cond (mS/cm)"], correct_all_checked=True, unit="  "), y_axis(), y_axis()]
    table = two_curves_table()
    fill_units_of_axes(table, y_axes, use_file_units=True)
    assert typed_units(table) == {"Cond (mS/cm)": "mS/cm", "UV (mAU)": "mAU"}


def test_fill_typed_units_gives_each_axis_its_unit():
    y_axes = [y_axis(chosen=["Cond (mS/cm)"], correct_all_checked=True, unit="A"),
              y_axis(chosen=["UV (mAU)"], correct_all_checked=True, unit="B"), y_axis()]
    table = two_curves_table()
    fill_units_of_axes(table, y_axes, use_file_units=True)
    assert typed_units(table) == {"Cond (mS/cm)": "A", "UV (mAU)": "B"}


def test_fill_typed_units_starts_from_the_units_of_the_files_so_unmarking_correct_all_brings_them_back():
    # The same table, plotted with Correct All Y1 and then without it: the unit has the units of the files.
    table = two_curves_table()
    fill_units_of_axes(table, [y_axis(chosen=["Cond (mS/cm)"], correct_all_checked=True, unit="AU"),
                               y_axis(), y_axis()], use_file_units=True)
    fill_units_of_axes(table, [y_axis(), y_axis(), y_axis()], use_file_units=True)
    assert typed_units(table) == {"Cond (mS/cm)": "mS/cm", "UV (mAU)": "mAU"}


def test_fill_typed_units_without_start_again_keeps_the_units_and_only_gives_the_typed_ones():
    # After "Manual Edit" was opened: the unit typed in it stays, and unmarking Correct All Y1 keeps "AU".
    table = two_curves_table()
    table.loc[named(table, "UV (mAU)"), "user_unit"] = "mV"
    fill_units_of_axes(table, [y_axis(chosen=["Cond (mS/cm)"], correct_all_checked=True, unit="AU"),
                               y_axis(), y_axis()], use_file_units=True, start_again=False)
    fill_units_of_axes(table, [y_axis(), y_axis(), y_axis()], use_file_units=True, start_again=False)
    assert typed_units(table) == {"Cond (mS/cm)": "AU", "UV (mAU)": "mV"}


def test_fill_typed_units_gives_the_typed_unit_only_to_the_files_in_the_axis():
    # Cond is in Y1, but not in this file (user_y1 False): Correct All Y1 does not give it "AU".
    table = two_curves_table()
    gui_rules.fill_typed_units(table, [y_axis(chosen=["Cond (mS/cm)"], correct_all_checked=True, unit="AU"),
                                       y_axis(), y_axis()], use_file_units=True)
    assert typed_units(table)["Cond (mS/cm)"] == "mS/cm"


def kinds_table():
    """The table of a folder with a curve of each kind, each one with a unit in the file that is not the fixed one,
    and a curve with no kind (pH)."""
    rows = [("a.asc", name, name, unit, unit, name, letter, kind, "", "ml", True)
            for name, unit, kind, letter in (("UV", "AU", "UV", "B"), ("Cond", "uS/cm", "Cond", "D"),
                                             ("Conc", "%B", "Conc", "F"), ("Frac", "Fraction", "Fraction", "H"),
                                             ("pH", "pH", "", "J"))]
    return reader.make_table(rows, ["name_curve"])


def test_fill_typed_units_without_use_file_units_gives_the_fixed_unit_of_the_user_kind():
    # The curve with no kind keeps the unit of its file.
    table = kinds_table()
    gui_rules.fill_typed_units(table, [y_axis(), y_axis(), y_axis()], use_file_units=False)
    assert typed_units(table) == {"UV (AU)": "mAU", "Cond (uS/cm)": "mS/cm", "Conc (%B)": "%",
                                  "Frac (Fraction)": "num", "pH (pH)": "pH"}


def test_fill_typed_units_with_use_file_units_gives_the_unit_of_the_file():
    table = kinds_table()
    gui_rules.fill_typed_units(table, [y_axis(), y_axis(), y_axis()], use_file_units=True)
    assert typed_units(table) == {"UV (AU)": "AU", "Cond (uS/cm)": "uS/cm", "Conc (%B)": "%B",
                                  "Frac (Fraction)": "Fraction", "pH (pH)": "pH"}


def test_fill_typed_units_follows_the_kind_that_the_user_gave():
    # The pH made Cond by the user takes mS/cm; the UV left with no kind keeps the unit of its file.
    table = kinds_table()
    table.loc[named(table, "pH (pH)"), "user_kind"] = "Cond"
    table.loc[named(table, "UV (AU)"), "user_kind"] = ""
    gui_rules.fill_typed_units(table, [y_axis(), y_axis(), y_axis()], use_file_units=False)
    assert typed_units(table)["pH (pH)"] == "mS/cm"
    assert typed_units(table)["UV (AU)"] == "AU"


def test_fill_typed_units_keeps_the_typed_unit_whatever_use_file_units():
    for use_file_units in (False, True):
        table = kinds_table()
        fill_units_of_axes(table, [y_axis(chosen=["Cond (uS/cm)"], correct_all_checked=True, unit="S/m"),
                                   y_axis(), y_axis()], use_file_units=use_file_units)
        assert typed_units(table)["Cond (uS/cm)"] == "S/m"


def x_units_table():
    """The table of a folder with a curve whose x axis is in ml and one whose x axis has no unit (NaN)."""
    rows = [("a.asc", "UV", "UV", "mAU", "mAU", "UV", "B", "UV", "", "ml", True),
            ("b.asc", "UV", "UV", "mAU", "mAU", "UV", "B", "UV", "", "NaN", True)]
    return reader.make_table(rows, ["file"])


def x_units(table):
    """The user_x_unit of each file of the table."""
    return dict(zip(table["file"], table["user_x_unit"]))


def test_fill_x_units_with_correct_all_x_gives_the_typed_unit_to_every_curve():
    # Correct All X: whatever the unit of the files, every x axis is in the typed unit, with the conversion on too
    # (the conversion starts from it).
    table = x_units_table()
    gui_rules.fill_x_units(table, "min", correct_all=True)
    assert x_units(table) == {"a.asc": "min", "b.asc": "min"}


def test_fill_x_units_without_correct_all_x_keeps_the_units_of_the_files():
    # The x axis with no unit stays NaN here: it takes the unit of the plot only when the file is read.
    table = x_units_table()
    gui_rules.fill_x_units(table, "min", correct_all=False)
    assert x_units(table) == {"a.asc": "ml", "b.asc": "NaN"}


def test_fill_x_units_starts_from_the_units_of_the_files_so_unmarking_correct_all_x_brings_them_back():
    # The same table, plotted with Correct All X and then without it: the x_unit has the units of the files.
    table = x_units_table()
    gui_rules.fill_x_units(table, "min", correct_all=True)
    gui_rules.fill_x_units(table, "", correct_all=False)
    assert x_units(table) == {"a.asc": "ml", "b.asc": "NaN"}


def test_fill_x_units_without_start_again_keeps_the_units_when_correct_all_x_is_unmarked():
    # After "Manual Edit" was opened: unmarking Correct All X keeps "min".
    table = x_units_table()
    gui_rules.fill_x_units(table, "min", correct_all=True, start_again=False)
    gui_rules.fill_x_units(table, "", correct_all=False, start_again=False)
    assert x_units(table) == {"a.asc": "min", "b.asc": "min"}


def test_fill_full_names_gives_the_full_name_only_to_the_curves_whose_x_unit_is_corrected():
    # The same curve, named "UV" and with the full name "UV x", in three files: in ml corrected to min (full name),
    # in min and with no unit (NaN) (name).
    rows = [(file, "UV", "UV", "mAU", "mAU", "UV x", "B", "UV", "", x_unit, True)
            for file, x_unit in (("a.asc", "ml"), ("b.asc", "min"), ("c.asc", "NaN"))]
    table = reader.make_table(rows, ["file"])
    table["user_x_unit"] = "min"
    gui_rules.fill_full_names(table)
    assert dict(zip(table["file"], table["user_full_name_curve"])) == {"a.asc": "UV x", "b.asc": "UV",
                                                                       "c.asc": "UV"}


def edit_table():
    """The table of a folder with two files: a UV 280 in both (its x axis in ml in a.asc and in min in b.asc), a Cond
    only in a.asc, and a curve that is UV_extra in a.asc and has no kind in b.asc."""
    rows = [("a.asc", "UV", "UV", "mAU", "mAU", "UV x", "B", "UV", "280", "ml", True),
            ("b.asc", "UV", "UV", "mAU", "mAU", "UV x", "B", "UV", "280", "min", True),
            ("a.asc", "Cond", "Cond", "uS/cm", "uS/cm", "Cond x", "D", "Cond", "", "ml", True),
            ("a.asc", "Extra", "Extra", "mAU", "mAU", "Extra x", "F", "UV_extra", "", "ml", True),
            ("b.asc", "Extra", "Extra", "mAU", "mAU", "Extra x", "D", "", "", "ml", True)]
    return reader.make_table(rows, ["file", "name_curve"])


# The curves of edit_table, as "Manual Edit" by curve gives them: (file, column_id) of their first row.
UV_X, COND_X, EXTRA_X = ("a.asc", "B"), ("a.asc", "D"), ("a.asc", "F")


def test_copy_full_names_gives_every_curve_its_full_name():
    table = edit_table()
    gui_rules.copy_full_names(table)
    assert list(table["user_full_name_curve"]) == list(table["full_name_curve"])


def test_edit_rows_give_one_row_for_each_curve_with_as_in_files_where_the_files_differ():
    # The kind is shown by its name in the window, and UV_extra or no kind is empty.
    table = edit_table()
    gui_rules.copy_full_names(table)
    rows = dict(gui_rules.edit_rows(table))
    assert list(rows) == [COND_X, EXTRA_X, UV_X]
    assert rows[UV_X] == {"user_full_name_curve": "UV x", "user_kind": "UV", "user_data_type": "Numeric",
                          "user_wavelength": "280", "user_unit": "mAU", "user_x_unit": "As in Files",
                          "user_selected_fractions": ""}
    assert rows[COND_X] == {"user_full_name_curve": "Cond x", "user_kind": "Conductivity",
                            "user_data_type": "Numeric", "user_wavelength": "", "user_unit": "uS/cm", "user_x_unit": "ml",
                            "user_selected_fractions": ""}
    assert rows[EXTRA_X]["user_kind"] == "—"


def test_edit_rows_and_file_rows_leave_out_the_x_axis_columns():
    rows = [("a.asc", "", "Time", "ml", "Time ml", "", "A", "", "", "", False),
            ("a.asc", "UV", "UV", "mAU", "mAU", "UV x", "B", "UV", "280", "ml", True)]
    table = reader.make_table(rows, ["file", "column_id"])
    assert [curve for curve, _ in gui_rules.edit_rows(table)] == [("a.asc", "B")]
    assert [[index for index, _ in curves] for _, curves in gui_rules.file_rows(table)] == [[1]]


def same_curve_table():
    """The table of a folder with the same full name and unit in two files (column B of a.asc and of b.asc): the same
    curve; and the same full name with another unit in one of them (column D of b.asc): another curve."""
    rows = [("a.asc", "UV", "UV", "mAU", "mAU", "UV x", "B", "UV", "280", "ml", True),
            ("b.asc", "UV", "UV", "mAU", "mAU", "UV x", "B", "UV", "280", "ml", True),
            ("b.asc", "UV", "UV", "AU", "AU", "UV x", "D", "UV", "280", "ml", True)]
    return reader.make_table(rows, ["file", "unit"])


def test_file_column_is_the_row_of_the_column_of_the_file():
    # The same column_id in another file is another row.
    table = same_curve_table()
    assert list(gui_rules.file_column(table, "b.asc", "B")) == list((table["file"] == "b.asc")
                                                                    & (table["unit"] == "mAU"))


def test_edit_rows_group_the_curves_by_full_name_and_unit():
    assert len(gui_rules.edit_rows(same_curve_table())) == 2


def test_edit_rows_show_the_name_that_the_user_gave():
    table = edit_table()
    table.loc[named(table, "UV x (mAU)"), "user_full_name_curve"] = "My UV"
    assert dict(gui_rules.edit_rows(table))[UV_X]["user_full_name_curve"] == "My UV"


def edit_and_apply(table, changes, use_file_units=False, copy=True):
    """Open the edit window on the table (for the first time if copy, so the full names are copied), change the cells
    of changes ((file, column_id) of the curve, as edit_rows gives it -> {column: value}) and press OK."""
    if copy:
        gui_rules.copy_full_names(table)
    initial = dict(gui_rules.edit_rows(table))
    edited = {key: {**values, **changes.get(key, {})} for key, values in initial.items()}
    gui_rules.apply_edits(table, initial, edited, use_file_units)


def column_of(table, name, column):
    """The values of a column for the rows of the curve of name, "<full name> (<unit>)", by file."""
    rows = table[named(table, name)]
    return dict(zip(rows["file"], rows[column]))


def test_apply_edits_writes_a_changed_cell_in_every_file_and_leaves_the_others_as_they_were():
    table = edit_table()
    edit_and_apply(table, {UV_X: {"user_unit": "AU"}})
    assert column_of(table, "UV x (mAU)", "user_unit") == {"a.asc": "AU", "b.asc": "AU"}
    # Not changed, "As in Files": each file keeps its x unit.
    assert column_of(table, "UV x (mAU)", "user_x_unit") == {"a.asc": "ml", "b.asc": "min"}


def test_apply_edits_gives_every_curve_the_name_shown_even_if_not_changed():
    # The window shows the full name: after OK, the plot shows it too.
    table = edit_table()
    edit_and_apply(table, {COND_X: {"user_full_name_curve": "My Cond"}})
    assert column_of(table, "Cond x (uS/cm)", "user_full_name_curve") == {"a.asc": "My Cond"}
    assert column_of(table, "UV x (mAU)", "user_full_name_curve") == {"a.asc": "UV x", "b.asc": "UV x"}


def test_apply_edits_keeps_the_name_of_each_file_when_it_is_left_as_in_files():
    # Names given by file, then the window by curve: the cell shows "As in Files", and OK keeps each name.
    table = edit_table()
    file_edit_and_apply(table, {4: {"user_full_name_curve": "UV of b"}})
    edit_and_apply(table, {}, copy=False)
    assert column_of(table, "UV x (mAU)", "user_full_name_curve") == {"a.asc": "UV", "b.asc": "UV of b"}


def test_apply_edits_writes_in_the_files_of_the_curve_by_full_name_and_unit():
    table = same_curve_table()
    edit_and_apply(table, {UV_X: {"user_wavelength": "254"}})
    assert dict(zip(zip(table["file"], table["column_id"]), table["user_wavelength"])) == {
        ("a.asc", "B"): "254", ("b.asc", "B"): "254", ("b.asc", "D"): "280"}


def test_apply_edits_with_a_kind_that_is_not_uv_erases_the_wavelength_and_gives_the_fixed_unit():
    table = edit_table()
    edit_and_apply(table, {UV_X: {"user_kind": "Conductivity"}})
    assert column_of(table, "UV x (mAU)", "user_kind") == {"a.asc": "Cond", "b.asc": "Cond"}
    assert column_of(table, "UV x (mAU)", "user_wavelength") == {"a.asc": "", "b.asc": ""}
    assert column_of(table, "UV x (mAU)", "user_unit") == {"a.asc": "mS/cm", "b.asc": "mS/cm"}


def test_apply_edits_changes_how_a_curve_is_drawn_only_when_it_becomes_a_fraction_or_stops_being_one():
    def drawing(table):
        return [set(column_of(table, "UV x (mAU)", column).values()) for column in ("user_data_type", "user_draw_as")]

    table = edit_table()
    table["user_draw_as"] = "point"
    edit_and_apply(table, {UV_X: {"user_kind": "Conductivity"}})
    assert drawing(table) == [{"numeric"}, {"point"}]
    edit_and_apply(table, {UV_X: {"user_kind": "Fraction"}}, copy=False)
    assert drawing(table) == [{"categorical"}, {"bar"}]
    edit_and_apply(table, {UV_X: {"user_kind": "UV"}}, copy=False)
    assert drawing(table) == [{"numeric"}, {"line"}]


def test_apply_edits_with_use_file_units_keeps_the_unit_when_the_kind_changes():
    table = edit_table()
    edit_and_apply(table, {UV_X: {"user_kind": "Conductivity"}}, use_file_units=True)
    assert column_of(table, "UV x (mAU)", "user_unit") == {"a.asc": "mAU", "b.asc": "mAU"}


def test_apply_edits_with_a_unit_typed_with_the_kind_keeps_the_typed_unit():
    table = edit_table()
    edit_and_apply(table, {UV_X: {"user_kind": "Conductivity", "user_unit": "S/m"}})
    assert column_of(table, "UV x (mAU)", "user_unit") == {"a.asc": "S/m", "b.asc": "S/m"}


def test_apply_edits_makes_uv_a_curve_that_was_uv_extra_and_no_kind_a_curve_with_the_dash():
    table = edit_table()
    edit_and_apply(table, {EXTRA_X: {"user_kind": "UV", "user_wavelength": " 254 "},
                           COND_X: {"user_kind": "—"}})
    assert column_of(table, "Extra x (mAU)", "user_kind") == {"a.asc": "UV", "b.asc": "UV"}
    assert column_of(table, "Extra x (mAU)", "user_wavelength") == {"a.asc": "254", "b.asc": "254"}
    assert column_of(table, "Cond x (uS/cm)", "user_kind") == {"a.asc": ""}


def test_file_rows_give_each_file_with_one_row_for_each_of_its_curves():
    # The kind is shown by its name in the window; each file shows its own values, with no "As in Files".
    table = edit_table()
    gui_rules.copy_full_names(table)
    files = dict(gui_rules.file_rows(table))
    assert list(files) == ["a.asc", "b.asc"]
    assert [table.at[index, "name_curve"] for index, _ in files["a.asc"]] == ["Cond", "Extra", "UV"]
    assert dict(files["b.asc"])[4] == {"user_full_name_curve": "UV x", "user_kind": "UV", "user_data_type": "Numeric",
                                       "user_wavelength": "280", "user_unit": "mAU", "user_x_unit": "min",
                                       "user_selected_fractions": ""}
    assert dict(files["b.asc"])[3]["user_kind"] == "—"


def test_the_type_chosen_is_written_as_in_manual_format_and_reset_values_gives_the_first_one_again():
    table = edit_table()
    # Chosen with the kind, it is the one that counts.
    edit_and_apply(table, {UV_X: {"user_data_type": "Text"},
                           EXTRA_X: {"user_kind": "Fraction", "user_data_type": "Text"}})
    assert column_of(table, "UV x (mAU)", "user_data_type") == {"a.asc": "categorical", "b.asc": "categorical"}
    assert column_of(table, "UV x (mAU)", "user_formatted") == {"a.asc": True, "b.asc": True}
    assert column_of(table, "Cond x (uS/cm)", "user_data_type") == {"a.asc": "numeric"}
    gui_rules.reset_edits(table, "_curve", True)
    assert list(table["user_data_type"]) == ["numeric"] * 5
    assert not table["user_formatted"].any()


def marked_axes(table):
    """The y axes marked in each row of the table, e.g. [1, 3]."""
    return [[number for number in (1, 2, 3) if row[f"user_y{number}"]] for _, row in table.iterrows()]


def test_fill_default_axes_gives_an_axis_only_to_the_curves_on_that_have_none():
    # The rows: an x axis column, UV 280, UV 254, a UV with no wavelength, Cond and Conc.
    table = screen_table()
    table.loc[2, "user_enabled"] = False
    table.loc[3, "user_y3"] = True
    gui_rules.fill_default_axes(table)
    # With the absorbance, the gradient is before the conductivity.
    assert marked_axes(table) == [[], [1], [], [3], [3], [2]]
    gui_rules.reset_edits(table, "_curve", True)
    assert marked_axes(table) == [[]] * 6


def test_mark_axis_turns_the_curves_on_and_off_with_their_axes():
    table = screen_table()
    gui_rules.fill_default_axes(table)
    cond = table.index == 4
    # A curve can be in two axes; out of the last one, it is off.
    gui_rules.mark_axis(table, cond, 1, True)
    assert marked_axes(table)[4] == [1, 3]
    gui_rules.mark_axis(table, cond, 1, False)
    assert table.loc[4, "user_enabled"]
    gui_rules.mark_axis(table, cond, 3, False)
    assert (marked_axes(table)[4], bool(table.loc[4, "user_enabled"])) == ([], False)
    # Off by its option, it keeps its axis for when it is on again; in the list of another axis, it is only in that one.
    table.loc[5, "user_enabled"] = False
    gui_rules.mark_axis(table, table.index == 5, 1, True)
    assert (marked_axes(table)[5], bool(table.loc[5, "user_enabled"])) == ([1], True)


def file_edit_and_apply(table, changes, use_file_units=False):
    """Open the edit window by file on the table, change the cells of changes (index of the row -> {column: value})
    and press OK."""
    initial = {index: cells for _, rows in gui_rules.file_rows(table) for index, cells in rows}
    edited = {index: {**cells, **changes.get(index, {})} for index, cells in initial.items()}
    gui_rules.apply_file_edits(table, initial, edited, use_file_units)


def test_apply_file_edits_writes_a_changed_cell_only_in_its_file():
    table = edit_table()
    file_edit_and_apply(table, {4: {"user_unit": "AU", "user_full_name_curve": "UV of b"}})
    assert column_of(table, "UV x (mAU)", "user_unit") == {"a.asc": "mAU", "b.asc": "AU"}
    assert column_of(table, "UV x (mAU)", "user_full_name_curve") == {"a.asc": "UV", "b.asc": "UV of b"}


def columns_edit_table():
    """The table of a folder with two files: a Time column (x axis) in both and a UV curve only in a.asc."""
    rows = [("a.asc", "", "Time", "min", "Time (min)", "", "A", "", "", "", False),
            ("a.asc", "UV", "UV", "mAU", "UV 280 (mAU)", "UV x", "B", "UV", "280", "min", True),
            ("b.asc", "", "Time", "min", "Time (min)", "", "A", "", "", "", False)]
    return reader.make_table(rows, ["file", "column_id"])


# The columns of columns_edit_table, as "Manual Edit" by column gives them: (file, column_id) of their first
# row.
TIME, UV = ("a.asc", "A"), ("a.asc", "B")


# The cells of the Time column: an x axis column has no kind and no wavelength, and no column has an x unit.
TIME_CELLS = {"user_full_name_column": "Time", "user_kind": "—", "user_data_type": "Numeric", "user_wavelength": "",
              "user_unit": "min", "user_selected_fractions": ""}


def test_edit_rows_of_the_columns_give_one_row_for_each_column_with_the_cells_of_the_curves():
    # Free x axis: every column, the x axis ones too, grouped by the header as it is (full_name) and unit.
    rows = dict(gui_rules.edit_rows(columns_edit_table(), reader.COLUMN))
    assert list(rows) == [TIME, UV]
    assert rows[TIME] == TIME_CELLS
    assert (rows[UV]["user_kind"], rows[UV]["user_wavelength"]) == ("UV", "280")


def test_edit_rows_of_the_columns_keep_apart_the_value_columns_with_the_same_header():
    # When the header of a value column is only its unit ("mAU"), the value columns of UV 280 and UV 254 are still two
    # columns, found by the full name of their curve (full_name_curve).
    rows = [("a.asc", "", "UV 280", "ml", "UV 280 ml", "", "A", "", "", "", False),
            ("a.asc", "UV 280", "Col B", "mAU", "mAU", "UV 280 ml", "B", "UV", "280", "ml", True),
            ("a.asc", "", "UV 254", "ml", "UV 254 ml", "", "C", "", "", "", False),
            ("a.asc", "UV 254", "Col D", "mAU", "mAU", "UV 254 ml", "D", "UV", "254", "ml", True)]
    table = reader.make_table(rows, ["column_id"])
    table["user_full_name_column"] = ["UV 280", "My 280", "UV 254", "My 254"]
    rows = dict(gui_rules.edit_rows(table, reader.COLUMN))
    assert list(rows) == [("a.asc", "A"), ("a.asc", "B"), ("a.asc", "C"), ("a.asc", "D")]
    assert rows[("a.asc", "D")]["user_full_name_column"] == "My 254"
    assert list(reader.column_key(table, reader.COLUMN)) == ["UV 280 ml", "UV 280 ml", "UV 254 ml", "UV 254 ml"]


def test_file_rows_of_the_columns_give_each_file_with_one_row_for_each_of_its_columns():
    files = dict(gui_rules.file_rows(columns_edit_table(), reader.COLUMN))
    assert [[index for index, _ in rows] for rows in files.values()] == [[0, 1], [2]]
    assert dict(files["b.asc"])[2] == TIME_CELLS


def test_apply_edits_of_the_columns_writes_the_name_and_the_unit_in_every_file_of_the_column():
    table = columns_edit_table()
    initial = dict(gui_rules.edit_rows(table, reader.COLUMN))
    edited = {**initial, TIME: {"user_full_name_column": "Elapsed", "user_unit": "h"}}
    gui_rules.apply_edits(table, initial, edited, use_file_units=False, suffix=reader.COLUMN)
    assert list(table["user_full_name_column"]) == ["Elapsed", "UV", "Elapsed"]
    assert list(table["user_unit"]) == ["h", "mAU", "h"]


def test_apply_file_edits_of_the_columns_writes_the_name_only_in_its_file():
    table = columns_edit_table()
    initial = {index: cells for _, rows in gui_rules.file_rows(table, reader.COLUMN) for index, cells in rows}
    edited = {**initial, 2: {"user_full_name_column": "Time of b", "user_unit": "min"}}
    gui_rules.apply_file_edits(table, initial, edited, use_file_units=False)
    assert list(table["user_full_name_column"]) == ["Time", "UV", "Time of b"]


def test_apply_file_edits_with_a_kind_that_is_not_uv_erases_the_wavelength_only_in_its_file():
    table = edit_table()
    file_edit_and_apply(table, {4: {"user_kind": "Conductivity"}})
    assert column_of(table, "UV x (mAU)", "user_kind") == {"a.asc": "UV", "b.asc": "Cond"}
    assert column_of(table, "UV x (mAU)", "user_wavelength") == {"a.asc": "280", "b.asc": ""}
    assert column_of(table, "UV x (mAU)", "user_unit") == {"a.asc": "mAU", "b.asc": "mS/cm"}


def test_reset_edits_gives_back_the_values_of_the_files():
    table = edit_table()
    gui_rules.copy_full_names(table)
    gui_rules.fill_typed_units(table, [], use_file_units=False)
    original = table.to_dict()
    edit_and_apply(table, {UV_X: {"user_full_name_curve": "My UV", "user_kind": "Fraction", "user_x_unit": "CV"},
                           COND_X: {"user_unit": "S/m"}, EXTRA_X: {"user_kind": "UV", "user_wavelength": "254"}}, copy=False)
    assert table.to_dict() != original
    gui_rules.reset_edits(table, reader.CURVE, use_file_units=False)
    assert table.to_dict() == original


def test_set_curve_axis_puts_the_curve_in_the_axis_in_all_its_files():
    table = edit_table()
    gui_rules.set_curve_axis(table, ("UV x", "mAU"), 2, True, reader.CURVE)
    assert column_of(table, "UV x (mAU)", "user_y2") == {"a.asc": True, "b.asc": True}
    assert not table.loc[~named(table, "UV x (mAU)"), "user_y2"].any()


def test_set_curve_axis_finds_the_files_of_the_curve_by_full_name_and_unit():
    table = same_curve_table()
    gui_rules.set_curve_axis(table, ("UV x", "mAU"), 1, True, reader.CURVE)
    assert dict(zip(zip(table["file"], table["column_id"]), table["user_y1"])) == {
        ("a.asc", "B"): True, ("b.asc", "B"): True, ("b.asc", "D"): False}


def test_start_free_x_turns_on_the_x_columns_of_the_curves_that_are_on():
    # The rows: an x axis column (A), UV 280 (B), UV 254, a UV with no wavelength, Cond and Conc.
    table = screen_table()
    table["user_enabled"] = [False, True, False, False, False, False]
    # A curve on in an axis, with no x column, gets the one of its file.
    table["user_x_column"] = ""
    gui_rules.start_free_x(table)
    assert (marked_axes(table)[1], table.loc[1, "user_x_column"]) == ([1], "A")
    assert table["user_enabled"].tolist() == [True, True, False, False, False, False]


def test_join_group_moves_the_columns_to_the_x_column_and_its_axes():
    table = screen_table()
    table["user_enabled"] = [False, True, False, False, False, False]
    gui_rules.start_free_x(table)
    assert gui_rules.x_groups(table)["a.asc", "A"] == [1]
    # The Cond (H, off) enters the group of A, in Y1 and Y3.
    gui_rules.join_group(table, table.index == 0, table.index == 4, {1, 3})
    assert gui_rules.x_groups(table)["a.asc", "A"] == [1, 4]
    assert ("a.asc", "G") not in gui_rules.x_groups(table)
    assert (marked_axes(table)[4], bool(table.loc[4, "user_enabled"])) == ([1, 3], True)
    # The UV goes to another x column, which is on too; a column is in one group only.
    gui_rules.join_group(table, table.index == 5, table.index == 1, {2})
    assert gui_rules.x_groups(table)["a.asc", "A"] == [4]
    assert (table.loc[1, "user_x_column"], marked_axes(table)[1]) == ("J", [2])
    assert (marked_axes(table)[5], bool(table.loc[5, "user_enabled"])) == ([], True)


def test_join_group_changes_only_the_files_that_have_the_x_column():
    rows = [(file, "UV", "UV", "mAU", "mAU", "UV", column, "UV", "", "ml", True)
            for file, column in (("a.asc", "B"), ("a.asc", "D"), ("b.asc", "B"))]
    table = reader.make_table(rows, ["file", "column_id"])
    gui_rules.join_group(table, table.index == 1, table["column_id"] == "B", {1})
    assert table["user_x_column"].tolist() == ["D", "C", "A"]


def test_leave_group_turns_off_the_columns_that_are_not_an_x_column():
    table = screen_table()
    gui_rules.join_group(table, table.index == 4, table.index == 1, {1})
    gui_rules.join_group(table, table.index == 0, table.index == 4, {1})
    # The Cond is the x column of the UV: it stays on.
    gui_rules.leave_group(table, table.index == 4)
    assert (table.loc[4, "user_x_column"], marked_axes(table)[4], bool(table.loc[4, "user_enabled"])) == ("", [], True)
    gui_rules.leave_group(table, table.index == 1)
    assert not table.loc[1, "user_enabled"]


def test_turn_groups_off_keeps_the_x_column_and_the_axes_for_when_they_are_on_again():
    table = screen_table()
    table["user_enabled"] = [False, True, False, False, False, False]
    gui_rules.start_free_x(table)
    gui_rules.join_group(table, table.index == 0, table.index == 1, {3})
    gui_rules.turn_groups(table, table.index == 0, [1], False)
    assert not table["user_enabled"].any()
    assert (table.loc[1, "user_x_column"], marked_axes(table)[1]) == ("A", [3])
    # The Cond has no axis yet: it gets the one of the plot.
    gui_rules.turn_groups(table, table.index == 0, [1, 4], True)
    assert table["user_enabled"].tolist() == [True, True, False, False, True, False]
    assert marked_axes(table)[1] == [3] and len(marked_axes(table)[4]) == 1


def test_mark_axis_with_the_free_x_axis_keeps_on_the_x_column_of_another_one():
    for free_x in (False, True):
        table = screen_table()
        gui_rules.join_group(table, table.index == 4, table.index == 1, {1})
        gui_rules.mark_axis(table, table.index == 4, 2, True)
        gui_rules.mark_axis(table, table.index == 4, 2, False, free_x)
        assert bool(table.loc[4, "user_enabled"]) == free_x


@pytest.mark.parametrize("column_id", ["B", "F", "H", "J"])
def test_nothing_to_plot_is_false_with_any_curve_on_even_without_wavelength(column_id):
    # The user may want only a UV (with or without wavelength), or a plot with no absorbance (Cond, Conc).
    table = screen_table()
    table["user_enabled"] = table["column_id"] == column_id
    assert not gui_rules.nothing_to_plot(table)


def test_nothing_to_plot_is_true_with_no_curve_on():
    # PLOT warns instead of making empty plots. A curve on with no kind is plotted too.
    table = screen_table()
    table["user_enabled"] = False
    assert gui_rules.nothing_to_plot(table)
    table.loc[table["column_id"] == "B", ["user_enabled", "user_kind"]] = [True, ""]
    assert not gui_rules.nothing_to_plot(table)


def test_nothing_to_plot_is_false_in_a_folder_with_no_curve():
    # The report of the plot says what is wrong with the folder.
    assert not gui_rules.nothing_to_plot(reader.empty_table())


def test_fill_axis_types_make_categorical_bars_only_of_the_curves_in_an_axis_of_text_values():
    table = screen_table()
    table.loc[table["column_id"] == "J", "user_kind"] = "Fraction"
    table.loc[table["column_id"].isin(["B", "H"]), "user_y2"] = True

    def bars(*types):
        gui_rules.fill_axis_types(table, [{"type": axis_type} for axis_type in types])
        return list(table.loc[(table["user_data_type"] == "categorical") & (table["user_draw_as"] == "bar"),
                              "column_id"])

    # The fraction (J) is always one, by its kind.
    assert bars("num", "cat", "num") == ["B", "H", "J"]
    # Back to "Numeric", or in the standard mode (no axis): each curve is drawn as its kind again.
    assert bars("num", "num", "num") == ["J"]
    assert bars("num", "cat", "num") == ["B", "H", "J"]
    # A curve with text in its file (F) is always one too.
    table.loc[table["column_id"] == "F", "data_type"] = "categorical"
    assert bars("num", "num", "num") == ["F", "J"]
    assert bars() == ["F", "J"]


def test_set_drawing_is_kept_by_fill_axis_types_until_the_type_of_its_axis_is_clicked():
    # Manual Format: a UV as points, in an axis of Text Values with a Cond.
    table = screen_table()
    table.loc[table["column_id"].isin(["B", "H"]), "user_y1"] = True
    text_values = [{"type": "cat"}]
    gui_rules.fill_axis_types(table, text_values)
    gui_rules.set_drawing(table, [1], "user_draw_as", "point")
    gui_rules.fill_axis_types(table, text_values)
    drawn = ["user_data_type", "user_draw_as"]
    assert table.loc[1, drawn].tolist() == ["categorical", "point"]
    # The other mode does not change it either; the Cond is a line again.
    gui_rules.fill_axis_types(table, [])
    assert table.loc[1, drawn].tolist() == ["categorical", "point"]
    assert table.loc[4, drawn].tolist() == ["numeric", "line"]
    # A click on the Type of its axis sets all its curves, as Correct All does.
    gui_rules.forget_drawings_of_axis(table, 1)
    gui_rules.fill_axis_types(table, text_values)
    assert table.loc[1, drawn].tolist() == ["categorical", "bar"]


def test_format_rows_give_each_curve_with_its_rows_in_all_the_files_or_in_each_file():
    table = same_curve_table()
    assert gui_rules.format_rows(table, reader.CURVE) == [("UV (mAU)", [0, 2]), ("UV (AU)", [1])]
    assert gui_rules.format_file_rows(table, reader.CURVE) == [
        ("a.asc", [("UV (mAU)", [0])]), ("b.asc", [("UV (AU)", [1]), ("UV (mAU)", [2])])]


def test_drawing_text_is_the_value_of_the_rows_or_as_in_files_when_they_differ():
    table = same_curve_table()
    assert gui_rules.drawing_text(table, [0, 2], "user_draw_as") == "Line"
    gui_rules.set_drawing(table, [2], "user_draw_as", "bar")
    assert gui_rules.drawing_text(table, [0, 2], "user_draw_as") == "As in Files"
    assert gui_rules.drawing_text(table, [2], "user_draw_as") == "Bar"


def test_a_name_typed_in_manual_format_is_kept_when_the_names_are_written_again():
    # The UV of a.asc only: the others still get their names.
    table = edit_table()
    row = table.index[(table["file"] == "a.asc") & (table["name_curve"] == "UV")][0]
    for suffix in (reader.CURVE, reader.COLUMN):
        gui_rules.set_drawing(table, [row], f"user_full_name{suffix}", "my UV")
        # As it was typed: not changed to a capital letter.
        assert gui_rules.drawing_text(table, [row], f"user_full_name{suffix}") == "my UV"
    table["user_x_unit"] = "h"
    others = table.index != row
    gui_rules.fill_full_names(table)
    assert table.loc[row, "user_full_name_curve"] == "my UV"
    assert list(table.loc[others, "user_full_name_curve"]) == list(table.loc[others, "full_name_curve"])
    gui_rules.copy_full_names(table)
    gui_rules.fill_column_full_names(table)
    assert table.loc[row, ["user_full_name_curve", "user_full_name_column"]].tolist() == ["my UV", "my UV"]
    assert list(table.loc[others, "user_full_name_column"]) == list(table.loc[others, "name_column"])


@pytest.mark.parametrize("suffix", [reader.CURVE, reader.COLUMN])
def test_suggest_table_names_changes_the_names_typed_in_manual_format_too(suffix):
    # No unit was changed: the suggested name is the one of the files.
    table = edit_table()
    gui_rules.set_drawing(table, [0], f"user_full_name{suffix}", "my UV")
    gui_rules.suggest_table_names(table, suffix)
    assert list(table[f"user_full_name{suffix}"]) == list(table[f"name{suffix}"])
    assert not table[f"user_named{suffix}"].any()


def test_a_color_or_a_line_chosen_does_not_stop_the_type_of_the_axis_from_drawing_the_curve():
    table = screen_table()
    table.loc[1, "user_y1"] = True
    gui_rules.set_drawing(table, [1], "user_color", "#123456")
    gui_rules.set_drawing(table, [1], "user_line_size", 2.0)
    gui_rules.fill_axis_types(table, [{"type": "cat"}])
    assert table.loc[1, ["user_draw_as", "user_color", "user_line_size"]].tolist() == ["bar", "#123456", 2]


def test_drawing_text_of_the_color_and_of_the_line_size():
    table = screen_table()
    assert gui_rules.drawing_text(table, [1], "user_color") == "Auto"
    assert gui_rules.drawing_text(table, [1], "user_line_size") == "1"
    table.loc[1, ["user_color", "user_line_size"]] = ["#123456", 0.5]
    assert gui_rules.drawing_text(table, [1], "user_color") == "#123456"
    assert gui_rules.drawing_text(table, [1], "user_line_size") == "0.5"


def test_fill_bar_sizes_follow_bar_width_except_the_ones_of_manual_format():
    table = screen_table()
    gui_rules.set_drawing(table, [5], "user_bar_size", 90)
    gui_rules.fill_bar_sizes(table, "40")
    assert list(table["user_bar_size"]) == [40, 40, 40, 40, 40, 90]
    # A text that is not a size, e.g. while the user is typing, changes nothing.
    gui_rules.fill_bar_sizes(table, "")
    assert list(table["user_bar_size"]) == [40, 40, 40, 40, 40, 90]


@pytest.mark.parametrize("draw_as, unit, size, too_big", [("bar", "pt", "10", "1001"), ("line", "%", "10", "1001"),
                                                          ("point", "%", "50", "1001"), ("point", "pt", "3", "21")])
def test_set_size_unit_of_a_fraction_writes_the_default_size_of_the_unit(draw_as, unit, size, too_big):
    table = screen_table()
    table.loc[5, ["user_kind", "user_data_type"]] = ["Fraction", "categorical"]
    gui_rules.set_drawing(table, [5], "user_draw_as", draw_as)
    gui_rules.set_size_unit(table, [5], unit)
    assert gui_rules.size_unit(table, [5]) == unit
    assert gui_rules.drawing_text(table, [5], gui_rules.size_column(table, [5])) == size
    assert gui_rules.curve_size_problem(table, [5], size) is None
    assert gui_rules.curve_size_problem(table, [5], too_big) is not None


def test_only_a_fraction_drawn_as_names_has_size_units():
    table = screen_table()
    table.loc[5, ["user_kind", "user_data_type"]] = ["Fraction", "categorical"]
    assert gui_rules.has_size_units(table, [5]) and not gui_rules.has_size_units(table, [1])
    gui_rules.set_drawing(table, [5], "user_draw_as", "point")
    gui_rules.set_size_unit(table, [5], "%")
    # As numbers, it has no x interval: its size goes back to points.
    gui_rules.set_drawing(table, [5], "user_data_type", "numeric")
    assert not gui_rules.has_size_units(table, [5])
    assert table.loc[5, ["user_line_size", "user_line_unit"]].tolist() == [3, "pt"]


def test_the_drawing_chosen_starts_with_its_default_size():
    table = screen_table()
    gui_rules.set_drawing(table, [1], "user_draw_as", "point")
    assert table["user_line_size"].tolist() == [1, 3, 1, 1, 1, 1]
    gui_rules.set_drawing(table, [1], "user_draw_as", "line")
    assert table.at[1, "user_line_size"] == 1
    # Back to a line by the Type of its axis: the size of the line comes back too.
    table.loc[1, "user_y1"] = True
    gui_rules.set_drawing(table, [1], "user_draw_as", "point")
    gui_rules.forget_drawings_of_axis(table, 1)
    gui_rules.fill_axis_types(table, [{"type": "num"}])
    assert table.loc[1, ["user_draw_as", "user_line_size"]].tolist() == ["line", 1]


@pytest.mark.parametrize("texts, options, problem", [
    (("", "Automatic", "Automatic"), reader.ImportOptions(), None),
    (("0", "|", "UTF-8"), reader.ImportOptions(0, "|", "utf-8-sig"), None),
    (("1.5", "Tab", "Automatic"), None, "Header lines must be an integer between 0 and 1000"),
    (("", "||", "Automatic"), None, "Separator must be one character that is not in the names or in the numbers"),
])
def test_import_options_from_the_window(texts, options, problem):
    assert gui_rules.import_options(*texts) == (options, problem)


def test_fill_selected_fractions_writes_only_in_the_curves_of_text_of_its_block():
    table = screen_table()
    # The row 4 is of text and not a fraction.
    table.loc[5, "user_kind"] = "Fraction"
    table.loc[[4, 5], "user_data_type"] = "categorical"
    gui_rules.fill_selected_fractions(table, "2,3")
    assert list(table["user_selected_fractions"]) == ["", "", "", "", "", "2,3"]
    gui_rules.fill_selected_fractions(table, "Wash", fractions=False)
    assert list(table["user_selected_fractions"]) == ["", "", "", "", "Wash", "2,3"]
    assert [gui_rules.selected_fractions_text(table, fractions) for fractions in (True, False)] == ["2,3", "Wash"]


def test_the_selected_fractions_of_a_file_are_written_only_in_it_and_the_main_window_keeps_them():
    table = edit_table()
    edit_and_apply(table, {UV_X: {"user_kind": "Fraction"}})
    gui_rules.fill_selected_fractions(table, "2,3")
    assert gui_rules.selected_fractions_text(table) == "2,3"
    file_edit_and_apply(table, {4: {"user_selected_fractions": "5"}})
    assert column_of(table, "UV x (mAU)", "user_selected_fractions") == {"a.asc": "2,3", "b.asc": "5"}
    assert gui_rules.selected_fractions_text(table) == "As in Files"
    # What the main window shows then is not a choice.
    gui_rules.fill_selected_fractions(table, "As in Files")
    assert column_of(table, "UV x (mAU)", "user_selected_fractions") == {"a.asc": "2,3", "b.asc": "5"}
    # Not a fraction any more: it has none.
    file_edit_and_apply(table, {4: {"user_kind": "UV"}})
    assert column_of(table, "UV x (mAU)", "user_selected_fractions") == {"a.asc": "2,3", "b.asc": ""}


def test_the_names_selected_of_a_curve_of_text_stay_until_it_is_of_numbers():
    table = edit_table()
    edit_and_apply(table, {COND_X: {"user_data_type": "Text", "user_selected_fractions": "7"}})
    assert column_of(table, "Cond x (uS/cm)", "user_selected_fractions") == {"a.asc": "7"}
    # The selected fractions of the main window are not of this curve.
    gui_rules.fill_selected_fractions(table, "2,3")
    assert column_of(table, "Cond x (uS/cm)", "user_selected_fractions") == {"a.asc": "7"}
    edit_and_apply(table, {COND_X: {"user_data_type": "Numeric"}})
    assert column_of(table, "Cond x (uS/cm)", "user_selected_fractions") == {"a.asc": ""}


@pytest.mark.parametrize("fractions", [True, False])
def test_fill_new_fractions_gives_the_ones_of_the_main_window_only_to_the_curves_that_became_text(fractions):
    old_table = edit_table()
    old_table["user_kind"] = "Fraction" if fractions else "UV"
    old_table.loc[0, "user_data_type"] = "categorical"
    table = old_table.copy()
    # The row 0 was of text already: its selected values were erased on purpose. The row 3 is of numbers: it has none.
    table.loc[[1, 2], "user_data_type"] = "categorical"
    table.loc[[2, 3], "user_selected_fractions"] = "7"
    gui_rules.fill_new_fractions(old_table, table, "other", not fractions)
    gui_rules.fill_new_fractions(old_table, table, "2,3", fractions)
    assert list(table["user_selected_fractions"]) == ["", "2,3", "7", "", ""]


def test_a_fraction_that_becomes_another_curve_of_text_gets_the_selected_values_of_its_new_block():
    old_table = edit_table()
    edit_and_apply(old_table, {COND_X: {"user_kind": "Fraction"}})
    gui_rules.fill_selected_fractions(old_table, "2,3")
    table = old_table.copy()
    edit_and_apply(table, {COND_X: {"user_kind": "Conductivity"}})
    gui_rules.set_drawing(table, table["user_kind"] == "Cond", "user_data_type", "categorical")
    gui_rules.fill_new_fractions(old_table, table, "Wash", fractions=False)
    assert column_of(table, "Cond x (uS/cm)", "user_selected_fractions") == {"a.asc": "Wash"}


def test_folder_fractions_gives_the_fractions_of_all_the_files_once(tmp_path):
    for file, names in (("a.asc", ("1", "2", '"Waste"')), ("b.asc", ("2", "3"))):
        rows = "\n".join(f"{i},0\t{name}" for i, name in enumerate(names))
        (tmp_path / file).write_text(f"Fraction\t\nml\tFraction\n{rows}", encoding="latin-1")
    *_, table, data = reader.scan_folder(tmp_path)
    assert gui_rules.folder_fractions(table, data) == ["1", "2", "Waste", "3"]


@pytest.mark.parametrize("count, problem", [
    (0, "No fractions found in the files of the Source folder"),
    (5000, None),
])
def test_fractions_list_problem_tells_only_that_there_is_none(count, problem):
    assert gui_rules.fractions_list_problem([str(number) for number in range(count)]) == problem


@pytest.mark.parametrize("unit, plot_unit, convert_to, issue", [
    ("ml", "ml", "", ""), ("min", "ml", "", "X unit is min, not ml"), ("NaN", "ml", "", ""),
    ("min", "ml", "min", ""), ("ml", "—", "", "X unit is ml, not —"), ("", "ml", "", "X unit is empty, not ml")])
def test_x_unit_issue_tells_why_a_curve_is_not_plotted(unit, plot_unit, convert_to, issue):
    assert gui_rules.x_unit_issue(unit, plot_unit, convert_to) == issue


def test_obs_text_joins_the_problems_of_the_file_and_of_the_x_unit():
    table = screen_table()
    table.loc[1, ["obs", "user_x_unit"]] = ["Empty", "min"]
    assert gui_rules.obs_text(table, [1]) == "Empty"
    assert gui_rules.obs_text(table, [1], "ml") == "Empty; X unit is min, not ml"
    assert gui_rules.obs_text(table, [1], "ml", typed_unit="ml") == "Empty"
    assert gui_rules.obs_text(table, [2, 3], "ml") == ""
    assert gui_rules.obs_text(table, [1, 2], "ml") == "Different issues by file"


def test_style_column_is_the_one_of_what_is_drawn():
    table = screen_table()
    assert gui_rules.style_column(table, [1, 2]) == "user_line_style"
    gui_rules.set_drawing(table, [1], "user_draw_as", "point")
    assert gui_rules.style_column(table, [1]) == "user_marker"
    # A point in a file and a line in another, or a bar: no style to choose.
    assert gui_rules.style_column(table, [1, 2]) is None
    gui_rules.set_drawing(table, [1], "user_draw_as", "bar")
    assert gui_rules.style_column(table, [1]) is None


def test_drawing_text_of_the_styles_is_the_value_of_the_table():
    # It finds the sample of the style: not changed to a capital letter.
    table = screen_table()
    table.loc[1, ["user_line_style", "user_marker"]] = ["dash-dot", "d"]
    assert gui_rules.drawing_text(table, [1], "user_line_style") == "dash-dot"
    assert gui_rules.drawing_text(table, [1], "user_marker") == "d"
    assert gui_rules.drawing_text(table, [1, 2], "user_marker") == "As in Files"


def test_size_column_is_the_one_of_what_is_drawn():
    table = screen_table()
    assert gui_rules.size_column(table, [1, 2]) == "user_line_size"
    gui_rules.set_drawing(table, [2], "user_draw_as", "point")
    assert gui_rules.size_column(table, [1, 2]) == "user_line_size"
    gui_rules.set_drawing(table, [2], "user_draw_as", "bar")
    assert gui_rules.size_column(table, [2]) == "user_bar_size"
    # A bar in a file and a line in another: no size is the one of both.
    assert gui_rules.size_column(table, [1, 2]) is None


def test_fill_line_sizes_gives_the_typed_size_to_every_curve_and_ignores_a_wrong_one():
    # "Set All Line Sizes To": it writes while the user types, so the text may not be a size yet.
    table = screen_table()
    table.loc[1, "user_line_size"] = 3
    gui_rules.fill_line_sizes(table, "2.5")
    assert set(table["user_line_size"]) == {2.5}
    for text in ("", "abc", "0", "21"):
        gui_rules.fill_line_sizes(table, text)
    assert set(table["user_line_size"]) == {2.5}


def test_fill_column_full_names_gives_the_full_name_only_to_a_column_whose_unit_was_changed():
    # A column in mAU, one in min and one with no unit (NaN), with the header as it is in full_name.
    rows = [("a.asc", "", "UV", "mAU", "UV 280 (mAU)", "", "B", "", "", "", False),
            ("a.asc", "", "Time", "min", "Time (min)", "", "A", "", "", "", False),
            ("a.asc", "", "Level", "NaN", "Level", "", "C", "", "", "", False)]
    table = reader.make_table(rows, ["column_id"])
    # The UV now in AU (e.g. by "Correct All Y1 Units To"); the one with no unit took one; Time kept its unit.
    table["user_unit"] = ["min", "AU", "ml"]
    gui_rules.fill_column_full_names(table)
    # Only the UV takes its header: the word of its unit of the file stays in the name.
    assert dict(zip(table["column_id"], table["user_full_name_column"])) == {"A": "Time", "B": "UV 280 (mAU)",
                                                                             "C": "Level"}


def screen_table():
    """The table of a folder with an x axis column, a UV 280, a UV 254, a UV with no wavelength, a Cond and a Conc."""
    rows = [("a.asc", "", "Time", "ml", "Time", "", "A", "", "", "", False),
            ("a.asc", "UV", "UV", "mAU", "mAU", "UV 280", "B", "UV", "280", "ml", True),
            ("a.asc", "UV", "UV", "mAU", "mAU", "UV 254", "D", "UV", "254", "ml", True),
            ("a.asc", "UV", "UV", "mAU", "mAU", "UV", "F", "UV", "", "ml", True),
            ("a.asc", "Cond", "Cond", "mS/cm", "mS/cm", "Cond", "H", "Cond", "", "ml", True),
            ("a.asc", "Conc", "Conc", "%", "%", "Conc", "J", "Conc", "", "ml", True)]
    return reader.make_table(rows, ["column_id"])


def screen(table, **changes):
    """The column_id of the rows that the main window chooses (screen_choice_rows), with only the 280 nm
    picked; changes replace some options."""
    options = dict(wavelengths=('280',), all_wavelengths=False, plot_grad=False,
                   plot_cond=False, plot_frac=False)
    options.update(changes)
    return list(table.loc[gui_rules.screen_choice_rows(table, **options), "column_id"])


def test_screen_choice_rows_follow_the_options_of_the_window():
    table = screen_table()
    assert screen(table) == ["B"]
    # "Plot All Unique UV": every UV, the one with no wavelength too.
    assert screen(table, wavelengths=(), all_wavelengths=True) == ["B", "D", "F"]
    assert screen(table, wavelengths=(), plot_cond=True, plot_grad=True) == ["H", "J"]
    # A gradient that never leaves 0 % is not chosen; the other curves do not need to leave 0.
    table["flat"] = True
    assert screen(table, wavelengths=(), plot_cond=True, plot_grad=True) == ["H"]


def test_options_still_on_unmark_an_option_with_all_its_curves_off():
    # Manual Edit turned off the UV 280 and the Cond: "280" and "Plot Conductivity" are unmarked; "254"
    # and "Plot Gradient" keep a curve on.
    table = screen_table()
    table["user_enabled"] = ~table["column_id"].isin(["B", "H"])
    assert gui_rules.options_still_on(table, ['280', '254'], all_wavelengths=False, plot_grad=True,
                                      plot_cond=True, plot_frac=False) == {
  "wavelengths": ['254'], "all_wavelengths": False, "plot_grad": True, "plot_cond": False, "plot_frac": False}
    # "Plot All Unique UV" stays while any UV is on.
    assert gui_rules.options_still_on(table, [], True, False, False, False)["all_wavelengths"] is True


def test_standard_rows_are_the_rows_of_a_kind_and_of_a_wavelength():
    table = screen_table()
    assert list(table.loc[gui_rules.standard_rows(table, "UV"), "column_id"]) == ["B", "D", "F"]
    assert list(table.loc[gui_rules.standard_rows(table, "UV", "254"), "column_id"]) == ["D"]


def test_uv_options_marking_one_unmarks_the_other():
    # (Plot All Unique UV, Pick Found Ones) after a click: never both marked.
    assert gui_rules.uv_options("pick", all_on=True, pick_on=True) == (False, True)
    assert gui_rules.uv_options("all", all_on=True, pick_on=True) == (True, False)


def test_uv_options_unmarking_one_keeps_the_other_as_it_is():
    # Both unmarked is fine: a plot with no UV.
    assert gui_rules.uv_options("pick", all_on=False, pick_on=False) == (False, False)
    assert gui_rules.uv_options("all", all_on=False, pick_on=False) == (False, False)


def test_plotted_wavelengths_are_the_marked_ones_only_with_pick_found_ones():
    assert gui_rules.plotted_wavelengths(True, ['280', '254']) == ('280', '254')
    # Pick Found Ones unmarked: the list is locked and its marks are not plotted.
    assert gui_rules.plotted_wavelengths(False, ['280', '254']) == ()


def test_table_x_units_are_the_user_x_units_of_the_curves_with_no_unit_last():
    # A curve in ml and one with no unit (NaN): "—" comes last, to plot only the curves with no unit.
    table = x_units_table()
    assert gui_rules.table_x_units(table) == ["ml", gui_rules.NO_X_UNIT]
    # A unit corrected in the table (e.g. by "Manual Edit") is in the list.
    # "—" is always the last option, even when every curve has a unit.
    table["user_x_unit"] = ["min", "ml"]
    assert gui_rules.table_x_units(table) == ["ml", "min", gui_rules.NO_X_UNIT]


def test_table_x_units_without_any_unit_is_empty():
    # Only curves with no unit: no list (the window then locks the box on "—").
    table = x_units_table()
    table["user_x_unit"] = "NaN"
    assert gui_rules.table_x_units(table) == []


def test_kept_x_unit_keeps_the_chosen_unit_while_it_is_in_the_list():
    assert gui_rules.kept_x_unit("min", ["ml", "min"]) == "min"
    # Gone from the list: the first one.
    assert gui_rules.kept_x_unit("CV", ["ml", "min"]) == "ml"
    # No unit at all: "—".
    assert gui_rules.kept_x_unit("ml", []) == gui_rules.NO_X_UNIT


def settings(**changes):
    """Arguments of x_unit_settings with the starting values of the window; changes replace some."""
    arguments = dict(detected_unit="ml", correct_all_checked=False, correct_all_text="—", convert_checked=False,
                     convert_to_text="min", factor_text="0.5")
    arguments.update(changes)
    return gui_rules.x_unit_settings(**arguments)


def test_x_unit_settings_uses_the_detected_x_unit_when_the_correct_all_button_is_off():
    parameters, problem, notes = settings(detected_unit="min")
    assert parameters == {"x_unit": "min", "convert_x_unit": False}
    assert problem is None and notes == []


def test_x_unit_settings_without_a_unit_leaves_the_unit_empty():
    parameters, _, _ = settings(detected_unit=gui_rules.NO_X_UNIT)
    assert parameters["x_unit"] == ""


def test_x_unit_settings_with_the_correct_all_button_gives_the_typed_unit():
    # The typed unit replaces the one of the files in the table (see fill_x_units).
    parameters, problem, _ = settings(correct_all_checked=True, correct_all_text=" CV ")
    assert parameters == {"x_unit": "CV", "convert_x_unit": False}
    assert problem is None


def test_x_unit_settings_with_the_correct_all_field_empty_sets_nan_and_says_so():
    parameters, problem, notes = settings(correct_all_checked=True, correct_all_text="  ")
    assert parameters["x_unit"] == "NaN"
    assert problem is None
    assert notes == ["X unit was empty: set to NaN"]


def test_x_unit_settings_does_not_convert_from_a_unit_that_is_nan():
    _, problem, _ = settings(correct_all_checked=True, correct_all_text="NaN", convert_checked=True)
    assert "NaN" in problem


def test_x_unit_settings_with_the_conversion_gives_the_unit_to_convert_to_and_the_factor():
    parameters, problem, _ = settings(correct_all_checked=True, correct_all_text="ml", convert_checked=True,
                                      convert_to_text="min", factor_text="0,5")
    assert parameters == {"x_unit": "ml", "convert_x_unit": True,
                          "convert_to_unit": "min", "conversion_factor": 0.5}
    assert problem is None


@pytest.mark.parametrize("changes, expected", [
    (dict(detected_unit="—"), "unit to convert from"),
    (dict(convert_to_text="  "), "unit to convert to"),
    (dict(factor_text="abc"), "must be a number"),
    (dict(factor_text=""), "must be a number"),
    (dict(factor_text="0"), "greater than zero"),
    (dict(factor_text="-2"), "greater than zero"),
])
def test_x_unit_settings_with_the_conversion_on_and_something_wrong_gives_the_problem(changes, expected):
    _, problem, _ = settings(convert_checked=True, **changes)
    assert expected in problem


def test_x_unit_settings_with_the_conversion_off_ignores_the_conversion_fields():
    _, problem, _ = settings(convert_checked=False, convert_to_text="", factor_text="abc")
    assert problem is None


def test_folders_missing_unless_both_the_source_and_the_destination_were_chosen():
    # PLOT without choosing the two folders asks for them.
    folders_missing = gui_rules.folders_missing
    assert folders_missing(False, False)
    assert folders_missing(True, False)
    assert folders_missing(False, True)
    assert not folders_missing(True, True)


def test_number_problem_is_none_when_every_field_is_a_number():
    assert gui_rules.number_problem([("DPI", "300"), ("Width (cm)", "18"), ("Height (cm)", "10.5")]) is None


@pytest.mark.parametrize("text", ["", "   ", "abc", "1,5", "12cm", "nan", "inf", "-inf"])
def test_number_problem_names_the_field_that_is_not_a_number(text):
    assert gui_rules.number_problem([("DPI", "300"), ("Width (cm)", text)]) == "Width (cm) must be a number"


def test_number_problem_stops_at_the_first_wrong_field():
    # Two wrong fields: only the first one, in the order of the window, is told.
    assert gui_rules.number_problem([("DPI", "x"), ("Width (cm)", "y")]) == "DPI must be a number"


@pytest.mark.parametrize("min_text, max_text", [("100", "50"), ("50", "50")])
def test_limits_order_problem_when_both_limits_are_typed_and_min_is_not_below_max(min_text, max_text):
    assert gui_rules.limits_order_problem([("X", False, min_text, False, max_text)]) == \
        "X min has to be less than X max"


@pytest.mark.parametrize("min_auto, max_auto", [(True, False), (False, True), (True, True)])
def test_limits_order_problem_is_none_when_a_limit_is_automatic(min_auto, max_auto):
    # The automatic limit is only known when each file is plotted.
    assert gui_rules.limits_order_problem([("X", min_auto, "100", max_auto, "50")]) is None


def test_limits_order_problem_is_none_when_min_is_below_max():
    assert gui_rules.limits_order_problem([("X", False, "-0.2", False, "305")]) is None


def test_the_balloon_shows_the_limits_order_problem_whole():
    # It is about the two fields: "less than X max" alone would make no sense under the X max field.
    problem = gui_rules.limits_order_problem([("X", False, "9", False, "3")])
    assert gui_rules.without_field_name(problem) == problem


@pytest.mark.parametrize("pdf, png", [(True, True), (True, False), (False, True)])
def test_output_problem_is_none_with_at_least_one_output(pdf, png):
    assert gui_rules.output_problem(pdf, png) is None


def test_output_problem_without_any_output():
    # Nothing would be saved.
    assert gui_rules.output_problem(False, False) == "Choose at least one output"


def test_limits_order_problem_stops_at_the_first_wrong_axis():
    assert gui_rules.limits_order_problem([("X", False, "1", False, "2"), ("Y1", False, "9", False, "3"),
                                           ("Y2", False, "9", False, "3")]) == "Y1 min has to be less than Y1 max"


def test_figure_size_problem_is_none_for_the_default_size():
    assert gui_rules.figure_size_problem("300", "18", "10") is None


@pytest.mark.parametrize("dpi, width, height, problem", [
    ("abc", "18", "10", "DPI must be a number"),
    ("300", "", "10", "Width (cm) must be a number"),
    ("300", "18", "nan", "Height (cm) must be a number"),
    ("0", "18", "10", "DPI must be greater than 0"),
    ("300", "-18", "-10", "Width (cm) must be greater than 0"),
])
def test_figure_size_problem_tells_the_field_that_is_not_a_positive_number(dpi, width, height, problem):
    assert gui_rules.figure_size_problem(dpi, width, height) == problem


@pytest.mark.parametrize("dpi, width, height", [
    ("1200", "50", "50"),  # 558 million pixels: too big
    ("0.001", "18", "10"),  # a few pixels: too small
])
def test_figure_size_problem_when_the_image_in_pixels_is_out_of_range(dpi, width, height):
    assert gui_rules.figure_size_problem(dpi, width, height) == \
        "Figure size out of range: check Width, Height or DPI"


@pytest.mark.parametrize("dpi, width, height", [
    ("1200", "18", "10"),  # 40 million pixels
    ("300", "50", "50"),  # 35 million pixels
])
def test_figure_size_problem_is_none_for_big_images_inside_the_range(dpi, width, height):
    assert gui_rules.figure_size_problem(dpi, width, height) is None


@pytest.mark.parametrize("changes, problem", [
    ({}, None),  # the values of the window when it opens
    ({"selected_bar_width": "abc"}, "Width must be a number"),
    ({"selected_line_size": "50"}, "Line Size must be above 0 and up to 20"),
    ({"selected_line_size": "50", "line_unit": "%"}, None),
    ({"selected_bar_height": "0"}, "Height (Y %) must be above 0 and up to 1000"),
    ({"selected_bar_opacity": "101"}, "Opacity (%) must be between 0 and 100"),
    ({"selected_dot_size": "50"}, "Dot Size must be above 0 and up to 20"),
    ({"selected_dot_size": "50", "dot_unit": "%"}, None),
])
def test_selected_format_problem_names_the_field_that_is_wrong(changes, problem):
    assert gui_rules.selected_format_problem({**gui_rules.SELECTED_FORMAT_DEFAULTS, **changes}) == problem


def test_selected_format_settings_at_the_start_are_the_defaults_of_the_plot():
    settings = gui_rules.selected_format_settings(gui_rules.SELECTED_FORMAT_DEFAULTS)
    assert gui_rules.PlotConfig(**settings) == gui_rules.PlotConfig()


@pytest.mark.parametrize("setting", gui_rules.SELECTED_SIZE_UNITS)
@pytest.mark.parametrize("unit, size", [("%", 0.5), ("pt", 50)])
def test_selected_format_settings_give_a_size_in_percentage_as_a_part_of_the_interval(setting, unit, size):
    unit_name, percent_setting, _ = gui_rules.SELECTED_SIZE_UNITS[setting]
    settings = gui_rules.selected_format_settings({**gui_rules.SELECTED_FORMAT_DEFAULTS, setting: "50", unit_name: unit})
    assert (settings[setting], settings[percent_setting]) == (size, unit == "%")


@pytest.mark.parametrize("message, expected", [
    ("DPI must be a number", "must be a number"),
    ("Name Label Distance (% Mark Height) must be between -1000 and 1000", "must be between -1000 and 1000"),
    ("Legend Columns must be an integer between 1 and 7", "must be an integer between 1 and 7"),
    ("Fractions list is empty", "Fractions list is empty"),
    ("Figure size out of range: check Width, Height or DPI", "Figure size out of range: check Width, Height or DPI"),
])
def test_without_field_name_keeps_only_what_the_field_must_be(message, expected):
    # The error balloon is under the field, so the name of the field is left out.
    assert gui_rules.without_field_name(message) == expected


@pytest.mark.parametrize("text", ["2,3,4,5", "A1", " A1 , 12 ", "7,"])
def test_selected_fractions_problem_is_none_with_at_least_one_name(text):
    assert gui_rules.selected_fractions_problem(text) is None


@pytest.mark.parametrize("text", ["", "   ", ",", " , ,"])
def test_selected_fractions_problem_tells_the_list_is_empty(text):
    assert gui_rules.selected_fractions_problem(text) == "Fractions list is empty"


@pytest.mark.parametrize("text", ["1", "4", "7", "4.0"])
def test_legend_columns_problem_is_none_for_values_in_range(text):
    assert gui_rules.legend_columns_problem(text) is None


@pytest.mark.parametrize("text, problem", [
    ("abc", "Legend Columns must be a number"),
    ("", "Legend Columns must be a number"),
    ("0", "Legend Columns must be an integer between 1 and 7"),
    ("8", "Legend Columns must be an integer between 1 and 7"),
    ("2.5", "Legend Columns must be an integer between 1 and 7"),
])
def test_legend_columns_problem_tells_what_is_wrong(text, problem):
    assert gui_rules.legend_columns_problem(text) == problem


@pytest.mark.parametrize("text", ["1", "0.5", "0.01", "20"])
def test_line_size_problem_is_none_for_values_in_range(text):
    assert gui_rules.line_size_problem(text) is None


@pytest.mark.parametrize("text, problem", [
    ("abc", "Size must be a number"),
    ("", "Size must be a number"),
    ("0", "Size must be above 0 and up to 20"),
    ("-1", "Size must be above 0 and up to 20"),
    ("20.5", "Size must be above 0 and up to 20"),
])
def test_line_size_problem_tells_what_is_wrong(text, problem):
    assert gui_rules.line_size_problem(text) == problem


@pytest.mark.parametrize("text", ["10", "0", "300", "-300", "-2.5"])
def test_title_distance_problem_is_none_for_values_in_range(text):
    assert gui_rules.title_distance_problem(text) is None


@pytest.mark.parametrize("text, problem", [
    ("abc", "Distance Title-Graphic must be a number"),
    ("", "Distance Title-Graphic must be a number"),
    ("300.5", "Distance Title-Graphic must be between -300 and 300"),
    ("-300.5", "Distance Title-Graphic must be between -300 and 300"),
])
def test_title_distance_problem_tells_what_is_wrong(text, problem):
    assert gui_rules.title_distance_problem(text) == problem


@pytest.mark.parametrize("text", ["50", "0", "300", "12.5"])
def test_y_axes_distance_problem_is_none_for_values_in_range(text):
    assert gui_rules.y_axes_distance_problem(text) is None


@pytest.mark.parametrize("text, problem", [
    ("abc", "Y2-Y3 Distance must be a number"),
    ("", "Y2-Y3 Distance must be a number"),
    ("-1", "Y2-Y3 Distance must be between 0 and 300"),
    ("300.5", "Y2-Y3 Distance must be between 0 and 300"),
])
def test_y_axes_distance_problem_tells_what_is_wrong(text, problem):
    assert gui_rules.y_axes_distance_problem(text) == problem


@pytest.mark.parametrize("fields", [
    [("Title Font Size", "12", True), ("Ticks Size", "8.5", False)],
    [("Title Font Size", "1", True), ("Ticks Size", "72", False)],  # the two ends of the range
    [("Title Font Size", "12.0", True)],  # a whole number written with a decimal point
])
def test_font_sizes_problem_is_none_for_sizes_in_range(fields):
    assert gui_rules.font_sizes_problem(fields) is None


@pytest.mark.parametrize("field, problem", [
    (("Title Font Size", "abc", True), "Title Font Size must be a number"),
    (("Ticks Size", "", False), "Ticks Size must be a number"),
    (("Title Font Size", "12.5", True), "Title Font Size must be an integer between 1 and 72"),
    (("Title Font Size", "0", True), "Title Font Size must be an integer between 1 and 72"),
    (("Title Font Size", "73", True), "Title Font Size must be an integer between 1 and 72"),
    (("Ticks Size", "0.5", False), "Ticks Size must be between 1 and 72"),
    (("Ticks Size", "72.5", False), "Ticks Size must be between 1 and 72"),
])
def test_font_sizes_problem_tells_what_is_wrong(field, problem):
    assert gui_rules.font_sizes_problem([field]) == problem


@pytest.mark.parametrize("text", ["0.1", "50", "100"])
def test_range_problem_is_none_for_a_value_in_range_without_its_minimum(text):
    assert gui_rules.range_problem([("Size", text, 0, 100, False)]) is None


@pytest.mark.parametrize("text", ["0", "50", "100"])
def test_range_problem_is_none_for_a_value_in_range_with_its_minimum(text):
    assert gui_rules.range_problem([("Opacity", text, 0, 100, True)]) is None


@pytest.mark.parametrize("field, problem", [
    (("Size", "abc", 0, 100, False), "Size must be a number"),
    (("Size", "0", 0, 100, False), "Size must be above 0 and up to 100"),
    (("Size", "100.5", 0, 100, False), "Size must be above 0 and up to 100"),
    (("Opacity", "-1", 0, 100, True), "Opacity must be between 0 and 100"),
    (("Opacity", "101", 0, 100, True), "Opacity must be between 0 and 100"),
])
def test_range_problem_tells_what_is_wrong(field, problem):
    assert gui_rules.range_problem([field]) == problem


def test_range_problem_stops_at_the_first_wrong_field():
    fields = [("Size", "50", 0, 100, False), ("Height", "0", 0, 100, False), ("Opacity", "abc", 0, 100, True)]
    assert gui_rules.range_problem(fields) == "Height must be above 0 and up to 100"


@pytest.mark.parametrize("width, height, opacity", [
    ("80", "20", "50"),  # the values of the window when it opens
    ("1000", "1000", "100"),  # the largest accepted
    ("0.1", "0.1", "0"),
])
def test_bars_problem_is_none_for_text_values_bars_in_range(width, height, opacity):
    assert text_values_bars_problem(width, height, opacity) is None


@pytest.mark.parametrize("width, height, opacity, problem", [
    ("abc", "20", "50", "Bar Width must be a number"),
    ("80", "0", "50", "Mark Height must be above 0 and up to 1000"),
    ("1001", "20", "50", "Bar Width must be above 0 and up to 1000"),
    ("80", "20", "101", "Mark Opacity must be between 0 and 100"),
    ("80", "20", "-1", "Mark Opacity must be between 0 and 100"),
])
def test_bars_problem_names_the_text_values_field_that_is_wrong(width, height, opacity, problem):
    assert text_values_bars_problem(width, height, opacity) == problem


LABELS_OF_THE_WINDOW = ["100", "20", "75", "75"]  # the values of the names of the fractions when the window opens


def text_values_bars_problem(width, height, opacity):
    """bars_problem with the Width, Height and Opacity of the bars of TEXT VALUES; all the other fields are fine."""
    return gui_rules.bars_problem([width, height, opacity] + LABELS_OF_THE_WINDOW)


def labels_problem(size, distance, oscillate, position):
    """bars_problem with the four percentages of the names of the fractions; all the other fields are fine."""
    return gui_rules.bars_problem(["80", "20", "50", size, distance, oscillate, position])


@pytest.mark.parametrize("size, distance, oscillate, position", [
    ("100", "20", "75", "75"),  # the values of the window when it opens
    ("1000", "1000", "1000", "1000"),
    ("0.1", "-1000", "-1000", "-1000"),  # the Size is above 0; the other three may be negative
])
def test_bars_problem_is_none_for_names_of_the_fractions_in_range(size, distance, oscillate, position):
    assert labels_problem(size, distance, oscillate, position) is None


@pytest.mark.parametrize("size, distance, oscillate, position, problem", [
    ("abc", "20", "75", "75", "Name Label Size (% X Interval) must be a number"),
    ("0", "20", "75", "75", "Name Label Size (% X Interval) must be above 0 and up to 1000"),
    ("1001", "20", "75", "75", "Name Label Size (% X Interval) must be above 0 and up to 1000"),
    ("100", "1001", "75", "75", "Name Label Distance (% Mark Height) must be between -1000 and 1000"),
    ("100", "20", "-1001", "75", "Name Label Height Oscillate must be between -1000 and 1000"),
    ("100", "20", "75", "1001", "Name Horizontal Shift (% X Interval) must be between -1000 and 1000"),
])
def test_bars_problem_names_the_names_of_the_fractions_field_that_is_wrong(size, distance, oscillate, position, problem):
    assert labels_problem(size, distance, oscillate, position) == problem


class FakeVariable:
    """Stands for a tkinter StringVar, which needs a window."""
    def __init__(self, value):
        self.value = value

    def set(self, value):
        self.value = value


class FakeField:
    """Stands for a tkinter field, which needs a window: keeps the state it was given."""
    def __init__(self):
        self.state = None

    def config(self, state):
        self.state = state


def test_set_enabled_turns_the_fields_on_with_true_and_off_with_false():
    fields = [FakeField(), FakeField()]
    chroma_plot_gui.set_enabled(True, fields)
    assert [field.state for field in fields] == [chroma_plot_gui.NORMAL] * 2
    chroma_plot_gui.set_enabled(False, fields)
    assert [field.state for field in fields] == [chroma_plot_gui.DISABLED] * 2


def test_select_directory_sets_the_folder_and_says_it_was_chosen(monkeypatch):
    monkeypatch.setattr(chroma_plot_gui.filedialog, "askdirectory", lambda: "C:/runs")
    variable = FakeVariable("C:/")
    assert chroma_plot_gui.select_directory(variable) is True
    assert variable.value == "C:/runs"


def test_select_directory_canceled_keeps_the_folder_and_says_it_was_not_chosen(monkeypatch):
    # Canceling the dialog gives an empty text: the window must not read the folder again.
    monkeypatch.setattr(chroma_plot_gui.filedialog, "askdirectory", lambda: "")
    variable = FakeVariable("C:/")
    assert chroma_plot_gui.select_directory(variable) is False
    assert variable.value == "C:/"


def test_section_text_has_the_title_and_one_line_per_file():
    # Same format as the plot report; also used by the window about files that could not be read.
    assert gui_rules.section_text("Not read", [("a.txt", "bad file"), ("b.asc", "no data")]) == (
        "Not read\n"
        "  a.txt: bad file\n"
        "  b.asc: no data")


def test_folder_message_says_the_folder_has_no_txt_or_asc_files():
    assert gui_rules.folder_message([], 0) == "Empty folder: no .txt, .asc or .csv files found"


def test_folder_message_says_how_many_files_were_read():
    # The number helps to notice a wrong folder.
    assert gui_rules.folder_message([], 1) == "1 file was read successfully"
    assert gui_rules.folder_message([], 12) == "12 files were read successfully"


def test_folder_message_lists_the_files_that_could_not_be_read():
    assert gui_rules.folder_message([("c.txt", "bad file")], 3) == "Not read\n  c.txt: bad file"


def test_report_text_lists_files_not_plotted_then_warnings():
    # The window at the end shows the errors first, then the warnings, one line each.
    failures = [("broken.txt", "no absorbance data")]
    warnings = [("Superdex 200.asc", "280 nm missing"), ("HiTrap.txt", "no conductivity data")]
    assert gui_rules.report_text(failures, warnings) == (
        "Not plotted\n"
        "  broken.txt: no absorbance data\n"
        "\n"
        "Warnings\n"
        "  Superdex 200.asc: 280 nm missing\n"
        "  HiTrap.txt: no conductivity data")


def test_report_text_leaves_out_empty_parts():
    # Only warnings: no "Not plotted" title; nothing at all: empty text (no window is opened).
    assert gui_rules.report_text([], [("a.txt", "no gradient data")]) == "Warnings\n  a.txt: no gradient data"
    assert gui_rules.report_text([], []) == ""
