"""Plot settings. Defaults match the initial values shown in the GUI."""
from dataclasses import dataclass


@dataclass
class PlotConfig:
    # Output
    plot_pdf: bool = True
    plot_png: bool = True
    plot_resolution: float = 300
    fig_width_cm: float = 17
    fig_height_cm: float = 10.5
    lang: str = 'en'  # 'en' or 'pt'

    # Unit of the x axis: the unit of the plot and the unit of the files with no unit. "" = no unit,
    # the same as "NaN": the curves in a unit are skipped
    x_unit: str = ""
    x_unit_override: bool = False  # True = x_unit replaces the unit that the files have (they are in x_unit)
    # Conversion: the files are in x_unit and are plotted in convert_to_unit, dividing the x axis by
    # the factor (a flow, e.g. 0.5 ml/min). A file already in convert_to_unit is not converted.
    convert_x_unit: bool = False
    convert_to_unit: str = "min"
    conversion_factor: float = 0.5

    # Curves
    wavelengths: tuple = ('280',)  # chosen wavelengths (nm)
    all_wavelengths: bool = False  # True = plot every wavelength of the file
    plot_grad: bool = True
    plot_cond: bool = True
    plot_frac: bool = True
    second_y_axis_distance: float = 50
    # True = the legend and the y axis of the absorbance, the conductivity and the gradient show the name and the
    # unit of the header of their columns, with no translation and no fixed unit. Used only with custom_y_axes off.
    raw_col_names: bool = False

    # Custom y axes: True = plot only the curves chosen for each y axis below; False = the plot of the options above.
    custom_y_axes: bool = False
    # Free x axis of the custom mode: True = any column can be x or y, and each y axis below is plotted against
    # the column chosen for the x axis of the same number (Y1 against X1...); False = the custom plot of today.
    # The column of each x axis is a name as read_unicorn_file gives it with all_x, e.g. "Time (min)";
    # "" = no column. Used only with custom_y_axes.
    free_x: bool = False
    x1_column: str = ""
    x2_column: str = ""
    x3_column: str = ""
    # Curves chosen by the user for each y axis (column names, e.g. "pH (pH)"), and the unit of the axis:
    # "" = the unit that the program found ("Correct All Yn Units To" off). Used only with custom_y_axes.
    y1_columns: tuple = ()
    y2_columns: tuple = ()
    y3_columns: tuple = ()
    y1_unit: str = ""
    y2_unit: str = ""
    y3_unit: str = ""
    # Type of each custom y axis: "num" = lines (like the wavelengths); "cat" = bars with names (like the
    # fractions). Used only with custom_y_axes.
    y1_type: str = "num"
    y2_type: str = "num"
    y3_type: str = "num"
    # Limits of each custom y axis, like the ones of the standard plot below (True = automatic,
    # False = use the value). Used only with custom_y_axes.
    y1_min_auto: bool = True
    y1_min: float = 0
    y1_max_auto: bool = True
    y1_max: float = 100
    y2_min_auto: bool = True
    y2_min: float = 0
    y2_max_auto: bool = True
    y2_max: float = 100
    y3_min_auto: bool = True
    y3_min: float = 0
    y3_max_auto: bool = True
    y3_max: float = 100

    # Fractions only
    plot_frac_names: bool = True  # names of the fractions; a categorical custom axis always shows its names
    selected_fractions: str = '2,3,4,5'
    fraction_names_auto: bool = True  # True = all fractions, False = only selected_fractions
    only_selected_frac_bars: bool = True
    emphasize_selected_frac_bars: bool = True
    selected_bar_width: float = 0.8
    selected_bar_height: float = 0.2
    selected_bar_opacity: float = 0.5

    # Categorical values: bars with names (the fractions, or a categorical custom axis)
    cat_label_size: float = 8  # largest size of the names
    cat_bar_width: float = 0.8
    cat_bar_height: float = 0.2
    cat_bar_opacity: float = 0.5
    cat_label_size_ratio: float = 1.0
    cat_label_distance: float = 0.2
    cat_label_height_offset: float = 0.75
    cat_label_center: float = 0.75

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
    line_width: float = 1

    # Axis limits (True = automatic, False = use the value below)
    x_min_auto: bool = True
    xmin: float = 3
    x_max_auto: bool = True
    xmax: float = 160
    y_min_auto: bool = True
    ymin: float = -0.2
    y_max_auto: bool = True
    ymax: float = 305
