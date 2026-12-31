import reader
from reader import (read_export_file, scan_folder, find_elution_unit,
                    is_number, find_header_size, exclude_monotone_line,
                    clean_unit, new_column_names, drop_empty_columns)
import glob
import os
import re
import pandas as pd
import pytest

EXAMPLE_FILE = "examples/Desalting HiPrep.txt"
EXAMPLE_FILES = glob.glob("examples/*.txt") + glob.glob("examples/*.asc")
# The examples that have a 280 nm curve: not every file has one.
EXAMPLE_FILES_WITH_280 = [
    "examples/Desalting HiPrep.txt", "examples/Desalting HiPrep_2.txt", "examples/Superose.asc",
    "examples/HiLoad Sup 200.txt", "examples/HiTrap Chelating HP 5mL.txt", "examples/HisTrap 280&254nm.asc",
    "examples/Superdex 75 min.asc", "examples/Superdex 75.asc"]


def write_header_file(path, header_lines, rows):
    """File with the header lines and the data rows, cells separated by a tab."""
    lines = ["\t".join(line) for line in header_lines] + ["\t".join(row) for row in rows]
    path.write_text("\n".join(lines), encoding="latin-1")
    return path


@pytest.mark.parametrize("cell", ["-0,048302", "15.83", "1e-05", " 3 ", "0"])
def test_is_number_accepts_whole_cells_that_are_numbers(cell):
    # Decimal comma or point; spaces around the value (older exports) do not matter.
    assert is_number(cell)


@pytest.mark.parametrize("cell", ["UV 1_280", "ml", "mAU", "", '"3"', "nan", "inf", "1_0"])
def test_is_number_rejects_text_even_with_digits_and_empty_cells(cell):
    # "UV 1_280" has digits but is a curve name; an empty cell is not a number either.
    assert not is_number(cell)


def test_find_header_size_with_chromatogram_name_and_unit_lines():
    lines = [["Chrom.1", "Chrom.1"], ["UV 1_280", ""], ["ml", "mAU"], ["0,1", "2,5"], ["0,2", "2,6"]]
    assert find_header_size(lines) == 3


def test_find_header_size_ignores_numbers_in_the_first_line():
    # Older exports have numbers in line 1: the search for the data starts at line 2.
    lines = [["10", "", "10", ""], ["Run:10_UV1_280nm", "", "Run:10_Cond", ""], ["ml", " mAU", "ml", " mS/cm"],
             ["1,0", "10,0", "1,0", "15,1"]]
    assert find_header_size(lines) == 3


def test_find_header_size_with_only_fractions_uses_the_numeric_x_column():
    # The fraction names are text, but the x column (volume) is a number.
    lines = [["Chrom.1", "Chrom.1"], ["Fraction", ""], ["ml", "Fraction"], ["1,5", '"A1"'], ["2,5", '"A2"']]
    assert find_header_size(lines) == 3


def test_find_header_size_with_a_single_header_line_is_one():
    # Line 2 is already data: the header is only the first line.
    lines = [["UV 1_280 ml", "mAU"], ["0,1", "2,5"], ["0,2", "2,6"]]
    assert find_header_size(lines) == 1


def test_find_header_size_without_any_data_is_an_error():
    lines = [["Chrom.1", "Chrom.1"], ["UV 1_280", ""], ["ml", "mAU"]]
    with pytest.raises(ValueError, match=f"no data found in the first {reader.HEADER_SEARCH_LINES} lines"):
        find_header_size(lines)


def test_take_data_lines_gives_the_lines_after_the_header_with_their_line_numbers():
    lines = [["Chrom.1", "Chrom.1"], ["UV 1_280", ""], ["ml", "mAU"], ["0,1", "2,5"], ["0,2", "2,6"]]
    assert reader.take_data_lines(lines, 3) == [(4, ["0,1", "2,5"]), (5, ["0,2", "2,6"])]


def test_take_data_lines_stops_at_the_limit():
    lines = [["UV 1_280", ""], ["ml", "mAU"]] + [[f"{i},0", "1,0"] for i in range(30)]
    assert len(reader.take_data_lines(lines, 2)) == reader.DATA_CHECK_LINES


def test_take_data_lines_of_a_short_file_gives_the_lines_that_exist():
    # Only 12 lines of data: no error, the 12 are given.
    lines = [["UV 1_280", ""], ["ml", "mAU"]] + [[f"{i},0", "1,0"] for i in range(12)]
    assert len(reader.take_data_lines(lines, 2)) == 12


def test_take_data_lines_takes_the_lines_after_a_long_header():
    # The limit counts the lines after the header, not from the start of the file.
    lines = [[f"header {i}", ""] for i in range(19)] + [[f"{i},0", "1,0"] for i in range(30)]
    data_lines = reader.take_data_lines(lines, 19)
    assert len(data_lines) == reader.DATA_CHECK_LINES
    assert data_lines[0][0] == 20


def test_read_export_file_checks_the_data_lines_after_a_long_header(tmp_path):
    # Header of 19 lines: the 20 lines of data are the file lines 20 to 39, all of them looked at.
    header = [[f"header {i}", ""] for i in range(19)]
    rows = [[f"{i},0", "1,0"] for i in range(19)] + [["text", "1,0"]]
    path = write_header_file(tmp_path / "long_header.asc", header, rows)
    with pytest.raises(ValueError, match=r"invalid char \(line 39\)"):
        read_export_file(path)


def test_check_first_x_column_accepts_lines_that_start_with_a_number():
    reader.check_first_x_column([(4, ["0,1", "2,5"]), (5, [" 0.2", '"A1"'])])


def test_check_first_x_column_ignores_empty_lines():
    # The plot ignores them too: pandas skips blank lines.
    reader.check_first_x_column([(4, [""]), (5, ["0,1", "2,5"]), (6, ["", ""])])


def test_check_first_x_column_accepts_a_blank_first_cell_even_with_values_in_the_other_cells():
    # Only text in the x axis column proves the file is not an export; a blank cell does not.
    reader.check_first_x_column([(4, ["", "2,5"]), (5, [" ", "2,6", ""])])


def test_check_first_x_column_reports_the_line_that_does_not_start_with_a_number():
    # Not only the first line: the problem may be in the 12th.
    lines = [(number, [f"{number},0", "1,0"]) for number in range(4, 12)] + [(12, ["> (conj [1 2 3])", ""])]
    with pytest.raises(ValueError, match=r"invalid char \(line 12\)"):
        reader.check_first_x_column(lines)


def test_read_export_file_rejects_a_file_that_is_not_a_chromatography_export():
    # A text file with notes: it has a line with a number, but the first column is not numeric.
    with pytest.raises(ValueError, match=r"invalid char \(line \d+\)"):
        read_export_file("fail examples/Invalid file.txt")


def test_exclude_monotone_line_gives_the_index_of_the_line_with_the_same_word_repeated():
    header = [["Chrom.1", "", "Chrom.1", ""], ["UV 1_280", "", "Cond", ""], ["ml", "mAU", "ml", "mS/cm"]]
    assert exclude_monotone_line(header) == [0]


def test_exclude_monotone_line_ignores_a_line_with_a_single_word():
    # A file with one curve: the only word of the line is not a repetition.
    header = [["Chrom.1", "", ""], ["UV 1_280", "", ""], ["ml", "mAU", ""]]
    assert exclude_monotone_line(header) == []


def test_exclude_monotone_line_ignores_a_line_with_different_words():
    header = [["10", "", "Chrom.1", ""], ["UV 1_280", "", "Cond", ""], ["ml", "mAU", "ml", "mS/cm"]]
    assert exclude_monotone_line(header) == []


def test_exclude_monotone_line_stops_at_the_first_line_that_is_not_monotone():
    header = [["A", "A"], ["B", "C"], ["D", "D"], ["ml", "mAU"]]
    assert exclude_monotone_line(header) == [0]


def test_exclude_monotone_line_never_takes_the_last_header_line():
    assert exclude_monotone_line([["ml", "ml"]]) == []


@pytest.mark.parametrize("text, expected", [
    ("(_ml)*", "ml"),       # parentheses, "_" and "*" at the ends are removed
    (" mAU", "mAU"),
    ("(Fractions)", "Fractions"),
    ("mS/cm", "mS/cm"),     # special characters inside the unit stay
    ("%B", "%B"),
    ("µS/cm", "µS/cm"),
])
def test_clean_unit_removes_only_the_special_characters_at_the_ends(text, expected):
    assert clean_unit(text) == expected


def test_new_column_names_join_the_cells_and_the_value_column_takes_the_name_before_it():
    # Each column is a tuple with a cell per header line; a blank cell is an empty text.
    columns = [("UV 1_280", "ml"), ("", "mAU")]
    assert new_column_names(columns) == ["UV 1_280 (ml)", "UV 1_280 (mAU)"]


def test_new_column_names_with_a_single_cell_take_the_unit_from_its_end():
    assert new_column_names([("UV 1_280 (_ml)*",)]) == ["UV 1_280 (ml)"]


def test_new_column_names_of_a_column_with_data_and_no_header_is_untitled():
    # An x axis column with no name and no unit: "Untitled (NaN)".
    columns = [("UV 1_280", "ml"), ("", "mAU"),
               ("", "")]
    assert new_column_names(columns) == ["UV 1_280 (ml)", "UV 1_280 (mAU)", "Untitled (NaN)"]


def test_new_column_names_of_several_untitled_columns_are_all_different():
    # Equal names would make df[name] give several columns.
    columns = [("UV 1_280", "ml"), ("", "mAU"),
               ("", ""), ("", "")]
    assert new_column_names(columns) == ["UV 1_280 (ml)", "UV 1_280 (mAU)", "Untitled (NaN)", "Untitled 2 (NaN)"]


@pytest.mark.parametrize("text, expected", [
    ("corrida1CV091226", "CV"),      # glued to digits
    ("corrida1MIN", "MIN"),          # as written in the text
    ("minutes", "minutes"),
    ("corrida1minuto", "minuto"),
    ("volume", "volume"),
])
def test_find_unit_in_vocabulary_finds_an_entry_with_no_letter_next_to_it(text, expected):
    assert reader.find_unit_in_vocabulary(text) == expected


@pytest.mark.parametrize("text", ["minimum", "admin", "html", "H2O", "10s", "Fraction", "1_280"])
def test_find_unit_in_vocabulary_ignores_entries_glued_to_letters_and_single_letters(text):
    # "min" in "minimum" and "ml" in "html" are not units; single letters are not in the vocabulary.
    assert reader.find_unit_in_vocabulary(text) is None


@pytest.mark.parametrize("words, expected", [
    (["UV", "1_280", "ml"], ("UV 1_280", "ml")),
    (["Elution", "CV"], ("Elution", "CV")),
    (["Time", "bar"], ("Time", "bar")),                  # exactly 3 characters is accepted
    (["Time", "s"], ("Time", "s")),                      # a single letter is accepted
    (["Velocity", "m/s^2"], ("Velocity", "m/s^2")),      # with "/" or "^": any length
    (["UV", "1_280", "(_ml)*"], ("UV 1_280", "ml")),     # special characters at the ends are cleaned
    (["Elution", "minutes"], ("Elution", "minutes")),    # the whole last word is the entry
    (["column", "volume"], ("column", "volume")),
    (["ml"], ("", "ml")),                                # only the unit: no name
])
def test_split_x_name_and_unit_takes_the_last_word_as_the_unit_when_it_is_one(words, expected):
    assert reader.split_x_name_and_unit(words) == expected


@pytest.mark.parametrize("words, expected", [
    # The unit is inside a longer word: it stays in the name; only a unit that is the whole word leaves it.
    (["Proteina", "X", "corrida1CV091226"], ("Proteina X corrida1CV091226", "CV")),
    (["corrida1CV091226"], ("corrida1CV091226", "CV")),
    (["Proteina", "X", "CV"], ("Proteina X", "CV")),
])
def test_split_x_name_and_unit_keeps_in_the_name_a_unit_found_inside_a_word(words, expected):
    assert reader.split_x_name_and_unit(words) == expected


@pytest.mark.parametrize("words", [
    ["Run:10_UV1_280nm"],        # long and not in the vocabulary
    ["UV", "1_280"],
    ["Cond"],                    # 4 characters: a name, not a unit
    ["UV", "10"],                # only digits is never a unit
    ["UV", "()"],                # nothing left after cleaning
])
def test_split_x_name_and_unit_without_a_unit_uses_nan_and_keeps_all_the_words_in_the_name(words):
    # "NaN" is the text that means "no unit": the x axis label of the plot then shows no unit ("Elution").
    assert reader.NO_UNIT == "NaN"
    assert reader.split_x_name_and_unit(words) == (" ".join(words), "NaN")


def test_new_column_names_a_value_column_with_no_header_only_has_the_name_of_the_x_column():
    # A file without the units line: the value columns have a blank header, no unit to show.
    columns = [("UV 1_280", "ml"), ("", "")]
    assert new_column_names(columns) == ["UV 1_280 (ml)", "UV 1_280"]


def test_split_x_name_and_unit_without_a_unit_uses_the_default_unit_it_is_given():
    assert reader.split_x_name_and_unit(["Run:10_UV1_280nm"], "min") == ("Run:10_UV1_280nm", "min")
    # A unit that is found is not replaced by the default.
    assert reader.split_x_name_and_unit(["UV", "1_280", "ml"], "min") == ("UV 1_280", "ml")


def test_new_column_names_with_full_names_keep_the_word_of_the_unit_in_the_name_of_the_x_column():
    # The unit found stays in the unit, and its word stays in the name; the value column takes that name.
    columns = [("UV 1_280", "ml"), ("", "mAU")]
    assert new_column_names(columns, full_names=True) == ["UV 1_280 ml (ml)", "UV 1_280 ml (mAU)"]


def test_new_column_names_with_full_names_leave_a_value_column_with_a_name_of_its_own_as_it_is():
    columns = [("UV 1_280", "ml"), ("UV 1_280", "mAU")]
    assert new_column_names(columns, full_names=True) == ["UV 1_280 ml (ml)", "UV 1_280 (mAU)"]


def test_new_column_names_with_full_names_have_the_same_special_cases_as_without_them():
    # A column with no name and no unit is "Untitled (NaN)".
    assert new_column_names([("min", "min"), ("", "mAU")], full_names=True) == ["min min (min)", "min min (mAU)"]
    assert new_column_names([("Sample", ""), ("", "")], full_names=True) == ["Sample (NaN)", "Sample"]
    assert new_column_names([("", ""), ("", "")], full_names=True) == ["Untitled (NaN)", "Untitled 2 (NaN)"]


def test_read_export_file_with_full_names_names_a_file_with_only_the_units_line_as_without_them():
    # The x axis columns have only the unit ("ml"): with no name of their own, they are "Untitled", as in the reading
    # without full names, so the names do not repeat.
    path = "examples/Superdex only unit.asc"
    expected = ["Untitled (ml)", "Fraction", "Untitled 2 (ml)", "Untitled (mAU)", "Untitled 3 (ml)", "Untitled 2 (mAU)"]
    assert list(read_export_file(path).columns) == expected
    assert new_column_names(reader.read_columns_and_text(path)[0], full_names=True) == expected


def test_read_export_file_with_column_ids_names_the_columns_by_their_letters(tmp_path):
    # As the column_id of the tables of scan_folder, so the plot finds the columns by it.
    path = write_header_file(tmp_path / "a.asc", [["UV 1_280", "", "Cond", ""], ["ml", "mAU", "ml", "mS/cm"]],
                             [["1,0", "10,0", "1,0", "5,0"]])
    assert list(read_export_file(path, column_ids=True).columns) == ["A", "B", "C", "D"]
    assert reader.curves_of(scan_folder(tmp_path)[3])["column_id"].tolist() == ["B", "D"]


def test_read_export_file_converts_the_commas_of_a_long_column_that_starts_with_whole_numbers(tmp_path):
    # So many lines that pandas would read the file in parts, the first one with only whole numbers in the 2nd column.
    path = write_header_file(tmp_path / "a.asc", [["Conc", ""], ["ml", "%"]],
                             [["1,5", "0"]] * 70000 + [["1,5", "0,5"]] * 70000)
    values = read_export_file(path, column_ids=True)["B"]
    assert pd.api.types.is_numeric_dtype(values)
    assert values.sum() == 35000


def test_new_column_names_without_the_units_line_use_the_default_unit_it_is_given():
    columns = [("Run:10_UV1_280nm",), ("",), ("Run:10_Cond",), ("",)]
    assert new_column_names(columns, "min") == [
        "Run:10_UV1_280nm (min)", "Run:10_UV1_280nm", "Run:10_Cond (min)", "Run:10_Cond"]


def test_new_column_names_without_the_units_line_use_nan_for_the_x_axis():
    columns = [("Run:10_UV1_280nm",), ("",), ("Run:10_Cond",), ("",)]
    assert new_column_names(columns) == ["Run:10_UV1_280nm (NaN)", "Run:10_UV1_280nm", "Run:10_Cond (NaN)", "Run:10_Cond"]


def test_new_column_names_a_value_column_that_repeats_the_name_of_the_x_column_has_no_unit():
    # With only one header line, pandas gives a repeated name a ".1" at the end ("UV 1_280.1").
    # No unit: the name alone, so it is different from the x axis column ("UV 1_280 (NaN)").
    columns = [("UV 1_280",), ("UV 1_280.1",), ("Cond",), ("Cond.1",)]
    assert new_column_names(columns) == ["UV 1_280 (NaN)", "UV 1_280", "Cond (NaN)", "Cond"]


def test_new_column_names_a_fraction_column_that_repeats_the_name_of_the_x_column_has_no_unit():
    # A fraction is a column like the others, with no unit.
    columns = [("Fraction",), ("Fraction.1",)]
    assert new_column_names(columns) == ["Fraction (NaN)", "Fraction"]


def test_new_column_names_the_letter_after_conc_is_part_of_the_name_not_a_unit():
    # "Conc B" is the buffer B: its letter is not a unit, so the column has no unit.
    x_axis = ("Cond", "ml")
    assert new_column_names([x_axis, ("Conc B",)]) == ["Cond (ml)", "Conc B"]
    assert new_column_names([x_axis, ("conc a",)]) == ["Cond (ml)", "conc a"]
    # A unit written after it is the unit, and the units line is always the unit.
    assert new_column_names([x_axis, ("Conc B %",)]) == ["Cond (ml)", "Conc B (%)"]
    assert new_column_names([("Conc B", "ml"), ("Conc B", "%")]) == ["Conc B (ml)", "Conc B (%)"]
    # With the name of the run before "Conc": still part of the name.
    assert new_column_names([x_axis, ("Run:10_Conc B",)]) == ["Cond (ml)", "Run:10_Conc B"]
    # Only after "Conc": a letter after another name is still a unit.
    assert new_column_names([x_axis, ("Sample B",)]) == ["Cond (ml)", "Sample (B)"]


def test_new_column_names_a_value_column_with_a_last_word_that_is_not_a_unit_has_no_unit():
    # "Text" is not accepted as a unit (see is_accepted_unit): it stays in the name, and there is no unit.
    columns = [("Run Log", "ml"), ("Run Log Text",)]
    assert new_column_names(columns) == ["Run Log (ml)", "Run Log Text"]
    # A short last word, or one with "/", is a unit.
    assert new_column_names([("Cond", "ml"), ("", "mS/cm")]) == ["Cond (ml)", "Cond (mS/cm)"]


def test_read_export_file_with_a_single_header_line_of_names_finds_the_curves(tmp_path):
    # The header is only "UV 1_280 UV 1_280 Cond Cond": no units line, each column with its name.
    path = write_header_file(tmp_path / "names_only.asc", [["UV 1_280", "UV 1_280", "Cond", "Cond"]],
                             [["1,0", "10,0", "1,0", "15,1"], ["2,0", "20,0", "2,0", "15,2"]])
    columns = read_export_file(path).columns
    assert list(columns) == ["UV 1_280 (NaN)", "UV 1_280", "Cond (NaN)", "Cond"]


def test_read_export_file_without_the_units_line_finds_the_curves(tmp_path):
    # Old format with no units line: the curves were not found (the last word of the name was the unit).
    path = write_header_file(tmp_path / "no_units.asc",
                             [["10", "", "10", ""], ["Run:10_UV1_280nm", "", "Run:10_Cond", ""]],
                             [["1,0", "10,0", "1,0", "15,1"], ["2,0", "20,0", "2,0", "15,2"]])
    columns = read_export_file(path).columns
    assert list(columns) == ["Run:10_UV1_280nm (NaN)", "Run:10_UV1_280nm", "Run:10_Cond (NaN)", "Run:10_Cond"]


def test_new_column_names_an_x_column_with_only_the_unit_does_not_take_the_name_before_it():
    # Only the value columns (2nd, 4th...) take a name. The 3rd column is an x axis: it has no name
    # of its own, and the name of the curve before it was already used by the 2nd column.
    columns = [("UV 1_280", "ml"), ("", "mAU"),
               ("", "ml"), ("", "mS/cm")]
    assert new_column_names(columns) == ["UV 1_280 (ml)", "UV 1_280 (mAU)", "Untitled (ml)", "Untitled (mS/cm)"]


def test_new_column_names_a_value_column_after_an_untitled_x_column_has_no_name_to_take():
    columns = [("", ""), ("", "mAU")]
    assert new_column_names(columns) == ["Untitled (NaN)", "Untitled (mAU)"]


def test_new_column_names_of_untitled_columns_with_the_same_unit_are_all_different():
    blank = ("", "")
    columns = [blank, ("", "mAU"), blank, ("", "mAU")]
    assert new_column_names(columns) == ["Untitled (NaN)", "Untitled (mAU)", "Untitled 2 (NaN)", "Untitled 2 (mAU)"]


@pytest.mark.parametrize("position, letter", [(0, "A"), (1, "B"), (25, "Z"), (26, "AA"), (27, "AB"), (701, "ZZ"), (702, "AAA")])
def test_column_letter_is_the_letter_of_the_position_as_in_a_spreadsheet(position, letter):
    assert reader.column_letter(position) == letter


@pytest.mark.parametrize("header", [("UV 1_280", "ml"), ("Run:10_UV1_280nm",), ("CV", "CV"), ("Volume", "ml")])
def test_new_column_names_with_all_x_name_the_first_column_as_without_it(header):
    # The first column is an x axis column already: all_x changes nothing in it.
    assert new_column_names([header], "min", all_x=True) == new_column_names([header], "min")


def test_new_column_names_with_all_x_name_every_column_by_the_rule_of_the_x_axis():
    # The 2nd column would be a value column: its unit line word "absorbância" would be the unit.
    # By the rule of the x axis it is not a known unit, so it stays in the name and the default unit comes.
    columns = [("Time", "min"), ("UV", "absorbância"), ("Cond", "mS/cm"), ("Sample Text",)]
    assert new_column_names(columns, "ml", all_x=True) == [
        "Time (min)", "UV absorbância (ml)", "Cond (mS/cm)", "Sample Text (ml)"]


def test_new_column_names_with_all_x_a_column_with_no_name_is_col_and_its_letter():
    # It does not take the name of the column before it.
    columns = [("Time", "min"), ("", ""), ("", "mS/cm")]
    assert new_column_names(columns, all_x=True) == ["Time (min)", "Col B (NaN)", "Col C (mS/cm)"]


def test_new_column_names_with_all_x_the_names_that_repeat_get_the_letter_of_their_column():
    # Every column with the repeated name gets the letter, before the unit; a name that does not repeat stays.
    columns = [("UV 1_280",), ("UV 1_280",), ("Cond",), ("Cond",), ("Time", "min")]
    assert new_column_names(columns, "ml", all_x=True) == [
        "UV 1_280 - Col A (ml)", "UV 1_280 - Col B (ml)", "Cond - Col C (ml)", "Cond - Col D (ml)", "Time (min)"]


def test_read_export_file_a_curve_without_name_does_not_take_the_name_of_the_curve_before(tmp_path):
    # The 2nd curve has no name and no x unit; only its value column has a unit ("mS/cm").
    path = write_header_file(tmp_path / "anonymous_curve.asc",
                             [["UV 1_280", "", "", ""], ["ml", "mAU", "", "mS/cm"]],
                             [["1,0", "2,0", "1,0", "3,0"], ["2,0", "2,5", "2,0", "3,5"]])
    assert list(read_export_file(path).columns) == [
        "UV 1_280 (ml)", "UV 1_280 (mAU)", "Untitled (NaN)", "Untitled (mS/cm)"]


def test_read_export_file_names_a_column_with_data_and_no_header_untitled(tmp_path):
    path = write_header_file(tmp_path / "untitled.asc", [["UV 1_280", "", ""], ["ml", "mAU", ""]],
                             [["1,0", "2,0", "3,0"], ["2,0", "2,5", "3,5"]])
    assert list(read_export_file(path).columns) == ["UV 1_280 (ml)", "UV 1_280 (mAU)", "Untitled (NaN)"]


def test_header_columns_gives_the_cells_of_each_column_trimmed():
    header = [["Chrom.1", "", "Chrom.1"], ["UV 1_280", "", "Cond"], ["ml", " mAU", "ml"]]
    assert reader.header_columns(header, 3) == [("Chrom.1", "UV 1_280", "ml"), ("", "", "mAU"), ("Chrom.1", "Cond", "ml")]


def test_header_columns_follows_the_width_of_the_data():
    # A header with fewer cells than the data: the missing cells are blank. With more, the extra ones are left out.
    header = [["UV 1_280", ""], ["ml", "mAU"]]
    assert reader.header_columns(header, 3) == [("UV 1_280", "ml"), ("", "mAU"), ("", "")]
    assert reader.header_columns(header, 1) == [("UV 1_280", "ml")]


def test_new_column_names_keeps_a_header_text_that_has_the_word_unnamed():
    # "Unnamed" was the name that pandas gave to blank cells; now a blank cell is an empty text.
    assert new_column_names([("Unnamed run", "ml"), ("", "mAU")]) == ["Unnamed run (ml)", "Unnamed run (mAU)"]


def test_read_export_file_with_data_wider_than_the_header_keeps_the_x_axis_values(tmp_path):
    # Without the right care, pandas takes the first column as the index and moves the values over.
    path = write_header_file(tmp_path / "wide.asc", [["UV 1_280", ""], ["ml", "mAU"]],
                             [["1,0", "10,0", ""], ["2,0", "20,0", ""], ["3,0", "30,0", ""]])
    df = read_export_file(path)
    assert list(df.columns) == ["UV 1_280 (ml)", "UV 1_280 (mAU)"]
    assert df["UV 1_280 (ml)"].tolist() == [1.0, 2.0, 3.0]
    assert df["UV 1_280 (mAU)"].tolist() == [10.0, 20.0, 30.0]
    assert list(df.index) == [0, 1, 2]


def test_read_export_file_with_a_later_data_line_wider_than_the_first_is_read(tmp_path):
    # Used to stop with a ParserError: the width came from the first line of data.
    header = [["UV 1_280", "", ""], ["ml", "mAU", ""]]
    rows = [[f"{i},0", f"{i * 10},0", ""] for i in range(1, 6)] + [["6,0", "60,0", "", "99,0"]]
    path = write_header_file(tmp_path / "ragged.asc", header, rows)
    df = read_export_file(path)
    # The empty column before the one with 99 is not at the end, so it is kept too (see drop_empty_columns).
    assert list(df.columns) == ["UV 1_280 (ml)", "UV 1_280 (mAU)", "Untitled (NaN)", "Untitled 2 (NaN)"]
    assert len(df) == 6
    assert df["UV 1_280 (mAU)"].tolist() == [10.0, 20.0, 30.0, 40.0, 50.0, 60.0]
    assert df["Untitled 2 (NaN)"].iloc[-1] == 99.0


def test_drop_empty_columns_drops_the_column_with_no_header_and_no_data():
    data = pd.DataFrame({0: [1, 2], 1: [None, None]})
    columns = [("UV 1_280", "ml"), ("", "")]

    data, columns = drop_empty_columns(data, columns)

    assert list(data.columns) == [0]
    assert columns == [("UV 1_280", "ml")]


def test_drop_empty_columns_keeps_the_column_with_no_header_but_with_data():
    data = pd.DataFrame({0: [1, 2], 1: [3, 4]})
    columns = [("UV 1_280", "ml"), ("", "")]

    data, columns = drop_empty_columns(data, columns)

    assert list(data.columns) == [0, 1]


def test_drop_empty_columns_keeps_the_column_with_no_header_and_no_data_in_the_middle():
    # Only the ones at the end are dropped: the reading of only the header (see read_columns_and_text) cannot see
    # the data, and it keeps the ones in the middle too, so both readings have the same pairs.
    data = pd.DataFrame({0: [1, 2], 1: [None, None], 2: [3, 4]})
    columns = [("UV 1_280", "ml"), ("", ""), ("", "mAU")]

    data, columns = drop_empty_columns(data, columns)

    assert list(data.columns) == [0, 1, 2]


def test_column_names_join_the_header_lines_and_end_with_the_unit(tmp_path):
    # The repeated "Chrom.1" line is left out, the value columns take the name of the column before
    # them, and the empty column that the tab at the end of every line creates is dropped.
    path = write_header_file(
        tmp_path / "names.asc",
        [["Chrom.1", "", "Chrom.1", "", ""], ["UV 1_280", "", "Cond", "", ""], ["ml", "mAU", "ml", "mS/cm", ""]],
        [["1,0", "2,0", "1,0", "3,0", ""], ["2,0", "2,5", "2,0", "3,5", ""]])
    assert list(read_export_file(path).columns) == ["UV 1_280 (ml)", "UV 1_280 (mAU)", "Cond (ml)", "Cond (mS/cm)"]


def test_column_names_of_a_column_with_only_the_unit_take_the_name_of_the_previous_one(tmp_path):
    path = write_header_file(tmp_path / "log.asc", [["Run Log", ""], ["ml", "mAU"]], [["1,5", '"x"']])
    assert list(read_export_file(path).columns) == ["Run Log (ml)", "Run Log (mAU)"]


def test_column_names_a_word_on_the_units_line_of_a_value_column_that_is_not_a_unit_is_its_name(tmp_path):
    # The units line is not special: a word there that is not a unit ("Logbook") is the name of the column.
    path = write_header_file(tmp_path / "log.asc", [["Run Log", ""], ["ml", "Logbook"]], [["1,5", '"x"']])
    assert list(read_export_file(path).columns) == ["Run Log (ml)", "Logbook"]


def test_new_column_names_a_long_word_that_is_not_a_unit_is_the_name_on_any_line():
    # "absorbância" is not a unit, on the units line (the last cell) or on the name line.
    assert new_column_names([("UV 1_280", "ml"), ("", "absorbância")]) == ["UV 1_280 (ml)", "absorbância"]
    assert new_column_names([("UV 1_280", "ml"), ("UV absorbância",)]) == ["UV 1_280 (ml)", "UV absorbância"]
    assert new_column_names([("UV 1_280", "ml"), ("UV absorbância", "")]) == ["UV 1_280 (ml)", "UV absorbância"]


def test_new_column_names_accept_letters_with_a_dot_between_them_as_a_unit():
    # "mg.mL" is a unit; "v1.2", with digits, is not.
    assert new_column_names([("Conc", "ml"), ("", "mg.mL")]) == ["Conc (ml)", "Conc (mg.mL)"]
    assert new_column_names([("Conc", "ml"), ("Sample v1.2",)]) == ["Conc (ml)", "Sample v1.2"]


def test_new_column_names_find_a_unit_inside_the_last_word_of_a_value_column_too():
    # As in an x axis column: the unit found inside the word ("CV") stays in the name.
    assert new_column_names([("Time", "min"), ("corrida1CV091226",)]) == ["Time (min)", "corrida1CV091226 (CV)"]


def test_read_export_file_gives_no_unit_to_a_fraction(tmp_path):
    # "Fraction" on the units line is not a unit: the column only repeats the name of the x axis column.
    path = write_header_file(tmp_path / "fraction.asc", [["Fraction", ""], ["ml", "Fraction"]], [["1,5", '"A1"']])
    assert list(read_export_file(path).columns) == ["Fraction (ml)", "Fraction"]


def test_file_without_the_units_line_keeps_every_data_row(tmp_path):
    # Without the units line, the first data row used to be read as the units and lost.
    header = [["10", "", "10", ""], ["Run:10_UV1_280nm", "", "Run:10_Cond", ""]]
    rows = [[f"{i},0", f"{i * 10},0", f"{i},0", f"15,{i}"] for i in range(1, 11)]
    path = write_header_file(tmp_path / "no_units.asc", header, rows)

    assert len(read_export_file(path)) == 10


def test_file_with_only_the_first_line_as_header_is_read(tmp_path):
    # One header line: each cell has the name and the unit at the end, e.g. "UV 1_280 (_ml)*".
    rows = [[f"{i},5", f"{i * 10},5"] for i in range(1, 11)]
    path = write_header_file(tmp_path / "one_line_header.asc", [["UV 1_280 (_ml)*", "UV 1_280 (_mAU)*"]], rows)

    df = read_export_file(path)

    assert list(df.columns) == ["UV 1_280 (ml)", "UV 1_280 (mAU)"]
    assert len(df) == 10
    assert df.iloc[0, 0] == pytest.approx(1.5)


def test_file_with_one_curve_keeps_the_chromatogram_name_in_the_column_names():
    # With one curve the first line has a single "Chrom.1", which is not a repetition: it stays.
    columns = read_export_file("examples/Superdex 75.asc").columns
    assert list(columns) == ["Chrom.1 UV 1_280 (ml)", "Chrom.1 UV 1_280 (mAU)"]


def test_file_with_many_curves_leaves_the_repeated_chromatogram_name_out_of_the_column_names():
    columns = read_export_file(EXAMPLE_FILE).columns
    assert not [column for column in columns if "Chrom.1" in column]


def test_example_files_are_found():
    # Without files, the parametrized tests would silently run zero times.
    assert len(EXAMPLE_FILES) > 0


def test_column_names_of_example_file():
    # Not every file has fractions or conductivity; here we only check
    # the "name (unit)" format on the example file; the fractions have no unit.
    df = read_export_file(EXAMPLE_FILE)
    assert "UV 1_280 (ml)" in df.columns
    assert "UV 1_280 (mAU)" in df.columns
    assert "Fraction" in df.columns


def test_values_of_example_file():
    df = read_export_file(EXAMPLE_FILE)
    first_row = df.iloc[0]
    assert len(df) == 5331
    assert first_row["UV 1_280 (ml)"] == pytest.approx(-0.473063)
    assert first_row["UV 1_280 (mAU)"] == pytest.approx(-0.023458)
    assert first_row["Cond (mS/cm)"] == pytest.approx(16.00425)

@pytest.mark.parametrize("path", EXAMPLE_FILES_WITH_280)
def test_the_280_nm_curve_is_found_in_the_examples_that_have_it(path):
    # The table of the folder has the 280 nm curve of the file.
    assert len(read_export_file(path)) > 0
    curves = reader.curves_of(scan_folder(os.path.dirname(path))[3])
    assert "280" in reader.table_wavelengths(curves[curves["file"] == os.path.basename(path)])


@pytest.mark.parametrize("column, expected", [
    ("UV 1_280 (mAU)", ("UV 1_280", "mAU")),
    ("UV 1_280 - Col B (ml)", ("UV 1_280 - Col B", "ml")),
    ("Untitled 2 (mAU)", ("Untitled 2", "mAU")),   # the number of a repeated "Untitled" stays in the name
    ("Run:10_UV1_280nm", ("Run:10_UV1_280nm", "NaN")),   # no unit
    ("Buffer 7.5", ("Buffer 7.5", "NaN")),   # the number at the end stays in the name
])
def test_split_column_name_gives_the_name_and_the_unit_of_a_column(column, expected):
    assert reader.split_column_name(column) == expected


def test_example_file_has_all_curve_columns():
    # The columns of the conductivity, the gradient and the fractions (which have no unit).
    df = read_export_file(EXAMPLE_FILE)
    for column in [
        "Cond (ml)", "Cond (mS/cm)",
        "Conc B (ml)", "Conc B (%)",
        "Fraction (ml)", "Fraction",
    ]:
        assert column in df.columns


def write_uv_file(path, names):
    """Small old-format file with one absorbance curve per name, e.g. "UV1_280nm"."""
    header = "\t\t".join(f"Run:10_{name}" for name in names) + "\t"
    units = "\t".join("ml\t mAU" for _ in names)
    rows = ["\t".join(f"{i},0\t{i * 10},0" for _ in names) for i in range(5)]
    path.write_text("\n".join(["10\t" * len(names) * 2, header, units] + rows), encoding="latin-1")


def test_scan_folder_joins_every_file_and_skips_bad_ones(tmp_path):
    # The boxes of the window list the wavelengths of all files in the folder.
    write_uv_file(tmp_path / "a.asc", ["UV1_280nm"])
    write_uv_file(tmp_path / "b.asc", ["UV1_280nm", "UV2_254nm"])
    (tmp_path / "c.txt").write_text("not a chromatography file")
    (tmp_path / "notes.doc").write_text("ignored: not .txt or .asc")
    curves = reader.curves_of(scan_folder(tmp_path)[3])
    assert reader.table_wavelengths(curves) == ["254", "280"]


def test_table_wavelengths_gives_the_uv_wavelengths_once_sorted_by_number():
    rows = [("a.asc", "UV 1_1000", "UV 1_1000", "mAU", "mAU", "UV 1_1000", "B", "UV", "1000", "ml", True),
            ("a.asc", "UV 1_280", "UV 1_280", "mAU", "mAU", "UV 1_280", "D", "UV", "280", "ml", True),
            ("a.asc", "UV 2_280", "UV 2_280", "mAU", "mAU", "UV 2_280", "F", "UV", "280", "ml", True),
            ("a.asc", "Cond", "Cond", "mS/cm", "mS/cm", "Cond", "H", "Cond", "", "ml", True)]
    assert reader.table_wavelengths(reader.make_table(rows, ["name_curve", "unit"])) == ["280", "1000"]


def test_table_wavelengths_leaves_out_the_uv_with_no_wavelength():
    rows = [("a.asc", "UV 1_280", "UV 1_280", "mAU", "mAU", "UV 1_280", "B", "UV", "280", "ml", True),
            ("a.asc", "Sample", "Sample", "mAU", "mAU", "Sample", "D", "UV", "", "ml", True)]
    assert reader.table_wavelengths(reader.make_table(rows, ["name_curve", "unit"])) == ["280"]


def test_table_wavelengths_reads_the_user_kind_and_the_user_wavelength():
    # The kind and the wavelength of the files do not count: a Cond made UV 300 by the user is found, and a UV 280
    # made 254 gives 254.
    rows = [("a.asc", "UV 1_280", "UV 1_280", "mAU", "mAU", "UV 1_280", "B", "UV", "280", "ml", True),
            ("a.asc", "Cond", "Cond", "mS/cm", "mS/cm", "Cond", "D", "Cond", "", "ml", True)]
    table = reader.make_table(rows, ["name_curve", "unit"])
    table.loc[table["name_curve"] == "UV 1_280", "user_wavelength"] = "254"
    table.loc[table["name_curve"] == "Cond", ["user_kind", "user_wavelength"]] = ["UV", "300"]
    assert reader.table_wavelengths(table) == ["254", "300"]


def test_a_file_with_no_header_keeps_its_first_line_and_names_the_columns_by_their_letters(tmp_path):
    (tmp_path / "a.asc").write_text("0\t239.4\t0.001\t173.2\t\n0.001\t261.5\t0.005\t235.6\t\n", encoding="latin-1")
    data = read_export_file(tmp_path / "a.asc", column_ids=True)
    assert data.values.tolist() == [[0, 239.4, 0.001, 173.2], [0.001, 261.5, 0.005, 235.6]]
    assert scan_folder(tmp_path)[3]["full_name"].tolist() == ["Column_A", "Column_B", "Column_C", "Column_D"]


@pytest.mark.parametrize("separator, text", [(",", '"UV, 1_280",\nml,mAU\n0.5,10\n1.5,20\n'),
                                             (";", "UV, 1_280;\nml;mAU\n0,5;10\n1,5;20\n"),
                                             (" ", "ml  mAU\n0,5  10\n1,5  20\n"), ("|", "UV|\nml|mAU\n0,5|10\n1,5|20\n")])
def test_import_options_read_other_separators_in_a_csv(tmp_path, separator, text):
    (tmp_path / "a.csv").write_text(text, encoding="latin-1")
    # Chosen in the window, or found by itself.
    for options in (reader.ImportOptions(separator=separator), reader.ImportOptions()):
        assert read_export_file(tmp_path / "a.csv", True, options=options).values.tolist() == [[0.5, 10], [1.5, 20]]
        table = scan_folder(tmp_path, options)[3]
        assert table["unit"].tolist() == ["ml", "mAU"] and table["user_kind"].tolist() == ["", "UV"]


@pytest.mark.parametrize("lines, separator", [(["UV; 1", "0,5\t1;5"], "\t"), (["ml,mAU", "0,10", ""], ","), (["text"], "\t")])
def test_find_separator_prefers_the_tab(lines, separator):
    assert reader.find_separator(lines) == separator


@pytest.mark.parametrize("encoding", ["utf-8", "utf-8-sig", "latin-1", "utf-16"])
def test_the_encoding_of_a_file_is_found_by_itself(tmp_path, encoding):
    # The only accent can be far from the start: the whole file tells the encoding.
    rows = "\n".join(f"{i};{i}" for i in range(100))
    (tmp_path / "a.csv").write_text(f"Fração;\nml;µS/cm\n{rows}", encoding=encoding)
    (tmp_path / "b.csv").write_text(f"Frac;\nml;Frac\n{rows}\n100;Fração", encoding=encoding)
    table = scan_folder(tmp_path)[3]
    assert table["full_name"].tolist() == ["Fração ml", "µS/cm", "Frac ml", "Frac"]
    assert read_export_file(tmp_path / "b.csv", True)["B"].iloc[-1] == "Fração"


def test_the_mark_of_utf_8_is_not_part_of_the_first_value_of_a_file_with_no_header(tmp_path):
    (tmp_path / "a.csv").write_text("0,5;10\n1,5;20\n", encoding="utf-8-sig")
    assert read_export_file(tmp_path / "a.csv", True).values.tolist() == [[0.5, 10], [1.5, 20]]


def test_import_options_have_the_header_lines_and_the_encoding(tmp_path):
    (tmp_path / "a.txt").write_text("1\t2\nFração\t\nml\tmAU\n0\t5\n1\t6\n", encoding="utf-8")
    options = reader.ImportOptions(header_lines=3, encoding="utf-8-sig")
    assert read_export_file(tmp_path / "a.txt", True, options=options).values.tolist() == [[0, 5], [1, 6]]
    assert "Fração" in scan_folder(tmp_path, options)[3]["full_name"].iloc[0]
    unreadable = scan_folder(tmp_path, reader.ImportOptions(header_lines=9))[0]
    assert unreadable == [("a.txt", "no data after 9 header lines")]


def test_table_wavelengths_of_an_empty_table_is_empty():
    assert reader.table_wavelengths(reader.empty_table()) == []


def test_scan_folder_gives_the_files_that_could_not_be_read(tmp_path):
    # The window warns about them when the folder is chosen: file name and the error.
    write_uv_file(tmp_path / "a.asc", ["UV1_280nm"])
    (tmp_path / "c.txt").write_text("not a chromatography file")
    (tmp_path / "notes.doc").write_text("ignored: not .txt or .asc")
    unreadable = scan_folder(tmp_path)[0]
    assert [name for name, _ in unreadable] == ["c.txt"]
    assert unreadable[0][1]  # the error message is not empty


def test_column_pieces_of_an_x_column_keep_the_word_of_the_unit_in_the_full_name():
    # full name: all the words of the header; name: without the word that is the unit; unit: the one found.
    assert reader.column_pieces(["UV", "1_280", "ml"]) == ("UV 1_280 ml", "UV 1_280", "ml")


def test_column_pieces_of_an_x_column_with_no_unit_have_the_default_unit():
    assert reader.column_pieces(["Sample"], default_unit="NaN") == ("Sample", "Sample", "NaN")
    assert reader.column_pieces(["Sample"], default_unit="") == ("Sample", "Sample", "")


def test_column_pieces_of_an_x_column_with_no_words_are_empty():
    assert reader.column_pieces([]) == ("", "", None)


def test_column_pieces_of_a_value_column_with_its_own_name_and_unit():
    x_pieces = ("UV 1_280 ml", "UV 1_280")
    assert reader.column_pieces(["UV", "1_280", "mAU"], x_pieces) == ("UV 1_280", "UV 1_280", "mAU")


def test_column_pieces_of_a_value_column_with_only_the_unit_take_the_names_of_the_x_column():
    # The full name takes the full name of the x axis column, and the name takes its name.
    x_pieces = ("UV 1_280 ml", "UV 1_280")
    assert reader.column_pieces(["mAU"], x_pieces) == ("UV 1_280 ml", "UV 1_280", "mAU")


def test_column_pieces_of_a_value_column_with_no_unit_have_none():
    x_pieces = ("Time min", "Time")
    assert reader.column_pieces(["Sample", "Text"], x_pieces) == ("Sample Text", "Sample Text", None)


def table_row(name, unit, file="a.asc", column_id="B"):
    """A row (ROW_COLUMNS) of a table of the curves, with the name_column equal to the name, the header of the column
    only the unit, the full name equal to the name, the column B (unless given) and the x axis in ml."""
    return (file, name, name, unit, unit, name, column_id, "", "", "ml", True)


def classify(*pairs):
    """(kind, wavelength) of each curve, as search_columns writes them, for the pairs (x column, y column)."""
    columns = [column for pair in pairs for column in pair]
    rows = [list(table_row(f"y{index}", "u")) for index in range(len(pairs))]
    reader.search_columns(columns, rows)
    kind, wavelength = reader.ROW_COLUMNS.index("kind"), reader.ROW_COLUMNS.index("wavelength")
    return [(row[kind], row[wavelength]) for row in rows]


@pytest.mark.parametrize("name, expected", [
    ("UV 1_280", ("UV", "280")),
    ("Run:10_UV1_280nm", ("UV", "280")),       # the old export: no space, "nm" at the end
    ("UV 2_254", ("UV", "254")),
    ("Cond", ("Cond", "")),
    ("Conc B", ("Conc", "")),
    ("Fraction", ("Fraction", "")),
    ("cond", ("Cond", "")),                     # the 2nd try of the patterns, with the case ignored
    ("COND", ("Cond", "")),
    ("conc b", ("Conc", "")),
    ("fractions", ("Fraction", "")),
    ("Run:10_frac", ("Fraction", "")),
    ("Conductivity", ("Cond", "")),             # the start of the word is enough
    ("Concentration B", ("Conc", "")),
    ("Fractions", ("Fraction", "")),
    ("Frac", ("Fraction", "")),
    ("Seconds", ("", "")),                      # "cond" inside another word is not the conductivity
    ("Refractive Index", ("", "")),             # nor "frac" the fractions
    ("inconclusive", ("", "")),                 # nor "conc" the gradient
    ("Test_Cond:10_UV1_280nm", ("UV", "280")),  # "_Cond" in the run name (before ":10_") is not a curve
    ("pH", ("", "")),                           # a curve that the program does not know
])
def test_search_columns_gives_the_kind_of_a_curve_and_the_wavelength_of_the_uv(name, expected):
    assert classify((f"{name} (ml)", f"{name} (x)")) == [expected]


def test_search_columns_of_no_columns_changes_nothing():
    assert classify() == []


def test_search_columns_finds_cond_conc_and_fraction():
    assert classify(("Conc B (ml)", "Conc B (%)"), ("Fraction (ml)", "Fraction (Fraction)"),
                    ("Cond (ml)", "Cond (mS/cm)")) == [("Conc", ""), ("Fraction", ""), ("Cond", "")]


def test_search_columns_looks_for_cond_only_in_the_y_columns():
    assert classify(("Cond (ml)", "Other (mS/cm)")) == [("", "")]


def test_search_columns_stops_at_the_first_try_of_cond_that_finds_something():
    # "cond_2" is found only by the 2nd try (case ignored), which is not tried: the 1st found "Cond".
    assert classify(("cond_2 (ml)", "cond_2 (mS/cm)"), ("Cond (ml)", "Cond (mS/cm)")) == [("", ""), ("Cond", "")]


def test_search_columns_uses_the_2nd_try_of_cond_when_the_1st_finds_nothing():
    assert classify(("cond (ml)", "cond (mS/cm)")) == [("Cond", "")]


def test_search_columns_gives_one_cond_the_one_with_least_text_after_the_name():
    assert classify(("Cond_CUT (ml)", "Cond_CUT (mS/cm)"), ("Cond (ml)", "Cond (mS/cm)")) == [("", ""), ("Cond", "")]


def test_search_columns_does_not_count_the_run_name_before_cond():
    assert classify(("Run:10_Cond (ml)", "Run:10_Cond (mS/cm)"),
                    ("Cond_A (ml)", "Cond_A (mS/cm)")) == [("Cond", ""), ("", "")]


def test_search_columns_gives_cond_to_the_first_on_a_tie():
    assert classify(("Cond (ml)", "Cond (mS/cm)"), ("Cond (ml)", "Cond (mS/cm)")) == [("Cond", ""), ("", "")]


def test_search_columns_finds_the_wavelengths_in_the_x_columns():
    assert classify(("UV 1_280 (ml)", "UV 1_280 (mAU)"),
                    ("UV 2_254 (ml)", "UV 2_254 (mAU)")) == [("UV", "280"), ("UV", "254")]


def test_search_columns_gives_a_wavelength_once_to_the_one_with_least_text_after_the_name():
    # The others with the same wavelength are "UV_extra": "Plot All Unique UV" leaves them out.
    assert classify(("UV 1_280 (ml)", "UV 1_280 (mAU)"),
                    ("UV 2_280 (ml)", "UV 2_280 (mAU)")) == [("UV", "280"), ("UV_extra", "")]
    assert classify(("UV 1_280_CUT_TEMP@100,BASEM (ml)", "UV 1_280_CUT_TEMP@100,BASEM (mAU)"),
                    ("UV 1_280 (ml)", "UV 1_280 (mAU)")) == [("UV_extra", ""), ("UV", "280")]


@pytest.mark.parametrize("name, wavelength", [("UV 1_2800", "280"), ("UV 1_28", "28")])
def test_search_columns_takes_up_to_three_digits_of_the_wavelength(name, wavelength):
    assert classify((f"{name} (ml)", f"{name} (mAU)")) == [("UV", wavelength)]


def test_the_pattern_of_the_uv_number_does_not_take_a_symbol_before_it():
    assert re.search(reader.UV_NUMBER, "Run@UV 1_280") is None


@pytest.mark.parametrize("name", ["UV 1_280@x (mAU)", "UV 1_280:5 (mAU)"])
def test_the_pattern_of_the_uv_number_does_not_take_a_symbol_after_it(name):
    # With a symbol right after the digits, the pattern must not give up a digit ("280" -> "28") to get past it.
    assert re.search(reader.UV_NUMBER, name) is None


def test_search_columns_looks_for_the_wavelength_in_the_y_when_the_x_has_none():
    assert classify(("Untitled (ml)", "UV 1_280 (mAU)")) == [("UV", "280")]


def test_search_columns_does_not_look_in_the_y_when_the_x_has_the_wavelength():
    assert classify(("UV 1_280 (ml)", "UV 2_254 (mAU)")) == [("UV", "280")]


@pytest.mark.parametrize("pair", [("UV280 (ml)", "Sample (x)"), ("UV 280 (ml)", "Sample (x)"),
                                  ("Time (ml)", "UV280 (x)")])
def test_search_columns_finds_uv_with_three_digits_in_the_x_and_then_in_the_y(pair):
    assert classify(pair) == [("UV", "280")]


@pytest.mark.parametrize("column", ["UV 1", "UV28000", "UVA", "1UV280"])
def test_the_pattern_of_uv_with_three_digits_does_not_take_other_names(column):
    assert re.search(reader.UV_THREE_DIGITS, column) is None


@pytest.mark.parametrize("pair", [("UV (ml)", "Sample (x)"), ("Time (ml)", "UV (x)"), ("Time (ml)", "Sample (mAU)"),
                                  ("Time (ml)", "Sample (AU)")])
def test_search_columns_finds_uv_by_the_word_uv_or_the_unit_with_no_wavelength(pair):
    assert classify(pair) == [("UV", "")]


@pytest.mark.parametrize("pair", [("UVA (ml)", "UVA (x)"), ("mAU (ml)", "Sample (x)")])
def test_search_columns_does_not_take_uva_nor_the_unit_in_the_x(pair):
    assert classify(pair) == [("", "")]


@pytest.mark.parametrize("pair, wavelength", [
    (("UV (ml)", "Sample 280 (mAU)"), "280"),        # marked by the word: the x and then the y
    (("UV at 280 (ml)", "Sample 254 (x)"), "280"),    # found in the x: the y is not looked at
    (("Time (ml)", "Sample 280 (mAU)"), "280"),       # marked by the unit: the y
    (("Sample 280 (ml)", "Sample (mAU)"), ""),        # marked by the unit: not the x
    (("UV (ml)", "Sample 28000 (mAU)"), ""),          # not three digits on their own
])
def test_search_columns_takes_the_number_of_the_uv_found_with_no_wavelength(pair, wavelength):
    assert classify(pair) == [("UV", wavelength)]


def test_search_columns_gives_each_wavelength_once_in_a_file_whatever_the_step():
    assert classify(("UV 1_254 (ml)", "UV 1_254 (mAU)"), ("UV254 (ml)", "UV254 (mAU)"),
                    ("UV (ml)", "Sample 254 (mAU)")) == [("UV", "254"), ("UV_extra", ""), ("UV_extra", "")]


def test_search_columns_gives_one_kind_to_a_curve_cond_before_uv():
    # "mAU" would make it UV, but it is Cond already.
    assert classify(("Cond (ml)", "Cond (mAU)")) == [("Cond", "")]


# The end of a row of the table: data_type and draw_as, then the user_ ones, which start as them, and user_formatted;
# then color (automatic), line_size and line_style, and the user_ ones, which start as them; then bar_size, the user_
# one and user_bar_sized; then marker and the user_ one; then user_named_curve and user_named_column; then
# user_selected_fractions; then user_bar_unit and user_line_unit; then the labels of the axes; then flat and obs.
LOOK = [False] + ["", 1, "solid"] * 2 + [80, 80, False] + ["o"] * 2 + [False] * 2 + ["", "%", "pt"] + [""] * 4 + [False, ""]
NUMERIC_LINE = ["numeric", "line"] * 2 + LOOK
CATEGORICAL_BAR = ["categorical", "bar"] * 2 + LOOK


def test_make_table_gives_each_row_once_in_alphabetical_order_ignoring_case():
    # The user_unit and the user_x_unit of every row start as the units of the files (unit and x_unit), the
    # user_kind and the user_wavelength as the kind and the wavelength, and the user_full_name as the name.
    rows = [table_row("b", "x"), table_row("A", "y"), table_row("b", "x")]
    table = reader.make_table(rows, ["name_curve"])
    assert list(table.columns) == reader.TABLE_COLUMNS
    # The user_y1, user_y2 and user_y3 start False: no curve is in a custom y axis; the user_x_column is the column
    # right before the curve. The user_enabled starts True: every row can be used by the plot.
    assert table.values.tolist() == [
        ["a.asc", "A", "A", "y", "y", "A", "B", "", "", "ml", True, "y", "ml", "", "", "A", "A", False, False,
         False, "A", True, *NUMERIC_LINE],
        ["a.asc", "b", "b", "x", "x", "b", "B", "", "", "ml", True, "x", "ml", "", "", "b", "b", False, False,
         False, "A", True, *NUMERIC_LINE]]


def test_scan_folder_gives_the_type_text_to_the_columns_with_text_in_the_first_lines_of_data(tmp_path):
    header = [["UV", "", "Log", "", "Frac", "", "Gap", ""], ["ml", "mAU", "ml", "", "ml", "", "ml", "V"]]
    rows = [["1,0", "1e-05", "1,0", "12", "1,0", "2", "1,0", "NaN"], ["2,0", "-0,5", "2,0", "Start", "2,0", "3", "2,0", ""]]
    write_header_file(tmp_path / "a.asc", header, rows)
    curves = reader.curves_of(scan_folder(tmp_path)[3])
    # The fractions are text by their name, even with only numbers.
    assert dict(zip(curves["column_id"], curves["user_data_type"])) == {
        "B": "numeric", "D": "categorical", "F": "categorical", "H": "numeric"}
    assert list(curves["user_draw_as"]) == ["line", "bar", "bar", "line"]


def test_make_table_sorts_by_the_columns_it_is_told_to():
    rows = [table_row("a", "z"), table_row("a", "y"), table_row("B", "x")]
    table = reader.make_table(rows, ["name_curve", "unit"])
    assert list(zip(table["name_curve"], table["unit"])) == [("a", "y"), ("a", "z"), ("B", "x")]


def test_make_table_sorts_the_column_ids_in_the_order_of_the_file():
    # As text, "AA" would come before "B".
    rows = [table_row(name, "u", column_id=column_id) for name, column_id in (("x", "AA"), ("y", "B"), ("z", "A"))]
    table = reader.make_table(rows, ["file", "column_id"])
    assert table["column_id"].tolist() == ["A", "B", "AA"]


def test_curves_of_gives_only_the_rows_of_the_curves():
    rows = [table_row("x", "ml")[:10] + (False,), table_row("UV", "mAU")]
    assert reader.curves_of(reader.make_table(rows, ["name_curve"]))["name_curve"].tolist() == ["UV"]


def test_scan_folder_counts_the_txt_and_asc_files(tmp_path):
    # Readable or not; other extensions are not counted. The window uses it to say how many
    # files were read, or that the folder has none.
    write_uv_file(tmp_path / "a.asc", ["UV1_280nm"])
    (tmp_path / "c.txt").write_text("not a chromatography file")
    (tmp_path / "notes.doc").write_text("ignored: not .txt or .asc")
    assert scan_folder(tmp_path)[1] == 2


def test_scan_folder_reads_the_files_with_the_extension_in_upper_case(tmp_path):
    write_uv_file(tmp_path / "A.ASC", ["UV1_280nm"])
    _, file_count, _, table, _ = scan_folder(tmp_path)
    assert file_count == 1
    assert reader.curves_of(table)["file"].tolist() == ["A.ASC"]


def test_scan_folder_of_a_folder_without_txt_or_asc_files_counts_zero(tmp_path):
    (tmp_path / "notes.doc").write_text("ignored: not .txt or .asc")
    unreadable, file_count, units, table, data = scan_folder(tmp_path)
    assert (unreadable, file_count, units, data) == ([], 0, [], {})
    assert table.empty
    assert list(table.columns) == reader.TABLE_COLUMNS


def test_scan_folder_gives_a_text_file_as_unreadable():
    # The folder with the example of a file that is not a chromatography export.
    unreadable, file_count, units, table, data = scan_folder("fail examples")
    assert data == {}
    assert table.empty
    assert [name for name, _ in unreadable] == ["Invalid file.txt"]
    assert "invalid char" in unreadable[0][1]
    assert file_count == 1
    assert units == []


def test_scan_folder_with_only_readable_files_has_no_unreadable(tmp_path):
    write_uv_file(tmp_path / "a.asc", ["UV1_280nm"])
    assert scan_folder(tmp_path)[0] == []


def test_scan_folder_gives_the_curves_of_every_file_in_order_of_file_and_column(tmp_path):
    # For the lists of the window: a table with the file, the name, the unit and the column_id (the letter of the
    # column) of each curve found in the folder. The same curve in two files has a row for each file.
    write_uv_file(tmp_path / "a.asc", ["UV2_254nm", "UV1_280nm"])
    write_uv_file(tmp_path / "b.asc", ["UV1_280nm"])
    (tmp_path / "c.txt").write_text("not a chromatography file")
    curves = reader.curves_of(scan_folder(tmp_path)[3])
    assert list(curves.columns) == reader.TABLE_COLUMNS
    # The full_name is the header of the value column as it is (only the unit); the full_name_curve is the one of the
    # reading with all the words of the header (full_names).
    # The kind and the wavelength come from the names of the columns, as search_columns gives them.
    # The name_column is the one of the rule of the columns: the value column has only the unit, so it is "Col B".
    # The user_ columns start as the ones of the files; the user_full_name is the name, as the x unit is not corrected.
    assert curves.values.tolist() == [
        ["a.asc", "Run:10_UV2_254nm", "Col B", "mAU", "mAU", "Run:10_UV2_254nm ml", "B", "UV", "254",
         "ml", True, "mAU", "ml", "UV", "254", "Run:10_UV2_254nm", "Col B",
         False, False, False, "A", True, *NUMERIC_LINE],
        ["a.asc", "Run:10_UV1_280nm", "Col D", "mAU", "mAU", "Run:10_UV1_280nm ml", "D", "UV", "280",
         "ml", True, "mAU", "ml", "UV", "280", "Run:10_UV1_280nm", "Col D",
         False, False, False, "C", True, *NUMERIC_LINE],
        ["b.asc", "Run:10_UV1_280nm", "Col B", "mAU", "mAU", "Run:10_UV1_280nm ml", "B", "UV", "280",
         "ml", True, "mAU", "ml", "UV", "280", "Run:10_UV1_280nm", "Col B",
         False, False, False, "A", True, *NUMERIC_LINE]]


def test_scan_folder_gives_every_column_read_with_all_x_in_order_of_file_and_column(tmp_path):
    # For the lists of the free x and y columns. A column with no unit has NO_UNIT: the unit of the x
    # axis is chosen only later.
    rows = [["1,0", "10,0", "5,0"], ["2,0", "20,0", "6,0"]]
    write_header_file(tmp_path / "a.asc", [["Time", "UV", "Sample Text"], ["min", "mAU", ""]], rows)
    write_header_file(tmp_path / "b.asc", [["Time", "Temp", "Cond"], ["min", "C", "mS/cm"]], rows)
    (tmp_path / "c.txt").write_text("not a chromatography file")
    table = scan_folder(tmp_path)[3]
    assert list(table.columns) == reader.TABLE_COLUMNS
    # A value column (B) is a curve: the name_curve, the full_name_curve, the kind, the wavelength and the x_unit of
    # the rule of the curves. An x axis column has none of them.
    assert table.values.tolist() == [
        ["a.asc", "", "Time", "min", "Time min", "", "A", "", "", "", False, "min", "", "", "",
         "", "Time",
         False, False, False, "", True, *NUMERIC_LINE],
        ["a.asc", "UV", "UV", "mAU", "UV mAU", "UV", "B", "UV", "", "min", True, "mAU", "min", "UV", "",
         "UV", "UV",
         False, False, False, "A", True, *NUMERIC_LINE],
        ["a.asc", "", "Sample Text", "NaN", "Sample Text", "", "C", "", "", "", False, "NaN", "", "", "",
         "", "Sample Text",
         False, False, False, "", True, *NUMERIC_LINE],
        ["b.asc", "", "Time", "min", "Time min", "", "A", "", "", "", False, "min", "", "", "",
         "", "Time",
         False, False, False, "", True, *NUMERIC_LINE],
        ["b.asc", "Temp", "Temp", "C", "Temp C", "Temp", "B", "", "", "min", True, "C", "min", "", "",
         "Temp", "Temp",
         False, False, False, "A", True, *NUMERIC_LINE],
        ["b.asc", "", "Cond", "mS/cm", "Cond mS/cm", "", "C", "", "", "", False, "mS/cm", "", "", "",
         "", "Cond",
         False, False, False, "", True, *NUMERIC_LINE]]


def test_scan_folder_marks_the_curves_with_curve_true_and_the_x_axis_columns_with_false(tmp_path):
    write_header_file(tmp_path / "a.asc", [["Time", "UV"], ["min", "mAU"]], [["1,0", "10,0"]])
    table = scan_folder(tmp_path)[3]
    assert dict(zip(table["column_id"], table["curve"])) == {"A": False, "B": True}


def write_x_unit_file(path, x_unit):
    """Small file with one absorbance curve whose x axis is in x_unit."""
    write_header_file(path, [["UV 1_280", ""], [x_unit, "mAU"]], [["1,0", "10,0"], ["2,0", "20,0"]])


def test_sort_units_puts_ml_first_then_min_then_the_others_alphabetically():
    assert reader.sort_units({"s", "CV", "min", "ml"}) == ["ml", "min", "CV", "s"]
    assert reader.sort_units({"min"}) == ["min"]
    assert reader.sort_units(set()) == []


def test_scan_folder_gives_the_x_axis_units_of_the_files(tmp_path):
    # The window fills the "Plot Only With X in" box with them: ml first, then min, then the others.
    write_x_unit_file(tmp_path / "a.asc", "min")
    write_x_unit_file(tmp_path / "b.asc", "ml")
    write_x_unit_file(tmp_path / "c.asc", "CV")
    assert scan_folder(tmp_path)[2] == ["ml", "min", "CV"]


def test_scan_folder_gives_the_unit_of_the_x_axis_of_each_curve_in_x_unit_and_user_x_unit(tmp_path):
    # The unit of the x axis column of the curve in the file; a column with no unit has NO_UNIT. The user_x_unit
    # starts equal to it.
    write_x_unit_file(tmp_path / "a.asc", "min")
    write_x_unit_file(tmp_path / "no_unit.asc", "")
    curves = reader.curves_of(scan_folder(tmp_path)[3])
    assert curves["x_unit"].tolist() == ["min", "NaN"]
    assert curves["user_x_unit"].tolist() == ["min", "NaN"]


def test_scan_folder_gives_each_x_axis_unit_once(tmp_path):
    write_x_unit_file(tmp_path / "a.asc", "ml")
    write_x_unit_file(tmp_path / "b.asc", "ml")
    assert scan_folder(tmp_path)[2] == ["ml"]


def test_scan_folder_does_not_count_a_file_without_unit_in_the_units(tmp_path):
    # The file with no unit gets the unit that the user chooses when plotting, so it is not "ml" here.
    rows = [["1,0", "10,0"], ["2,0", "20,0"]]
    write_header_file(tmp_path / "no_unit.asc", [["Run:10_UV1_280nm", ""]], rows)
    write_x_unit_file(tmp_path / "in_min.asc", "min")
    _, file_count, units, curves, _ = scan_folder(tmp_path)
    assert units == ["min"]
    assert reader.table_wavelengths(curves) == ["280"]  # its wavelength is still found
    assert file_count == 2


def test_scan_folder_of_files_without_unit_has_no_units(tmp_path):
    write_header_file(tmp_path / "no_unit.asc", [["Run:10_UV1_280nm", ""]], [["1,0", "10,0"]])
    assert scan_folder(tmp_path)[2] == []


def test_scan_folder_does_not_take_units_from_unreadable_files(tmp_path):
    write_x_unit_file(tmp_path / "a.asc", "min")
    (tmp_path / "c.txt").write_text("not a chromatography file")
    assert scan_folder(tmp_path)[2] == ["min"]


def test_scan_folder_gives_the_values_of_each_file_that_was_read(tmp_path):
    write_uv_file(tmp_path / "a.asc", ["UV1_280nm"])
    (tmp_path / "c.txt").write_text("not a chromatography file")
    data = scan_folder(tmp_path)[4]
    assert list(data) == ["a.asc"]
    assert data["a.asc"].equals(read_export_file(tmp_path / "a.asc", column_ids=True))


def test_scan_folder_tells_the_problems_of_each_curve_in_obs(tmp_path):
    header = [["UV 1_280", "", "UV 2_280", "", "Conc", "", "Cond", "", "pH", ""],
              ["ml", "mAU", "ml", "mAU", "ml", "%", "ml", "mS/cm", "ml", "pH"]]
    rows = [[f"{i},0", "5,0", f"{i},0", "5,0", f"{i},0", "0,0", f"{i},0", "", f"{i},0", "0,0"] for i in range(1, 4)]
    write_header_file(tmp_path / "a.asc", header, rows)
    write_header_file(tmp_path / "b.asc", [["Conc", "Conc"]], [["1,0", "0,0"], ["2,0", "0,0"]])
    table = scan_folder(tmp_path)[3]
    # Only the curves have problems, not the x columns; a pH that stays in 0 is not a problem.
    assert {(file[0], column): obs for file, column, obs in zip(table["file"], table["column_id"], table["obs"]) if obs} == {
        ("a", "D"): "Same nm as another curve", ("a", "F"): "Never leaves 0 %", ("a", "H"): "Empty",
        ("b", "B"): "Never leaves 0 %; No x unit"}


def test_scan_folder_marks_as_flat_the_columns_of_numbers_with_none_above_zero(tmp_path):
    header = [["Conc", "", "Conc", "", "Log", ""], ["ml", "%", "ml", "%", "ml", ""]]
    # The second gradient goes up only after the first lines, the ones that the header is found by.
    rows = [[f"{i},0", "0,0", f"{i},0", "50,0" if i == 99 else "0,0", f"{i},0", "Start"] for i in range(1, 100)]
    write_header_file(tmp_path / "a.asc", header, rows)
    table = scan_folder(tmp_path)[3]
    assert table.loc[table["flat"], "column_id"].tolist() == ["B"]


@pytest.mark.parametrize("path", EXAMPLE_FILES)
def test_read_columns_and_text_gives_the_same_columns_as_the_reading_of_the_whole_file(path):
    assert new_column_names(reader.read_columns_and_text(path)[0]) == list(read_export_file(path).columns)


def test_read_columns_and_text_gives_the_cells_of_each_column_without_the_empty_ones(tmp_path):
    # The line of "UV 1_280" has an empty cell (the value column) and every line ends with a tab: that last
    # column has no header, so it is left out (with no data read, as in the reading of only the header).
    path = write_header_file(tmp_path / "a.asc", [["UV 1_280", "", ""], ["ml", "mAU", ""]],
                             [["1,0", "10,0", ""], ["2,0", "20,0", ""]])
    assert reader.read_columns_and_text(path)[0] == [("UV 1_280", "ml"), ("", "mAU")]


def test_read_columns_and_text_keeps_a_column_with_no_header_in_the_middle(tmp_path):
    # Only the columns with no header at the end are left out.
    path = write_header_file(tmp_path / "a.asc", [["UV 1_280", "", "", "Cond", "", ""], ["ml", "mAU", "", "ml", "mS/cm", ""]],
                             [["1,0", "10,0", "5,0", "1,0", "3,0", ""]])
    assert reader.read_columns_and_text(path)[0] == [("UV 1_280", "ml"), ("", "mAU"), ("", ""), ("Cond", "ml"),
                                                     ("", "mS/cm")]


def test_scan_folder_and_the_plot_see_the_same_columns_with_a_column_with_no_header_in_the_middle(tmp_path):
    # The column with no header but with data shifts the pairs after it: both readings have to keep it, or the
    # curves of the table are not found in the plot.
    path = write_header_file(tmp_path / "a.asc", [["UV 1_280", "", "", "Cond", "", ""], ["ml", "mAU", "", "ml", "mS/cm", ""]],
                             [["1,0", "10,0", "5,0", "1,0", "3,0", ""], ["2,0", "20,0", "5,0", "2,0", "3,5", ""]])
    column_ids = scan_folder(tmp_path)[3]["column_id"]
    assert set(column_ids) <= set(read_export_file(path, column_ids=True).columns)


def test_scan_folder_gives_the_fraction_curve_with_no_unit(tmp_path):
    # "Fraction" on the units line is not a unit: it is the name of the curve, which is still found as a fraction.
    path = write_header_file(tmp_path / "fraction.asc", [["Fraction", ""], ["ml", "Fraction"]], [["1,5", '"A1"']])
    assert reader.curves_of(scan_folder(tmp_path)[3]).values.tolist() == [
        ["fraction.asc", "Fraction", "Fraction", "NaN", "Fraction", "Fraction", "B", "Fraction", "", "ml", True,
         "NaN", "ml", "Fraction", "", "Fraction", "Fraction",
         False, False, False, "A", True, *CATEGORICAL_BAR]]


def test_scan_folder_gives_uv_to_a_curve_found_only_by_the_unit(tmp_path):
    write_header_file(tmp_path / "a.asc", [["Sample", ""], ["ml", "mAU"]], [["1,0", "10,0"]])
    assert reader.curves_of(scan_folder(tmp_path)[3]).values.tolist() == [
        ["a.asc", "Sample", "Col B", "mAU", "mAU", "Sample ml", "B", "UV", "", "ml", True, "mAU", "ml", "UV", "",
         "Sample", "Col B",
         False, False, False, "A", True, *NUMERIC_LINE]]


def test_scan_folder_of_missing_folder_is_empty(tmp_path):
    # A folder that does not exist (e.g. a wrong path typed by the user) gives no
    # curves instead of an error.
    unreadable, file_count, units, table, data = scan_folder(tmp_path / "missing")
    assert (unreadable, file_count, units, data) == ([], 0, [], {})
    assert table.empty
    assert list(table.columns) == reader.TABLE_COLUMNS


@pytest.mark.parametrize("path", EXAMPLE_FILES)
def test_example_files_have_no_column_without_unit(path):
    # A tab at the end of each line used to create an extra empty column, with no name and no unit.
    assert not [column for column in read_export_file(path).columns if reader.is_untitled_without_unit(column)]


def test_find_elution_unit_takes_the_first_x_axis_with_a_unit():
    # Columns come in pairs (x axis, value), so only the 1st, 3rd, 5th... columns are x axes; one without unit
    # is skipped.
    columns = [
        "Untitled (NaN)", "Run Log (Logbook)",
        "Injection (min)", "Injection (num)",
        "UV 1_254 (ml)", "UV 1_254 (mAU)",
    ]
    assert find_elution_unit(columns) == "min"
    assert find_elution_unit(["Untitled (NaN)", "Run Log (Logbook)"]) is None
    # A second x axis with no name and no unit is skipped too.
    assert find_elution_unit(["Untitled (NaN)", "a", "Untitled 2 (NaN)", "b", "UV (ml)", "UV (mAU)"]) == "ml"


