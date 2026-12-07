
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
from reader import read_unicorn_file, find_columns

# Texts shown in the plot, by language.
LABELS = {
    'pt': {
        'elu': 'Eluição',
        'abs': 'Absorbância',
        'abs_unit': 'mUA',
        'cond': 'Condutividade',
        'grad': 'Gradiente',
        'frac': 'Frações',
    },
    'en': {
        'elu': 'Elution',
        'abs': 'Absorbance',
        'abs_unit': 'mAU',
        'cond': 'Conductivity',
        'grad': 'Gradient',
        'frac': 'Fractions',
    },
}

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


def plot_absorbance(cfg, data, volume, absorbance, labels, wavelength, x_axis, y_axis):
    """Draw the absorbance curve and the main axes. Returns the line, for the legend."""
    line, = plt.plot(data[volume], data[absorbance],
                     color='r',
                     linestyle='-',
                     linewidth=cfg.line_width,
                     label=labels['elu'])
    plt.xlabel(f"{labels['elu']} (mL)", **axis_label_style(cfg))
    plt.ylabel(f"{labels['abs']} {wavelength}nm ({labels['abs_unit']})", **axis_label_style(cfg))
    plt.xlim([x_axis.min, x_axis.max])
    plt.ylim([y_axis.min, y_axis.max])
    plt.xticks(x_axis.ticks(), **tick_style(cfg))
    plt.yticks(y_axis.ticks(), **tick_style(cfg))
    return line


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


def plot_gradient(cfg, data_raw, volume, gradient, labels, x_axis, main_axes):
    """Draw the gradient (% B) on its own right axis.

    Returns the line, for the legend, or None if the gradient never leaves 0 %.
    """
    # Checked on the whole run, not only inside the x range.
    if not data_raw[gradient].max() > 0:
        return None

    data = data_raw[(data_raw[volume] >= x_axis.min) & (data_raw[volume] <= x_axis.max)]
    main_axes.twinx()
    line, = plt.plot(data[volume], data[gradient],
                     color='y',
                     linestyle='-',
                     linewidth=cfg.line_width,
                     label=labels['grad'])
    plt.ylabel(f"{labels['grad']} (%)", **axis_label_style(cfg))
    plt.xlim([x_axis.min, x_axis.max])
    plt.ylim([-1, 101])
    plt.xticks(x_axis.ticks(), **tick_style(cfg))
    plt.yticks(np.arange(0, 101, 10), **tick_style(cfg))
    return line


def plot_conductivity(cfg, data_raw, volume, conductivity, labels, x_axis, main_axes, shift_axis):
    """Draw the conductivity on its own right axis. Returns the line, for the legend.

    shift_axis moves this axis further right, so it doesn't overlap the gradient axis.
    """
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

    axes = main_axes.twinx()
    if shift_axis:
        axes.spines['right'].set_position(('outward', cfg.second_y_axis_distance))

    line, = plt.plot(data[volume], data[conductivity],
                     color='tab:brown',
                     linestyle='-',
                     linewidth=cfg.line_width,
                     label=labels['cond'])
    plt.xticks(x_axis.ticks(), **tick_style(cfg))
    plt.ylabel(f"{labels['cond']} (mS/cm)", **axis_label_style(cfg))
    plt.yticks(cond_axis.ticks(), **tick_style(cfg))
    plt.xlim([x_axis.min, x_axis.max])
    plt.ylim([cond_axis.min, cond_axis.max])
    return line


def akta_ploting(cfg, caminho_arquivo, diretorio_destino):
    """Read one exported file and save its plot (PNG and/or PDF) in diretorio_destino."""
    nome_arquivo = os.path.basename(caminho_arquivo).split('.')[0]
    df_data_raw = read_unicorn_file(caminho_arquivo)

    # Keep only the digits of the wavelength, e.g. "280 nm" -> "280".
    comprimento_de_onda = ''.join(re.findall(r'\d+', cfg.wavelength))

    abs_X, abs_Y = find_columns(df_data_raw.columns, comprimento_de_onda)
    cond_X, cond_Y = find_columns(df_data_raw.columns, "Cond")
    grad_X, grad_Y = find_columns(df_data_raw.columns, "Conc")
    frac_X, frac_num = find_columns(df_data_raw.columns, "Fraction")

    # x axis: whole run, unless the user set the limits.
    xmax = df_data_raw[abs_X].max() if cfg.x_max_auto == 'y' else cfg.xmax
    xmin = df_data_raw[abs_X].min() if cfg.x_min_auto == 'y' else cfg.xmin
    x_axis = Axis(xmin, xmax, axis_step(xmin, xmax, 12))

    df_data = df_data_raw[(df_data_raw[abs_X] >= xmin) & (df_data_raw[abs_X] <= xmax)]

    # y axis: absorbance inside the x range plus a margin, unless the user set the limits.
    ymax = cfg.ymax
    ymin = cfg.ymin
    if cfg.y_max_auto == 'y':
        ymax = df_data[abs_Y].max() * 1.1
    if cfg.y_min_auto == 'y':
        ymin = df_data[abs_Y].min()
        ymin = ymin - (ymax - ymin) * 0.01
    if df_data[abs_Y].isna().all():
        print((f"O arquivo {nome_arquivo} não possui valores de absorbância para a faixa fornecida"))
        ymin = 0
        ymax = 1
    y_axis = Axis(ymin, ymax, axis_step(ymin, ymax, 7))

    plot_frac = cfg.plot_frac
    plot_cond = cfg.plot_cond
    plot_grad = cfg.plot_grad
    if frac_X is None and plot_frac == 1:
        print(f"O arquivo {nome_arquivo} não possui dados das frações")
        plot_frac = 0

    if cond_X is None and plot_cond == 1:
        print(f"O arquivo {nome_arquivo} não possui dados de condutância")
        plot_cond = 0

    if grad_X is None and plot_grad == 1:
        print(f"O arquivo {nome_arquivo} não possui dados de gradiente")
        plot_grad = 0

    labels = LABELS.get(cfg.lang, LABELS['en'])

    plt.figure(figsize=(cfg.fig_width_cm * 0.3937, cfg.fig_height_cm * 0.3937))
    main_axes = plt.gca()

    legend_items = [plot_absorbance(cfg, df_data, abs_X, abs_Y, labels, comprimento_de_onda, x_axis, y_axis)]

    if plot_frac == 1:
        bars = plot_fractions(cfg, df_data_raw, frac_X, frac_num, labels, x_axis, y_axis)
        if bars is not None:
            legend_items.append(bars)

    if plot_grad == 1:
        line = plot_gradient(cfg, df_data_raw, grad_X, grad_Y, labels, x_axis, main_axes)
        if line is None:
            plot_grad = 0
            print((f"O arquivo {nome_arquivo} possui dados de gradiente que não sairam de 0 %"))
        else:
            legend_items.append(line)

    if plot_cond == 1:
        legend_items.append(plot_conductivity(cfg, df_data_raw, cond_X, cond_Y, labels, x_axis,
                                              main_axes, shift_axis=plot_grad == 1))

    plt.legend(handles=legend_items,
               prop={"size": cfg.legend_font_size, 'family': cfg.font, 'weight': cfg.font_weight},
               frameon=False, ncol=cfg.legend_columns, loc='upper left')

    fonte_titulo = {'family': cfg.title_font, 'size': cfg.title_size,
                    'weight': cfg.title_weight, 'fontstyle': cfg.title_style}
    plt.title(nome_arquivo, fontdict=fonte_titulo, pad=cfg.title_distance, loc='center')
    plt.tight_layout()

    if cfg.plot_pdf:
        caminho_arquivo = os.path.join(diretorio_destino, f'{nome_arquivo}.pdf')
        plt.savefig(caminho_arquivo, format='pdf', bbox_inches='tight', dpi=cfg.plot_resolution)

    if cfg.plot_png:
        caminho_arquivo = os.path.join(diretorio_destino, f'{nome_arquivo}.png')
        plt.savefig(caminho_arquivo, format='png', bbox_inches='tight', dpi=cfg.plot_resolution)

    plt.close()


def  read_files(cfg,diretorio_fonte, diretorio_destino):
    #opções-------------------------------------------------------------------------
   
    
    # Obtém a lista de arquivos no diretório
    lista_arquivos = os.listdir(diretorio_fonte)
    # Itera sobre a lista de arquivos e aplica a função a cada arquivo
    # Returns a list of (file name, error message) for the files that failed.
    failures = []
    for arquivo in lista_arquivos:
        if arquivo.endswith(('.txt', '.asc')):
            caminho_arquivo = os.path.join(diretorio_fonte, arquivo)
            # One bad file must not stop the others.
            try:
                akta_ploting(cfg,caminho_arquivo, diretorio_destino)
            except Exception as error:
                failures.append((arquivo, str(error)))
    return failures

