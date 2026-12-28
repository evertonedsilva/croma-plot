"""The new main window, in PySide6: choose the folders, see the plot of each file and save them with PLOT. The plots are the ones
of plotting.py, and what is seen is what is saved. The blocks under the plot do nothing yet, but "Plot Only With X in"."""
import re
import sys
from contextlib import contextmanager
from dataclasses import dataclass, field as dataclass_field, replace
from html import escape

import matplotlib

matplotlib.use('Agg')  # before plotting.py: the plots are drawn in memory, and PlotView shows them

import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from matplotlib.backends.backend_agg import FigureCanvasAgg  # noqa: E402
from matplotlib.colors import to_hex  # noqa: E402
from PySide6.QtCore import QPointF, QRectF, QSize, Qt, QTimer, QVariantAnimation, Signal  # noqa: E402
from PySide6.QtGui import QColor, QCursor, QImage, QPainter, QPainterPath, QPen  # noqa: E402
from PySide6.QtWidgets import (QApplication, QButtonGroup, QCheckBox, QComboBox, QDialog, QFileDialog,  # noqa: E402
                               QFrame, QGridLayout, QHBoxLayout, QLabel, QLineEdit, QMainWindow, QMenu, QMessageBox,
                               QPlainTextEdit, QPushButton, QRadioButton, QScrollArea, QSizePolicy, QTableWidget,
                               QTableWidgetItem, QToolTip, QVBoxLayout, QWidget)

from config import PlotConfig  # noqa: E402
from gui_rules import (choice_button_text, default_wavelengths, ENCODINGS, figure_size_problem,  # noqa: E402
                       fill_full_names, fill_typed_units, fill_x_units, folder_message, folders_missing, import_options,
                       NO_CHOICE, NO_X_UNIT, nothing_to_plot, output_problem, plotted_wavelengths, report_text,
                       screen_choice_rows, SEPARATORS, table_x_units, toggle_choice, uv_options, without_field_name)
from plotting import (check_and_process_files_to_plot, chroma_plotting, fraction_name,  # noqa: E402
                      is_non_fraction)
from reader import (column_before, curves_of, ImportOptions, NO_UNIT, scan_folder,  # noqa: E402
                    table_wavelengths)

# The size of the figure when the window opens, and the one that the fields go back to when it is not accepted.
DEFAULT_WIDTH_CM = 17
DEFAULT_HEIGHT_CM = 10.5
DEFAULT_DPI = 300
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


def limits(low, high):
    """The limits of an axis: each one automatic, or typed."""
    return grid(*((name, radios("Automatic", "Custom:"), disabled(field(value)))
                  for name, value in (("Min:", low), ("Max:", high))))


class Card(QFrame):
    """A block of the settings, that opens and closes with a click on its title."""

    def __init__(self, title, *widgets):
        super().__init__()
        self.setObjectName('card')
        self.title = title
        layout = QVBoxLayout(self)
        layout.setContentsMargins(18, 8, 18, 10)
        self.button = named(QPushButton(), 'cardTitle')
        self.button.setCursor(Qt.PointingHandCursor)
        self.button.clicked.connect(lambda: self.show_body(self.body.isHidden()))
        self.body = column(*widgets)
        layout.addWidget(self.button)
        layout.addWidget(self.body)
        self.show_body(False)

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


# The files: each one with its plot, made by plotting.py, and what the cursor and the selection need from it.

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


@dataclass(frozen=True)
class PlotOptions:
    """What the window chooses for the plots of all the files, in the preview and in PLOT."""
    uv: bool = True
    wavelengths: tuple = ()
    gradient: bool = True
    conductivity: bool = True
    fractions: bool = True
    width_cm: float = DEFAULT_WIDTH_CM
    height_cm: float = DEFAULT_HEIGHT_CM
    lang: str = 'en'
    x_unit: str = ""

    def config(self, **output):
        """The PlotConfig of the options, with the settings of output (e.g. plot_pdf). All the fractions have a low mark, and
        only the selected ones have their bars."""
        return PlotConfig(all_wavelengths=self.uv, wavelengths=self.wavelengths, plot_grad=self.gradient,
                          plot_cond=self.conductivity, plot_frac=self.fractions, fig_width_cm=self.width_cm,
                          fig_height_cm=self.height_cm, lang=self.lang, x_unit=self.x_unit, cat_bar_height=0.025,
                          cat_bar_opacity=0.25, frac_marks_selected=True, **output)


def chosen_curves(table, cfg):
    """A copy of the table with only the curves that the settings choose on."""
    return table.assign(user_enabled=screen_choice_rows(table, cfg.wavelengths, cfg.all_wavelengths, cfg.plot_grad,
                                                        cfg.plot_cond, cfg.plot_frac))


@dataclass
class Run:
    """A file: its rows of the table and its values, and what comes from its plot. With a problem (why it cannot be plotted), it
    has no figure."""
    file: str = ""
    rows: object = None
    data: object = None
    figure: object = None
    x_unit: str = ""
    curves: list = dataclass_field(default_factory=list)
    fractions: list = dataclass_field(default_factory=list)
    selected: set = dataclass_field(default_factory=set)  # names of fractions
    problem: str = ""
    drawn_with: object = None  # the options and the selected names of the figure

    def selected_names(self):
        """The names of the selected fractions, each one once, in the order of the file."""
        return list(dict.fromkeys(fraction.name for fraction in self.fractions if fraction.name in self.selected))

    def draw(self, options):
        """Make the figure with the options (PlotOptions), unless it is already the one of them."""
        names = self.selected_names()
        if self.rows is None or self.drawn_with == (options, names):
            return
        self.drawn_with = (options, names)
        cfg = options.config()
        rows = chosen_curves(self.rows, cfg).assign(user_selected_fractions=",".join(names))
        try:
            self.figure, self.problem = draw_figure(cfg, self.file, rows, self.data), ""
        except Exception as error:
            self.figure, self.curves, self.problem = None, [], f"{self.file}: {error}"
            return
        FigureCanvasAgg(self.figure)  # closing the figure took its canvas, that makes the image
        self.x_unit = unit_of(self.figure.axes[0].get_xlabel())
        self.curves = curves_in(self.figure)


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
        return plt.gcf()
    finally:
        plt.close = close
        plt.close('all')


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


def fractions_in(rows, data):
    """The fractions of a file (rows of the table), without the ones as Waste, that the plot leaves out too."""
    found = rows[rows["user_kind"] == "Fraction"]
    if found.empty:
        return []
    names = found.iloc[0]["column_id"]
    volume = column_before(names)
    lines = data.loc[data[volume].notna(), [volume, names]]
    starts = lines[volume].tolist()
    # Each fraction ends at the start of the next one; the last one has no width.
    fractions = [Fraction(fraction_name(name), start, end)
                 for name, start, end in zip(lines[names], starts, starts[1:] + starts[-1:])
                 if name == name and not is_non_fraction(fraction_name(name))]  # NaN, no name, is not equal to itself
    absorbance = absorbance_of(rows, data)
    if absorbance is None:
        return fractions
    x, y = absorbance
    means = []
    for fraction in fractions:
        values = y[(x >= fraction.start) & (x < fraction.end)]
        means.append(max(values.mean(), 0) if len(values) else 0)
    highest = max(means, default=0)
    for fraction, mean in zip(fractions, means):
        fraction.tint = mean / highest if highest else 0
    return fractions


class Folder:
    """The Source folder: its files, read once, and what the window needs from them. selected has the names of the fractions
    already selected in each file (file -> names), to keep them when the folder is read again."""

    def __init__(self, path, options=ImportOptions(), selected=None):
        self.path = path
        self.unreadable, self.file_count, _, table, self.data = scan_folder(path, options)
        table = curves_of(table).copy()
        fill_typed_units(table, [], use_file_units=False)
        self.x_units = table_x_units(table)
        if not self.x_units:
            # As the main window does: with no unit in any file, "Correct All X Units To" is on, with NO_UNIT.
            fill_x_units(table, NO_UNIT, correct_all=True)
        fill_full_names(table)
        self.table = table
        self.wavelengths = table_wavelengths(table)
        self.files = sorted(self.data, key=str.lower)
        self.runs = {}
        for file in self.files:
            rows = table[table["file"] == file]
            self.runs[file] = Run(file, rows, self.data[file], fractions=fractions_in(rows, self.data[file]),
                                  selected=(selected or {}).get(file, set()))

    def selected(self):
        return {file: run.selected for file, run in self.runs.items()}

    def x_unit(self, shown):
        """The x unit of the plots (see PlotConfig), from the one shown in "Plot Only With X in"."""
        if not self.x_units:
            return NO_UNIT
        return "" if shown == NO_X_UNIT else shown

    def table_to_plot(self, cfg):
        """The table for PLOT: the curves that the settings choose, and the fractions selected in each file."""
        table = chosen_curves(self.table, cfg)
        names = {file: ",".join(run.selected_names()) for file, run in self.runs.items()}
        return table.assign(user_selected_fractions=table["file"].map(names).fillna(""))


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
        for position, fraction in enumerate(self.run.fractions):
            if fraction.start <= x < fraction.end:
                self.fraction_clicked.emit(position)
                return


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
    selected fractions."""
    NO_VALUES = "Move the cursor over the plot to read the values. Click a fraction to show its bar."

    def __init__(self, selected_field):
        super().__init__()
        self.setObjectName('plotCard')
        self.selected_field = selected_field
        self.options = PlotOptions()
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

    def use_options(self, options):
        """The options changed: the plot follows them."""
        self.options = options
        self.redraw_timer.start()

    def redraw(self):
        self.view.run.draw(self.options)
        self.view.figure_changed()
        self.show_selected()

    def show_run(self, run):
        run.draw(self.options)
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
            button = FractionTube(fraction, run.x_unit)
            button.clicked.connect(lambda checked, position=position: self.toggle_fraction(position))
            layout.addWidget(button, 1)
            self.buttons.append(button)
        self.strip.setWidget(strip)
        self.strip.setVisible(bool(run.fractions))
        self.show_selected()

    def toggle_fraction(self, position):
        """Select the fraction, or take it out: from a click on its tube or on the plot. Not with the fractions off."""
        run = self.view.run
        if self.options.fractions:
            self.select(run.selected ^ {run.fractions[position].name})

    def select(self, names):
        """Draw the plot again with the bars of the fractions with these names."""
        self.view.run.selected = names
        self.redraw()

    def show_selected(self):
        run = self.view.run
        for button, fraction in zip(self.buttons, run.fractions):
            button.setChecked(fraction.name in run.selected)
        self.strip.setEnabled(self.options.fractions)
        self.clear_button.setEnabled(self.options.fractions and bool(run.selected))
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
    changed = Signal()

    def __init__(self):
        super().__init__()
        self.setMenu(QMenu(self))
        self.set_wavelengths([], [])

    def set_wavelengths(self, found, chosen):
        self.found = found
        self.chosen = chosen
        self.menu().clear()
        if found:
            self.menu().addAction(NO_CHOICE, lambda: self.choose([]))
        for wavelength in found:
            action = self.menu().addAction(wavelength)
            action.setCheckable(True)
            action.setChecked(wavelength in chosen)
            action.triggered.connect(lambda checked, wavelength=wavelength: self.choose(
                toggle_choice(self.chosen, wavelength)))
        self.setText(choice_button_text(chosen))

    def choose(self, chosen):
        self.chosen = chosen
        for action in self.menu().actions():
            action.setChecked(action.text() in chosen)
        self.setText(choice_button_text(chosen))
        self.changed.emit()


class GeneralOptions(QFrame):
    """The card beside the plot: the folders, the curves and the figure."""
    changed = Signal()  # an option that changes the plots

    def __init__(self):
        super().__init__()
        self.setObjectName('card')
        self.setFixedWidth(GENERAL_OPTIONS_WIDTH)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 12, 16, 12)
        layout.setSpacing(9)
        for widget in (*self.directory_rows(), *self.curve_rows(), *self.figure_rows()):
            layout.addWidget(widget)
        for size_field, default in ((self.dpi_field, DEFAULT_DPI), (self.width_field, DEFAULT_WIDTH_CM),
                                    (self.height_field, DEFAULT_HEIGHT_CM)):
            size_field.editingFinished.connect(
                lambda size_field=size_field, default=default: self.check_size(size_field, default))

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
        self.dpi_field = field(DEFAULT_DPI)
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
        self.wavelengths.changed.connect(self.changed)
        for switch in (self.gradient, self.conductivity, self.fractions):
            switch.clicked.connect(lambda checked: self.changed.emit())
        pick_row = row("Pick Found Ones (nm)", self.wavelengths)
        pick_row.layout().addWidget(self.pick)
        return (section("CURVES"), self.uv, pick_row, self.gradient, self.conductivity, self.fractions,
                row(QPushButton("Manual Curve Edit")))

    def figure_rows(self):
        self.width_field, self.height_field = field(DEFAULT_WIDTH_CM, 52), field(DEFAULT_HEIGHT_CM, 52)
        languages = radios("English", "Português")
        self.portuguese = languages.findChildren(QRadioButton)[1]
        self.portuguese.toggled.connect(lambda checked: self.changed.emit())
        return (section("FIGURE"), row("Width (cm):", self.width_field, "Height (cm):", self.height_field),
                row("Language:", languages))

    def click_uv(self, clicked):
        """"Plot All Unique UV" and "Pick Found Ones" are never both on (see uv_options)."""
        all_on, pick_on = uv_options(clicked, self.uv.isChecked(), self.pick.isChecked())
        self.uv.setChecked(all_on)
        self.pick.setChecked(pick_on)
        self.wavelengths.setEnabled(pick_on)
        self.changed.emit()

    def keep_one_output(self, box):
        """The last output format marked cannot be unmarked, and the balloon tells why."""
        problem = output_problem(self.pdf.isChecked(), self.png.isChecked())
        if problem:
            box.setChecked(True)
            show_balloon(box, problem)

    def size_problem(self):
        return figure_size_problem(self.dpi_field.text(), self.width_field.text(), self.height_field.text())

    def check_size(self, size_field, default):
        """A field of the size lost the focus: with a problem it goes back to its default, and the balloon tells why."""
        problem = self.size_problem()
        if problem:
            size_field.setText(str(default))
            show_balloon(size_field, problem)
        self.changed.emit()

    def plot_options(self, x_unit):
        # While a size that is not accepted is being typed, the preview has the default one.
        accepted = not self.size_problem()
        return PlotOptions(
            uv=self.uv.isChecked(), wavelengths=plotted_wavelengths(self.pick.isChecked(), self.wavelengths.chosen),
            gradient=self.gradient.isChecked(), conductivity=self.conductivity.isChecked(),
            fractions=self.fractions.isChecked(),
            width_cm=float(self.width_field.text()) if accepted else DEFAULT_WIDTH_CM,
            height_cm=float(self.height_field.text()) if accepted else DEFAULT_HEIGHT_CM,
            lang='pt' if self.portuguese.isChecked() else 'en', x_unit=x_unit)

    def output(self):
        """The settings of PlotConfig that are only for the saved files."""
        return {'plot_pdf': self.pdf.isChecked(), 'plot_png': self.png.isChecked(),
                'plot_resolution': float(self.dpi_field.text()), 'join_files': self.join.isChecked(),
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

def y_axis(name):
    return column(section(f"{name} AXIS"), choice("—", width=300),
                  row(check(f"Correct All {name} Units To"), disabled(field())),
                  row("Type:", radios("Numeric", "Text Values")), limits(0, 100))


def axes_card(x_unit_box):
    pairs, any_columns = QPushButton("XY | XY Pair Curves"), QPushButton("Any Columns as X or Y")
    card = Card("Graphic Axes",
                row(pairs, any_columns, check("Use File Y Names"), check("Use File Units")),
                section("X AXIS"),
                row(limits(3, 160),
                    column(row("Plot Only With X in:", x_unit_box, check("Correct All X Units To"),
                               disabled(field("—"))),
                           row(check("Convert X Unit To"), disabled(field("min")), "Conversion Factor:",
                               disabled(field(0.5)))), spacing=50),
                row(y_axis("Y1"), y_axis("Y2"), y_axis("Y3"), spacing=50),
                row("Y2-Y3 Distance:", field(50)))
    modes = QButtonGroup(card)  # only one of the two is pressed
    for button in (pairs, any_columns):
        button.setCheckable(True)
        modes.addButton(button)
    pairs.setChecked(True)
    card.show_body(True)  # the only block that starts open
    return card


def selected_rows(prefix, selected, pick, selected_field):
    """The rows that choose which text values have names and marks: in Fractions and in Text Values."""
    return (grid(*((f"{prefix}{title}:", check("Show All", True), check("Show Selected"), disabled(QPushButton(button)))
                   for title, button in (("Names", "Name Selected Format"), ("Marks", "Mark Selected Format")))),
            row(selected, disabled(selected_field), disabled(QPushButton(pick))))


def fractions_card(selected_field):
    return Card("Fractions", *selected_rows("Fraction ", "Selected Fractions:", "Pick Fractions", selected_field))


def format_card():
    return Card(
        "Format",
        section("TITLE"),
        row("Title Font:", choice("Arial"), "Title Font Size:", field(12), check("Title Bold", True),
            check("Title Italic"), "Distance Title-Graphic:", field(10)),
        section("GRAPHIC"),
        row("Graphic Font:", choice("Arial"), "Label XY Size:", field(10), check("Graphic Bold", True)),
        row("Ticks Size:", field(8), check("Set All Line Sizes To"), disabled(field(1)), "Bar Width (% X Interval):",
            field(80), QPushButton("Manual Curve Format")),
        section("AXIS LABELS"),
        grid(("X Label:", disabled(field('', 230)), "", QPushButton("Axis Labels By File")),
             ("Y1 Label:", disabled(field('', 230)), "Y2 Label:", disabled(field('', 230)),
              "Y3 Label:", disabled(field('', 230)))),
        section("LEGEND"),
        row("Legend Font Size:", field(8), "Legend Columns:", field(4)))


def text_values_card():
    return Card(
        "Text Values",
        section("MARKS"), row("Height (Y %):", field(20), "Opacity (%):", field(50)),
        section("LABELS"),
        grid(("Name Size:", field(8), "Name Size (% X Interval):", field(100), "Name Distance (% Mark Height):",
              field(20)),
             ("Name Height Oscillate (%):", field(75), "Name Horizontal Shift (% X Interval):", field(40))),
        section("PRESENTATION"), *selected_rows("", "Selected Values:", "Pick Values", field('', 260)))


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
    return Card("Data Visualization", choice("Example file.txt", width=420), table)


class PrototypeWindow(QMainWindow):
    NO_FOLDER = "Choose the Source folder to see the plots of its files."
    NO_FILES = "No file of the Source folder could be read."

    def __init__(self):
        super().__init__()
        self.setWindowTitle("Chromatography Plot Generator")
        self.resize(1280, 800)  # the size when the window is not maximized
        self.folder = None  # the Source folder, once chosen
        self.destination = ""
        self.import_options = ImportOptions()

        # In the block Fractions, and filled by the fractions selected in the plot.
        selected_field = field('', 260)
        self.plot_card = PlotCard(selected_field)
        self.plot_card.show_run(Run(problem=self.NO_FOLDER))
        self.tabs = FileTabs()
        self.tabs.file_chosen.connect(lambda position: self.show_file())
        self.x_unit_box = disabled(choice(NO_X_UNIT, width=90))
        self.x_unit_box.currentTextChanged.connect(self.use_options)
        self.options = GeneralOptions()
        self.options.changed.connect(self.use_options)
        self.options.source_button.clicked.connect(self.choose_source)
        self.options.destination_button.clicked.connect(self.choose_destination)
        self.options.refresh_button.clicked.connect(lambda: self.read_folder(self.folder.path))
        self.options.import_button.clicked.connect(self.choose_import_options)
        self.plot_button = named(QPushButton("PLOT"), 'plot')
        self.plot_button.clicked.connect(self.plot)

        page = named(column(self.plot_area(), axes_card(self.x_unit_box), fractions_card(selected_field), format_card(),
                            text_values_card(), data_card()), 'page')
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

    def choose_source(self):
        path = QFileDialog.getExistingDirectory(self, "Source folder", self.folder.path if self.folder else "")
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
            if self.folder:
                self.read_folder(self.folder.path)

    def read_folder(self, path):
        """Read the folder and show its first file. Read again (Refresh, Import Options), it keeps the open file and the
        selected fractions."""
        same = self.folder is not None and self.folder.path == path
        open_file = self.tabs.names[self.tabs.current] if same and self.tabs.names else None
        with wait_cursor():
            self.folder = Folder(path, self.import_options, self.folder.selected() if same else None)
        folder = self.folder
        self.options.source_field.setText(path)
        self.options.refresh_button.setEnabled(True)
        self.options.wavelengths.set_wavelengths(folder.wavelengths, default_wavelengths(folder.wavelengths))
        self.x_unit_box.blockSignals(True)
        self.x_unit_box.clear()
        self.x_unit_box.addItems(folder.x_units or [NO_X_UNIT])
        self.x_unit_box.setEnabled(bool(folder.x_units))
        self.x_unit_box.blockSignals(False)
        self.tabs.set_files(folder.files, folder.files.index(open_file) if open_file in folder.files else 0)
        self.show_file()

        message = folder_message(folder.unreadable, folder.file_count)
        if folder.unreadable:
            show_report(self, "Source folder report", message)
        elif folder.file_count == 0:
            warn(self, "Source folder", message)
        else:
            inform(self, "Source folder", message)

    def plot_options(self):
        return self.options.plot_options(self.folder.x_unit(self.x_unit_box.currentText()) if self.folder else "")

    def show_file(self):
        """Show the file of the tab in front."""
        self.plot_card.options = self.plot_options()
        with wait_cursor():
            self.plot_card.show_run(self.folder.runs[self.tabs.names[self.tabs.current]] if self.tabs.names
                                    else Run(problem=self.NO_FILES))

    def use_options(self):
        self.plot_card.use_options(self.plot_options())

    def plot(self):
        """PLOT: save the plots of all the files in the Destination folder."""
        if folders_missing(self.folder is not None, bool(self.destination)):
            warn(self, "No folder", "Choose the Source and Destination folders")
            return
        problem = self.options.size_problem()
        if problem:
            warn(self, "Figure size", problem)
            return
        cfg = self.plot_options().config(**self.options.output(), import_options=self.import_options)
        table = self.folder.table_to_plot(cfg)
        if nothing_to_plot(table):
            warn(self, "Nothing to plot", "Choose a wavelength, Plot All Unique UV or another curve")
            return
        with wait_cursor():
            failures, warnings = check_and_process_files_to_plot(cfg, self.folder.path, self.destination, table,
                                                                 self.folder.data)
        text = report_text(failures, warnings)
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
