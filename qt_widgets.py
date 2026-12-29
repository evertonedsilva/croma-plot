"""The pieces that the main window and its smaller windows are made of: the colors, the switches, the fields and the messages."""
from contextlib import contextmanager

from PySide6.QtCore import QPointF, QRectF, QSize, Qt, QVariantAnimation, Signal
from PySide6.QtGui import QColor, QCursor, QPainter, QPen
from PySide6.QtWidgets import (QApplication, QCheckBox, QComboBox, QDialog, QFrame, QGridLayout, QHBoxLayout, QLabel,
                               QLineEdit, QMenu, QMessageBox, QPlainTextEdit, QPushButton, QRadioButton, QSizePolicy,
                               QToolTip, QVBoxLayout, QWidget)

from gui_rules import (BAR_PERCENT_FIELDS, choice_button_text, font_sizes_problem, limits_order_problem, number_problem,
                       range_problem, without_field_name)

# The colors of the window: change them here to try another look.
COLORS = {
    'accent': '#2538a7', 'accent_hover': '#1d2c86', 'accent_soft': '#e0e4f7',
    'page': '#eef0f6', 'card': '#ffffff', 'border': '#d0d4e2',
    'text': '#1b2141', 'soft_text': '#515770', 'disabled': '#9a9fb5', 'disabled_back': '#f4f5f9',
    'back_tab': '#dfe3ef', 'switch_off': '#b4b9cc',
}
STYLE = """
QMainWindow, QWidget#page { background: %(page)s; }
QScrollArea { border: none; }
QLabel, QCheckBox, QRadioButton { color: %(text)s; }
QLabel:disabled, QCheckBox:disabled, QRadioButton:disabled { color: %(disabled)s; }
QCheckBox, QRadioButton { spacing: 6px; }

QFrame#bar { background: %(card)s; border: none; }
QLabel#title { font-size: 20px; font-weight: 600; }
QLabel#hint { color: %(soft_text)s; }
QLabel#section { color: %(soft_text)s; font-size: 11px; font-weight: 600; }

QFrame#card { background: %(card)s; border: 1px solid %(border)s; border-radius: 10px; }
QPushButton#cardTitle { background: transparent; border: none; padding: 4px 0; text-align: left;
                        font-size: 14px; font-weight: 600; color: %(text)s; }
QPushButton#groupTitle { padding: 4px 10px; font-size: 11px; font-weight: 600; color: %(soft_text)s; }
QPushButton#cardTitle:hover, QPushButton#groupTitle:hover { color: %(accent)s; }

QPushButton { background: %(card)s; color: %(text)s; border: 1px solid %(border)s; border-radius: 6px;
              padding: 6px 12px; }
QPushButton:hover { border-color: %(accent)s; color: %(accent)s; }
QPushButton:checked { background: %(accent_soft)s; border-color: %(accent)s; color: %(accent)s; }
QPushButton:disabled { background: %(disabled_back)s; color: %(disabled)s; }
QPushButton#plot { background: %(accent)s; border: none; color: white; font-size: 15px; font-weight: 600;
                   padding: 9px 40px; }
QPushButton#plot:hover { background: %(accent_hover)s; }

QLineEdit { background: %(card)s; color: %(text)s; border: 1px solid %(border)s; border-radius: 6px; padding: 5px 8px; }
QLineEdit:focus { border-color: %(accent)s; }
QLineEdit:disabled, QLineEdit:read-only { background: %(disabled_back)s; color: %(soft_text)s; }

QComboBox { background: %(card)s; color: %(text)s; border: 1px solid %(border)s; border-radius: 6px;
            padding: 5px 8px; }
QComboBox:hover, QComboBox:on { border-color: %(accent)s; }
QComboBox:disabled { background: %(disabled_back)s; color: %(soft_text)s; border-color: %(border)s; }
QComboBox::drop-down { border: none; width: 24px; }
QComboBox::down-arrow { image: none; }
QComboBox QAbstractItemView { background: %(card)s; color: %(text)s; border: 1px solid %(border)s; outline: none;
                              selection-background-color: %(accent_soft)s; selection-color: %(accent)s; }

QTableWidget { background: %(card)s; alternate-background-color: %(disabled_back)s; color: %(text)s;
               border: 1px solid %(border)s; border-radius: 6px; outline: none;
               selection-background-color: %(accent_soft)s; selection-color: %(accent)s; }
QTableWidget::item { padding: 0 10px; border: none; }
QHeaderView { background: %(card)s; border: none; }
QHeaderView::section { background: %(card)s; color: %(soft_text)s; border: none;
                       border-bottom: 1px solid %(border)s; padding: 7px 10px; font-weight: 600; }

QPushButton::menu-indicator { image: none; width: 0; }
QMenu, QDialog { background: %(card)s; color: %(text)s; }
QMenu { border: 1px solid %(border)s; padding: 4px; }
QMenu::item { padding: 5px 24px; border-radius: 4px; }
QMenu::item:selected { background: %(accent_soft)s; color: %(accent)s; }
QPlainTextEdit { background: %(card)s; color: %(text)s; border: 1px solid %(border)s; border-radius: 6px; }

QWidget#strip { background: %(card)s; }

QFrame#plotCard { background: %(card)s; border: 1px solid %(border)s; border-top: none;
                  border-bottom-left-radius: 10px; border-bottom-right-radius: 10px; }

QScrollBar { background: transparent; }
QScrollBar:vertical { width: 12px; }
QScrollBar:horizontal { height: 12px; }
QScrollBar::handle { background: #b4b9cc; border-radius: 4px; margin: 2px; }
QScrollBar::handle:vertical { min-height: 32px; }
QScrollBar::handle:horizontal { min-width: 32px; }
QScrollBar::handle:hover { background: %(soft_text)s; }
QScrollBar::add-line, QScrollBar::sub-line { width: 0; height: 0; }
QScrollBar::add-page, QScrollBar::sub-page { background: transparent; }
""" % COLORS


def named(widget, name):
    """Give the widget the name that STYLE finds it by."""
    widget.setObjectName(name)
    return widget


def disabled(widget):
    widget.setEnabled(False)
    return widget


class Switch(QCheckBox):
    """An on/off switch, whose knob slides when it is clicked: before its text or, with at_end, at the right edge of the row."""
    WIDTH, HEIGHT = 34, 18
    GAP = 8  # between the switch and the text
    SLIDE_MS = 120

    def __init__(self, text, checked=False, at_end=False):
        super().__init__(text)
        self.at_end = at_end
        self.setChecked(checked)
        self.setCursor(Qt.PointingHandCursor)
        self.setSizePolicy(QSizePolicy.Expanding if at_end else QSizePolicy.Fixed, QSizePolicy.Fixed)
        self.knob = float(checked)  # where the knob is: 0 (off) to 1 (on)
        self.slide = QVariantAnimation(self)
        self.slide.setDuration(self.SLIDE_MS)
        self.slide.valueChanged.connect(self.move_knob)
        self.toggled.connect(self.start_slide)

    def start_slide(self, checked):
        self.slide.stop()
        self.slide.setStartValue(self.knob)
        self.slide.setEndValue(float(checked))
        self.slide.start()

    def move_knob(self, place):
        self.knob = place
        self.update()

    def sizeHint(self):
        text_width = self.fontMetrics().horizontalAdvance(self.text())
        return QSize(self.WIDTH + (self.GAP + text_width + 2 if self.text() else 0), self.HEIGHT + 4)

    def minimumSizeHint(self):
        return self.sizeHint()

    def hitButton(self, position):
        # The whole row can be clicked, not only the place of the box of a QCheckBox.
        return self.rect().contains(position)

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        left = self.width() - self.WIDTH if self.at_end else 0
        top = (self.height() - self.HEIGHT) / 2
        painter.setPen(Qt.NoPen)
        painter.setBrush(QColor(COLORS['accent' if self.isChecked() else 'switch_off']))
        painter.setOpacity(1 if self.isEnabled() else 0.5)
        painter.drawRoundedRect(QRectF(left, top, self.WIDTH, self.HEIGHT), self.HEIGHT / 2, self.HEIGHT / 2)
        size = self.HEIGHT - 4
        painter.setBrush(QColor(COLORS['card']))
        painter.drawEllipse(QRectF(left + 2 + self.knob * (self.WIDTH - size - 4), top + 2, size, size))
        painter.setPen(QColor(COLORS['text']))
        text_left = 0 if self.at_end else self.WIDTH + self.GAP
        painter.drawText(QRectF(text_left, 0, self.width() - text_left, self.height()), Qt.AlignLeft | Qt.AlignVCenter,
                         self.text())
        painter.end()


def check(text, checked=False):
    return Switch(text, checked)


def format_box(text):
    """The box of an output format: a box takes less space than a switch in its row."""
    box = QCheckBox(text)
    box.setChecked(True)
    return box


def field(value='', width=64):
    line_edit = QLineEdit(str(value))
    line_edit.setFixedWidth(width)
    return line_edit


class NumberField(QLineEdit):
    """A field for a number. find_problem(text) tells why a text is not accepted, or None. When the field loses the focus with a
    problem, it goes back to its default and the balloon tells why."""
    accepted = Signal()

    def __init__(self, default, find_problem, width=64):
        super().__init__(str(default))
        self.default = default
        self.find_problem = find_problem
        self.setFixedWidth(width)
        self.editingFinished.connect(self.finish)

    def problem(self):
        return self.find_problem(self.text())

    def finish(self):
        problem = self.problem()
        if problem:
            self.setText(str(self.default))
            show_balloon(self, problem)
        self.accepted.emit()

    def value(self):
        """The number; the default one while something that is not accepted is being typed."""
        return float(self.default if self.problem() else self.text())


def font_size_field(name, default, whole):
    return NumberField(default, lambda text: font_sizes_problem([(name, text, whole)]))


def percent_field(position, default):
    """The field of the percentage of BAR_PERCENT_FIELDS in the position."""
    name, *limits = BAR_PERCENT_FIELDS[position]
    return NumberField(default, lambda text: range_problem([(name, text, *limits)]))


def folder_field():
    line_edit = QLineEdit('C:/')
    line_edit.setReadOnly(True)
    return line_edit


class ChoiceBox(QComboBox):
    """A box to choose from a list, with a thin arrow: STYLE hides the one of Qt."""

    def wheelEvent(self, event):
        # The wheel scrolls the page, and does not change the choice of a box that is on the way.
        event.ignore()

    def paintEvent(self, event):
        super().paintEvent(event)
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        painter.setPen(QPen(QColor(COLORS['soft_text' if self.isEnabled() else 'disabled']), 1.5, Qt.SolidLine,
                            Qt.RoundCap, Qt.RoundJoin))
        x, y = self.width() - 15, self.height() / 2
        painter.drawPolyline([QPointF(x - 4, y - 2), QPointF(x, y + 2), QPointF(x + 4, y - 2)])
        painter.end()


def choice(*texts, width=190):
    box = ChoiceBox()
    box.addItems(texts)
    box.setFixedWidth(width)
    return box


def row(*items, spacing=10):
    """The items side by side, from the left. A text becomes a label."""
    widget = QWidget()
    layout = QHBoxLayout(widget)
    layout.setContentsMargins(0, 0, 0, 0)
    layout.setSpacing(spacing)
    for item in items:
        layout.addWidget(QLabel(item) if isinstance(item, str) else item)
    layout.addStretch()
    return widget


def column(*widgets):
    """The widgets one under the other, from the top."""
    result = QWidget()
    layout = QVBoxLayout(result)
    layout.setContentsMargins(0, 0, 0, 0)
    layout.setSpacing(9)
    for widget in widgets:
        layout.addWidget(widget)
    layout.addStretch()
    return result


def grid(*rows):
    """Rows of (text, widget, text, widget...), with the columns aligned and the texts on the right of their column."""
    widget = QWidget()
    layout = QGridLayout(widget)
    layout.setContentsMargins(0, 0, 0, 0)
    layout.setHorizontalSpacing(10)
    layout.setVerticalSpacing(9)
    for row_number, items in enumerate(rows):
        for column_number, item in enumerate(items):
            is_text = isinstance(item, str)
            layout.addWidget(QLabel(item) if is_text else item, row_number, column_number,
                             (Qt.AlignRight if is_text else Qt.AlignLeft) | Qt.AlignVCenter)
    layout.setColumnStretch(max(len(items) for items in rows), 1)
    return widget


def section(title):
    return named(QLabel(title), 'section')


def radios(*texts):
    """Radio buttons side by side, with the first one chosen."""
    buttons = [QRadioButton(text) for text in texts]
    buttons[0].setChecked(True)
    return row(*buttons)


def radio_buttons(*texts):
    """(widget, buttons): radio buttons side by side, with the first one chosen."""
    widget = radios(*texts)
    return widget, widget.findChildren(QRadioButton)


class Limits(QWidget):
    """The limits of an axis (name, e.g. "X"): each one automatic, or typed."""
    changed = Signal()

    def __init__(self, name, low, high):
        super().__init__()
        self.name = name
        self.custom, self.fields, rows = [], [], []
        for limit, default in (("min", low), ("max", high)):
            widget, (_, custom) = radio_buttons("Automatic", "Custom:")
            number = disabled(NumberField(default, lambda text, limit=limit: self.problem(limit, text)))
            custom.toggled.connect(number.setEnabled)
            custom.toggled.connect(lambda checked: self.changed.emit())
            number.accepted.connect(self.changed)
            self.custom.append(custom)
            self.fields.append(number)
            rows.append((f"{limit.capitalize()}:", widget, number))
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(grid(*rows))

    def problem(self, limit, text):
        """Why the text is not accepted: it has to be a number and, with the two typed, the minimum less than the maximum."""
        problem = number_problem([(f"{self.name} {limit}", text)])
        texts = [number.text() for number in self.fields]
        if problem or len(texts) < 2 or number_problem([("", other) for other in texts]):
            return problem
        (low_custom, high_custom), (low, high) = (custom.isChecked() for custom in self.custom), texts
        return limits_order_problem([(self.name, not low_custom, low, not high_custom, high)])

    def values(self):
        """((automatic, value) of the minimum, the same of the maximum)."""
        return tuple((not custom.isChecked(), number.value()) for custom, number in zip(self.custom, self.fields))


class Card(QFrame):
    """A block of the settings, that opens and closes with a click on its title."""
    changed = Signal()  # an option that changes the plots

    def __init__(self, title):
        super().__init__()
        self.setObjectName('card')
        self.title = title
        layout = QVBoxLayout(self)
        layout.setContentsMargins(18, 8, 18, 10)
        self.button = named(QPushButton(), 'cardTitle')
        self.button.setCursor(Qt.PointingHandCursor)
        self.button.clicked.connect(lambda: self.show_body(self.body.isHidden()))
        self.body = QWidget()
        layout.addWidget(self.button)
        layout.addWidget(self.body)

    def fill(self, *widgets, opened=False):
        """Put the options in the block, one under the other. A change in any of them is a change of the block."""
        layout = QVBoxLayout(self.body)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(9)
        for widget in widgets:
            layout.addWidget(widget)
        for number in self.body.findChildren(NumberField):
            number.accepted.connect(self.changed)
        for switch in self.body.findChildren(Switch):
            switch.clicked.connect(lambda checked: self.changed.emit())
        self.show_body(opened)

    def show_body(self, opened):
        self.body.setVisible(opened)
        self.button.setText(f"{'▾' if opened else '▸'}  {self.title}")


# The messages.

def warn(parent, title, message):
    QMessageBox.warning(parent, title, message)


def inform(parent, title, message):
    QMessageBox.information(parent, title, message)


def show_report(parent, title, message):
    """Window with a scroll bar showing a text that can be long."""
    window = QDialog(parent)
    window.setWindowTitle(title)
    window.resize(620, 380)
    box = QPlainTextEdit(message)
    box.setReadOnly(True)
    ok = QPushButton("OK")
    ok.clicked.connect(window.accept)
    layout = QVBoxLayout(window)
    layout.addWidget(box)
    layout.addWidget(ok, 0, Qt.AlignCenter)
    window.exec()


def show_balloon(widget, problem):
    """Small balloon, under a widget, with why what was typed or clicked is not accepted."""
    QToolTip.showText(widget.mapToGlobal(widget.rect().bottomLeft()), without_field_name(problem), widget)


@contextmanager
def wait_cursor():
    QApplication.setOverrideCursor(QCursor(Qt.WaitCursor))
    try:
        yield
    finally:
        QApplication.restoreOverrideCursor()


# The lists.

class ListButton(QPushButton):
    """A button that opens a list of curves, each one with a mark, after some commands (e.g. "—")."""
    item_clicked = Signal(str, bool)
    command_clicked = Signal(str)

    def __init__(self):
        super().__init__(choice_button_text([]))
        self.setMenu(QMenu(self))
        self.setFixedWidth(300)
        self.shown = None

    def show_items(self, commands, labels, marked, text):
        # The list is made again only when it changes: this can be called by a click on it.
        if self.shown != (commands, labels):
            self.shown = (commands, labels)
            self.menu().clear()
            for command in commands:
                self.menu().addAction(command, lambda command=command: self.command_clicked.emit(command))
            for label in labels:
                # A single "&" would underline the next letter instead of being shown.
                action = self.menu().addAction(label.replace("&", "&&"))
                action.setCheckable(True)
                action.setData(label)
                action.triggered.connect(lambda checked, label=label: self.item_clicked.emit(label, checked))
        for action in self.menu().actions():
            action.setChecked(action.data() in marked)
        self.setText(text.replace("&", "&&"))
