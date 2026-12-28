"""What "Manual Curve Edit" and "Manual Curve Format" of the new window change: a copy (draft) of the table of the folder. Nothing
of the screen is here. The rows of the table are given by their index."""
import pandas as pd

from gui_rules import (apply_edits, apply_file_edits, copy_full_names, curve_rows, edit_rows, file_column, file_rows,
                       fill_default_axes, format_file_rows, format_rows, in_y_axis, join_group, leave_group, mark_axis,
                       NO_CHOICE, NO_X_UNIT, reset_edits, shown_rows, start_free_x, suggest_table_names, table_x_units,
                       turn_groups, turn_on, turn_on_x, x_groups, Y_AXES)
from reader import COLUMN


class TableDraft:
    """The copy of the table, and what the two windows have in common. The rows of the windows are the curves (suffix CURVE) or the
    columns (COLUMN), in all the files ("Curve") or only in one ("File")."""

    def __init__(self, table, suffix):
        self.table = table.copy()
        self.suffix = suffix
        self.all_rows = list(shown_rows(table, suffix).index)

    def is_on(self, rows):
        """True if any of the rows is on."""
        return bool(self.table.loc[rows, "user_enabled"].any())

    def all_on(self):
        return bool(self.table.loc[self.all_rows, "user_enabled"].all())

    def turn(self, rows, on):
        """"Enable": turn on or off the rows of a curve, of a file or all of them."""
        self.table.loc[rows, "user_enabled"] = on
        if on and self.suffix == COLUMN:
            turn_on_x(self.table)

    def suggest_names(self):
        suggest_table_names(self.table, self.suffix)

    def blocks(self, by_file):
        """(file, [(name, rows)]) of the curves of each file or, with by_file False, only ("", the ones of all the files)."""
        return format_file_rows(self.table, self.suffix) if by_file else [("", format_rows(self.table, self.suffix))]


class EditDraft(TableDraft):
    """The copy of "Manual Curve Edit". With the free x axis (suffix COLUMN) an x column has a group, the columns drawn against it,
    all in one y axis; "Set X" turns the group on, in the place of "Enable"."""

    def __init__(self, table, suffix, use_file_units, chosen_rows, full_names):
        super().__init__(table, suffix)
        self.free = suffix == COLUMN
        # The free x axis has the units of the files.
        self.use_file_units = use_file_units
        self.chosen_rows = chosen_rows  # a function: which rows of a table the switches of the main window choose
        # The columns set as X that may have no group yet, which the table cannot tell -> the y axes that it will have.
        self.new_groups = {}
        # Until the first OK, the window starts with the full names: only in the copy, so Cancel changes nothing.
        if full_names:
            copy_full_names(self.table)
        self.find_axes()

    def find_axes(self):
        """Find again the groups and the y axes that the curves have in the plot: a curve on in no axis has the one that the plot
        gives it, only here. It is called after each change."""
        self.groups = x_groups(self.table)
        self.drawn_rows = set(self.table.index[self.table["user_enabled"].astype(bool) & in_y_axis(self.table)])
        self.axes_table = self.table
        if not self.free:
            self.axes_table = self.table.copy()
            fill_default_axes(self.axes_table)

    # The rows of the window, and what is typed in them.

    def cells(self, by_file):
        """[(file, [(key, rows, values)])]: key is (file, column_id) or, by_file, the index of the row, and values are column -> text
        of the fields (see edit_columns). Not by_file, there is only one file, ""."""
        if by_file:
            return [(file, [(index, [index], values) for index, values in curves])
                    for file, curves in file_rows(self.table, self.suffix)]
        return [("", [(curve, self.rows_of(curve), values) for curve, values in edit_rows(self.table, self.suffix)])]

    def rows_of(self, curve):
        """The rows of a curve, given the (file, column_id) of one of them, in all its files."""
        return list(self.table.index[curve_rows(self.table, file_column(self.table, *curve), self.suffix)])

    def write(self, by_file, initial, edited):
        """Write what was changed in the fields: key -> values, as the window showed them and as they are now."""
        if by_file:
            apply_file_edits(self.table, initial, edited, self.use_file_units)
        else:
            apply_edits(self.table, initial, edited, self.use_file_units, self.suffix)
        self.find_axes()

    def suggest_names(self):
        super().suggest_names()
        self.find_axes()

    def reset(self):
        """"Reset Values": the ones of the files, and on are the curves that the switches of the main window choose."""
        reset_edits(self.table, self.suffix, self.use_file_units or self.free)
        self.table["user_enabled"] = self.chosen_rows(self.table)
        if self.free:
            start_free_x(self.table)
            self.new_groups.clear()
        self.find_axes()

    def x_units(self):
        return table_x_units(self.table) or [NO_X_UNIT]

    def mask(self, rows):
        return pd.Series(self.table.index.isin(rows), index=self.table.index, dtype=bool)

    # "Enable" or "Set X".

    def is_on(self, rows):
        return self.is_x(rows) if self.free else super().is_on(rows)

    def all_on(self):
        return all(self.is_x([row]) for row in self.all_rows) if self.free else super().all_on()

    def turn(self, rows, on):
        """With the free x axis, the columns are set as X, or not: then their groups keep their columns, off. The group of a column
        that has none yet will be in Y1."""
        if self.free:
            turn_groups(self.table, self.mask(rows), self.group_of(rows), on)
            for row in rows:
                self.new_groups.pop(row, None)
            if on:
                turn_on(self.table, self.mask(rows))
                self.new_groups.update({row: {1} for row in rows if not self.group_of([row])})
        else:
            super().turn(rows, on)
        self.find_axes()

    # The groups of the free x axis.

    def group_of(self, rows):
        """The rows of the group of an x column."""
        return [one for row in rows
                for one in self.groups.get((self.table.at[row, "file"], self.table.at[row, "column_id"]), ())]

    def drawn(self, rows):
        """The rows that are on and in a y axis."""
        return [row for row in rows if row in self.drawn_rows]

    def is_x(self, rows):
        """True if the column is set as X: its group is on, or it has none yet."""
        return bool(self.drawn(self.group_of(rows))) or any(row in self.new_groups for row in rows)

    def is_curve(self, rows):
        """False for a column of the free x axis that is not drawn: it has only its name and its unit."""
        return not self.free or bool(self.drawn(rows))

    def shown_group(self, rows):
        """The rows of the group: the ones that are on, or all of them if it is off."""
        group = self.group_of(rows)
        return self.drawn(group) or group

    def group_text(self, rows):
        """What "Column Y" shows, e.g. "Col B (mAU) +1"."""
        group = self.table.loc[self.shown_group(rows)]
        names = list(dict.fromkeys(zip(group[f"user_full_name{self.suffix}"], group["user_unit"])))
        if not names:
            return NO_CHOICE
        return f"{names[0][0]} ({names[0][1]})" + (f" +{len(names) - 1}" if len(names) > 1 else "")

    def group_choices(self, rows, file=""):
        """(name, its rows, True if it is in the group) of the columns that can be in the group, all but the x column: the ones of
        the file, if given."""
        table = self.table[self.table["file"] == file] if file else self.table
        group = set(self.drawn(self.group_of(rows)))
        return [(name, others, bool(group & set(others))) for name, others in format_rows(table, self.suffix)
                if not set(rows) & set(others)]

    def choose_y(self, rows, others, on):
        """Put the column others in the group of the x column rows, or take it out. A column is in one group only."""
        axes = {min(self.group_axes(rows) or {1})}
        # It is still an X when the last column leaves the group.
        self.new_groups.update({row: axes for row in rows})
        if on:
            join_group(self.table, self.mask(rows), self.mask(others), axes)
        else:
            leave_group(self.table, self.mask(set(others) & set(self.group_of(rows))))
        self.find_axes()

    # The y axes.

    def marked_axes(self, table):
        return {number for number, axis in enumerate(Y_AXES, start=1) if table[axis].astype(bool).any()}

    def group_axes(self, rows):
        """The y axes of the group of an x column or, with no column yet, the ones that it will have."""
        if not self.group_of(rows):
            return next((self.new_groups[row] for row in rows if row in self.new_groups), set())
        return self.marked_axes(self.table.loc[self.shown_group(rows)])

    def axes_of(self, rows):
        """The y axes (numbers) that the window shows for the rows of a curve."""
        if self.free and (self.is_x(rows) or not self.drawn(rows)):
            return self.group_axes(rows)
        shown = self.axes_table.loc[rows]
        return self.marked_axes(shown[shown["user_enabled"].astype(bool)])

    def choose_axes(self, rows, numbers, on):
        """Put a curve in the y axes, or take it out. With the free x axis, the group of an x column goes to the only one given."""
        if self.free:
            self.new_groups.update({row: set(numbers) for row in rows})
            self.table.loc[self.drawn(self.group_of(rows)), Y_AXES] = [number in numbers for number in (1, 2, 3)]
        else:
            # From the first click, the axes of all the curves are the ones shown, written in the copy of the table.
            fill_default_axes(self.table)
            for number in numbers:
                mark_axis(self.table, self.mask(rows), number, on)
        self.find_axes()
