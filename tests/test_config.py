from dataclasses import fields

from config import PlotConfig


def test_plot_config_field_names_are_in_english():
    # Fields were renamed from Portuguese: the new names exist and the old ones are gone.
    names = {field.name for field in fields(PlotConfig)}
    assert {"font", "title_font", "title_distance", "selected_fractions", "selected_bar_opacity"} <= names
    assert not names & {"fonte", "fonte_titulo", "distancia_titulo", "gelFractions", "bar_selct_inten"}


def test_plot_config_has_one_size_for_the_categorical_labels_and_another_for_the_axis_numbers():
    # They were one field (tick_label_size): "Label Frac Size" also changed the numbers of the axes.
    cfg = PlotConfig(cat_label_size=5, tick_label_size=9)
    assert (cfg.cat_label_size, cfg.tick_label_size) == (5, 9)
    assert PlotConfig().cat_label_size == 8
    assert PlotConfig().tick_label_size == 8


def test_plot_config_x_unit_starts_empty_which_means_no_unit():
    # "" = no unit chosen: the plot has no unit, the same as "NaN".
    assert PlotConfig().x_unit == ""
    assert PlotConfig(x_unit="min").x_unit == "min"
    # The typed unit replaces the one of the files only when asked.
    assert PlotConfig().x_unit_override is False
    # The conversion starts off, with the values that the window shows.
    cfg = PlotConfig()
    assert cfg.convert_x_unit is False
    assert (cfg.convert_to_unit, cfg.conversion_factor) == ("min", 0.5)


def test_plot_config_y_axes_start_with_no_curve_and_the_suggested_unit():
    # The curves chosen for each y axis (column names) start empty: nothing changes until they are used.
    # An empty unit means the unit that the program found ("Correct All Yn Units To" off).
    cfg = PlotConfig()
    # The custom y axes start off: the plot is the one of today.
    assert cfg.custom_y_axes is False
    assert (cfg.y1_columns, cfg.y2_columns, cfg.y3_columns) == ((), (), ())
    assert (cfg.y1_unit, cfg.y2_unit, cfg.y3_unit) == ("", "", "")
    assert PlotConfig(y2_columns=("pH (pH)",), y2_unit="pH").y2_columns == ("pH (pH)",)
    # Each custom y axis starts numeric (lines); "cat" draws bars with names, like the fractions.
    assert (cfg.y1_type, cfg.y2_type, cfg.y3_type) == ("num", "num", "num")
    # The limits of each custom y axis start automatic (True), the min and the max apart.
    assert (cfg.y1_min_auto, cfg.y1_max_auto, cfg.y2_min_auto, cfg.y2_max_auto,
            cfg.y3_min_auto, cfg.y3_max_auto) == (True,) * 6


def test_plot_config_free_x_starts_off_with_no_column_for_the_x_axes():
    # The free x axis of the custom mode starts off: the custom plot is the one of today.
    cfg = PlotConfig()
    assert cfg.free_x is False
    # The column chosen for each x axis starts empty ("" = no column).
    assert (cfg.x1_column, cfg.x2_column, cfg.x3_column) == ("", "", "")
    assert PlotConfig(free_x=True, x2_column="Time (min)").x2_column == "Time (min)"


def test_plot_config_raw_col_names_starts_off():
    # "Use Raw Col Names" starts off: the standard plot keeps its translated texts and fixed units.
    assert PlotConfig().raw_col_names is False


def test_plot_config_has_wavelength_list_and_all_option():
    # The single 'wavelength' became a tuple, so more than one curve can be chosen;
    # all_wavelengths ("Plot All Found" in the GUI) starts off.
    cfg = PlotConfig()
    assert cfg.wavelengths == ('280',)
    assert cfg.all_wavelengths is False
    assert 'wavelength' not in {field.name for field in fields(PlotConfig)}
