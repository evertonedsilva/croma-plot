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


def test_folders_missing_unless_both_the_source_and_the_destination_were_chosen():
    # PLOT without choosing the two folders asks for them.
    folders_missing = chroma_plot_gui.folders_missing
    assert folders_missing(False, False)
    assert folders_missing(True, False)
    assert folders_missing(False, True)
    assert not folders_missing(True, True)


class FakeVariable:
    """Stands for a tkinter StringVar, which needs a window."""
    def __init__(self, value):
        self.value = value

    def set(self, value):
        self.value = value


def test_select_directory_sets_the_folder_and_says_it_was_chosen(monkeypatch):
    monkeypatch.setattr(chroma_plot_gui.filedialog, "askdirectory", lambda: "C:/runs")
    variable = FakeVariable("C:/")
    assert chroma_plot_gui.select_directory(variable) is True
    assert variable.value == "C:/runs"


def test_select_directory_canceled_keeps_the_folder_and_says_it_was_not_chosen(monkeypatch):
    # Canceling the dialog gives an empty text: the window must not read the folder again.
    monkeypatch.setattr(chroma_plot_gui.filedialog, "askdirectory", lambda: "")
    variable = FakeVariable("C:/")
    assert chroma_plot_gui.select_directory(variable) is False
    assert variable.value == "C:/"


def test_section_text_has_the_title_and_one_line_per_file():
    # Same format as the plot report; also used by the window about files that could not be read.
    assert chroma_plot_gui.section_text("Not read", [("a.txt", "bad file"), ("b.asc", "no data")]) == (
        "Not read\n"
        "  a.txt: bad file\n"
        "  b.asc: no data")


def test_folder_message_says_the_folder_has_no_txt_or_asc_files():
    assert chroma_plot_gui.folder_message([], 0) == "Empty folder: no .txt or .asc files found"


def test_folder_message_says_how_many_files_were_read():
    # The number helps to notice a wrong folder.
    assert chroma_plot_gui.folder_message([], 1) == "1 file was read successfully"
    assert chroma_plot_gui.folder_message([], 12) == "12 files were read successfully"


def test_folder_message_lists_the_files_that_could_not_be_read():
    assert chroma_plot_gui.folder_message([("c.txt", "bad file")], 3) == "Not read\n  c.txt: bad file"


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
