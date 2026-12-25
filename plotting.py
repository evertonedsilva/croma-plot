
import matplotlib.pyplot as plt
from matplotlib.collections import PolyCollection
import pandas as pd
import numpy as np
import re
import os
import math
from dataclasses import dataclass, field, replace
from functools import partial
from reader import AXIS_LABEL_COLUMNS, EXTENSIONS, read_export_file, column_key, NO_UNIT, CURVE, COLUMN

# Texts shown in the plot, by language.
LABEL_TRANSLATIONS = {
    'pt': {
        'elu': 'Eluição',
        'abs': 'Absorbância',
        'abs_short': 'Abs.',
        'not_found': '{}nm não encontrado',
        'cond': 'Condutividade',
        'grad': 'Gradiente',
        'frac': 'Frações',
    },
    'en': {
        'elu': 'Elution',
        'abs': 'Absorbance',
        'abs_short': 'Abs.',
        'not_found': 'No {}nm found',
        'cond': 'Conductivity',
        'grad': 'Gradient',
        'frac': 'Fractions',
    },
}

# Colors of the absorbance curves, in order; they repeat if there are more curves.
# Blue, brown and yellow are left out: fractions, conductivity and gradient use them.
# The curves of the custom y axes use them too.
ABS_COLORS = ['r', 'g', 'tab:purple', 'tab:orange', 'm', 'c', 'tab:olive']

# Possible distances between the tick marks of an axis.
AXIS_STEPS = [0.05, 0.1, 0.2, 0.5, 1, 2, 3, 5, 10, 20, 25, 40, 50, 100, 200, 250, 300, 400,
              500, 750, 1000, 1500, 2000, 2500, 3000, 5000, 10000]


def axis_step(axis_min, axis_max, divisions):
    """Distance between tick marks: the step in AXIS_STEPS nearest to range / divisions."""
    target = (axis_max - axis_min) / divisions
    return min(AXIS_STEPS, key=lambda step: abs(step - target))


def parse_selected_fractions(text):
    """Split the fractions typed by the user, e.g. "10, 11" -> ["10", "11"]."""
    return [name.strip() for name in text.split(',') if name.strip()]


def is_non_fraction(name):
    """True for a name with more than 3 characters that are not digits, e.g. "Waste", "Out 1" or "Injection"."""
    return len(re.sub(r'\d', '', name)) > 3


def fraction_bar_widths(volumes):
    """Width (ml) of each fraction bar: from its start to the start of the next fraction; 0 for the last one."""
    widths = volumes.diff().shift(-1).round(2)
    widths.iloc[-1] = 0
    return widths


def fraction_name(value):
    """Name of a fraction as text: 2.0 -> "2"; text and other numbers stay as they are (7.25 -> "7.25").

    Names that are only numbers ("1", "2"...) are read as 1.0, 2.0..., but the user types them as text.
    """
    if isinstance(value, float) and value.is_integer():
        return str(int(value))
    return str(value)


def mean_fraction_width(widths):
    """Mean width (ml) of the fraction bars, used to size the fraction labels."""
    return widths.mean()


def round_axis_min(value):
    """Round an axis minimum to an integer, never above the original value."""
    return math.floor(value)


@dataclass(frozen=True)
class Axis:
    """Limits of a plot axis and the distance between its tick marks."""
    min: float
    max: float
    step: float

    def ticks(self):
        """Tick positions: multiples of the step inside the axis (e.g. 0, 10, 20...)."""
        return np.arange(math.ceil(self.min / self.step) * self.step, self.max, self.step)


def tick_style(cfg):
    return {'size': cfg.tick_label_size, 'fontname': cfg.font, 'fontweight': cfg.font_weight}


def axis_label_style(cfg):
    return {'size': cfg.font_size, 'fontname': cfg.font, 'fontweight': cfg.font_weight}


def set_ticks(axes, x_ticks, y_ticks, cfg):
    """Tick positions of both axes, with the tick label style (what plt.xticks/plt.yticks did)."""
    axes.set_xticks(x_ticks)
    axes.set_yticks(y_ticks)
    plt.setp(axes.get_xticklabels() + axes.get_yticklabels(), **tick_style(cfg))


def set_axes(cfg, axes, y_label, x_axis, y_axis):
    """The y label, the ticks and the limits (Axis) of axes. The limits come last: the ticks could change them."""
    axes.set_ylabel(y_label, **axis_label_style(cfg))
    set_ticks(axes, x_axis.ticks(), y_axis.ticks(), cfg)
    axes.set_xlim([x_axis.min, x_axis.max])
    axes.set_ylim([y_axis.min, y_axis.max])


def wavelengths_to_plot(curves):
    """Wavelengths to plot, e.g. ['260', '280']: every wavelength of the UV curves of the file (as table_curves gives
    them: only the curves on, user_enabled, which the options of the window turn on), sorted by number."""
    return sorted({wavelength for kind, wavelength in curves if kind == "UV" and wavelength}, key=int)


def missing_wavelengths(cfg, present):
    """The wavelengths chosen in the window (digits only, "280 nm" -> "280", each one once) that are not in present,
    the wavelengths of the UV curves of the file, on or off: for the warnings. None with "Plot All Unique UV"."""
    if cfg.all_wavelengths:
        return []
    chosen = dict.fromkeys(''.join(re.findall(r'\d+', wavelength)) for wavelength in cfg.wavelengths)
    return [wavelength for wavelength in chosen if wavelength and wavelength not in present]


def y_axis_label(curves):
    """Label of a y axis from its curves, each one (name, unit): the names joined by " / ", then the units, each
    one once. A curve with no unit (NO_UNIT) has none to show: with no unit at all, the label is only the names.
    """
    units_found = [unit for _, unit in curves if unit != NO_UNIT]
    # dict.fromkeys drops the repeated units and keeps their order.
    units = '/'.join(dict.fromkeys(units_found))
    names = ' / '.join(name for name, _ in curves)
    return f"{names} ({units})" if units else names


def absorbance_axis_label(labels, wavelengths, units, requested=()):
    """y axis label: "Absorbance 280nm (mAU)" for one curve, "Abs. 280/260nm (mAU)" for more.

    units are the units of the curves (user_unit), each one shown once, as in y_axis_label. With no curve plotted,
    tells which requested wavelengths were not found: "No 280/260nm found". With a curve with no wavelength (""),
    there is no number to show: "Absorbance (mAU)".
    """
    if not wavelengths:
        return labels['not_found'].format('/'.join(requested))
    if not all(wavelengths):
        name = labels['abs']
    elif len(wavelengths) == 1:
        name = f"{labels['abs']} {wavelengths[0]}nm"
    else:
        name = f"{labels['abs_short']} {'/'.join(wavelengths)}nm"
    return name_with_units(name, units)


def name_with_units(name, units):
    """Label of a y axis with one name for all its curves: the name, then their units, each one once
    (dict.fromkeys keeps their order). A curve with no unit (NO_UNIT) has none to show."""
    units_found = list(dict.fromkeys(unit for unit in units if unit != NO_UNIT))
    return f"{name} ({'/'.join(units_found)})" if units_found else name


def in_x_range(data_raw, volume, xmin, xmax):
    """Rows of data_raw whose volume is inside [xmin, xmax]."""
    return data_raw[(data_raw[volume] >= xmin) & (data_raw[volume] <= xmax)]


def values_range(data_raw, curves, xmin, xmax):
    """Lowest and highest value of all curves inside the x range; curves are (name, x column, y column)."""
    values = pd.concat([in_x_range(data_raw, volume, xmin, xmax)[column]
                        for _, volume, column in curves])
    return values.min(), values.max()


def elution_axis_label(labels, elution_unit):
    """x axis label with the unit of the file, e.g. "Elution (min)"; "ml" is shown as "mL". With no unit (NO_UNIT),
    only the name, e.g. "Elution"."""
    if elution_unit == NO_UNIT:
        return labels['elu']
    unit = 'mL' if elution_unit == 'ml' else elution_unit
    return f"{labels['elu']} ({unit})"


def axis_order(available):
    """Order of the y axes: left (Y1), inner right (Y2), outer right (Y3).

    available are the curves that will be plotted: 'abs', 'cond', 'grad' and/or 'frac'.
    Y1 takes the absorbance, else the conductivity, else the gradient, else the fractions;
    the right axes take what is left, gradient before conductivity. The fractions get an
    axis only when they are alone: otherwise their bars are drawn on Y1.
    E.g. {'cond', 'grad'} -> ['cond', 'grad'].
    """
    first = next((curve for curve in ('abs', 'cond', 'grad', 'frac') if curve in available), None)
    if first is None:
        return []
    return [first] + [curve for curve in ('grad', 'cond') if curve in available and curve != first]


def curve_key(row):
    """What a curve (a row of the table) is in the standard plot: 'abs', 'cond', 'grad', 'frac' or, with no type,
    ("other", unit)."""
    return {"UV": 'abs', "Cond": 'cond', "Conc": 'grad', "Fraction": 'frac'}.get(row.user_kind, ("other", row.user_unit))


def curve_axes(rows):
    """column_id -> y axes, e.g. (1,) or (1, 3), of the curves of a file in the standard plot: the ones marked in the table
    (user_y1...), else the one of its kind (see axis_order); the curves with no type have the next ones, one for each unit,
    and the third one when there is none left. The one of the fractions is the first."""
    keys = {row.column_id: curve_key(row) for row in rows.itertuples()}
    others = dict.fromkeys(key for key in keys.values() if isinstance(key, tuple))
    order = [*axis_order(set(keys.values()) - {'frac'} - set(others)), *others]
    default = {key: min(number, 3) for number, key in enumerate(order, start=1)}
    return {row.column_id: tuple(number for number in (1, 2, 3) if getattr(row, f"user_y{number}"))
            or (default.get(keys[row.column_id], 1),) for row in rows.itertuples()}


def absorbance_axis(abs_min, abs_max):
    """Automatic y axis of the absorbance, and of curves_axis: 10 % of the range above the highest value (a flat
    curve takes 1 as its range), 1 % of the axis below. Negative values stay inside too."""
    ymax = abs_max + ((abs_max - abs_min) or 1) * 0.1
    ymin = abs_min - (ymax - abs_min) * 0.01
    return Axis(ymin, ymax, axis_step(ymin, ymax, 7))


def check_limits_order(name, axis_min, min_auto, axis_max, max_auto):
    """Raise ValueError when one limit of an axis (name, e.g. "X") is typed and the other one, automatic, is not on
    its right side, e.g. X min 200 typed and the automatic X max 160: the axis would be upside down, so the file is
    not plotted. Both limits typed are checked by the window; both automatic are left as they are."""
    if axis_min < axis_max or min_auto == max_auto:
        return
    if max_auto:
        raise ValueError(f"{name} min ({axis_min:g}) is not less than the automatic {name} max ({axis_max:g})")
    raise ValueError(f"the automatic {name} min ({axis_min:g}) is not less than {name} max ({axis_max:g})")


def manual_y_limits(name, axis, min_auto, typed_min, max_auto, typed_max):
    """The y axis (name, e.g. "Y1") with the limits typed by the user, where they are not automatic (True =
    automatic). Raises ValueError when a typed limit is on the wrong side of the automatic one (see
    check_limits_order)."""
    ymin = axis.min if min_auto else typed_min
    ymax = axis.max if max_auto else typed_max
    check_limits_order(name, ymin, min_auto, ymax, max_auto)
    if (ymin, ymax) == (axis.min, axis.max):
        return axis
    return Axis(ymin, ymax, axis_step(ymin, ymax, 7))


def typed_limits(cfg, number):
    """The limits of the y axis number (1, 2 or 3) in the settings: (min auto, min, max auto, max)."""
    return tuple(getattr(cfg, f"y{number}_{limit}") for limit in ("min_auto", "min", "max_auto", "max"))


def conductivity_axis(data_raw, curves, x_axis):
    """Automatic y axis of the conductivity curves, each one (x column, y column): all their values inside the x
    range, with margins.

    With no value in the whole run (empty columns), 0 to 1, like the absorbance with no values.
    """
    inside = pd.concat([in_x_range(data_raw, volume, x_axis.min, x_axis.max)[column] for volume, column in curves])
    whole = pd.concat([data_raw[column] for _, column in curves])
    cond_max = inside.max()
    cond_min = inside.min()
    # No conductivity inside the x range: use the limits of the whole run.
    if math.isnan(cond_max):
        cond_max = whole.max()
    if math.isnan(cond_min):
        cond_min = whole.min()
    if math.isnan(cond_max):
        return Axis(0, 1, axis_step(0, 1, 7))

    # A flat curve takes 1 as its range, like the absorbance.
    delta = (cond_max - cond_min) or 1
    cond_max = cond_max + delta * 0.4
    cond_min = round_axis_min(round(cond_min - delta * 0.02, 1))
    return Axis(cond_min, cond_max, axis_step(cond_min, cond_max, 7))


# The styles that a line can have: its name in the table -> what matplotlib wants, e.g. (0, (dash, space, dot, space)).
LINE_STYLES = {
    "solid": '-', "dotted": (0, (1, 1)), "dashed": '--', "dense dash-dot": (0, (3, 1, 1, 1)),
    "short-long dash": (0, (5, 2, 20, 2)), "dense dash-dot-dot": (0, (3, 1, 1, 1, 1, 1)), "short dash": (0, (2, 2)),
    "dash-dot": '-.', "dense dash": (0, (5, 1)), "loose dotted": (0, (1, 3)), "loose dash": (0, (5, 5)),
    "loose dash-dot": (0, (3, 5, 1, 5)), "loose short-long dash": (0, (2, 5, 20, 5)),
    "loose dash-dot-dot": (0, (3, 5, 1, 5, 1, 5))}
# The shapes that a point can have, as matplotlib calls them (no ',': it is always one pixel, whatever its size).
MARKERS = ('o', '.', 'v', '^', '<', '>', '1', '2', '3', '4', 's', 'p', '*', 'h', 'H', '+', 'x', 'D', 'd', '|', '_')


@dataclass(frozen=True)
class CurveStyle:
    """How a curve is drawn, from the table (user_data_type, user_draw_as...): its values are numbers ("numeric") or names
    ("categorical"), drawn as a "line", a "point" for each value or a "bar"; its color ("" = the automatic one), the size
    (points) and the style (one of LINE_STYLES) of its line, the size of its bars (% of their space), and the shape of
    its points (one of MARKERS). The sizes of the fractions can have the other unit, "pt" or "%" (bar_unit, line_unit).
    selected_names are the selected names of a categorical curve ("2,3"; "" = none), e.g. the selected fractions, and
    is_fraction tells whether it has the options of the fractions or the ones of the other curves of text."""
    data_type: str = "numeric"
    draw_as: str = "line"
    color: str = ""
    line_size: float = 1
    line_style: str = "solid"
    bar_size: float = 80
    marker: str = "o"
    bar_unit: str = "%"
    line_unit: str = "pt"
    selected_names: str = ""
    is_fraction: bool = False

    @property
    def is_numeric(self):
        return self.data_type == "numeric"


NUMERIC_LINE = CurveStyle()


def table_styles(table, file_name):
    """column_id -> CurveStyle of the columns of a file, from the table of its folder (see scan_folder)."""
    rows = table[table["file"] == file_name]
    return {row.column_id: CurveStyle(row.user_data_type, row.user_draw_as, row.user_color, row.user_line_size,
                                      row.user_line_style, row.user_bar_size, row.user_marker, row.user_bar_unit,
                                      row.user_line_unit, row.user_selected_fractions, row.user_kind == "Fraction")
            for row in rows.itertuples()}


def drawable_curves(data, curves, styles, name_of, warn):
    """The curves (tuples; column_of gives the y column of each one) that can be drawn: a numeric one whose values are
    all names has no height, and is left out with a warning. In data, the names of a numeric curve that also has
    numbers become empty values. name_of(y column) is the name of the curve, for the warning."""
    kept = []
    for curve in curves:
        column = column_of(curve)
        if styles.get(column, NUMERIC_LINE).is_numeric and not pd.api.types.is_numeric_dtype(data[column]):
            numbers = pd.to_numeric(data[column], errors='coerce')
            if numbers.isna().all() and data[column].notna().any():
                warn(f"{name_of(column)} has no numbers to plot")
                continue
            data[column] = numbers
        kept.append(curve)
    return kept


def column_of(curve):
    """The y column of a curve: (x column, y column), or (name or wavelength, x column, y column) with or without the
    unit after them."""
    return curve[1] if len(curve) == 2 else curve[2]


# Automatic y axis of the gradient: 0 to 100 %, with a small margin.
GRADIENT_AXIS = Axis(-1, 101, 10)

# y axis of a plot with only fractions: they have no y value, the axis only holds the bars.
FRACTION_AXIS = Axis(0, 1, axis_step(0, 1, 7))


@dataclass
class FileData:
    """What was read and found in one file: the table, the columns of each curve and the x axis."""
    data: pd.DataFrame
    curves: list  # absorbance curves found: (wavelength, volume column, absorbance column)
    cond: list  # conductivity curves found: (volume column, conductivity column)
    grad: list  # gradient curves found: (volume column, gradient column)
    x_axis: Axis
    names: dict = field(default_factory=dict)  # y column -> (name, unit) shown with raw_col_names (see table_names)
    extra_colors: dict = field(default_factory=dict)  # 'cond', 'grad', 'frac' -> colors of their extra curves
    styles: dict = field(default_factory=dict)  # y column -> CurveStyle (see table_styles); a line if not in it
    frac: list = field(default_factory=list)  # fraction curves found: (volume column, fraction column)
    # The curves with no type ("—"), an axis for each unit: ("other", unit) -> [(volume column, value column)].
    others: dict = field(default_factory=dict)


def extra_colors(start, counts):
    """The colors of the extra curves of each kind ('cond', 'grad', 'frac' -> list), all but the first one, which
    keeps the color of its kind. They come from ABS_COLORS, going on after the start colors that the absorbance
    curves took, in the order of counts (kind -> how many curves are plotted); they repeat if there are more."""
    colors = {}
    for kind, count in counts.items():
        extra = max(count - 1, 0)
        colors[kind] = [ABS_COLORS[(start + i) % len(ABS_COLORS)] for i in range(extra)]
        start += extra
    return colors


def automatic_axis(file, curve):
    """Automatic y axis of the absorbance ('abs'), the conductivity ('cond'), the gradient ('grad')
    or the fractions ('frac').

    Only the numeric curves have values for it: with none, FRACTION_AXIS, which only holds the names.
    None when the absorbance has no value inside the x range.
    """
    found = {'abs': file.curves, 'cond': file.cond, 'grad': file.grad, 'frac': file.frac, **file.others}[curve]
    numeric = [one for one in found if file.styles.get(column_of(one), NUMERIC_LINE).is_numeric]
    if found and not numeric:
        return FRACTION_AXIS
    if curve in file.others:
        axis = curves_axis(file.data, [("", *one) for one in numeric], file.x_axis)
        return FRACTION_AXIS if math.isnan(axis.max) else axis  # no value in the x range
    if curve == 'abs':
        abs_min, abs_max = values_range(file.data, numeric, file.x_axis.min, file.x_axis.max)
        if math.isnan(abs_max):
            return None
        return absorbance_axis(abs_min, abs_max)
    if curve == 'cond':
        return conductivity_axis(file.data, numeric, file.x_axis)
    if curve == 'frac':
        return curves_axis(file.data, [("", *one) for one in numeric], file.x_axis) if numeric else FRACTION_AXIS
    return GRADIENT_AXIS


def categorical_config(cfg, style):
    """The settings to draw a categorical curve: the size of its bars and its selected names are the ones of its
    CurveStyle, and one that is not a fraction has the text_options in place of the options of the fractions."""
    options = {} if style.is_fraction else cfg.text_options
    return replace(cfg, cat_bar_width=style.bar_size / 100, selected_fractions=style.selected_names, **options)


def plot_curve(cfg, data_raw, volume, column, style, x_axis, y_axis, axes, color, label):
    """Draw one curve (x column volume, y column column) on axes as its CurveStyle says; color is the automatic one, for
    a style with no color. Returns what goes in the legend with label, or None. A categorical curve is drawn as the
    fractions are (see plot_fractions)."""
    if not style.is_numeric:
        # No name is hidden: that is only for the fractions of the standard plot.
        return plot_fractions(categorical_config(cfg, style), data_raw, volume, column, label, x_axis, y_axis, axes,
                              hide_non_fractions=False, color=color, style=style)
    color = style.color or color
    data = in_x_range(data_raw, volume, x_axis.min, x_axis.max)
    if style.draw_as == "bar":
        return plot_value_bars(data[volume], data[column], axes, color, label, style.bar_size)
    return plot_line_or_points(data[volume], data[column], style, axes, color, label)


def plot_line_or_points(x_values, y_values, style, axes, color, label, alpha=None):
    """Draw the values on axes in color, as a line with the size and the style of the CurveStyle, or as a point each, with
    its shape and its size. Returns the line."""
    if style.draw_as == "point":
        look = {"linestyle": 'None', "marker": style.marker, "markersize": style.line_size}
    else:
        look = {"linestyle": LINE_STYLES[style.line_style]}
    line, = axes.plot(x_values, y_values, color=color, linewidth=style.line_size, label=label, alpha=alpha, **look)
    return line


# With more values than this, the bars of a numeric curve touch each other: the space between bars thinner than a pixel
# would show as white stripes that are not in the data.
MAX_SPACED_BARS = 200


def plot_value_bars(x_values, y_values, axes, color, label, bar_size=80):
    """Draw a bar for each value on axes, from 0 to the value, as wide as bar_size % of the usual distance between two
    values; with more than MAX_SPACED_BARS values, each bar goes up to the middle of the way to the next ones. Returns the bars.
    They are one collection: a curve can have thousands of values, too many for axes.bar."""
    filled = x_values.notna() & y_values.notna()
    x, y = x_values[filled].to_numpy(dtype=float), y_values[filled].to_numpy(dtype=float)
    in_order = np.argsort(x, kind='stable')
    x, y = x[in_order], y[in_order]
    if len(x) > MAX_SPACED_BARS:
        middles = (x[1:] + x[:-1]) / 2
        left, right = np.append(x[0], middles), np.append(middles, x[-1])
    else:
        steps = np.diff(np.unique(x))
        half = bar_size / 200 * (np.median(steps) if len(steps) else 1)
        left, right = x - half, x + half
    corners = [(left, 0 * y), (left, y), (right, y), (right, 0 * y)]
    bars = PolyCollection(np.stack([np.column_stack(corner) for corner in corners], axis=1), facecolors=color,
                          label=label)
    axes.add_collection(bars, autolim=False)
    return bars


def plot_absorbance(cfg, data_raw, curves, labels, x_axis, y_axis, axes, requested=(), names=None, styles=None):
    """Draw each absorbance curve on axes, as its CurveStyle in styles says (y column -> CurveStyle; a line if not in
    it). Returns what was drawn of each curve, for the legend (None: no marks).

    curves is a list of (wavelength, volume column, absorbance column), the wavelength "" for a UV curve with no
    wavelength; requested are the chosen wavelengths, shown in the y label when none of them was found. names are
    absorbance column -> (name, unit), see table_names: the y label always has the units of names; with
    cfg.raw_col_names ("Use File Y Names") the legend and the y label have their names too.
    """
    names_and_units = [names[absorbance] for _, _, absorbance in curves]
    if cfg.raw_col_names:
        legends = [name for name, _ in names_and_units]
        y_label = y_axis_label(names_and_units)
    else:
        # One curve keeps "Elution"; more curves show their wavelength, or their name when they have none.
        legends = [labels['elu']] if len(curves) == 1 else [
            f"{wavelength} nm" if wavelength else names[absorbance][0] for wavelength, _, absorbance in curves]
        y_label = absorbance_axis_label(labels, [wavelength for wavelength, _, _ in curves],
                                        [unit for _, unit in names_and_units], requested)
    lines = []
    for i, (_, volume, absorbance) in enumerate(curves):
        lines.append(plot_curve(cfg, data_raw, volume, absorbance, (styles or {}).get(absorbance, NUMERIC_LINE), x_axis,
                                y_axis, axes, ABS_COLORS[i % len(ABS_COLORS)], legends[i]))
    set_axes(cfg, axes, y_label, x_axis, y_axis)
    return lines


def plot_fractions(cfg, data_raw, volume, names, legend_label, x_axis, y_axis, axes, hide_non_fractions=True, warn=None,
                   color='b', style=CurveStyle("categorical", "bar")):
    """Draw the fraction bars and names on axes, in color, with legend_label in the legend. Returns the bars for
    the legend, or None. Also draws any categorical curve (names in place of fractions). The height of a name is the
    one of its bar: with the draw_as of style "point" or "line" it is a point there, or the points are joined by a line.
    A color in style takes the place of color.

    The selected fractions (selected_fractions) have their own format (the selected_... settings): their marks with
    frac_marks_selected, drawn over the ones of all the fractions (frac_marks_all), and their names with
    frac_names_selected, in place of the ones that all the fractions have (fraction_names_auto).

    With hide_non_fractions, the names that are not of fractions (see is_non_fraction, e.g. Waste) get no bar and no name,
    unless they are selected fractions: "Show All" still leaves them out. warn, if given, is called with the message
    "Fractions not found: ..." when a selected fraction is not in the file.
    """
    color = style.color or color
    # data_raw is needed because fraction volumes are not on the same rows as the absorbance.
    fraction_data = data_raw[data_raw[volume].notna()][[volume, names]].copy()
    if fraction_data.empty:
        return None
    fraction_data[names] = fraction_data[names].map(fraction_name)

    # The selected fractions (e.g. the ones that went to a gel); none while "Show Selected" is off in the names and the marks.
    use_selected = cfg.frac_names_selected or cfg.frac_marks_selected
    selected_names = parse_selected_fractions(cfg.selected_fractions) if use_selected else []
    fraction_data['bar_width'] = fraction_bar_widths(fraction_data[volume])
    # False for a selected Waste or Out 1: it is not in "Show All", nor in the means (it can be much wider than a fraction).
    fraction_data['in_all'] = [not (hide_non_fractions and is_non_fraction(name)) for name in fraction_data[names]]
    fraction_data = fraction_data[fraction_data['in_all'] | fraction_data[names].isin(selected_names)]
    if warn:
        names_in_file = set(fraction_data[names].astype(str))
        not_found = [name for name in selected_names if name not in names_in_file]
        if not_found:
            warn(f"Fractions not found: {', '.join(not_found)}")
    delta_x = x_axis.max - x_axis.min
    delta_y = y_axis.max - y_axis.min

    def draw_heights(rows, look, bar_height, widths, opacity):
        if look.draw_as != "bar":
            x_values = rows[volume] + widths / 2
            if look.draw_as == "line" and len(rows) == 1:
                # A line needs two points: the one of a fraction alone is as wide as its bar would be (the last fraction
                # of the file has no width: the mean interval).
                start = rows[volume].iloc[0]
                x_values = [start, start + (widths.iloc[0] or mean_interval())]
            heights = [y_axis.min + delta_y * bar_height] * len(x_values)
            return plot_line_or_points(x_values, heights, look, axes, color, legend_label, alpha=opacity)
        return axes.bar(rows[volume], delta_y * bar_height, color=color, label=legend_label, width=widths,
                        bottom=y_axis.min, align='edge', alpha=opacity)

    in_range = fraction_data[(fraction_data[volume] >= x_axis.min) & (fraction_data[volume] <= x_axis.max)]
    is_selected = in_range[names].isin(selected_names)
    # Points in one x unit, with the width of the axes now (tight_layout changes it a little later).
    points_per_x = axes.get_window_extent().width * 72 / axes.figure.dpi / delta_x

    def mean_interval():
        """The mean x interval of the fractions; 0 with none."""
        # The last fraction of the file has width 0 (no next one): it does not count in the mean.
        intervals = in_range.loc[in_range['in_all'] & (in_range['bar_width'] > 0), 'bar_width']
        return 0 if intervals.empty else mean_fraction_width(intervals)

    def interval_size(part):
        """The size (points) of a line or of the points that is a part of the mean x interval of the fractions."""
        return part * mean_interval() * points_per_x

    def mark_widths(rows, width, in_points):
        """The width of the bars; the lines and the dots go in the middle of it. In points, it is the same for all the
        fractions, but the last one of the file still has none."""
        return (rows['bar_width'] > 0) * width / points_per_x if in_points else rows['bar_width'] * width

    legend_bars = None
    if cfg.frac_marks_all:
        in_all = fraction_data[fraction_data['in_all']]
        in_points = style.bar_unit == "pt"
        look = style
        if style.line_unit == "%":
            look = replace(style, line_size=interval_size(style.line_size / 100))
        widths = mark_widths(in_all, style.bar_size if in_points else cfg.cat_bar_width, in_points)
        legend_bars = draw_heights(in_all, look, cfg.cat_bar_height, widths, cfg.cat_bar_opacity)

    if cfg.frac_marks_selected and is_selected.any():
        is_point = cfg.selected_draw_as == "point"
        size = cfg.selected_dot_size if is_point else cfg.selected_line_size
        if cfg.selected_dot_percent if is_point else cfg.selected_line_percent:
            size = interval_size(size)
        selected = in_range[is_selected]
        selected_marks = draw_heights(
            selected, replace(style, draw_as=cfg.selected_draw_as, line_size=size), cfg.selected_bar_height,
            mark_widths(selected, cfg.selected_bar_width, not cfg.selected_bar_percent), cfg.selected_bar_opacity)
        # With the marks of all the fractions, the legend has theirs.
        if legend_bars is None:
            legend_bars = selected_marks

    named = in_range[(in_range['in_all'] & cfg.fraction_names_auto) | (is_selected & cfg.frac_names_selected)]
    if not named.empty:
        measured = named[named['in_all']] if named['in_all'].any() else named
        bar_width_mean = mean_fraction_width(measured['bar_width'])
        # Labels alternate between two heights so neighbours don't overlap.
        for i, (index, row) in enumerate(named.iterrows()):
            if is_selected[index] and cfg.frac_names_selected:
                largest, ratio = cfg.selected_label_size, cfg.selected_label_size_ratio
                distance, center = cfg.selected_label_distance, cfg.selected_label_center
            else:
                largest, ratio = cfg.cat_label_size, cfg.cat_label_size_ratio
                distance, center = cfg.cat_label_distance, cfg.cat_label_center
            on_selected_mark = is_selected[index] and cfg.frac_marks_selected
            height = cfg.selected_bar_height if on_selected_mark else cfg.cat_bar_height
            # The label size follows the bar width.
            fontsize = min(ratio * bar_width_mean * 500 / delta_x, largest)
            updown = fontsize * cfg.cat_label_height_offset * delta_y * 0.005
            # The bars start at the bottom of the axis, which is not always zero. The distance between their top and the
            # names is a percentage of their height.
            axes.text(row[volume] + center * bar_width_mean,
                      y_axis.min + delta_y * height * (1 + distance) + (i % 2) * updown, row[names],
                      ha='center',
                      fontsize=fontsize,
                      fontname=cfg.font,
                      weight=cfg.font_weight,
                      color=color)
    return legend_bars


def gradient_leaves_zero(data_raw, gradient):
    """True if the gradient (% B) goes above 0 % in the run; a flat gradient is not plotted.

    Checked on the whole run, not only inside the x range.
    """
    return data_raw[gradient].max() > 0


def plot_kind_curves(cfg, data_raw, curves, name, colors, x_axis, y_axis, axes, names, styles=None):
    """Draw the curves of one kind (the conductivity or the gradient) on axes, each one (x column, y column) with its
    color in colors and as its CurveStyle in styles says (y column -> CurveStyle; a line if not in it). Returns what
    was drawn of each curve, for the legend (None: no marks).

    names are y column -> (name, unit), see table_names: the y label always has their units. With
    cfg.raw_col_names ("Use File Y Names") the legend and the y label have their names. Without it, the y label
    has name (e.g. "Conductivity"), and so has the legend of one curve; with more curves, each one has its name in
    names in the legend, so they can be told apart.
    """
    names_and_units = [names[column] for _, column in curves]
    if cfg.raw_col_names:
        legends = [curve_name for curve_name, _ in names_and_units]
        y_label = y_axis_label(names_and_units)
    else:
        legends = [name] if len(curves) == 1 else [curve_name for curve_name, _ in names_and_units]
        y_label = name_with_units(name, [unit for _, unit in names_and_units])
    lines = []
    for (volume, column), color, legend in zip(curves, colors, legends):
        lines.append(plot_curve(cfg, data_raw, volume, column, (styles or {}).get(column, NUMERIC_LINE), x_axis, y_axis,
                                axes, color, legend))
    set_axes(cfg, axes, y_label, x_axis, y_axis)
    return lines


def plot_gradient(cfg, data_raw, curves, labels, x_axis, y_axis, axes, names, extra_colors=(), styles=None):
    """Draw the gradient curves (% B) on axes: the first one yellow, the others in extra_colors (see
    plot_kind_curves). Returns the lines, for the legend."""
    return plot_kind_curves(cfg, data_raw, curves, labels['grad'], ['y', *extra_colors], x_axis, y_axis, axes, names,
                            styles)


def plot_conductivity(cfg, data_raw, curves, labels, x_axis, y_axis, axes, names, extra_colors=(), styles=None):
    """Draw the conductivity curves on axes: the first one brown, the others in extra_colors (see
    plot_kind_curves). Returns the lines, for the legend."""
    return plot_kind_curves(cfg, data_raw, curves, labels['cond'], ['tab:brown', *extra_colors], x_axis, y_axis,
                            axes, names, styles)


def curves_axis(data_raw, curves, x_axis):
    """Automatic y axis of the curves chosen for one axis, each one (name, x column, y column).

    It covers all their values inside the x range, with 10 % of the range above (room for the legend)
    and 1 % of the axis below; a flat curve takes 1 as its range.
    """
    return absorbance_axis(*values_range(data_raw, curves, x_axis.min, x_axis.max))


def plot_curves(cfg, data_raw, curves, colors, axis_label, x_axis, y_axis, axes, styles=None):
    """Draw the curves chosen for one y axis on axes, each one (name, x column, y column) with its color
    in colors and as its CurveStyle in styles says (y column -> CurveStyle; a line if not in it), and set the label,
    limits and ticks of the axis. Returns what was drawn of each curve, for the legend (None: no marks)."""
    lines = []
    for (name, volume, column), color in zip(curves, colors):
        lines.append(plot_curve(cfg, data_raw, volume, column, (styles or {}).get(column, NUMERIC_LINE), x_axis, y_axis,
                                axes, color, name))
    set_axes(cfg, axes, axis_label, x_axis, y_axis)
    return lines


def set_fractions_axis(cfg, labels, x_axis, y_axis, axes):
    """Label, limits and ticks of a plot with only fractions; the bars come from plot_fractions."""
    set_axes(cfg, axes, y_axis_label([(labels['frac'], 'num')]), x_axis, y_axis)


def draw(cfg, file, labels, curve, axes, y_axis):
    """Draw one kind of curve ('abs', 'cond', 'grad' or 'frac') on axes. Returns its lines, for the legend."""
    if curve == 'abs':
        return plot_absorbance(cfg, file.data, file.curves, labels, file.x_axis, y_axis, axes, names=file.names,
                               styles=file.styles)
    if curve == 'cond':
        return plot_conductivity(cfg, file.data, file.cond, labels, file.x_axis, y_axis, axes, file.names,
                                 file.extra_colors.get('cond', []), file.styles)
    if curve == 'frac':
        # No line: only the axis is set.
        set_fractions_axis(cfg, labels, file.x_axis, y_axis, axes)
        return []
    if curve in file.others:
        found = file.others[curve]
        return plot_curves(cfg, file.data, [(file.names[column][0], volume, column) for volume, column in found],
                           [file.styles[column].color for _, column in found],
                           y_axis_label([file.names[column] for _, column in found]), file.x_axis, y_axis, axes,
                           file.styles)
    return plot_gradient(cfg, file.data, file.grad, labels, file.x_axis, y_axis, axes, file.names,
                         file.extra_colors.get('grad', []), file.styles)


def add_warning(file_warnings, file_name, message):
    """Add the message to the warnings of the file; it is also printed, for who runs it from the terminal."""
    print(f"{file_name}: {message}")
    file_warnings.append(message)


def no_curve_message(file_warnings):
    """Error of a file with no curve to plot: "nothing to plot", and the warnings of the file as the reason."""
    if not file_warnings:
        return "nothing to plot"
    return "nothing to plot: " + "; ".join(file_warnings)


def axis_columns(table, table_file, number):
    """column_id of the rows of the file table_file in the custom y axis number (1, 2 or 3): user_y1, user_y2 or
    user_y3 True, and on (user_enabled). Each one once, in the order of the table."""
    rows = table[(table["file"] == table_file) & table[f"user_y{number}"].astype(bool)
                 & table["user_enabled"].astype(bool)]
    return list(dict.fromkeys(rows["column_id"]))


def column_labels(table, table_file, suffix):
    """column_id -> name of the column, "<full name> (<unit>)" as the files have them, of the rows of the file
    table_file of the table, by the rule of the curves (suffix CURVE) or of the columns (COLUMN) (see column_key),
    for the warnings."""
    rows = table[table["file"] == table_file]
    full_names = column_key(rows, suffix)
    return {column_id: f"{full_name} ({unit})" for column_id, full_name, unit in zip(rows["column_id"], full_names,
                                                                                      rows["unit"])}


def find_free_x_pairs(x_columns, columns, y_columns, warn, labels):
    """Columns found in the file for each pair of the free x axis (X1/Y1, X2/Y2, X3/Y3).

    x_columns: the columns of X1, X2 and X3 ("" if not chosen); columns: the columns of the file, read with
    column_ids; y_columns: the columns of Y1, Y2 and Y3 (see axis_columns); labels: column -> its name, for the
    warnings (a column not in it is named as it is). Returns, per pair, (x column, y columns found), or None if it is
    not plotted. Not plotted: a y axis with no column (no warning), or an x column not chosen or not in the file
    (warning). A y column not in the file is left out with a warning; with none left, the pair is not plotted.
    """
    columns = set(columns)
    pairs = []
    for number, (x_column, y_columns) in enumerate(zip(x_columns, y_columns), start=1):
        if not y_columns:
            pairs.append(None)
            continue
        if not x_column:
            warn(f"no column for X{number}")
            pairs.append(None)
            continue
        if x_column not in columns:
            warn(f"{labels.get(x_column, x_column)} missing")
            pairs.append(None)
            continue
        found = []
        for y_column in y_columns:
            if y_column in columns:
                found.append(y_column)
            else:
                warn(f"{labels.get(y_column, y_column)} missing")
        pairs.append((x_column, found) if found else None)
    return pairs


def free_x_axis_label(names_and_units):
    """Label of the free x axis: the names of the x columns, then their units, each one once.

    [("Time", "min"), ("Volume", "ml")] -> "Time / Volume (min/ml)". A column with no unit (NO_UNIT) has none to show.
    """
    names = ' / '.join(dict.fromkeys(name for name, _ in names_and_units))
    units = '/'.join(dict.fromkeys(unit for _, unit in names_and_units if unit != NO_UNIT))
    return names + (f" ({units})" if units else "")


def free_name_and_unit(cfg, columns_table, table_file, column):
    """(name, unit) of a column of the free x axis, from its row in columns_table (the file table_file and the
    column_id column).

    The name is the user_full_name_column of the row (e.g. the header of a column whose unit was changed, see
    fill_column_full_names) and the unit its user_unit. A column with no unit (NO_UNIT) takes the unit chosen in the
    config for the x axis, if there is one. Raises ValueError if the table has no row with that file and column_id.
    """
    rows = columns_table[(columns_table["file"] == table_file) & (columns_table["column_id"] == column)]
    if rows.empty:
        raise ValueError(f"{column} of {table_file} is not in the table of the folder")
    row = rows.iloc[0]
    unit = row["user_unit"]
    return row[f"user_full_name{COLUMN}"], (cfg.x_unit if unit == NO_UNIT and cfg.x_unit else unit)


def file_x_column(columns_table, table_file, number):
    """The column (column_id) of the x axis number (1, 2 or 3) of the free x axis in the file table_file, from
    columns_table (user_x1...: at most one column of each file); "" if the file has none or if it is off
    (user_enabled): its pair is then not plotted (see find_free_x_pairs)."""
    rows = columns_table[(columns_table["file"] == table_file) & columns_table[f"user_x{number}"].astype(bool)
                         & columns_table["user_enabled"].astype(bool)]
    return rows["column_id"].iloc[0] if not rows.empty else ""


def edited_labels(table, table_file):
    """The labels that the user gave to the axes of a file: [X, Y1, Y2, Y3], "" for the one of the plot."""
    return table.loc[table["file"] == table_file, AXIS_LABEL_COLUMNS].iloc[0].tolist()


def plotted_rows(cfg, table, table_file):
    """The rows of the curves of a file that are on and whose x axis is in the unit of the plot (see chroma_plotting), and
    this unit."""
    rows = table[(table["file"] == table_file) & table["user_enabled"].astype(bool)]
    units = rows["user_x_unit"].replace(NO_UNIT, cfg.x_unit or NO_UNIT)
    plot_unit = cfg.x_unit or NO_UNIT
    if cfg.x_unit and cfg.convert_x_unit:
        plot_unit = cfg.convert_to_unit
        units = units.replace(cfg.x_unit, plot_unit)
    return rows[units == plot_unit], plot_unit


def standard_axes(rows):
    """The curves of each y axis of the standard plot of a file (see curve_axes): number -> {'abs', 'cond'... -> its rows}.
    The fractions are only there when they are alone: otherwise their bars are drawn on the axis of other curves."""
    keys, numbers = [curve_key(row) for row in rows.itertuples()], curve_axes(rows)
    axes = {1: {}, 2: {}, 3: {}}
    for key in [key for key in dict.fromkeys(('abs', 'cond', 'grad', *keys)) if key in keys]:
        found = rows[[one == key for one in keys]]
        if key == 'frac':
            if set(keys) == {'frac'}:
                axes[1][key] = found
            continue
        for number in axes:
            curves = found[[number in numbers[column] for column in found["column_id"]]]
            if not curves.empty:
                axes[number][key] = curves
    return axes


def default_labels(cfg, table, table_file):
    """The labels that the plot gives to the axes of a file, [X, Y1, Y2, Y3], "" for an axis with no curve. They come only
    from the table: a curve that the data leaves out (e.g. a gradient that never leaves 0 %) still has its label."""
    if cfg.custom_y_axes and cfg.free_x:
        pairs = [(file_x_column(table, table_file, number), axis_columns(table, table_file, number))
                 for number in (1, 2, 3)]
        x_label = free_x_axis_label([free_name_and_unit(cfg, table, table_file, x) for x, columns in pairs
                                     if x and columns])
        return [x_label, *(y_axis_label([free_name_and_unit(cfg, table, table_file, column) for column in columns])
                           if x else "" for x, columns in pairs)]
    labels = LABEL_TRANSLATIONS.get(cfg.lang, LABEL_TRANSLATIONS['en'])
    rows, plot_unit = plotted_rows(cfg, table, table_file)

    def curves_label(rows):
        return y_axis_label(list(zip(rows[f"user_full_name{CURVE}"], rows["user_unit"])))

    def standard_label(curve, rows):
        if curve == 'frac':
            return y_axis_label([(labels['frac'], 'num')])
        if curve == 'abs':
            rows = rows.sort_values("user_wavelength", key=partial(pd.to_numeric, errors='coerce'))
        if cfg.raw_col_names or isinstance(curve, tuple):  # ("other", unit)
            return curves_label(rows)
        if curve == 'abs':
            return absorbance_axis_label(labels, list(rows["user_wavelength"]), rows["user_unit"])
        return name_with_units(labels[curve], rows["user_unit"])

    if cfg.custom_y_axes:
        y_labels = [curves_label(rows[rows[f"user_y{number}"].astype(bool)]) for number in (1, 2, 3)]
    else:
        y_labels = [" / ".join(standard_label(curve, found) for curve, found in curves.items())
                    for curves in standard_axes(rows).values()]
    return [elution_axis_label(labels, plot_unit) if any(y_labels) else "", *y_labels]


def draw_free_x_axes(cfg, data_raw, warn, file_name, columns_table, table_file):
    """Make the figure of the free x axis: the y columns of each pair against its x column (see
    find_free_x_pairs), all the x columns on one x axis, and the y axes as in draw_y_axes.

    The columns of each y axis come from columns_table (see axis_columns; table_file: the name of the file in it),
    and so does the column of each x axis in this file (see file_x_column), and data_raw was read with column_ids.
    Returns the lines, for the legend. Raises ValueError when none of the chosen columns is in the file.
    """
    x_columns = [file_x_column(columns_table, table_file, number) for number in (1, 2, 3)]
    y_columns = [axis_columns(columns_table, table_file, number) for number in (1, 2, 3)]
    axes_curves = []
    pairs = find_free_x_pairs(x_columns, data_raw.columns, y_columns, warn,
                              column_labels(columns_table, table_file, COLUMN))
    for pair in pairs:
        found = []
        if pair is not None:
            x_column, y_columns = pair
            for y_column in y_columns:
                name, unit = free_name_and_unit(cfg, columns_table, table_file, y_column)
                found.append((name, x_column, y_column, unit))
        axes_curves.append(found)
    if not any(axes_curves):
        raise ValueError(f"none of the chosen columns in {file_name}")
    x_columns = [volume for found in axes_curves for _, volume, _, _ in found]
    x_label = free_x_axis_label([free_name_and_unit(cfg, columns_table, table_file, column)
                                 for column in x_columns])
    return draw_y_axes(cfg, data_raw, axes_curves, x_label, table_styles(columns_table, table_file), warn,
                       edited_labels(columns_table, table_file))


def draw_custom_y_axes(cfg, data_raw, elution_unit, labels, warn, file_name, curves_table, table_file):
    """Make the figure with the curves chosen for Y1 (left), Y2 (right) and Y3 (further right).

    The curves of each axis are the ones of the file in it in curves_table (see axis_columns), and data_raw was read
    with column_ids; table_file is the name of the file in the table (with its extension). The unit of the x axis of
    each curve is its user_x_unit; one with no unit (NO_UNIT) takes x_unit, as the reading gives it to the x columns
    with no unit. With the conversion, a curve in x_unit is converted to convert_to_unit (its x column divided by the
    factor, a flow, e.g. 0.5 ml/min). A curve not in the data of the file, or whose x axis is not in elution_unit, is
    left out with a warning. The name and the unit of each curve come from the table: its user_full_name_curve (e.g.
    the full name of a curve whose x axis is corrected by Correct All X, see fill_full_names) and its user_unit.
    The axes are drawn by draw_y_axes. Returns the lines, for the legend. Raises ValueError when none
    of the chosen curves is in the file.
    """
    columns = list(data_raw.columns)
    rows = curves_table[curves_table["file"] == table_file]
    column_names = column_labels(curves_table, table_file, CURVE)
    converting = bool(cfg.x_unit and cfg.convert_x_unit)
    data = data_raw.copy()
    # For each axis, the chosen curves found in the file: (name, x column, y column, unit) each.
    axes_curves = []
    for number in (1, 2, 3):
        found = []
        for column in axis_columns(curves_table, table_file, number):
            # A curve is a value column (2nd, 4th...): its x column is the one right before it.
            if column not in columns or columns.index(column) % 2 == 0:
                warn(f"{column_names[column]} missing")
                continue
            row = rows[rows["column_id"] == column].iloc[0]
            volume = columns[columns.index(column) - 1]
            unit = (cfg.x_unit or NO_UNIT) if row["user_x_unit"] == NO_UNIT else row["user_x_unit"]
            if converting and unit == cfg.x_unit:
                # From data_raw: a curve chosen in two axes is divided once.
                data[volume] = data_raw[volume] / cfg.conversion_factor
                unit = cfg.convert_to_unit
            if unit != elution_unit:
                warn(f"{column_names[column]} is in {unit}, not {elution_unit}")
                continue
            found.append((row[f"user_full_name{CURVE}"], volume, column, row["user_unit"]))
        axes_curves.append(found)
    if not any(axes_curves):
        raise ValueError(f"none of the chosen curves in {file_name}")
    return draw_y_axes(cfg, data, axes_curves, elution_axis_label(labels, elution_unit),
                       table_styles(curves_table, table_file), warn, edited_labels(curves_table, table_file))


def draw_y_axes(cfg, data_raw, axes_curves, x_label, styles, warn, edited):
    """Make the figure with the curves of Y1 (left), Y2 (right) and Y3 (further right).

    axes_curves has, for each y axis, its curves as (name, x column, y column, unit); at least one curve.
    x_label is the label of the x axis; the ones that the user gave (edited, see edited_labels) take the place of the
    automatic ones. Each axis has its own typed limits. styles are y column -> CurveStyle (see table_styles). Returns
    what was drawn, for the legend. Raises ValueError when no curve can be drawn (see drawable_curves).
    """
    data_raw = data_raw.copy()
    names = {column: name for found in axes_curves for name, _, column, _ in found}
    axes_curves = [drawable_curves(data_raw, found, styles, names.get, warn) for found in axes_curves]
    if not any(axes_curves):
        raise ValueError("none of the chosen curves has values to plot")
    all_curves = [curve for found in axes_curves for curve in found]

    # x axis: the whole run of the chosen curves, unless the user set the limits.
    volumes = [volume for _, volume, _, _ in all_curves]
    xmax = data_raw[volumes].max().max() if cfg.x_max_auto else cfg.xmax
    xmin = data_raw[volumes].min().min() if cfg.x_min_auto else cfg.xmin
    check_limits_order("X", xmin, cfg.x_min_auto, xmax, cfg.x_max_auto)
    x_axis = Axis(xmin, xmax, axis_step(xmin, xmax, 12))

    plt.figure(figsize=(cfg.fig_width_cm * 0.3937, cfg.fig_height_cm * 0.3937))
    main_axes = plt.gca()
    main_axes.set_xlabel(edited[0] or x_label, **axis_label_style(cfg))
    # Y1 is the main axes, so it always exists: with no curve, its numbers and label are hidden, and its line
    # stays, so the box of the graphic stays closed. Y2 and Y3 stay where they are (the user may want the
    # curves on the right on purpose).
    if not axes_curves[0]:
        main_axes.yaxis.set_visible(False)

    legend_items = []
    for position, found in enumerate(axes_curves, start=1):
        if not found:
            continue
        axes = main_axes if position == 1 else main_axes.twinx()
        # Y3 goes further right, so it doesn't overlap Y2.
        if position == 3:
            axes.spines['right'].set_position(('outward', cfg.second_y_axis_distance))
        axis_label = edited[position] or y_axis_label([(name, unit) for name, _, _, unit in found])
        curves = [(name, volume, column) for name, volume, column, _ in found]
        # The names of the categorical curves have no y value: the axis is the one of the numeric curves, or, with none,
        # from 0 to 1.
        numeric = [curve for curve in curves if styles[column_of(curve)].is_numeric]
        y_axis = FRACTION_AXIS
        if numeric:
            y_axis = manual_y_limits(f"Y{position}", curves_axis(data_raw, numeric, x_axis),
                                     *typed_limits(cfg, position))
        # The colors go on through the axes, so no two numeric curves have the same color; the names are blue, as the
        # fractions.
        colors = [ABS_COLORS[(len(legend_items) + i) % len(ABS_COLORS)] if curve in numeric else 'b'
                  for i, curve in enumerate(curves)]
        legend_items += plot_curves(cfg, data_raw, curves, colors, axis_label, x_axis, y_axis, axes, styles)
    # The numbers of the x axis shown in the figure are the ones of the main axes: they take the style always,
    # whatever the y axes with curves.
    plt.setp(main_axes.get_xticklabels(), **tick_style(cfg))
    return [item for item in legend_items if item is not None]


def save_plot(cfg, legend_items, file_name, destination_dir, output_name):
    """Put the legend and the title (file_name) on the current figure, save it (PDF and/or PNG) as output_name and
    close it."""
    plt.legend(handles=legend_items,
               prop={"size": cfg.legend_font_size, 'family': cfg.font, 'weight': cfg.font_weight},
               frameon=False, ncol=cfg.legend_columns, loc='upper left')

    title_font = {'family': cfg.title_font, 'size': cfg.title_size,
                    'weight': cfg.title_weight, 'fontstyle': cfg.title_style}
    plt.title(file_name, fontdict=title_font, pad=cfg.title_distance, loc='center')
    plt.tight_layout()

    if cfg.plot_pdf:
        file_path = os.path.join(destination_dir, f'{output_name}.pdf')
        plt.savefig(file_path, format='pdf', bbox_inches='tight', dpi=cfg.plot_resolution)

    if cfg.plot_png:
        file_path = os.path.join(destination_dir, f'{output_name}.png')
        plt.savefig(file_path, format='png', bbox_inches='tight', dpi=cfg.plot_resolution)

    plt.close()


def file_curves(table, file_name, columns, source_unit):
    """(row of the table, (x column, y column, unit of the x axis)) of each curve of a file, from the table of the
    curves of its folder (see scan_folder), in the order of the table.

    file_name is the name of the file with its extension, and columns are the names of its columns, read with
    column_ids: a curve is found by its column_id, and its x column is the one right before it. A curve not in the
    columns, or off (user_enabled), is left out. The unit is the user_x_unit; a curve whose x axis has no unit
    (NO_UNIT) takes source_unit, the unit chosen in the window, as the reading gives it to the x columns with no unit.
    """
    columns = list(columns)
    for row in table[table["file"] == file_name].itertuples():
        if row.curve and row.user_enabled and row.column_id in columns:
            unit = source_unit if row.user_x_unit == NO_UNIT else row.user_x_unit
            yield row, (columns[columns.index(row.column_id) - 1], row.column_id, unit)


def table_curves(table, file_name, columns, source_unit):
    """(user_kind, user_wavelength) -> (x column, y column, unit of the x axis) of the curves of a file with a kind (see
    file_curves)."""
    return {(row.user_kind, row.user_wavelength): curve
            for row, curve in file_curves(table, file_name, columns, source_unit) if row.user_kind}


def table_uv_without_wavelength(table, file_name, columns, source_unit):
    """y column -> (x column, y column, unit of the x axis) of the UV curves of a file with no wavelength (found by
    the word "UV" or by the unit "mAU" only, or whose wavelength the user erased), by user_kind and user_wavelength,
    in the order of the table (see file_curves). table_curves cannot keep them: they would all be ("UV", "")."""
    return {row.column_id: curve for row, curve in file_curves(table, file_name, columns, source_unit)
            if row.user_kind == "UV" and not row.user_wavelength}


def table_kind_curves(table, file_name, columns, source_unit, *kinds):
    """y column -> (x column, y column, unit of the x axis) of every curve of a file whose user_kind is one of kinds (e.g.
    "Cond"), in the order of the table (see file_curves): a file can have more than one curve of a kind."""
    return {row.column_id: curve for row, curve in file_curves(table, file_name, columns, source_unit)
            if row.user_kind in kinds}


def table_names(table, file_name):
    """y column (column_id) -> (user_full_name_curve, user_unit) of the curves of a file, from the table of the curves
    of its folder (see scan_folder), to show with raw_col_names ("Use File Y Names"), and in the legend of a UV curve
    with no wavelength."""
    rows = table[table["file"] == file_name]
    return dict(zip(rows["column_id"], zip(rows[f"user_full_name{CURVE}"], rows["user_unit"])))


def convert_curves(data, curves, source_unit, target_unit, factor):
    """(data, curves) with the curves whose x axis is in source_unit converted to target_unit.

    curves are as table_curves gives them. The values of the x column of each of these curves are divided by the
    factor (a flow, e.g. 0.5 ml/min: 10 ml are 20 min), in a copy of data, and its unit becomes target_unit; the
    other curves stay as
    they are.
    """
    data = data.copy()
    converted = {}
    for curve, (x_column, y_column, unit) in curves.items():
        if unit == source_unit:
            data[x_column] = data[x_column] / factor
            unit = target_unit
        converted[curve] = (x_column, y_column, unit)
    return data, converted


def find_table_curve(curves, curve, label, missing_message, elution_unit, warn):
    """(x column, y column) of a curve, e.g. ("UV", "280"), from the curves of table_curves, or (None, None).

    A curve that is not in the curves is warned as missing_message; one whose x axis is in another unit than
    elution_unit, e.g. "conductivity is in min, not ml". warn is None when the curve was not chosen: it is looked
    for, with no warning.
    """
    if curve not in curves:
        if warn:
            warn(missing_message)
        return None, None
    x_column, y_column, unit = curves[curve]
    if unit != elution_unit:
        if warn:
            warn(f"{label} is in {unit}, not {elution_unit}")
        return None, None
    return x_column, y_column


def free_x_curves(cfg, data, table, file):
    """(data, rows of the table) of a file with the free x axis as if it had curves: each y column after its x column."""
    columns, rows = {}, [table[:0]]
    for number in (1, 2, 3):
        x_column = file_x_column(table, file, number)
        for y_column in axis_columns(table, file, number) if x_column else []:
            name, unit = free_name_and_unit(cfg, table, file, y_column)
            curve = f"{y_column} Y{number}"
            columns[f"{curve} x"], columns[curve] = data[x_column], data[y_column]
            rows.append(table[(table["file"] == file) & (table["column_id"] == y_column)].assign(
                column_id=curve, user_unit=unit, user_x_unit=NO_UNIT, **{f"user_full_name{CURVE}": name},
                **{f"user_y{axis}": axis == number for axis in (1, 2, 3)}))
    return pd.DataFrame(columns), pd.concat(rows)


def join_files(cfg, source_dir, table, name, failures):
    """(cfg, data, table) of all the files of the table side by side, as if they were the file name, for chroma_plotting:
    the name of each curve has its file, and each axis has the labels of the files, each one once. A file that cannot be
    read goes to failures."""
    def y_axes(cfg, table, file):
        # In the standard mode, what each axis has: the gradient of a file can be in the axis of the conductivity of another.
        return (1, 2, 3) if cfg.custom_y_axes else map(tuple, standard_axes(plotted_rows(cfg, table, file)[0]).values())

    all_data, all_rows, labels = [], [], {}
    for file, rows in table.groupby("file", sort=False):
        try:
            data = read_export_file(os.path.join(source_dir, file), column_ids=True, options=cfg.import_options)
        except Exception as error:
            failures.append((file, str(error)))
            continue
        for axis, default, edited in zip(("x", *y_axes(cfg, table, file)), default_labels(cfg, table, file),
                                         edited_labels(table, file)):
            if default:
                labels.setdefault(axis, {})[edited or default] = True
        if cfg.custom_y_axes and cfg.free_x:
            data, rows = free_x_curves(cfg, data, table, file)
        elif data.shape[1] % 2:
            data["no values"] = np.nan  # the columns go in pairs (x, y): the next file has to start at an x
        # With no wavelength, each UV curve is drawn with its name: the same wavelength is in many files.
        full_names = os.path.splitext(file)[0] + ": " + rows[f"user_full_name{CURVE}"]
        all_data.append(data.add_prefix(f"{file} "))
        all_rows.append(rows.assign(file=name, column_id=f"{file} " + rows["column_id"], user_wavelength="",
                                    **{f"user_full_name{CURVE}": full_names}))
    if cfg.custom_y_axes and cfg.free_x:
        cfg = replace(cfg, free_x=False, x_unit="")
    joined = pd.concat(all_rows, ignore_index=True)
    for column, axis in zip(AXIS_LABEL_COLUMNS, ("x", *y_axes(cfg, joined, name))):
        joined[column] = " / ".join(labels.get(axis, ()))
    return replace(cfg, all_wavelengths=True), pd.concat(all_data, axis=1), joined


def chroma_plotting(cfg, file_path, destination_dir, table=None, keep_extension=False, data=None):
    """Read one exported file and save its plot (PNG and/or PDF) in destination_dir.

    table (see scan_folder): the table of the folder with the free x axis, else only its curves (see curves_of). Every
    mode reads the columns named by their letters (column_ids), and finds them by the column_id of the table: the
    custom y axes, the curves chosen; the standard mode, the curves of the file by their user_kind and
    user_wavelength, with the unit of each x axis (user_x_unit).
    The title is the name of the file without its extension. The saved files have that name too, or, with
    keep_extension, the name with the extension ("a.txt.png"), so "a.txt" and "a.asc" do not save over each other.
    data: the data of the file, if it was read already (see join_files).
    Returns the warnings of the file, e.g. ["260 nm missing"], to show on screen at the end.
    """
    file_name = os.path.splitext(os.path.basename(file_path))[0]
    output_name = os.path.basename(file_path) if keep_extension else file_name
    file_warnings = []
    warn = partial(add_warning, file_warnings, file_name)

    if cfg.custom_y_axes and cfg.free_x:
        # Free x axis: the columns chosen are found by the column_id of the table, and a column with no unit takes
        # the unit chosen in the config only in the labels. "Correct All X Units To" and the conversion are not
        # used: with no pairs, they would change columns that may be y.
        data = read_export_file(file_path, column_ids=True, options=cfg.import_options)
        legend_items = draw_free_x_axes(cfg, data, warn, file_name, table, os.path.basename(file_path))
        save_plot(cfg, legend_items, file_name, destination_dir, output_name)
        return file_warnings

    # Every file is read the same way: the columns named by their letters, as the column_id of the table.
    df_data_raw = read_export_file(file_path, column_ids=True, options=cfg.import_options) if data is None else data
    converting = bool(cfg.x_unit and cfg.convert_x_unit)

    # x axis unit of the plot: the one chosen in the config (the one converted to, with the conversion),
    # or NO_UNIT if none was chosen. The curves in another unit are skipped.
    elution_unit = (cfg.convert_to_unit if converting else cfg.x_unit) or NO_UNIT

    # Custom y axes: only the curves chosen for Y1, Y2 and Y3; the curve options below are not used.
    if cfg.custom_y_axes:
        labels = LABEL_TRANSLATIONS.get(cfg.lang, LABEL_TRANSLATIONS['en'])
        legend_items = draw_custom_y_axes(cfg, df_data_raw, elution_unit, labels, warn, file_name, table,
                                          os.path.basename(file_path))
        save_plot(cfg, legend_items, file_name, destination_dir, output_name)
        return file_warnings

    # The curves of the file come from the table, with the unit of each x axis (user_x_unit). With the conversion,
    # the ones in x_unit are converted to convert_to_unit. Here only the UV curves with a wavelength: the others are
    # looked for below, and each x column has to be converted only once.
    table_found = {curve: found for curve, found in table_curves(table, os.path.basename(file_path),
                                                                 df_data_raw.columns, cfg.x_unit or NO_UNIT).items()
                   if curve[0] == "UV" and curve[1]}
    if converting:
        df_data_raw, table_found = convert_curves(df_data_raw, table_found, cfg.x_unit, cfg.convert_to_unit,
                                                  cfg.conversion_factor)
    find = partial(find_table_curve, table_found, elution_unit=elution_unit)

    # The curves plotted are the ones on (user_enabled): the options of the window turn them on, and Manual
    # Edit can turn each one on or off. The warnings of what is missing are only for the options: a curve turned
    # off in this file is not missing (file_rows has them all, on or off).
    file_rows = table[table["file"] == os.path.basename(file_path)]
    for wavelength in missing_wavelengths(cfg, set(file_rows.loc[file_rows["user_kind"] == "UV", "user_wavelength"])):
        warn(f"{wavelength} nm missing")
    requested = wavelengths_to_plot(table_found)

    # One (wavelength, volume, absorbance) per wavelength on in the file.
    curves = []
    empty_wavelengths = []
    for wavelength in requested:
        volume, absorbance = find(("UV", wavelength), f"{wavelength} nm", f"{wavelength} nm missing", warn=warn)
        if volume is not None:
            curves.append((wavelength, volume, absorbance))
            # In the file but without any value: still plotted (empty), so the user sees it is there.
            if df_data_raw[absorbance].isna().all():
                warn(f"{wavelength} nm empty")
                empty_wavelengths.append(wavelength)

    # The UV curves with no wavelength that are on ("Plot All Unique UV" turns them on), after the others, each one
    # with its name.
    uv_curves = table_uv_without_wavelength(table, os.path.basename(file_path), df_data_raw.columns,
                                            cfg.x_unit or NO_UNIT)
    if converting:
        df_data_raw, uv_curves = convert_curves(df_data_raw, uv_curves, cfg.x_unit, cfg.convert_to_unit,
                                                cfg.conversion_factor)
    names = table_names(table, os.path.basename(file_path))
    for column in uv_curves:
        name = names[column][0]
        volume, absorbance = find_table_curve(uv_curves, column, name, "", elution_unit, warn)
        if volume is not None:
            curves.append(("", volume, absorbance))
            if df_data_raw[absorbance].isna().all():
                warn(f"{name} empty")
                empty_wavelengths.append("")

    # Every curve of the fractions, the conductivity and the gradient that is on, as (x column, y column): a file can
    # have more than one of a kind. "no ... data" is only for a kind chosen in the window that the file does not have.
    # With one curve of a kind, the warnings name it by its kind (e.g. "conductivity empty"); with more, by its name,
    # so they can be told apart.
    kind_curves = {}
    for curve, kind, label, chosen in (('frac', "Fraction", "fraction", cfg.plot_frac),
                                       ('cond', "Cond", "conductivity", cfg.plot_cond),
                                       ('grad', "Conc", "gradient", cfg.plot_grad)):
        found = table_kind_curves(table, os.path.basename(file_path), df_data_raw.columns, cfg.x_unit or NO_UNIT,
                                  kind)
        if converting:
            df_data_raw, found = convert_curves(df_data_raw, found, cfg.x_unit, cfg.convert_to_unit,
                                                cfg.conversion_factor)
        if chosen and not (file_rows["user_kind"] == kind).any():
            warn(f"no {label} data")
        kind_curves[curve] = []
        for column in found:
            name = label if len(found) == 1 else names[column][0]
            volume, values = find_table_curve(found, column, name, "", elution_unit, warn)
            if volume is not None:
                kind_curves[curve].append((volume, values))

    # The curves with no type ("—" in the window), by their unit.
    others = {}
    found = table_kind_curves(table, os.path.basename(file_path), df_data_raw.columns, cfg.x_unit or NO_UNIT, "",
                              "UV_extra")
    if converting:
        df_data_raw, found = convert_curves(df_data_raw, found, cfg.x_unit, cfg.convert_to_unit, cfg.conversion_factor)
    for column in found:
        name, unit = names[column]
        volume, values = find_table_curve(found, column, name, "", elution_unit, warn)
        if volume is not None and df_data_raw[values].isna().all():
            warn(f"{name} empty")
        elif volume is not None:
            others.setdefault(("other", unit), []).append((volume, values))

    def curve_name(label, curves_of_kind, column):
        return label if len(curves_of_kind) == 1 else names[column][0]

    styles = table_styles(table, os.path.basename(file_path))
    drawable = partial(drawable_curves, df_data_raw, styles=styles, name_of=lambda column: names[column][0], warn=warn)
    curves = drawable(curves)
    kind_curves = {curve: drawable(found) for curve, found in kind_curves.items()}
    others = {axis: drawn for axis, found in others.items() if (drawn := drawable(found))}
    frac_curves = kind_curves['frac']
    cond_curves = kind_curves['cond']
    for _, column in cond_curves:
        # In the file but without any value: still plotted (empty, from 0 to 1), so the user sees it is there.
        if df_data_raw[column].isna().all():
            warn(f"{curve_name('conductivity', cond_curves, column)} empty")
    # A flat gradient is not plotted (a categorical one has names, not a percentage).
    flat = [(volume, column) for volume, column in kind_curves['grad']
            if styles[column].is_numeric and not gradient_leaves_zero(df_data_raw, column)]
    grad_curves = [grad for grad in kind_curves['grad'] if grad not in flat]
    for _, column in flat:
        warn(f"{curve_name('gradient', kind_curves['grad'], column)} never leaves 0 %")
    plot_frac = bool(frac_curves)
    plot_cond = bool(cond_curves)
    plot_grad = bool(grad_curves)

    # The curves of each y axis (see curve_axes), number -> {'abs', 'cond'... -> its curves}: left, then right. An axis
    # with no curve is skipped. The fractions have one only when they are alone. No curve at all: nothing to plot.
    all_curves = {'abs': curves, 'cond': cond_curves, 'grad': grad_curves, **others}
    numbers = curve_axes(plotted_rows(cfg, table, os.path.basename(file_path))[0])
    y_axes = {1: {}, 2: {}, 3: {}}
    for kind, found in all_curves.items():
        for curve in found:
            for number in numbers[column_of(curve)]:
                y_axes[number].setdefault(kind, []).append(curve)
    y_axes = {number: kinds for number, kinds in y_axes.items() if kinds} or ({1: {'frac': frac_curves}} if plot_frac
                                                                             else {})
    if not y_axes:
        raise ValueError(no_curve_message(file_warnings))
    # The bars of the fractions are on their axes that have other curves, or else on the first axis of the plot.
    fraction_axes = {column: [number for number in numbers[column] if number in y_axes] or [next(iter(y_axes))]
                     for _, column in frac_curves}

    # x axis: whole run of the curve(s) on the first y axis, unless the user set the limits.
    volumes = [curve[-2] for found in next(iter(y_axes.values())).values() for curve in found]
    xmax = df_data_raw[volumes].max().max() if cfg.x_max_auto else cfg.xmax
    xmin = df_data_raw[volumes].min().min() if cfg.x_min_auto else cfg.xmin
    check_limits_order("X", xmin, cfg.x_min_auto, xmax, cfg.x_max_auto)
    x_axis = Axis(xmin, xmax, axis_step(xmin, xmax, 12))
    # The extra curves of each kind take the colors after the ones of the absorbance curves.
    colors = extra_colors(len(curves), {'cond': len(cond_curves) if plot_cond else 0,
                                        'grad': len(grad_curves) if plot_grad else 0,
                                        'frac': len(frac_curves) if plot_frac else 0})
    # The automatic color of each curve goes in its style: it does not change with the axis that the curve is on.
    others_start = len(curves) + sum(map(len, colors.values()))
    automatic_colors = {'abs': ABS_COLORS, 'cond': ['tab:brown', *colors['cond']], 'grad': ['y', *colors['grad']]}
    for kind, found in all_curves.items():
        for i, curve in enumerate(found):
            kind_colors = automatic_colors.get(kind) or ABS_COLORS[others_start % len(ABS_COLORS):] + ABS_COLORS
            style = styles[column_of(curve)]
            styles[column_of(curve)] = replace(style, color=style.color or kind_colors[i % len(kind_colors)])
        others_start += len(found) if kind in others else 0

    def file_of(kinds):
        """The FileData of the curves of one y axis."""
        return FileData(df_data_raw, kinds.get('abs', []), kinds.get('cond', []), kinds.get('grad', []), x_axis, names,
                        colors, styles, frac_curves, {kind: found for kind, found in kinds.items() if kind in others})

    def automatic_axis_of(kinds):
        if len(kinds) > 1:
            numeric = [("", *curve[-2:]) for found in kinds.values() for curve in found
                       if styles[column_of(curve)].is_numeric]
            axis = curves_axis(df_data_raw, numeric, x_axis) if numeric else FRACTION_AXIS
            return FRACTION_AXIS if math.isnan(axis.max) else axis
        axis = automatic_axis(file_of(kinds), *kinds)
        if axis is None:
            # Only when some curve has values: if all are empty, "empty" was already warned.
            if len(empty_wavelengths) < len(curves):
                warn("no absorbance values in the given range")
            axis = Axis(0, 1, axis_step(0, 1, 7))
        return axis

    labels = LABEL_TRANSLATIONS.get(cfg.lang, LABEL_TRANSLATIONS['en'])

    plt.figure(figsize=(cfg.fig_width_cm * 0.3937, cfg.fig_height_cm * 0.3937))
    main_axes = plt.gca()
    x_label, *y_labels = edited_labels(table, os.path.basename(file_path))
    main_axes.set_xlabel(x_label or elution_axis_label(labels, elution_unit), **axis_label_style(cfg))

    legend_items = []
    for position, (number, kinds) in enumerate(y_axes.items(), start=1):
        axes = main_axes if position == 1 else main_axes.twinx()
        # Y3 goes further right, so it doesn't overlap Y2.
        if position == 3:
            axes.spines['right'].set_position(('outward', cfg.second_y_axis_distance))
        y_axis = automatic_axis_of(kinds)
        # The limits typed by the user do not apply to an axis with only names (FRACTION_AXIS), which have no y value.
        if y_axis is not FRACTION_AXIS:
            y_axis = manual_y_limits(f"Y{number}", y_axis, *typed_limits(cfg, number))
        kind_labels = []
        for kind, found in kinds.items():
            items = draw(cfg, file_of(kinds), labels, kind, axes, y_axis)
            kind_labels.append(axes.get_ylabel())
            if kind != 'frac' and len(found) < len(all_curves[kind]):
                # The other curves of the kind are on another axis: each one is told by its name.
                for item, curve in zip(items, found):
                    if item is not None:
                        item.set_label(names[column_of(curve)][0])
            legend_items += [item for item in items if item is not None]
        axes.set_ylabel(y_labels[number - 1] or " / ".join(kind_labels))
        # More than one fraction curve: they overlap, each one with its color and its name in the legend.
        for (volume, fraction_names), color in zip(frac_curves, ['b', *colors['frac']]):
            if number not in fraction_axes[fraction_names]:
                continue
            legend_label = labels['frac'] if len(frac_curves) == 1 else names[fraction_names][0]
            style = styles[fraction_names]
            if style.is_numeric:
                bars = plot_curve(cfg, df_data_raw, volume, fraction_names, style, x_axis, y_axis, axes, color,
                                  legend_label)
            else:
                bars = plot_fractions(categorical_config(cfg, style), df_data_raw, volume, fraction_names, legend_label,
                                      x_axis, y_axis, axes, warn=warn, color=color, style=style)
                if not (cfg.frac_names_selected or cfg.frac_marks_selected):
                    bars = None  # every fraction is alike: they are not in the legend
            if bars is not None:
                legend_items.append(bars)

    save_plot(cfg, legend_items, file_name, destination_dir, output_name)
    return file_warnings


def settings_problem(cfg):
    """Why the settings cannot be used to plot, or None if they can.

    With the conversion of the x unit on, the x axis is divided by the factor, so it has to be
    greater than zero and not infinite (every x value would be 0), and there is nothing to convert from or to when
    the unit is NO_UNIT ("NaN").
    """
    if cfg.x_unit and cfg.convert_x_unit:
        if NO_UNIT in (cfg.x_unit, cfg.convert_to_unit):
            return f"there is no unit to convert from or to ({NO_UNIT})"
        if not (math.isfinite(cfg.conversion_factor) and cfg.conversion_factor > 0):
            return "the conversion factor must be greater than zero"
    return None


def check_and_process_files_to_plot(cfg, source_dir, destination_dir, table=None):
    """Plot every file (EXTENSIONS) of source_dir, saving the plots in destination_dir.

    table: the table of source_dir for the mode of the plot (see scan_folder), given to chroma_plotting.

    1. It checks the settings first (settings_problem): with a problem, no file is plotted.
    2. It lists the files of the folder and calls chroma_plotting for each one: the file is read and plotted there.
    3. A file that fails does not stop the others.
    Returns (failures, warnings): the (file name, error) of the files that failed and the (file name, warning)
    of the ones plotted with a warning.
    """
    # Settings that cannot be used: no file is plotted, and the problem is reported as a failure.
    problem = settings_problem(cfg)
    if problem:
        return [("Settings", problem)], []
    if cfg.join_files:
        folder = os.path.basename(os.path.normpath(source_dir))
        failures = []
        try:
            cfg, data, joined = join_files(cfg, source_dir, table, f"{folder}.joined", failures)
            warnings = chroma_plotting(cfg, f"{folder}.joined", destination_dir, joined, data=data)
        except Exception as error:
            return failures + [(folder, str(error))], []
        finally:
            plt.close('all')
        return failures, [(folder, warning) for warning in warnings]
    #options-------------------------------------------------------------------------
    # Get the list of files in the folder
    file_list = os.listdir(source_dir)
    # A folder with files of more than one extension: every image keeps the extension of its file, so "a.txt" and "a.asc" do not
    # save over each other.
    mixed = sum(any(name.lower().endswith(extension) for name in file_list) for extension in EXTENSIONS) > 1
    # Loop over the list of files and apply the function to each file
    # Returns two lists: (file name, error message) for the files that failed and
    # (file name, warning) for the files plotted with a warning.
    failures = []
    warnings = []
    for file_name in file_list:
        if file_name.lower().endswith(EXTENSIONS):
            file_path = os.path.join(source_dir, file_name)
            # One bad file must not stop the others.
            try:
                warnings += [(file_name, warning)
                             for warning in chroma_plotting(cfg, file_path, destination_dir, table, mixed)]
            except Exception as error:
                failures.append((file_name, str(error)))
            finally:
                # A file that fails in the middle of its plot leaves its figure open.
                plt.close('all')
    return failures, warnings

