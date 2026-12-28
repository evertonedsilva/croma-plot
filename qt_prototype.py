"""The new main window, in PySide6: choose the folders, see the plot of each file and save them with PLOT. The plots are the ones
of plotting.py, and what is seen is what is saved. What is not of the screen is in folder_model.py. Not made yet: the windows
to edit by hand ("Manual Curve Edit", the formats of the selected values...) and the numbers of "Data Visualization"."""
import sys
from contextlib import contextmanager
from html import escape

import matplotlib

matplotlib.use('Agg')  # before plotting.py: the plots are drawn in memory, and PlotView shows them

import numpy as np  # noqa: E402
from PySide6.QtCore import QPointF, QRectF, QSize, Qt, QTimer, QVariantAnimation, Signal  # noqa: E402
from PySide6.QtGui import QColor, QCursor, QImage, QPainter, QPainterPath, QPen  # noqa: E402
from PySide6.QtWidgets import (QApplication, QButtonGroup, QCheckBox, QComboBox, QDialog, QFileDialog,  # noqa: E402
                               QFrame, QGridLayout, QHBoxLayout, QLabel, QLineEdit, QListWidget, QListWidgetItem,
                               QMainWindow, QMenu, QMessageBox, QPlainTextEdit, QPushButton, QRadioButton, QScrollArea,
                               QSizePolicy, QTableWidget, QTableWidgetItem, QToolTip, QVBoxLayout, QWidget)

from config import PlotConfig  # noqa: E402
from folder_model import DEFAULT_CHOICE, Folder, Run, TableSettings, X_BY_HAND  # noqa: E402
from gui_rules import (BAR_PERCENT_FIELDS, choice_button_text, custom_axes_settings, default_font,  # noqa: E402
                       default_wavelengths, ENCODINGS, figure_size_problem, folder_fractions, folder_message,
                       folders_missing, font_sizes_problem, fractions_list_problem, import_options, installed_fonts,
                       kept_wavelengths, kept_x_unit, legend_columns_problem, limits_order_problem, line_size_problem,
                       NO_CHOICE, NO_X_UNIT, nothing_to_plot, number_problem, options_still_on, output_problem,
                       plotted_wavelengths, range_problem, report_text, selected_fractions_problem, SEPARATORS,
                       standard_rows, table_x_units, text_rows, title_distance_problem, toggle_choice, uv_options,
                       without_field_name, x_unit_settings, y_axes_distance_problem)
from plotting import check_and_process_files_to_plot, parse_selected_fractions  # noqa: E402
from reader import curves_of, ImportOptions, NO_UNIT  # noqa: E402

# The size of the figure when the window opens, and the one that the fields go back to when it is not accepted.
DEFAULT_WIDTH_CM = 17
DEFAULT_HEIGHT_CM = 10.5
DEFAULT_DPI = 300
# The marks of the fractions that are not selected: low (part of the y axis) and light, near the x axis.
LOW_MARK_HEIGHT = 0.025
LOW_MARK_OPACITY = 0.25
GENERAL_OPTIONS_WIDTH = 430
# The plot takes the whole width of its card, up to this height (pixels), so it fits in the screen.
PLOT_MAX_HEIGHT = 400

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
QPushButton#cardTitle:hover { color: %(accent)s; }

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


# The plot and the fractions.

class PlotView(QWidget):
    """The plot of a run. Over it, the line of the cursor: only it is drawn again when the mouse moves."""
    values_changed = Signal(str)  # the text with the values under the cursor; "" with the mouse out of the plot
    fraction_clicked = Signal(int)  # the position of the fraction

    def __init__(self):
        super().__init__()
        self.run = Run()
        self.image = None
        self.drawn_for = None  # the size that the image was drawn for
        self.left = 0
        self.cursor_x = None
        self.setMouseTracking(True)
        self.setMinimumWidth(400)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self.setFixedHeight(PLOT_MAX_HEIGHT)

    def show_run(self, run):
        self.run = run
        self.figure_changed()
        self.move_cursor(None)

    def figure_changed(self):
        """The run has another figure: its image is made again."""
        self.image = None
        self.drawn_for = None
        self.fit_height()
        self.update()

    def fit_height(self):
        width, height = self.run.figure.get_size_inches() if self.run.figure else (DEFAULT_WIDTH_CM, DEFAULT_HEIGHT_CM)
        self.setFixedHeight(max(150, min(PLOT_MAX_HEIGHT, round(self.width() * height / width))))

    def resizeEvent(self, event):
        self.fit_height()

    def draw_image(self):
        """Draw the figure as large as it fits. Its size in cm stays: only the dpi changes, so the texts grow with it."""
        ratio = self.devicePixelRatioF()
        self.drawn_for = (self.size(), ratio)
        width, height = self.run.figure.get_size_inches()
        self.run.figure.set_dpi(min(self.width() / width, self.height() / height) * ratio)
        canvas = self.run.figure.canvas
        canvas.draw()
        pixels_wide, pixels_high = canvas.get_width_height()
        self.image = QImage(canvas.buffer_rgba().tobytes(), pixels_wide, pixels_high, pixels_wide * 4,
                            QImage.Format_RGBA8888).copy()
        self.image.setDevicePixelRatio(ratio)
        self.left = (self.width() - pixels_wide / ratio) / 2

    def plot_box(self):
        """The inside of the axes, in the coordinates of the widget."""
        ratio = self.image.devicePixelRatio()
        box = self.run.figure.axes[0].get_window_extent()
        return QRectF(self.left + box.x0 / ratio, (self.image.height() - box.y1) / ratio, box.width / ratio,
                      box.height / ratio)

    def to_pixel(self, x):
        low, high = self.run.figure.axes[0].get_xlim()
        box = self.plot_box()
        return box.left() + (x - low) / (high - low) * box.width()

    def x_under(self, position):
        """The x of the plot under the mouse; None out of the axes."""
        if self.image is None or not self.plot_box().contains(position):
            return None
        low, high = self.run.figure.axes[0].get_xlim()
        box = self.plot_box()
        return low + (position.x() - box.left()) / box.width() * (high - low)

    def paintEvent(self, event):
        painter = QPainter(self)
        if self.run.figure is None:
            painter.setPen(QColor(COLORS['soft_text']))
            painter.drawText(self.rect(), Qt.AlignCenter | Qt.TextWordWrap, self.run.problem)
            painter.end()
            return
        if self.drawn_for != (self.size(), self.devicePixelRatioF()):
            self.draw_image()
        painter.drawImage(QPointF(self.left, 0), self.image)
        if self.cursor_x is not None:
            painter.setPen(QColor(COLORS['accent']))
            box = self.plot_box()
            x = self.to_pixel(self.cursor_x)
            painter.drawLine(QPointF(x, box.top()), QPointF(x, box.bottom()))
        painter.end()

    def move_cursor(self, x):
        self.cursor_x = x
        texts = []
        if x is not None:
            texts.append(f"<b>{x:.2f} {escape(self.run.x_unit)}</b>")
            for curve in self.run.curves:
                value = curve.value_at(x)
                shown = "–" if np.isnan(value) else f"{value:.2f}"
                texts.append(f'<span style="color: {curve.color}">●</span> {shown} {escape(curve.unit)}')
        self.values_changed.emit("&nbsp;&nbsp;&nbsp;&nbsp;".join(texts))
        self.update()

    def mouseMoveEvent(self, event):
        self.move_cursor(self.x_under(event.position()))

    def leaveEvent(self, event):
        self.move_cursor(None)

    def mousePressEvent(self, event):
        x = self.x_under(event.position())
        if x is None or event.button() != Qt.LeftButton:
            return
        position = self.run.fraction_at(x)
        if position is not None:
            self.fraction_clicked.emit(position)


class FractionTube(QPushButton):
    """A fraction as a test tube with its name under it: the stronger the color inside, the higher the mean absorbance."""
    HEIGHT = 76
    TUBE_WIDTH = 18

    def __init__(self, fraction, x_unit):
        super().__init__(fraction.name)
        self.tint = fraction.tint
        self.setCheckable(True)
        self.setFixedHeight(self.HEIGHT)
        self.setMinimumWidth(max(38, self.fontMetrics().horizontalAdvance(fraction.name) + 16))
        self.setToolTip(f"{fraction.name}: {fraction.start:g} to {fraction.end:g} {x_unit}")

    def tube_from(self, top):
        """The outline of the tube, open at the top, from the height top to its round bottom."""
        left, bottom = (self.width() - self.TUBE_WIDTH) / 2, self.HEIGHT - 26
        path = QPainterPath(QPointF(left, top))
        path.lineTo(left, bottom - self.TUBE_WIDTH / 2)
        path.arcTo(QRectF(left, bottom - self.TUBE_WIDTH, self.TUBE_WIDTH, self.TUBE_WIDTH), 180, 180)
        path.lineTo(left + self.TUBE_WIDTH, top)
        return path

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        painter.setOpacity(1 if self.isEnabled() else 0.4)
        accent = QColor(COLORS['accent'])
        painter.setPen(QPen(accent if self.isChecked() or self.underMouse() else QColor(COLORS['border']),
                            2 if self.isChecked() else 1))
        painter.setBrush(QColor(COLORS['accent_soft' if self.isChecked() else 'disabled_back']))
        painter.drawRoundedRect(QRectF(self.rect()).adjusted(1, 1, -1, -1), 7, 7)

        painter.fillPath(self.tube_from(8), QColor(COLORS['card']))
        liquid = QColor(accent)
        liquid.setAlphaF(self.tint)
        painter.fillPath(self.tube_from(18), liquid)
        painter.setBrush(Qt.NoBrush)
        painter.setPen(QPen(QColor(COLORS['disabled']), 1.2))
        painter.drawPath(self.tube_from(8))
        # The rim, a little wider than the tube.
        left = (self.width() - self.TUBE_WIDTH) / 2
        painter.drawLine(QPointF(left - 2, 8), QPointF(left + self.TUBE_WIDTH + 2, 8))

        font = self.font()
        font.setBold(self.isChecked())
        painter.setFont(font)
        painter.setPen(QColor(COLORS['accent' if self.isChecked() else 'text']))
        painter.drawText(QRectF(0, self.HEIGHT - 23, self.width(), 18), Qt.AlignCenter, self.text())
        painter.end()


class PlotCard(QFrame):
    """The card with the values under the cursor, the plot and the fractions under it. selected_field shows the names of the
    selected fractions of the file, that can be typed there too. draw(run) makes the plot of a run."""
    NO_VALUES = "Move the cursor over the plot to read the values. Click a fraction to show its bar."

    def __init__(self, selected_field, draw):
        super().__init__()
        self.setObjectName('plotCard')
        self.selected_field = selected_field
        self.selected_field.editingFinished.connect(self.select_typed)
        self.draw = draw
        self.fractions_on = True  # the fractions are in the plot, so they can be selected
        # The plot takes a moment to be drawn: it waits for the knob of the switch to slide.
        self.redraw_timer = QTimer(self)
        self.redraw_timer.setSingleShot(True)
        self.redraw_timer.setInterval(Switch.SLIDE_MS + 30)
        self.redraw_timer.timeout.connect(self.redraw)
        self.buttons = []
        self.values = named(QLabel(self.NO_VALUES), 'hint')
        self.view = PlotView()
        self.view.values_changed.connect(lambda text: self.values.setText(text or self.NO_VALUES))
        self.view.fraction_clicked.connect(self.toggle_fraction)
        self.fractions_hint = named(QLabel(), 'hint')
        self.clear_button = QPushButton("Clear selection")
        self.clear_button.clicked.connect(lambda: self.select(set()))
        fractions_row = row(self.fractions_hint)
        fractions_row.layout().addWidget(self.clear_button)
        self.strip = QScrollArea()
        self.strip.setWidgetResizable(True)
        self.strip.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.strip.setFixedHeight(FractionTube.HEIGHT + 16)  # with the space of its scroll bar
        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 10, 16, 10)
        layout.setSpacing(8)
        for widget in (self.values, self.view, fractions_row, self.strip):
            layout.addWidget(widget)

    def redraw_soon(self):
        """The options changed: the plot follows them."""
        self.redraw_timer.start()

    def redraw(self):
        self.draw(self.view.run)
        self.view.figure_changed()
        self.show_selected()

    def show_run(self, run):
        self.draw(run)
        self.view.show_run(run)
        self.fractions_hint.setText(
            "Collected fractions: the darker, the higher the mean absorbance." if run.fractions else
            "No fractions in this file." if run.file else "")
        strip = named(QWidget(), 'strip')
        layout = QHBoxLayout(strip)
        layout.setContentsMargins(0, 0, 0, 2)
        layout.setSpacing(4)
        self.buttons = []
        for position, fraction in enumerate(run.fractions):
            button = FractionTube(fraction, run.fraction_unit)
            button.clicked.connect(lambda checked, position=position: self.toggle_fraction(position))
            layout.addWidget(button, 1)
            self.buttons.append(button)
        self.strip.setWidget(strip)
        self.strip.setVisible(bool(run.fractions))
        self.show_selected()

    def toggle_fraction(self, position):
        """Select the fraction, or take it out: from a click on its tube or on the plot. Not with the fractions off."""
        run = self.view.run
        if self.fractions_on:
            self.select(run.selected ^ {run.fractions[position].name})

    def select_typed(self):
        """The names typed in "Selected Fractions" are the selected ones; the balloon tells the ones that the file has not."""
        run, names = self.view.run, parse_selected_fractions(self.selected_field.text())
        missing = [name for name in names if name not in run.names]
        if missing:
            show_balloon(self.selected_field, f"Not in this file: {', '.join(missing)}")
        self.select(set(names) & set(run.names))

    def select(self, names):
        """Draw the plot again with the bars of the fractions with these names."""
        self.view.run.selected = names
        self.redraw()

    def show_selected(self):
        run = self.view.run
        for button, fraction in zip(self.buttons, run.fractions):
            button.setChecked(fraction.name in run.selected)
        self.strip.setEnabled(self.fractions_on)
        self.clear_button.setEnabled(self.fractions_on and bool(run.selected))
        self.selected_field.setEnabled(self.fractions_on and bool(run.names))
        self.selected_field.setText(",".join(run.selected_names()))


class FileTabs(QWidget):
    """The names of the files as the tabs of index cards, one behind the other: each one covers the end of the one before it,
    more when there are many, so they all fit. The one of the open file is in front, joined to the card of the plot."""
    file_chosen = Signal(int)  # the position of the file
    PADDING = 16  # at each side of the name
    OVERLAP = 10  # how much of a tab is covered when they all fit
    RADIUS = 9
    BACK_TOP = 4  # how much lower the tabs behind are

    def __init__(self):
        super().__init__()
        self.set_files([], 0)
        self.setFixedHeight(36)
        self.setMouseTracking(True)

    def set_files(self, names, current):
        self.names = names
        self.current = current
        self.hovered = None
        self.update()

    def places(self):
        """The (start, width) of each tab. The one of the open file is never covered."""
        widths = [self.fontMetrics().horizontalAdvance(name) + 2 * self.PADDING for name in self.names]
        shown = [width - self.OVERLAP for width in widths]
        others = sum(shown) - shown[self.current]
        room = max(self.width() - self.OVERLAP - shown[self.current], 0)
        if others > room:
            shown = [part if position == self.current else part * room / others for position, part in enumerate(shown)]
        starts = [sum(shown[:position]) for position in range(len(shown))]
        return [(start, min(width, self.width() - 1 - start)) for start, width in zip(starts, widths)]

    def draw_tab(self, painter, position, start, width):
        in_front = position == self.current
        top, bottom, right = 0.5 if in_front else self.BACK_TOP + 0.5, self.height(), start + width
        path = QPainterPath(QPointF(start, bottom))
        path.lineTo(start, top + self.RADIUS)
        path.quadTo(start, top, start + self.RADIUS, top)
        path.lineTo(right - self.RADIUS, top)
        path.quadTo(right, top, right, top + self.RADIUS)
        path.lineTo(right, bottom)
        painter.fillPath(path, QColor(COLORS['card' if in_front else 'back_tab']))
        painter.setPen(QColor(COLORS['border']))
        painter.drawPath(path)
        painter.setPen(QColor(COLORS['accent' if in_front or position == self.hovered else 'soft_text']))
        space = QRectF(start + self.PADDING, top, width - 2 * self.PADDING, bottom - top)
        text = self.fontMetrics().elidedText(self.names[position], Qt.ElideRight, int(space.width()) + 1)
        painter.drawText(space, Qt.AlignLeft | Qt.AlignVCenter | Qt.TextDontClip, text)

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        places = self.places() if self.names else []
        for position, place in enumerate(places):
            if position != self.current:
                self.draw_tab(painter, position, *place)
        # The top line of the card, that only the tab of the open file covers.
        painter.fillRect(QRectF(0, self.height() - 1, self.width(), 1), QColor(COLORS['border']))
        if places:
            self.draw_tab(painter, self.current, *places[self.current])
        painter.end()

    def tab_under(self, x):
        """The position of the tab in front at x; None with none."""
        places = self.places() if self.names else []
        in_order = [self.current, *reversed(range(len(places)))]  # from the front to the back
        return next((position for position in in_order if places
                     and places[position][0] <= x <= sum(places[position])), None)

    def mouseMoveEvent(self, event):
        self.hovered = self.tab_under(event.position().x())
        self.setToolTip("" if self.hovered is None else self.names[self.hovered])
        self.update()

    def leaveEvent(self, event):
        self.hovered = None
        self.update()

    def mousePressEvent(self, event):
        position = self.tab_under(event.position().x())
        if event.button() == Qt.LeftButton and position not in (None, self.current):
            self.current = position
            self.update()
            self.file_chosen.emit(position)


class ImportOptionsDialog(QDialog):
    """Window "Import Options": how the files of the Source folder are read. options are the ones in use (ImportOptions), and,
    after OK, the new ones."""

    def __init__(self, parent, options):
        super().__init__(parent)
        self.setWindowTitle("Import Options")
        self.options = options
        automatic = options.header_lines is None
        self.header_choice = choice("Automatic", "Custom", width=130)
        self.header_choice.setCurrentIndex(0 if automatic else 1)
        self.header_field = field(options.header_lines or 0)
        name = next((name for name, separator in SEPARATORS.items() if separator == options.separator), "Other")
        self.separator_choice = choice(*SEPARATORS, "Other", width=130)
        self.separator_choice.setCurrentText(name)
        self.separator_field = field(options.separator if name == "Other" else "|")
        self.encoding_choice = choice(*ENCODINGS, width=130)
        self.encoding_choice.setCurrentText(next(name for name, encoding in ENCODINGS.items()
                                                 if encoding == options.encoding))
        for box in (self.header_choice, self.separator_choice):
            box.currentTextChanged.connect(self.show_fields)
        self.show_fields()

        self.ok_button, cancel_button = QPushButton("OK"), QPushButton("Cancel")
        self.ok_button.clicked.connect(self.ok)
        self.ok_button.setDefault(True)
        cancel_button.clicked.connect(self.reject)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 16, 20, 16)
        layout.setSpacing(14)
        layout.addWidget(grid(("Header lines:", self.header_choice, self.header_field),
                              ("Separator:", self.separator_choice, self.separator_field),
                              ("Encoding:", self.encoding_choice)))
        layout.addWidget(row(self.ok_button, cancel_button))

    def show_fields(self):
        self.header_field.setEnabled(self.header_choice.currentText() == "Custom")
        self.separator_field.setEnabled(self.separator_choice.currentText() == "Other")

    def ok(self):
        # An empty field of the header lines is not the automatic one.
        header = (self.header_field.text() or "?") if self.header_field.isEnabled() else ""
        separator = self.separator_choice.currentText()
        options, problem = import_options(header, self.separator_field.text() if separator == "Other" else separator,
                                          self.encoding_choice.currentText())
        if problem:
            warn(self, "Import Options", problem)
            return
        self.options = options
        self.accept()


class WavelengthButton(QPushButton):
    """The button of "Pick Found Ones": it opens the list of the wavelengths of the folder, each one with a mark."""
    changed = Signal(str)  # the wavelength clicked, "" for all of them

    def __init__(self):
        super().__init__()
        self.setMenu(QMenu(self))
        self.set_wavelengths([], [])

    def set_wavelengths(self, found, chosen):
        self.found = found
        self.chosen = chosen
        self.menu().clear()
        if found:
            self.menu().addAction(NO_CHOICE, lambda: self.choose([], ""))
        for wavelength in found:
            action = self.menu().addAction(wavelength)
            action.setCheckable(True)
            action.setChecked(wavelength in chosen)
            action.triggered.connect(lambda checked, wavelength=wavelength: self.choose(
                toggle_choice(self.chosen, wavelength), wavelength))
        self.setText(choice_button_text(chosen))

    def choose(self, chosen, clicked):
        self.show_chosen(chosen)
        self.changed.emit(clicked)

    def show_chosen(self, chosen):
        self.chosen = chosen
        for action in self.menu().actions():
            action.setChecked(action.text() in chosen)
        self.setText(choice_button_text(chosen))


class GeneralOptions(QFrame):
    """The card beside the plot: the folders, the curves and the figure."""
    changed = Signal()  # an option that changes the plots
    curves_clicked = Signal(str, str)  # a switch of the curves: the kind that it chooses, and the wavelength or ""

    def __init__(self):
        super().__init__()
        self.setObjectName('card')
        self.setFixedWidth(GENERAL_OPTIONS_WIDTH)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 12, 16, 12)
        layout.setSpacing(9)
        for widget in (*self.directory_rows(), *self.curve_rows(), *self.figure_rows()):
            layout.addWidget(widget)
        for number in (self.dpi_field, self.width_field, self.height_field):
            number.accepted.connect(self.changed)

    def directory_rows(self):
        self.source_field, self.destination_field = folder_field(), folder_field()
        self.source_button, self.destination_button = QPushButton("Choose..."), QPushButton("Choose...")
        folders = QWidget()
        layout = QGridLayout(folders)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setHorizontalSpacing(10)
        layout.setVerticalSpacing(9)
        layout.setColumnStretch(1, 1)
        for row_number, items in enumerate(((QLabel("Source:"), self.source_field, self.source_button),
                                            (QLabel("Destination:"), self.destination_field, self.destination_button))):
            for column_number, item in enumerate(items):
                layout.addWidget(item, row_number, column_number)
        self.refresh_button = disabled(QPushButton("Refresh"))
        self.import_button = QPushButton("Import Options")
        self.join, self.separate = (Switch(text, at_end=True) for text in ("Join All Files", "One Plot per Curve"))
        # The two are never both on: turning one on turns the other off.
        for switch, other in ((self.join, self.separate), (self.separate, self.join)):
            switch.clicked.connect(lambda checked, other=other: other.setChecked(other.isChecked() and not checked))
        self.pdf, self.png = format_box("PDF"), format_box("PNG")
        for box in (self.pdf, self.png):
            box.clicked.connect(lambda checked, box=box: self.keep_one_output(box))
        self.dpi_field = NumberField(DEFAULT_DPI, lambda text: self.size_problem())
        return (section("DIRECTORY"), folders, row(self.refresh_button, self.import_button), self.join, self.separate,
                row("Output format:", self.pdf, self.png, "DPI:", self.dpi_field))

    def curve_rows(self):
        self.uv, self.gradient, self.conductivity, self.fractions = (
            Switch(text, True, at_end=True)
            for text in ("Plot All Unique UV", "Plot Gradient", "Plot Conductivity", "Plot Fractions"))
        self.pick = check("")
        self.wavelengths = disabled(WavelengthButton())
        self.uv.clicked.connect(lambda: self.click_uv("all"))
        self.pick.clicked.connect(lambda: self.click_uv("pick"))
        self.wavelengths.changed.connect(lambda wavelength: self.curves_clicked.emit("UV", wavelength))
        self.kind_switches = {"Conc": self.gradient, "Cond": self.conductivity, "Fraction": self.fractions}
        for kind, switch in self.kind_switches.items():
            switch.clicked.connect(lambda checked, kind=kind: self.curves_clicked.emit(kind, ""))
        self.pick_row = row("Pick Found Ones (nm)", self.wavelengths)
        self.pick_row.layout().addWidget(self.pick)
        return (section("CURVES"), self.uv, self.pick_row, *self.kind_switches.values(),
                row(QPushButton("Manual Curve Edit")))

    def figure_rows(self):
        self.width_field = NumberField(DEFAULT_WIDTH_CM, lambda text: self.size_problem(), 52)
        self.height_field = NumberField(DEFAULT_HEIGHT_CM, lambda text: self.size_problem(), 52)
        languages, (_, self.portuguese) = radio_buttons("English", "Português")
        self.portuguese.toggled.connect(lambda checked: self.changed.emit())
        return (section("FIGURE"), row("Width (cm):", self.width_field, "Height (cm):", self.height_field),
                row("Language:", languages))

    def click_uv(self, clicked):
        """"Plot All Unique UV" and "Pick Found Ones" are never both on (see uv_options)."""
        all_on, pick_on = uv_options(clicked, self.uv.isChecked(), self.pick.isChecked())
        self.uv.setChecked(all_on)
        self.pick.setChecked(pick_on)
        self.wavelengths.setEnabled(pick_on)
        self.curves_clicked.emit("UV", "")

    def set_pairs(self, on):
        """The switches of the curves are only for "XY Pair Curves"."""
        for widget in (self.uv, self.pick_row, *self.kind_switches.values()):
            widget.setEnabled(on)

    def choices(self):
        """What the switches choose, as screen_choice_rows wants it."""
        return (plotted_wavelengths(self.pick.isChecked(), self.wavelengths.chosen), self.uv.isChecked(),
                *(switch.isChecked() for switch in self.kind_switches.values()))

    def follow_table(self, table):
        """The switches follow the curves that were turned on or off in another place: one with all its curves off is turned off.
        With no curves (no folder yet) they stay as they are."""
        if curves_of(table).empty:
            return
        _, all_on, *kinds = self.choices()
        still_on = options_still_on(table, kept_wavelengths(self.wavelengths.chosen, self.wavelengths.found), all_on, *kinds)
        self.wavelengths.show_chosen(still_on["wavelengths"])
        self.uv.setChecked(still_on["all_wavelengths"])
        for switch, name in zip(self.kind_switches.values(), ("plot_grad", "plot_cond", "plot_frac")):
            switch.setChecked(still_on[name])

    def keep_one_output(self, box):
        """The last output format marked cannot be unmarked, and the balloon tells why."""
        problem = output_problem(self.pdf.isChecked(), self.png.isChecked())
        if problem:
            box.setChecked(True)
            show_balloon(box, problem)

    def size_problem(self):
        return figure_size_problem(self.dpi_field.text(), self.width_field.text(), self.height_field.text())

    def settings(self):
        """The settings of PlotConfig that the card gives, but the ones of output."""
        wavelengths, all_wavelengths, gradient, conductivity, fractions = self.choices()
        return {'wavelengths': wavelengths, 'all_wavelengths': all_wavelengths, 'plot_grad': gradient,
                'plot_cond': conductivity, 'plot_frac': fractions, 'fig_width_cm': self.width_field.value(),
                'fig_height_cm': self.height_field.value(), 'lang': 'pt' if self.portuguese.isChecked() else 'en'}

    def output(self):
        """The settings of PlotConfig that are only for the saved files."""
        return {'plot_pdf': self.pdf.isChecked(), 'plot_png': self.png.isChecked(),
                'plot_resolution': self.dpi_field.value(), 'join_files': self.join.isChecked(),
                'separate_curves': self.separate.isChecked()}


# The top: the title and PLOT, always in sight.

def top_bar(plot_button):
    plot_button.setCursor(Qt.PointingHandCursor)
    # A field with a wrong size keeps the focus and its text, so PLOT warns about it.
    plot_button.setFocusPolicy(Qt.NoFocus)
    bar = named(QFrame(), 'bar')
    layout = QHBoxLayout(bar)
    layout.setContentsMargins(20, 8, 20, 8)
    layout.setSpacing(20)
    layout.addWidget(named(QLabel("Chromatography Plot Generator"), 'title'))
    layout.addStretch()
    layout.addWidget(named(QLabel("Only choose your directories and press PLOT if you don't know what to do."), 'hint'))
    layout.addWidget(plot_button)
    return bar


# The bottom: the other options, in the whole width.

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


class YAxisColumn(QWidget):
    """The options of a y axis, with the list of its x axis over them ("Any Columns as X or Y")."""
    changed = Signal()  # its limits
    unit_changed = Signal()

    def __init__(self, axis):
        super().__init__()
        self.axis = axis  # the YAxis of the settings
        name = f"Y{axis.number}"
        self.x_box = choice(width=300)
        self.x_part = column(section(f"X{axis.number} AXIS"), self.x_box)
        self.curves = ListButton()
        self.correct = check(f"Correct All {name} Units To")
        self.unit_field = disabled(field())
        self.correct.clicked.connect(self.change_unit)
        self.unit_field.editingFinished.connect(self.change_unit)
        type_row, (self.numeric, self.text) = radio_buttons("Numeric", "Text Values")
        self.limits = Limits(name, 0, 100)
        self.limits.changed.connect(self.changed)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(9)
        for widget in (self.x_part, section(f"{name} AXIS"), self.curves, row(self.correct, self.unit_field),
                       row("Type:", type_row), self.limits):
            layout.addWidget(widget)

    def change_unit(self):
        self.axis.correct_unit, self.axis.unit = self.correct.isChecked(), self.unit_field.text()
        self.unit_field.setEnabled(self.axis.correct_unit)
        self.unit_changed.emit()

    def show_folder(self, folder, labels):
        """The lists show the curves of the axis in the table (labels: all the ones of the lists)."""
        default = folder.shows_default()
        marked = [] if default else folder.axis_labels(self.axis.number)
        commands = [NO_CHOICE, *([DEFAULT_CHOICE] if folder.settings.free_x else [])] if labels else []
        self.curves.show_items(commands, labels, marked, f"{DEFAULT_CHOICE}   ▼" if default else choice_button_text(marked))
        self.x_part.setVisible(folder.settings.free_x)
        chosen = folder.x_chosen[self.axis.number - 1]
        self.x_box.clear()
        self.x_box.addItems([NO_CHOICE, DEFAULT_CHOICE, *([X_BY_HAND] if chosen == X_BY_HAND else []), *labels])
        self.x_box.setCurrentText(chosen)


class AxesCard(Card):
    """The block "Graphic Axes". x_unit_changed is of the unit of the x axis, and table_changed of what is written in the table of
    the folder (settings: its TableSettings)."""
    x_unit_changed = Signal()

    def __init__(self, settings):
        super().__init__("Graphic Axes")
        self.pairs, self.any_columns = QPushButton("XY | XY Pair Curves"), QPushButton("Any Columns as X or Y")
        modes = QButtonGroup(self)  # only one of the two is pressed
        for button in (self.pairs, self.any_columns):
            button.setCheckable(True)
            modes.addButton(button)
        self.pairs.setChecked(True)
        self.file_names, self.file_units = check("Use File Y Names"), check("Use File Units")

        self.x_limits = Limits("X", 3, 160)
        self.x_limits.changed.connect(self.changed)
        self.x_unit_box = disabled(choice(NO_X_UNIT, width=90))
        self.unit_before = None  # what the box had before "Correct All X Units To" was turned on
        self.correct_x = check("Correct All X Units To")
        self.correct_x_field = disabled(field(NO_X_UNIT))
        self.correct_x.clicked.connect(self.click_correct_x)
        self.correct_x_field.editingFinished.connect(self.x_unit_changed)
        self.convert = check("Convert X Unit To")
        self.convert_field, self.factor_field = disabled(field("min")), disabled(field(0.5))
        for text_field in (self.convert_field, self.factor_field):
            self.convert.toggled.connect(text_field.setEnabled)
            text_field.editingFinished.connect(self.changed)

        self.columns = [YAxisColumn(axis) for axis in settings.y_axes]
        for axis_column in self.columns:
            axis_column.changed.connect(self.changed)
        self.distance_field = NumberField(50, y_axes_distance_problem)
        self.fill(row(self.pairs, self.any_columns, self.file_names, self.file_units),
                  section("X AXIS"),
                  row(self.x_limits,
                      column(row("Plot Only With X in:", self.x_unit_box, self.correct_x, self.correct_x_field),
                             row(self.convert, self.convert_field, "Conversion Factor:", self.factor_field)), spacing=50),
                  row(*self.columns, spacing=50), row("Y2-Y3 Distance:", self.distance_field), opened=True)

    def click_correct_x(self):
        """Turned on, the unit is typed, and it takes the place of the ones of the files. Turned off, the box has again the unit
        that it had before."""
        if self.correct_x.isChecked():
            self.unit_before = self.x_unit_box.currentText()
            if self.correct_x_field.text() == NO_X_UNIT:
                self.correct_x_field.clear()
        self.correct_x_field.setEnabled(self.correct_x.isChecked())
        self.x_unit_changed.emit()

    def start_folder(self, units):
        """The x unit of a new folder, with these units: the first one is chosen or, without any, "Correct All X Units To" is on
        and locked, with NO_UNIT in its field."""
        self.unit_before = None
        self.show_x_units(units, units[0] if units else NO_X_UNIT)
        self.correct_x.setChecked(not units)
        self.correct_x.setEnabled(bool(units))
        self.correct_x_field.setText(NO_X_UNIT if units else NO_UNIT)
        self.correct_x_field.setEnabled(not units)

    def show_x_units(self, units, chosen=None):
        """Make the list of the box again, keeping its unit while it is in it."""
        chosen = chosen or self.x_unit_box.currentText()
        if not self.correct_x.isChecked() and self.unit_before is not None:
            chosen, self.unit_before = self.unit_before, None
        self.x_unit_box.clear()
        self.x_unit_box.addItems(units or [NO_X_UNIT])
        self.x_unit_box.setCurrentText(kept_x_unit(chosen, units))
        self.x_unit_box.setEnabled(bool(units))

    def x_unit(self):
        """(settings of PlotConfig, problem, notes) of the unit of the x axis (see x_unit_settings)."""
        return x_unit_settings(self.x_unit_box.currentText(), self.correct_x.isChecked(), self.correct_x_field.text(),
                               self.convert.isChecked(), self.convert_field.text(), self.factor_field.text())

    def y_axes(self, folder):
        """What the window shows of the y axes, as custom_axes_settings wants it."""
        return [{"chosen": folder.axis_labels(axis_column.axis.number), "has_x": folder.has_x(axis_column.axis.number),
                 "limits": dict(zip(("min", "max"), axis_column.limits.values()))} for axis_column in self.columns]

    def show_folder(self, folder):
        labels = list(folder.items())
        for axis_column in self.columns:
            axis_column.show_folder(folder, labels)

    def settings(self):
        """The settings of PlotConfig that the block gives, but the ones of x_unit and of y_axes."""
        (x_min_auto, x_min), (x_max_auto, x_max) = self.x_limits.values()
        return {'x_min_auto': x_min_auto, 'xmin': x_min, 'x_max_auto': x_max_auto, 'xmax': x_max,
                'raw_col_names': self.file_names.isChecked(), 'second_y_axis_distance': self.distance_field.value()}


class PickValuesDialog(QDialog):
    """Window "Pick Values": the values of the curves of text, to mark the selected ones. After OK, chosen has the marked ones."""

    def __init__(self, parent, names, chosen):
        super().__init__(parent)
        self.setWindowTitle("Pick Values")
        self.resize(340, 420)
        self.chosen = chosen
        self.list = QListWidget()
        for name in names:
            item = QListWidgetItem(name)
            item.setFlags(Qt.ItemIsEnabled | Qt.ItemIsUserCheckable)
            item.setCheckState(Qt.Checked if name in chosen else Qt.Unchecked)
            self.list.addItem(item)
        select_all, deselect_all = QPushButton("Select All"), QPushButton("Deselect All")
        select_all.clicked.connect(lambda: self.mark(Qt.Checked))
        deselect_all.clicked.connect(lambda: self.mark(Qt.Unchecked))
        self.ok_button, cancel_button = QPushButton("OK"), QPushButton("Cancel")
        self.ok_button.clicked.connect(self.ok)
        cancel_button.clicked.connect(self.reject)
        layout = QVBoxLayout(self)
        for widget in (row(select_all, deselect_all), self.list, row(self.ok_button, cancel_button)):
            layout.addWidget(widget)

    def items(self):
        return [self.list.item(position) for position in range(self.list.count())]

    def mark(self, state):
        for item in self.items():
            item.setCheckState(state)

    def ok(self):
        self.chosen = [item.text() for item in self.items() if item.checkState() == Qt.Checked]
        self.accept()


class FractionsCard(Card):
    """The block "Fractions": which ones have their names and marks. The selected ones are of the file in the preview."""

    def __init__(self):
        super().__init__("Fractions")
        self.names_all, self.names_selected = check("Show All", True), check("Show Selected")
        self.marks_all, self.marks_selected = check("Show All"), check("Show Selected", True)
        self.marks_low = check("Low Marks for the Others", True)
        self.selected_field = disabled(field('', 260))
        self.all_files_button = QPushButton("Use in All Files")
        self.fill(grid(("Fraction Names:", self.names_all, self.names_selected, disabled(QPushButton("Name Selected Format"))),
                       ("Fraction Marks:", self.marks_all, self.marks_selected, disabled(QPushButton("Mark Selected Format")),
                        self.marks_low)),
                  row("Selected Fractions (this file):", self.selected_field, self.all_files_button))
        self.marks_all.toggled.connect(lambda checked: self.marks_low.setEnabled(not checked))

    def settings(self, mark_height, mark_opacity):
        """The settings of PlotConfig that the block gives. With "Show All" off, the fractions can still have a low mark."""
        low = not self.marks_all.isChecked() and self.marks_low.isChecked()
        return {'fraction_names_auto': self.names_all.isChecked(), 'frac_names_selected': self.names_selected.isChecked(),
                'frac_marks_all': self.marks_all.isChecked() or low, 'frac_marks_selected': self.marks_selected.isChecked(),
                'cat_bar_height': LOW_MARK_HEIGHT if low else mark_height,
                'cat_bar_opacity': LOW_MARK_OPACITY if low else mark_opacity}


class FormatCard(Card):
    """The block "Format". sizes_changed is of the sizes that are written in the table of the folder."""
    sizes_changed = Signal()

    def __init__(self):
        super().__init__("Format")
        fonts = installed_fonts()
        self.title_font, self.graphic_font = choice(*fonts), choice(*fonts)
        for box in (self.title_font, self.graphic_font):
            box.setCurrentText(default_font(fonts))
            box.textActivated.connect(lambda text: self.changed.emit())
        self.title_size = font_size_field("Title Font Size", 12, True)
        self.title_bold, self.title_italic = check("Title Bold", True), check("Title Italic")
        self.title_distance = NumberField(10, title_distance_problem)
        self.label_size = font_size_field("Label XY Size", 10, True)
        self.graphic_bold = check("Graphic Bold", True)
        self.ticks_size = font_size_field("Ticks Size", 8, False)
        self.set_line_size, self.line_size = check("Set All Line Sizes To"), disabled(NumberField(1, line_size_problem))
        self.set_line_size.toggled.connect(self.line_size.setEnabled)
        self.bar_width = percent_field(0, 80)
        self.set_line_size.clicked.connect(lambda checked: self.sizes_changed.emit())
        self.line_size.accepted.connect(self.sizes_changed)
        self.bar_width.accepted.connect(self.sizes_changed)
        self.label_fields = [disabled(field('', 230)) for _ in range(4)]
        self.by_file_button = QPushButton("Axis Labels By File")
        x_label, *y_labels = self.label_fields
        self.legend_size = font_size_field("Legend Font Size", 8, True)
        self.legend_columns = NumberField(4, legend_columns_problem)
        self.fill(section("TITLE"),
                  row("Title Font:", self.title_font, "Title Font Size:", self.title_size, self.title_bold,
                      self.title_italic, "Distance Title-Graphic:", self.title_distance),
                  section("GRAPHIC"),
                  row("Graphic Font:", self.graphic_font, "Label XY Size:", self.label_size, self.graphic_bold),
                  row("Ticks Size:", self.ticks_size, self.set_line_size, self.line_size, "Bar Width (% X Interval):",
                      self.bar_width, QPushButton("Manual Curve Format")),
                  section("AXIS LABELS"),
                  grid(("X Label:", x_label, "", self.by_file_button),
                       ("Y1 Label:", y_labels[0], "Y2 Label:", y_labels[1], "Y3 Label:", y_labels[2])),
                  section("LEGEND"),
                  row("Legend Font Size:", self.legend_size, "Legend Columns:", self.legend_columns))

    def show_labels(self, labels):
        """The labels of the axes of all the files (see Folder.labels): empty, with a hint, when they are not the same."""
        for label_field, texts in zip(self.label_fields, zip(*labels) if labels else [()] * 4):
            if label_field.hasFocus() and label_field.isModified():
                continue  # it is being typed
            found = set(texts) - {""}
            label_field.setText(found.pop() if len(found) == 1 else "")
            label_field.setPlaceholderText("Type to use one for all" if found else "")
            label_field.setEnabled(any(texts))
            label_field.setModified(False)

    def settings(self):
        """The settings of PlotConfig that the block gives."""
        return {'title_font': self.title_font.currentText(), 'title_size': int(self.title_size.value()),
                'title_weight': 'bold' if self.title_bold.isChecked() else 'normal',
                'title_style': 'italic' if self.title_italic.isChecked() else 'normal',
                'title_distance': self.title_distance.value(), 'font': self.graphic_font.currentText(),
                'font_size': int(self.label_size.value()),
                'font_weight': 'bold' if self.graphic_bold.isChecked() else 'normal',
                'tick_label_size': self.ticks_size.value(), 'cat_bar_width': self.bar_width.value() / 100,
                'legend_font_size': int(self.legend_size.value()), 'legend_columns': int(self.legend_columns.value())}


class TextValuesCard(Card):
    """The block "Text Values": the marks and the names of the curves of text, and which values have them in the ones that are not
    fractions."""
    selected_changed = Signal()

    def __init__(self):
        super().__init__("Text Values")
        self.mark_height, self.mark_opacity = percent_field(1, 20), percent_field(2, 50)
        self.name_size = font_size_field("Name Label Size", 8, False)
        self.name_percent, self.distance, self.oscillate, self.shift = (
            percent_field(position, default) for position, default in ((3, 100), (4, 20), (5, 75), (6, 40)))
        self.names_all, self.names_selected = check("Show All", True), check("Show Selected")
        self.marks_all, self.marks_selected = check("Show All", True), check("Show Selected")
        self.selected_field = disabled(field('', 260))
        self.pick_button = disabled(QPushButton("Pick Values"))
        self.selected_field.editingFinished.connect(self.selected_changed)
        for switch in (self.names_selected, self.marks_selected):
            switch.clicked.connect(lambda checked: self.enable_selected())
        self.fill(section("MARKS"), row("Height (Y %):", self.mark_height, "Opacity (%):", self.mark_opacity),
                  section("LABELS"),
                  grid(("Name Size:", self.name_size, "Name Size (% X Interval):", self.name_percent,
                        "Name Distance (% Mark Height):", self.distance),
                       ("Name Height Oscillate (%):", self.oscillate, "Name Horizontal Shift (% X Interval):", self.shift)),
                  section("PRESENTATION"),
                  grid(("Names:", self.names_all, self.names_selected, disabled(QPushButton("Name Selected Format"))),
                       ("Marks:", self.marks_all, self.marks_selected, disabled(QPushButton("Mark Selected Format")))),
                  row("Selected Values:", self.selected_field, self.pick_button))

    def has_selected(self):
        return self.names_selected.isChecked() or self.marks_selected.isChecked()

    def enable_selected(self):
        self.selected_field.setEnabled(self.has_selected())
        self.pick_button.setEnabled(self.has_selected())

    def settings(self):
        """The settings of PlotConfig that the block gives, but the height and the opacity of the marks of the fractions."""
        return {'cat_label_size': self.name_size.value(), 'cat_label_size_ratio': self.name_percent.value() / 100,
                'cat_label_distance': self.distance.value() / 100, 'cat_label_height_offset': self.oscillate.value() / 100,
                'cat_label_center': self.shift.value() / 100,
                'text_options': {'fraction_names_auto': self.names_all.isChecked(),
                                 'frac_names_selected': self.names_selected.isChecked(),
                                 'frac_marks_all': self.marks_all.isChecked(),
                                 'frac_marks_selected': self.marks_selected.isChecked(),
                                 'cat_bar_height': self.mark_height.value() / 100,
                                 'cat_bar_opacity': self.mark_opacity.value() / 100}}


def data_card():
    # Made-up numbers, only to see how the table looks.
    table = QTableWidget(6, 4)
    table.setHorizontalHeaderLabels(["A: mL", "B: mAU", "C: mL", "D: mS/cm"])
    for line in range(table.rowCount()):
        for column_number, value in enumerate((line * 0.5, 1.2 + line * 3, line * 0.5, 15 + line * 0.1)):
            table.setItem(line, column_number, QTableWidgetItem(f"{value:.2f}"))
    table.setAlternatingRowColors(True)
    table.setShowGrid(False)
    table.verticalHeader().hide()
    table.verticalHeader().setDefaultSectionSize(30)
    table.horizontalHeader().setDefaultSectionSize(130)
    table.horizontalHeader().setDefaultAlignment(Qt.AlignLeft | Qt.AlignVCenter)
    table.horizontalHeader().setHighlightSections(False)
    table.setFixedHeight(230)
    card = Card("Data Visualization")
    card.fill(choice("Example file.txt", width=420), table)
    return card


class PrototypeWindow(QMainWindow):
    NO_FOLDER = "Choose the Source folder to see the plots of its files."
    NO_FILES = "No file of the Source folder could be read."

    def __init__(self):
        super().__init__()
        self.setWindowTitle("Chromatography Plot Generator")
        self.resize(1280, 800)  # the size when the window is not maximized
        self.destination = ""
        self.import_options = ImportOptions()
        self.settings = TableSettings()
        self.folder = Folder("", settings=self.settings)  # no folder yet

        self.axes, self.fractions, self.format, self.text_values = (
            AxesCard(self.settings), FractionsCard(), FormatCard(), TextValuesCard())
        self.options = GeneralOptions()
        self.plot_card = PlotCard(self.fractions.selected_field, self.draw)
        self.plot_card.show_run(Run(problem=self.NO_FOLDER))
        self.tabs = FileTabs()
        self.plot_button = named(QPushButton("PLOT"), 'plot')
        self.connect_options()
        self.axes.show_folder(self.folder)

        page = named(column(self.plot_area(), self.axes, self.fractions, self.format, self.text_values, data_card()), 'page')
        page.layout().setContentsMargins(20, 12, 12, 16)
        page.layout().setSpacing(12)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        # Always there: the width of the plot, and so its height, does not change when a block opens.
        scroll.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOn)
        scroll.setWidget(page)

        central = named(QWidget(), 'page')
        layout = QVBoxLayout(central)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        layout.addWidget(top_bar(self.plot_button))
        layout.addWidget(scroll, 1)
        self.setCentralWidget(central)

    def connect_options(self):
        self.tabs.file_chosen.connect(lambda position: self.show_file())
        self.plot_button.clicked.connect(self.plot)
        options, axes = self.options, self.axes
        options.source_button.clicked.connect(self.choose_source)
        options.destination_button.clicked.connect(self.choose_destination)
        options.refresh_button.clicked.connect(lambda: self.read_folder(self.folder.path))
        options.import_button.clicked.connect(self.choose_import_options)
        options.curves_clicked.connect(self.choose_curves)
        for block in (options, axes, self.fractions, self.format, self.text_values):
            block.changed.connect(self.refresh)

        axes.any_columns.toggled.connect(self.use_free_x)
        axes.file_units.clicked.connect(lambda checked: self.use_file_units(checked))
        axes.x_unit_box.textActivated.connect(lambda text: self.refresh())
        axes.x_unit_changed.connect(self.write_x_units)
        for axis_column in axes.columns:
            number = axis_column.axis.number
            axis_column.unit_changed.connect(self.write_units)
            axis_column.text.toggled.connect(lambda checked, number=number: self.change(
                self.folder.choose_type, number, "cat" if checked else "num"))
            axis_column.curves.item_clicked.connect(lambda label, on, number=number: self.choose_y(number, label, on))
            axis_column.curves.command_clicked.connect(lambda command, number=number: self.change(
                self.folder.clear_y, number) if command == NO_CHOICE else self.change(self.folder.choose_default))
            axis_column.x_box.textActivated.connect(
                lambda label, number=number: self.change(self.folder.choose_x, number, label))
        self.format.sizes_changed.connect(self.write_sizes)
        for axis, label_field in enumerate(self.format.label_fields):
            label_field.editingFinished.connect(lambda axis=axis: self.write_label(axis))
        self.fractions.all_files_button.clicked.connect(self.select_in_all_files)
        self.text_values.selected_changed.connect(self.use_selected_values)
        self.text_values.pick_button.clicked.connect(self.pick_values)

    def plot_area(self):
        """The files, the plot and, on the right, the general options."""
        left = QVBoxLayout()
        left.setSpacing(0)  # the tabs touch the card
        left.addWidget(self.tabs)
        left.addWidget(self.plot_card)
        left.addStretch()
        area = QWidget()
        layout = QHBoxLayout(area)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(14)
        layout.addLayout(left, 1)
        layout.addWidget(self.options, 0, Qt.AlignTop)
        return area

    # The folders.

    def choose_source(self):
        path = QFileDialog.getExistingDirectory(self, "Source folder", self.folder.path)
        if path:
            self.read_folder(path)

    def choose_destination(self):
        path = QFileDialog.getExistingDirectory(self, "Destination folder", self.destination)
        if path:
            self.destination = path
            self.options.destination_field.setText(path)

    def choose_import_options(self):
        """After OK, the folder, if there is one, is read again with the new options."""
        dialog = ImportOptionsDialog(self, self.import_options)
        if dialog.exec():
            self.import_options = dialog.options
            if self.folder.path:
                self.read_folder(self.folder.path)

    def read_folder(self, path):
        """Read the folder and show its first file. Read again (Refresh, Import Options), it keeps the open file and the
        selected fractions."""
        same = self.folder.path == path
        open_file = self.tabs.names[self.tabs.current] if same and self.tabs.names else None
        with wait_cursor():
            self.folder = Folder(path, self.import_options, self.settings, self.folder.selected() if same else None)
        folder = self.folder
        folder.selected_values = self.text_values.selected_field.text()
        self.options.source_field.setText(path)
        self.options.refresh_button.setEnabled(True)
        self.options.wavelengths.set_wavelengths(folder.wavelengths, default_wavelengths(folder.wavelengths))
        self.axes.start_folder(table_x_units(folder.table))
        self.write_x_units(redraw=False)
        folder.choose_curves(self.options.choices())
        self.tabs.set_files(folder.files, folder.files.index(open_file) if open_file in folder.files else 0)
        self.show_table()
        self.show_file()

        message = folder_message(folder.unreadable, folder.file_count)
        if folder.unreadable:
            show_report(self, "Source folder report", message)
        elif folder.file_count == 0:
            warn(self, "Source folder", message)
        else:
            inform(self, "Source folder", message)

    # The options that write in the table of the folder.

    def change(self, write, *args):
        """Call write(*args), that changes the table; then the switches of the curves, the lists and the plot follow it."""
        write(*args)
        if not self.settings.free_x:
            self.options.follow_table(self.folder.table)
        self.show_table()
        self.refresh()

    def choose_curves(self, kind, wavelength):
        rows = standard_rows(self.folder.table, kind, wavelength or None)
        self.folder.choose_curves(self.options.choices(), rows)
        self.show_table()
        self.refresh()

    def choose_y(self, number, label, on):
        def write():
            for kind in self.folder.choose_y(number, label, on):
                self.options.kind_switches[kind].setChecked(True)

        self.change(write)

    def use_free_x(self, on):
        self.options.set_pairs(not on)
        self.change(self.folder.use_free_x, on)

    def use_file_units(self, on):
        self.settings.use_file_units = on
        self.write_units()

    def write_units(self):
        self.folder.write_units()
        self.show_table()
        self.refresh()

    def write_x_units(self, redraw=True):
        self.folder.write_x_units(self.axes.x_unit()[0]['x_unit'], self.axes.correct_x.isChecked())
        if self.axes.correct_x.isEnabled():
            self.axes.show_x_units(table_x_units(self.folder.table))
        if redraw:
            self.refresh()

    def write_sizes(self):
        self.settings.line_size = self.format.line_size.text() if self.format.set_line_size.isChecked() else ""
        self.folder.write_line_sizes()
        if self.format.bar_width.text() != self.settings.bar_width:
            self.folder.choose_bar_width(self.format.bar_width.text())
        self.refresh()

    def write_label(self, axis):
        """A label typed for an axis, in all the files. A field that was only visited changes nothing."""
        if self.format.label_fields[axis].isModified():
            self.folder.write_label(axis, self.format.label_fields[axis].text())
            self.refresh()

    # The selected values.

    def select_in_all_files(self):
        """The selected fractions of the file in the preview are the ones of all the files, where they have them."""
        for run in self.folder.runs.values():
            run.selected = self.plot_card.view.run.selected & set(run.names)

    def use_selected_values(self):
        self.folder.selected_values = self.text_values.selected_field.text()
        self.refresh()

    def pick_values(self):
        table = self.folder.table
        names = folder_fractions(table[text_rows(table, False)], self.folder.data)
        problem = fractions_list_problem(names, False)
        if problem:
            warn(self, "Pick Values", problem)
            return
        dialog = PickValuesDialog(self, names, parse_selected_fractions(self.text_values.selected_field.text()))
        if dialog.exec():
            self.text_values.selected_field.setText(",".join(dialog.chosen))
            self.use_selected_values()

    # The plot.

    def show_table(self):
        """The lists of the axes show the table."""
        self.axes.show_folder(self.folder)

    def show_file(self):
        """Show the file of the tab in front."""
        self.follow_fractions()
        with wait_cursor():
            self.plot_card.show_run(self.folder.runs[self.tabs.names[self.tabs.current]] if self.tabs.names
                                    else Run(problem=self.NO_FILES))

    def refresh(self):
        """An option changed: the labels and the plot follow it (see draw)."""
        self.follow_fractions()
        self.plot_card.redraw_soon()

    def follow_fractions(self):
        self.plot_card.fractions_on = self.options.fractions.isChecked() and not self.folder.with_groups

    def draw(self, run):
        """Make the plot of the run, and show the labels of the axes."""
        cfg, problem = self.config()
        self.format.show_labels(list(self.folder.labels(cfg).values()))
        run.draw(self.folder, cfg, problem)

    def config(self, **output):
        """(PlotConfig, problem) of what the window shows, with the settings of output (e.g. plot_pdf). problem is why it cannot be
        used, or None."""
        x_unit, x_problem, _ = self.axes.x_unit()
        y_axes, y_problem = custom_axes_settings(self.folder.with_groups, self.axes.y_axes(self.folder))
        text = self.text_values
        cfg = PlotConfig(**self.options.settings(), **self.axes.settings(), **x_unit, **y_axes, **self.format.settings(),
                         **text.settings(), **self.fractions.settings(text.mark_height.value() / 100,
                                                                          text.mark_opacity.value() / 100), **output)
        problem = y_problem or (None if self.folder.with_groups else x_problem)
        return cfg, problem

    def typed_problem(self):
        """Why what is typed in a field cannot be used, or None: the first one, in the order of the window."""
        for number in self.findChildren(NumberField):
            if number.isEnabled() and number.problem():
                return number.problem()
        return (selected_fractions_problem(self.text_values.selected_field.text(), False)
                if self.text_values.has_selected() else None)

    def plot(self):
        """PLOT: save the plots of all the files in the Destination folder."""
        if folders_missing(bool(self.folder.path), bool(self.destination)):
            warn(self, "No folder", "Choose the Source and Destination folders")
            return
        problem = self.typed_problem()
        if problem:
            warn(self, "Not accepted", problem)
            return
        cfg, problem = self.config(**self.options.output(), import_options=self.import_options)
        if problem:
            warn(self, "Nothing to plot", problem[0].upper() + problem[1:])
            return
        if not self.folder.with_groups and nothing_to_plot(self.folder.table):
            warn(self, "Nothing to plot", "Choose a wavelength, Plot All Unique UV or another curve")
            return
        with wait_cursor():
            failures, warnings = check_and_process_files_to_plot(cfg, self.folder.path, self.destination,
                                                                 self.folder.table_to_plot(), self.folder.data)
        # The notes about the x unit come first in the warnings of the report.
        text = report_text(failures, [("X unit", note) for note in self.axes.x_unit()[2]] + warnings)
        if text:
            show_report(self, "Plot report", text)


def main():
    app = QApplication(sys.argv)
    app.setStyle('Fusion')  # the same look in every Windows version
    app.styleHints().setColorScheme(Qt.ColorScheme.Light)  # COLORS are of a light window
    app.setStyleSheet(STYLE)
    window = PrototypeWindow()
    window.showMaximized()
    sys.exit(app.exec())


if __name__ == '__main__':
    main()
