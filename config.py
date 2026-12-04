"""Plot settings, replacing the old `parametros` dictionary.

Field names are kept identical to the old dictionary keys so the switch is
mechanical. They will be renamed to English later, one area at a time.
Defaults match the initial values shown in the GUI.
"""
from dataclasses import dataclass


@dataclass
class PlotConfig:
    # Output
    plot_pdf: int = 1
    plot_png: int = 1
    plot_resolution: float = 300
    fig_width_cm: float = 18
    fig_height_cm: float = 10
    lang: str = 'en'  # 'en' or 'pt'

    # Curves
    wavelength: str = '280 nm'
    plot_grad: int = 1
    plot_cond: int = 1
    plot_frac: int = 1
    plot_frac_names: int = 1
    second_y_axes_dist: float = 50

    # Fractions
    gelFractions: str = '2,3,4,5'
    fraction_names_aut: str = 'y'  # 'y' = all fractions, 'n' = only gelFractions
    only_selected_frac_bars: int = 1
    emphasize_selected_frac_bars: int = 1
    marker_size: float = 8
    percBar_width: float = 0.8
    percBar_high: float = 0.2
    percBar_width_selec_frac: float = 0.8
    percBar_high_selec_frac: float = 0.2
    bar_all_inten: float = 0.5
    bar_selct_inten: float = 0.5
    label_frac_perc: float = 1.0
    label_frac_bar_dist: float = 0.2
    label_relative_position_perc: float = 0.75
    label_perc_center: float = 0.75

    # Title
    fonte_titulo: str = 'Arial'
    size_title: int = 12
    weight_title: str = 'bold'
    fontstyle_title: str = 'normal'
    distancia_titulo: float = 10

    # Graph text, legend and line
    fonte: str = 'Arial'
    size_font: int = 10
    weight_text: str = 'bold'
    legcol: int = 4
    size_font_leg: int = 8
    size_line: int = 1

    # Axis limits ('y' = automatic, 'n' = use the value below)
    x_min_aut: str = 'y'
    xmin: float = 3
    x_max_aut: str = 'y'
    xmax: float = 160
    y_min_aut: str = 'y'
    ymin: float = -0.2
    y_max_aut: str = 'y'
    ymax: float = 305
