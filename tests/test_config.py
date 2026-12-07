from dataclasses import fields

from config import PlotConfig


def test_plot_config_field_names_are_in_english():
    # Fields were renamed from Portuguese: the new names exist and the old ones are gone.
    names = {field.name for field in fields(PlotConfig)}
    assert {"font", "title_font", "title_distance", "selected_fractions", "selected_bar_opacity"} <= names
    assert not names & {"fonte", "fonte_titulo", "distancia_titulo", "gelFractions", "bar_selct_inten"}


def test_plot_config_has_wavelength_list_and_all_option():
    # The single 'wavelength' became a tuple, so more than one curve can be chosen;
    # all_wavelengths ("All" in the GUI) starts off.
    cfg = PlotConfig()
    assert cfg.wavelengths == ('280',)
    assert cfg.all_wavelengths == 0
    assert 'wavelength' not in {field.name for field in fields(PlotConfig)}
