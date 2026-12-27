"""What the windows calculate and check, with no window: the texts, the problems of the typed values and the table of
the folder."""
import io
import math
from typing import NamedTuple

import pandas as pd
from matplotlib import font_manager
from matplotlib.figure import Figure

from config import PlotConfig
from plotting import curve_axes, fraction_name, LINE_STYLES, parse_selected_fractions, settings_problem
from reader import (COLUMN, column_key, CURVE, curves_of, drawing_of_kind, ImportOptions, NO_UNIT, own_x_columns,
                    sort_units, table_full_name)

# What the button of a list (the wavelengths, the curves of a y axis) shows when nothing is marked.
NO_CHOICE = '—'
# Text after the first marked item, on the button that opens a list: none, one, or more marked.
SELECT_HERE_TEXT = 'Select here ▼'
SELECT_MORE_TEXT = 'Select more ▼'
SELECTED_MORE_TEXT = 'Selected +{} ▼'
# The longest name (in characters) shown on the button that opens a list.
CHOICE_NAME_MAX = 26
# What the "Plot Only With X in" box shows when the files have no unit (and its last option, to plot only the curves
# with no unit), and the field of "Correct All X Units To" while its button is off.
NO_X_UNIT = '—'
# Wavelength marked by default: the first of these found in the files, else the lowest wavelength.
PREFERRED_WAVELENGTHS = ('280', '220', '254')
# Font of the title and of the graphic when the window opens: the one of the plot settings (Arial).
DEFAULT_FONT = PlotConfig().font
# Inches in one centimeter (the same value the plot uses), and the range accepted for the image in pixels.
CM_TO_INCH = 0.3937
# The largest and smallest values accepted in the fields: the bars (%), the distances and the lines (points), the
# columns of the legend, the font sizes (points) and the image (pixels).
MAX_BAR_PERCENT = 1000
MAX_Y_AXES_DISTANCE = 300
MAX_LEGEND_COLUMNS = 7
MAX_LINE_SIZE = 20
MAX_TITLE_DISTANCE = 300
MIN_FONT_SIZE = 1
MAX_FONT_SIZE = 72
MIN_FIGURE_PIXELS = 100 * 100
MAX_FIGURE_PIXELS = 100_000_000
# The columns of the table with the y axes of each curve.
Y_AXES = ["user_y1", "user_y2", "user_y3"]
# Unit of each kind of curve (user_kind) with "Use File Units" off, whatever the unit of its file.
FIXED_UNITS = {"UV": "mAU", "Cond": "mS/cm", "Conc": "%", "Fraction": "num"}
# "Manual Edit": the columns of the table that it edits after the name (see edit_columns), in the order of the window, and
# their titles; the text of a cell whose value is not the same in every file; and the kinds of the list (text ->
# user_kind), "—" for no kind. A curve with no kind or "UV_extra" shows an empty cell.
EDIT_COLUMNS = {"user_x_unit": "X Unit", "user_unit": "Y Unit", "user_kind": "Signal", "user_data_type": "Type",
                "user_wavelength": "nm", "user_selected_fractions": "Values/Fractions"}
AS_IN_FILES = "As in Files"
# "Obs" of "Manual Edit" by curve, when the problems of the curve are not the same in all its files.
DIFFERENT_ISSUES = "Different issues by file"
# Width and height (pixels) of the samples of the lines and of the points in "Manual Format".
STYLE_SAMPLE_SIZE = (80, 16)
# What the color field shows for a curve with the automatic color of the plot ("" in the table).
AUTO_COLOR = "Auto"
EDIT_KINDS = {NO_CHOICE: "", "Fraction": "Fraction", "Gradient": "Conc", "UV": "UV", "Conductivity": "Cond"}
# The types of the lists of "Manual Edit" and "Manual Format" (text -> user_data_type).
EDIT_DATA_TYPES = {"Numeric": "numeric", "Text": "categorical"}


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


def table_x_units(table):
    """Units of the "Plot Only With X in" box: the user_x_unit of the curves of the table of the folder (see
    scan_folder), so a unit corrected by "Manual Edit" or "Correct All X Units To" is in it, each one once, as
    sort_units gives them, with NO_X_UNIT always last, to plot only the curves with no unit (NO_UNIT), e.g.
    ["ml", "min", "—"]. No curve with a unit: an empty list."""
    units = sort_units(set(curves_of(table)["user_x_unit"]) - {"", NO_UNIT})
    return units + [NO_X_UNIT] if units else []


def kept_x_unit(chosen, units):
    """Unit shown in the "Plot Only With X in" box when its list is made again: the chosen one while it is in the units,
    else the first one; NO_X_UNIT if there is no unit."""
    if chosen in units:
        return chosen
    return units[0] if units else NO_X_UNIT


def x_unit_settings(detected_unit, correct_all_checked, correct_all_text, convert_checked, convert_to_text,
                    factor_text):
    """Parameters of the x unit for the PlotConfig, from what the window shows: (parameters, problem, notes).

    The unit is the one typed in the field of "Correct All X Units To" when its button is marked (it replaces
    the unit of the files in the table: see fill_x_units), else the one of the "Plot Only With X in" box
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
    """Wavelengths marked when the Source folder is chosen: only the first of PREFERRED_WAVELENGTHS in it, else its
    lowest one, e.g. ['280']; none if the folder has no wavelength."""
    preferred = [wavelength for wavelength in PREFERRED_WAVELENGTHS if wavelength in wavelengths]
    return (preferred or sorted(wavelengths, key=int))[:1]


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


def custom_axes_settings(free_x, y_axes):
    """Parameters of the y axes and of the free x axis for the PlotConfig, from what the window shows: (parameters,
    problem).

    free_x: "Any Columns as X or Y" is on. y_axes are Y1, Y2 and Y3, each a dict with chosen (the curves),
    has_x (they have an x column) and limits ({"min": (auto, value), "max": (auto, value)}). The curves, their x columns, the typed unit and the type are not
    sent: they are in the table of the folder (user_y1..., user_x_column, fill_typed_units, fill_axis_types). problem is
    the reason why the plot cannot go on, or None.
    """
    parameters = {"custom_y_axes": free_x, "free_x": free_x}
    for number, axis in enumerate(y_axes, start=1):
        for limit in ("min", "max"):
            auto, value = axis["limits"][limit]
            parameters[f"y{number}_{limit}_auto"] = auto
            parameters[f"y{number}_{limit}"] = value
    if not free_x:
        return parameters, None
    if not any(axis["chosen"] for axis in y_axes):
        return parameters, "choose a column for Y1, Y2 or Y3"
    for number, axis in enumerate(y_axes, start=1):
        if axis["chosen"] and not axis["has_x"]:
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
    not count: every row is drawn as its kind (user_kind), or as text if the file has text in it (data_type; see
    drawing_of_kind). Then the rows in each y axis (user_y1,
    user_y2, user_y3) of type "cat" ("Text Values") are categorical, drawn as bars. y_axes are Y1, Y2 and Y3, with
    their type ("num" or "cat")."""
    free = ~table["user_formatted"].astype(bool)
    has_text = (table["data_type"] == "categorical") & (table["kind"] != "Fraction")
    drawings = [drawing_of_kind(kind, text) for kind, text in zip(table["user_kind"], has_text)]
    data_types = pd.Series([data_type for data_type, _ in drawings], index=table.index, dtype=object)
    draw_as = pd.Series([draw_as for _, draw_as in drawings], index=table.index, dtype=object)
    for number, axis in enumerate(y_axes, start=1):
        if axis["type"] == "cat":
            in_axis = table[f"user_y{number}"].astype(bool)
            data_types[in_axis], draw_as[in_axis] = "categorical", "bar"
    table["user_data_type"] = data_types.where(free, table["user_data_type"])
    points = table["user_draw_as"] == "point"
    table["user_draw_as"] = draw_as.where(free, table["user_draw_as"])
    give_default_sizes(table, points & (table["user_draw_as"] != "point"))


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
    if column == "user_draw_as" or (column, value) == ("user_data_type", "numeric"):
        give_default_sizes(table, rows)
    if column == "user_bar_size":
        table.loc[rows, "user_bar_sized"] = True


def default_size(drawing, unit):
    """The default size of a drawing (user_draw_as) in the unit, the same as in "Mark Selected Format"."""
    return SELECTED_SIZE_UNITS[SIZE_OF_DRAWING[drawing]][2][unit]


def give_default_sizes(table, rows):
    """The rows (their index, or True or False for each one) got another drawing: the size of their line or points is the
    default one, and so is the one of their bars if it was in points."""
    chosen = table.loc[rows]
    table.loc[chosen.index, ["user_line_size", "user_line_unit"]] = [default_size("line", "pt"), "pt"]
    table.loc[chosen.index[chosen["user_draw_as"] == "point"], "user_line_size"] = default_size("point", "pt")
    table.loc[chosen.index[chosen["user_bar_unit"] == "pt"], ["user_bar_size", "user_bar_unit"]] = [
        default_size("bar", "%"), "%"]


def has_size_units(table, rows):
    """True if the user can choose the unit of the size of the rows (their index) of a curve: only of the fractions, as
    the % is of their x interval."""
    chosen = table.loc[rows]
    return bool(((chosen["user_kind"] == "Fraction") & (chosen["user_data_type"] == "categorical")).all())


def size_unit(table, rows):
    """The unit of the size of the rows (their index) of a curve, "pt" or "%" (see size_column); "" with no size, and
    AS_IN_FILES if it is not the same in all of them."""
    column = size_column(table, rows)
    if column is None:
        return ""
    units = table.loc[rows, column.replace("_size", "_unit")].unique()
    return units[0] if len(units) == 1 else AS_IN_FILES


def set_size_unit(table, rows, unit):
    """Write the unit chosen in "Manual Format" for the size of the rows (their index) of a curve, and the default size
    of the unit, the same as in "Mark Selected Format"."""
    column = size_column(table, rows)
    table.loc[rows, column.replace("_size", "_unit")] = unit
    set_drawing(table, rows, column, default_size(table.at[rows[0], "user_draw_as"], unit))


def curve_size_problem(table, rows, text):
    """Reason why the size typed in "Manual Format" for the rows (their index) of a curve is not accepted, or None."""
    in_points = size_column(table, rows) != "user_bar_size" and size_unit(table, rows) == "pt"
    return (line_size_problem if in_points else bar_size_problem)(text)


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


def fill_bar_sizes(table, text):
    """Write in the table of the folder the size typed in "Bar Width" (FORMAT) as the user_bar_size of the curves that
    did not get one in "Manual Format" (user_bar_sized). A text that is not a size, e.g. while the user is typing,
    changes nothing."""
    if bar_size_problem(text) is None:
        sized = table["user_bar_sized"].astype(bool)
        table["user_bar_size"] = table["user_bar_size"].where(sized, float(text))
        table["user_bar_unit"] = table["user_bar_unit"].where(sized, "%")


def text_rows(table, fractions):
    """Which rows of the table (True or False, one for each) are the curves of text of a block: the fractions
    (FRACTIONS), or with fractions False the other ones (TEXT VALUES)."""
    return (table["user_data_type"] == "categorical") & ((table["user_kind"] == "Fraction") == fractions)


def fill_selected_fractions(table, text, fractions=True):
    """Write in the table of the folder the values typed in "Selected Fractions" or, with fractions False, in "Selected
    Values" (user_selected_fractions), only in the curves of the block (see text_rows), in all the files. AS_IN_FILES
    changes nothing: each curve has its own (see selected_fractions_text)."""
    if text != AS_IN_FILES:
        table.loc[text_rows(table, fractions), "user_selected_fractions"] = text


def fill_new_fractions(old_table, table, text, fractions=True):
    """Give the selected values of a block of the main window (text) to the curves that came to it (see text_rows;
    old_table: the table before) and have none. The other ones keep theirs, also with none (""); the curves of numbers
    have none."""
    table.loc[table["user_data_type"] != "categorical", "user_selected_fractions"] = ""
    became = text_rows(table, fractions) & ~text_rows(old_table, fractions)
    if text != AS_IN_FILES:
        table.loc[became & (table["user_selected_fractions"] == ""), "user_selected_fractions"] = text


def selected_fractions_text(table, fractions=True):
    """What "Selected Fractions" or, with fractions False, "Selected Values" shows after "Manual Edit": the selected
    values of the curves of the block (see text_rows), or AS_IN_FILES if they are not the same in all of them; None with
    no curve."""
    texts = table.loc[text_rows(table, fractions), "user_selected_fractions"].unique()
    if len(texts) == 0:
        return None
    return texts[0] if len(texts) == 1 else AS_IN_FILES


# "Import Options": the separators and the encodings of the window, with their values in ImportOptions.
SEPARATORS = {"Automatic": None, "Tab": "\t", "Comma": ",", "Semicolon": ";", "Space": " "}
ENCODINGS = {"Automatic": None, "UTF-8": "utf-8-sig", "UTF-16": "utf-16", "Latin-1": "latin-1"}


def import_options(header, separator, encoding):
    """(ImportOptions, problem) from what "Import Options" has: the header lines ("" for automatic), the separator (one
    of SEPARATORS, or the character typed) and the encoding (one of ENCODINGS). problem is None if all is fine."""
    problem = range_problem([("Header lines", header, 0, 1000, True, True)]) if header else None
    separator = SEPARATORS.get(separator, separator)
    if separator is not None and (len(separator) != 1 or separator.isalnum() or separator in '"\'.+-'):
        problem = problem or "Separator must be one character that is not in the names or in the numbers"
    if problem:
        return None, problem
    return ImportOptions(int(float(header)) if header else None, separator, ENCODINGS[encoding]), None


def folder_fractions(table, data):
    """The values of every curve of text (user_data_type) of the table of the folder, e.g. the names of the fractions,
    each one once, in the order of the files. data has the values of the files (see scan_folder)."""
    curves = table[table["user_data_type"] == "categorical"]
    names = [fraction_name(value) for file, column in zip(curves["file"], curves["column_id"])
             for value in data[file][column].dropna()]
    return list(dict.fromkeys(names))


def fractions_list_problem(names, fractions=True):
    """Reason why "Pick Fractions" or, with fractions False, "Pick Values" cannot show the names, or None."""
    if not names:
        return f"No {'fractions' if fractions else 'values'} found in the files of the Source folder"
    return None


def fill_line_sizes(table, text):
    """Give every curve of the table the line size typed in "Set All Line Sizes To" (user_line_size). A text that is
    not a size (see line_size_problem), e.g. while the user is typing, changes nothing."""
    if line_size_problem(text) is None:
        table["user_line_size"] = float(text)
        table["user_line_unit"] = "pt"


def drawing_text(table, rows, column):
    """Text of a field of "Manual Format" for the rows (their index): the value of the column (one of FORMAT_COLUMNS,
    or a user_full_name) if it is the same in all of them, else AS_IN_FILES."""
    values = table.loc[rows, column].unique()
    if len(values) > 1:
        return AS_IN_FILES
    if column == "user_color":
        return values[0] or AUTO_COLOR
    if column == "user_data_type":
        return next(text for text, value in EDIT_DATA_TYPES.items() if value == values[0])
    if column in ("user_line_style", "user_marker", f"user_full_name{CURVE}", f"user_full_name{COLUMN}"):
        return values[0]
    return f"{values[0]:g}" if column.endswith("_size") else values[0].capitalize()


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


def fill_default_axes(table):
    """Mark in the table of the folder (user_y1...) the y axes that the standard plot gives to the curves that are on
    (user_enabled) and in no axis, in each file (see curve_axes). Until the user changes the axes, the main window only
    does it in a copy, to show them: so the plot still chooses them by itself."""
    curves = curves_of(table)
    for _, rows in curves[curves["user_enabled"].astype(bool)].groupby("file"):
        axes = curve_axes(rows)
        for index, column in rows["column_id"].items():
            for number in axes[column]:
                table.loc[index, f"user_y{number}"] = True


def mark_axis(table, rows, number, on, free_x=False):
    """A click on the y axis number (1, 2 or 3) of the rows (True or False, one for each) of the table: on, they are in the
    axis and on (user_enabled), and the ones that were off only in it; off, they leave it, and the ones left in no axis
    are off, but with the free x axis (free_x) not the x columns of the others (see turn_off_unused)."""
    rows = pd.Series(list(rows), index=table.index, dtype=bool)
    if on:
        turn_on(table, rows)
        table.loc[rows, f"user_y{number}"] = True
    else:
        table.loc[rows, f"user_y{number}"] = False
        if free_x:
            turn_off_unused(table, rows)
        else:
            table.loc[rows & ~in_y_axis(table), "user_enabled"] = False


def in_y_axis(table):
    """Which rows of the table (True or False, one for each) are in a y axis."""
    return table[Y_AXES].astype(bool).any(axis=1)


def turn_on(table, rows):
    """Turn on (user_enabled) the rows of the table; the ones that were off are in no y axis."""
    table.loc[rows & ~table["user_enabled"].astype(bool), Y_AXES] = False
    table.loc[rows, "user_enabled"] = True


def turn_off_unused(table, rows):
    """Turn off (user_enabled) the rows of the table that are in no y axis and are not the x column of a curve."""
    table.loc[rows & ~in_y_axis(table) & ~used_as_x(table), "user_enabled"] = False


def used_as_x(table):
    """Which rows of the table (True or False, one for each) are the x column (user_x_column) of a column that is on and in
    a y axis, in the same file."""
    drawn = table[table["user_enabled"].astype(bool) & in_y_axis(table)]
    x_columns = set(zip(drawn["file"], drawn["user_x_column"]))
    return pd.Series([column in x_columns for column in zip(table["file"], table["column_id"])], index=table.index,
                     dtype=bool)


def turn_on_x(table):
    """Turn on the x columns of the columns that are on and in a y axis: without them, they are not plotted."""
    turn_on(table, used_as_x(table))


def start_free_x(table):
    """The free x axis starts with the curves in the y axes that they have in the plot (see fill_default_axes), each one
    with the x column chosen for it (user_x_column), or the one of its file if it has none."""
    fill_default_axes(table)
    use_own_x(table, table["user_enabled"].astype(bool) & in_y_axis(table) & (table["user_x_column"] == ""))
    turn_on_x(table)


def x_groups(table):
    """The group of each x column of the free x axis: (file, column_id) of the x column -> the index of the rows of the
    table that have it as their x column (user_x_column)."""
    groups = {}
    for index, file, x_column in zip(table.index, table["file"], table["user_x_column"]):
        if x_column:
            groups.setdefault((file, x_column), []).append(index)
    return groups


def set_x_column(table, x_rows, y_rows):
    """Make the column x_rows the x column (user_x_column) of the columns y_rows (True or False, one for each row), in the
    files that have the two; return the rows that have it now. The own x column of a curve comes first, if x_rows has more
    than one column in its file."""
    x_columns = table.loc[x_rows].groupby("file")["column_id"].apply(list).to_dict()
    own_x = dict(zip(table.index, own_x_columns(table)))
    joined = pd.Series(list(y_rows), index=table.index, dtype=bool) & table["file"].isin(x_columns)
    for index in table.index[joined]:
        columns = x_columns[table.at[index, "file"]]
        table.at[index, "user_x_column"] = own_x[index] if own_x[index] in columns else columns[0]
    return joined


def use_own_x(table, rows):
    """The rows (True or False, one for each) of the table have the x column of their file again (see own_x_columns)."""
    own_x = pd.Series(own_x_columns(table), index=table.index, dtype=object)
    table["user_x_column"] = table["user_x_column"].where(~rows, own_x)


def has_x_column(table, x_rows, y_rows):
    """True if x_rows is the x column of all the columns y_rows (True or False, one for each row) of the files that have
    it."""
    x_columns = set(zip(table.loc[x_rows, "file"], table.loc[x_rows, "column_id"]))
    rows = table[y_rows & table["file"].isin({file for file, _ in x_columns})]
    return not rows.empty and set(zip(rows["file"], rows["user_x_column"])) <= x_columns


def join_group(table, x_rows, y_rows, axes):
    """Put the columns y_rows in the group of the x column x_rows (see set_x_column): they leave the group where they were,
    and are on and only in the y axes given (numbers)."""
    joined = set_x_column(table, x_rows, y_rows)
    table.loc[joined, Y_AXES] = [number in axes for number in (1, 2, 3)]
    table.loc[joined, "user_enabled"] = True
    turn_on_x(table)


def turn_groups(table, x_rows, group, on):
    """Turn on or off the groups (group: the index of their columns) of the x columns x_rows (True or False, one for each
    row). Off, they keep their x column and their y axes, for when they are on again; on, a column with no y axis has the
    one that the plot gives it (see fill_default_axes)."""
    if on:
        table.loc[group, "user_enabled"] = True
        with_axes = table.copy()
        fill_default_axes(with_axes)
        table.loc[group, Y_AXES] = with_axes.loc[group, Y_AXES]
    else:
        table.loc[group, "user_enabled"] = False
        turn_off_unused(table, x_rows)
    # A column of these groups can be the x column of another group that is on.
    turn_on_x(table)


def leave_group(table, rows):
    """The rows (True or False, one for each) of the table are no longer in the group of an x column nor in a y axis."""
    table.loc[rows, "user_x_column"] = ""
    table.loc[rows, Y_AXES] = False
    turn_off_unused(table, rows)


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
    """Give every curve of the table of the curves of the folder its full name, in user_full_name_curve: "Manual
    Edit" does it in its copy of the table until its first OK after the folder is read, so it shows and edits the full names."""
    write_names(table, table[f"full_name{CURVE}"], CURVE)


def reset_edits(table, suffix, use_file_units):
    """"Reset Values" of "Manual Edit": the names of the curves (suffix CURVE) or of the columns (COLUMN), the units, the
    kinds, the types, the wavelengths and the x units are again the ones of the files. The curves go back to the y axes of
    their kinds (see fill_default_axes) and to their own x columns too."""
    table[f"user_named{suffix}"] = False
    if suffix == COLUMN:
        write_names(table, table[f"name{COLUMN}"], COLUMN)
    else:
        copy_full_names(table)
    table[Y_AXES] = False
    table["user_x_column"] = own_x_columns(table)
    switched = (table["user_kind"] == "Fraction") != (table["kind"] == "Fraction")
    switched |= table["user_data_type"] != table["data_type"]
    for column in ("data_type", "draw_as"):
        table.loc[switched, f"user_{column}"] = table[column]
    table.loc[switched, "user_formatted"] = False
    give_default_sizes(table, switched)
    table.loc[table["kind"] != "Fraction", "user_selected_fractions"] = ""
    for column in ("kind", "wavelength", "x_unit"):
        table[f"user_{column}"] = table[column]
    fill_typed_units(table, [], use_file_units)


def with_kind_texts(table):
    """The table with each user_kind as its text in EDIT_KINDS, as "Manual Edit" shows it: a curve with no
    kind or "UV_extra" is "—" (NO_CHOICE); and with each user_data_type as its text in EDIT_DATA_TYPES."""
    kind_texts = {kind: text for text, kind in EDIT_KINDS.items() if kind}
    return table.assign(user_kind=table["user_kind"].map(kind_texts).fillna(NO_CHOICE),
                        user_data_type=table["user_data_type"].map({"numeric": "Numeric", "categorical": "Text"}))


def edit_columns(suffix):
    """The columns of the table that "Manual Edit" edits, with their titles: the name of the curves (suffix CURVE) or of the
    columns of the free x axis (COLUMN), then the ones of EDIT_COLUMNS. A column of the free x axis has only one unit, its
    own, whether it is x or y: "Unit", with no "X Unit"."""
    titles = {f"user_full_name{suffix}": "Name", **EDIT_COLUMNS}
    if suffix == COLUMN:
        titles["user_unit"] = "Unit"
        del titles["user_x_unit"]
    return titles


def shown_rows(table, suffix):
    """The rows of the table that "Manual Edit" shows: the curves (suffix CURVE, see curves_of) or every column (COLUMN),
    with the kind as with_kind_texts gives it."""
    return with_kind_texts(curves_of(table) if suffix == CURVE else table)


def file_rows(table, suffix=CURVE):
    """The rows of "Manual Edit" by file for the curves (suffix CURVE) or the columns (COLUMN) of the table of
    the folder (see scan_folder and shown_rows): each file, in the order of the table, as (file, [(index of the row of
    a curve of the file, {column of edit_columns: text of its cell})]). Each cell has the value of its file."""
    shown = shown_rows(table, suffix)
    return [(file, [(index, {column: shown.at[index, column] for column in edit_columns(suffix)})
                    for index in curves.index])
            for file, curves in shown.groupby("file", sort=False)]


def x_unit_issue(unit, plot_unit, convert_to=""):
    """Why a curve whose x axis is in the unit is not plotted with plot_unit in "Plot Only With X in", "" if it is: a curve
    with no unit (NO_UNIT) takes the one of the plot, and convert_to is the unit of "Convert X Unit To" ("" if it is off)."""
    if unit in (NO_UNIT, plot_unit) or (convert_to and unit == convert_to):
        return ""
    return f"X unit is {unit or 'empty'}, not {plot_unit}"


def obs_text(table, rows, plot_unit=None, convert_to="", typed_unit=None):
    """Text of "Obs" of "Manual Edit" for the rows (their index) of a curve: the problems found in the reading of its files
    (obs) and the one of the unit of its x axis (see x_unit_issue; plot_unit None: not looked at) if they are the same in all
    of them, "" with none, else DIFFERENT_ISSUES. typed_unit: the "X Unit" that the user typed, still not in the table."""
    texts = set()
    for obs, unit in zip(table.loc[rows, "obs"], table.loc[rows, "user_x_unit"]):
        unit = unit if typed_unit is None else typed_unit.strip()
        issue = "" if plot_unit is None else x_unit_issue(unit, plot_unit, convert_to)
        texts.add("; ".join(filter(None, (obs, issue))))
    return texts.pop() if len(texts) == 1 else DIFFERENT_ISSUES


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
        # Its selected values were of the other block: it gets the ones of its block (see fill_new_fractions).
        table.loc[switched, "user_selected_fractions"] = ""
        give_default_sizes(table, switched)
        table.loc[rows, "user_kind"] = kind
        if kind != "UV":
            table.loc[rows, "user_wavelength"] = ""
            changed.pop("user_wavelength", None)
        if not use_file_units:
            table.loc[rows, "user_unit"] = FIXED_UNITS[kind] if kind in FIXED_UNITS else table.loc[rows, "unit"]
    if "user_data_type" in changed:
        set_drawing(table, rows, "user_data_type", EDIT_DATA_TYPES[changed["user_data_type"]])
    for column in (f"user_full_name{CURVE}", f"user_full_name{COLUMN}", "user_wavelength", "user_unit", "user_x_unit",
                   "user_selected_fractions"):
        if column in changed:
            table.loc[rows, column] = changed[column]
    # A curve of numbers has no names to select.
    table.loc[table["user_data_type"] == "numeric", "user_selected_fractions"] = ""


def standard_rows(table, kind, wavelength=None):
    """Which rows of the table of the folder (True or False, one for each) are the curves of the kind (user_kind, e.g.
    "UV"), and of the wavelength if given (user_wavelength): what an option of the main window chooses."""
    rows = table["user_kind"] == kind
    return rows if wavelength is None else rows & (table["user_wavelength"] == wavelength)


def screen_choice_rows(table, wavelengths, all_wavelengths, plot_grad, plot_cond, plot_frac):
    """Which rows of the table of the folder (True or False, one for each) the options of the main window choose: the
    UV curves of the wavelengths (as plotted_wavelengths gives them), every UV curve with "Plot All Unique UV"
    (all_wavelengths), and the gradient (Conc), the conductivity (Cond) and the fractions with their options. A gradient
    that never leaves 0 % (flat) is not chosen: only the user turns it on. The unit of the x axis is not looked at."""
    uv = standard_rows(table, "UV")
    chosen = uv & (all_wavelengths | table["user_wavelength"].isin(wavelengths))
    for kind, plotted in (("Conc", plot_grad), ("Cond", plot_cond), ("Fraction", plot_frac)):
        chosen |= standard_rows(table, kind) & plotted
    return chosen & ~(standard_rows(table, "Conc") & table["flat"].astype(bool))


def options_still_on(table, wavelengths, all_wavelengths, plot_grad, plot_cond, plot_frac):
    """The options of the main window after OK in "Manual Edit": an option whose curves are all off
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
    """True when the table of the folder has curves but none that is plotted: on (user_enabled). A plot with
    no absorbance is fine (e.g. only the fractions)."""
    curves = curves_of(table)
    return not curves.empty and not curves["user_enabled"].astype(bool).any()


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

    The files that could not be read; or, if there are none, that the folder has no .txt/.asc/.csv
    files; or how many files were read (the number helps to notice a wrong folder).
    """
    if unreadable:
        return section_text("Not read", unreadable)
    if file_count == 0:
        return "Empty folder: no .txt, .asc or .csv files found"
    if file_count == 1:
        return "1 file was read successfully"
    return f"{file_count} files were read successfully"


# "Name Selected Format" and "Mark Selected Format": their number fields, by the setting of PlotConfig that each one gives: (name, value
# when the window opens, minimum, maximum, minimum_allowed, how many times the setting is in the typed value: 100 for a %).
SELECTED_FORMAT_FIELDS = {
    "selected_bar_width": ("Width", 80, 0, MAX_BAR_PERCENT, False, 1),
    "selected_line_size": ("Line Size", 1, 0, MAX_LINE_SIZE, False, 1),
    "selected_dot_size": ("Dot Size", 3, 0, MAX_LINE_SIZE, False, 1),
    "selected_bar_height": ("Height (Y %)", 20, 0, MAX_BAR_PERCENT, False, 100),
    "selected_bar_opacity": ("Opacity (%)", 50, 0, 100, True, 100),
    "selected_label_size": ("Size", 8, MIN_FONT_SIZE, MAX_FONT_SIZE, True, 1),
    "selected_label_size_ratio": ("Size (% X Interval)", 100, 0, MAX_BAR_PERCENT, False, 100),
    "selected_label_distance": ("Distance (% Mark Height)", 20, -MAX_BAR_PERCENT, MAX_BAR_PERCENT, True, 100),
    "selected_label_center": ("Horizontal Shift (% X Interval)", 40, -MAX_BAR_PERCENT, MAX_BAR_PERCENT, True, 100)}
# The sizes of "Mark Selected Format" that the user types in points or in % of the x interval: (name of the unit in the values
# of the window, setting of PlotConfig that is True with %, {unit: value that the field gets when it is chosen}).
SELECTED_SIZE_UNITS = {
    "selected_bar_width": ("bar_unit", "selected_bar_percent", {"pt": 10, "%": 80}),
    "selected_line_size": ("line_unit", "selected_line_percent", {"pt": 1, "%": 10}),
    "selected_dot_size": ("dot_unit", "selected_dot_percent", {"pt": 3, "%": 50})}
# The size of each drawing (user_draw_as).
SIZE_OF_DRAWING = {"bar": "selected_bar_width", "line": "selected_line_size", "point": "selected_dot_size"}
# What "Name Selected Format" and "Mark Selected Format" have at the start: the texts of its fields, the drawing and the units of the sizes.
SELECTED_FORMAT_DEFAULTS = {**{setting: str(field[1]) for setting, field in SELECTED_FORMAT_FIELDS.items()},
                            "selected_draw_as": "bar", "bar_unit": "%", "line_unit": "pt", "dot_unit": "pt"}


def selected_format_problem(values):
    """Reason why the format of the selected fractions (as SELECTED_FORMAT_DEFAULTS) is not accepted, or None. Every size
    in % accepts up to MAX_BAR_PERCENT."""
    fields = []
    for setting, (name, _, minimum, maximum, minimum_allowed, _) in SELECTED_FORMAT_FIELDS.items():
        if setting in SELECTED_SIZE_UNITS and values[SELECTED_SIZE_UNITS[setting][0]] == "%":
            maximum = MAX_BAR_PERCENT
        fields.append((name, values[setting], minimum, maximum, minimum_allowed))
    return range_problem(fields)


def selected_format_settings(values):
    """Parameters of the selected fractions for the PlotConfig, from their format (as SELECTED_FORMAT_DEFAULTS)."""
    settings = {setting: float(values[setting]) / field[-1] for setting, field in SELECTED_FORMAT_FIELDS.items()}
    for setting, (unit, percent_setting, _) in SELECTED_SIZE_UNITS.items():
        settings[percent_setting] = values[unit] == "%"
        if settings[percent_setting]:
            settings[setting] /= 100
    return {**settings, "selected_draw_as": values["selected_draw_as"]}


# The percentage fields of the bars, in the order of the window: the bars of TEXT VALUES, then the names of the
# fractions. Each one is (name, minimum, maximum, minimum_allowed): bars_problem adds the typed text to each one and
# gives them to range_problem.
BAR_PERCENT_FIELDS = (
    ("Bar Width", 0, MAX_BAR_PERCENT, False),
    ("Mark Height", 0, MAX_BAR_PERCENT, False),
    ("Mark Opacity", 0, 100, True),
    ("Name Label Size (% X Interval)", 0, MAX_BAR_PERCENT, False),
    ("Name Label Distance (% Mark Height)", -MAX_BAR_PERCENT, MAX_BAR_PERCENT, True),
    ("Name Label Height Oscillate", -MAX_BAR_PERCENT, MAX_BAR_PERCENT, True),
    ("Name Horizontal Shift (% X Interval)", -MAX_BAR_PERCENT, MAX_BAR_PERCENT, True))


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
    return range_problem([("Y2-Y3 Distance", text, 0, MAX_Y_AXES_DISTANCE)])


def selected_fractions_problem(text, fractions=True):
    """Reason why the values typed in "Selected Fractions" or, with fractions False, in "Selected Values" are not
    accepted, or None: the list must have a name."""
    if not parse_selected_fractions(text):
        return f"{'Fractions' if fractions else 'Values'} list is empty"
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
