
import matplotlib.pyplot as plt
import pandas as pd
import numpy as np
from mpl_toolkits.axes_grid1 import host_subplot
import mpl_toolkits.axisartist as AA
import pandas as pd
import re
import os
import math
from dataclasses import dataclass
from reader import read_unicorn_file, find_columns, find_wavelengths, find_elution_unit

# Texts shown in the plot, by language.
LABELS = {
    'pt': {
        'elu': 'Eluição',
        'abs': 'Absorbância',
        'abs_short': 'Abs.',
        'not_found': '{}nm não encontrado',
        'abs_unit': 'mUA',
        'cond': 'Condutividade',
        'grad': 'Gradiente',
        'frac': 'Frações',
    },
    'en': {
        'elu': 'Elution',
        'abs': 'Absorbance',
        'abs_short': 'Abs.',
        'not_found': 'No {}nm found',
        'abs_unit': 'mAU',
        'cond': 'Conductivity',
        'grad': 'Gradient',
        'frac': 'Fractions',
    },
}

# Colors of the absorbance curves, in order; they repeat if there are more curves.
# Blue, brown and yellow are left out: fractions, conductivity and gradient use them.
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


def fraction_bar_widths(volumes, names):
    """Width (ml) of each fraction bar: from its start to the start of the next fraction.

    The last fraction and the Waste / Out 1 fractions get width 0 (no bar).
    """
    widths = volumes.diff().shift(-1).round(2)
    widths.iloc[-1] = 0
    return widths.where(~names.isin(['Waste', 'Out 1']), 0)


def mean_fraction_width(widths):
    """Mean width (ml) of the fraction bars, used to size the fraction labels."""
    return widths.mean()


def round_axis_min(value):
    """Round an axis minimum to an integer, never above the original value."""
    return math.floor(value)


@dataclass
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


def wavelengths_to_plot(cfg, columns):
    """Wavelengths to plot, e.g. ['280', '260'].

    With "All", every wavelength in the file; otherwise the chosen ones,
    digits only ("280 nm" -> "280") and without repeats.
    """
    if cfg.all_wavelengths:
        return find_wavelengths(columns)
    chosen = [''.join(re.findall(r'\d+', wavelength)) for wavelength in cfg.wavelengths]
    return list(dict.fromkeys(wavelength for wavelength in chosen if wavelength))


def absorbance_axis_label(labels, wavelengths, requested=()):
    """y axis label: "Absorbance 280nm (mAU)" for one curve, "Abs. 280/260nm (mAU)" for more.

    With no curve plotted, tells which requested wavelengths were not found: "No 280/260nm found".
    """
    if not wavelengths:
        return labels['not_found'].format('/'.join(requested))
    if len(wavelengths) == 1:
        return f"{labels['abs']} {wavelengths[0]}nm ({labels['abs_unit']})"
    return f"{labels['abs_short']} {'/'.join(wavelengths)}nm ({labels['abs_unit']})"


def in_x_range(data_raw, volume, xmin, xmax):
    """Rows of data_raw whose volume is inside [xmin, xmax]."""
    return data_raw[(data_raw[volume] >= xmin) & (data_raw[volume] <= xmax)]


def absorbance_range(data_raw, curves, xmin, xmax):
    """Lowest and highest absorbance of all curves inside the x range."""
    values = pd.concat([in_x_range(data_raw, volume, xmin, xmax)[absorbance]
                        for _, volume, absorbance in curves])
    return values.min(), values.max()


def elution_axis_label(labels, elution_unit):
    """x axis label with the unit of the file, e.g. "Elution (min)"; "ml" is shown as "mL"."""
    unit = 'mL' if elution_unit == 'ml' else elution_unit
    return f"{labels['elu']} ({unit})"


def axis_order(available):
    """Order of the y axes: left (Y1), inner right (Y2), outer right (Y3).

    available are the curves that will be plotted: 'abs', 'cond' and/or 'grad'.
    Y1 takes the absorbance, else the conductivity, else the gradient; the right
    axes take what is left, gradient before conductivity. E.g. {'cond', 'grad'} -> ['cond', 'grad'].
    """
    first = next((curve for curve in ('abs', 'cond', 'grad') if curve in available), None)
    if first is None:
        return []
    return [first] + [curve for curve in ('grad', 'cond') if curve in available and curve != first]


def plot_absorbance(cfg, data_raw, curves, labels, x_axis, y_axis, axes, requested=(), elution_unit='ml'):
    """Draw one line per absorbance curve on axes, with the x axis. Returns the lines, for the legend.

    curves is a list of (wavelength, volume column, absorbance column); requested are
    the chosen wavelengths, shown in the y label when none of them was found.
    """
    lines = []
    for i, (wavelength, volume, absorbance) in enumerate(curves):
        data = in_x_range(data_raw, volume, x_axis.min, x_axis.max)
        line, = axes.plot(data[volume], data[absorbance],
                          color=ABS_COLORS[i % len(ABS_COLORS)],
                          linestyle='-',
                          linewidth=cfg.line_width,
                          # One curve keeps "Elution"; more curves show their wavelength.
                          label=labels['elu'] if len(curves) == 1 else f"{wavelength} nm")
        lines.append(line)
    axes.set_xlabel(elution_axis_label(labels, elution_unit), **axis_label_style(cfg))
    axes.set_ylabel(absorbance_axis_label(labels, [wavelength for wavelength, _, _ in curves], requested),
                    **axis_label_style(cfg))
    axes.set_xlim([x_axis.min, x_axis.max])
    axes.set_ylim([y_axis.min, y_axis.max])
    set_ticks(axes, x_axis.ticks(), y_axis.ticks(), cfg)
    return lines


def plot_fractions(cfg, data_raw, volume, names, labels, x_axis, y_axis):
    """Draw the fraction bars and names. Returns the bars for the legend, or None."""
    # data_raw is needed because fraction volumes are not on the same rows as the absorbance.
    fraction_data = data_raw[data_raw[volume].notna()][[volume, names]].copy()
    if fraction_data.empty:
        return None

    fraction_data['bar_width'] = fraction_bar_widths(fraction_data[volume], fraction_data[names])
    fraction_data = fraction_data[(fraction_data[names] != 'Waste') & (fraction_data[names] != 'Out 1')]
    delta_x = x_axis.max - x_axis.min
    delta_y = y_axis.max - y_axis.min

    legend_bars = None
    if cfg.only_selected_frac_bars == 0:
        legend_bars = plt.bar(fraction_data[volume], delta_y * cfg.bar_height,
                              color='b',
                              label=labels['frac'],
                              width=fraction_data['bar_width'] * cfg.bar_width,
                              bottom=y_axis.min,
                              align='edge',
                              alpha=cfg.bar_opacity)

    # Highlighted fractions (e.g. the ones that went to a gel) and their names.
    if len(cfg.selected_fractions) > 0 or cfg.fraction_names_auto == 'y':
        selected = pd.DataFrame({"select fractions": parse_selected_fractions(cfg.selected_fractions)})
        fractions_in_range = fraction_data[(fraction_data[volume] >= x_axis.min) & (fraction_data[volume] <= x_axis.max)]

        if not fractions_in_range.empty:
            if cfg.fraction_names_auto == 'y':
                merged_fractions = fractions_in_range
            else:
                merged_fractions = pd.merge(fractions_in_range, selected, left_on=names, right_on="select fractions", how='inner')

            if not merged_fractions.empty:
                if cfg.emphasize_selected_frac_bars == 1:
                    plt.bar(merged_fractions[volume], delta_y * cfg.selected_bar_height,
                            color='b',
                            label=labels['frac'],
                            width=merged_fractions['bar_width'] * cfg.selected_bar_width,
                            bottom=y_axis.min,
                            align='edge',
                            alpha=cfg.selected_bar_opacity)

                if cfg.plot_frac_names == 1:
                    # The label size follows the bar width.
                    bar_width_mean = mean_fraction_width(merged_fractions['bar_width'])
                    fontsize = min(cfg.label_size_ratio * bar_width_mean * 500 / delta_x, cfg.tick_label_size)

                    sumup = (delta_y / delta_x) * cfg.label_bar_distance
                    updown = fontsize * cfg.label_height_offset * delta_y * 0.005
                    label_position_fix = delta_y * cfg.selected_bar_height + sumup
                    label_position = label_position_fix
                    label_center = cfg.label_center * bar_width_mean / 2
                    # Labels alternate between two heights so neighbours don't overlap.
                    for i, (_, row) in enumerate(merged_fractions.iterrows(), start=1):
                        plt.text(row[volume] + label_center, label_position, row[names],
                                 ha='center',
                                 fontsize=fontsize,
                                 fontname=cfg.font,
                                 weight=cfg.font_weight,
                                 color='b')
                        label_position = label_position_fix + (i % 2) * updown
    return legend_bars


def gradient_leaves_zero(data_raw, gradient):
    """True if the gradient (% B) goes above 0 % in the run; a flat gradient is not plotted.

    Checked on the whole run, not only inside the x range.
    """
    return data_raw[gradient].max() > 0


def plot_gradient(cfg, data_raw, volume, gradient, labels, x_axis, axes):
    """Draw the gradient (% B) on axes. Returns the line, for the legend."""
    data = data_raw[(data_raw[volume] >= x_axis.min) & (data_raw[volume] <= x_axis.max)]
    line, = axes.plot(data[volume], data[gradient],
                      color='y',
                      linestyle='-',
                      linewidth=cfg.line_width,
                      label=labels['grad'])
    axes.set_ylabel(f"{labels['grad']} (%)", **axis_label_style(cfg))
    axes.set_xlim([x_axis.min, x_axis.max])
    axes.set_ylim([-1, 101])
    set_ticks(axes, x_axis.ticks(), np.arange(0, 101, 10), cfg)
    return line


def plot_conductivity(cfg, data_raw, volume, conductivity, labels, x_axis, axes):
    """Draw the conductivity on axes. Returns the line, for the legend."""
    data = data_raw[(data_raw[volume] >= x_axis.min) & (data_raw[volume] <= x_axis.max)]
    cond_max = data[conductivity].max()
    cond_min = data[conductivity].min()
    # No conductivity inside the x range: use the limits of the whole run.
    if math.isnan(cond_max):
        cond_max = data_raw[conductivity].max()
    if math.isnan(cond_min):
        cond_min = data_raw[conductivity].min()

    delta = cond_max - cond_min
    cond_max = cond_max + delta * 0.4
    cond_min = round_axis_min(round(cond_min - delta * 0.02, 1))
    cond_axis = Axis(cond_min, cond_max, axis_step(cond_min, cond_max, 7))

    line, = axes.plot(data[volume], data[conductivity],
                      color='tab:brown',
                      linestyle='-',
                      linewidth=cfg.line_width,
                      label=labels['cond'])
    axes.set_ylabel(f"{labels['cond']} (mS/cm)", **axis_label_style(cfg))
    set_ticks(axes, x_axis.ticks(), cond_axis.ticks(), cfg)
    axes.set_xlim([x_axis.min, x_axis.max])
    axes.set_ylim([cond_axis.min, cond_axis.max])
    return line


def akta_ploting(cfg, file_path, destination_dir):
    """Read one exported file and save its plot (PNG and/or PDF) in destination_dir.

    Returns the warnings of the file, e.g. ["260 nm missing"], to show on screen at the end.
    """
    file_name = os.path.basename(file_path).split('.')[0]
    df_data_raw = read_unicorn_file(file_path)

    file_warnings = []

    def warn(message):
        # Also printed, for who runs it from the terminal.
        print(f"{file_name}: {message}")
        file_warnings.append(message)

    columns = df_data_raw.columns
    requested = wavelengths_to_plot(cfg, columns)

    # x axis unit (e.g. "ml" or "min"): from the first wanted curve in the file. Curves in
    # another unit are not found below, so they are skipped. With no wanted curve in the
    # file, the first x axis of any curve gives the unit.
    wanted = [("UV", wavelength) for wavelength in requested]
    wanted += [(curve, None) for curve, plot in (("Cond", cfg.plot_cond), ("Conc", cfg.plot_grad),
                                                 ("Fraction", cfg.plot_frac)) if plot == 1]
    elution_unit = find_elution_unit(columns, wanted) or find_elution_unit(columns) or 'ml'

    # One (wavelength, volume, absorbance) per chosen wavelength found in the file.
    curves = []
    for wavelength in requested:
        volume, absorbance = find_columns(columns, "UV", wavelength, elution_unit=elution_unit)
        if volume is None:
            warn(f"{wavelength} nm missing")
        else:
            curves.append((wavelength, volume, absorbance))

    # None of the chosen wavelengths is in the file: the x axis comes from the
    # absorbance curves the file has, and the absorbance axis stays empty.
    x_curves = curves or [(wavelength, *find_columns(columns, "UV", wavelength, elution_unit=elution_unit))
                          for wavelength in find_wavelengths(columns)]
    if not x_curves:
        raise ValueError(f"no absorbance data in {file_name}")

    cond_X, cond_Y = find_columns(columns, "Cond", elution_unit=elution_unit)
    grad_X, grad_Y = find_columns(columns, "Conc", elution_unit=elution_unit)
    frac_X, frac_num = find_columns(columns, "Fraction", elution_unit=elution_unit)

    # x axis: whole run, unless the user set the limits.
    volumes = [volume for _, volume, _ in x_curves]
    xmax = df_data_raw[volumes].max().max() if cfg.x_max_auto == 'y' else cfg.xmax
    xmin = df_data_raw[volumes].min().min() if cfg.x_min_auto == 'y' else cfg.xmin
    x_axis = Axis(xmin, xmax, axis_step(xmin, xmax, 12))

    # y axis: absorbance of all curves inside the x range plus a margin, unless the user set the limits.
    ymax = cfg.ymax
    ymin = cfg.ymin
    if curves:
        abs_min, abs_max = absorbance_range(df_data_raw, curves, xmin, xmax)
        if cfg.y_max_auto == 'y':
            ymax = abs_max * 1.1
        if cfg.y_min_auto == 'y':
            ymin = abs_min
            ymin = ymin - (ymax - ymin) * 0.01
        if math.isnan(abs_max):
            warn("no absorbance values in the given range")
            ymin = 0
            ymax = 1
    else:
        # Empty absorbance axis: 0 to 1, unless the user set the limits.
        if cfg.y_max_auto == 'y':
            ymax = 1
        if cfg.y_min_auto == 'y':
            ymin = 0
    y_axis = Axis(ymin, ymax, axis_step(ymin, ymax, 7))

    plot_frac = cfg.plot_frac
    plot_cond = cfg.plot_cond
    plot_grad = cfg.plot_grad
    if frac_X is None and plot_frac == 1:
        warn("no fraction data")
        plot_frac = 0

    if cond_X is None and plot_cond == 1:
        warn("no conductivity data")
        plot_cond = 0

    if grad_X is None and plot_grad == 1:
        warn("no gradient data")
        plot_grad = 0
    elif plot_grad == 1 and not gradient_leaves_zero(df_data_raw, grad_Y):
        warn("gradient never leaves 0 %")
        plot_grad = 0

    labels = LABELS.get(cfg.lang, LABELS['en'])

    plt.figure(figsize=(cfg.fig_width_cm * 0.3937, cfg.fig_height_cm * 0.3937))
    main_axes = plt.gca()

    legend_items = plot_absorbance(cfg, df_data_raw, curves, labels, x_axis, y_axis, main_axes,
                                   requested, elution_unit)

    if plot_frac == 1:
        bars = plot_fractions(cfg, df_data_raw, frac_X, frac_num, labels, x_axis, y_axis)
        if bars is not None:
            legend_items.append(bars)

    if plot_grad == 1:
        legend_items.append(plot_gradient(cfg, df_data_raw, grad_X, grad_Y, labels, x_axis, main_axes.twinx()))

    if plot_cond == 1:
        cond_axes = main_axes.twinx()
        # With the gradient axis on the right, the conductivity axis goes further right.
        if plot_grad == 1:
            cond_axes.spines['right'].set_position(('outward', cfg.second_y_axis_distance))
        legend_items.append(plot_conductivity(cfg, df_data_raw, cond_X, cond_Y, labels, x_axis, cond_axes))

    plt.legend(handles=legend_items,
               prop={"size": cfg.legend_font_size, 'family': cfg.font, 'weight': cfg.font_weight},
               frameon=False, ncol=cfg.legend_columns, loc='upper left')

    title_font = {'family': cfg.title_font, 'size': cfg.title_size,
                    'weight': cfg.title_weight, 'fontstyle': cfg.title_style}
    plt.title(file_name, fontdict=title_font, pad=cfg.title_distance, loc='center')
    plt.tight_layout()

    if cfg.plot_pdf:
        file_path = os.path.join(destination_dir, f'{file_name}.pdf')
        plt.savefig(file_path, format='pdf', bbox_inches='tight', dpi=cfg.plot_resolution)

    if cfg.plot_png:
        file_path = os.path.join(destination_dir, f'{file_name}.png')
        plt.savefig(file_path, format='png', bbox_inches='tight', dpi=cfg.plot_resolution)

    plt.close()
    return file_warnings


def  read_files(cfg,source_dir, destination_dir):
    #options-------------------------------------------------------------------------
    # Get the list of files in the folder
    file_list = os.listdir(source_dir)
    # Loop over the list of files and apply the function to each file
    # Returns two lists: (file name, error message) for the files that failed and
    # (file name, warning) for the files plotted with a warning.
    failures = []
    warnings = []
    for file_name in file_list:
        if file_name.endswith(('.txt', '.asc')):
            file_path = os.path.join(source_dir, file_name)
            # One bad file must not stop the others.
            try:
                warnings += [(file_name, warning) for warning in akta_ploting(cfg, file_path, destination_dir)]
            except Exception as error:
                failures.append((file_name, str(error)))
    return failures, warnings

