from dataclasses import fields

from config import PlotConfig


def test_plot_config_field_names_are_in_english():
    names = {field.name for field in fields(PlotConfig)}
    assert {"font", "title_font", "title_distance", "selected_fractions", "selected_bar_opacity"} <= names
    assert not names & {"fonte", "fonte_titulo", "distancia_titulo", "gelFractions", "bar_selct_inten"}
