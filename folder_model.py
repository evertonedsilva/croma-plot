"""The Source folder of the main window: its files, the table that the options write in, and the plot of each file. Nothing of the
screen is here."""
import re
from dataclasses import dataclass, field, replace

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.backends.backend_agg import FigureCanvasAgg
from matplotlib.colors import to_hex

from gui_rules import (curve_label, fill_axis_types, fill_bar_sizes, fill_column_full_names, fill_default_axes,
                       fill_full_names, fill_line_sizes, fill_new_fractions, fill_selected_fractions, fill_typed_units,
                       fill_x_units, forget_drawings_of_axis, has_x_column, in_y_axis, mark_axis, named_rows, NO_CHOICE,
                       screen_choice_rows, selected_fractions_text, set_x_column, standard_rows, text_rows, turn_on_x,
                       use_own_x, Y_AXES)
from plotting import (chroma_plotting, default_labels, edited_labels, fraction_name, is_non_fraction,
                      parse_selected_fractions, plotted_rows)
from reader import (AXIS_LABEL_COLUMNS, COLUMN, column_before, column_key, CURVE, curves_of, ImportOptions,
                    NO_UNIT, scan_folder, table_wavelengths)

# "Any Columns as X or Y": the choice of the lists of the axes that plots the curves of "XY Pair Curves", and what the list
# of an x axis shows when the columns of its y axis have different x columns.
DEFAULT_CHOICE = "Default"
X_BY_HAND = "Manual Edit"


@dataclass
class Curve:
    """A line of the plot, for the values under the cursor."""
    x: np.ndarray
    y: np.ndarray
    color: str
    unit: str

    def value_at(self, x):
        """The value at x, between the two nearest points; NaN out of the curve."""
        return np.interp(x, self.x, self.y, left=np.nan, right=np.nan)


@dataclass
class Fraction:
    name: str
    start: float
    end: float
    tint: float = 0  # 0 to 1: its mean absorbance, as a part of the highest one


@dataclass
class Run:
    """A file and what comes from its plot. With a problem (why it cannot be plotted), it has no figure."""
    file: str = ""
    fractions: list = field(default_factory=list)
    fraction_unit: str = ""  # the unit of the x axis of the fractions
    names: list = field(default_factory=list)  # all the names of the fraction curve, as Waste too, each one once
    selected: set = field(default_factory=set)  # the names selected
    figure: object = None
    x_unit: str = ""
    x_factor: float = 1  # the x axis of the plot has the values of the file multiplied by it
    curves: list = field(default_factory=list)
    problem: str = ""
    other_unit: str = ""  # with a problem, the x unit that the plot has to have to show the file; "" if it is not that
    drawn_with: object = None  # what the figure was made with

    def selected_names(self):
        """The selected names that the file has, in its order."""
        return [name for name in self.names if name in self.selected]

    def draw(self, folder, cfg, problem=None):
        """Make the figure with the settings (PlotConfig) and the table of the folder, unless it is already the one of them.
        problem is why the settings cannot be used, or None."""
        made_with = (cfg, problem, self.selected_names(), folder.version)
        if not self.file or self.drawn_with == made_with:
            return
        self.drawn_with = made_with
        self.problem, self.other_unit = problem or "", ""
        if not problem:
            self.problem, self.other_unit = folder.why_empty(self.file, cfg)
        if not self.problem:
            try:
                self.figure = draw_figure(cfg, self.file, folder.table_to_plot(self.file), folder.data[self.file])
            except Exception as error:
                self.problem = str(error)
        if self.problem:
            self.figure, self.curves = None, []
            return
        self.x_unit = unit_of(self.figure.axes[0].get_xlabel())
        self.x_factor = cfg.conversion_factor if cfg.convert_x_unit and folder.is_converted(self.file, cfg.x_unit) else 1
        self.curves = curves_in(self.figure)

    def fraction_at(self, x):
        """The position of the fraction at x in the plot; None with none."""
        x = x / self.x_factor
        return next((position for position, fraction in enumerate(self.fractions)
                     if fraction.start <= x < fraction.end), None)


def unit_of(label):
    """The unit at the end of the label of an axis: "Elution (mL)" -> "mL"."""
    match = re.search(r'\(([^()]*)\)$', label)
    return match.group(1) if match else ""


def draw_figure(cfg, file, table, data):
    """The figure of chroma_plotting, not saved. It closes the figure at the end, so closing is off while it runs."""
    cfg = replace(cfg, plot_pdf=False, plot_png=False)
    close = plt.close
    plt.close = lambda *args: None
    try:
        chroma_plotting(cfg, file, "", table, data=data)
        figure = plt.gcf()
    finally:
        plt.close = close
        plt.close('all')
    FigureCanvasAgg(figure)  # closing the figure took its canvas, that makes the image
    return figure


def curves_in(figure):
    curves = []
    for axes in figure.axes:
        for line in axes.get_lines():
            x, y = np.asarray(line.get_xdata(), dtype=float), np.asarray(line.get_ydata(), dtype=float)
            filled = np.isfinite(x) & np.isfinite(y)
            if filled.any():
                order = np.argsort(x[filled], kind='stable')
                curves.append(Curve(x[filled][order], y[filled][order], to_hex(line.get_color()),
                                    unit_of(axes.get_ylabel())))
    return curves


def absorbance_of(rows, data):
    """(x, y) of the UV curve of a file with the lowest wavelength, on or off in the plot; None with no UV curve."""
    found = rows[rows["user_kind"] == "UV"]
    if found.empty:
        return None
    column = min(found.itertuples(), key=lambda row: int(row.user_wavelength or 9999)).column_id
    values = data[[column_before(column), column]].apply(pd.to_numeric, errors='coerce').dropna()
    return values.iloc[:, 0].to_numpy(), values.iloc[:, 1].to_numpy()


def new_run(file, rows, data, selected=()):
    """The Run of a file (rows: the ones of the table), not drawn yet. Its fractions leave out the ones as Waste, that the
    plot leaves out too."""
    run = Run(file, selected=set(selected))
    found = rows[rows["user_kind"] == "Fraction"]
    if found.empty:
        return run
    names = found.iloc[0]["column_id"]
    run.fraction_unit = found.iloc[0]["x_unit"]
    volume = column_before(names)
    lines = data.loc[data[volume].notna(), [volume, names]]
    starts = lines[volume].tolist()
    # Each fraction ends at the start of the next one; the last one has no width. NaN is a line with no name.
    all_fractions = [Fraction(fraction_name(name), start, end)
                     for name, start, end in zip(lines[names], starts, starts[1:] + starts[-1:]) if pd.notna(name)]
    run.names = list(dict.fromkeys(fraction.name for fraction in all_fractions))
    run.fractions = [fraction for fraction in all_fractions if not is_non_fraction(fraction.name)]
    absorbance = absorbance_of(rows, data)
    if absorbance is None:
        return run
    x, y = absorbance
    means = []
    for fraction in run.fractions:
        values = y[(x >= fraction.start) & (x < fraction.end)]
        means.append(max(values.mean(), 0) if len(values) else 0)
    highest = max(means, default=0)
    for fraction, mean in zip(run.fractions, means):
        fraction.tint = mean / highest if highest else 0
    return run


@dataclass
class YAxis:
    """What the user chose for a y axis, but its curves, that are in the table."""
    number: int
    correct_unit: bool = False
    unit: str = ""
    type: str = "num"  # or "cat": the values are names


@dataclass
class TableSettings:
    """The options of the window that write in the table. They stay when another folder is chosen."""
    y_axes: list = field(default_factory=lambda: [YAxis(1), YAxis(2), YAxis(3)])
    use_file_units: bool = False
    free_x: bool = False  # "Any Columns as X or Y"
    bar_width: str = "80"
    line_size: str = ""  # "Set All Line Sizes To"; "" while it is off
    selected_values: str = ""  # "Selected Values": the ones of the curves of text that are not fractions


class Folder:
    """The Source folder: its files, read once, and its table (see scan_folder), where the options are written. A path "" is no
    folder yet. selected has the names already selected in each file (file -> names), to keep them when it is read again.

    With "Any Columns as X or Y" the user makes groups, each x column with its y columns (with_groups). With nothing chosen,
    the plot is the one of the pairs. Each mode keeps its axes: other_axes has the ones that are not in the table."""

    def __init__(self, path, options=ImportOptions(), settings=None, selected=None):
        self.path = path
        self.settings = settings or TableSettings()
        self.unreadable, self.file_count, _, self.table, self.data = scan_folder(path, options)
        self.version = 0  # one more at each change of the table
        self.with_groups = False
        self.other_axes = None
        self.x_chosen = [DEFAULT_CHOICE] * 3  # what the lists of X1, X2 and X3 show
        self.lists = {}  # free_x -> what items gives: it comes from the files, so it never changes
        self.rows = {}  # (free_x, curve) -> what rows_of gives, the same
        self.shown = (None, None)  # (version, what axis_labels gives for the three axes)
        self.labels_shown = (None, None)  # ((version, settings), what labels gives)
        # After the first OK in "Manual Curve Edit", the units and the names are the ones of that window: the options no longer
        # change them, until a folder is read again.
        self.edited = False
        self.wavelengths = table_wavelengths(curves_of(self.table))
        self.files = sorted(self.data, key=str.lower)
        self.runs = {file: new_run(file, self.table[self.table["file"] == file], self.data[file],
                                   (selected or {}).get(file, ())) for file in self.files}

    def selected(self):
        return {file: run.selected for file, run in self.runs.items()}

    def with_selected(self, table):
        """A copy of rows of the table with the selected fractions of each file, that are in its Run."""
        names = {run.file: ",".join(run.selected_names()) for run in self.runs.values()}
        fractions = text_rows(table, True)
        table = table.copy()
        table.loc[fractions, "user_selected_fractions"] = table.loc[fractions, "file"].map(names).fillna("")
        return table

    def table_to_plot(self, file=None):
        """The table for the plot of a file, or of all of them."""
        table = self.table if file is None else self.table[self.table["file"] == file]
        return self.with_selected(table if self.with_groups else curves_of(table))

    def choose_selected_values(self, text):
        """The values typed in "Selected Values", for all the curves of text that are not fractions."""
        self.settings.selected_values = text
        fill_selected_fractions(self.table, text, False)
        self.version += 1

    def use_edited_table(self, table, edited):
        """OK in "Manual Curve Edit" (edited) or in "Manual Curve Format": their table is the one of the folder."""
        self.edited = self.edited or edited
        fill_new_fractions(self.table, table, self.settings.selected_values, False)
        self.table = table
        text = selected_fractions_text(table, False)
        if text is not None:
            self.settings.selected_values = text
        # A curve that became a fraction, or stopped being one, changes the fractions of its file.
        for file in self.files:
            rows = table[table["file"] == file]
            texts = rows.loc[rows["user_kind"] == "Fraction", "user_selected_fractions"]
            self.runs[file] = new_run(file, rows, self.data[file], parse_selected_fractions(",".join(texts)))
        self.show_groups()

    def why_empty(self, file, cfg):
        """(why the file has nothing to plot, the x unit that would show it or ""), for the user to know what to do; ("", "") if it
        has a curve to plot. The groups of "Any Columns as X or Y" are looked at by the plot."""
        if self.with_groups:
            return "", ""
        rows = curves_of(self.table[self.table["file"] == file])
        on = rows[rows["user_enabled"].astype(bool)]
        if on.empty:
            if rows["user_kind"].isin(["UV", "Cond", "Conc", "Fraction"]).any():
                return "No curve of this file is on.\nTurn one on in Curves, or choose it in the lists of Graphic Axes.", ""
            return ("The type of the curves of this file is not known: the names of its columns do not tell it.\n"
                    "Choose a curve in the list of the Y1 axis, or its Signal in Manual Curve Edit."), ""
        if not plotted_rows(cfg, self.table, file)[0].empty:
            return "", ""
        unit = on["user_x_unit"].iloc[0]
        return f"The x axis of this file is in {unit}, and the plots are in {cfg.x_unit or NO_UNIT}.", unit

    def first_rows(self, file, count):
        """(titles, values) of the first rows of a file, as text, only to see them: the title of each column has its letter and its
        header, as they are in the file."""
        data = self.data[file].head(count)
        rows = self.table[self.table["file"] == file]
        headers = dict(zip(rows["column_id"], rows["full_name"]))
        titles = [f"{letter}: {headers.get(letter, '')}" for letter in data.columns]
        return titles, [["" if pd.isna(value) else str(value) for value in line]
                        for line in data.astype(object).values.tolist()]

    def left_out(self, cfg, rows):
        """The curves of the rows (True or False, one for each) that are on and that the x unit of the plot leaves out."""
        on = self.table[rows & self.table["user_enabled"].astype(bool)]
        return [f"{row.file}: {row.user_full_name_curve} ({row.user_x_unit})" for row in on.itertuples()
                if row.Index not in plotted_rows(cfg, self.table, row.file)[0].index]

    # The curves that are on, the units and the names.

    def choose_curves(self, choices, rows=None):
        """The switches of the curves turn on the curves they choose and off the others: only in the rows given (the ones of the
        switch clicked), else in all of them (a new folder). choices are the ones of screen_choice_rows."""
        chosen = screen_choice_rows(self.table, *choices)
        if rows is None:
            self.table["user_enabled"] = chosen
            self.forget_groups()
            self.write_line_sizes()
            self.choose_selected_values(self.settings.selected_values)
        else:
            self.table.loc[rows, "user_enabled"] = chosen[rows]
        self.write_units()

    def write_x_units(self, x_unit, correct_all):
        """The unit of the x axis of each curve, and then its name (see fill_x_units and fill_full_names)."""
        fill_x_units(self.table, x_unit, correct_all, not self.edited)
        if not self.edited:
            fill_full_names(self.table)
        self.version += 1

    def write_units(self, start_again=False):
        """The unit of each curve, its type and the size of its bars. The unit and the type typed for an axis look for its curves
        in the table, so the axes that the plot gives are written then. start_again: the units are again the ones of the option
        "Use File Units", also after "Manual Curve Edit"."""
        if any(axis.type == "cat" or (axis.correct_unit and axis.unit.strip()) for axis in self.settings.y_axes):
            self.write_default_axes()
        # The groups always take the units of the files: they do not use the kinds.
        fill_typed_units(self.table, [{"correct_all_checked": axis.correct_unit, "unit": axis.unit}
                                      for axis in self.settings.y_axes],
                         self.settings.use_file_units or self.with_groups, start_again or not self.edited)
        if not self.edited:
            fill_column_full_names(self.table)
        before = self.table.copy()
        fill_axis_types(self.table, [{"type": axis.type} for axis in self.settings.y_axes])
        fill_new_fractions(before, self.table, self.settings.selected_values, False)
        fill_bar_sizes(self.table, self.settings.bar_width)
        self.version += 1

    def write_line_sizes(self):
        """"Set All Line Sizes To", while it is on. Off, each curve keeps its size."""
        if self.settings.line_size:
            fill_line_sizes(self.table, self.settings.line_size)
        self.version += 1

    def is_converted(self, file, x_unit):
        """True if the fractions of the file are in x_unit, the unit that the conversion starts from."""
        rows = self.table[(self.table["file"] == file) & (self.table["user_kind"] == "Fraction")]
        return not self.with_groups and rows["user_x_unit"].isin([x_unit, NO_UNIT]).any()

    def choose_type(self, number, axis_type):
        """The Type of a y axis: it sets all the curves of the axis."""
        self.settings.y_axes[number - 1].type = axis_type
        self.write_default_axes()
        forget_drawings_of_axis(self.table, number)
        self.write_units()

    def choose_bar_width(self, text):
        self.settings.bar_width = text
        self.table["user_bar_sized"] = False
        self.write_units()

    # The axes.

    def write_default_axes(self):
        """Write in the table the y axes that the plot gives to the curves that are in none. Until it is needed they are only
        shown, so the plot goes on choosing them by itself."""
        if not self.with_groups:
            fill_default_axes(self.table)

    def items(self):
        """Label -> (full name, unit) of each curve of the lists of the axes or, with "Any Columns as X or Y", of each column.
        The same one in more than one file is once in the list. Two with the same label have their full names."""
        if self.settings.free_x not in self.lists:
            self.lists[self.settings.free_x] = self.find_items()
        return self.lists[self.settings.free_x]

    def find_items(self):
        suffix = COLUMN if self.settings.free_x else CURVE
        table = self.table if self.settings.free_x else curves_of(self.table)
        table = table.assign(key=column_key(table, suffix)).drop_duplicates(["key", "unit"])
        items = [(curve_label(name, unit), (full_name, unit))
                 for name, full_name, unit in zip(table[f"name{suffix}"], table["key"], table["unit"])]
        labels = [label for label, _ in items]
        return {label if labels.count(label) == 1 else f"{curve[0]} ({curve[1]})": curve for label, curve in items}

    def rows_of(self, curve):
        """Which rows of the table are a curve of the lists (full name, unit)."""
        key = (self.settings.free_x, curve)
        if key not in self.rows:
            self.rows[key] = named_rows(self.table, curve, COLUMN if self.settings.free_x else CURVE)
        return self.rows[key]

    def shows_default(self):
        """True while the lists of "Any Columns as X or Y" show DEFAULT_CHOICE: the user made no group."""
        return self.settings.free_x and not self.with_groups

    def axis_labels(self, number):
        """The curves (labels of the list) that are on and in a y axis, in at least one file."""
        if self.shown[0] != self.version:
            table = self.table
            if not self.with_groups:
                table = table.copy()
                fill_default_axes(table)
            on = table["user_enabled"].astype(bool)
            marks = [table[axis].astype(bool) & on for axis in Y_AXES]
            self.shown = (self.version, [[label for label, curve in self.items().items()
                                          if marked[self.rows_of(curve)].any()] for marked in marks])
        return self.shown[1][number - 1]

    def in_axis(self, number):
        """Which rows of the table are on and in the y axis."""
        return self.table[f"user_y{number}"].astype(bool) & self.table["user_enabled"].astype(bool)

    def has_x(self, number):
        return bool((self.table.loc[self.in_axis(number), "user_x_column"] != "").any())

    def use_free_x(self, on):
        """"Any Columns as X or Y" (on) or "XY Pair Curves": each one goes back to the axes that it had."""
        if on == self.settings.free_x:
            return
        self.settings.free_x = on
        self.use_groups(on and self.other_axes is not None and self.has_groups(self.other_axes))
        self.show_groups()

    def choose_y(self, number, label, on):
        """A click on a curve of the list of a y axis: put it in the axis in all its files, or take it out. Returns the kinds that
        were turned on."""
        rows = self.rows_of(self.items()[label])
        if self.settings.free_x:
            # A column is only in one y axis, with the x column of the x axis of the same number.
            self.use_groups(True)
            if on:
                self.table.loc[rows, Y_AXES] = False
            mark_axis(self.table, rows, number, on, True)
            if on:
                self.write_x(number, rows)
            self.show_groups()
            return []
        self.write_default_axes()
        mark_axis(self.table, rows, number, on)
        self.write_units()
        return [kind for kind in ("Conc", "Cond", "Fraction") if on and (rows & standard_rows(self.table, kind)).any()]

    def clear_y(self, number):
        """"—" in the list of a y axis: take every curve out of it."""
        if self.settings.free_x:
            if self.with_groups:
                mark_axis(self.table, self.in_axis(number), number, False, True)
            self.show_groups()
            return
        self.write_default_axes()
        mark_axis(self.table, self.table[f"user_y{number}"].astype(bool), number, False)
        self.write_units()

    def choose_x(self, number, label):
        """A click on the list of an x axis: all the columns of its y axis have that x column ("—": none)."""
        if label == DEFAULT_CHOICE:
            self.choose_default()
            return
        self.x_chosen[number - 1] = label
        if label != NO_CHOICE:
            self.use_groups(True)
            self.write_x(number, self.in_axis(number))
        elif self.with_groups:
            self.table.loc[self.in_axis(number), "user_x_column"] = ""
        self.show_groups()

    def choose_default(self):
        """DEFAULT_CHOICE in any list: the groups go away, and the plot is again the one of the pairs."""
        self.use_groups(False)
        self.forget_groups()
        self.write_units()

    def forget_groups(self):
        self.with_groups, self.other_axes = False, None
        self.x_chosen = [DEFAULT_CHOICE] * 3

    def write_x(self, number, rows):
        """Give the rows the x column chosen for an x axis, or the one of their file."""
        curve = self.items().get(self.x_chosen[number - 1])
        if curve:
            set_x_column(self.table, named_rows(self.table, curve, COLUMN), rows)
        else:
            use_own_x(self.table, rows)
        turn_on_x(self.table)

    def has_groups(self, table):
        """True if the user chose anything in the lists of "Any Columns as X or Y"."""
        return any(chosen not in (NO_CHOICE, DEFAULT_CHOICE) for chosen in self.x_chosen) or bool(
            (table["user_enabled"].astype(bool) & in_y_axis(table)).any())

    def use_groups(self, on):
        """Put in the table the axes of the groups of the user (on), empty at the start, or the ones of the pairs."""
        if on == self.with_groups:
            return
        columns = [*Y_AXES, "user_enabled", "user_x_column"]
        axes = self.table[columns].copy()
        if self.other_axes is None:
            self.table[columns[:-1]] = False
            self.table["user_x_column"] = ""
        else:
            self.table[columns] = self.other_axes
        self.other_axes, self.with_groups = axes, on

    def show_groups(self):
        """After a change of the groups: with nothing chosen, the plot is again the one of the pairs. The lists of the x axes show
        the x column of the columns of their y axes."""
        if self.with_groups and not self.has_groups(self.table):
            self.use_groups(False)
        if self.settings.free_x:
            items = self.items()
            self.x_chosen = [self.x_shown(number, items) for number in (1, 2, 3)]
        self.write_units()

    def x_shown(self, number, items):
        """What the list of an x axis shows. With no column in its y axis, what was chosen stays."""
        rows, chosen = self.in_axis(number), self.x_chosen[number - 1]

        def is_x(label):
            return label in items and has_x_column(self.table, named_rows(self.table, items[label], COLUMN), rows)

        if not self.with_groups or not rows.any():
            return chosen if chosen in items else NO_CHOICE if self.with_groups else DEFAULT_CHOICE
        if (self.table.loc[rows, "user_x_column"] == "").all():
            return NO_CHOICE
        return chosen if is_x(chosen) else next(filter(is_x, items), X_BY_HAND)

    # The labels of the axes.

    def labels(self, cfg):
        """The labels of the axes of each file: file -> [X, Y1, Y2, Y3], "" for an axis with no curve."""
        # The only settings that the labels depend on.
        used = (cfg.lang, cfg.raw_col_names, cfg.x_unit, cfg.convert_x_unit, cfg.convert_to_unit, cfg.free_x)
        if self.labels_shown[0] != (self.version, used):
            table = self.table if self.with_groups else curves_of(self.table)
            found = {}
            for file, rows in table.groupby("file", sort=False):
                found[file] = [default and (edited or default) for default, edited in zip(
                    default_labels(cfg, rows, file), edited_labels(rows, file))]
            self.labels_shown = ((self.version, used), found)
        return self.labels_shown[1]

    def write_labels(self, new_labels):
        """The labels of "Axis Labels By File": file -> [X, Y1, Y2, Y3], as labels gives them. Only the changed ones are written."""
        for file, texts in new_labels.items():
            for column, text, shown in zip(AXIS_LABEL_COLUMNS, texts, self.labels_shown[1][file]):
                if text != shown:
                    self.table.loc[self.table["file"] == file, column] = text.strip()
        self.version += 1

    def write_label(self, axis, text):
        """The label of an axis (0 is X, 1 is Y1...) in all the files; "" is the one of the plot."""
        self.table[AXIS_LABEL_COLUMNS[axis]] = text.strip()
        self.version += 1
