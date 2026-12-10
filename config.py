"""Plot settings. Defaults match the initial values shown in the GUI."""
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

    # Unit of the x axis ("" = the one of the files, "NaN" for a file with no unit): when set, it is
    # the unit of the plot and the unit of the files with no unit
    x_unit: str = ""
    x_unit_override: int = 0  # 1 = x_unit replaces the unit that the files have (they are in x_unit)
    # Conversion: the files are in x_unit and are plotted in convert_to_unit, dividing the x axis by
    # the factor (a flow, e.g. 0.5 ml/min). A file already in convert_to_unit is not converted.
    convert_x_unit: int = 0
    convert_to_unit: str = "min"
    conversion_factor: float = 0.5

    # Curves
    wavelengths: tuple = ('280',)  # chosen wavelengths (nm)
    all_wavelengths: int = 0  # 1 = plot every wavelength of the file
    plot_grad: int = 1
    plot_cond: int = 1
    plot_frac: int = 1
    plot_frac_names: int = 1
    second_y_axis_distance: float = 50

    # Fractions
    selected_fractions: str = '2,3,4,5'
    fraction_names_auto: str = 'y'  # 'y' = all fractions, 'n' = only selected_fractions
    only_selected_frac_bars: int = 1
    emphasize_selected_frac_bars: int = 1
    fraction_label_size: float = 8  # largest size of the names of the fractions
    bar_width: float = 0.8
    bar_height: float = 0.2
    selected_bar_width: float = 0.8
    selected_bar_height: float = 0.2
    bar_opacity: float = 0.5
    selected_bar_opacity: float = 0.5
    label_size_ratio: float = 1.0
    label_bar_distance: float = 0.2
    label_height_offset: float = 0.75
    label_center: float = 0.75

    # Title
    title_font: str = 'Arial'
    title_size: int = 12
    title_weight: str = 'bold'
    title_style: str = 'normal'
    title_distance: float = 10

    # Graph text, legend and line
    font: str = 'Arial'
    font_size: int = 10
    tick_label_size: float = 8  # the numbers of the axes
    font_weight: str = 'bold'
    legend_columns: int = 4
    legend_font_size: int = 8
    line_width: int = 1

    # Axis limits ('y' = automatic, 'n' = use the value below)
    x_min_auto: str = 'y'
    xmin: float = 3
    x_max_auto: str = 'y'
    xmax: float = 160
    y_min_auto: str = 'y'
    ymin: float = -0.2
    y_max_auto: str = 'y'
    ymax: float = 305
