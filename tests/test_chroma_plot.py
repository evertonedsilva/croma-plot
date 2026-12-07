from chroma_plot import parse_selected_fractions


def test_parse_selected_fractions_splits_by_comma():
    assert parse_selected_fractions("10, 11") == ["10", "11"]
