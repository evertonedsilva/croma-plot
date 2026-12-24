"""Window to choose the folders and plot settings, then plot every file."""
import io
import math
from typing import NamedTuple
from tkinter import *
from tkinter import colorchooser
from tkinter import filedialog
from tkinter import messagebox
from tkinter import scrolledtext
from tkinter import font as tk_font
from tkinter import ttk

import pandas as pd
from matplotlib import font_manager
from matplotlib.figure import Figure

from plotting import (check_and_process_files_to_plot, parse_selected_fractions, settings_problem, LINE_STYLES,
                      MARKERS)
from reader import (scan_folder, table_wavelengths, empty_table, curves_of, table_full_name, column_key, sort_units,
                    drawing_of_kind, NO_UNIT, CURVE, COLUMN)
from config import PlotConfig

# Default wavelength when the folder has none.
NO_WAVELENGTH = '—'
# What the button of a list (the wavelengths, the curves of a y axis) shows when nothing is marked.
NO_CHOICE = '—'
# Text after the first marked item, on the button that opens a list: none, one, or more marked.
SELECT_HERE_TEXT = 'Select here ▼'
SELECT_MORE_TEXT = 'Select more ▼'
SELECTED_MORE_TEXT = 'Selected +{} ▼'
# Fixed width (in characters) of the button that opens a list, and the longest name shown on it, so
# "Select ..." always fits.
CHOICE_BUTTON_WIDTH = 42
CHOICE_NAME_MAX = 26
# What the "Use Only X Data In" box shows when the files have no unit (and its last option, to plot only the curves
# with no unit), and the field of "Correct All X Units To" while its button is off.
NO_X_UNIT = '—'
# Wavelength marked by default: the first of these found in the files, else the lowest wavelength.
PREFERRED_WAVELENGTHS = ('280', '220', '254')
# Width (in characters) of the fields that show the Source and Destination folders.
FOLDER_FIELD_WIDTH = 60
# Width (in characters) of the field to type the selected fractions, e.g. "2,3,4,5".
SELECTED_FRACTIONS_FIELD_WIDTH = 35
# Width (pixels) of each column of the PLOT OPTIONS block: it keeps the spacing the block had before.
# Column 1 is left out (it was empty space), so the block starts further to the left.
PLOT_OPTIONS_COLUMN_WIDTHS = {2: 110, 3: 111, 4: 127, 5: 125, 6: 131, 7: 105, 8: 107, 9: 101}
# Minimum width (pixels) of a column of the main window: the Height field of PLOT OPTIONS was what gave
# column 5 its width, and with it moved to its own frame the column keeps the width the rows below had.
CONTENT_COLUMN_WIDTHS = {5: 80}
# Font of the title and of the graphic when the window opens: the one of the plot settings (Arial).
DEFAULT_FONT = PlotConfig().font
# Width (in characters) of the boxes to choose the font of the title and of the graphic.
FONT_BOX_WIDTH = 25
# Inches in one centimeter (the same value the plot uses), and the range accepted for the image in pixels.
CM_TO_INCH = 0.3937
# Figure size when the window opens, and the value a field goes back to when its size is not accepted:
# a width of 17 cm (two columns of an article) and a height that follows the golden ratio.
DEFAULT_DPI = 300
DEFAULT_WIDTH_CM = 17
DEFAULT_HEIGHT_CM = 10.5
# Bars of the selected fractions and bars of TEXT VALUES when the window opens (Size or Width %, Height %,
# Opacity %); Size, Width and Height accept up to MAX_BAR_PERCENT (a bar wider or taller than its space is fine,
# e.g. to go over the neighbors).
DEFAULT_SELECTED_BAR_SIZE = 80
DEFAULT_SELECTED_BAR_HEIGHT = 20
DEFAULT_SELECTED_BAR_OPACITY = 50
DEFAULT_BAR_WIDTH = 80
DEFAULT_BAR_HEIGHT = 20
DEFAULT_BAR_OPACITY = 50
# The names of the fractions (Size % of the bar width, Distance % of the bar height, Height Oscillate, Position).
DEFAULT_LABEL_SIZE_PERCENT = 100
DEFAULT_LABEL_DISTANCE = 20
DEFAULT_LABEL_OSCILLATE = 75
DEFAULT_LABEL_POSITION = 75
MAX_BAR_PERCENT = 1000
# Limits of the axes when the window opens (typed in the fields; they are used only with "Custom:").
DEFAULT_X_MIN = 3
DEFAULT_X_MAX = 160
DEFAULT_Y_MIN = -0.2
DEFAULT_Y_MAX = 305
# Distance (points) of the third y axis from the second one, when the window opens, and the largest accepted.
DEFAULT_Y_AXES_DISTANCE = 50
MAX_Y_AXES_DISTANCE = 300
# Fractions typed after "Selected:" when the window opens.
DEFAULT_SELECTED_FRACTIONS = '2,3,4,5'
# Columns of the legend when the window opens, and the most that fit in the plot.
DEFAULT_LEGEND_COLUMNS = 4
MAX_LEGEND_COLUMNS = 7
# Thickness (points) of the lines of the curves when the window opens, and the largest accepted.
DEFAULT_LINE_SIZE = 1
MAX_LINE_SIZE = 20
# Distance (points) between the title and the graphic when the window opens, and the largest accepted (up or down).
DEFAULT_TITLE_DISTANCE = 10
MAX_TITLE_DISTANCE = 300
# Font sizes (points) when the window opens, and the range accepted for all of them.
DEFAULT_TITLE_FONT_SIZE = 12
DEFAULT_GRAPHIC_FONT_SIZE = 10
DEFAULT_TICKS_SIZE = 8
DEFAULT_LEGEND_FONT_SIZE = 8
DEFAULT_NAME_LABEL_SIZE = 8
MIN_FONT_SIZE = 1
MAX_FONT_SIZE = 72
MIN_FIGURE_PIXELS = 100 * 100
MAX_FIGURE_PIXELS = 100_000_000
# Unit of each kind of curve (user_kind) with "Use File Units" off, whatever the unit of its file.
FIXED_UNITS = {"UV": "mAU", "Cond": "mS/cm", "Conc": "%", "Fraction": "num"}
# "Manual Edit": the columns of the table that it edits, in the order of the window, and their titles; the
# text of a cell whose value is not the same in every file; and the kinds of the list (text -> user_kind), "—" for
# no kind. A curve with no kind or "UV_extra" shows an empty cell.
EDIT_COLUMNS = {f"user_full_name{CURVE}": "Name", "user_kind": "Type", "user_wavelength": "nm",
                "user_unit": "Y Unit", "user_x_unit": "X Unit"}
# With the free x axis ("FREE CHOOSE ANY COLUMN AS X or Y") the window edits the columns: only their name and unit.
FREE_EDIT_COLUMNS = {f"user_full_name{COLUMN}": "Name", "user_unit": "Unit"}
AS_IN_FILES = "As in Files"
# "Manual Format": the columns of the table that it edits, with their titles and their choices (the values of the table,
# which the window shows with a capital letter; none for the color, the size and the style, which have their own fields).
FORMAT_COLUMNS = {"user_data_type": ("Data", ("numeric", "categorical")),
                  "user_draw_as": ("Draw As", ("line", "point", "bar")), "user_color": ("Color", ()),
                  "user_line_size": ("Size", ()),
                  "user_line_style": ("Style", ())}
# Width and height (pixels) of the samples of the lines and of the points in "Manual Format".
STYLE_SAMPLE_SIZE = (80, 16)
# What the color field shows for a curve with the automatic color of the plot ("" in the table).
AUTO_COLOR = "Auto"
# The tables of a folder that the window keeps (see scan_folder), and the end of the names of the columns that each one
# finds its curves by (see named_rows).
TABLE_SUFFIXES = {'curves': CURVE, 'columns': COLUMN}
EDIT_KINDS = {NO_CHOICE: "", "Fraction": "Fraction", "Gradient": "Conc", "UV": "UV", "Conductivity": "Cond"}


def font_choices(names):
    """Font names for the font boxes: each one once, in alphabetical order (upper or lower case does not matter)."""
    return sorted(set(names), key=str.lower)


def installed_fonts():
    """The fonts that matplotlib finds on the computer, as font_choices gives them: the plot can use them all."""
    return font_choices(font.name for font in font_manager.fontManager.ttflist)


def default_font(fonts):
    """Font chosen when the window opens: DEFAULT_FONT if it is in fonts (or there is none), else the first one."""
    if DEFAULT_FONT in fonts or not fonts:
        return DEFAULT_FONT
    return fonts[0]


def first_default_wavelength(wavelengths):
    """Wavelength marked by default, e.g. '280'; NO_WAVELENGTH if there is no wavelength."""
    for wavelength in PREFERRED_WAVELENGTHS:
        if wavelength in wavelengths:
            return wavelength
    return min(wavelengths, key=int) if wavelengths else NO_WAVELENGTH


def x_unit_state(units):
    """How the fields of the x unit are after the Source folder is chosen, given its units.

    units are the x units of the curves of the folder, as table_x_units gives them. With units, they fill
    the "Use Only X Data In" box and the "Correct All X Units To" button is free (not marked, with its field off).
    Without any, the box is locked on NO_X_UNIT, and the button is locked and marked, with its
    field holding NO_UNIT ("NaN").
    """
    if units:
        return {"detected_units": list(units), "detected_unit": units[0], "detected_locked": False,
                "correct_all_checked": False, "correct_all_locked": False, "correct_all_text": NO_X_UNIT}
    return {"detected_units": [NO_X_UNIT], "detected_unit": NO_X_UNIT, "detected_locked": True,
            "correct_all_checked": True, "correct_all_locked": True, "correct_all_text": NO_UNIT}


def table_x_units(table):
    """Units of the "Use Only X Data In" box: the user_x_unit of the curves of the table of the folder (see
    scan_folder), so a unit corrected by "Manual Edit" or "Correct All X Units To" is in it, each one once, as
    sort_units gives them, with NO_X_UNIT always last, to plot only the curves with no unit (NO_UNIT), e.g.
    ["ml", "min", "—"]. No curve with a unit: an empty list."""
    units = sort_units(set(curves_of(table)["user_x_unit"]) - {"", NO_UNIT})
    return units + [NO_X_UNIT] if units else []


def kept_x_unit(chosen, units):
    """Unit shown in the "Use Only X Data In" box when its list is made again: the chosen one while it is in the units,
    else the first one; NO_X_UNIT if there is no unit."""
    if chosen in units:
        return chosen
    return units[0] if units else NO_X_UNIT


def x_unit_settings(detected_unit, correct_all_checked, correct_all_text, convert_checked, convert_to_text, factor_text):
    """Parameters of the x unit for the PlotConfig, from what the window shows: (parameters, problem, notes).

    The unit is the one typed in the field of "Correct All X Units To" when its button is marked (it replaces
    the unit of the files in the table: see fill_x_units), else the one of the "Use Only X Data In" box
    (NO_X_UNIT is no unit, ""). problem is the reason why the plot cannot go on, or None. notes are lines for
    the report after the plot.
    """
    notes = []
    if correct_all_checked:
        unit = correct_all_text.strip()
        if not unit:
            unit = NO_UNIT
            notes.append(f"X unit was empty: set to {NO_UNIT}")
    else:
        unit = '' if detected_unit == NO_X_UNIT else detected_unit
    parameters = {"x_unit": unit, "convert_x_unit": convert_checked}
    if not convert_checked:
        return parameters, None, notes

    convert_to = convert_to_text.strip()
    if not unit:
        return parameters, "choose or type the unit to convert from", notes
    if not convert_to:
        return parameters, "type the unit to convert to", notes
    try:
        factor = float(factor_text.strip().replace(',', '.'))
    except ValueError:
        return parameters, "the conversion factor must be a number", notes
    parameters.update(convert_to_unit=convert_to, conversion_factor=factor)
    return parameters, settings_problem(PlotConfig(**parameters)), notes


def default_wavelengths(wavelengths):
    """Wavelengths marked when the Source folder is chosen: only first_default_wavelength, e.g. ['280'];
    none if the folder has no wavelength."""
    return [first_default_wavelength(wavelengths)] if wavelengths else []


def kept_wavelengths(chosen, wavelengths):
    """Wavelengths marked when the list is made again after "Manual Edit": the chosen ones that are still
    in the wavelengths, in the order they were marked; the others are unmarked."""
    return [wavelength for wavelength in chosen if wavelength in wavelengths]


def toggle_choice(chosen, item):
    """A copy of chosen with the item unmarked if it was marked, else marked at the end.

    Used by the lists of the window (the wavelengths, the curves of a y axis). The order of the clicks
    is the order of the curves in the plot.
    """
    if item in chosen:
        return [marked for marked in chosen if marked != item]
    return chosen + [item]


def choice_button_text(chosen):
    """Text of the button of a list: only the first marked item and how many more, so long names do not
    make the button too wide, e.g. "280   Selected +2 ▼", "280   Select more ▼" or "—   Select here ▼"."""
    if not chosen:
        return f"{NO_CHOICE}   {SELECT_HERE_TEXT}"
    first = chosen[0]
    if len(first) > CHOICE_NAME_MAX:
        first = first[:CHOICE_NAME_MAX - 1] + "…"
    if len(chosen) == 1:
        return f"{first}   {SELECT_MORE_TEXT}"
    return f"{first}   {SELECTED_MORE_TEXT.format(len(chosen) - 1)}"


def curve_label(name, unit):
    """Text of a curve in the lists of the y axes, e.g. "Cond", "mS/cm" -> "Cond (mS/cm)".

    A curve with no unit (NO_UNIT) shows "-", so the user sees that none was found; only on the screen,
    the column keeps its name.
    """
    return f"{name} ({'-' if unit == NO_UNIT else unit})"


def single_choice_button_text(label):
    """Text of the button of a list with one choice (a free x axis): the chosen item, or "—   Select here ▼".

    A long name is cut, as in choice_button_text.
    """
    if not label:
        return f"{NO_CHOICE}   {SELECT_HERE_TEXT}"
    if len(label) > CHOICE_NAME_MAX:
        label = label[:CHOICE_NAME_MAX - 1] + "…"
    return f"{label}   ▼"


def x_choice_button_text(labels):
    """Text of the button of the list of a free x axis, from the columns that are its x axis in at least one file:
    the column (see single_choice_button_text), or, with another column in some files, the first one and how many
    more (see choice_button_text)."""
    if len(labels) > 1:
        return choice_button_text(labels)
    return single_choice_button_text(labels[0] if labels else '')


def custom_axes_settings(custom, y_axes, free_x=False, x_chosen=(False, False, False)):
    """Parameters of the custom axes for the PlotConfig, from what the window shows: (parameters, problem).

    custom: the CUSTOM mode is on; if not, it only turns the custom axes off. y_axes are Y1, Y2 and Y3, each
    a dict with chosen (the curves) and limits ({"min": (auto, value), "max": (auto, value)}). The curves, the typed
    unit and the type are not sent: they are in the table of the folder (user_y1..., fill_typed_units, fill_axis_types).
    free_x: "FREE CHOOSE ANY COLUMN AS X or Y" is on; x_chosen then says, for X1, X2 and X3, if the axis has a column
    in at least one file (the columns are not sent: they are in the table, user_x1...). problem is the reason why
    the plot cannot go on, or None.
    """
    if not custom:
        return {"custom_y_axes": False}, None
    parameters = {"custom_y_axes": True, "free_x": free_x}
    for number, axis in enumerate(y_axes, start=1):
        for limit in ("min", "max"):
            auto, value = axis["limits"][limit]
            parameters[f"y{number}_{limit}_auto"] = auto
            parameters[f"y{number}_{limit}"] = value
    if not any(axis["chosen"] for axis in y_axes):
        return parameters, f"choose a {'column' if free_x else 'curve'} for Y1, Y2 or Y3"
    if free_x:
        # Each y axis with columns is plotted against the x axis of the same number.
        for number, (axis, has_x_column) in enumerate(zip(y_axes, x_chosen), start=1):
            if axis["chosen"] and not has_x_column:
                return parameters, f"choose a column for X{number}"
    return parameters, None


def fill_typed_units(table, y_axes, use_file_units, start_again=True):
    """Write in the table of the folder (see scan_folder) the user_unit that the plot uses.

    With start_again, what was written before does not count: with use_file_units ("Use File Units" marked)
    every row takes the unit of its file (unit of the table); without it, a row with a kind (user_kind) takes the
    fixed unit of its kind (FIXED_UNITS), and the others the unit of the file. Without start_again (after
    "Manual Edit" was opened) every row keeps its unit. Then the rows in each y axis (user_y1, user_y2, user_y3)
    that has "Correct All Yn Units To" on take the unit typed for that axis, whatever use_file_units. y_axes are Y1,
    Y2 and Y3, with correct_all_checked and unit (the typed one); a row in more than one of these axes takes the unit
    of the last one."""
    if start_again:
        fixed = table["user_kind"].map(FIXED_UNITS)
        table["user_unit"] = table["unit"] if use_file_units else fixed.fillna(table["unit"])
    for number, axis in enumerate(y_axes, start=1):
        typed_unit = axis["unit"].strip() if axis["correct_all_checked"] else ""
        if typed_unit:
            table.loc[table[f"user_y{number}"], "user_unit"] = typed_unit


def fill_axis_types(table, y_axes):
    """Write in the table of the folder (see scan_folder) how each curve is drawn: user_data_type and user_draw_as.

    The rows chosen in "Manual Format" (user_formatted) stay as they are. In the others, what was written before does
    not count: every row is drawn as its kind (user_kind, see drawing_of_kind). Then the rows in each y axis (user_y1,
    user_y2, user_y3) of type "cat" ("Text Values") are categorical, drawn as bars. y_axes are Y1, Y2 and Y3, with
    their type ("num" or "cat"); none in the standard mode, which has no such type."""
    free = ~table["user_formatted"].astype(bool)
    drawings = [drawing_of_kind(kind) for kind in table["user_kind"]]
    data_types = pd.Series([data_type for data_type, _ in drawings], index=table.index, dtype=object)
    draw_as = pd.Series([draw_as for _, draw_as in drawings], index=table.index, dtype=object)
    for number, axis in enumerate(y_axes, start=1):
        if axis["type"] == "cat":
            in_axis = table[f"user_y{number}"].astype(bool)
            data_types[in_axis], draw_as[in_axis] = "categorical", "bar"
    table["user_data_type"] = data_types.where(free, table["user_data_type"])
    table["user_draw_as"] = draw_as.where(free, table["user_draw_as"])


def forget_drawings_of_axis(table, number):
    """The rows in the y axis number (1, 2 or 3) are no longer the ones chosen in "Manual Format" (user_formatted): a
    click on the Type of the axis sets all its curves (see fill_axis_types)."""
    table.loc[table[f"user_y{number}"].astype(bool), "user_formatted"] = False


def set_drawing(table, rows, column, value):
    """Write what was chosen in "Manual Format" for the rows (their index): value in the column (one of
    FORMAT_COLUMNS, or a user_full_name). The two that the Type of an axis writes are then kept by fill_axis_types
    (user_formatted), and a name by write_names (user_named_curve or user_named_column)."""
    table.loc[rows, column] = value
    for suffix in (CURVE, COLUMN):
        if column == f"user_full_name{suffix}":
            table.loc[rows, f"user_named{suffix}"] = True
    if column in ("user_data_type", "user_draw_as"):
        table.loc[rows, "user_formatted"] = True
    if column == "user_bar_size":
        table.loc[rows, "user_bar_sized"] = True


def size_column(table, rows):
    """The column of the table with the size of the rows (their index) of a curve: user_bar_size while they are drawn
    as bars, else user_line_size (lines and points); None with both, e.g. a bar in a file and a line in another."""
    bars = table.loc[rows, "user_draw_as"] == "bar"
    if bars.all():
        return "user_bar_size"
    return None if bars.any() else "user_line_size"


def style_column(table, rows):
    """The column of the table with the style of the rows (their index) of a curve: user_line_style for lines,
    user_marker for points; None for bars, which have no style, and for a curve not drawn the same in all its rows."""
    drawings = set(table.loc[rows, "user_draw_as"])
    return {"line": "user_line_style", "point": "user_marker"}.get(drawings.pop()) if len(drawings) == 1 else None


def style_sample(column, style):
    """A picture (PNG) of a style of the column: a line (user_line_style) or three points (user_marker), as the plot
    draws them, STYLE_SAMPLE_SIZE big."""
    width, height = STYLE_SAMPLE_SIZE
    figure = Figure(figsize=(width / 100, height / 100), dpi=100)
    axes = figure.add_axes([0, 0, 1, 1])
    axes.axis('off')
    if column == "user_line_style":
        axes.plot([0, 1], [0, 0], color='black', linewidth=1.5, linestyle=LINE_STYLES[style])
    else:
        axes.plot([0.2, 0.5, 0.8], [0, 0, 0], color='black', linestyle='None', marker=style, markersize=7)
    axes.set_xlim(-0.05, 1.05)
    picture = io.BytesIO()
    figure.savefig(picture, format='png', transparent=True)
    return picture.getvalue()


def bar_size_problem(text):
    """Reason why the size of the bars of a curve (typed in "Manual Format", % of their space) is not accepted, or
    None: a number above 0 and at most MAX_BAR_PERCENT."""
    return range_problem([("Size", text, 0, MAX_BAR_PERCENT, False)])


def fill_bar_sizes(table, fraction_size, other_size, custom):
    """Write in the table of the folder the user_bar_size of the curves that did not get one in "Manual Format"
    (user_bar_sized): fraction_size, the text of "Selected Frac Bar Size", for the fractions of the standard mode, and
    other_size, the text of "Bar Width" (FORMAT), for the others and for every curve of the custom mode. While
    one of them is not a size, e.g. the user is typing, nothing changes."""
    if bar_size_problem(fraction_size) or bar_size_problem(other_size):
        return
    sizes = pd.Series(float(other_size), index=table.index)
    if not custom:
        sizes[table["user_kind"] == "Fraction"] = float(fraction_size)
    table["user_bar_size"] = table["user_bar_size"].where(table["user_bar_sized"].astype(bool), sizes)


def forget_bar_sizes(table, fractions, custom):
    """The curves of one of the two bar sizes of the main window (see fill_bar_sizes) no longer have the size chosen in
    "Manual Format": it was typed there, which sets all of them. fractions: "Selected Frac Bar Size", else "Bar
    Width"."""
    is_fraction = table["user_kind"] == "Fraction"
    rows = is_fraction if fractions else ~is_fraction | custom
    table.loc[rows, "user_bar_sized"] = False


def fill_line_sizes(table, text):
    """Give every curve of the table the line size typed in "Set All Line Sizes To" (user_line_size). A text that is
    not a size (see line_size_problem), e.g. while the user is typing, changes nothing."""
    if line_size_problem(text) is None:
        table["user_line_size"] = float(text)


def drawing_text(table, rows, column):
    """Text of a field of "Manual Format" for the rows (their index): the value of the column (one of FORMAT_COLUMNS,
    or a user_full_name) if it is the same in all of them, else AS_IN_FILES."""
    values = table.loc[rows, column].unique()
    if len(values) > 1:
        return AS_IN_FILES
    if column == "user_color":
        return values[0] or AUTO_COLOR
    if column in ("user_line_style", "user_marker", f"user_full_name{CURVE}", f"user_full_name{COLUMN}"):
        return values[0]
    return f"{values[0]:g}" if column in ("user_line_size", "user_bar_size") else values[0].capitalize()


def format_rows(table, suffix):
    """The rows of "Manual Format" by curve, for the curves (suffix CURVE) or the columns (COLUMN) of the table of the
    folder (see shown_rows): ("<name> (<unit>)", index of its rows) of each curve, in the order of the table. The same
    curve in all the files is one row (see column_key); the name and the unit are the ones the user gave."""
    shown = shown_rows(table, suffix)
    return [(f"{curve[f'user_full_name{suffix}'].iloc[0]} ({curve['user_unit'].iloc[0]})", list(curve.index))
            for _, curve in shown.groupby([column_key(shown, suffix), shown["unit"]], sort=False)]


def format_file_rows(table, suffix):
    """The rows of "Manual Format" by file: (file, rows of its curves as format_rows gives them), in the order of the
    table."""
    return [(file, format_rows(rows, suffix)) for file, rows in table.groupby("file", sort=False)]


def file_column(table, file, column_id):
    """Which row of the table (True or False, one for each) is the column column_id of the file."""
    return (table["file"] == file) & (table["column_id"] == column_id)


def curve_rows(table, rows, suffix=CURVE):
    """Which rows of the table of the curves (True or False, one for each) are the curve of the rows (True or False,
    one for each, e.g. its row in one file) in all its files: the ones with its full name and unit (as the files
    have them), by the rule of the curves (suffix CURVE) or of the columns (COLUMN) (see column_key)."""
    full_names = column_key(table, suffix)
    curve = set(zip(full_names.loc[rows], table.loc[rows, "unit"]))
    return [pair in curve for pair in zip(full_names, table["unit"])]


def named_rows(table, curve, suffix):
    """Which rows of the table of the folder (True or False, one for each) are the curve, (full name, unit) as the files
    have them, by the rule of the curves (suffix CURVE) or of the columns (COLUMN) (see column_key), in all its
    files."""
    full_name, unit = curve
    return (column_key(table, suffix) == full_name) & (table["unit"] == unit)


def set_curve_axis(table, curve, number, in_axis, suffix):
    """Put the curve, (full name, unit) as the files have them, in the custom y axis number (1, 2 or 3) in all its
    files of the table of the folder, by the rule of the curves (suffix CURVE) or of the columns (COLUMN) (see
    named_rows; user_y1...), or take
    it out."""
    table.loc[named_rows(table, curve, suffix), f"user_y{number}"] = in_axis


def set_x_column(table, rows, number):
    """Make the rows of the table of the folder (True or False, one for each) the x axis number (1, 2 or 3) of the
    free x axis in their files (user_x1...): the other columns of those files are no longer that x axis, as a file
    has at most one; the other files do not change."""
    column = f"user_x{number}"
    table.loc[table["file"].isin(table.loc[rows, "file"]), column] = False
    table.loc[rows, column] = True


def mark_x_column(table, rows, number, on):
    """A click on the x axis number (1, 2 or 3) of the rows of the table in "Manual Edit": on, the rows are
    that x axis in their files (see set_x_column); off, only the rows stop being it."""
    if on:
        set_x_column(table, rows, number)
    else:
        table.loc[rows, f"user_x{number}"] = False


def fill_x_units(table, x_unit, correct_all, start_again=True):
    """Write in the table of the curves of the folder (see scan_folder) the user_x_unit: the right unit of the x axis
    of each curve, which the conversion starts from.

    x_unit is as x_unit_settings gives it. correct_all: the "Correct All X Units To" button is marked, with the
    conversion on or off; every curve then takes x_unit (the typed unit), whatever the unit of its file. Without it,
    with start_again every curve has the unit of its file (x_unit of the table), so what was written before does not
    count; without start_again (after "Manual Edit" was opened) every curve keeps its unit.
    """
    if correct_all:
        table["user_x_unit"] = x_unit
    elif start_again:
        table["user_x_unit"] = table["x_unit"]


def write_names(table, names, suffix):
    """Write the names (one for each row) in the user_full_name_curve (suffix CURVE) or the user_full_name_column
    (COLUMN) of the table, except in the rows whose name was typed in "Manual Format" (user_named)."""
    column = f"user_full_name{suffix}"
    table[column] = table[column].where(table[f"user_named{suffix}"].astype(bool), names)


def fill_full_names(table):
    """Write in the table of the curves of the folder (see scan_folder) the user_full_name_curve, from the units
    already written in it: the full name for a curve whose x unit is corrected (its user_x_unit is not the unit of the
    file, and the file has one), so the name keeps the word of the unit of the file; else the name."""
    corrected = (table["x_unit"] != NO_UNIT) & (table["user_x_unit"] != table["x_unit"])
    write_names(table, table[f"full_name{CURVE}"].where(corrected, table[f"name{CURVE}"]), CURVE)


def fill_column_full_names(table):
    """Write in the table of the folder (see scan_folder) the user_full_name_column that the free x axis uses, from the
    units already written in it: the header as it is (full_name) for a column whose unit was changed (its user_unit is
    not the unit of the file, and the file has one), so the name keeps the word of the unit of the file; else the
    name_column."""
    changed = (table["unit"] != NO_UNIT) & (table["user_unit"] != table["unit"])
    write_names(table, table[table_full_name(COLUMN)].where(changed, table[f"name{COLUMN}"]), COLUMN)


def suggest_table_names(table, suffix):
    """"Suggest Names": give every curve (suffix CURVE) the name of fill_full_names, from the x units of the table, or
    every column (COLUMN) the name of fill_column_full_names, from its units. The names typed in "Manual Format" change
    too."""
    table[f"user_named{suffix}"] = False
    if suffix == COLUMN:
        fill_column_full_names(table)
    else:
        fill_full_names(table)


def copy_full_names(table):
    """Give every curve of the table of the curves of the folder its full name, in user_full_name_curve: done at the
    first click on "Manual Edit" after the folder is read, so the window shows and edits the full names."""
    write_names(table, table[f"full_name{CURVE}"], CURVE)


def with_kind_texts(table):
    """The table with each user_kind as its text in EDIT_KINDS, as "Manual Edit" shows it: a curve with no
    kind or "UV_extra" has an empty text."""
    kind_texts = {kind: text for text, kind in EDIT_KINDS.items() if kind}
    return table.assign(user_kind=table["user_kind"].map(kind_texts).fillna(""))


def edit_columns(suffix):
    """The columns of the table that "Manual Edit" edits, with their titles: EDIT_COLUMNS for the curves
    (suffix CURVE), FREE_EDIT_COLUMNS for the columns of the free x axis (COLUMN)."""
    return EDIT_COLUMNS if suffix == CURVE else FREE_EDIT_COLUMNS


def shown_rows(table, suffix):
    """The rows of the table that "Manual Edit" shows: the curves (suffix CURVE, see curves_of), with the
    kind as with_kind_texts gives it, or every column (COLUMN)."""
    return with_kind_texts(curves_of(table)) if suffix == CURVE else table


def file_rows(table, suffix=CURVE):
    """The rows of "Manual Edit" by file for the curves (suffix CURVE) or the columns (COLUMN) of the table of
    the folder (see scan_folder and shown_rows): each file, in the order of the table, as (file, [(index of the row of
    a curve of the file, {column of edit_columns: text of its cell})]). Each cell has the value of its file."""
    shown = shown_rows(table, suffix)
    return [(file, [(index, {column: shown.at[index, column] for column in edit_columns(suffix)})
                    for index in curves.index])
            for file, curves in shown.groupby("file", sort=False)]


def edit_rows(table, suffix=CURVE):
    """The rows of "Manual Edit" for the curves (suffix CURVE) or the columns (COLUMN) of the table of the
    folder (see scan_folder and shown_rows): one for each curve (its full name and unit, as the files have them, see
    table_full_name), in the order of the table, as ((file, column_id) of its first row, {column of edit_columns: text
    of its cell}).

    A cell has the value of the column if it is the same in every file of the curve, else AS_IN_FILES. The name is
    the user_full_name_curve (or user_full_name_column).
    """
    shown = shown_rows(table, suffix)
    rows = []
    for _, curve in shown.groupby([column_key(shown, suffix), shown["unit"]], sort=False):
        rows.append(((curve["file"].iloc[0], curve["column_id"].iloc[0]),
                     {column: curve[column].iloc[0] if curve[column].nunique() == 1 else AS_IN_FILES
                      for column in edit_columns(suffix)}))
    return rows


def apply_edits(table, initial, edited, use_file_units, suffix=CURVE):
    """Write in the table of the curves of the folder what "Manual Edit" got at OK, in every file of each
    curve (suffix CURVE) or column (COLUMN). initial and edited are (file, column_id) -> {column of edit_columns: text},
    as edit_rows gives them and as they are at OK.

    A cell is written only if changed, and not left as AS_IN_FILES. A kind that is not UV erases the wavelength;
    without use_file_units ("Use File Units" unmarked) the unit follows the kind (see fill_typed_units), unless a
    unit was typed too.
    """
    for curve, cells in edited.items():
        write_cells(table, curve_rows(table, file_column(table, *curve), suffix), initial[curve], cells,
                    use_file_units)


def apply_file_edits(table, initial, edited, use_file_units):
    """Write in the table of the curves of the folder what "Manual Edit" by file got, each row only in its
    file. initial and edited are index of the row -> {column of EDIT_COLUMNS: text}, as file_rows gives them and as
    they are at the end; the cells are written as in apply_edits."""
    for index, cells in edited.items():
        write_cells(table, table.index == index, initial[index], cells, use_file_units)


def write_cells(table, rows, initial, cells, use_file_units):
    """Write the cells of one row of "Manual Edit" (column of EDIT_COLUMNS -> text, initial as the window
    showed them) in the rows of the table, as apply_edits says."""
    changed = {column: text.strip() for column, text in cells.items()
               if text != initial[column] and text != AS_IN_FILES}
    if "user_kind" in changed:
        kind = EDIT_KINDS[changed["user_kind"]]
        # Only a curve that becomes a fraction, or stops being one, changes how it is drawn.
        other_drawing = (table["user_kind"] == "Fraction") != (kind == "Fraction")
        switched = [in_curve and other for in_curve, other in zip(rows, other_drawing)]
        table.loc[switched, ["user_data_type", "user_draw_as"]] = drawing_of_kind(kind)
        table.loc[switched, "user_formatted"] = False
        table.loc[rows, "user_kind"] = kind
        if kind != "UV":
            table.loc[rows, "user_wavelength"] = ""
            changed.pop("user_wavelength", None)
        if not use_file_units:
            table.loc[rows, "user_unit"] = FIXED_UNITS[kind] if kind in FIXED_UNITS else table.loc[rows, "unit"]
    for column in (f"user_full_name{CURVE}", f"user_full_name{COLUMN}", "user_wavelength", "user_unit", "user_x_unit"):
        if column in changed:
            table.loc[rows, column] = changed[column]


def standard_rows(table, kind, wavelength=None):
    """Which rows of the table of the folder (True or False, one for each) are the curves of the kind (user_kind, e.g.
    "UV"), and of the wavelength if given (user_wavelength): what an option of the standard mode chooses."""
    rows = table["user_kind"] == kind
    return rows if wavelength is None else rows & (table["user_wavelength"] == wavelength)


def screen_choice_rows(table, wavelengths, all_wavelengths, plot_grad, plot_cond, plot_frac):
    """Which rows of the table of the folder (True or False, one for each) the options of the standard mode choose: the
    UV curves of the wavelengths (as plotted_wavelengths gives them), every UV curve with "Plot All Unique UV"
    (all_wavelengths), and the gradient (Conc), the conductivity (Cond) and the fractions with their options. The unit
    of the x axis is not looked at."""
    uv = standard_rows(table, "UV")
    chosen = uv & (all_wavelengths | table["user_wavelength"].isin(wavelengths))
    for kind, plotted in (("Conc", plot_grad), ("Cond", plot_cond), ("Fraction", plot_frac)):
        chosen |= standard_rows(table, kind) & plotted
    return chosen


def options_still_on(table, wavelengths, all_wavelengths, plot_grad, plot_cond, plot_frac):
    """The options of the standard mode after OK in "Manual Edit": an option whose curves are all off
    (user_enabled) is unmarked, so the main window does not show a choice that will not be plotted. Returns them as a
    dict: wavelengths (the ones that keep a UV curve on, in their order), all_wavelengths, plot_grad, plot_cond and
    plot_frac."""
    def any_on(kind, wavelength=None):
        return bool((standard_rows(table, kind, wavelength) & table["user_enabled"].astype(bool)).any())

    return {"wavelengths": [wavelength for wavelength in wavelengths if any_on("UV", wavelength)],
            "all_wavelengths": all_wavelengths and any_on("UV"), "plot_grad": plot_grad and any_on("Conc"),
            "plot_cond": plot_cond and any_on("Cond"), "plot_frac": plot_frac and any_on("Fraction")}


def uv_options(clicked, all_on, pick_on):
    """(Plot All Unique UV, Pick Found Ones) after a click on one of them ("all" or "pick"), given how they are after
    the click: marking one unmarks the other, so they are never both marked; both unmarked is fine (no UV)."""
    if clicked == "all" and all_on:
        return True, False
    if clicked == "pick" and pick_on:
        return False, True
    return all_on, pick_on


def plotted_wavelengths(pick_on, chosen):
    """Wavelengths for the plot: the ones marked in the list while "Pick Found Ones" is marked, else none."""
    return tuple(chosen) if pick_on else ()


def nothing_to_plot(table):
    """True when the table of the folder has curves but none that the standard mode plots: on (user_enabled) and of a
    kind that it draws. A plot with no absorbance is fine (e.g. only the fractions)."""
    curves = curves_of(table)
    plotted = curves["user_enabled"].astype(bool) & curves["user_kind"].isin(["UV", "Conc", "Cond", "Fraction"])
    return not curves.empty and not plotted.any()


def folders_missing(source_chosen, destination_chosen):
    """True unless both the Source and the Destination folder were chosen with their buttons."""
    return not (source_chosen and destination_chosen)


def number_problem(fields):
    """Reason why the plot cannot go on because of a typed number, or None if all are numbers.

    fields are (name, text) of the number fields, in the order of the window; only the first wrong one is told.
    """
    for name, text in fields:
        try:
            number = float(text)
        except ValueError:
            return f"{name} must be a number"
        if not math.isfinite(number):
            return f"{name} must be a number"
    return None


def limits_order_problem(axes):
    """Reason why the typed limits of an axis are not accepted, or None: the minimum must be less than the maximum.

    axes are (name, min auto, min text, max auto, max text), in the order of the window; the texts are numbers
    (auto is True when the limit is automatic). Only an axis with both limits typed is checked: an automatic one is only known when each
    file is plotted. Only the first wrong one is told. The message has no "must be", so the balloon shows it whole
    (see without_field_name): it is about the two fields, and it shows under either of them.
    """
    for name, min_auto, min_text, max_auto, max_text in axes:
        if not min_auto and not max_auto and float(min_text) >= float(max_text):
            return f"{name} min has to be less than {name} max"
    return None


def output_problem(pdf, png):
    """Reason why the output formats marked in the window are not accepted, or None: with none, nothing is saved."""
    if not (pdf or png):
        return "Choose at least one output"
    return None


def figure_size_problem(dpi_text, width_text, height_text):
    """Reason why the figure size (DPI, Width and Height typed in the window) is not accepted, or None.

    Each field must be a number greater than 0, and the image that the three make, in pixels, must be
    between MIN_FIGURE_PIXELS and MAX_FIGURE_PIXELS.
    """
    fields = [("DPI", dpi_text), ("Width (cm)", width_text), ("Height (cm)", height_text)]
    problem = number_problem(fields)
    if problem:
        return problem
    for name, text in fields:
        if float(text) <= 0:
            return f"{name} must be greater than 0"
    dpi, width, height = (float(text) for _, text in fields)
    pixels = (width * CM_TO_INCH * dpi) * (height * CM_TO_INCH * dpi)
    if not MIN_FIGURE_PIXELS <= pixels <= MAX_FIGURE_PIXELS:
        return "Figure size out of range: check Width, Height or DPI"
    return None


def section_text(title, items):
    """The title and one line per (file name, message) in items."""
    return "\n".join([title] + [f"  {name}: {message}" for name, message in items])


def report_text(failures, warnings):
    """Text of the window shown after plotting: files not plotted, then warnings, one line each.

    failures and warnings are lists of (file name, message). Empty parts are left out.
    """
    parts = [section_text(title, items)
             for title, items in (("Not plotted", failures), ("Warnings", warnings)) if items]
    return "\n\n".join(parts)


def folder_message(unreadable, file_count):
    """Text of the window shown when the Source folder is chosen.

    The files that could not be read; or, if there are none, that the folder has no .txt/.asc
    files; or how many files were read (the number helps to notice a wrong folder).
    """
    if unreadable:
        return section_text("Not read", unreadable)
    if file_count == 0:
        return "Empty folder: no .txt or .asc files found"
    if file_count == 1:
        return "1 file was read successfully"
    return f"{file_count} files were read successfully"


def show_report(text, title="Plot report"):
    """Window with a scroll bar showing the report; it stays open until closed."""
    window = Toplevel()
    window.title(title)
    box = scrolledtext.ScrolledText(window, width=70, height=20)
    box.insert(END, text)
    box.config(state=DISABLED)  # read-only
    box.pack(fill=BOTH, expand=True, padx=5, pady=5)
    Button(window, text="OK", command=window.destroy).pack(pady=5)


# The percentage fields of the bars, in the order of the window: the bars of the selected fractions, the bars of
# TEXT VALUES, then the names of the fractions. Each one is (name, minimum, maximum, minimum_allowed): bars_problem
# adds the typed text to each one and gives them to range_problem.
BAR_PERCENT_FIELDS = (
    ("Selected Frac Bar Size", 0, MAX_BAR_PERCENT, False),
    ("Selected Frac Mark Height", 0, MAX_BAR_PERCENT, False),
    ("Selected Frac Mark Opacity", 0, 100, True),
    ("Bar Width", 0, MAX_BAR_PERCENT, False),
    ("Mark Height", 0, MAX_BAR_PERCENT, False),
    ("Mark Opacity", 0, 100, True),
    ("Name Label Size (% X Interval)", 0, MAX_BAR_PERCENT, False),
    ("Name Label Distance (% Mark Height)", -MAX_BAR_PERCENT, MAX_BAR_PERCENT, True),
    ("Name Label Height Oscillate", -MAX_BAR_PERCENT, MAX_BAR_PERCENT, True),
    ("Name Label Position", -MAX_BAR_PERCENT, MAX_BAR_PERCENT, True))


def bars_problem(texts):
    """Reason why the percentages of the bars typed in the window are not accepted, or None.

    texts are the texts of the fields of BAR_PERCENT_FIELDS, in the same order. The first wrong one is told.
    """
    return range_problem([(name, text, minimum, maximum, minimum_allowed)
                          for (name, minimum, maximum, minimum_allowed), text in zip(BAR_PERCENT_FIELDS, texts)])


class RangeField(NamedTuple):
    """A number field of the window and the range it accepts: from minimum to maximum, or only above minimum
    when minimum_allowed is False; only whole numbers when whole is True."""
    name: str
    text: str
    minimum: float
    maximum: float
    minimum_allowed: bool = True
    whole: bool = False


def range_problem(fields):
    """Reason why a number typed in the window is not accepted, or None.

    fields are RangeField (or tuples with the same items) in the order of the window. Only the first wrong one
    is told.
    """
    for field in fields:
        name, text, minimum, maximum, minimum_allowed, whole = RangeField(*field)
        problem = number_problem([(name, text)])
        if problem:
            return problem
        value = float(text)
        inside = (minimum <= value if minimum_allowed else minimum < value) and value <= maximum
        if not inside or (whole and value != int(value)):
            if not minimum_allowed:
                return f"{name} must be above {minimum} and up to {maximum}"
            return f"{name} must be {'an integer ' if whole else ''}between {minimum} and {maximum}"
    return None


def without_field_name(message):
    """The message of a problem without the name of the field, e.g. "DPI must be a number" -> "must be a number":
    the error balloon is under the field. A message with no "must be", e.g. "Fractions list is empty", stays."""
    _, must_be, rest = message.partition(" must be ")
    return f"must be {rest}" if must_be else message


def y_axes_distance_problem(text):
    """Reason why the distance of the third y axis (typed in the window, in points) is not accepted, or None.

    It must be a number from 0 to MAX_Y_AXES_DISTANCE: a negative one would put the axis over the second one."""
    return range_problem([("Second-Third Y Axes Distance", text, 0, MAX_Y_AXES_DISTANCE)])


def selected_fractions_problem(text):
    """Reason why the fractions typed after "Selected:" are not accepted, or None: the list must have a name."""
    if not parse_selected_fractions(text):
        return "Fractions list is empty"
    return None


def legend_columns_problem(text):
    """Reason why the number of columns of the legend (typed in the window) is not accepted, or None.
    It must be a whole number from 1 to MAX_LEGEND_COLUMNS: with more columns the legend does not fit in the plot."""
    return range_problem([("Legend Columns", text, 1, MAX_LEGEND_COLUMNS, True, True)])


def line_size_problem(text):
    """Reason why the thickness of the lines of the curves (typed in the window, in points) is not accepted,
    or None. It must be a number above 0 and at most MAX_LINE_SIZE; it may have decimals, e.g. 0.5."""
    return range_problem([("Size", text, 0, MAX_LINE_SIZE, False)])


def title_distance_problem(text):
    """Reason why the distance between the title and the graphic (typed in the window, in points) is not
    accepted, or None. It must be a number from -MAX_TITLE_DISTANCE to MAX_TITLE_DISTANCE; a negative one puts
    the title over the graphic."""
    return range_problem([("Distance Title-Graphic", text, -MAX_TITLE_DISTANCE, MAX_TITLE_DISTANCE)])


def font_sizes_problem(fields):
    """Reason why a font size typed in the window is not accepted, or None.

    fields are (name, text, whole) in the order of the window: whole is True when the size must be a whole
    number. Each size must be a number from MIN_FONT_SIZE to MAX_FONT_SIZE; only the first wrong one is told.
    """
    return range_problem([(name, text, MIN_FONT_SIZE, MAX_FONT_SIZE, True, whole) for name, text, whole in fields])


class ErrorBalloon:
    """Small balloon with an error text, under a widget. It closes with a click anywhere in the window, or after a while."""
    CLOSE_AFTER_MS = 5000
    # The click that opens the balloon (e.g. on another field) must not close it right away.
    IGNORE_CLICKS_MS = 300

    def __init__(self, window):
        self.window = None
        self.accepts_click = False
        window.bind_all('<Button-1>', self.close_on_click, add='+')

    def show(self, widget, text):
        self.close()
        self.accepts_click = False
        self.window = Toplevel(widget)
        self.window.overrideredirect(True)  # no title bar or border: only the text
        self.window.geometry(f"+{widget.winfo_rootx()}+{widget.winfo_rooty() + widget.winfo_height() + 2}")
        Label(self.window, text=text, bg='lightyellow', fg='red', relief=SOLID, borderwidth=1,
              padx=4, pady=2).pack()
        self.window.after(self.CLOSE_AFTER_MS, self.close)
        self.window.after(self.IGNORE_CLICKS_MS, self.accept_click)

    def accept_click(self):
        self.accepts_click = True

    def close_on_click(self, event):
        if self.accepts_click:
            self.close()

    def close(self):
        if self.window is not None:
            self.window.destroy()
            self.window = None


def select_directory(path_var):
    """Ask for a folder and put it in path_var. True if one was chosen, False if the dialog was canceled."""
    directory = filedialog.askdirectory()
    if directory:
        path_var.set(directory)
    return bool(directory)

def set_enabled(enabled, widgets):
    """Turn the widgets on (True) or off (False)."""
    for widget in widgets:
        widget.config(state=NORMAL if enabled else DISABLED)

def create_interface():
    main_window = Tk()
    main_window.title('Chromatography Plot Generator')

    # Outer frame that holds the canvas and the scroll bars.
    main_frame = Frame(main_window)
    main_frame.grid(row=0, column=0, sticky="nsew")

    # The canvas is what scrolls: the content frame (below) goes inside it.
    canvas = Canvas(main_frame)
    canvas.grid(row=0, column=0, sticky="nsew")

    scrollbar_y = Scrollbar(main_frame, orient="vertical", command=canvas.yview)
    scrollbar_y.grid(row=0, column=1, sticky="ns")
    canvas.configure(yscrollcommand=scrollbar_y.set)

    scrollbar_x = Scrollbar(main_frame, orient="horizontal", command=canvas.xview)
    scrollbar_x.grid(row=1, column=0, sticky="ew")
    canvas.configure(xscrollcommand=scrollbar_x.set)

    # Frame with all the fields and buttons; it is placed inside the canvas.
    content_frame = Frame(canvas)
    canvas.create_window((0, 0), window=content_frame, anchor="nw")
    # The canvas scrolls over the whole content, and follows it when it changes size (e.g. in the other plot mode).
    content_frame.bind("<Configure>", lambda event: canvas.config(scrollregion=canvas.bbox("all")))

    def scroll_with_mouse_wheel(event):
        # Only in the main window (the report window has its own scroll). On Windows, event.delta is 120 for each
        # step of the wheel, positive when it turns up.
        # Over the open list of a font box, tkinter gives the widget as a text: that list is not the main window.
        if isinstance(event.widget, str):
            return
        if event.widget.winfo_toplevel() is main_window:
            canvas.yview_scroll(-(event.delta // 120), "units")

    main_window.bind_all("<MouseWheel>", scroll_with_mouse_wheel)

    content_frame.columnconfigure(0, weight=2)
    content_frame.columnconfigure((0,1,2,3,4,5,6,7,8,9,10,11,12,13,14,15,16,17,18,19,20), weight=1)
    for column, width in CONTENT_COLUMN_WIDTHS.items():
        content_frame.columnconfigure(column, minsize=width)

    row_interface = 1
    # Instruction shown at the top of the window.

    Label(content_frame, text = "Only choose your directories and press PLOT if you don't know what to do.", 
          font= ('Helvetica 10 bold')).grid(column=0, row=row_interface,padx = 2, pady=5, sticky='we',  columnspan=20)
    
    row_interface +=1

    # Source row: the folder with the files to plot. The Destination folder is in the next row.
    Label(content_frame, text = 'DIRECTORY:').grid(column=0, row=row_interface,padx = 2, pady=1, sticky='e')
    source_dir_var = StringVar(value='C:/')
    # True once a folder was chosen with the button: the "C:/" at the start is only a hint.
    source_chosen = BooleanVar(value=False)

    def choose_source_directory():
        # Only a chosen folder updates the fields; canceling the dialog keeps everything as it was.
        if select_directory(source_dir_var):
            source_chosen.set(True)
            update_wavelength_list()

    # Button to choose the folder
    Button(content_frame, text="Source:", command=choose_source_directory).grid(column=1, row=row_interface,padx = 2, pady=5, sticky='e')
    # Read-only field with the path: it changes only through the Source button, which also fills the boxes.
    Entry(content_frame, textvariable=source_dir_var, width=FOLDER_FIELD_WIDTH, state='readonly').grid(column=2, row=row_interface,padx = 4, pady=5, sticky='w', columnspan=7)

    row_interface += 1

    destination_dir_var = StringVar(value='C:/')
    destination_chosen = BooleanVar(value=False)

    def choose_destination_directory():
        if select_directory(destination_dir_var):
            destination_chosen.set(True)

    # Button to choose the folder
    Button(content_frame, text="Destination:", command=choose_destination_directory).grid(column=1, row=row_interface,padx = 2, pady=5, sticky='e')

    # Destination field and output options in one frame, so the options stay right after the field.
    destination_row = Frame(content_frame)
    destination_row.grid(column=2, row=row_interface, padx=4, pady=5, sticky='w', columnspan=20)

    # Read-only field with the path: it changes only through the Destination button.
    Entry(destination_row, textvariable=destination_dir_var, width=FOLDER_FIELD_WIDTH, state='readonly').pack(side=LEFT)

    Label(destination_row, text = 'Output format:').pack(side=LEFT, padx=(25, 2))

    def keep_one_output(variable, button):
        """Called by the PDF and PNG boxes: the last one marked cannot be unmarked, and the balloon tells why."""
        problem = output_problem(plot_pdf.get(), plot_png.get())
        if problem:
            variable.set(True)
            error_balloon.show(button, problem)

    plot_pdf = BooleanVar(value=True)
    pdf_button = Checkbutton(destination_row, text="PDF", variable=plot_pdf,
                             command=lambda: keep_one_output(plot_pdf, pdf_button))
    pdf_button.pack(side=LEFT)

    plot_png = BooleanVar(value=True)
    png_button = Checkbutton(destination_row, text="PNG", variable=plot_png,
                             command=lambda: keep_one_output(plot_png, png_button))
    png_button.pack(side=LEFT)

    Label(destination_row, text="DPI:").pack(side=LEFT, padx=(5, 2))
    plot_resolution = DoubleVar(value=DEFAULT_DPI)
    dpi_field = Entry(destination_row, textvariable=plot_resolution, width=5)
    dpi_field.pack(side=LEFT, padx=(2, 5))

    # Empty row that separates the rows above from the next block.
    Label(content_frame, text = '').grid(column=0, row=row_interface,padx = 2, pady=2, sticky='e')
    row_interface +=1

    # PLOT OPTIONS block in its own frame, with fixed column widths (PLOT_OPTIONS_COLUMN_WIDTHS),
    # so its spacing does not depend on the other rows.
    # Its title is the button that opens and closes it (make_collapsible, after the last widget); it starts open.
    plot_first_row = row_interface
    plot_title = Button(content_frame, relief=FLAT, anchor='w')
    plot_title.grid(column=0, row=row_interface, padx=2, pady=1, sticky='nw')
    plot_options = Frame(content_frame)
    # The row between first_rows and plot_options has the button "Manual Edit".
    plot_options.grid(column=1, row=row_interface+2, pady=1, sticky='nw', columnspan=20)
    for column, width in PLOT_OPTIONS_COLUMN_WIDTHS.items():
        plot_options.columnconfigure(column, minsize=width)

    # The first three rows of the block (figure size, wavelengths and curves) are in their own frame,
    # so their spacing does not depend on the columns of the rows below.
    first_rows = Frame(content_frame)
    first_rows.grid(column=1, row=row_interface, padx=(41, 0), pady=1, sticky='nw', columnspan=20)

    # Plot mode, in the first row: the standard chromatography plot, or the y axes chosen by the user. In
    # the custom mode the options that only the standard plot uses disappear (apply_plot_mode, below).
    mode_row = Frame(first_rows)
    # A fixed distance from the left (about the middle of the rows below), so the buttons do not move when
    # the rows of the standard plot disappear; and a blank line after them.
    mode_row.pack(anchor='w', padx=(220, 0), pady=(0, 4))
    plot_mode = StringVar(value='standard')
    # Without the circle (indicatoron), they look like buttons: the one of the chosen mode stays pressed, with the
    # color of the window (selectcolor; it would be white) and its text in bold (see apply_plot_mode).
    bold_font = ('Segoe UI', 9, 'bold')
    standard_button = Radiobutton(mode_row, text="STANDARD", variable=plot_mode, value='standard', indicatoron=False,
                                  width=12, selectcolor=mode_row.cget('background'), font=bold_font,
                                  command=lambda: apply_plot_mode())
    standard_button.pack(side=LEFT)
    custom_button = Radiobutton(mode_row, text="CUSTOM XY", variable=plot_mode, value='custom', indicatoron=False,
                                width=12, selectcolor=mode_row.cget('background'), command=lambda: apply_plot_mode())
    custom_button.pack(side=LEFT, padx=(10, 0))

    # Figure size.
    size_row = Frame(first_rows)
    size_row.pack(anchor='w')
    Label(size_row, text="Width (cm):").pack(side=LEFT, padx=(5, 2))
    width_default = StringVar(value=DEFAULT_WIDTH_CM)
    fig_width_cm_field = Entry(size_row, textvariable=width_default, width=5)
    fig_width_cm_field.pack(side=LEFT, padx=(2, 5))
    Label(size_row, text="Height (cm):").pack(side=LEFT, padx=(5, 2))
    height_default = StringVar(value=DEFAULT_HEIGHT_CM)
    fig_height_cm_field = Entry(size_row, textvariable=height_default, width=5)
    fig_height_cm_field.pack(side=LEFT, padx=(2, 5))
    # Language of the texts of the plot, in the same row.
    Label(size_row, text="Language:").pack(side=LEFT, padx=(45, 2))
    lang = StringVar(value='en')
    Radiobutton(size_row, text="English", variable=lang, value='en').pack(side=LEFT)
    Radiobutton(size_row, text="Português", variable=lang, value='pt').pack(side=LEFT, padx=(10, 0))
    # Small balloon, under the field, with the problem of the figure size (DPI, Width, Height). It opens when one of
    # the three fields loses the focus (and that field goes back to its default), and closes with a click
    # anywhere in the window, or after 5 seconds.
    error_balloon = ErrorBalloon(main_window)

    def balloon_on_focus_out(defaults, problem_of):
        """When a field of defaults loses the focus, show problem_of() (None if all is fine) in the balloon and
        send that field back to its default value. defaults is {field: (variable, default value)}."""
        def show_problem(event):
            error_balloon.close()
            problem = problem_of()
            if not problem:
                return
            variable, default = defaults[event.widget]
            variable.set(default)
            error_balloon.show(event.widget, without_field_name(problem))

        for field in defaults:
            field.bind('<FocusOut>', show_problem)

    def balloon_for_limits(name, min_limit, max_limit):
        """balloon_on_focus_out for the minimum and maximum fields of an axis (name, e.g. "X"): each one has to be a
        number, and the minimum less than the maximum when both are typed. Each limit is (field, variable,
        default value, variable of Automatic/Custom)."""
        min_field, min_variable, min_default, min_auto = min_limit
        max_field, max_variable, max_default, max_auto = max_limit

        def problem():
            return (number_problem([(f"{name} min", min_field.get()), (f"{name} max", max_field.get())])
                    or limits_order_problem([(name, min_auto.get(), min_field.get(), max_auto.get(),
                                              max_field.get())]))

        balloon_on_focus_out({min_field: (min_variable, min_default), max_field: (max_variable, max_default)}, problem)

    def balloon_for_font_size(field, variable, default, name, whole):
        """balloon_on_focus_out for the field of a font size; whole is True when it must be a whole number."""
        balloon_on_focus_out({field: (variable, default)}, lambda: font_sizes_problem([(name, field.get(), whole)]))

    balloon_on_focus_out({dpi_field: (plot_resolution, DEFAULT_DPI),
                          fig_width_cm_field: (width_default, DEFAULT_WIDTH_CM),
                          fig_height_cm_field: (height_default, DEFAULT_HEIGHT_CM)},
                         lambda: figure_size_problem(dpi_field.get(), fig_width_cm_field.get(),
                                                     fig_height_cm_field.get()))

    row_interface +=1
    row_interface +=1
    row_interface +=1
    plot_last_row = row_interface - 1

    # row with the wavelengths
    wavelength_row = Frame(first_rows)
    wavelength_row.pack(anchor='w')
    Label(wavelength_row, text="Wavelength (nm):").pack(side=LEFT, padx=(5, 2))
    # "Plot All Unique UV" plots one UV curve of each file for each wavelength, and the UV curves with no wavelength,
    # and unmarks "Pick Found Ones" (see uv_options). It starts marked.
    all_wavelengths = BooleanVar(value=PlotConfig().all_wavelengths)
    Checkbutton(wavelength_row, text="Plot All Unique UV", variable=all_wavelengths,
                command=lambda: toggle_uv_options("all")).pack(side=LEFT)
    # "Pick Found Ones": while marked, the button that opens the list of the wavelengths of the Source folder, each
    # one with a box to mark, is on, and "Plot All Unique UV" is unmarked; the list is filled when the folder is
    # chosen. It starts unmarked when "Plot All Unique UV" starts marked.
    pick_wavelengths = BooleanVar(value=not all_wavelengths.get())
    Checkbutton(wavelength_row, text="Pick Found Ones", variable=pick_wavelengths,
                command=lambda: toggle_uv_options("pick")).pack(side=LEFT, padx=(15, 2))
    chosen_wavelengths = []  # the marked wavelengths, in the order of the clicks
    wavelength_marks = {}  # the variable of the box of each wavelength in the list
    # Greyed out while "Pick Found Ones" is unmarked.
    wavelength_button = Menubutton(wavelength_row, text=choice_button_text(chosen_wavelengths), relief=RAISED,
                                   state=NORMAL if pick_wavelengths.get() else DISABLED)
    wavelength_menu = Menu(wavelength_button, tearoff=0)
    wavelength_button.config(menu=wavelength_menu)
    wavelength_button.pack(side=LEFT, padx=(2, 5))
    # Names of the curves from the table (user_full_name_curve), with no translation; only the names, the units come
    # from "Use File Units". It is in this row, which is only in the standard mode: the custom mode already uses them.
    raw_col_names = BooleanVar(value=False)
    Checkbutton(wavelength_row, text="Use Column Labels", variable=raw_col_names).pack(side=LEFT, padx=(60, 0))
    # The units of the curves with a kind: the ones of the files, or the fixed ones (FIXED_UNITS). It writes in the
    # table of the folder when it is changed (write_typed_units), and again when a folder is chosen.
    use_file_units = BooleanVar(value=False)
    Checkbutton(wavelength_row, text="Use File Units", variable=use_file_units,
                command=lambda: write_typed_units(start_again=True)).pack(side=LEFT, padx=(20, 0))

    def clear_choices(chosen, marks, button):
        # Called by "—" in a list (the wavelengths, the curves of a y axis): unmarks everything.
        chosen.clear()
        for mark in marks.values():
            mark.set(False)
        button.config(text=choice_button_text(chosen))

    def sync_enabled(rows=None):
        """The options of the standard mode turn on (user_enabled) the curves they choose and off the others (see
        screen_choice_rows), in all their files: only in the rows given (the ones of the option clicked), else in
        every row (a new folder). Manual Edit can then turn each one on or off. The two modes have the same
        curves on, as they have the same names and units: changing the mode does not change them."""
        table = folder['table']
        chosen = screen_choice_rows(table, plotted_wavelengths(pick_wavelengths.get(), chosen_wavelengths),
                                    all_wavelengths.get(), plot_grad.get(), plot_cond.get(), plot_frac.get())
        if rows is None:
            table["user_enabled"] = chosen
        else:
            table.loc[rows, "user_enabled"] = chosen[rows]

    def turn_on(rows):
        # A curve put in a custom axis is on, so it is plotted; taken out, it stays as it is (with no axis, the custom
        # mode does not plot it).
        folder['table'].loc[rows, "user_enabled"] = True

    def toggle_uv_options(clicked):
        # Called by "Plot All Unique UV" ("all") and "Pick Found Ones" ("pick"): never both marked. The UV curves
        # follow them (sync_enabled).
        all_on, pick_on = uv_options(clicked, all_wavelengths.get(), pick_wavelengths.get())
        all_wavelengths.set(all_on)
        pick_wavelengths.set(pick_on)
        wavelength_button.config(state=NORMAL if pick_on else DISABLED)
        sync_enabled(standard_rows(folder['table'], "UV"))

    def mark_wavelength(wavelength):
        # Called by a box of the list: marks or unmarks its wavelength and shows the result on the button. Its UV
        # curves follow it (sync_enabled).
        chosen_wavelengths[:] = toggle_choice(chosen_wavelengths, wavelength)
        wavelength_button.config(text=choice_button_text(chosen_wavelengths))
        sync_enabled(standard_rows(folder['table'], "UV", wavelength))

    def clear_wavelengths():
        # Called by "—" in the list of the wavelengths: unmarks them all, and their UV curves follow (sync_enabled).
        clear_choices(chosen_wavelengths, wavelength_marks, wavelength_button)
        sync_enabled(standard_rows(folder['table'], "UV"))

    def sync_kind(kind):
        # Called by "Plot Gradient", "Plot Conductivity" and "Plot Fractions": their curves follow them.
        sync_enabled(standard_rows(folder['table'], kind))

    def fill_wavelength_list(wavelengths, chosen):
        """Put the wavelengths of the folder in the list, with the chosen ones marked, after "—" (none)."""
        chosen_wavelengths[:] = chosen
        wavelength_menu.delete(0, END)
        wavelength_marks.clear()
        if wavelengths:
            wavelength_menu.add_command(label=NO_CHOICE, command=lambda: clear_wavelengths())
        for wavelength in wavelengths:
            wavelength_marks[wavelength] = BooleanVar(value=wavelength in chosen_wavelengths)
            wavelength_menu.add_checkbutton(label=wavelength, variable=wavelength_marks[wavelength],
                                            command=lambda wavelength=wavelength: mark_wavelength(wavelength))
        wavelength_button.config(text=choice_button_text(chosen_wavelengths))

    def update_wavelength_list():
        """Fill the wavelength list and the x unit fields from the files in the Source folder."""
        unreadable, file_count, _, table = scan_folder(source_dir_var.get())
        message = folder_message(unreadable, file_count)
        # A long list of files goes in a window with a scroll bar; the short messages go in a small pop-up.
        if unreadable:
            show_report(message, "Source folder report")
        elif file_count == 0:
            messagebox.showwarning("Source folder", message)
        else:
            messagebox.showinfo("Source folder", message)
        # The UV wavelengths of the curves fill the list; none found (e.g. empty folder): an empty list, and the
        # button shows "—". Only the default one is marked.
        wavelengths = table_wavelengths(curves_of(table))
        fill_wavelength_list(wavelengths, default_wavelengths(wavelengths))
        # The curves and the columns of the files fill the lists of the custom axes, in both modes. The table comes
        # before the x unit fields: "Correct All X" writes in it (write_x_units).
        folder['table'] = table
        # A new folder: the names follow "Correct All X" again.
        edit_state['edit_window_opened'] = False
        # The x units of the curves fill the Use Only X Data In box (or lock the fields if there is none).
        apply_x_unit_state(table_x_units(table))
        fill_axes_lists()
        # Only the curves that the options choose are on (sync_enabled).
        sync_enabled()
        write_line_sizes()

    # Row with the curves to plot.
    curves_row = Frame(first_rows)
    curves_row.pack(anchor='w')
    # Plot the gradient (Conc) curve.
    plot_grad = BooleanVar(value=True)
    Checkbutton(curves_row, text="Plot Gradient", variable=plot_grad,
                command=lambda: sync_kind("Conc")).pack(side=LEFT, padx=(0, 60))
    # Plot the conductivity curve.
    plot_cond = BooleanVar(value=True)
    Checkbutton(curves_row, text="Plot Conductivity", variable=plot_cond,
                command=lambda: sync_kind("Cond")).pack(side=LEFT, padx=(0, 60))
    # Plot the bars of the fractions.
    plot_frac = BooleanVar(value=True)
    Checkbutton(curves_row, text="Plot Fractions", variable=plot_frac,
                command=lambda: sync_kind("Fraction")).pack(side=LEFT, padx=(0, 60))
    # Plot the names of the fractions (a categorical custom axis always shows its names).
    plot_frac_names = BooleanVar(value=True)
    Checkbutton(curves_row, text="Plot Fraction Names", variable=plot_frac_names).pack(side=LEFT)
    # Button of the window to edit the curves by hand (the columns with the free x and y columns: see
    # open_edit_curves): alone in its row, in the center, as "Manual Format".
    Button(content_frame, text="Manual Edit", command=lambda: open_edit_curves()).grid(
        column=0, row=plot_first_row + 1, pady=(2, 0), columnspan=21)

    # Row with the choice of the fraction names to show, in one frame. The distance of the right axes,
    # which was at its left, is under the unit of the x axis.
    fraction_names_row = Frame(plot_options)
    fraction_names_row.grid(column=4, row=2, pady=1, sticky='w', columnspan=8)

    # Which fraction names to show: all of them, or only the ones typed in the field.
    Label(fraction_names_row, text="Show Fraction Names:").pack(side=LEFT, padx=(40, 2))
    fraction_names_aut = BooleanVar(value=True)
    # "All": show the names of every fraction.
    fraction_names_name_aut_button = Radiobutton(fraction_names_row, text="All", variable=fraction_names_aut, value=True, command=lambda: set_enabled(False, [fraction_names_field, only_selected_frac_bars_button, emphasize_selected_frac_bars_button]), state=NORMAL)
    fraction_names_name_aut_button.pack(side=LEFT)
    fraction_names_name_user_button = Radiobutton(fraction_names_row, text="Selected:", variable=fraction_names_aut, value=False, command=lambda: set_enabled(True, [fraction_names_field, only_selected_frac_bars_button, emphasize_selected_frac_bars_button]), state=NORMAL)
    fraction_names_name_user_button.pack(side=LEFT, padx=(10, 0))
    # Fractions typed by the user, separated by commas (on only with "Selected:").
    fraction_names_user = StringVar(value=DEFAULT_SELECTED_FRACTIONS)
    fraction_names_field = Entry(fraction_names_row, state=DISABLED, textvariable=fraction_names_user, width=SELECTED_FRACTIONS_FIELD_WIDTH)
    fraction_names_field.pack(side=LEFT, padx=(2, 5))
    balloon_on_focus_out({fraction_names_field: (fraction_names_user, DEFAULT_SELECTED_FRACTIONS)},
                         lambda: selected_fractions_problem(fraction_names_field.get()))

    # Row with the size, height and opacity of the bars of the selected fractions, right under the
    # choice of the fraction names; in one frame, so it does not depend on the columns of the block.
    selected_bars_row = Frame(plot_options)
    selected_bars_row.grid(column=1, row=3, columnspan=9, sticky='w', pady=1)
    Label(selected_bars_row, text="Selected Frac Bar Size (Frac Volume %):").pack(side=LEFT, padx=(5, 2))
    percBar_width_selec_frac = DoubleVar(value=DEFAULT_SELECTED_BAR_SIZE)
    percBar_width_selec_frac.trace_add('write', lambda *_: type_bar_size(fractions=True))
    selected_bar_size_field = Entry(selected_bars_row, textvariable=percBar_width_selec_frac, width=5)
    selected_bar_size_field.pack(side=LEFT, padx=(2, 5))
    Label(selected_bars_row, text="Selected Frac Mark Height (Y %):").pack(side=LEFT, padx=(25, 2))
    percBar_height_selec_frac = DoubleVar(value=DEFAULT_SELECTED_BAR_HEIGHT)
    selected_bar_height_field = Entry(selected_bars_row, textvariable=percBar_height_selec_frac, width=5)
    selected_bar_height_field.pack(side=LEFT, padx=(2, 5))
    Label(selected_bars_row, text="Selected Frac Mark Opacity (%):").pack(side=LEFT, padx=(25, 2))
    bar_select_inten = DoubleVar(value=DEFAULT_SELECTED_BAR_OPACITY)
    selected_bar_opacity_field = Entry(selected_bars_row, textvariable=bar_select_inten, width=5)
    selected_bar_opacity_field.pack(side=LEFT, padx=(2, 5))

    # Row with the options of the selected fractions.
    # Show only the bars of the selected fractions.
    only_selected_frac_bars = BooleanVar(value=True)
    only_selected_frac_bars_button = Checkbutton(plot_options, text="Show Only Selected Frac(s)", variable=only_selected_frac_bars, state = DISABLED)
    only_selected_frac_bars_button.grid(column=4, row=4, sticky="e", columnspan=3)

    # Highlight the bars of the selected fractions.
    emphasize_selected_frac_bars = BooleanVar(value=True)
    emphasize_selected_frac_bars_button = Checkbutton(plot_options, text="Emphasize Selected Frac(s)", variable=emphasize_selected_frac_bars, state = DISABLED)
    emphasize_selected_frac_bars_button.grid(column=6, row=4, sticky="e", columnspan=3)

    # Row with the unit of the x axis of the files, and its conversion. It is placed under the limits of
    # the axes (GRAPHIC AXES), below.
    x_unit_row = Frame(content_frame)
    Label(x_unit_row, text="Use Only X Data In:").pack(side=LEFT, padx=(5, 2))
    # The units of the files of the Source folder, filled when the folder is chosen.
    detected_x_units_box = ttk.Combobox(x_unit_row, values=[NO_X_UNIT], state='readonly', width=6)
    detected_x_units_box.set(NO_X_UNIT)
    detected_x_units_box.pack(side=LEFT, padx=(2, 15))
    # "Correct All X Units To": the user types the unit, and it replaces the one of the files.
    correct_all_x_units = BooleanVar(value=False)
    correct_all_x_units_button = Checkbutton(x_unit_row, text="Correct All X Units To", variable=correct_all_x_units,
                                             command=lambda: toggle_correct_all_x_units())
    correct_all_x_units_button.pack(side=LEFT)
    correct_all_x_units_text = StringVar(value=NO_X_UNIT)
    correct_all_x_units_field = Entry(x_unit_row, textvariable=correct_all_x_units_text, width=8, state=DISABLED)
    correct_all_x_units_field.pack(side=LEFT, padx=(2, 5))

    # Conversion, in the same row: the files are in the unit above and go to "Convert To".
    conversion_row = x_unit_row
    conversion_on = BooleanVar(value=False)
    Checkbutton(conversion_row, text="Convert X Unit To", variable=conversion_on,
                command=lambda: toggle_conversion()).pack(side=LEFT, padx=(100, 0))
    convert_to_text = StringVar(value='min')
    convert_to_field = Entry(conversion_row, textvariable=convert_to_text, width=8, state=DISABLED)
    convert_to_field.pack(side=LEFT, padx=(2, 10))
    Label(conversion_row, text="Conversion Factor:").pack(side=LEFT, padx=(5, 2))
    conversion_factor_text = StringVar(value='0.5')
    conversion_factor_field = Entry(conversion_row, textvariable=conversion_factor_text, width=8, state=DISABLED)
    conversion_factor_field.pack(side=LEFT, padx=(2, 5))

    def toggle_correct_all_x_units():
        # The field of "Correct All X Units To" is on only while its button is marked.
        if correct_all_x_units.get():
            if correct_all_x_units_text.get() == NO_X_UNIT:
                correct_all_x_units_text.set('')
            correct_all_x_units_field.config(state=NORMAL)
        else:
            correct_all_x_units_field.config(state=DISABLED)

    def write_x_units(*_):
        # "Correct All X Units To" writes in the table of the folder as soon as it is marked or its unit typed, not at
        # PLOT: the unit of the x axis of each curve, and then its name, so the table shows what will be plotted.
        x_unit = x_unit_settings(detected_x_units_box.get(), correct_all_x_units.get(),
                                 correct_all_x_units_text.get(), False, '', '')[0]['x_unit']
        fill_x_units(folder['table'], x_unit, correct_all_x_units.get(), not edit_state['edit_window_opened'])
        if not edit_state['edit_window_opened']:
            fill_full_names(folder['table'])
        refresh_x_units_box()

    def refresh_x_units_box():
        """Make the list of the Use Only X Data In box again from the x units of the table (table_x_units), keeping
        the chosen unit while it is in it (kept_x_unit); with no unit, the box is locked on "—"."""
        units = table_x_units(folder['table'])
        detected_x_units_box.config(values=units or [NO_X_UNIT])
        detected_x_units_box.set(kept_x_unit(detected_x_units_box.get(), units))
        detected_x_units_box.config(state='readonly' if units else 'disabled')

    correct_all_x_units.trace_add('write', write_x_units)
    correct_all_x_units_text.trace_add('write', write_x_units)

    def toggle_conversion():
        # The fields of the conversion are on only while its button is marked.
        state = NORMAL if conversion_on.get() else DISABLED
        convert_to_field.config(state=state)
        conversion_factor_field.config(state=state)

    def apply_x_unit_state(units):
        """Put the fields of the x unit in the state that x_unit_state gives for the units of the folder."""
        state = x_unit_state(units)
        detected_x_units_box.config(values=state['detected_units'])
        detected_x_units_box.set(state['detected_unit'])
        detected_x_units_box.config(state='disabled' if state['detected_locked'] else 'readonly')
        correct_all_x_units.set(state['correct_all_checked'])
        correct_all_x_units_button.config(state=DISABLED if state['correct_all_locked'] else NORMAL)
        correct_all_x_units_text.set(state['correct_all_text'])
        correct_all_x_units_field.config(state=NORMAL if state['correct_all_checked'] else DISABLED)
    row_interface +=1

    # The blocks GRAPHIC AXES, FORMAT and TEXT VALUES open and close with the button that is their title
    # (make_collapsible, after the last widget). The rows of each block are noted along the way.
    axes_first_row = row_interface

    # Limits of the axes, right under the plot options: automatic, or typed by the user. The x limits and the
    # y limits are in two frames side by side, so the y ones (only for the standard plot) can be taken out
    # without changing anything else in the window.
    axes_title = Button(content_frame, relief=FLAT, anchor='w')
    axes_title.grid(column=0, row=row_interface, padx=2, pady=(4, 1), sticky='nw')
    axes_limits = Frame(content_frame)
    axes_limits.grid(column=1, row=row_interface, columnspan=20, pady=1, sticky='nw')
    x_limits = Frame(axes_limits)
    x_limits.pack(side=LEFT)
    y_limits = Frame(axes_limits)
    y_limits.pack(side=LEFT, padx=(40, 0))

    # Minimum of the x axis.
    Label(x_limits, text="X min:").grid(column=0, row=0, padx=(5, 2), pady=1, sticky='e')
    x_min_aut = BooleanVar(value=True)
    # "Automatic" or "Custom" (typed) minimum.
    Radiobutton(x_limits, text="Automatic", variable=x_min_aut, value=True, command=lambda: set_enabled(False, [x_min_user_field])).grid(column=1, row=0, sticky="we")
    Radiobutton(x_limits, text="Custom:", variable=x_min_aut, value=False, command=lambda: set_enabled(True, [x_min_user_field])).grid(column=2, row=0, sticky="we")
    # user input field
    x_min_user = DoubleVar(value=DEFAULT_X_MIN)
    x_min_user_field = Entry(x_limits, state=DISABLED, textvariable=x_min_user, width=5)
    x_min_user_field.grid(column=3, row=0, padx=(2, 5), pady=1, sticky='w')

    # Maximum of the x axis, under its minimum.
    Label(x_limits, text="X max:").grid(column=0, row=1, padx=(5, 2), pady=1, sticky='e')
    x_max_aut = BooleanVar(value=True)
    # "Automatic" or "Custom" (typed) maximum.
    Radiobutton(x_limits, text="Automatic", variable=x_max_aut, value=True, command=lambda: set_enabled(False, [x_max_user_field])).grid(column=1, row=1, sticky="we")
    Radiobutton(x_limits, text="Custom:", variable=x_max_aut, value=False, command=lambda: set_enabled(True, [x_max_user_field])).grid(column=2, row=1, sticky="we")
    # user input field
    x_max_user = DoubleVar(value=DEFAULT_X_MAX)
    x_max_user_field = Entry(x_limits, state=DISABLED, textvariable=x_max_user, width=5)
    x_max_user_field.grid(column=3, row=1, padx=(2, 5), pady=1, sticky='w')
    balloon_for_limits("X", (x_min_user_field, x_min_user, DEFAULT_X_MIN, x_min_aut),
                       (x_max_user_field, x_max_user, DEFAULT_X_MAX, x_max_aut))

    # Minimum of the y axis.
    Label(y_limits, text="Y min:").grid(column=0, row=0, padx=(5, 2), pady=1, sticky='e')
    y_min_aut = BooleanVar(value=True)
    # "Automatic" or "Custom" (typed) minimum.
    Radiobutton(y_limits, text="Automatic", variable=y_min_aut, value=True, command=lambda: set_enabled(False, [y_min_user_field])).grid(column=1, row=0, sticky="we")
    Radiobutton(y_limits, text="Custom:", variable=y_min_aut, value=False, command=lambda: set_enabled(True, [y_min_user_field])).grid(column=2, row=0, sticky="we")
    # user input field
    y_min_user = DoubleVar(value=DEFAULT_Y_MIN)
    y_min_user_field = Entry(y_limits, state=DISABLED, textvariable=y_min_user, width=5)
    y_min_user_field.grid(column=3, row=0, padx=(2, 5), pady=1, sticky='w')

    # Maximum of the y axis, under its minimum.
    Label(y_limits, text="Y max:").grid(column=0, row=1, padx=(5, 2), pady=1, sticky='e')
    y_max_aut = BooleanVar(value=True)
    # "Automatic" or "Custom" (typed) maximum.
    Radiobutton(y_limits, text="Automatic", variable=y_max_aut, value=True, command=lambda: set_enabled(False, [y_max_user_field])).grid(column=1, row=1, sticky="we")
    Radiobutton(y_limits, text="Custom:", variable=y_max_aut, value=False, command=lambda: set_enabled(True, [y_max_user_field])).grid(column=2, row=1, sticky="we")
    # user input field
    y_max_user = DoubleVar(value=DEFAULT_Y_MAX)
    y_max_user_field = Entry(y_limits, state=DISABLED, textvariable=y_max_user, width=5)
    y_max_user_field.grid(column=3, row=1, padx=(2, 5), pady=1, sticky='w')
    balloon_for_limits("Y", (y_min_user_field, y_min_user, DEFAULT_Y_MIN, y_min_aut),
                       (y_max_user_field, y_max_user, DEFAULT_Y_MAX, y_max_aut))
    row_interface +=1

    # The row of the unit of the x axis (made with the plot options above) goes under the axis limits.
    x_unit_row.grid(column=1, row=row_interface, columnspan=20, sticky='w', pady=(6, 1))
    row_interface +=1

    def make_y_axis_column(parent, axis):
        """Make the column of one custom y axis ("Y1", "Y2" or "Y3") and return its variables: its number, the
        button and menu of the list of its curves, the unit options, the type and the limits."""
        column = Frame(parent)
        column.pack(side=TOP, anchor='w')
        # List of the curves of the Source folder, filled when the folder is chosen.
        button = Menubutton(column, text=choice_button_text([]), relief=RAISED, width=CHOICE_BUTTON_WIDTH)
        menu = Menu(button, tearoff=0)
        button.config(menu=menu)
        button.grid(column=0, row=1, columnspan=4, sticky='w', pady=1)
        # The name of the axis, above the button, starts at half the width of the button.
        Label(column, text=axis).grid(column=0, row=0, columnspan=4, sticky='w',
                                      padx=(button.winfo_reqwidth() // 2, 0))
        # The unit of the axis: the one found in the files, or the one typed with "Correct All Yn Units To"
        # (its field is on only while the button is marked).
        correct_all_unit = BooleanVar(value=False)
        unit_text = StringVar(value='')
        # The button and the field in one frame, so the field stays right after the button, as in the x axis.
        unit_row = Frame(column)
        unit_row.grid(column=0, row=2, columnspan=4, sticky='w')
        Checkbutton(unit_row, text=f"Correct All {axis} Units To", variable=correct_all_unit,
                    command=lambda: set_enabled(correct_all_unit.get(), [unit_field])
                    ).pack(side=LEFT)
        unit_field = Entry(unit_row, textvariable=unit_text, width=8, state=DISABLED)
        unit_field.pack(side=LEFT, padx=(2, 0))
        correct_all_unit.trace_add('write', write_typed_units)
        unit_text.trace_add('write', write_typed_units)
        # Type of the axis: lines (numbers) or bars with names (text values).
        axis_type = StringVar(value='num')
        type_row = Frame(column)
        type_row.grid(column=0, row=4, columnspan=4, sticky='w')
        Label(type_row, text="Type:").pack(side=LEFT)
        Radiobutton(type_row, text="Numeric", variable=axis_type, value='num',
                    command=lambda: click_axis_type(int(axis[1:]))).pack(side=LEFT)
        Radiobutton(type_row, text="Text Values", variable=axis_type, value='cat',
                    command=lambda: click_axis_type(int(axis[1:]))).pack(side=LEFT)
        # Limits of the axis: automatic, or typed by the user (the field is on only with "Custom:").
        limits = {}
        limit_fields = {}
        balloon_limits = {}  # what balloon_for_limits wants of each limit
        for row, limit, default in ((5, 'min', 0), (6, 'max', 100)):
            auto = BooleanVar(value=True)
            value = DoubleVar(value=default)
            field = Entry(column, textvariable=value, width=5, state=DISABLED)
            Label(column, text=f"{axis} {limit}:").grid(column=0, row=row, sticky='e')
            Radiobutton(column, text="Automatic", variable=auto, value=True,
                        command=lambda field=field: set_enabled(False, [field])).grid(column=1, row=row, sticky='w')
            Radiobutton(column, text="Custom:", variable=auto, value=False,
                        command=lambda field=field: set_enabled(True, [field])).grid(column=2, row=row, sticky='w')
            field.grid(column=3, row=row, sticky='w')
            limits[limit] = (auto, value)
            limit_fields[limit] = field
            balloon_limits[limit] = (field, value, default, auto)
        balloon_for_limits(axis, balloon_limits['min'], balloon_limits['max'])
        return {'frame': column, 'number': int(axis[1:]), 'button': button, 'menu': menu, 'marks': {}, 'columns': {},
                'correct_all_unit': correct_all_unit, 'unit': unit_text, 'type': axis_type, 'limits': limits,
                'limit_fields': limit_fields}

    def make_x_axis_box(parent, axis):
        """Make the box of one free x axis ("X1", "X2" or "X3"), not shown yet, and return its variables: the
        frame, its number, the label of the chosen column ("" = none), the button and menu of its list and the real
        names of the columns."""
        box = Frame(parent)
        chosen = StringVar(value='')
        button = Menubutton(box, text=single_choice_button_text(''), relief=RAISED, width=CHOICE_BUTTON_WIDTH)
        menu = Menu(button, tearoff=0)
        button.config(menu=menu)
        button.grid(column=0, row=1, sticky='w', pady=1)
        # The name of the axis, above the button, starts at half the width of the button, as in the y axes.
        Label(box, text=axis).grid(column=0, row=0, sticky='w', padx=(button.winfo_reqwidth() // 2, 0))
        return {'frame': box, 'number': int(axis[1:]), 'chosen': chosen, 'button': button, 'menu': menu,
                'columns': {}}

    def x_axis_labels(x_axis):
        """The columns (labels of the list) that are the free x axis in at least one file of the table of the folder
        (user_x1...), in the order of the list."""
        table = folder['table']
        marked = table[f"user_x{x_axis['number']}"].astype(bool)
        return [label for label, column in x_axis['columns'].items()
                if marked[named_rows(table, column, COLUMN)].any()]

    def show_x_axis(x_axis):
        """The list and the button of a free x axis show its column in the table (see x_axis_labels): the first one
        is marked in the list."""
        labels = x_axis_labels(x_axis)
        x_axis['chosen'].set(labels[0] if labels else '')
        x_axis['button'].config(text=x_choice_button_text(labels))

    def choose_x_column(x_axis):
        # Called by an item of the list of a free x axis: its column is the x axis in all its files, and no other
        # column is in any file ("—": none).
        table = folder['table']
        table[f"user_x{x_axis['number']}"] = False
        label = x_axis['chosen'].get()
        # "—" is not a column: Tkinter gives its text here, as its value is empty.
        if label in x_axis['columns']:
            rows = named_rows(table, x_axis['columns'][label], COLUMN)
            set_x_column(table, rows, x_axis['number'])
            turn_on(rows)
        show_x_axis(x_axis)

    def fill_x_column_list(x_axis, items):
        """Put the columns of the folder in the list of a free x axis, one choice only, with "—" (no column)
        first; with no column (no folder), the list is empty, like the ones of the y axes. items are (label,
        (full_name, unit) of the column); the full_name and the unit find the column in the table."""
        x_axis['menu'].delete(0, END)
        x_axis['columns'].clear()
        if items:
            x_axis['menu'].add_radiobutton(label=NO_CHOICE, variable=x_axis['chosen'], value='',
                                           command=lambda: choose_x_column(x_axis))
        for label, column in items:
            x_axis['columns'][label] = column
            x_axis['menu'].add_radiobutton(label=label, variable=x_axis['chosen'], value=label,
                                           command=lambda: choose_x_column(x_axis))
        show_x_axis(x_axis)

    def list_kind():
        """What the lists of the y axes show: 'columns' with "FREE CHOOSE ANY COLUMN AS X or Y", else 'curves'."""
        return 'columns' if free_x.get() else 'curves'

    def axis_labels(y_axis):
        """The curves (labels of the list) of a y axis: the ones in it in at least one file of the table of the
        folder (user_y1...), in the order of the list."""
        table = folder['table']
        marked = table[f"user_y{y_axis['number']}"].astype(bool)
        return [label for label, curve in y_axis['columns'].items()
                if marked[named_rows(table, curve, TABLE_SUFFIXES[list_kind()])].any()]

    def show_axis(y_axis):
        """The list and the button of a y axis show the curves in it in the table (see axis_labels)."""
        labels = axis_labels(y_axis)
        for label, mark in y_axis['marks'].items():
            mark.set(label in labels)
        y_axis['button'].config(text=choice_button_text(labels))

    def mark_curve(y_axis, label):
        # Called by a box of the list of a y axis: puts its curve in the axis in all its files, or takes it out.
        in_axis = y_axis['marks'][label].get()
        set_curve_axis(folder['table'], y_axis['columns'][label], y_axis['number'], in_axis,
                       TABLE_SUFFIXES[list_kind()])
        if in_axis:
            turn_on(named_rows(folder['table'], y_axis['columns'][label], TABLE_SUFFIXES[list_kind()]))
        show_axis(y_axis)
        write_typed_units()

    def clear_curves(y_axis):
        # Called by "—" in the list of a y axis: takes every curve out of it, and its typed unit goes away from them.
        folder['table'][f"user_y{y_axis['number']}"] = False
        show_axis(y_axis)
        write_typed_units()

    def write_typed_units(*_, start_again=False):
        # "Correct All Yn Units To" writes in the table of the folder as soon as it is marked, its unit typed or a
        # curve of its axis marked, not at PLOT; "Use File Units" too, when it is marked or unmarked. Only what
        # fill_typed_units reads, so a field being typed in (e.g. a limit) does not matter. The custom mode does not
        # use the kinds: it always takes the units of the files, as with "Use File Units" marked. After "Manual
        # Edit" was opened the units stay (see fill_typed_units), unless start_again ("Use File Units" clicked).
        y_axes = [{"correct_all_checked": y_axis['correct_all_unit'].get(), "unit": y_axis['unit'].get()}
                  for y_axis in y_axes_columns]
        take_file_units = use_file_units.get() or plot_mode.get() == 'custom'
        fill_typed_units(folder['table'], y_axes, take_file_units, start_again or not edit_state['edit_window_opened'])
        # The names of the columns (free x axis) follow their units, until "Manual Edit" is opened.
        if not edit_state['edit_window_opened']:
            fill_column_full_names(folder['table'])
        write_axis_types()
        write_bar_sizes()

    def write_bar_sizes():
        # The two bar sizes of the main window write in the table of the folder, for the curves with no size of
        # "Manual Format": when one is typed, a folder is chosen, the mode changes or a curve gets another kind.
        fill_bar_sizes(folder['table'], selected_bar_size_field.get(), cat_bar_width_field.get(),
                       plot_mode.get() == 'custom')

    def type_bar_size(fractions):
        # Called while one of the two bar sizes is typed: it sets all its curves, the ones of "Manual Format" too.
        forget_bar_sizes(folder['table'], fractions, plot_mode.get() == 'custom')
        write_bar_sizes()

    def click_axis_type(number):
        # Called by the Type of a y axis: it sets all the curves of the axis, the ones of "Manual Format" too.
        forget_drawings_of_axis(folder['table'], number)
        write_axis_types()

    def write_axis_types():
        # The Type of the custom y axes writes in the table of the folder as soon as it is clicked, a curve of an axis
        # is marked or the mode changes. The standard mode does not have it: its curves are drawn as their kinds.
        custom = plot_mode.get() == 'custom'
        fill_axis_types(folder['table'], [{"type": y_axis['type'].get()} for y_axis in y_axes_columns] if custom else [])

    def y_axis_values(y_axis):
        """What the window shows of a custom y axis, as custom_axes_settings wants it."""
        return {"chosen": [y_axis['columns'][label] for label in axis_labels(y_axis)],
                "limits": {limit: (auto.get(), value.get()) for limit, (auto, value) in y_axis['limits'].items()}}

    def fill_curve_list(y_axis, items):
        """Put the curves (or the columns) of the folder in the list of a y axis, with none marked: the custom
        mode needs the user to choose them. items are (label, (full_name, unit) of the column): the list shows the
        label, and the full_name and the unit are kept. "—" (none) comes first and unmarks everything."""
        y_axis['menu'].delete(0, END)
        y_axis['marks'].clear()
        y_axis['columns'].clear()
        if items:
            y_axis['menu'].add_command(label=NO_CHOICE, command=lambda: clear_curves(y_axis))
        for label, column in items:
            y_axis['columns'][label] = column
            y_axis['marks'][label] = BooleanVar(value=False)
            y_axis['menu'].add_checkbutton(label=label, variable=y_axis['marks'][label],
                                           command=lambda label=label: mark_curve(y_axis, label))
        y_axis['button'].config(text=choice_button_text([]))

    # What the Source folder has for the lists of the custom axes and for the plot: its table (scan_folder).
    folder = {'table': empty_table()}
    # After the first click on "Manual Edit", the names are the ones of that window (copy_full_names):
    # "Correct All X" no longer changes them (write_x_units), until a folder is read again.
    edit_state = {'edit_window_opened': False}

    def open_edit_curves():
        """Window "Manual Edit", with a scroll bar: "By Curve" shows a row for each curve of the folder (see
        edit_rows), "By File" each file with a row for each of its curves (see file_rows). The window edits a copy of
        the table of the folder: changing the mode writes in it what was changed (see apply_edits and
        apply_file_edits) and shows its rows in the other mode. "Suggest Names" names the curves from their x units
        (see fill_full_names). In the custom mode there is no Type column and the y axes of each curve are chosen
        too: by curve in all its files, by file only in one; with "FREE CHOOSE ANY COLUMN AS X or Y" the rows are the
        columns, with only their name and unit (FREE_EDIT_COLUMNS), named from their units by "Suggest Names" (see
        fill_column_full_names), and the x axes of each column are chosen too (see mark_x_column). The first column,
        "Enable", turns each curve on or off for the plot (user_enabled, see add_on_off_box). OK writes what was
        changed and makes the copy the table of the folder; Cancel closes it with no change."""
        table = folder['table']
        # With "FREE CHOOSE ANY COLUMN AS X or Y" in the custom mode, the window edits the columns (FREE_EDIT_COLUMNS).
        suffix = COLUMN if plot_mode.get() == 'custom' and free_x.get() else CURVE
        if shown_rows(table, suffix).empty:
            messagebox.showwarning("Manual Edit", "Choose a Source folder with curves first")
            return
        if not edit_state['edit_window_opened']:
            copy_full_names(table)
            edit_state['edit_window_opened'] = True
        draft = table.copy()
        window = Toplevel()
        window.title("Manual Edit")
        # While it is open, the main window waits: nothing changes the table under it.
        window.grab_set()
        buttons = Frame(window)
        buttons.pack(side=BOTTOM, pady=5)
        mode = StringVar(value='curve')
        mode_row = Frame(window)
        mode_row.pack(side=TOP, pady=5)
        Label(mode_row, text="Show Data:").pack(side=LEFT, padx=5)
        for text, value in (("By Curve", 'curve'), ("By File", 'file')):
            Radiobutton(mode_row, text=text, variable=mode, value=value,
                        command=lambda: change_mode()).pack(side=LEFT, padx=5)
        Button(mode_row, text="Suggest Names", command=lambda: suggest_names()).pack(side=LEFT, padx=(20, 5))
        canvas = Canvas(window, height=400, highlightthickness=0)
        scroll_bar = Scrollbar(window, orient=VERTICAL, command=canvas.yview)
        canvas.configure(yscrollcommand=scroll_bar.set)
        scroll_bar.pack(side=RIGHT, fill=Y)
        canvas.pack(side=LEFT, fill=BOTH, expand=True)
        rows_frame = Frame(canvas)
        canvas.create_window((0, 0), window=rows_frame, anchor='nw')
        # The canvas is as wide as the rows, and scrolls over all of them.
        rows_frame.bind('<Configure>', lambda event: canvas.configure(scrollregion=canvas.bbox('all'),
                                                                       width=rows_frame.winfo_reqwidth()))
        # The first grid column is as wide as the longest name of a file, in both modes (see show_rows).
        widest_name = Label(rows_frame, text=max((f"File: {file}" for file in draft["file"]),
                                                 key=tk_font.nametofont('TkDefaultFont').measure))
        # The label itself, plus its padx on the grid (see show_rows).
        rows_frame.grid_columnconfigure(0, minsize=widest_name.winfo_reqwidth() + 4)
        widest_name.destroy()
        # The mode of the rows shown, what they showed when made ((file, column_id) of the curve or index of the row ->
        # cells) and their fields.
        shown = {'mode': None, 'initial': {}, 'cells': {}}
        # The custom mode does not use the kinds: no Type column. A last column chooses the y axes of each curve, in
        # the copy of the table (user_y1...): by curve in all its files, by file only in that file.
        custom = plot_mode.get() == 'custom'
        titles_of = edit_columns(suffix)
        columns = [column for column in titles_of if not (custom and column == "user_kind")]
        # With the free x axis, a column after "Y Axes" chooses the x axes of each column (user_x1...). A click there
        # can unmark the x axis of other rows (see mark_x_column): the show function of each list of the x axes
        # shown, to show them all again.
        free_columns = suffix == COLUMN
        x_boxes = []
        # The show function of each box "Enable" shown: marking an axis changes what the main window chooses.
        on_off_boxes = []

        def add_titles(row, axes):
            """Put on the grid row the titles of the columns, from the grid column 1: "Enable" first, then the
            fields; with axes, "Y Axes" too, and "X Axes" with the free x axis."""
            titles = ["Enable"] + [titles_of[column] for column in columns] + (["Y Axes"] if axes else [])
            titles += ["X Axes"] if axes and free_columns else []
            for index, title in enumerate(titles, start=1):
                Label(rows_frame, text=title).grid(row=row, column=index, padx=2, pady=(6, 1))

        def add_axes_box(row, column, curve, index=None, letter="y"):
            """Put on the grid the list of the y axes (letter "y") or of the x axes ("x") of the curve ((file,
            column_id) of one of its rows), to mark them in the copy of the table: in all its files, or only in the row
            index if given. Its button shows the marked ones, e.g. "Y1, Y3". An x axis is marked by mark_x_column."""
            button = Menubutton(rows_frame, relief=RAISED, width=10)
            menu = Menu(button, tearoff=0)
            button.config(menu=menu)
            button.grid(row=row, column=column, padx=2, pady=1)
            rows = curve_rows(draft, file_column(draft, *curve), suffix) if index is None else draft.index == index
            axis_names = [f"{letter.upper()}{number}" for number in (1, 2, 3)]

            def in_axis(number):
                return bool(draft.loc[rows, f"user_{letter}{number}"].any())

            def show_axes():
                marked = [name for number, name in enumerate(axis_names, start=1) if in_axis(number)]
                button.config(text=", ".join(marked) or NO_CHOICE)
                for number, name in enumerate(axis_names, start=1):
                    button.marks[name].set(in_axis(number))

            def mark_axis(number):
                in_it = not in_axis(number)
                if letter == "x":
                    mark_x_column(draft, rows, number, in_it)
                    for show in x_boxes:
                        show()
                else:
                    draft.loc[rows, f"user_y{number}"] = in_it
                    show_axes()
                # Put in an axis, the curve is on again; in or out, what is chosen changed (see add_on_off_box).
                if in_it:
                    draft.loc[rows, "user_enabled"] = True
                for show in on_off_boxes:
                    show()

            def clear_axes():
                # Called by "—": takes the curve out of all the axes of the list.
                draft.loc[rows, [f"user_{letter}{number}" for number in (1, 2, 3)]] = False
                show_axes()

            # Kept with the button: a mark that Python lets go loses its check.
            button.marks = {name: BooleanVar(button, value=in_axis(number))
                            for number, name in enumerate(axis_names, start=1)}
            menu.add_command(label=NO_CHOICE, command=clear_axes)
            for number, name in enumerate(axis_names, start=1):
                menu.add_checkbutton(label=name, variable=button.marks[name],
                                     command=lambda number=number: mark_axis(number))
            if letter == "x":
                x_boxes.append(show_axes)
            show_axes()

        def add_on_off_box(row, column, curve, index, lock_fields):
            """Put on the grid the box "Enable" of the curve ((file, column_id) of one of its rows), in all its files, or
            only in the row index if given: marked while it is on (user_enabled, which the options of the main window
            turn on and off too, see sync_enabled). A click turns it on or off in the copy of the table; in the custom
            mode a curve on that is in no axis is still not plotted. lock_fields(on) locks the fields of the row while
            it is off, and frees them while it is on."""
            rows = curve_rows(draft, file_column(draft, *curve), suffix) if index is None else draft.index == index
            on = BooleanVar(rows_frame)

            def show():
                on.set(bool(draft.loc[rows, "user_enabled"].any()))
                lock_fields(on.get())

            def turn():
                draft.loc[rows, "user_enabled"] = on.get()
                show()

            box = Checkbutton(rows_frame, variable=on, command=turn)
            box.grid(row=row, column=column, padx=2, pady=1)
            # Kept with the box: a mark that Python lets go loses its check.
            box.on = on
            on_off_boxes.append(show)
            show()

        def add_row(row, values, curve, index=None):
            """Put on the grid row, from the grid column 1, the box "Enable" of the curve ((file, column_id) of one
            of its rows, see add_on_off_box), the fields of one row of the window, with its values, and in the custom
            mode the list of the y axes of the curve (see add_axes_box), and of its x axes with the free x axis; return
            their texts. The fields can be changed only while the box is marked; the lists of the axes always, so a
            curve can be put in an axis."""
            texts = {column: StringVar(value=values[column]) for column in titles_of}
            fields = {}
            for grid_column, column in enumerate(columns, start=2):
                if column == "user_kind":
                    fields[column] = ttk.Combobox(rows_frame, textvariable=texts[column], values=list(EDIT_KINDS),
                                                  state='readonly', width=12)
                else:
                    fields[column] = Entry(rows_frame, textvariable=texts[column],
                                           width=40 if column == f"user_full_name{suffix}" else 10)
                fields[column].grid(row=row, column=grid_column, padx=2, pady=1)
            if custom:
                add_axes_box(row, 2 + len(columns), curve, index)
                if free_columns:
                    add_axes_box(row, 3 + len(columns), curve, index, letter="x")

            def follow_kind(*_):
                # The nm field is on only with UV.
                fields["user_wavelength"].config(state=NORMAL if texts["user_kind"].get() == "UV" else DISABLED)

            def lock_fields(plotted):
                # Locked fields still show their values.
                for column, field in fields.items():
                    if not plotted:
                        field.config(state=DISABLED)
                    else:
                        field.config(state='readonly' if column == "user_kind" else NORMAL)
                if plotted and "user_wavelength" in fields:
                    follow_kind()

            # The columns (free x axis) have no kind and no nm.
            if "user_kind" in texts:
                texts["user_kind"].trace_add('write', follow_kind)
            add_on_off_box(row, 1, curve, index, lock_fields)
            return texts

        def show_rows():
            """Make the rows of the mode chosen from the copy of the table, in place of the ones shown: by curve, the
            titles of the columns on top; by file, a row for each file with its name and the titles of the columns,
            the fields of its curves under them. The first grid column, of the names of the files, is there in both
            modes (empty by curve), so the columns and the window keep their place when the mode changes."""
            for child in rows_frame.winfo_children():
                child.destroy()
            x_boxes.clear()
            on_off_boxes.clear()
            if mode.get() == 'curve':
                add_titles(0, custom)
                initial = dict(edit_rows(draft, suffix))
                cells = {curve: add_row(row, values, curve)
                         for row, (curve, values) in enumerate(initial.items(), start=1)}
            else:
                initial = {}
                cells = {}
                row = 0
                for file, curves in file_rows(draft, suffix):
                    Label(rows_frame, text=f"File: {file}").grid(row=row, column=0, sticky='w', padx=2, pady=(6, 1))
                    add_titles(row, custom)
                    row += 1
                    for index, values in curves:
                        initial[index] = values
                        curve = (draft.at[index, "file"], draft.at[index, "column_id"])
                        cells[index] = add_row(row, values, curve, index)
                        row += 1
            shown.update(mode=mode.get(), initial=initial, cells=cells)
            canvas.yview_moveto(0)

        def write_fields():
            """Write in the copy of the table what was changed in the rows shown."""
            edited = {key: {column: text.get() for column, text in texts.items()}
                      for key, texts in shown['cells'].items()}
            if shown['mode'] == 'curve':
                apply_edits(draft, shown['initial'], edited, use_file_units.get(), suffix)
            else:
                apply_file_edits(draft, shown['initial'], edited, use_file_units.get())

        def change_mode():
            if mode.get() != shown['mode']:
                write_fields()
                show_rows()

        def suggest_names():
            """Name every row from the units of the window (see suggest_table_names)."""
            write_fields()
            suggest_table_names(draft, suffix)
            show_rows()

        show_rows()

        def ok():
            write_fields()
            folder['table'] = draft
            # A curve that became a fraction, or stopped being one, has the other bar size of the main window.
            write_bar_sizes()
            # The x units may have changed: the list of the Use Only X Data In box is made again.
            refresh_x_units_box()
            # The kinds and the wavelengths may have changed: the list is made again, keeping marked the
            # wavelengths still in it.
            wavelengths = table_wavelengths(curves_of(draft))
            chosen = kept_wavelengths(chosen_wavelengths, wavelengths)
            # An option of the standard mode with all its curves turned off here is unmarked in the main window.
            still_on = options_still_on(draft, chosen, all_wavelengths.get(), plot_grad.get(), plot_cond.get(),
                                        plot_frac.get())
            for option, name in ((all_wavelengths, "all_wavelengths"), (plot_grad, "plot_grad"),
                                 (plot_cond, "plot_cond"), (plot_frac, "plot_frac")):
                option.set(still_on[name])
            fill_wavelength_list(wavelengths, still_on["wavelengths"])
            if custom:
                # The lists of the y axes show the curves marked in the window, now in the table, and the lists of
                # the x axes the columns.
                for y_axis in y_axes_columns:
                    show_axis(y_axis)
                for x_axis in x_axes_boxes:
                    show_x_axis(x_axis)
                write_typed_units()
            window.destroy()

        Button(buttons, text="OK", width=10, command=ok).pack(side=LEFT, padx=5)
        Button(buttons, text="Cancel", width=10, command=window.destroy).pack(side=LEFT, padx=5)

    def open_manual_format():
        """Window "Manual Format", with a scroll bar: the name of each curve and how it is drawn (FORMAT_COLUMNS), "By
        Curve" in all its files or "By File" only in one; with "FREE CHOOSE ANY COLUMN AS X or Y" in the custom mode,
        each column. A choice is written in a copy of the table of the folder (set_drawing): OK makes the copy the
        table of the folder, Cancel closes the window with no change."""
        suffix = COLUMN if plot_mode.get() == 'custom' and free_x.get() else CURVE
        draft = folder['table'].copy()
        if shown_rows(draft, suffix).empty:
            messagebox.showwarning("Manual Format", "Choose a Source folder with curves first")
            return
        window = Toplevel()
        window.title("Manual Format")
        # While it is open, the main window waits: nothing changes the table under it.
        window.grab_set()
        buttons = Frame(window)
        buttons.pack(side=BOTTOM, pady=5)
        mode = StringVar(value='curve')
        mode_row = Frame(window)
        mode_row.pack(side=TOP, pady=5)
        Label(mode_row, text="Show Data:").pack(side=LEFT, padx=5)
        for text, value in (("By Curve", 'curve'), ("By File", 'file')):
            Radiobutton(mode_row, text=text, variable=mode, value=value,
                        command=lambda: show_rows()).pack(side=LEFT, padx=5)
        Button(mode_row, text="Suggest Names", command=lambda: suggest_names()).pack(side=LEFT, padx=(20, 5))
        canvas = Canvas(window, height=400, highlightthickness=0)
        scroll_bar = Scrollbar(window, orient=VERTICAL, command=canvas.yview)
        canvas.configure(yscrollcommand=scroll_bar.set)
        scroll_bar.pack(side=RIGHT, fill=Y)
        canvas.pack(side=LEFT, fill=BOTH, expand=True)
        rows_frame = Frame(canvas)
        canvas.create_window((0, 0), window=rows_frame, anchor='nw')
        # The canvas is as wide as the rows, and scrolls over all of them.
        rows_frame.bind('<Configure>', lambda event: canvas.configure(scrollregion=canvas.bbox('all'),
                                                                       width=rows_frame.winfo_reqwidth()))

        # The rows of each curve shown and the function that tells what is wrong with its size (None if fine), for OK.
        size_fields = []
        # The samples of the styles, kept while the window is open: a picture that Python lets go disappears. no_style
        # is an empty one, so a button with a text is as big as the others.
        style_images = {}
        no_style = PhotoImage(width=STYLE_SAMPLE_SIZE[0], height=STYLE_SAMPLE_SIZE[1])

        def name_field(rows):
            """The name of the rows (their index) of a curve, written while it is typed, and its unit. With the text
            that the field had at the start, the rows have their names of the start again (e.g. AS_IN_FILES)."""
            column = f"user_full_name{suffix}"
            field = Frame(rows_frame)
            start_text = drawing_text(draft, rows, column)
            start_names = draft.loc[rows, [column, f"user_named{suffix}"]].copy()
            text = StringVar(value=start_text)
            Entry(field, textvariable=text, width=40).pack(side=LEFT)
            Label(field, text=f"({draft.at[rows[0], 'user_unit']})").pack(side=LEFT)

            def write_name(*_):
                if text.get() == start_text:
                    draft.loc[rows, start_names.columns] = start_names
                else:
                    set_drawing(draft, rows, column, text.get().strip())

            text.trace_add('write', write_name)
            return field

        def choice_field(rows, column):
            """The list of choices of one column for the rows (their index) of a curve."""
            field = ttk.Combobox(rows_frame, values=[value.capitalize() for value in FORMAT_COLUMNS[column][1]],
                                 state='readonly', width=12)
            field.set(drawing_text(draft, rows, column))
            field.bind('<<ComboboxSelected>>',
                       lambda event: set_drawing(draft, rows, column, field.get().lower()))
            return field

        def link_to_draw_as(draw_field, *show_functions):
            """What is chosen in draw_field changes other fields of its curve: show_functions show them again."""
            def follow_draw_as(*_):
                for show in show_functions:
                    show()

            draw_field.bind('<<ComboboxSelected>>', follow_draw_as, add='+')
            follow_draw_as()

        def sample_image(column, style):
            """The picture of a style (see style_sample), made only once: it is kept in style_images."""
            if (column, style) not in style_images:
                style_images[column, style] = PhotoImage(data=style_sample(column, style))
            return style_images[column, style]

        def style_field(rows):
            """The style of the rows of a curve: a button with the sample of its line or of its points, which opens the
            samples of all of them; off with no style to choose (see style_column). Returns the button and the
            function that shows the style again."""
            button = Menubutton(rows_frame, relief=RAISED, compound='center')
            menu = Menu(button, tearoff=0)
            button.config(menu=menu)

            def write_style(column, style):
                set_drawing(draft, rows, column, style)
                show_style()

            def show_style():
                column = style_column(draft, rows)
                menu.delete(0, END)
                if column is None:
                    button.config(image=no_style, text="", state=DISABLED)
                    return
                for style in LINE_STYLES if column == "user_line_style" else MARKERS:
                    menu.add_command(image=sample_image(column, style),
                                     command=lambda style=style: write_style(column, style))
                style = drawing_text(draft, rows, column)
                if style == AS_IN_FILES:
                    button.config(image=no_style, text=AS_IN_FILES, state=NORMAL)
                else:
                    button.config(image=sample_image(column, style), text="", state=NORMAL)

            return button, show_style

        def color_field(rows):
            """The color of the rows of a curve: a sample of it and a button to choose it, or the automatic one."""
            field = Frame(rows_frame)
            sample = Label(field, width=2, relief=SUNKEN)
            sample.pack(side=LEFT, padx=(0, 2))
            no_color = sample.cget('background')
            button = Menubutton(field, relief=RAISED, width=10)
            button.pack(side=LEFT)
            menu = Menu(button, tearoff=0)
            button.config(menu=menu)

            def show_color():
                text = drawing_text(draft, rows, "user_color")
                button.config(text=text)
                sample.config(background=no_color if text in (AUTO_COLOR, AS_IN_FILES) else text)

            def write_color(color):
                set_drawing(draft, rows, "user_color", color)
                show_color()

            def choose_color():
                color = colorchooser.askcolor(parent=window)[1]
                if color:
                    write_color(color)

            menu.add_command(label=AUTO_COLOR, command=lambda: write_color(""))
            menu.add_command(label="Choose...", command=choose_color)
            show_color()
            return field

        def size_field(rows):
            """The size of the rows of a curve: of its lines or points (pt), or of its bars (%), see size_column. It is
            written while it is typed, if it is a size (OK checks it). Returns the field and the function that shows
            the size again; with bars and lines in the same curve, the field is off."""
            field = Frame(rows_frame)
            text = StringVar()
            entry = Entry(field, textvariable=text, width=8)
            entry.pack(side=LEFT)
            unit = Label(field, width=2, anchor='w')
            unit.pack(side=LEFT)

            def problem():
                column = size_column(draft, rows)
                if column is None or text.get() == AS_IN_FILES:
                    return None
                return (bar_size_problem if column == "user_bar_size" else line_size_problem)(text.get())

            def write_size(*_):
                column = size_column(draft, rows)
                # The size that show_size shows is not a choice of the user.
                if column and problem() is None and text.get() not in (AS_IN_FILES, drawing_text(draft, rows, column)):
                    set_drawing(draft, rows, column, float(text.get()))

            def show_size():
                column = size_column(draft, rows)
                text.set(drawing_text(draft, rows, column) if column else AS_IN_FILES)
                entry.config(state=NORMAL if column else DISABLED)
                unit.config(text={"user_bar_size": "%", "user_line_size": "pt"}.get(column, ""))

            text.trace_add('write', write_size)
            size_fields.append((rows, problem))
            return field, show_size

        def show_rows():
            """Make the rows of the mode chosen from the copy of the table, in place of the ones shown."""
            for child in rows_frame.winfo_children():
                child.destroy()
            size_fields.clear()
            blocks = [("Name", format_rows(draft, suffix))] if mode.get() == 'curve' else [
                (f"File: {file}", rows) for file, rows in format_file_rows(draft, suffix)]
            grid_row = 0
            for title, curves in blocks:
                Label(rows_frame, text=title).grid(row=grid_row, column=0, sticky='w', padx=2, pady=(6, 1))
                for grid_column, (column_title, _) in enumerate(FORMAT_COLUMNS.values(), start=1):
                    Label(rows_frame, text=column_title).grid(row=grid_row, column=grid_column, padx=2, pady=(6, 1))
                for grid_row, (_, rows) in enumerate(curves, start=grid_row + 1):
                    name_field(rows).grid(row=grid_row, column=0, sticky='w', padx=(15, 10), pady=1)
                    fields = {}
                    for grid_column, column in enumerate(FORMAT_COLUMNS, start=1):
                        if column == "user_color":
                            field = color_field(rows)
                        elif column == "user_line_size":
                            field, show_size = size_field(rows)
                        elif column == "user_line_style":
                            field, show_style = style_field(rows)
                        else:
                            field = choice_field(rows, column)
                        field.grid(row=grid_row, column=grid_column, padx=2, pady=1)
                        fields[column] = field
                    link_to_draw_as(fields["user_draw_as"], show_size, show_style)
                grid_row += 1
            canvas.yview_moveto(0)

        def suggest_names():
            """Name every row from the units of the table (see suggest_table_names)."""
            suggest_table_names(draft, suffix)
            show_rows()

        def ok():
            for rows, problem in size_fields:
                if problem():
                    # The name as it is now: it may have been typed in this window.
                    name = format_rows(draft.loc[rows], suffix)[0][0]
                    messagebox.showwarning("Manual Format", f"{name}: {problem()}", parent=window)
                    return
            folder['table'] = draft
            window.destroy()

        show_rows()
        Button(buttons, text="OK", width=10, command=ok).pack(side=LEFT, padx=5)
        Button(buttons, text="Cancel", width=10, command=window.destroy).pack(side=LEFT, padx=5)

    def list_items(kind):
        """(text, (full name, unit)) of each curve of the table of the folder of the kind ('curves': only the curves,
        see curves_of; 'columns': every column; see scan_folder), for a list: the plot finds the curve in each file by
        its full name and unit (as the files have them, see column_key).

        The same full name and unit can have more than one row (e.g. several files): once in the list. Two curves with
        the same text (e.g. files with the x axis in ml and in min) show "<full name> (<unit>)", so they can be told
        apart."""
        suffix = TABLE_SUFFIXES[kind]
        table = curves_of(folder['table']) if kind == 'curves' else folder['table']
        table = table.assign(key=column_key(table, suffix)).drop_duplicates(['key', 'unit'])
        items = [(curve_label(name, unit), (full_name, unit)) for name, full_name, unit
                 in zip(table[f'name{suffix}'], table['key'], table['unit'])]
        shown = [text for text, _ in items]
        return [(text if shown.count(text) == 1 else f"{curve[0]} ({curve[1]})", curve) for text, curve in items]

    def fill_axes_lists():
        """Fill the lists of the custom axes with what the Source folder has, with nothing marked: the lists of
        X1, X2 and X3 with its columns, and the lists of the y axes with its curves, or with its columns with
        "FREE CHOOSE ANY COLUMN AS X or Y"."""
        # No curve is marked now: none is in a y axis and no column is an x axis, and the typed units go away from
        # the table.
        folder['table'][["user_y1", "user_y2", "user_y3", "user_x1", "user_x2", "user_x3"]] = False
        column_items = list_items('columns')
        curve_items = list_items('curves')
        for x_axis, y_axis in zip(x_axes_boxes, y_axes_columns):
            fill_x_column_list(x_axis, column_items)
            fill_curve_list(y_axis, column_items if free_x.get() else curve_items)
        write_typed_units()

    def apply_free_x():
        """With "FREE CHOOSE ANY COLUMN AS X or Y", show X1, X2 and X3, each one above the y axis of the same
        number; without it, hide them. The lists of the y axes change (columns or curves), so nothing stays marked."""
        for x_axis, y_axis in zip(x_axes_boxes, y_axes_columns):
            if free_x.get():
                x_axis['frame'].pack(side=TOP, anchor='w', before=y_axis['frame'])
            else:
                x_axis['frame'].pack_forget()
        fill_axes_lists()

    # Block of the custom axes, under the unit of the x axis: the button of the free x and y columns, then one
    # column for each pair of axes (X1 above Y1...). It is shown only in the custom mode (apply_plot_mode).
    custom_axes_block = Frame(content_frame)
    custom_axes_block.grid(column=1, row=row_interface, columnspan=20, sticky='w', pady=(8, 1))
    free_x = BooleanVar(value=False)
    Checkbutton(custom_axes_block, text="FREE CHOOSE ANY COLUMN AS X or Y", variable=free_x,
                command=apply_free_x).pack(side=TOP)
    axes_row = Frame(custom_axes_block)
    axes_row.pack(side=TOP, anchor='w')
    x_axes_boxes = []
    y_axes_columns = []
    for x_name, y_name in (("X1", "Y1"), ("X2", "Y2"), ("X3", "Y3")):
        axes_column = Frame(axes_row)
        axes_column.pack(side=LEFT, anchor='n', padx=(5, 40))
        x_axes_boxes.append(make_x_axis_box(axes_column, x_name))
        y_axes_columns.append(make_y_axis_column(axes_column, y_name))
    custom_axes_block.grid_remove()
    row_interface +=1

    # Distance of the third y axis from the second one (both on the right), under the unit of the x axis.
    axes_distance_row = Frame(content_frame)
    axes_distance_row.grid(column=1, row=row_interface, columnspan=20, sticky='w', pady=(8, 1))
    Label(axes_distance_row, text="Second-Third Y Axes (Right) Distance:").pack(side=LEFT, padx=(5, 2))
    second_y_axes_dist = DoubleVar(value=DEFAULT_Y_AXES_DISTANCE)
    second_y_axes_dist_field = Entry(axes_distance_row, textvariable=second_y_axes_dist, width=5)
    second_y_axes_dist_field.pack(side=LEFT, padx=(2, 5))
    balloon_on_focus_out({second_y_axes_dist_field: (second_y_axes_dist, DEFAULT_Y_AXES_DISTANCE)},
                         lambda: y_axes_distance_problem(second_y_axes_dist_field.get()))
    row_interface +=1
    axes_last_row = row_interface - 1

    def update_custom_axes_block(axes_opened):
        """The block of the custom y axes is inside GRAPHIC AXES: it shows only in the custom mode, with
        that block open."""
        if plot_mode.get() == 'custom' and axes_opened:
            custom_axes_block.grid()
        else:
            custom_axes_block.grid_remove()

    def keep_plot_options_by_mode(opened):
        """Opening the PLOT OPTIONS block shows all of its widgets; in the custom mode the frame of the
        options that only the standard plot uses has to stay out."""
        if opened and plot_mode.get() == 'custom':
            plot_options.grid_remove()

    def apply_plot_mode():
        """In the custom mode, take out the options that only the standard plot uses; put them back, as they
        were, in the standard mode. The rows under them go up together, as one block. The custom mode opens
        GRAPHIC AXES, where its y axes are; the standard mode leaves it as it is."""
        if plot_mode.get() == 'standard':
            standard_button.config(font=bold_font)
            custom_button.config(font='TkDefaultFont')
            wavelength_row.pack(anchor='w', after=size_row)
            curves_row.pack(anchor='w', after=wavelength_row)
            plot_options.grid()
            y_limits.pack(side=LEFT, padx=(40, 0))
            custom_axes_block.grid_remove()
        else:
            standard_button.config(font='TkDefaultFont')
            custom_button.config(font=bold_font)
            wavelength_row.pack_forget()
            curves_row.pack_forget()
            # The whole frame: a frame whose rows are all taken out keeps its last size.
            plot_options.grid_remove()
            y_limits.pack_forget()
            axes_block(True)
        # The units follow the mode, unless "Manual Edit" was opened: its units stay (see write_typed_units).
        write_typed_units()

    
    row_interface +=1
    # Small empty row, so the format rows stay close to the plot options.
    Label(content_frame, text = '', font=('TkDefaultFont', 3)).grid(column=0, row=row_interface,padx = 2, pady=0, sticky='e')
    row_interface +=1

    format_first_row = row_interface

    # Title format: font, size, bold, italic and distance to the plot.
    # Like TEXT VALUES: the button of the block and "TITLE:" share the cell of the first column.
    format_cell = Frame(content_frame)
    format_cell.grid(column=0, row=row_interface, padx=2, pady=1, sticky='we')
    format_cell.columnconfigure(1, weight=1)
    format_title = Button(format_cell, relief=FLAT, anchor='w')
    format_title.grid(column=0, row=0, sticky='w')
    format_name = Label(format_cell, text='TITLE:')
    format_name.grid(column=1, row=0, sticky='e', padx=(10, 0))
    # The title options are in one frame, so the row does not depend on the columns of the other rows.
    Label(content_frame, text="Title Font:").grid(column=1, row=row_interface, padx=(5, 2), pady=1, sticky='we')
    title_row = Frame(content_frame)
    title_row.grid(column=2, row=row_interface, pady=1, sticky='w', columnspan=20)
    # The fonts that the plot can use, for the boxes of the title and of the graphic.
    fonts = installed_fonts()
    # Box to choose the font of the title.
    title_font_box = ttk.Combobox(title_row, values=fonts, state='readonly', width=FONT_BOX_WIDTH)
    title_font_box.set(default_font(fonts))
    title_font_box.pack(side=LEFT, padx=(5, 10))

    # Title size field
    Label(title_row, text="Title Font Size:", width=14, anchor='e').pack(side=LEFT, padx=(5, 2))
    size_title = IntVar(value=DEFAULT_TITLE_FONT_SIZE)
    size_title_field = Entry(title_row, textvariable=size_title, width=5)
    size_title_field.pack(side=LEFT, padx=(2, 5))
    balloon_for_font_size(size_title_field, size_title, DEFAULT_TITLE_FONT_SIZE, "Title Font Size", True)

    # button to make the title bold
    title_bold = BooleanVar(value=True)
    Checkbutton(title_row, text="Title Bold", variable=title_bold).pack(side=LEFT)
    # button to make the title italic
    title_italic = BooleanVar(value=False)
    Checkbutton(title_row, text="Title Italic", variable=title_italic).pack(side=LEFT)

    # Distance between the title and the plot.
    Label(title_row, text="Distance Title-Graphic:").pack(side=LEFT, padx=(10, 2))
    title_distance = DoubleVar(value=DEFAULT_TITLE_DISTANCE)
    title_distance_field = Entry(title_row, textvariable=title_distance, width=5)
    title_distance_field.pack(side=LEFT, padx=(2, 5))
    balloon_on_focus_out({title_distance_field: (title_distance, DEFAULT_TITLE_DISTANCE)},
                         lambda: title_distance_problem(title_distance_field.get()))
    row_interface +=1

    # Graphic format: font, size of the axis names and bold, in a frame like the title row.
    Label(content_frame, text = 'GRAPHIC:').grid(column=0, row=row_interface, padx=2, pady=1, sticky='e')
    Label(content_frame, text="Graphic Font:").grid(column=1, row=row_interface, padx=(5, 2), pady=1, sticky='we')

    graphic_row = Frame(content_frame)
    graphic_row.grid(column=2, row=row_interface, pady=1, sticky='w', columnspan=20)
    # Box to choose the font of the texts of the plot.
    graphic_font_box = ttk.Combobox(graphic_row, values=fonts, state='readonly', width=FONT_BOX_WIDTH)
    graphic_font_box.set(default_font(fonts))
    graphic_font_box.pack(side=LEFT, padx=(5, 10))

    # Size of the names of the axes (X and Y).
    Label(graphic_row, text="Label XY Size:", width=14, anchor='e').pack(side=LEFT, padx=(5, 2))
    graphic_font_size = IntVar(value=DEFAULT_GRAPHIC_FONT_SIZE)
    graphic_font_size_field = Entry(graphic_row, textvariable=graphic_font_size, width=5)
    graphic_font_size_field.pack(side=LEFT, padx=(2, 5))
    balloon_for_font_size(graphic_font_size_field, graphic_font_size, DEFAULT_GRAPHIC_FONT_SIZE, "Label XY Size", True)
    # Bold for the texts of the plot.
    graphic_bold = BooleanVar(value=True)
    graphic_bold_opt = Checkbutton(graphic_row, text="Graphic Bold", variable=graphic_bold)
    graphic_bold_opt.pack(side=LEFT)
    row_interface +=1

    # Row below "Graphic Font": size of the numbers of the axes, thickness of the lines and width of the bars.
    # The fields are in the same columns as the ones of the legend row.
    Label(content_frame, text="Ticks Size:").grid(column=1, row=row_interface, padx=(5, 2), pady=1, sticky='e', columnspan=2)
    tick_label_size = DoubleVar(value=DEFAULT_TICKS_SIZE)
    tick_label_size_field = Entry(content_frame, textvariable=tick_label_size, width=5)
    tick_label_size_field.grid(column=3, row=row_interface, padx=(2, 5), pady=1, sticky='w')
    balloon_for_font_size(tick_label_size_field, tick_label_size, DEFAULT_TICKS_SIZE, "Ticks Size", False)

    def write_line_sizes(*_):
        # "Set All Line Sizes To" writes in the table of the folder as soon as it is marked, its size typed or a folder
        # chosen. Unmarked, each curve keeps its size ("Manual Format" changes them one by one).
        line_size_field.config(state=NORMAL if set_line_sizes.get() else DISABLED)
        if set_line_sizes.get():
            fill_line_sizes(folder['table'], line_size.get())

    # Thickness of the lines of all the curves.
    set_line_sizes = BooleanVar(value=False)
    Checkbutton(content_frame, text="Set All Line Sizes To", variable=set_line_sizes, command=write_line_sizes).grid(
        column=4, row=row_interface, padx=(5, 2), pady=1, sticky='e', columnspan=2)
    line_size = StringVar(value=str(DEFAULT_LINE_SIZE))
    line_size.trace_add('write', write_line_sizes)
    line_size_field = Entry(content_frame, textvariable=line_size, width=5, state=DISABLED)
    line_size_field.grid(column=6, row=row_interface, padx=(2, 5), pady=1, sticky='w')
    # The width of the bars is in a frame, so it does not depend on the columns of the other rows.
    bar_width_row = Frame(content_frame)
    bar_width_row.grid(column=7, row=row_interface, pady=1, sticky='w', columnspan=20)
    Label(bar_width_row, text="Bar Width (% X Interval):").pack(side=LEFT, padx=(20, 2))
    cat_bar_width_percent = DoubleVar(value=DEFAULT_BAR_WIDTH)
    cat_bar_width_percent.trace_add('write', lambda *_: type_bar_size(fractions=False))
    cat_bar_width_field = Entry(bar_width_row, textvariable=cat_bar_width_percent, width=5)
    cat_bar_width_field.pack(side=LEFT, padx=(2, 5))
    balloon_on_focus_out({line_size_field: (line_size, DEFAULT_LINE_SIZE)},
                         lambda: line_size_problem(line_size_field.get()))
    row_interface +=1

    # Window to choose how each curve is drawn: its button is alone in the row, in the center.
    Button(content_frame, text="Manual Format", command=lambda: open_manual_format()).grid(
        column=0, row=row_interface, pady=5, columnspan=21)
    row_interface +=1

    
    row_interface +=1

    Label(content_frame, text = 'LEGEND:').grid(column=0, row=row_interface,padx = 2, pady=5, sticky='e')
    Label(content_frame, text="Legend Font Size:").grid(column=1, row=row_interface, padx=(5, 2), pady=1, sticky='e', columnspan=2)
    legend_font_size = IntVar(value=DEFAULT_LEGEND_FONT_SIZE)
    legend_font_size_field = Entry(content_frame, textvariable=legend_font_size, width=5)
    legend_font_size_field.grid(column=3, row=row_interface, padx=(2, 5), pady=1, sticky='w')
    balloon_for_font_size(legend_font_size_field, legend_font_size, DEFAULT_LEGEND_FONT_SIZE, "Legend Font Size", True)

    Label(content_frame, text="Legend Columns:").grid(column=4, row=row_interface, padx=(5, 2), pady=1, sticky='e', columnspan=2)
    legcol = IntVar(value=DEFAULT_LEGEND_COLUMNS)
    legcol_field = Entry(content_frame, textvariable=legcol, width=5)
    legcol_field.grid(column=6, row=row_interface, padx=(2, 5), pady=1, sticky='w')
    balloon_on_focus_out({legcol_field: (legcol, DEFAULT_LEGEND_COLUMNS)},
                         lambda: legend_columns_problem(legcol_field.get()))


    row_interface +=1

    row_interface +=1
    format_last_row = row_interface - 1
    bars_first_row = row_interface

    # Empty row that separates the blocks.
    Label(content_frame, text = '').grid(column=0, row=row_interface,padx = 2, pady=10, sticky='e')

    # Height and opacity of the bars of the categorical values (their width is in FORMAT), in one frame,
    # so their texts are not cut by the columns of the other rows.
    # Centered in the row, like the fields beside it (the empty row above makes the row taller).
    # The button of the block and "MARKS:" share the cell of the first column: the button on the left and
    # "MARKS:" at the right edge, where "GRAPHIC:", "LEGEND:" and "LABELS:" also end.
    bars_cell = Frame(content_frame)
    bars_cell.grid(column=0, row=row_interface, padx=2, pady=(10, 2), sticky='we')
    bars_cell.columnconfigure(1, weight=1)
    bars_title = Button(bars_cell, relief=FLAT, anchor='w')
    bars_title.grid(column=0, row=0, sticky='w')
    bars_name = Label(bars_cell, text='MARKS:')
    bars_name.grid(column=1, row=0, sticky='e', padx=(10, 0))
    frac_bars = Frame(content_frame)
    frac_bars.grid(column=1, row=row_interface, pady=1, sticky='w', columnspan=20)
    # First row: the bars of all the categorical values (all the fractions).
    # The space at the left of the two texts puts their fields right above the ones of LABELS.
    Label(frac_bars, text="Height (Y %):").grid(column=0, row=0, padx=(77, 2), pady=1, sticky='e')
    cat_bar_height_percent = DoubleVar(value=DEFAULT_BAR_HEIGHT)
    cat_bar_height_field = Entry(frac_bars, textvariable=cat_bar_height_percent, width=5)
    cat_bar_height_field.grid(column=1, row=0, padx=(2, 5), pady=1, sticky='w')

    Label(frac_bars, text="Opacity (%):").grid(column=2, row=0, padx=(92, 2), pady=1, sticky='e')
    cat_bar_opacity_percent = DoubleVar(value=DEFAULT_BAR_OPACITY)
    cat_bar_opacity_field = Entry(frac_bars, textvariable=cat_bar_opacity_percent, width=5)
    cat_bar_opacity_field.grid(column=3, row=0, padx=(2, 5), pady=1, sticky='w')

    row_interface +=1
    # Empty row that separates the blocks.
    Label(content_frame, text = '').grid(column=0, row=row_interface,padx = 2, pady=20, sticky='e')

    # Size and position of the names of the fractions, in one frame,
    # so their texts are not cut by the columns of the other rows.
    Label(content_frame, text = 'LABELS:').grid(column=0, row=row_interface, padx=2, pady=1, sticky='ne')
    frac_labels = Frame(content_frame)
    # At the top of the row, like the title, so the title stays at the height of the first row of fields.
    frac_labels.grid(column=1, row=row_interface, pady=1, sticky='nw', columnspan=20)
    # Largest size of the names of the categorical values (the fractions).
    Label(frac_labels, text="Name Size:").grid(column=0, row=0, padx=(5, 2), pady=1, sticky='e')
    cat_label_size = DoubleVar(value=DEFAULT_NAME_LABEL_SIZE)
    cat_label_size_field = Entry(frac_labels, textvariable=cat_label_size, width=5)
    cat_label_size_field.grid(column=1, row=0, padx=(2, 5), pady=1, sticky='w')
    balloon_for_font_size(cat_label_size_field, cat_label_size, DEFAULT_NAME_LABEL_SIZE, "Name Label Size", False)

    Label(frac_labels, text="Name Size (% X Interval):").grid(column=2, row=0, padx=(25, 2), pady=1, sticky='e')
    cat_label_size_percent = DoubleVar(value=DEFAULT_LABEL_SIZE_PERCENT)
    cat_label_size_percent_field = Entry(frac_labels, textvariable=cat_label_size_percent, width=5)
    cat_label_size_percent_field.grid(column=3, row=0, padx=(2, 5), pady=1, sticky='w')

    Label(frac_labels, text="Name Distance (% Mark Height):").grid(column=4, row=0, padx=(25, 2), pady=1, sticky='e')
    cat_label_distance_percent = DoubleVar(value=DEFAULT_LABEL_DISTANCE)
    cat_label_distance_field = Entry(frac_labels, textvariable=cat_label_distance_percent, width=5)
    cat_label_distance_field.grid(column=5, row=0, padx=(2, 5), pady=1, sticky='w')

    Label(frac_labels, text="Name Height Oscillate (%):").grid(column=0, row=1, padx=(5, 2), pady=1, sticky='e')
    cat_label_height_offset_percent = DoubleVar(value=DEFAULT_LABEL_OSCILLATE)
    cat_label_oscillate_field = Entry(frac_labels, textvariable=cat_label_height_offset_percent, width=5)
    cat_label_oscillate_field.grid(column=1, row=1, padx=(2, 5), pady=1, sticky='w')

    Label(frac_labels, text="Name Position (%):").grid(column=2, row=1, padx=(25, 2), pady=1, sticky='e')
    cat_label_center_percent = DoubleVar(value=DEFAULT_LABEL_POSITION)
    cat_label_position_field = Entry(frac_labels, textvariable=cat_label_center_percent, width=5)
    cat_label_position_field.grid(column=3, row=1, padx=(2, 5), pady=1, sticky='w')

    # The percentages of the bars (of the selected fractions, of FORMAT, of TEXT VALUES and of the names of the fractions) are
    # checked together, in the order of BAR_PERCENT_FIELDS: the fields, each with its variable and default value.
    bar_percent_fields = [
        (selected_bar_size_field, percBar_width_selec_frac, DEFAULT_SELECTED_BAR_SIZE),
        (selected_bar_height_field, percBar_height_selec_frac, DEFAULT_SELECTED_BAR_HEIGHT),
        (selected_bar_opacity_field, bar_select_inten, DEFAULT_SELECTED_BAR_OPACITY),
        (cat_bar_width_field, cat_bar_width_percent, DEFAULT_BAR_WIDTH),
        (cat_bar_height_field, cat_bar_height_percent, DEFAULT_BAR_HEIGHT),
        (cat_bar_opacity_field, cat_bar_opacity_percent, DEFAULT_BAR_OPACITY),
        (cat_label_size_percent_field, cat_label_size_percent, DEFAULT_LABEL_SIZE_PERCENT),
        (cat_label_distance_field, cat_label_distance_percent, DEFAULT_LABEL_DISTANCE),
        (cat_label_oscillate_field, cat_label_height_offset_percent, DEFAULT_LABEL_OSCILLATE),
        (cat_label_position_field, cat_label_center_percent, DEFAULT_LABEL_POSITION)]

    def bar_percent_problem():
        return bars_problem([field.get() for field, _, _ in bar_percent_fields])

    balloon_on_focus_out({field: (variable, default) for field, variable, default in bar_percent_fields},
                         bar_percent_problem)

    row_interface +=1
    bars_last_row = row_interface - 1

    def make_collapsible(title_button, title, first_row, last_row, keep=(), also_hide=(), on_change=None):
        """Make title_button open and close a block: it shows or hides everything on the rows first_row to
        last_row of the window, but the button itself and the widgets in keep, and also the widgets in
        also_hide (that are inside one of the kept ones). on_change, if given, is called with True or False
        each time the block opens or closes. The block starts closed.
        Returns the function that opens it (show(True)) or closes it (show(False))."""
        widgets = [widget for widget in content_frame.grid_slaves()
                   if first_row <= int(widget.grid_info()['row']) <= last_row
                   and widget is not title_button and widget not in keep] + list(also_hide)

        def show(opened):
            for widget in widgets:
                if opened:
                    widget.grid()
                else:
                    widget.grid_remove()
            title_button.config(text=f"{'▼' if opened else '▶'} {title}", command=lambda: show(not opened))
            if on_change:
                on_change(opened)

        show(False)
        return show

    # The custom y axes are inside GRAPHIC AXES (update_custom_axes_block shows or hides them with it).
    plot_options_block = make_collapsible(plot_title, "PLOT OPTIONS", plot_first_row, plot_last_row,
                                          on_change=keep_plot_options_by_mode)
    axes_block = make_collapsible(axes_title, "GRAPHIC AXES", axes_first_row, axes_last_row,
                                  on_change=update_custom_axes_block)
    blocks = [plot_options_block, axes_block,
              make_collapsible(format_title, "FORMAT", format_first_row, format_last_row,
                               keep=(format_cell,), also_hide=(format_name,)),
              make_collapsible(bars_title, "TEXT VALUES", bars_first_row, bars_last_row,
                               keep=(bars_cell,), also_hide=(bars_name,))]

    def get_parameters():
        if folders_missing(source_chosen.get(), destination_chosen.get()):
            messagebox.showwarning("No folder", "Choose the Source and Destination folders")
            return
        size_problem = figure_size_problem(dpi_field.get(), fig_width_cm_field.get(), fig_height_cm_field.get())
        if size_problem:
            messagebox.showwarning("Figure size", size_problem)
            return
        percent_bars_problem = bar_percent_problem()
        if percent_bars_problem:
            messagebox.showwarning("Bars", percent_bars_problem)
            return
        limits_problem = number_problem([("X min", x_min_user_field.get()), ("X max", x_max_user_field.get()),
                                         ("Y min", y_min_user_field.get()), ("Y max", y_max_user_field.get())])
        if limits_problem:
            messagebox.showwarning("Axis limits", limits_problem)
            return
        # The Y limits of this row are used only in the standard mode.
        typed_axes = [("X", x_min_aut.get(), x_min_user_field.get(), x_max_aut.get(), x_max_user_field.get())]
        if plot_mode.get() == 'standard':
            typed_axes.append(("Y", y_min_aut.get(), y_min_user_field.get(), y_max_aut.get(), y_max_user_field.get()))
        order_problem = limits_order_problem(typed_axes)
        if order_problem:
            messagebox.showwarning("Axis limits", order_problem)
            return
        distance_problem = y_axes_distance_problem(second_y_axes_dist_field.get())
        if distance_problem:
            messagebox.showwarning("Y axes distance", distance_problem)
            return
        font_problem = font_sizes_problem([
            ("Title Font Size", size_title_field.get(), True), ("Label XY Size", graphic_font_size_field.get(), True),
            ("Ticks Size", tick_label_size_field.get(), False), ("Legend Font Size", legend_font_size_field.get(), True),
            ("Name Label Size", cat_label_size_field.get(), False)])
        if font_problem:
            messagebox.showwarning("Font sizes", font_problem)
            return
        title_problem = title_distance_problem(title_distance_field.get())
        if title_problem:
            messagebox.showwarning("Title distance", title_problem)
            return
        line_problem = line_size_problem(line_size.get()) if set_line_sizes.get() else None
        if line_problem:
            messagebox.showwarning("Line size", line_problem)
            return
        legend_problem = legend_columns_problem(legcol_field.get())
        if legend_problem:
            messagebox.showwarning("Legend columns", legend_problem)
            return
        if not fraction_names_aut.get():  # the typed list is used only with "Selected:"
            fractions_problem = selected_fractions_problem(fraction_names_field.get())
            if fractions_problem:
                messagebox.showwarning("Selected fractions", fractions_problem)
                return
        parameters = {}
        source_dir = source_dir_var.get()

        destination_dir = destination_dir_var.get()

        parameters['plot_pdf']=plot_pdf.get()

        parameters['plot_png']=plot_png.get()

        parameters['plot_resolution']=plot_resolution.get()

        parameters['fig_width_cm']=float(fig_width_cm_field.get())
        parameters['fig_height_cm']=float(fig_height_cm_field.get())

        # The custom mode plots only the curves chosen for Y1, Y2 and Y3; the options of the standard plot are not used.
        custom = plot_mode.get() == 'custom'
        if custom:
            y_limits_problem = number_problem(
                [(f"Y{number} {limit}", y_axis['limit_fields'][limit].get())
                 for number, y_axis in enumerate(y_axes_columns, start=1) for limit in ('min', 'max')])
            if y_limits_problem:
                messagebox.showwarning("Y axes limits", y_limits_problem)
                return
            y_order_problem = limits_order_problem(
                [(f"Y{number}", y_axis['limits']['min'][0].get(), y_axis['limit_fields']['min'].get(),
                  y_axis['limits']['max'][0].get(), y_axis['limit_fields']['max'].get())
                 for number, y_axis in enumerate(y_axes_columns, start=1)])
            if y_order_problem:
                messagebox.showwarning("Y axes limits", y_order_problem)
                return
        # The columns of X1, X2 and X3 are in the table, for each file (user_x1...): only if each one has any.
        x_chosen = [bool(folder['table'][f"user_x{number}"].astype(bool).any()) for number in (1, 2, 3)]
        y_axes_values = [y_axis_values(y_axis) for y_axis in y_axes_columns] if custom else []
        custom_parameters, custom_problem = custom_axes_settings(
            custom, y_axes_values, free_x=free_x.get(), x_chosen=x_chosen)
        if custom_problem:
            messagebox.showwarning("Nothing to plot", custom_problem[0].upper() + custom_problem[1:])
            return
        parameters.update(custom_parameters)

        parameters['wavelengths'] = plotted_wavelengths(pick_wavelengths.get(), chosen_wavelengths)
        parameters['all_wavelengths']=all_wavelengths.get()
        if not custom and nothing_to_plot(folder['table']):
            messagebox.showwarning("Nothing to plot", "Choose a wavelength, Plot All Unique UV or another curve")
            return

        x_unit_parameters, x_unit_problem, x_unit_notes = x_unit_settings(
            detected_x_units_box.get(), correct_all_x_units.get(), correct_all_x_units_text.get(),
            conversion_on.get(), convert_to_text.get(), conversion_factor_text.get())
        if x_unit_problem:
            messagebox.showwarning("X unit", x_unit_problem[0].upper() + x_unit_problem[1:])
            return
        parameters.update(x_unit_parameters)
        if correct_all_x_units.get():
            # Shows in the field the unit that is used (the default one, if the field was empty).
            correct_all_x_units_text.set(x_unit_parameters['x_unit'])

        parameters['plot_grad']=plot_grad.get()
        parameters['plot_cond']=plot_cond.get()
        parameters['plot_frac']=plot_frac.get()
        parameters['plot_frac_names']=plot_frac_names.get()
        parameters['raw_col_names']=raw_col_names.get()

        parameters['second_y_axis_distance']=second_y_axes_dist.get()

        parameters['lang']=lang.get()


        parameters['selected_fractions']= fraction_names_user.get()
        parameters['fraction_names_auto']=fraction_names_aut.get()
        parameters['only_selected_frac_bars']=only_selected_frac_bars.get()
        parameters['emphasize_selected_frac_bars']=emphasize_selected_frac_bars.get()


        # Title settings.
        parameters['title_font']=title_font_box.get()

        parameters['title_size']=size_title.get()

        parameters['title_weight'] = 'bold' if title_bold.get() else 'normal'
        parameters['title_style'] = 'italic' if title_italic.get() else 'normal'
        parameters['title_distance']= title_distance.get()

        # Settings of the texts of the plot.
        parameters['font_size']=graphic_font_size.get()

        parameters['font']=graphic_font_box.get()

        parameters['font_weight'] = 'bold' if graphic_bold.get() else 'normal'

        # Legend settings.
        parameters['legend_columns']=legcol.get()
        parameters['legend_font_size']=legend_font_size.get()
        


        parameters['x_min_auto'] = x_min_aut.get()
        parameters['xmin'] = x_min_user.get()
        parameters['x_max_auto'] = x_max_aut.get()
        parameters['xmax']= x_max_user.get()

        parameters['y_min_auto'] = y_min_aut.get()
        parameters['ymin']=y_min_user.get()
        parameters['y_max_auto'] = y_max_aut.get()
        parameters['ymax']=y_max_user.get()


        # Sizes of the categorical names and of the numbers of the axes, and the bars.
        # The values typed in % are sent as 0 to 1.
        parameters['cat_label_size'] = cat_label_size.get()
        parameters['tick_label_size'] = tick_label_size.get()

        parameters['cat_bar_width'] = cat_bar_width_percent.get()/100

        parameters['cat_bar_height'] = cat_bar_height_percent.get()/100


        parameters['selected_bar_height'] = percBar_height_selec_frac.get()/100

        parameters['cat_label_distance'] = cat_label_distance_percent.get()/100

        parameters['cat_label_size_ratio'] = cat_label_size_percent.get()/100

        parameters['cat_label_height_offset'] = cat_label_height_offset_percent.get()/100

        parameters['cat_label_center'] = cat_label_center_percent.get()/100

        parameters['cat_bar_opacity'] = cat_bar_opacity_percent.get()/100

        parameters['selected_bar_opacity'] = bar_select_inten.get()/100

        
        # The plot needs the rows of the mode: every column with the free x axis, only the curves with the others. The
        # PLOT changes nothing in the table: the units and the names were written when the boxes were changed
        # (write_x_units, write_typed_units).
        table = folder['table'] if custom and free_x.get() else curves_of(folder['table'])
        failures, warnings = check_and_process_files_to_plot(PlotConfig(**parameters),source_dir, destination_dir,
                                                             table)
        # The notes about the x unit come first in the warnings of the report.
        warnings = [("X unit", note) for note in x_unit_notes] + warnings
        text = report_text(failures, warnings)
        if text:
            show_report(text)

    # PLOT button: reads the window and plots every file of the Source folder.
    plot_button = Button(content_frame, text="PLOT", command=get_parameters)
    
    plot_button.grid(column=1, row=row_interface, columnspan=20)
    row_interface +=1


    # The first three columns grow when there is extra width.
    for i in range(3):
        content_frame.grid_columnconfigure(i, weight=1)

    # The size of the content, to size the window (the scroll area follows it, see the <Configure> above).
    # It is measured with the blocks open, so the window has its full width and it stays the same when
    # they open or close; they are closed again right after.
    for show in blocks:
        show(True)
    content_frame.update_idletasks()
    # The window is as wide as its content (and the vertical scroll bar), up to the width of the screen.
    window_width = content_frame.winfo_reqwidth() + scrollbar_y.winfo_reqwidth()
    window_height = 500  # pixels: enough for what is open at the start; the scroll bar shows the rest
    main_window.geometry(f"{min(window_width, main_window.winfo_screenwidth())}x"
                         f"{min(window_height, main_window.winfo_screenheight())}")
    # Every column keeps the width it has with all the blocks open, so opening or closing a block does not
    # move the rest of the window sideways.
    for column in range(content_frame.grid_size()[0]):
        content_frame.columnconfigure(column, minsize=content_frame.grid_bbox(column, 0)[2])
    for show in blocks:
        show(False)
    plot_options_block(True)  # PLOT OPTIONS is the only block that starts open

    # The content grows with the window.
    main_window.grid_rowconfigure(0, weight=1)
    main_window.grid_columnconfigure(0, weight=200)
    main_frame.grid_rowconfigure(0, weight=1)
    main_frame.grid_columnconfigure(0, weight=1)

    # Open the window and wait for the user.
    main_window.mainloop()


def main():
    create_interface()


if __name__ == "__main__":
    main()

