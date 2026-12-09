import chroma_plot_gui
import plotting


def test_interface_lives_in_gui_module():
    # The window code is in chroma_plot_gui.py; plotting.py only reads and plots.
    assert callable(chroma_plot_gui.create_interface)
    assert callable(chroma_plot_gui.main)
    assert not hasattr(plotting, "create_interface")


def test_first_box_default_follows_280_220_254_then_lowest():
    # 280 first; if missing, 220; then 254; if none of them, the lowest wavelength;
    # with no wavelength at all (e.g. no folder chosen yet), the empty option "—".
    first_default_wavelength = chroma_plot_gui.first_default_wavelength
    assert first_default_wavelength(['220', '254', '280']) == '280'
    assert first_default_wavelength(['220', '254', '260']) == '220'
    assert first_default_wavelength(['254', '260']) == '254'
    assert first_default_wavelength(['300', '260']) == '260'
    assert first_default_wavelength([]) == chroma_plot_gui.NO_WAVELENGTH


def test_selected_wavelengths_ignores_the_empty_option_and_repeats():
    # "—" (no wavelength) in the second box means only the first one is plotted;
    # the same wavelength in both boxes is plotted once.
    selected_wavelengths = chroma_plot_gui.selected_wavelengths
    empty = chroma_plot_gui.NO_WAVELENGTH
    assert selected_wavelengths('280', empty) == ('280',)
    assert selected_wavelengths('280', '254') == ('280', '254')
    assert selected_wavelengths('280', '280') == ('280',)


def test_wavelength_missing_only_without_wavelength_and_without_all():
    # PLOT with both boxes on "—" and "All" off would make empty plots: warn instead.
    wavelength_missing = chroma_plot_gui.wavelength_missing
    assert wavelength_missing((), 0)
    assert not wavelength_missing((), 1)
    assert not wavelength_missing(('280',), 0)


def test_section_text_has_the_title_and_one_line_per_file():
    # Same format as the plot report; also used by the window about files that could not be read.
    assert chroma_plot_gui.section_text("Not read", [("a.txt", "bad file"), ("b.asc", "no data")]) == (
        "Not read\n"
        "  a.txt: bad file\n"
        "  b.asc: no data")


def test_report_text_lists_files_not_plotted_then_warnings():
    # The window at the end shows the errors first, then the warnings, one line each.
    failures = [("broken.txt", "no absorbance data")]
    warnings = [("Superdex 200.asc", "280 nm missing"), ("HiTrap.txt", "no conductivity data")]
    assert chroma_plot_gui.report_text(failures, warnings) == (
        "Not plotted\n"
        "  broken.txt: no absorbance data\n"
        "\n"
        "Warnings\n"
        "  Superdex 200.asc: 280 nm missing\n"
        "  HiTrap.txt: no conductivity data")


def test_report_text_leaves_out_empty_parts():
    # Only warnings: no "Not plotted" title; nothing at all: empty text (no window is opened).
    assert chroma_plot_gui.report_text([], [("a.txt", "no gradient data")]) == "Warnings\n  a.txt: no gradient data"
    assert chroma_plot_gui.report_text([], []) == ""
