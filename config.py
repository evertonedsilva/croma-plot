"""Plot settings. Defaults match the initial values shown in the GUI."""
from dataclasses import dataclass, field

from reader import ImportOptions


@dataclass
class PlotConfig:
    import_options: ImportOptions = ImportOptions()  # how the files are read

    # Output
    plot_pdf: bool = True
    plot_png: bool = True
    join_files: bool = False  # True = one plot with the curves of all the files (see join_files of plotting.py)
    plot_resolution: float = 300
    fig_width_cm: float = 17
    fig_height_cm: float = 10.5
    lang: str = 'en'  # 'en' or 'pt'

    # Unit of the x axis: the unit of the plot and the unit of the files with no unit. "" = no unit,
    # the same as "NaN": the curves in a unit are skipped
    x_unit: str = ""
    # Conversion: the files are in x_unit and are plotted in convert_to_unit, dividing the x axis by
    # the factor (a flow, e.g. 0.5 ml/min). A file already in convert_to_unit is not converted.
    convert_x_unit: bool = False
    convert_to_unit: str = "min"
    conversion_factor: float = 0.5

    # Curves
    wavelengths: tuple = ('280',)  # chosen wavelengths (nm)
    all_wavelengths: bool = True  # True = plot one UV curve for each wavelength, and the UV curves with none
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
    # The column of each x axis is not here: it is in the table of the folder, for each file (user_x1, user_x2,
    # user_x3). Used only with custom_y_axes.
    free_x: bool = False
    # The curves of each custom y axis are not here: they are in the table of the folder (user_y1, user_y2, user_y3).
    # How each curve is drawn is in the table too (user_data_type, user_draw_as).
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
    selected_fractions: str = '2,3,4,5'  # the plot takes the ones of each curve from the table (user_selected_fractions)
    fraction_names_auto: bool = True  # names of all the fractions
    frac_names_selected: bool = False  # names of the selected fractions, with their own format
    frac_marks_all: bool = True  # marks (bar, line or dots) of all the fractions
    frac_marks_selected: bool = False  # marks of the selected fractions, over the others
    # The marks and the names of the selected fractions ("Mark Selected Format" and "Name Selected Format").
    selected_draw_as: str = "bar"  # "bar", "line" or "point"
    # Each size is in points, or, with its ..._percent True, a part of the x interval of a fraction (0.5 = half of it).
    selected_bar_width: float = 0.8
    selected_bar_percent: bool = True
    selected_line_size: float = 1
    selected_line_percent: bool = False
    selected_dot_size: float = 3
    selected_dot_percent: bool = False
    selected_bar_height: float = 0.2
    selected_bar_opacity: float = 0.5
    selected_label_size: float = 8
    selected_label_size_ratio: float = 1.0
    selected_label_distance: float = 0.2
    selected_label_center: float = 0.4
    # The curves of text that are not fractions have their own options (TEXT VALUES): the names and the values of the
    # settings above that take the place of the ones of the fractions for them (see categorical_config of plotting.py).
    text_options: dict = field(default_factory=lambda: dict(
        fraction_names_auto=True, frac_names_selected=False, frac_marks_all=True, frac_marks_selected=False))

    # Categorical values: bars with names (the fractions, or a categorical custom axis)
    cat_label_size: float = 8  # largest size of the names
    cat_bar_width: float = 0.8
    cat_bar_height: float = 0.2
    cat_bar_opacity: float = 0.5
    cat_label_size_ratio: float = 1.0
    cat_label_distance: float = 0.2
    cat_label_height_offset: float = 0.75
    cat_label_center: float = 0.4 # from the start of the bar to the middle of the name, as a part of the x interval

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

    # Axis limits (True = automatic, False = use the value below)
    x_min_auto: bool = True
    xmin: float = 3
    x_max_auto: bool = True
    xmax: float = 160
    y_min_auto: bool = True
    ymin: float = -0.2
    y_max_auto: bool = True
    ymax: float = 305
