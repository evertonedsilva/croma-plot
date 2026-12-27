"""The windows "Manual Edit" and "Manual Format", that edit the table of the folder, and the ones of the selected
fractions."""
from tkinter import *
from tkinter import colorchooser
from tkinter import messagebox
from tkinter import ttk

import pandas as pd

from plotting import is_non_fraction, LINE_STYLES, MARKERS, parse_selected_fractions
from reader import COLUMN, CURVE
from gui_rules import (ENCODINGS, folder_fractions, fractions_list_problem, import_options, SEPARATORS,
                       selected_format_problem, SELECTED_FORMAT_FIELDS,
                       selected_fractions_problem, SELECTED_SIZE_UNITS, SIZE_OF_DRAWING)
from gui_rules import (apply_edits, apply_file_edits, AS_IN_FILES, AUTO_COLOR, copy_full_names, curve_rows, curve_size_problem,
                       drawing_text, edit_columns, EDIT_DATA_TYPES, EDIT_KINDS, edit_rows, file_column, file_rows,
                       fill_default_axes, format_file_rows, format_rows, has_size_units, in_y_axis,
                       join_group, leave_group, mark_axis, NO_CHOICE, NO_X_UNIT, obs_text, reset_edits, set_drawing, set_size_unit,
                       size_column, shown_rows, size_unit, start_free_x, style_column, style_sample, STYLE_SAMPLE_SIZE,
                       suggest_table_names, table_x_units, turn_groups, turn_on, turn_on_x, x_groups, Y_AXES)

# "Manual Format": the columns of the table that it edits, with their titles and their choices (as the window shows
# them; none for the color, the size and the style, which have their own fields).
FORMAT_COLUMNS = {"user_data_type": ("Type", list(EDIT_DATA_TYPES)),
                  "user_draw_as": ("Draw As", ("Line", "Point", "Bar")), "user_color": ("Color", ()),
                  "user_line_size": ("Size", ()),
                  "user_line_style": ("Style", ())}
# "Manual Edit": the columns with a list of choices.
EDIT_CHOICES = {"user_kind": list(EDIT_KINDS), "user_data_type": list(EDIT_DATA_TYPES)}
# "Manual Edit": the grid column of each field, after "Enable" (1). The free x axis has the list "Column Y" in the place
# of "X Unit".
GRID_COLUMNS = {f"user_full_name{CURVE}": 2, f"user_full_name{COLUMN}": 2, "user_x_unit": 3, "ys": 3, "y_axes": 4,
                "user_unit": 5, "user_kind": 6, "user_data_type": 7, "user_wavelength": 8, "user_selected_fractions": 9,
                "pick": 10, "obs": 11}


def scrolled_frame(window, height):
    """A canvas with a scroll bar in the window and the frame in it: the canvas is as wide as the frame, and scrolls over
    all of it."""
    canvas = Canvas(window, height=height, highlightthickness=0)
    scroll_bar = Scrollbar(window, orient=VERTICAL, command=canvas.yview)
    canvas.configure(yscrollcommand=scroll_bar.set)
    scroll_bar.pack(side=RIGHT, fill=Y)
    canvas.pack(side=LEFT, fill=BOTH, expand=True)
    frame = Frame(canvas)
    canvas.create_window((0, 0), window=frame, anchor='nw')
    frame.bind('<Configure>', lambda event: canvas.configure(scrollregion=canvas.bbox('all'),
                                                             width=frame.winfo_reqwidth()))
    return canvas, frame


class AxisLabelsByFile:
    """Window "Axis Labels By File": the labels of the axes of each file, labels (file -> [X, Y1, Y2, Y3]); an axis with no
    curve ("") is off. OK gives the new ones to when_ok, as labels; Cancel closes with no change. The frame checks is for the
    options of the main window that change the labels (see show)."""

    def __init__(self, labels, when_ok):
        self.when_ok = when_ok
        self.window = Toplevel()
        self.window.title("Axis Labels By File")
        # While it is open, the main window waits.
        self.window.grab_set()
        self.checks = Frame(self.window)
        self.checks.pack(side=TOP, pady=5)
        buttons = Frame(self.window)
        buttons.pack(side=BOTTOM, pady=5)
        Button(buttons, text="OK", width=10, command=self.ok).pack(side=LEFT, padx=5)
        Button(buttons, text="Cancel", width=10, command=self.window.destroy).pack(side=LEFT, padx=5)
        _, rows = scrolled_frame(self.window, 300)
        for column, title in enumerate(("File", "X", "Y1", "Y2", "Y3")):
            Label(rows, text=title).grid(row=0, column=column, padx=2, pady=(6, 1))
        self.labels = labels
        self.texts = {file: [StringVar(value=text) for text in texts] for file, texts in labels.items()}
        for row, (file, texts) in enumerate(self.texts.items(), start=1):
            Label(rows, text=file).grid(row=row, column=0, sticky='w', padx=5)
            for column, text in enumerate(texts, start=1):
                Entry(rows, textvariable=text, width=28, state=NORMAL if text.get() else DISABLED).grid(
                    row=row, column=column, padx=2, pady=1)

    def show(self, labels):
        """Show other labels in the fields, but not in the ones where the user typed."""
        for file, texts in self.texts.items():
            for text, old_label, label in zip(texts, self.labels[file], labels[file]):
                if text.get() == old_label:
                    text.set(label)
        self.labels = labels

    def ok(self):
        self.when_ok({file: [text.get() for text in texts] for file, texts in self.texts.items()})
        self.window.destroy()


class ImportOptionsWindow:
    """Window "Import Options": how the files of the Source folder are read. options are the ones in use (ImportOptions);
    OK gives the new ones to when_ok, Cancel closes with no change."""
    title = "Import Options"

    def __init__(self, options, when_ok):
        self.when_ok = when_ok
        self.window = Toplevel()
        self.window.title(self.title)
        # While it is open, the main window waits.
        self.window.grab_set()
        rows = Frame(self.window)
        rows.pack(padx=10, pady=5)
        frames = []
        for row, text in enumerate(("Header lines:", "Separator:", "Encoding:")):
            Label(rows, text=text).grid(row=row, column=0, sticky='e', pady=3)
            frames.append(Frame(rows))
            frames[row].grid(row=row, column=1, sticky='w')
        header_row, separator_row, encoding_row = frames

        self.automatic = BooleanVar(self.window, value=options.header_lines is None)
        self.header = StringVar(self.window, value=options.header_lines or 0)
        for text, value in (("Automatic", True), ("Custom:", False)):
            Radiobutton(header_row, text=text, variable=self.automatic, value=value).pack(side=LEFT)
        Entry(header_row, textvariable=self.header, width=5).pack(side=LEFT)

        name = next((name for name, separator in SEPARATORS.items() if separator == options.separator), "Other")
        self.separator = StringVar(self.window, value=name)
        self.other = StringVar(self.window, value=options.separator if name == "Other" else "|")
        for text in (*SEPARATORS, "Other"):
            Radiobutton(separator_row, text=text, variable=self.separator, value=text).pack(side=LEFT)
        Entry(separator_row, textvariable=self.other, width=3).pack(side=LEFT)

        self.encoding = ttk.Combobox(encoding_row, values=list(ENCODINGS), state='readonly', width=12)
        self.encoding.set(next(name for name, encoding in ENCODINGS.items() if encoding == options.encoding))
        self.encoding.pack(side=LEFT)

        buttons = Frame(self.window)
        buttons.pack(pady=5)
        Button(buttons, text="OK", width=10, command=self.ok).pack(side=LEFT, padx=5)
        Button(buttons, text="Cancel", width=10, command=self.window.destroy).pack(side=LEFT, padx=5)

    def ok(self):
        # An empty field of the header lines is not the automatic one.
        options, problem = import_options("" if self.automatic.get() else self.header.get() or "?",
                                          self.other.get() if self.separator.get() == "Other" else self.separator.get(),
                                          self.encoding.get())
        if problem:
            messagebox.showwarning(self.title, problem, parent=self.window)
            return
        self.window.destroy()
        self.when_ok(options)


class ManualWindow:
    """What "Manual Edit" and "Manual Format" have in common: a window with a scroll bar that edits a copy (draft) of the
    table of the folder, "By Curve" in all the files of each curve or "By File" only in one. The rows are the curves
    (suffix CURVE) or the columns (COLUMN) of the table. OK gives the copy to when_ok; Cancel closes with no change.
    Each window has its title and makes its rows (show_rows)."""
    title = ""

    def __init__(self, table, suffix, when_ok):
        self.draft = table.copy()
        self.suffix = suffix
        self.when_ok = when_ok
        # The show function of each box "Enable" shown (see add_on_off_box), to show them again.
        self.on_off_boxes = []
        self.window = Toplevel()
        self.window.title(self.title)
        # While it is open, the main window waits: nothing changes the table under it.
        self.window.grab_set()
        buttons = Frame(self.window)
        buttons.pack(side=BOTTOM, pady=5)
        Button(buttons, text="OK", width=10, command=self.ok).pack(side=LEFT, padx=5)
        Button(buttons, text="Cancel", width=10, command=self.window.destroy).pack(side=LEFT, padx=5)
        self.mode = StringVar(value='curve')
        self.mode_row = mode_row = Frame(self.window)
        mode_row.pack(side=TOP, pady=5)
        Label(mode_row, text="Select By:").pack(side=LEFT, padx=5)
        # Without the circle (indicatoron) they look like buttons: the chosen one stays pressed.
        for text, value in (("File", 'file'), ("Curve", 'curve')):
            Radiobutton(mode_row, text=text, variable=self.mode, value=value, indicatoron=False, width=8,
                        selectcolor=mode_row.cget('background'), command=self.change_mode).pack(side=LEFT, padx=2)
        self.suggest_button = Button(mode_row, text="Suggest Names", command=self.suggest_names)
        self.suggest_button.pack(side=LEFT, padx=(20, 5))
        # Marked while every curve (or column) is on; a click turns them all on or off, in all the files.
        self.all_on = BooleanVar(self.window)
        self.all_rows = shown_rows(self.draft, suffix).index
        self.canvas, self.rows_frame = scrolled_frame(self.window, 400)

    def change_mode(self):
        self.show_rows()

    def suggest_names(self):
        """Name every row from the units of the copy of the table (see suggest_table_names)."""
        suggest_table_names(self.draft, self.suffix)
        self.show_rows()

    def add_enable_title(self, row, column):
        """Put on the grid the title "Enable": the one of the first row is the box of all the curves (all_on)."""
        title = Label(self.rows_frame, text="Enable") if row else Checkbutton(
            self.rows_frame, text="Enable", variable=self.all_on, command=self.enable_all)
        title.grid(row=row, column=column, padx=2, pady=(6, 1))

    def enable_all(self):
        self.turn_rows(self.all_rows, self.all_on.get())
        self.show_boxes()

    def turn_rows(self, rows, on):
        """Turn on or off rows of the copy of the table: the ones of a curve, of a file or all of them."""
        self.draft.loc[rows, "user_enabled"] = on
        if on and self.suffix == COLUMN:
            turn_on_x(self.draft)

    def is_on(self, rows):
        """True if any of the rows of the copy of the table is on."""
        return bool(self.draft.loc[rows, "user_enabled"].any())

    def show_all_on(self):
        self.all_on.set(bool(self.draft.loc[self.all_rows, "user_enabled"].all()))

    def show_boxes(self):
        """Show again the boxes "Enable", after a click on one of them."""
        for show in self.on_off_boxes:
            show()

    def add_on_off_box(self, row, column, rows, lock_fields=lambda on: None, title=""):
        """Put on the grid the box "Enable" of a curve (rows: its rows in the copy of the table): marked while it is on
        (user_enabled, which the options of the main window turn on and off too, see sync_enabled). A click turns it on
        or off in the copy of the table; a curve on that is in no axis has the one of its kind (see fill_default_axes).
        lock_fields(on) locks the fields of the row while it is off, and frees them while it is on. With a title it is the
        box of a file (rows: all its curves): it turns them all on or off, and is marked while any is on."""
        on = BooleanVar(self.rows_frame)

        def show():
            on.set(self.is_on(rows))
            self.show_all_on()
            lock_fields(on.get())

        def turn():
            self.turn_rows(rows, on.get())
            self.show_boxes()

        box = Checkbutton(self.rows_frame, text=title, variable=on, command=turn)
        box.grid(row=row, column=column, padx=2, pady=1, sticky='w' if title else '')
        # Kept with the box: a mark that Python lets go loses its check.
        box.on = on
        self.on_off_boxes.append(show)
        show()

    def ok(self):
        self.when_ok(self.draft)
        self.window.destroy()


class ManualEdit(ManualWindow):
    """Window "Manual Edit": "By Curve" shows a row for each curve of the folder (see edit_rows), "By File" each file
    with a row for each of its curves (see file_rows). Changing the mode writes in the copy of the table what was changed
    (see apply_edits and apply_file_edits) and shows its rows in the other mode. "Suggest Names" names the curves from
    their x units (see fill_full_names). The y axes of each curve are chosen too: by curve in all its files, by file only in
    one. With "Any Columns as X or Y" the rows are the columns, named from their units by "Suggest Names" (see
    fill_column_full_names), and "Set X", in the place of "Enable", gives a column a group: the columns of "Column Y",
    drawn against it, in the y axis chosen in its row (see turn_rows and add_group_list). An x column has only its name
    and its unit to edit. The first column, "Enable", turns each curve on or off for the plot (user_enabled, see
    add_on_off_box). use_file_units: "Use File Units" is marked."""
    title = "Manual Curve Edit"

    def __init__(self, table, suffix, when_ok, use_file_units, data, chosen_rows, x_unit, full_names, unreadable, convert_to):
        # The x unit of the plot, as in the main window: when_ok gets it with the table.
        super().__init__(table, suffix, lambda draft: when_ok(draft, self.x_unit.get()))
        # Until the first OK, the window starts with the full names: only in the copy of the table, so Cancel changes nothing.
        if full_names:
            copy_full_names(self.draft)
        self.x_unit = StringVar(self.window, value=x_unit)
        # "Obs" follows it (see show_obs). convert_to: the unit of "Convert X Unit To", "" if it is off.
        self.x_unit.trace_add('write', self.show_obs)
        self.convert_to = convert_to
        # The values of the files, for "Pick Values" (see scan_folder).
        self.data = data
        # The files that could not be read, (name, error): shown by file, after the others.
        self.unreadable = unreadable
        self.chosen_rows = chosen_rows
        self.use_file_units = use_file_units
        # Called by tkinter with the text that a nm field would have after a key: only digits, or empty, are accepted.
        self.only_digits = (self.window.register(lambda text: text == "" or text.isdecimal()), '%P')
        # The first grid column has the names of the files: the same width in both modes (see show_rows).
        self.rows_frame.grid_columnconfigure(0, minsize=200)
        # The mode of the rows shown, what they showed when made ((file, column_id) of the curve or index of the row ->
        # cells) and their fields.
        self.shown = {'mode': None, 'initial': {}, 'cells': {}}
        # The columns of fields. Another one, "Y Axes", chooses the y axes of each curve, in the copy of the table
        # (user_y1...): by curve in all its files, by file only in that file.
        self.titles_of = edit_columns(suffix)
        self.columns = list(self.titles_of)
        # With the free x axis, "Set X" and "Column Y" choose the group of each x column (user_x_column). A click there
        # can change the group of other rows: the show function of each row shown, to show them all again.
        self.free_columns = suffix == COLUMN
        # "Obs", with the problems of the curves: its titles, and (label, function that gives its text) of each row.
        self.obs_titles = []
        self.obs_labels = []
        self.group_boxes = []
        # The columns set as X that may have no group yet, which the table cannot tell: index of the row -> the y axes that
        # its group will have.
        self.new_groups = {}
        # The groups of the copy of the table (see x_groups), found again by find_axes.
        self.groups = {}
        # The rows (their index) of the copy of the table that are on and in a y axis, found again by find_axes.
        self.drawn_rows = set()
        # The lists of the y axes show the axes that the curves have in the plot (see find_axes).
        self.y_boxes = []
        self.axes_table = self.draft
        self.mode_row.pack(anchor='w')
        Button(self.mode_row, text="Reset Values", command=self.reset).pack(side=LEFT, padx=5)
        if self.free_columns:
            Checkbutton(self.mode_row, text="Enable All", variable=self.all_on, command=self.enable_all).pack(
                side=LEFT, padx=5, before=self.suggest_button)
        Label(self.mode_row, text="Plot Only With X in:").pack(side=LEFT, padx=(20, 2))
        box = ttk.Combobox(self.mode_row, textvariable=self.x_unit, state='readonly', width=6)
        box.config(postcommand=lambda: box.config(values=self.x_units()))
        box.pack(side=LEFT)
        self.show_rows()

    def select_as_in_files(self, event):
        """A click on a nm field with AS_IN_FILES selects all of it: it is not digits, so it can only be erased whole."""
        if event.widget.get() == AS_IN_FILES:
            event.widget.select_range(0, END)

    def x_units(self):
        """The x units of the curves, with the ones typed in the rows."""
        self.write_fields()
        return table_x_units(self.draft) or [NO_X_UNIT]

    def reset(self):
        # What was typed and not written yet goes away too. The free x axis has the units of the files.
        reset_edits(self.draft, self.suffix, self.use_file_units or self.free_columns)
        # On are again the curves that the options of the main window choose, as when the folder was chosen.
        self.draft["user_enabled"] = self.chosen_rows(self.draft)
        if self.free_columns:
            start_free_x(self.draft)
            self.new_groups.clear()
        self.show_rows()

    def rows_of(self, curve, index):
        """The rows of the copy of the table that a row of the window edits: the ones of the curve ((file, column_id) of
        one of its rows) in all its files, or only the row index if given."""
        if index is None:
            return curve_rows(self.draft, file_column(self.draft, *curve), self.suffix)
        return self.draft.index == index

    def add_titles(self, row):
        """Put on the grid row the titles of the columns: "Enable" first, then the fields and "Y Axes", and "Column Y" with
        the free x axis (see GRID_COLUMNS)."""
        self.add_enable_title(row, 1)
        titles = {**self.titles_of, "y_axes": "Y Axes"}
        if self.free_columns:
            titles.update({f"user_full_name{COLUMN}": "Column X", "ys": "Column Y", "y_axes": "Y Axis"})
        for column, title in titles.items():
            Label(self.rows_frame, text=title).grid(row=row, column=GRID_COLUMNS[column], padx=2, pady=(6, 1))
        self.obs_titles.append(Label(self.rows_frame, text="Obs"))
        self.obs_titles[-1].grid(row=row, column=GRID_COLUMNS["obs"], padx=2, pady=(6, 1))

    def add_obs(self, row, texts, values, curve, index):
        """Put on the grid row the text of "Obs" of a curve (see obs_text): it follows "X Unit" of the row, while it is typed,
        and "Plot Only With X in"."""
        rows = self.draft.index[self.rows_of(curve, index)]

        def text():
            if self.free_columns:  # it does not use the unit of the plot
                return obs_text(self.draft, rows)
            typed = texts["user_x_unit"].get()
            return obs_text(self.draft, rows, self.x_unit.get(), self.convert_to,
                            None if typed == values["user_x_unit"] else typed)

        label = Label(self.rows_frame)
        label.grid(row=row, column=GRID_COLUMNS["obs"], sticky='w', padx=2, pady=1)
        self.obs_labels.append((label, text))
        if not self.free_columns:
            texts["user_x_unit"].trace_add('write', self.show_obs)

    def show_obs(self, *_):
        """Show the problems of the curves again; the column is there only if one has any."""
        for label, text in self.obs_labels:
            label.config(text=text())
        shown = [label for label, _ in self.obs_labels if label["text"]]
        for label in (*self.obs_titles, *(label for label, _ in self.obs_labels)):
            if shown and (label in self.obs_titles or label in shown):
                label.grid()
            else:
                label.grid_remove()

    def find_axes(self):
        """Find the y axes of the curves again: a curve on in no axis has the one that the plot gives it (see
        fill_default_axes), written only in this copy. The columns of the free x axis have only the ones chosen."""
        self.axes_table = self.draft
        self.groups = x_groups(self.draft)
        self.drawn_rows = set(self.draft.index[self.draft["user_enabled"].astype(bool) & in_y_axis(self.draft)])
        if not self.free_columns:
            self.axes_table = self.draft.copy()
            fill_default_axes(self.axes_table)

    def show_boxes(self):
        """Show again the lists of the axes and the boxes "Enable", after a click on one of them."""
        self.find_axes()
        for show in (*self.group_boxes, *self.y_boxes, *self.on_off_boxes):
            show()
        self.show_free_all_on()

    def group_of(self, indexes):
        """The rows (their index) of the group of an x column, given its own rows (their index)."""
        return [index for one in indexes
                for index in self.groups.get((self.draft.at[one, "file"], self.draft.at[one, "column_id"]), ())]

    def drawn(self, indexes):
        """The rows (their index) that are on and in a y axis."""
        return [index for index in indexes if index in self.drawn_rows]

    def is_x(self, indexes):
        """True if the column (the index of its rows) is set as X: its group is on, or it has none yet."""
        return bool(self.drawn(self.group_of(indexes))) or any(index in self.new_groups for index in indexes)

    def is_on(self, rows):
        return self.is_x(self.draft.loc[rows].index) if self.free_columns else super().is_on(rows)

    def show_all_on(self):
        # With the free x axis, it is done only once for all the rows (see show_free_all_on).
        if not self.free_columns:
            super().show_all_on()

    def show_free_all_on(self):
        """With the free x axis, "Enable All" is marked while every column is set as X."""
        if self.free_columns:
            self.all_on.set(all(self.is_x([index]) for index in self.all_rows))

    def add_enable_title(self, row, column):
        if self.free_columns:
            Label(self.rows_frame, text="Set X").grid(row=row, column=column, padx=2, pady=(6, 1))
        else:
            super().add_enable_title(row, column)

    def turn_rows(self, rows, on):
        """With the free x axis, the columns are set as X, or not: then their groups keep their columns, off. The group of a
        column that has none yet will be in Y1."""
        if not self.free_columns:
            super().turn_rows(rows, on)
            return
        indexes = self.draft.loc[rows].index
        turn_groups(self.draft, self.draft.index.isin(indexes), self.group_of(indexes), on)
        for index in indexes:
            self.new_groups.pop(index, None)
        if on:
            turn_on(self.draft, self.draft.index.isin(indexes))
            self.new_groups.update({index: {1} for index in indexes if not self.group_of([index])})

    def group_axes(self, indexes):
        """The y axes (numbers) of the group of the x column (the index of its rows): the ones of its columns that are on,
        or of all of them if it is off, or, with no column yet, the ones that it will have."""
        group = self.group_of(indexes)
        if not group:
            return next((self.new_groups[index] for index in indexes if index in self.new_groups), set())
        return self.marked_axes(self.draft.loc[self.drawn(group) or group])

    def marked_axes(self, rows):
        """The y axes (numbers) marked in any of the rows of a table."""
        return {number for number, axis in enumerate(Y_AXES, start=1) if rows[axis].astype(bool).any()}

    def add_group_list(self, row, curve, index=None):
        """Put on the grid the list "Column Y" of a column of the free x axis: the columns of its group, drawn against it. The
        list is on only while the column is set as X. A column is in one group only (see join_group). With no column in its
        group, an X is not plotted."""
        rows = pd.Series(self.rows_of(curve, index), index=self.draft.index, dtype=bool)
        indexes = list(self.draft.index[rows])
        button = Menubutton(self.rows_frame, relief=RAISED, width=20)
        menu = Menu(button, tearoff=0)
        button.config(menu=menu)
        button.grid(row=row, column=GRID_COLUMNS["ys"], padx=2, pady=1)

        def other_columns():
            """(name, index of its rows) of the columns that can be in the group: all but the x column."""
            table = self.draft if index is None else self.draft[self.draft["file"] == curve[0]]
            return [(name, others) for name, others in format_rows(table, self.suffix) if not set(indexes) & set(others)]

        def show_group():
            group = self.group_of(indexes)
            group = self.draft.loc[self.drawn(group) or group]
            names = list(dict.fromkeys(zip(group[f"user_full_name{self.suffix}"], group["user_unit"])))
            more = f" +{len(names) - 1}" if len(names) > 1 else ""
            button.config(text=f"{names[0][0]} ({names[0][1]}){more}" if names else NO_CHOICE,
                          state=NORMAL if self.is_x(indexes) else DISABLED)

        def click_y(others, on):
            axes = {min(self.group_axes(indexes) or {1})}
            # It is still an X when the last column leaves the group.
            self.new_groups.update({one: axes for one in indexes})
            if on:
                join_group(self.draft, rows, self.draft.index.isin(others), axes)
            else:
                leave_group(self.draft, self.draft.index.isin(set(others) & set(self.group_of(indexes))))
            self.show_boxes()

        def fill_menu():
            # The names may have been typed and not written yet.
            self.write_fields()
            menu.delete(0, END)
            group = set(self.drawn(self.group_of(indexes)))
            # Kept with the button: a mark that Python lets go loses its check.
            button.marks = []
            for name, others in other_columns():
                mark = BooleanVar(button, value=bool(group & set(others)))
                button.marks.append(mark)
                menu.add_checkbutton(label=name, variable=mark,
                                     command=lambda others=others, mark=mark: click_y(others, mark.get()))

        menu.config(postcommand=fill_menu)
        self.group_boxes.append(show_group)
        show_group()

    def add_axes_box(self, row, column, curve, index=None):
        """Put on the grid the list of the y axes of the curve, to mark them in the copy of the table (see rows_of and
        mark_axis). Its button shows the marked ones, e.g. "Y1, Y3". With the free x axis, only one can be chosen, in the row
        of an X, for its whole group; the list of the other rows only shows theirs."""
        button = Menubutton(self.rows_frame, relief=RAISED, width=10)
        menu = Menu(button, tearoff=0)
        button.config(menu=menu)
        button.grid(row=row, column=column, padx=2, pady=1)
        rows = self.rows_of(curve, index)
        indexes = list(self.draft.index[rows])

        def shown_axes():
            if self.free_columns and (self.is_x(indexes) or not self.drawn(indexes)):
                return self.group_axes(indexes)
            shown = self.axes_table.loc[rows]
            return self.marked_axes(shown[shown["user_enabled"].astype(bool)])

        def show_axes():
            axes = shown_axes()
            button.config(text=", ".join(f"Y{number}" for number in sorted(axes)) or NO_CHOICE)
            if self.free_columns:
                button.config(state=NORMAL if self.is_x(indexes) else DISABLED)
                button.marks[0].set(min(axes) if len(axes) == 1 else 0)
            else:
                for number, mark in enumerate(button.marks, start=1):
                    mark.set(number in axes)

        def click_axes(numbers, on):
            # From the first click, the axes of all the curves are the ones shown, written in the copy of the table.
            fill_default_axes(self.draft)
            for number in numbers:
                mark_axis(self.draft, rows, number, on)
            self.show_boxes()

        def choose_group_axis(number):
            self.new_groups.update({one: {number} for one in indexes})
            self.draft.loc[self.drawn(self.group_of(indexes)), Y_AXES] = [number == one for one in (1, 2, 3)]
            self.show_boxes()

        # Kept with the button: a mark that Python lets go loses its check.
        if self.free_columns:
            button.marks = [IntVar(button)]
            for number in (1, 2, 3):
                menu.add_radiobutton(label=f"Y{number}", variable=button.marks[0], value=number,
                                     command=lambda number=number: choose_group_axis(number))
        else:
            button.marks = [BooleanVar(button) for _ in Y_AXES]
            menu.add_command(label=NO_CHOICE, command=lambda: click_axes((1, 2, 3), False))
            for number in (1, 2, 3):
                menu.add_checkbutton(label=f"Y{number}", variable=button.marks[number - 1],
                                     command=lambda number=number: click_axes((number,), number not in shown_axes()))
        self.y_boxes.append(show_axes)
        show_axes()

    def add_row(self, row, values, curve, index=None):
        """Put on the grid row, from the grid column 1, the box "Enable" of the curve (see add_on_off_box and rows_of),
        the fields of one row of the window, with its values, and the list of the y axes of the curve (see add_axes_box),
        and "Column Y" with the free x axis; return their texts. The fields can be changed only
        while the box is marked; the lists of the axes always, so a curve can be put in an axis."""
        texts = {column: StringVar(value=values[column]) for column in self.titles_of}
        first_kind, first_data_type = values.get("user_kind"), values.get("user_data_type")
        fields = {}
        for column in self.columns:
            if column in EDIT_CHOICES:
                fields[column] = ttk.Combobox(self.rows_frame, textvariable=texts[column], values=EDIT_CHOICES[column],
                                              state='readonly', width=11)
            else:
                fields[column] = Entry(self.rows_frame, textvariable=texts[column],
                                       width=40 if column == f"user_full_name{self.suffix}" else 10)
                if column == "user_wavelength":
                    fields[column].config(validate='key', validatecommand=self.only_digits)
                    fields[column].bind('<ButtonRelease-1>', self.select_as_in_files)
            fields[column].grid(row=row, column=GRID_COLUMNS[column], padx=2, pady=1)
        # The values in the files of the row: the type chosen here may not be in the copy of the table yet.
        fields["pick"] = Button(self.rows_frame, text="Pick Values", command=lambda: pick_fractions(folder_fractions(
            self.draft.loc[self.rows_of(curve, index)].assign(user_data_type="categorical"), self.data),
            texts["user_selected_fractions"], self.window))
        fields["pick"].grid(row=row, column=GRID_COLUMNS["pick"], padx=2, pady=1)
        self.add_axes_box(row, GRID_COLUMNS["y_axes"], curve, index)
        if self.free_columns:
            self.add_group_list(row, curve, index)
        self.add_obs(row, texts, values, curve, index)

        def follow_kind(*_):
            # The nm field is on only with UV, and the selected names only with the type Text.
            is_text = texts["user_data_type"].get() == "Text"
            for column, on in (("user_wavelength", texts["user_kind"].get() == "UV"),
                               ("user_selected_fractions", is_text), ("pick", is_text)):
                fields[column].config(state=NORMAL if on else DISABLED)
            fraction = texts["user_kind"].get() == "Fraction"
            # A curve that becomes a fraction, or stops being one, gets the other type, as write_cells does: it is not a
            # choice of the user, so it is the value that the window showed.
            data_type = first_data_type if fraction == (first_kind == "Fraction") else (
                "Text" if fraction else "Numeric")
            if data_type != values["user_data_type"]:
                values["user_data_type"] = data_type
                texts["user_data_type"].set(data_type)

        def lock_fields(plotted):
            # Locked fields still show their values. With the free x axis, the fields of a column are free if it is an X or
            # in a group that is on; if it is only an X, it is not a curve: it has only its name and its unit.
            is_curve = not self.free_columns or bool(self.drawn(self.draft.index[self.rows_of(curve, index)]))
            plotted = plotted or (self.free_columns and is_curve)
            for column, field in fields.items():
                if not plotted or not (is_curve or column in (f"user_full_name{self.suffix}", "user_unit")):
                    field.config(state=DISABLED)
                else:
                    field.config(state='readonly' if column in EDIT_CHOICES else NORMAL)
            if plotted and is_curve:
                follow_kind()

        texts["user_kind"].trace_add('write', follow_kind)
        texts["user_data_type"].trace_add('write', follow_kind)
        self.add_on_off_box(row, 1, self.rows_of(curve, index), lock_fields)
        return texts

    def show_rows(self):
        """Make the rows of the mode chosen from the copy of the table, in place of the ones shown: by curve, the titles
        of the columns on top; by file, a row for each file with its name and the titles of the columns, the fields of
        its curves under them. The first grid column, of the names of the files, is there in both modes (empty by
        curve), so the columns and the window keep their place when the mode changes."""
        for child in self.rows_frame.winfo_children():
            child.destroy()
        self.group_boxes.clear()
        self.y_boxes.clear()
        self.on_off_boxes.clear()
        self.obs_titles.clear()
        self.obs_labels.clear()
        self.find_axes()
        if self.mode.get() == 'curve':
            self.add_titles(0)
            initial = dict(edit_rows(self.draft, self.suffix))
            cells = {curve: self.add_row(row, values, curve)
                     for row, (curve, values) in enumerate(initial.items(), start=1)}
        else:
            initial = {}
            cells = {}
            row = 0
            for file, curves in file_rows(self.draft, self.suffix):
                self.add_on_off_box(row, 0, [index for index, _ in curves], title=f"File: {file}")
                self.add_titles(row)
                row += 1
                for index, values in curves:
                    initial[index] = values
                    curve = (self.draft.at[index, "file"], self.draft.at[index, "column_id"])
                    cells[index] = self.add_row(row, values, curve, index)
                    row += 1
            for row, (file, error) in enumerate(self.unreadable, start=row):
                Label(self.rows_frame, text=f"File: {file}").grid(row=row, column=0, sticky='w', padx=2, pady=(6, 1))
                Label(self.rows_frame, text=f"Not read: {error}").grid(
                    row=row, column=1, columnspan=GRID_COLUMNS["obs"], sticky='w', padx=2, pady=(6, 1))
        self.show_free_all_on()
        self.show_obs()
        self.shown.update(mode=self.mode.get(), initial=initial, cells=cells)
        self.canvas.yview_moveto(0)

    def write_fields(self):
        """Write in the copy of the table what was changed in the rows shown."""
        edited = {key: {column: text.get() for column, text in texts.items()}
                  for key, texts in self.shown['cells'].items()}
        if self.shown['mode'] == 'curve':
            apply_edits(self.draft, self.shown['initial'], edited, self.use_file_units, self.suffix)
        else:
            apply_file_edits(self.draft, self.shown['initial'], edited, self.use_file_units)

    def change_mode(self):
        if self.mode.get() != self.shown['mode']:
            self.write_fields()
            self.show_rows()

    def suggest_names(self):
        self.write_fields()
        super().suggest_names()

    def ok(self):
        self.write_fields()
        super().ok()


class SelectedFormat:
    """What "Name Selected Format" and "Mark Selected Format" have in common: a window with a part of the format of the selected
    fractions. values are the ones of SELECTED_FORMAT_DEFAULTS; OK gives them to when_ok, with what was changed, and
    Cancel closes with no change. Each window has its title and makes its rows (make_fields)."""
    title = ""

    def __init__(self, values, when_ok):
        self.when_ok = when_ok
        self.texts = {name: StringVar(value=value) for name, value in values.items()}
        self.window = Toplevel()
        self.window.title(self.title)
        # While it is open, the main window waits.
        self.window.grab_set()
        self.make_fields()
        buttons = Frame(self.window)
        buttons.pack(side=TOP, pady=10)
        Button(buttons, text="OK", width=10, command=self.ok).pack(side=LEFT, padx=5)
        Button(buttons, text="Cancel", width=10, command=self.window.destroy).pack(side=LEFT, padx=5)

    def make_row(self):
        """A new row of the window: the frame of its fields."""
        row = Frame(self.window)
        row.pack(side=TOP, anchor='w', padx=10, pady=3)
        return row

    def add_field(self, row, setting):
        Label(row, text=f"{SELECTED_FORMAT_FIELDS[setting][0]}:").pack(side=LEFT, padx=(5, 2))
        field = Entry(row, textvariable=self.texts[setting], width=5)
        field.pack(side=LEFT, padx=(2, 10))
        return field

    def add_size_field(self, row, setting):
        """A field with the list of its unit, "pt" or "%": another unit puts its default value in the field. Returns the
        field and the list."""
        field = self.add_field(row, setting)
        unit_name, _, defaults = SELECTED_SIZE_UNITS[setting]
        unit = self.texts[unit_name]
        box = ttk.Combobox(row, textvariable=unit, values=list(defaults), state='readonly', width=3)
        box.pack(side=LEFT, padx=(0, 10))
        shown_unit = unit.get()

        def use_default(event):
            nonlocal shown_unit
            # The same unit chosen again keeps what was typed.
            if unit.get() != shown_unit:
                shown_unit = unit.get()
                self.texts[setting].set(str(defaults[shown_unit]))

        box.bind('<<ComboboxSelected>>', use_default)
        return field, box

    def ok(self):
        values ={name: text.get() for name, text in self.texts.items()}
        problem = selected_format_problem(values)
        if problem:
            messagebox.showwarning(self.title, problem, parent=self.window)
            return
        self.when_ok(values)
        self.window.destroy()


class NamesFormat(SelectedFormat):
    """Window "Name Selected Format": the size and the position of the names of the selected fractions."""
    title = "Name Selected Format"

    def make_fields(self):
        row = self.make_row()
        self.add_field(row, "selected_label_size")
        self.add_field(row, "selected_label_size_ratio")
        row = self.make_row()
        self.add_field(row, "selected_label_distance")
        self.add_field(row, "selected_label_center")


class MarksFormat(SelectedFormat):
    """Window "Mark Selected Format": how the marks of the selected fractions are drawn."""
    title = "Mark Selected Format"

    def make_fields(self):
        row = self.make_row()
        Label(row, text="Draw as:").pack(side=LEFT, padx=(5, 2))
        for text, value in (("Bar", 'bar'), ("Line", 'line'), ("Dots", 'point')):
            Radiobutton(row, text=text, variable=self.texts["selected_draw_as"], value=value,
                        command=self.lock_sizes).pack(side=LEFT)
        row = self.make_row()
        # The size of each drawing: its field and the list of its unit.
        self.sizes = {drawing: self.add_size_field(row, setting) for drawing, setting in SIZE_OF_DRAWING.items()}
        self.lock_sizes()
        row = self.make_row()
        self.add_field(row, "selected_bar_height")
        self.add_field(row, "selected_bar_opacity")

    def lock_sizes(self):
        """Only the size of the drawing chosen in "Draw as" can be changed."""
        for drawing, (field, box) in self.sizes.items():
            chosen = drawing == self.texts["selected_draw_as"].get()
            field.config(state=NORMAL if chosen else DISABLED)
            box.config(state='readonly' if chosen else DISABLED)


def pick_title(fractions):
    return "Pick Fractions" if fractions else "Pick Values"


def pick_fractions(names, text, window, fractions=True):
    """Open "Pick Fractions" or, with fractions False, "Pick Values" with the values of names, for the text (StringVar) of
    a field of the window, or tell why it cannot. The warning is of that window: else the main one would come to the front
    and hide it."""
    problem = fractions_list_problem(names, fractions)
    if problem:
        messagebox.showwarning(pick_title(fractions), problem, parent=window)
    else:
        ChooseFractions(names, parse_selected_fractions(text.get()), text.set, fractions)


class ChooseFractions:
    """Window "Pick Fractions" or, with fractions False, "Pick Values" (with no "Deselect Non-Fractions"): a list of the
    values of names to mark, with the ones in chosen marked. OK gives the marked ones to when_ok, as the text of the field
    "Selected Fractions" or "Selected Values"; Cancel closes with no change."""

    def __init__(self, names, chosen, when_ok, fractions=True):
        self.when_ok = when_ok
        self.fractions = fractions
        self.window = Toplevel()
        self.window.title(pick_title(fractions))
        # While it is open, the window that opened it waits; "Manual Edit" then goes on keeping the main window waiting.
        opener = self.window.grab_current()
        if opener:
            self.window.bind('<Destroy>', lambda event: opener.grab_set())
        self.window.grab_set()
        self.names = names

        top = Frame(self.window)
        top.pack(side=TOP, fill=X, pady=5)
        for text, on in (("Select All", True), ("Deselect All", False)):
            Button(top, text=text, command=lambda on=on: self.mark(range(len(names)), on)).pack(
                side=LEFT, expand=True, padx=5)
        # While it is marked, Select All leaves out the names that are not of fractions; they can be marked by hand.
        self.only_fractions = BooleanVar(self.window, value=fractions)
        if fractions:
            Checkbutton(top, text="Deselect Non-Fractions", variable=self.only_fractions,
                        command=lambda: self.mark(sorted(self.marked), True)).pack(side=LEFT, expand=True, padx=5)
        buttons = Frame(self.window)
        buttons.pack(side=BOTTOM, pady=5)
        Button(buttons, text="OK", width=10, command=self.ok).pack(side=LEFT, padx=5)
        Button(buttons, text="Cancel", width=10, command=self.window.destroy).pack(side=LEFT, padx=5)

        # One table with the boxes in its texts, and not a Checkbutton for each name: a curve can have thousands of names.
        # A Listbox would measure all of them again at each click. The id of each row is the index of its name.
        scroll_bar = Scrollbar(self.window, orient=VERTICAL)
        self.table = ttk.Treeview(self.window, show='tree', selectmode='none', height=15, yscrollcommand=scroll_bar.set)
        self.table.column('#0', width=300)
        self.table.bind('<Button-1>', self.click)
        scroll_bar.config(command=self.table.yview)
        scroll_bar.pack(side=RIGHT, fill=Y)
        self.table.pack(side=LEFT, fill=BOTH, expand=True)
        chosen = set(chosen)
        self.marked = {index for index, name in enumerate(names) if name in chosen}
        for index in range(len(names)):
            self.table.insert('', END, iid=index, text=self.boxed_name(index))

    def boxed_name(self, index):
        return f"{'☑' if index in self.marked else '☐'} {self.names[index]}"

    def set_mark(self, index, on):
        if on != (index in self.marked):
            self.marked ^= {index}
            self.table.item(index, text=self.boxed_name(index))

    def click(self, event):
        row = self.table.identify_row(event.y)
        if row:  # "" under the last name
            self.set_mark(int(row), int(row) not in self.marked)

    def mark(self, indexes, on):
        """Mark (on) or unmark the names of the indexes; with "Deselect Non-Fractions", the ones that are not of fractions
        are always unmarked."""
        only_fractions = self.only_fractions.get()
        for index in indexes:
            self.set_mark(index, on and not (only_fractions and is_non_fraction(self.names[index])))

    def ok(self):
        text = ",".join(self.names[index] for index in sorted(self.marked))
        problem = selected_fractions_problem(text, self.fractions)
        if problem:
            messagebox.showwarning(pick_title(self.fractions), problem, parent=self.window)
            return
        self.when_ok(text)
        self.window.destroy()


class ManualFormat(ManualWindow):
    """Window "Manual Format": the name of each curve (or column) and how it is drawn (FORMAT_COLUMNS). A choice is
    written in the copy of the table as soon as it is made (set_drawing). The first column, "Enable", turns each curve on
    or off for the plot, as in "Manual Edit" (see add_on_off_box): the fields of a curve that is off are locked."""
    title = "Manual Curve Format"

    def __init__(self, table, suffix, when_ok):
        super().__init__(table, suffix, when_ok)
        # The rows of each curve shown and the function that tells what is wrong with its size (None if fine), for OK.
        self.size_fields = []
        # The samples of the styles, kept while the window is open: a picture that Python lets go disappears. no_style
        # is an empty one, so a button with a text is as big as the others.
        self.style_images = {}
        self.no_style = PhotoImage(width=STYLE_SAMPLE_SIZE[0], height=STYLE_SAMPLE_SIZE[1])
        self.show_rows()

    def name_field(self, rows):
        """The name of the rows (their index) of a curve, written while it is typed, and its unit."""
        column = f"user_full_name{self.suffix}"
        field = Frame(self.rows_frame)
        text = StringVar(value=drawing_text(self.draft, rows, column))
        Entry(field, textvariable=text, width=40).pack(side=LEFT)
        Label(field, text=f"({self.draft.at[rows[0], 'user_unit']})").pack(side=LEFT)
        text.trace_add('write', lambda *_: set_drawing(self.draft, rows, column, text.get().strip()))
        return field

    def choice_field(self, rows, column):
        """The list of choices of one column for the rows (their index) of a curve."""
        field = ttk.Combobox(self.rows_frame, values=FORMAT_COLUMNS[column][1], state='readonly', width=12)
        field.set(drawing_text(self.draft, rows, column))
        field.bind('<<ComboboxSelected>>', lambda event: set_drawing(
            self.draft, rows, column, EDIT_DATA_TYPES.get(field.get(), field.get().lower())))
        return field

    def link_to_choice(self, choice_field, *show_functions):
        """What is chosen in choice_field changes other fields of its curve: show_functions show them again."""
        def follow_choice(*_):
            for show in show_functions:
                show()

        choice_field.bind('<<ComboboxSelected>>', follow_choice, add='+')
        follow_choice()

    def sample_image(self, column, style):
        """The picture of a style (see style_sample), made only once: it is kept in style_images."""
        if (column, style) not in self.style_images:
            self.style_images[column, style] = PhotoImage(data=style_sample(column, style))
        return self.style_images[column, style]

    def style_field(self, rows):
        """The style of the rows of a curve: a button with the sample of its line or of its points, which opens the
        samples of all of them; off with no style to choose (see style_column). Returns the button and the function that
        shows the style again."""
        button = Menubutton(self.rows_frame, relief=RAISED, compound='center')
        menu = Menu(button, tearoff=0)
        button.config(menu=menu)

        def write_style(column, style):
            set_drawing(self.draft, rows, column, style)
            show_style()

        def show_style():
            column = style_column(self.draft, rows)
            menu.delete(0, END)
            if column is None:
                button.config(image=self.no_style, text="", state=DISABLED)
                return
            for style in LINE_STYLES if column == "user_line_style" else MARKERS:
                menu.add_command(image=self.sample_image(column, style),
                                 command=lambda style=style: write_style(column, style))
            style = drawing_text(self.draft, rows, column)
            if style == AS_IN_FILES:
                button.config(image=self.no_style, text=AS_IN_FILES, state=NORMAL)
            else:
                button.config(image=self.sample_image(column, style), text="", state=NORMAL)

        return button, show_style

    def color_field(self, rows):
        """The color of the rows of a curve: a sample of it and a button to choose it, or the automatic one."""
        field = Frame(self.rows_frame)
        sample = Label(field, width=2, relief=SUNKEN)
        sample.pack(side=LEFT, padx=(0, 2))
        no_color = sample.cget('background')
        button = Menubutton(field, relief=RAISED, width=10)
        button.pack(side=LEFT)
        menu = Menu(button, tearoff=0)
        button.config(menu=menu)

        def show_color():
            text = drawing_text(self.draft, rows, "user_color")
            button.config(text=text)
            sample.config(background=no_color if text in (AUTO_COLOR, AS_IN_FILES) else text)

        def write_color(color):
            set_drawing(self.draft, rows, "user_color", color)
            show_color()

        def choose_color():
            color = colorchooser.askcolor(parent=self.window)[1]
            if color:
                write_color(color)

        menu.add_command(label=AUTO_COLOR, command=lambda: write_color(""))
        menu.add_command(label="Choose...", command=choose_color)
        show_color()
        return field

    def size_field(self, rows):
        """The size of the rows of a curve: of its lines or points (pt), or of its bars (%), see size_column. It is
        written while it is typed, if it is a size (OK checks it). The fractions have the list of the units in place of
        the unit (see has_size_units). Returns the field and the function that shows the size again; with bars and lines
        in the same curve, or with the two units, the field is off."""
        field = Frame(self.rows_frame)
        text = StringVar()
        entry = Entry(field, textvariable=text, width=8)
        entry.pack(side=LEFT)
        unit_label = Label(field, width=2, anchor='w')
        unit_box = ttk.Combobox(field, values=["pt", "%"], state='readonly', width=3)

        def problem():
            if size_column(self.draft, rows) is None or text.get() == AS_IN_FILES:
                return None
            return curve_size_problem(self.draft, rows, text.get())

        def write_size(*_):
            column = size_column(self.draft, rows)
            # The size that show_size shows is not a choice of the user.
            if column and problem() is None and text.get() not in (AS_IN_FILES, drawing_text(self.draft, rows, column)):
                set_drawing(self.draft, rows, column, float(text.get()))

        def show_size():
            column = size_column(self.draft, rows)
            unit = size_unit(self.draft, rows)
            one_unit = unit in ("pt", "%")
            text.set(drawing_text(self.draft, rows, column) if one_unit else AS_IN_FILES)
            entry.config(state=NORMAL if one_unit else DISABLED)
            unit_label.config(text=unit if one_unit else "")
            unit_box.set(unit if one_unit else "")
            with_list = column is not None and has_size_units(self.draft, rows)
            (unit_label if with_list else unit_box).pack_forget()
            (unit_box if with_list else unit_label).pack(side=LEFT)

        def write_unit(event):
            # The same unit chosen again keeps what was typed.
            if unit_box.get() != size_unit(self.draft, rows):
                set_size_unit(self.draft, rows, unit_box.get())
                show_size()

        unit_box.bind('<<ComboboxSelected>>', write_unit)
        text.trace_add('write', write_size)
        self.size_fields.append((rows, problem))
        return field, show_size

    def lock_function(self, fields, *show_functions):
        """The function that locks (False) or frees (True) the fields of a curve, for add_on_off_box. show_functions show
        again the fields that can be off for another reason (the size and the style)."""
        def lock_fields(on):
            for field in fields:
                for widget in [field, *field.winfo_children()]:
                    # A Combobox is an Entry too.
                    if isinstance(widget, ttk.Combobox):
                        widget.config(state='readonly' if on else DISABLED)
                    elif isinstance(widget, (Entry, Menubutton)):
                        widget.config(state=NORMAL if on else DISABLED)
            if on:
                for show in show_functions:
                    show()

        return lock_fields

    def show_rows(self):
        """Make the rows of the mode chosen from the copy of the table, in place of the ones shown."""
        for child in self.rows_frame.winfo_children():
            child.destroy()
        self.size_fields.clear()
        self.on_off_boxes.clear()
        blocks = [("", format_rows(self.draft, self.suffix))] if self.mode.get() == 'curve' else format_file_rows(
            self.draft, self.suffix)
        grid_row = 0
        for file, curves in blocks:
            self.add_enable_title(grid_row, 0)
            if file:
                self.add_on_off_box(grid_row, 1, [index for _, rows in curves for index in rows], title=f"File: {file}")
            else:
                Label(self.rows_frame, text="Name").grid(row=grid_row, column=1, sticky='w', padx=2, pady=(6, 1))
            for grid_column, (column_title, _) in enumerate(FORMAT_COLUMNS.values(), start=2):
                Label(self.rows_frame, text=column_title).grid(row=grid_row, column=grid_column, padx=2, pady=(6, 1))
            for grid_row, (_, rows) in enumerate(curves, start=grid_row + 1):
                name_field = self.name_field(rows)
                name_field.grid(row=grid_row, column=1, sticky='w', padx=(2, 10), pady=1)
                fields = {}
                for grid_column, column in enumerate(FORMAT_COLUMNS, start=2):
                    if column == "user_color":
                        field = self.color_field(rows)
                    elif column == "user_line_size":
                        field, show_size = self.size_field(rows)
                    elif column == "user_line_style":
                        field, show_style = self.style_field(rows)
                    else:
                        field = self.choice_field(rows, column)
                    field.grid(row=grid_row, column=grid_column, padx=2, pady=1)
                    fields[column] = field
                self.link_to_choice(fields["user_draw_as"], show_size, show_style)
                self.link_to_choice(fields["user_data_type"], show_size)
                self.add_on_off_box(grid_row, 0, rows,
                                    self.lock_function([name_field, *fields.values()], show_size, show_style))
            grid_row += 1
        self.canvas.yview_moveto(0)

    def ok(self):
        for rows, problem in self.size_fields:
            # The size of a curve that is off cannot be corrected: what was typed in it was not written.
            if self.draft.loc[rows, "user_enabled"].any() and problem():
                # The name as it is now: it may have been typed in this window.
                name = format_rows(self.draft.loc[rows], self.suffix)[0][0]
                messagebox.showwarning(self.title, f"{name}: {problem()}", parent=self.window)
                return
        super().ok()
