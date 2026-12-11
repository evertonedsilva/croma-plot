from dataclasses import fields

from config import PlotConfig


def test_plot_config_field_names_are_in_english():
    # Fields were renamed from Portuguese: the new names exist and the old ones are gone.
    names = {field.name for field in fields(PlotConfig)}
    assert {"font", "title_font", "title_distance", "selected_fractions", "selected_bar_opacity"} <= names
    assert not names & {"fonte", "fonte_titulo", "distancia_titulo", "gelFractions", "bar_selct_inten"}


def test_plot_config_has_one_size_for_the_fraction_labels_and_another_for_the_axis_numbers():
    # They were one field (tick_label_size): "Label Frac Size" also changed the numbers of the axes.
    cfg = PlotConfig(fraction_label_size=5, tick_label_size=9)
    assert (cfg.fraction_label_size, cfg.tick_label_size) == (5, 9)
    assert PlotConfig().fraction_label_size == 8
    assert PlotConfig().tick_label_size == 8


def test_plot_config_x_unit_starts_empty_which_means_the_unit_of_the_files():
    # "" = no unit chosen: the unit comes from the files (and "NaN" for a file with no unit).
    assert PlotConfig().x_unit == ""
    assert PlotConfig(x_unit="min").x_unit == "min"
    # The typed unit replaces the one of the files only when asked.
    assert PlotConfig().x_unit_override == 0
    # The conversion starts off, with the values that the window shows.
    cfg = PlotConfig()
    assert (cfg.convert_x_unit, cfg.convert_to_unit, cfg.conversion_factor) == (0, "min", 0.5)


def test_plot_config_has_wavelength_list_and_all_option():
    # The single 'wavelength' became a tuple, so more than one curve can be chosen;
    # all_wavelengths ("All" in the GUI) starts off.
    cfg = PlotConfig()
    assert cfg.wavelengths == ('280',)
    assert cfg.all_wavelengths == 0
    assert 'wavelength' not in {field.name for field in fields(PlotConfig)}
