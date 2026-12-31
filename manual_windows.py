"""The smaller windows of the main window, to edit by hand: "Manual Curve Edit", "Manual Curve Format", the formats of the
selected values, "Pick Values" and "Axis Labels By File". While one is open, the main window waits. What the first two change is
in edit_model.py."""
from PySide6.QtCore import QRegularExpression, QSize, Qt
from PySide6.QtGui import QColor, QIcon, QPixmap, QRegularExpressionValidator
from PySide6.QtWidgets import (QButtonGroup, QColorDialog, QDialog, QGridLayout, QLabel, QLineEdit, QListWidget,
                               QListWidgetItem, QMenu, QPushButton, QScrollArea, QVBoxLayout, QWidget)

import qt_widgets
from edit_model import EditDraft, TableDraft
from gui_rules import (AS_IN_FILES, AUTO_COLOR, curve_size_problem, drawing_text, EDIT_DATA_TYPES, EDIT_KINDS,
                       edit_columns, folder_fractions, has_size_units, NO_CHOICE, obs_text, SELECTED_FORMAT_FIELDS,
                       selected_format_problem, SELECTED_SIZE_UNITS, set_drawing, set_size_unit, size_column,
                       SIZE_OF_DRAWING, size_unit, style_column, style_sample, STYLE_SAMPLE_SIZE)
from plotting import is_non_fraction, LINE_STYLES, MARKERS, parse_selected_fractions
from qt_widgets import check, choice, ChoiceBox, field, grid, named, radio_buttons, row, section
from reader import COLUMN, CURVE

# "Manual Curve Edit": the width of the fields, and the ones with a list of choices.
EDIT_WIDTHS = {f"user_full_name{CURVE}": 200, f"user_full_name{COLUMN}": 200, "user_x_unit": 64, "user_unit": 64,
               "user_kind": 125, "user_data_type": 100, "user_wavelength": 80, "user_selected_fractions": 110}
EDIT_CHOICES = {"user_kind": list(EDIT_KINDS), "user_data_type": list(EDIT_DATA_TYPES)}
DRAWINGS = ("Line", "Point", "Bar")


def text_of(widget):
    return widget.currentText() if isinstance(widget, ChoiceBox) else widget.text()


class SmallWindow(QDialog):
    """A window with OK and Cancel. OK calls problem, and closes the window only if it gives None."""

    def __init__(self, parent, title):
        super().__init__(parent)
        self.setWindowTitle(title)
        self.box = QVBoxLayout(self)
        self.box.setContentsMargins(20, 16, 20, 16)
        self.box.setSpacing(12)
        self.ok_button, self.cancel_button = QPushButton("OK"), QPushButton("Cancel")
        # Enter in a field does not close the window.
        for button in (self.ok_button, self.cancel_button):
            button.setAutoDefault(False)
        self.ok_button.clicked.connect(self.ok)
        self.cancel_button.clicked.connect(self.reject)

    def fill(self, *widgets):
        for widget in (*widgets, row(self.ok_button, self.cancel_button)):
            self.box.addWidget(widget)

    def problem(self):
        """Why OK cannot close the window, or None."""
        return None

    def ok(self):
        problem = self.problem()
        if problem:
            qt_widgets.warn(self, self.windowTitle(), problem)
        else:
            self.accept()


class PickValuesDialog(SmallWindow):
    """Window "Pick Values" (or "Pick Fractions"): the values of the curves of text, to mark the selected ones. After OK, chosen has
    the marked ones."""

    def __init__(self, parent, names, chosen, fractions=False):
        super().__init__(parent, "Pick Fractions" if fractions else "Pick Values")
        self.resize(360, 440)
        self.chosen = chosen
        self.list = QListWidget()
        for name in names:
            item = QListWidgetItem(name)
            item.setFlags(Qt.ItemIsEnabled | Qt.ItemIsUserCheckable)
            item.setCheckState(Qt.Checked if name in chosen else Qt.Unchecked)
            self.list.addItem(item)
        select_all, deselect_all = QPushButton("Select All"), QPushButton("Deselect All")
        for button, state in ((select_all, Qt.Checked), (deselect_all, Qt.Unchecked)):
            button.setAutoDefault(False)
            button.clicked.connect(lambda checked, state=state: self.mark(state))
        # While it is on, Select All leaves out the names that are not of fractions; they can be marked by hand.
        self.only_fractions = check("Deselect Non-Fractions", fractions)
        self.only_fractions.setVisible(fractions)
        self.fill(row(select_all, deselect_all, self.only_fractions), self.list)

    def items(self):
        return [self.list.item(position) for position in range(self.list.count())]

    def mark(self, state):
        for item in self.items():
            left_out = self.only_fractions.isChecked() and is_non_fraction(item.text())
            item.setCheckState(Qt.Unchecked if left_out else state)

    def accept(self):
        self.chosen = [item.text() for item in self.items() if item.checkState() == Qt.Checked]
        super().accept()


class AxisLabelsByFile(SmallWindow):
    """Window "Axis Labels By File": the labels of the axes of each file (file -> [X, Y1, Y2, Y3]); an axis with no curve ("") is
    off. options are switches of the main window that change the labels (see show_labels)."""

    def __init__(self, parent, labels, *options):
        super().__init__(parent, "Axis Labels By File")
        self.resize(980, 420)
        self.labels = labels
        content = named(QWidget(), 'strip')
        layout = QGridLayout(content)
        layout.setHorizontalSpacing(8)
        for column_number, title in enumerate(("FILE", "X", "Y1", "Y2", "Y3")):
            layout.addWidget(section(title), 0, column_number)
        self.fields = {}
        for row_number, (file, texts) in enumerate(labels.items(), start=1):
            layout.addWidget(QLabel(file), row_number, 0)
            self.fields[file] = [QLineEdit(text) for text in texts]
            for column_number, label_field in enumerate(self.fields[file], start=1):
                label_field.setEnabled(bool(label_field.text()))
                label_field.setCursorPosition(0)
                layout.addWidget(label_field, row_number, column_number)
        layout.setRowStretch(len(labels) + 1, 1)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setWidget(content)
        self.fill(row(*options), scroll)

    def show_labels(self, labels):
        """Show other labels in the fields, but not in the ones where the user typed."""
        for file, fields in self.fields.items():
            for label_field, old_label, label in zip(fields, self.labels[file], labels[file]):
                if label_field.text() == old_label:
                    label_field.setText(label)
        self.labels = labels

    def new_labels(self):
        return {file: [label_field.text() for label_field in fields] for file, fields in self.fields.items()}


class SelectedFormat(SmallWindow):
    """What "Name Selected Format" and "Mark Selected Format" have in common: a part of the format of the selected values. values are
    the ones of SELECTED_FORMAT_DEFAULTS and, after OK, the new ones."""

    def __init__(self, parent, title, values):
        super().__init__(parent, title)
        self.values = values
        self.fields = {}

    def add_field(self, setting):
        self.fields[setting] = field(self.values[setting])
        return f"{SELECTED_FORMAT_FIELDS[setting][0]}:", self.fields[setting]

    def new_values(self):
        return {**self.values, **{setting: text_field.text() for setting, text_field in self.fields.items()}}

    def problem(self):
        return selected_format_problem(self.new_values())

    def accept(self):
        self.values = self.new_values()
        super().accept()


class NamesFormat(SelectedFormat):
    """Window "Name Selected Format": the size and the position of the names of the selected values."""

    def __init__(self, parent, values):
        super().__init__(parent, "Name Selected Format", values)
        self.fill(grid((*self.add_field("selected_label_size"), *self.add_field("selected_label_size_ratio")),
                       (*self.add_field("selected_label_distance"), *self.add_field("selected_label_center"))))


class MarksFormat(SelectedFormat):
    """Window "Mark Selected Format": how the marks of the selected values are drawn."""

    def __init__(self, parent, values):
        super().__init__(parent, "Mark Selected Format", values)
        drawings, buttons = radio_buttons("Bar", "Line", "Dots")
        self.drawings = dict(zip(SIZE_OF_DRAWING, buttons))
        self.drawings[values["selected_draw_as"]].setChecked(True)
        # The size of each drawing: its field and the list of its unit. Only the ones of the drawing chosen are on.
        self.units, rows = {}, []
        for drawing, setting in SIZE_OF_DRAWING.items():
            unit_name, _, defaults = SELECTED_SIZE_UNITS[setting]
            unit = choice(*defaults, width=70)
            unit.setCurrentText(values[unit_name])
            rows.append((*self.add_field(setting), unit))
            self.units[unit_name] = unit
            # Another unit puts its default value in the field.
            unit.currentTextChanged.connect(
                lambda text, setting=setting, defaults=defaults: self.fields[setting].setText(str(defaults[text])))
            for widget in (self.fields[setting], unit):
                widget.setEnabled(drawing == values["selected_draw_as"])
                self.drawings[drawing].toggled.connect(widget.setEnabled)
        self.fill(row("Draw as:", drawings), grid(*rows),
                  grid((*self.add_field("selected_bar_height"), *self.add_field("selected_bar_opacity"))))

    def new_values(self):
        chosen = next(drawing for drawing, button in self.drawings.items() if button.isChecked())
        return {**super().new_values(), "selected_draw_as": chosen,
                **{name: unit.currentText() for name, unit in self.units.items()}}


class MenuButton(QPushButton):
    """A button that opens a list. fill(menu), if given, makes the list each time it opens."""

    def __init__(self, width, fill=None):
        super().__init__()
        self.setFixedWidth(width)
        self.setAutoDefault(False)
        self.setMenu(QMenu(self))
        if fill:
            self.menu().addAction("")  # a list with nothing would not open
            self.menu().aboutToShow.connect(lambda: fill(self.menu()))

    def show_text(self, text):
        # A single "&" would underline the next letter instead of being shown.
        self.setText(f"{text.replace('&', '&&')}   ▾")


class ManualWindow(SmallWindow):
    """What "Manual Curve Edit" and "Manual Curve Format" have in common: the rows of the curves in all the files ("Curve") or by file
    ("File"), and the draft (TableDraft) that they change. After OK, the new table is draft.table."""

    def __init__(self, parent, title, draft):
        super().__init__(parent, title)
        self.resize(1300, 620)
        self.draft = draft
        self.by_file = False  # what the rows shown are
        self.shows = []  # the functions that show again what a click on another row can change
        self.file_button, self.curve_button = QPushButton("File"), QPushButton("Curve")
        modes = QButtonGroup(self)
        for button in (self.file_button, self.curve_button):
            button.setCheckable(True)
            button.setAutoDefault(False)
            modes.addButton(button)
            button.clicked.connect(self.change_mode)
        self.curve_button.setChecked(True)
        self.suggest_button = QPushButton("Suggest Names")
        self.suggest_button.setAutoDefault(False)
        self.suggest_button.clicked.connect(self.suggest_names)
        self.all_switch = check("Enable All")
        self.all_switch.clicked.connect(lambda checked: self.turn(self.draft.all_rows, checked))
        self.top = row("Select By:", self.file_button, self.curve_button, self.all_switch, self.suggest_button)
        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.fill(self.top, self.scroll)

    def change_mode(self):
        if self.by_file != self.file_button.isChecked():
            self.write_fields()
            self.by_file = self.file_button.isChecked()
            self.show_rows()

    def suggest_names(self):
        self.write_fields()
        self.draft.suggest_names()
        self.show_rows()

    def write_fields(self):
        """Write in the draft what is typed in the rows, before they are made again."""

    def turn(self, rows, on):
        self.draft.turn(rows, on)
        self.show_again()

    def show_again(self):
        for show in self.shows:
            show()
        self.all_switch.setChecked(self.draft.all_on())

    def show_rows(self):
        """Make the rows of the mode from the draft, in the place of the ones shown."""
        self.shows = []
        content = named(QWidget(), 'strip')
        self.rows = QGridLayout(content)
        self.rows.setHorizontalSpacing(8)
        self.rows.setVerticalSpacing(6)
        self.make_rows()
        self.rows.setRowStretch(self.rows.rowCount(), 1)
        self.rows.setColumnStretch(self.rows.columnCount(), 1)
        self.scroll.setWidget(content)
        self.show_again()

    def make_rows(self):
        raise NotImplementedError

    def add_titles(self, line, titles):
        for column_number, title in enumerate(titles):
            self.rows.addWidget(section(title), line, column_number)

    def add_switch(self, line, rows, text="", lock_fields=None):
        """The switch of a curve, on while it is on (see TableDraft.is_on) or, with a text, the one of all the curves of a file.
        lock_fields(on) locks the fields of the curve while it is off, and frees them while it is on."""
        switch = check(text, self.draft.is_on(rows))
        switch.clicked.connect(lambda checked: self.turn(rows, checked))

        def show():
            switch.setChecked(self.draft.is_on(rows))
            if lock_fields:
                lock_fields(switch.isChecked())

        self.shows.append(show)
        if text:
            self.rows.addWidget(switch, line, 0, 1, -1)
        else:
            self.rows.addWidget(switch, line, 0)
        return switch


class DigitsField(QLineEdit):
    """The nm field: only digits, or empty, can be typed. A click on AS_IN_FILES selects all of it, to be erased."""

    def __init__(self, text):
        super().__init__(text)
        self.setValidator(QRegularExpressionValidator(QRegularExpression("[0-9]*"), self))

    def mouseReleaseEvent(self, event):
        super().mouseReleaseEvent(event)
        if self.text() == AS_IN_FILES:
            self.selectAll()


class UnitBox(ChoiceBox):
    """A list whose choices are found each time it opens."""

    def __init__(self, text, find_choices):
        super().__init__()
        self.find_choices = find_choices
        self.addItem(text)
        self.setFixedWidth(90)

    def showPopup(self):
        chosen = self.currentText()
        choices = self.find_choices()
        self.blockSignals(True)
        self.clear()
        self.addItems(choices if chosen in choices else [chosen, *choices])
        self.setCurrentText(chosen)
        self.blockSignals(False)
        super().showPopup()


class ManualEdit(ManualWindow):
    """Window "Manual Curve Edit": the names, the units, the kinds and the axes of the curves. After OK, x_unit has the text of "Plot
    Only With X in". folder is the one of the main window, and chosen_rows as in EditDraft. convert_to is the unit of "Convert X
    Unit To", "" while it is off."""

    def __init__(self, parent, folder, chosen_rows, x_unit, convert_to):
        suffix = COLUMN if folder.with_groups else CURVE
        super().__init__(parent, "Manual Curve Edit", EditDraft(
            folder.with_selected(folder.table), suffix, folder.settings.use_file_units, chosen_rows, not folder.edited))
        self.folder = folder
        self.convert_to = convert_to
        self.lines = {}  # key of the row -> (its rows of the table, the values as they were made, its fields)
        reset_button = QPushButton("Reset Values")
        reset_button.setAutoDefault(False)
        reset_button.clicked.connect(self.reset)
        self.reset_button = reset_button
        self.x_unit_box = UnitBox(x_unit, self.x_units)
        self.x_unit_box.currentTextChanged.connect(lambda text: self.show_obs())
        layout = self.top.layout()
        for widget in (reset_button, QLabel("Plot Only With X in:"), self.x_unit_box):
            layout.insertWidget(layout.count() - 1, widget)
        self.show_rows()

    @property
    def x_unit(self):
        return self.x_unit_box.currentText()

    def x_units(self):
        """The x units of the curves, with the ones typed in the rows."""
        self.write_fields()
        return self.draft.x_units()

    def reset(self):
        # What was typed and not written yet goes away too.
        self.draft.reset()
        self.show_rows()

    def write_fields(self):
        """What was changed in the rows is written, and it is then what they show."""
        edited = {key: {name: text_of(widget) for name, widget in fields.items()} for key, (_, _, fields) in self.lines.items()}
        self.draft.write(self.by_file, {key: values for key, (_, values, _) in self.lines.items()}, edited)
        for key, (_, values, _) in self.lines.items():
            values.update(edited[key])

    def accept(self):
        self.write_fields()
        super().accept()

    def make_rows(self):
        self.lines, self.obs = {}, []
        self.obs_titles = []
        free = self.draft.free
        titles = {**edit_columns(self.draft.suffix), "axes": "Y Axes", "pick": "", "obs": "Obs"}
        if free:
            titles = {f"user_full_name{COLUMN}": "Column X", "group": "Column Y", "axes": "Y Axis",
                      **{name: title for name, title in titles.items() if name != f"user_full_name{COLUMN}" and name != "axes"}}
        self.places = {name: place for place, name in enumerate(titles, start=1)}
        line = 0
        for file, curves in self.draft.cells(self.by_file):
            if file:
                self.add_switch(line, [one for _, rows, _ in curves for one in rows], f"File: {file}")
                line += 1
            self.add_titles(line, ["Set X" if free else "Enable", *titles.values()])
            self.obs_titles.append(self.rows.itemAtPosition(line, self.places["obs"]).widget())
            for line, (key, rows, values) in enumerate(curves, start=line + 1):
                self.add_line(line, key, rows, values, file)
            line += 1
        if self.by_file:
            for file, error in self.folder.unreadable:
                self.rows.addWidget(QLabel(f"File: {file}    Not read: {error}"), line, 0, 1, -1)
                line += 1
        self.show_obs()

    def add_line(self, line, key, rows, values, file):
        """The fields of a curve, with its values. They can be changed only while it is on; the axes always, so a curve can be put
        in one."""
        fields = {}
        for name in edit_columns(self.draft.suffix):
            if name in EDIT_CHOICES:
                fields[name] = choice(*EDIT_CHOICES[name], width=EDIT_WIDTHS[name])
                if values[name] == AS_IN_FILES:
                    # Shown, but not one of the choices.
                    fields[name].insertItem(0, AS_IN_FILES)
                fields[name].setCurrentText(values[name])
            else:
                fields[name] = DigitsField(values[name]) if name == "user_wavelength" else QLineEdit(values[name])
                fields[name].setFixedWidth(EDIT_WIDTHS[name])
                fields[name].setCursorPosition(0)
            self.rows.addWidget(fields[name], line, self.places[name])
        self.lines[key] = (rows, values, fields)

        pick = QPushButton("Pick Values")
        pick.setAutoDefault(False)
        pick.clicked.connect(lambda: self.pick(rows, fields))
        self.rows.addWidget(pick, line, self.places["pick"])
        self.add_axes(line, rows)
        if self.draft.free:
            self.add_group(line, rows, file)
        obs = QLabel()
        self.rows.addWidget(obs, line, self.places["obs"])
        self.obs.append((obs, rows, values, fields))
        if not self.draft.free:
            fields["user_x_unit"].textChanged.connect(lambda text: self.show_obs())

        first_kind, first_type = values["user_kind"], values["user_data_type"]

        def follow_kind():
            # The nm field is on only with UV, and the selected values only with the type Text.
            is_text = text_of(fields["user_data_type"]) == "Text"
            fields["user_wavelength"].setEnabled(text_of(fields["user_kind"]) == "UV")
            fields["user_selected_fractions"].setEnabled(is_text)
            pick.setEnabled(is_text)
            # A curve that becomes a fraction, or stops being one, gets the other type, as the draft does (see write_cells): it is
            # not a choice of the user, so it is the value that the window showed.
            fraction = text_of(fields["user_kind"]) == "Fraction"
            data_type = first_type if fraction == (first_kind == "Fraction") else "Text" if fraction else "Numeric"
            if data_type != values["user_data_type"]:
                values["user_data_type"] = data_type
                fields["user_data_type"].setCurrentText(data_type)

        def lock_fields(on):
            # A column of the free x axis is free if it is an X or in a group that is on; if it is only an X, it is not a curve:
            # it has only its name and its unit.
            is_curve = self.draft.is_curve(rows)
            on = on or (self.draft.free and is_curve)
            for name, widget in {**fields, "pick": pick}.items():
                widget.setEnabled(on and (is_curve or name in (f"user_full_name{self.draft.suffix}", "user_unit")))
            if on and is_curve:
                follow_kind()

        for name in EDIT_CHOICES:
            fields[name].currentTextChanged.connect(lambda text: follow_kind())
        self.add_switch(line, rows, lock_fields=lock_fields)

    def pick(self, rows, fields):
        """"Pick Values": the values in the files of the row. Its type may not be in the draft yet."""
        names = folder_fractions(self.draft.table.loc[rows].assign(user_data_type="categorical"), self.folder.data)
        selected_field = fields["user_selected_fractions"]
        dialog = PickValuesDialog(self, names, parse_selected_fractions(selected_field.text()),
                                  text_of(fields["user_kind"]) == "Fraction")
        if dialog.exec():
            selected_field.setText(",".join(dialog.chosen))

    def add_axes(self, line, rows):
        """The list of the y axes of a curve. With the free x axis only one can be chosen, in the row of an X, for its whole group;
        the ones of the other rows only show theirs."""
        button = MenuButton(90)
        self.rows.addWidget(button, line, self.places["axes"])

        def click(numbers, on):
            self.draft.choose_axes(rows, numbers, on)
            self.show_again()

        if not self.draft.free:
            button.menu().addAction(NO_CHOICE, lambda: click((1, 2, 3), False))
        actions = []
        for number in (1, 2, 3):
            actions.append(button.menu().addAction(f"Y{number}"))
            actions[-1].setCheckable(True)
            actions[-1].triggered.connect(lambda checked, number=number: click((number,), checked))

        def show():
            axes = self.draft.axes_of(rows)
            button.show_text(", ".join(f"Y{number}" for number in sorted(axes)) or NO_CHOICE)
            button.setEnabled(not self.draft.free or self.draft.is_x(rows))
            for number, action in enumerate(actions, start=1):
                action.setChecked(number in axes)

        self.shows.append(show)

    def add_group(self, line, rows, file):
        """The list "Column Y" of a column of the free x axis: the columns drawn against it. It is on only while the column is set as
        X."""
        def click(others, on):
            self.draft.choose_y(rows, others, on)
            self.show_again()

        def fill(menu):
            # The names may have been typed and not written yet.
            self.write_fields()
            menu.clear()
            for name, others, in_group in self.draft.group_choices(rows, file):
                action = menu.addAction(name.replace("&", "&&"))
                action.setCheckable(True)
                action.setChecked(in_group)
                action.triggered.connect(lambda checked, others=others: click(others, checked))

        button = MenuButton(190, fill)
        self.rows.addWidget(button, line, self.places["group"])

        def show():
            button.show_text(self.draft.group_text(rows))
            button.setEnabled(self.draft.is_x(rows))

        self.shows.append(show)

    def show_obs(self):
        """Show the problems of the curves: they follow "X Unit" of the row, while it is typed, and "Plot Only With X in"."""
        for label, rows, values, fields in self.obs:
            if self.draft.free:  # it does not use the unit of the plot
                label.setText(obs_text(self.draft.table, rows))
                continue
            typed = fields["user_x_unit"].text()
            label.setText(obs_text(self.draft.table, rows, self.x_unit, self.convert_to,
                                   None if typed == values["user_x_unit"] else typed))
        for title in self.obs_titles:
            title.setVisible(any(label.text() for label, *_ in self.obs))


# The samples of the styles, each one made only once.
STYLE_ICONS = {}


def style_icon(name, style):
    if (name, style) not in STYLE_ICONS:
        picture = QPixmap()
        picture.loadFromData(style_sample(name, style))
        STYLE_ICONS[name, style] = QIcon(picture)
    return STYLE_ICONS[name, style]


class ManualFormat(ManualWindow):
    """Window "Manual Curve Format": the name of each curve (or column) and how it is drawn. A choice is written in the draft as soon
    as it is made. folder is the one of the main window."""

    def __init__(self, parent, folder):
        super().__init__(parent, "Manual Curve Format", TableDraft(
            folder.with_selected(folder.table), COLUMN if folder.with_groups else CURVE))
        self.resize(1130, 560)
        self.show_rows()

    def make_rows(self):
        self.sizes = []  # (rows, function that tells what is wrong with the size of a curve), for OK
        self.lines = []  # the fields of each curve
        line = 0
        for file, curves in self.draft.blocks(self.by_file):
            if file:
                self.add_switch(line, [one for _, rows in curves for one in rows], f"File: {file}")
                line += 1
            self.add_titles(line, ["Enable", "Name", "Type", "Draw As", "Color", "Size", "Style"])
            for line, (_, rows) in enumerate(curves, start=line + 1):
                self.add_line(line, rows)
            line += 1

    def write(self, rows, name, value):
        set_drawing(self.draft.table, rows, name, value)

    def shown(self, rows, name):
        return drawing_text(self.draft.table, rows, name)

    def add_line(self, line, rows):
        name_column = f"user_full_name{self.draft.suffix}"
        name_field = QLineEdit(self.shown(rows, name_column))
        name_field.setFixedWidth(260)
        name_field.setCursorPosition(0)
        name_field.textEdited.connect(lambda text: self.write(rows, name_column, text.strip()))
        name_row = row(name_field, f"({self.draft.table.at[rows[0], 'user_unit']})")
        data_type = self.choice_field(rows, "user_data_type", EDIT_CHOICES["user_data_type"])
        draw_as = self.choice_field(rows, "user_draw_as", DRAWINGS)
        color = self.color_field(rows)
        size, show_size = self.size_field(rows)
        style, show_style = self.style_field(rows)
        fields = (name_row, data_type, draw_as, color, size, style)
        self.lines.append((name_field, data_type, draw_as, color, size, style))
        for place, widget in enumerate(fields, start=1):
            self.rows.addWidget(widget, line, place)
        # The size and the style are of the drawing.
        draw_as.textActivated.connect(lambda text: (show_size(), show_style()))
        data_type.textActivated.connect(lambda text: show_size())

        def lock_fields(on):
            for widget in fields:
                widget.setEnabled(on)
            # They can be off for another reason too.
            show_size()
            if on:
                show_style()

        show_style()
        self.add_switch(line, rows, lock_fields=lock_fields)

    def choice_field(self, rows, name, choices):
        box = choice(*choices, width=110)
        shown = self.shown(rows, name)
        box.setPlaceholderText(AS_IN_FILES)
        box.setCurrentIndex(list(choices).index(shown) if shown in choices else -1)
        box.textActivated.connect(lambda text: self.write(rows, name, EDIT_DATA_TYPES.get(text, text.lower())))
        return box

    def color_field(self, rows):
        """The color of a curve: the automatic one, or one to choose."""
        button = MenuButton(130)

        def write(color):
            self.write(rows, "user_color", color)
            show()

        def choose():
            shown = self.shown(rows, "user_color")
            color = QColorDialog.getColor(QColor(shown) if shown.startswith("#") else QColor("red"), self)
            if color.isValid():
                write(color.name())

        def show():
            text = self.shown(rows, "user_color")
            button.show_text(text)
            if text in (AUTO_COLOR, AS_IN_FILES):
                button.setIcon(QIcon())
            else:
                sample = QPixmap(14, 14)
                sample.fill(QColor(text))
                button.setIcon(QIcon(sample))

        button.menu().addAction(AUTO_COLOR, lambda: write(""))
        button.menu().addAction("Choose...", choose)
        show()
        return button

    def size_field(self, rows):
        """(widget, function that shows the size again) of the size of a curve: of its lines or points (pt), or of its bars (%). It
        is written while it is typed, if it is a size (OK checks it). The fractions can choose the unit. With bars and lines in the
        same curve, or with the two units, the field is off."""
        text_field = field('', 90)
        unit_label = QLabel()
        unit_box = choice("pt", "%", width=62)
        widget = row(text_field, unit_label, unit_box, spacing=6)
        table = self.draft.table

        def problem():
            if size_column(table, rows) is None or text_field.text() == AS_IN_FILES:
                return None
            return curve_size_problem(table, rows, text_field.text())

        def write(text):
            name = size_column(table, rows)
            if name and problem() is None and text != AS_IN_FILES:
                self.write(rows, name, float(text))

        def write_unit(unit):
            # The same unit chosen again keeps what was typed.
            if unit != size_unit(table, rows):
                set_size_unit(table, rows, unit)
                show()

        def show():
            name, unit = size_column(table, rows), size_unit(table, rows)
            one_unit = unit in ("pt", "%")
            if one_unit:
                # What is being typed stays, e.g. "2.": it is the same size. AS_IN_FILES is not a number to compare.
                if (text_field.text() == AS_IN_FILES or problem()
                        or float(text_field.text()) != table.at[rows[0], name]):
                    text_field.setText(self.shown(rows, name))
            else:
                text_field.setText(AS_IN_FILES)
            text_field.setEnabled(one_unit and self.draft.is_on(rows))
            with_list = name is not None and has_size_units(table, rows)
            unit_label.setText(unit if one_unit else "")
            unit_box.setCurrentIndex(("pt", "%").index(unit) if one_unit else -1)
            unit_label.setVisible(not with_list)
            unit_box.setVisible(with_list)

        text_field.textEdited.connect(write)
        unit_box.textActivated.connect(write_unit)
        self.sizes.append((rows, problem))
        return widget, show

    def style_field(self, rows):
        """(box, function that shows the style again) of the style of a curve: the samples of the lines, or of the points; off with no
        style to choose (see style_column)."""
        box = choice(width=130)
        box.setIconSize(QSize(*STYLE_SAMPLE_SIZE))
        box.activated.connect(lambda position: self.write(rows, style_column(self.draft.table, rows), box.itemData(position)))

        def show():
            name = style_column(self.draft.table, rows)
            box.clear()
            box.setEnabled(name is not None and self.draft.is_on(rows))
            if name is None:
                box.setPlaceholderText("")
                return
            for style in LINE_STYLES if name == "user_line_style" else MARKERS:
                box.addItem(style_icon(name, style), "", style)
                box.setItemData(box.count() - 1, style, Qt.ToolTipRole)
            box.setPlaceholderText(AS_IN_FILES)
            box.setCurrentIndex(box.findData(self.shown(rows, name)))

        return box, show

    def problem(self):
        for rows, size_problem in self.sizes:
            # The size of a curve that is off cannot be corrected: what was typed in it was not written.
            if self.draft.is_on(rows) and size_problem():
                table = self.draft.table
                name = table.at[rows[0], f"user_full_name{self.draft.suffix}"]
                return f"{name} ({table.at[rows[0], 'user_unit']}): {size_problem()}"
        return None
