import reader
from reader import (read_unicorn_file, find_columns, find_wavelengths, scan_folder, find_elution_unit,
                    curve_patterns, columns_by_pattern, is_number, find_header_size, exclude_monotone_line,
                    clean_unit, new_column_names, drop_empty_columns)
import glob
import re
import pandas as pd
import pytest

EXAMPLE_FILE = "examples/Desalting HiPrep.txt"
EXAMPLE_FILES = glob.glob("examples/*.txt") + glob.glob("examples/*.asc")
# "frac only" has fractions and no absorbance, so it is left out of the UV test.
EXAMPLE_FILES_WITH_UV = [path for path in EXAMPLE_FILES if "frac only" not in path]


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


def test_read_unicorn_file_checks_the_data_lines_after_a_long_header(tmp_path):
    # Header of 19 lines: the 20 lines of data are the file lines 20 to 39, all of them looked at.
    header = [[f"header {i}", ""] for i in range(19)]
    rows = [[f"{i},0", "1,0"] for i in range(19)] + [["text", "1,0"]]
    path = write_header_file(tmp_path / "long_header.asc", header, rows)
    with pytest.raises(ValueError, match=r"invalid char \(line 39\)"):
        read_unicorn_file(path)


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


def test_read_unicorn_file_rejects_a_file_that_is_not_a_chromatography_export():
    # A text file with notes: it has a line with a number, but the first column is not numeric.
    with pytest.raises(ValueError, match=r"invalid char \(line \d+\)"):
        read_unicorn_file("fail examples/Invalid file.txt")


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
    assert new_column_names(columns) == ["UV 1_280 (ml)", "UV 1_280 (mAU)", "Untitled (NaN)", "Untitled (NaN).3"]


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
    # "NaN" is the text that means "no unit": the plot shows it, as "Elution (NaN)".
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


def test_new_column_names_with_an_override_unit_keep_the_whole_header_in_the_name_of_the_x_column():
    # "Correct All X Units To": the typed unit replaces the one of the header, which stays in the name;
    # the value column takes that name.
    columns = [("UV 1_280", "ml"), ("", "mAU")]
    assert new_column_names(columns, override_unit="min") == ["UV 1_280 ml (min)", "UV 1_280 ml (mAU)"]


def test_new_column_names_with_full_names_keep_the_word_of_the_unit_in_the_name_of_the_x_column():
    # The unit found stays in the unit, and its word stays in the name; the value column takes that name.
    columns = [("UV 1_280", "ml"), ("", "mAU")]
    assert new_column_names(columns, full_names=True) == ["UV 1_280 ml (ml)", "UV 1_280 ml (mAU)"]


def test_new_column_names_with_full_names_leave_a_value_column_with_a_name_of_its_own_as_it_is():
    columns = [("UV 1_280", "ml"), ("UV 1_280", "mAU")]
    assert new_column_names(columns, full_names=True) == ["UV 1_280 ml (ml)", "UV 1_280 (mAU)"]


def test_new_column_names_with_full_names_have_the_same_special_cases_as_without_them():
    # A unit equal to the end of the name is "num"; a column with no name and no unit is "Untitled (NaN)".
    assert new_column_names([("min", "min"), ("", "mAU")], full_names=True) == ["min min (num)", "min min (mAU)"]
    assert new_column_names([("Sample", ""), ("", "")], full_names=True) == ["Sample (NaN)", "Sample"]
    assert new_column_names([("", ""), ("", "")], full_names=True) == ["Untitled (NaN)", "Untitled (NaN).1"]


def test_read_unicorn_file_with_full_names_names_the_columns_with_all_the_words_of_the_header(tmp_path):
    path = write_header_file(tmp_path / "a.asc", [["UV 1_280", ""], ["ml", "mAU"]], [["1,0", "10,0"]])
    assert list(read_unicorn_file(path, full_names=True).columns) == ["UV 1_280 ml (ml)", "UV 1_280 ml (mAU)"]


@pytest.mark.parametrize("columns, unit", [
    ([("Volume", "ml"), ("", "mAU")], "ml"),   # "Volume (ml)"
    ([("min", "min"), ("", "mAU")], "min"),    # "min (num)"
])
def test_new_column_names_with_an_override_unit_equal_to_the_one_of_the_header_are_as_without_it(columns, unit):
    assert new_column_names(columns, override_unit=unit) == new_column_names(columns)


def test_read_unicorn_file_with_an_override_unit_keeps_the_whole_header_in_the_name(tmp_path):
    path = write_header_file(tmp_path / "a.asc", [["UV 1_280", ""], ["ml", "mAU"]], [["1,0", "10,0"], ["2,0", "20,0"]])
    assert list(read_unicorn_file(path, override_unit="min").columns) == ["UV 1_280 ml (min)", "UV 1_280 ml (mAU)"]


def test_new_column_names_without_the_units_line_use_the_default_unit_it_is_given():
    columns = [("Run:10_UV1_280nm",), ("",), ("Run:10_Cond",), ("",)]
    assert new_column_names(columns, "min") == [
        "Run:10_UV1_280nm (min)", "Run:10_UV1_280nm", "Run:10_Cond (min)", "Run:10_Cond"]


def test_read_unicorn_file_without_the_units_line_uses_the_default_unit_it_is_given(tmp_path):
    path = write_header_file(tmp_path / "no_units.asc", [["Run:10_UV1_280nm", ""]], [["1,0", "10,0"], ["2,0", "20,0"]])
    assert list(read_unicorn_file(path, default_unit="min").columns) == ["Run:10_UV1_280nm (min)", "Run:10_UV1_280nm"]
    # Without the parameter there is no unit: "NaN".
    assert list(read_unicorn_file(path).columns) == ["Run:10_UV1_280nm (NaN)", "Run:10_UV1_280nm"]


def test_new_column_names_without_the_units_line_use_nan_for_the_x_axis():
    columns = [("Run:10_UV1_280nm",), ("",), ("Run:10_Cond",), ("",)]
    assert new_column_names(columns) == ["Run:10_UV1_280nm (NaN)", "Run:10_UV1_280nm", "Run:10_Cond (NaN)", "Run:10_Cond"]


def test_new_column_names_a_value_column_that_repeats_the_name_of_the_x_column_has_no_unit():
    # With only one header line, pandas gives a repeated name a ".1" at the end ("UV 1_280.1").
    # No unit: the name alone, so it is different from the x axis column ("UV 1_280 (NaN)").
    columns = [("UV 1_280",), ("UV 1_280.1",), ("Cond",), ("Cond.1",)]
    assert new_column_names(columns) == ["UV 1_280 (NaN)", "UV 1_280", "Cond (NaN)", "Cond"]


def test_new_column_names_a_fraction_column_that_repeats_the_name_of_the_x_column_ends_in_num():
    columns = [("Fraction",), ("Fraction.1",)]
    assert new_column_names(columns, fractions_num=True) == ["Fraction (NaN)", "Fraction (num)"]
    # fractions_num is off by default: a fraction is a column like the others, with no unit.
    assert new_column_names(columns) == ["Fraction (NaN)", "Fraction"]


@pytest.mark.parametrize("unit", ["Frac", "Fraction", "Fractions", "fraction", "FRACTIONS"])
def test_new_column_names_a_value_column_with_a_fraction_unit_ends_in_num(unit):
    # The unit of the value column says it is a fraction, whatever the name before it.
    columns = [("10 Desalting HiTrap 2610_Fractions", "ml"), ("", unit)]
    assert new_column_names(columns, fractions_num=True) == ["10 Desalting HiTrap 2610_Fractions (ml)",
                                                             "10 Desalting HiTrap 2610_Fractions (num)"]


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


def test_read_unicorn_file_with_a_single_header_line_of_names_finds_the_curves(tmp_path):
    # The header is only "UV 1_280 UV 1_280 Cond Cond": no units line, each column with its name.
    path = write_header_file(tmp_path / "names_only.asc", [["UV 1_280", "UV 1_280", "Cond", "Cond"]],
                             [["1,0", "10,0", "1,0", "15,1"], ["2,0", "20,0", "2,0", "15,2"]])
    columns = read_unicorn_file(path).columns
    assert list(columns) == ["UV 1_280 (NaN)", "UV 1_280", "Cond (NaN)", "Cond"]
    assert find_columns(columns, "UV", "280", elution_unit="NaN") == ("UV 1_280 (NaN)", "UV 1_280")


def test_read_unicorn_file_without_the_units_line_finds_the_curves(tmp_path):
    # Old format with no units line: the curves were not found (the last word of the name was the unit).
    path = write_header_file(tmp_path / "no_units.asc",
                             [["10", "", "10", ""], ["Run:10_UV1_280nm", "", "Run:10_Cond", ""]],
                             [["1,0", "10,0", "1,0", "15,1"], ["2,0", "20,0", "2,0", "15,2"]])
    columns = read_unicorn_file(path).columns
    assert find_columns(columns, "UV", "280", elution_unit="NaN") == ("Run:10_UV1_280nm (NaN)", "Run:10_UV1_280nm")
    assert find_columns(columns, "Cond", elution_unit="NaN") == ("Run:10_Cond (NaN)", "Run:10_Cond")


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
    assert new_column_names(columns) == ["Untitled (NaN)", "Untitled (mAU)", "Untitled (NaN).2", "Untitled (mAU).3"]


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


def test_new_column_names_with_all_x_ignore_the_override_unit():
    # "Correct All X Units To" is not used: the columns keep the units of the header.
    columns = [("Time", "ml"), ("Cond", "mS/cm")]
    assert new_column_names(columns, override_unit="min", all_x=True) == ["Time (ml)", "Cond (mS/cm)"]


def test_new_column_names_with_all_x_a_column_with_no_name_is_col_and_its_letter():
    # It does not take the name of the column before it.
    columns = [("Time", "min"), ("", ""), ("", "mS/cm")]
    assert new_column_names(columns, all_x=True) == ["Time (min)", "Col B (NaN)", "Col C (mS/cm)"]


def test_new_column_names_with_all_x_the_names_that_repeat_get_the_letter_of_their_column():
    # Every column with the repeated name gets the letter, before the unit; a name that does not repeat stays.
    columns = [("UV 1_280",), ("UV 1_280",), ("Cond",), ("Cond",), ("Time", "min")]
    assert new_column_names(columns, "ml", all_x=True) == [
        "UV 1_280 - Col A (ml)", "UV 1_280 - Col B (ml)", "Cond - Col C (ml)", "Cond - Col D (ml)", "Time (min)"]


def test_read_unicorn_file_with_all_x_names_every_column_by_the_rule_of_the_x_axis(tmp_path):
    path = write_header_file(tmp_path / "names_only.asc", [["UV 1_280", "UV 1_280", "Cond", "Cond"]],
                             [["1,0", "10,0", "1,0", "15,1"], ["2,0", "20,0", "2,0", "15,2"]])
    assert list(read_unicorn_file(path, all_x=True).columns) == [
        "UV 1_280 - Col A (NaN)", "UV 1_280 - Col B (NaN)", "Cond - Col C (NaN)", "Cond - Col D (NaN)"]
    # Without it, the reading is as before.
    assert list(read_unicorn_file(path).columns) == ["UV 1_280 (NaN)", "UV 1_280", "Cond (NaN)", "Cond"]


def test_read_unicorn_file_a_curve_without_name_does_not_take_the_name_of_the_curve_before(tmp_path):
    # The 2nd curve has no name and no x unit; only its value column has a unit ("mS/cm").
    path = write_header_file(tmp_path / "anonymous_curve.asc",
                             [["UV 1_280", "", "", ""], ["ml", "mAU", "", "mS/cm"]],
                             [["1,0", "2,0", "1,0", "3,0"], ["2,0", "2,5", "2,0", "3,5"]])
    assert list(read_unicorn_file(path).columns) == [
        "UV 1_280 (ml)", "UV 1_280 (mAU)", "Untitled (NaN)", "Untitled (mS/cm)"]


def test_read_unicorn_file_names_a_column_with_data_and_no_header_untitled(tmp_path):
    path = write_header_file(tmp_path / "untitled.asc", [["UV 1_280", "", ""], ["ml", "mAU", ""]],
                             [["1,0", "2,0", "3,0"], ["2,0", "2,5", "3,5"]])
    assert list(read_unicorn_file(path).columns) == ["UV 1_280 (ml)", "UV 1_280 (mAU)", "Untitled (NaN)"]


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


def test_read_unicorn_file_with_data_wider_than_the_header_keeps_the_x_axis_values(tmp_path):
    # Without the right care, pandas takes the first column as the index and moves the values over.
    path = write_header_file(tmp_path / "wide.asc", [["UV 1_280", ""], ["ml", "mAU"]],
                             [["1,0", "10,0", ""], ["2,0", "20,0", ""], ["3,0", "30,0", ""]])
    df = read_unicorn_file(path)
    assert list(df.columns) == ["UV 1_280 (ml)", "UV 1_280 (mAU)"]
    assert df["UV 1_280 (ml)"].tolist() == [1.0, 2.0, 3.0]
    assert df["UV 1_280 (mAU)"].tolist() == [10.0, 20.0, 30.0]
    assert list(df.index) == [0, 1, 2]


def test_read_unicorn_file_with_a_later_data_line_wider_than_the_first_is_read(tmp_path):
    # Used to stop with a ParserError: the width came from the first line of data.
    header = [["UV 1_280", "", ""], ["ml", "mAU", ""]]
    rows = [[f"{i},0", f"{i * 10},0", ""] for i in range(1, 6)] + [["6,0", "60,0", "", "99,0"]]
    path = write_header_file(tmp_path / "ragged.asc", header, rows)
    df = read_unicorn_file(path)
    assert list(df.columns) == ["UV 1_280 (ml)", "UV 1_280 (mAU)", "Untitled (NaN)"]
    assert len(df) == 6
    assert df["UV 1_280 (mAU)"].tolist() == [10.0, 20.0, 30.0, 40.0, 50.0, 60.0]
    assert df["Untitled (NaN)"].iloc[-1] == 99.0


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


def test_column_names_join_the_header_lines_and_end_with_the_unit(tmp_path):
    # The repeated "Chrom.1" line is left out, the value columns take the name of the column before
    # them, and the empty column that the tab at the end of every line creates is dropped.
    path = write_header_file(
        tmp_path / "names.asc",
        [["Chrom.1", "", "Chrom.1", "", ""], ["UV 1_280", "", "Cond", "", ""], ["ml", "mAU", "ml", "mS/cm", ""]],
        [["1,0", "2,0", "1,0", "3,0", ""], ["2,0", "2,5", "2,0", "3,5", ""]])
    assert list(read_unicorn_file(path).columns) == ["UV 1_280 (ml)", "UV 1_280 (mAU)", "Cond (ml)", "Cond (mS/cm)"]


def test_column_names_with_the_unit_equal_to_the_end_of_the_name_end_in_num(tmp_path):
    path = write_header_file(tmp_path / "fraction.asc", [["Fraction", ""], ["ml", "Fraction"]], [["1,5", '"A1"']])
    assert list(read_unicorn_file(path, fractions_num=True).columns) == ["Fraction (ml)", "Fraction (num)"]


def test_column_names_of_a_column_with_only_the_unit_take_the_name_of_the_previous_one(tmp_path):
    path = write_header_file(tmp_path / "log.asc", [["Run Log", ""], ["ml", "mAU"]], [["1,5", '"x"']])
    assert list(read_unicorn_file(path).columns) == ["Run Log (ml)", "Run Log (mAU)"]


def test_column_names_a_word_on_the_units_line_of_a_value_column_is_its_unit(tmp_path):
    # Any word on the units line is the unit, even one that is not known ("Logbook").
    path = write_header_file(tmp_path / "log.asc", [["Run Log", ""], ["ml", "Logbook"]], [["1,5", '"x"']])
    assert list(read_unicorn_file(path).columns) == ["Run Log (ml)", "Run Log (Logbook)"]


def test_new_column_names_a_long_word_on_the_units_line_is_the_unit_but_in_the_name_line_it_is_not():
    # The same word, "absorbância": on the units line (the last cell) it is the unit...
    assert new_column_names([("UV 1_280", "ml"), ("", "absorbância")]) == ["UV 1_280 (ml)", "UV 1_280 (absorbância)"]
    # ...in the name line it is part of the name, and so it is when the units line of the column is blank.
    assert new_column_names([("UV 1_280", "ml"), ("UV absorbância",)]) == ["UV 1_280 (ml)", "UV absorbância"]
    assert new_column_names([("UV 1_280", "ml"), ("UV absorbância", "")]) == ["UV 1_280 (ml)", "UV absorbância"]


def test_read_unicorn_file_fractions_num_off_keeps_the_fraction_unit_of_the_units_line(tmp_path):
    path = write_header_file(tmp_path / "fraction.asc", [["Fraction", ""], ["ml", "Fraction"]], [["1,5", '"A1"']])
    assert list(read_unicorn_file(path, fractions_num=False).columns) == ["Fraction (ml)", "Fraction (Fraction)"]


def test_file_without_the_units_line_keeps_every_data_row(tmp_path):
    # Without the units line, the first data row used to be read as the units and lost.
    header = [["10", "", "10", ""], ["Run:10_UV1_280nm", "", "Run:10_Cond", ""]]
    rows = [[f"{i},0", f"{i * 10},0", f"{i},0", f"15,{i}"] for i in range(1, 11)]
    path = write_header_file(tmp_path / "no_units.asc", header, rows)

    assert len(read_unicorn_file(path)) == 10


def test_file_with_only_the_first_line_as_header_is_read(tmp_path):
    # One header line: each cell has the name and the unit at the end, e.g. "UV 1_280 (_ml)*".
    rows = [[f"{i},5", f"{i * 10},5"] for i in range(1, 11)]
    path = write_header_file(tmp_path / "one_line_header.asc", [["UV 1_280 (_ml)*", "UV 1_280 (_mAU)*"]], rows)

    df = read_unicorn_file(path)

    assert list(df.columns) == ["UV 1_280 (ml)", "UV 1_280 (mAU)"]
    assert len(df) == 10
    assert df.iloc[0, 0] == pytest.approx(1.5)


def test_file_with_one_curve_keeps_the_chromatogram_name_in_the_column_names():
    # With one curve the first line has a single "Chrom.1", which is not a repetition: it stays.
    columns = read_unicorn_file("examples/Superdex 75.asc").columns
    assert list(columns) == ["Chrom.1 UV 1_280 (ml)", "Chrom.1 UV 1_280 (mAU)"]


def test_file_with_many_curves_leaves_the_repeated_chromatogram_name_out_of_the_column_names():
    columns = read_unicorn_file(EXAMPLE_FILE).columns
    assert not [column for column in columns if "Chrom.1" in column]


def test_example_files_are_found():
    # Without files, the parametrized tests would silently run zero times.
    assert len(EXAMPLE_FILES) > 0


def test_column_names_of_example_file():
    # Not every file has fractions or conductivity; here we only check
    # the "name (unit)" format on the example file (read with the fractions in "num", as the standard plot does).
    df = read_unicorn_file(EXAMPLE_FILE, fractions_num=True)
    assert "UV 1_280 (ml)" in df.columns
    assert "UV 1_280 (mAU)" in df.columns
    assert "Fraction (num)" in df.columns


def test_values_of_example_file():
    df = read_unicorn_file(EXAMPLE_FILE)
    first_row = df.iloc[0]
    assert len(df) == 5331
    assert first_row["UV 1_280 (ml)"] == pytest.approx(-0.473063)
    assert first_row["UV 1_280 (mAU)"] == pytest.approx(-0.023458)
    assert first_row["Cond (mS/cm)"] == pytest.approx(16.00425)

@pytest.mark.parametrize("path", EXAMPLE_FILES_WITH_UV)
def test_every_example_file_has_uv_columns_and_data(path):
    df = read_unicorn_file(path)
    # The x axis unit comes from the file: some examples are in minutes.
    elution_unit = find_elution_unit(df.columns)
    volume, absorbance = find_columns(df.columns, "UV", "280", elution_unit=elution_unit)
    assert volume is not None
    assert absorbance is not None
    assert len(df) > 0


def test_find_columns_picks_shortest_names():
    columns = [
        "UV 1_280 (ml)", "UV 1_280 (mAU)",
        "Cond (ml)", "Cond (mS/cm)",
        "UV 1_280_CUT_TEMP@100,BASEM (ml)", "UV 1_280_CUT_TEMP@100,BASEM (mAU)",
    ]
    assert find_columns(columns, "UV", "280") == ("UV 1_280 (ml)", "UV 1_280 (mAU)")


def test_find_columns_ignores_ml_in_run_name():
    # "5ml" in the run name must not turn the absorbance into a volume column.
    columns = ["Run 5ml:10_UV1_280nm (ml)", "Run 5ml:10_UV1_280nm (mAU)"]
    assert find_columns(columns, "UV", "280") == ("Run 5ml:10_UV1_280nm (ml)", "Run 5ml:10_UV1_280nm (mAU)")


def test_find_columns_picks_requested_wavelength():
    columns = ["UV 1_280 (ml)", "UV 1_280 (mAU)", "UV 2_260 (ml)", "UV 2_260 (mAU)"]
    assert find_columns(columns, "UV", "260") == ("UV 2_260 (ml)", "UV 2_260 (mAU)")


def test_find_wavelengths_lists_each_uv_wavelength_once_sorted():
    columns = [
        "UV 2_280 (ml)", "UV 2_280 (mAU)",
        "UV 1_260 (ml)", "UV 1_260 (mAU)",
        "UV 1_280_CUT_TEMP@100,BASEM (ml)", "UV 1_280_CUT_TEMP@100,BASEM (mAU)",
        "Cond (ml)", "Cond (mS/cm)",
    ]
    assert find_wavelengths(columns) == ["260", "280"]


def test_find_wavelengths_reads_old_format_names():
    columns = ["Run:10_UV1_280nm (ml)", "Run:10_UV1_280nm (mAU)", "Run:10_UV2_254nm (ml)", "Run:10_UV2_254nm (mAU)"]
    assert find_wavelengths(columns) == ["254", "280"]


def test_find_wavelengths_sorts_by_number_not_text():
    columns = ["UV 1_1000 (ml)", "UV 1_1000 (mAU)", "UV 2_280 (ml)", "UV 2_280 (mAU)"]
    assert find_wavelengths(columns) == ["280", "1000"]


def test_find_wavelengths_returns_empty_list_without_uv():
    assert find_wavelengths(["Cond (ml)", "Cond (mS/cm)"]) == []


@pytest.mark.parametrize("column, expected", [
    ("UV 1_280 (mAU)", ("UV 1_280", "mAU")),
    ("UV 1_280 - Col B (ml)", ("UV 1_280 - Col B", "ml")),
    ("Untitled (mAU).3", ("Untitled", "mAU")),   # the ".<position>" of a repeated "Untitled" is left out
    ("Run:10_UV1_280nm", ("Run:10_UV1_280nm", "NaN")),   # no unit
])
def test_split_column_name_gives_the_name_and_the_unit_of_a_column(column, expected):
    assert reader.split_column_name(column) == expected


def test_example_file_has_all_curve_columns():
    # Fixed column names that plotting uses for conductivity,
    # gradient and fractions (read with the fractions in "num", as the standard plot does).
    df = read_unicorn_file(EXAMPLE_FILE, fractions_num=True)
    for column in [
        "Cond (ml)", "Cond (mS/cm)",
        "Conc B (ml)", "Conc B (%)",
        "Fraction (ml)", "Fraction (num)",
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
    curves = scan_folder(tmp_path)[3]
    assert reader.table_wavelengths(curves) == ["254", "280"]


def test_table_wavelengths_gives_the_uv_wavelengths_once_sorted_by_number():
    rows = [("a.asc", "UV 1_1000", "mAU", "UV 1_1000", "UV 1_1000 (mAU)", "UV", "1000", "ml"),
            ("a.asc", "UV 1_280", "mAU", "UV 1_280", "UV 1_280 (mAU)", "UV", "280", "ml"),
            ("a.asc", "UV 2_280", "mAU", "UV 2_280", "UV 2_280 (mAU)", "UV", "280", "ml"),
            ("a.asc", "Cond", "mS/cm", "Cond", "Cond (mS/cm)", "Cond", "", "ml")]
    assert reader.table_wavelengths(reader.make_table(rows, ["name", "unit"])) == ["280", "1000"]


def test_table_wavelengths_leaves_out_the_uv_with_no_wavelength():
    rows = [("a.asc", "UV 1_280", "mAU", "UV 1_280", "UV 1_280 (mAU)", "UV", "280", "ml"),
            ("a.asc", "Sample", "mAU", "Sample", "Sample (mAU)", "UV", "", "ml")]
    assert reader.table_wavelengths(reader.make_table(rows, ["name", "unit"])) == ["280"]


def test_table_wavelengths_of_an_empty_table_is_empty():
    assert reader.table_wavelengths(reader.empty_table()) == []


def test_scan_folder_gives_the_files_that_could_not_be_read(tmp_path):
    # The window warns about them when the folder is chosen: file name and the error.
    write_uv_file(tmp_path / "a.asc", ["UV1_280nm"])
    (tmp_path / "c.txt").write_text("not a chromatography file")
    (tmp_path / "notes.doc").write_text("ignored: not .txt or .asc")
    unreadable, _, _, _, _ = scan_folder(tmp_path)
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
    assert reader.column_pieces(["mAU"], x_pieces, in_units_line=True) == ("UV 1_280 ml", "UV 1_280", "mAU")


def test_column_pieces_of_a_value_column_with_no_unit_have_none():
    x_pieces = ("Time min", "Time")
    assert reader.column_pieces(["Sample", "Text"], x_pieces) == ("Sample Text", "Sample Text", None)


def table_row(name, unit, file="a.asc"):
    """A row (file, name, unit, full_name, key, kind, wavelength, x_unit) of a table, with the full name equal to
    the name and the x axis in ml."""
    return (file, name, unit, name, f"{name} ({unit})", "", "", "ml")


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
    ("cond", ("Cond", "")),                     # the patterns of find_columns, with the case ignored
    ("Seconds", ("", "")),                      # "cond" inside another word is not the conductivity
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
    assert classify(("UV 1_280 (ml)", "UV 1_280 (mAU)"),
                    ("UV 2_280 (ml)", "UV 2_280 (mAU)")) == [("UV", "280"), ("UV", "")]
    assert classify(("UV 1_280_CUT_TEMP@100,BASEM (ml)", "UV 1_280_CUT_TEMP@100,BASEM (mAU)"),
                    ("UV 1_280 (ml)", "UV 1_280 (mAU)")) == [("UV", ""), ("UV", "280")]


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
                    ("UV (ml)", "Sample 254 (mAU)")) == [("UV", "254"), ("UV", ""), ("UV", "")]


@pytest.mark.parametrize("path", EXAMPLE_FILES)
def test_search_columns_finds_the_same_curves_as_find_columns_in_the_examples(path):
    # The curve of each kind and wavelength is the one that the plot finds. The other UV curves (e.g.
    # 'UV 1_280_CUT_TEMP@100,BASEM') are UV with no wavelength, so they are not in the comparison.
    columns = new_column_names(reader.read_header_columns(path), default_unit="", fractions_num=False)
    found = {}
    for column, kind in zip(columns[1::2], classify(*zip(columns[0::2], columns[1::2]))):
        if kind[0] and (kind[0] != "UV" or kind[1]):
            found[kind] = column
    unit = find_elution_unit(columns)
    expected = {}
    for kind in ("Cond", "Conc", "Fraction"):
        expected[(kind, "")] = find_columns(columns, kind, elution_unit=unit)[1]
    for wavelength in find_wavelengths(columns):
        expected[("UV", wavelength)] = find_columns(columns, "UV", wavelength, elution_unit=unit)[1]
    assert found == {kind: column for kind, column in expected.items() if column}


def test_search_columns_gives_one_kind_to_a_curve_cond_before_uv():
    # "mAU" would make it UV, but it is Cond already.
    assert classify(("Cond (ml)", "Cond (mAU)")) == [("Cond", "")]


def test_make_table_gives_each_row_once_in_alphabetical_order_ignoring_case():
    # The user_unit and the user_x_unit of every row start as the units of the files (unit and x_unit).
    rows = [table_row("b", "x"), table_row("A", "y"), table_row("b", "x")]
    table = reader.make_table(rows, ["key"])
    assert list(table.columns) == reader.TABLE_COLUMNS
    assert table.values.tolist() == [["a.asc", "A", "y", "A", "A (y)", "", "", "ml", "y", "ml"],
                                     ["a.asc", "b", "x", "b", "b (x)", "", "", "ml", "x", "ml"]]


def test_make_table_sorts_by_the_columns_it_is_told_to():
    rows = [table_row("a", "z"), table_row("a", "y"), table_row("B", "x")]
    table = reader.make_table(rows, ["name", "unit"])
    assert table["key"].tolist() == ["a (y)", "a (z)", "B (x)"]


def test_all_x_column_names_with_full_names_keep_all_the_words_of_the_header():
    columns = [("Time", "min"), ("UV", "mAU"), ("Sample Text", "")]
    assert reader.all_x_column_names(columns) == ["Time (min)", "UV (mAU)", "Sample Text (NaN)"]
    assert reader.all_x_column_names(columns, full_names=True) == ["Time min (min)", "UV mAU (mAU)",
                                                                   "Sample Text (NaN)"]


def test_scan_folder_counts_the_txt_and_asc_files(tmp_path):
    # Readable or not; other extensions are not counted. The window uses it to say how many
    # files were read, or that the folder has none.
    write_uv_file(tmp_path / "a.asc", ["UV1_280nm"])
    (tmp_path / "c.txt").write_text("not a chromatography file")
    (tmp_path / "notes.doc").write_text("ignored: not .txt or .asc")
    assert scan_folder(tmp_path)[1] == 2


def test_scan_folder_of_a_folder_without_txt_or_asc_files_counts_zero(tmp_path):
    (tmp_path / "notes.doc").write_text("ignored: not .txt or .asc")
    unreadable, file_count, units, curves, columns = scan_folder(tmp_path)
    assert (unreadable, file_count, units) == ([], 0, [])
    assert curves.empty and columns.empty
    assert list(curves.columns) == reader.TABLE_COLUMNS
    assert list(columns.columns) == reader.TABLE_COLUMNS


def test_scan_folder_gives_a_text_file_as_unreadable():
    # The folder with the example of a file that is not a chromatography export.
    unreadable, file_count, units, curves, _ = scan_folder("fail examples")
    assert curves.empty
    assert [name for name, _ in unreadable] == ["Invalid file.txt"]
    assert "invalid char" in unreadable[0][1]
    assert file_count == 1
    assert units == []


def test_scan_folder_with_only_readable_files_has_no_unreadable(tmp_path):
    write_uv_file(tmp_path / "a.asc", ["UV1_280nm"])
    assert scan_folder(tmp_path)[0] == []


def test_scan_folder_gives_the_curves_of_every_file_in_order_of_file_and_name(tmp_path):
    # For the lists of the window: a table with the file, the key (the real name of the column), the name and
    # the unit of each curve found in the folder. The same curve in two files has a row for each file.
    write_uv_file(tmp_path / "a.asc", ["UV1_280nm", "UV2_254nm"])
    write_uv_file(tmp_path / "b.asc", ["UV1_280nm"])
    (tmp_path / "c.txt").write_text("not a chromatography file")
    curves = scan_folder(tmp_path)[3]
    assert list(curves.columns) == reader.TABLE_COLUMNS
    # The full name and the key are the ones of the reading with all the words of the header (full_names).
    # The kind and the wavelength come from the names of the columns, as search_columns gives them.
    assert curves.values.tolist() == [
        ["a.asc", "Run:10_UV1_280nm", "mAU", "Run:10_UV1_280nm ml", "Run:10_UV1_280nm ml (mAU)", "UV", "280", "ml",
         "mAU", "ml"],
        ["a.asc", "Run:10_UV2_254nm", "mAU", "Run:10_UV2_254nm ml", "Run:10_UV2_254nm ml (mAU)", "UV", "254", "ml",
         "mAU", "ml"],
        ["b.asc", "Run:10_UV1_280nm", "mAU", "Run:10_UV1_280nm ml", "Run:10_UV1_280nm ml (mAU)", "UV", "280", "ml",
         "mAU", "ml"]]


def test_scan_folder_gives_every_column_read_with_all_x_in_order_of_file_and_name(tmp_path):
    # For the lists of the free x and y columns. A column with no unit has NO_UNIT: the unit of the x
    # axis is chosen only later, and the plot finds the column by this name.
    rows = [["1,0", "10,0", "5,0"], ["2,0", "20,0", "6,0"]]
    write_header_file(tmp_path / "a.asc", [["Time", "UV", "Sample Text"], ["min", "mAU", ""]], rows)
    write_header_file(tmp_path / "b.asc", [["Time", "Temp", "Cond"], ["min", "C", "mS/cm"]], rows)
    (tmp_path / "c.txt").write_text("not a chromatography file")
    columns = scan_folder(tmp_path)[4]
    assert list(columns.columns) == reader.TABLE_COLUMNS
    # The table of the columns has no kind, no wavelength, no x_unit and no user_x_unit: they are only for the curves.
    assert columns.values.tolist() == [
        ["a.asc", "Sample Text", "NaN", "Sample Text", "Sample Text (NaN)", "", "", "", "NaN", ""],
        ["a.asc", "Time", "min", "Time min", "Time min (min)", "", "", "", "min", ""],
        ["a.asc", "UV", "mAU", "UV mAU", "UV mAU (mAU)", "", "", "", "mAU", ""],
        ["b.asc", "Cond", "mS/cm", "Cond mS/cm", "Cond mS/cm (mS/cm)", "", "", "", "mS/cm", ""],
        ["b.asc", "Temp", "C", "Temp C", "Temp C (C)", "", "", "", "C", ""],
        ["b.asc", "Time", "min", "Time min", "Time min (min)", "", "", "", "min", ""]]


def write_x_unit_file(path, x_unit):
    """Small file with one absorbance curve whose x axis is in x_unit."""
    write_header_file(path, [["UV 1_280", ""], [x_unit, "mAU"]], [["1,0", "10,0"], ["2,0", "20,0"]])


def test_replace_x_unit_changes_only_the_unit_of_the_x_axis_columns():
    # The columns come in pairs (x axis, value): the 1st, 3rd... are x axes. The values do not change.
    data = pd.DataFrame([[1.0, 10.0, 2.0, 3.0]], columns=["UV 1_280 (ml)", "UV 1_280 (mAU)", "Cond (ml)", "Cond (mS/cm)"])
    changed = reader.replace_x_unit(data, "min")
    assert list(changed.columns) == ["UV 1_280 (min)", "UV 1_280 (mAU)", "Cond (min)", "Cond (mS/cm)"]
    assert changed.iloc[0].tolist() == [1.0, 10.0, 2.0, 3.0]
    assert list(data.columns)[0] == "UV 1_280 (ml)"  # the original is not changed


def test_replace_x_unit_leaves_alone_a_column_with_no_unit():
    data = pd.DataFrame([[1.0, 2.0]], columns=["Untitled (NaN)", "Untitled (mAU)"])
    assert list(reader.replace_x_unit(data, "min").columns) == ["Untitled (NaN)", "Untitled (mAU)"]


def test_convert_x_unit_divides_by_the_factor_the_x_columns_in_the_source_unit():
    # The factor is a flow (0.5 ml/min): the time is the volume divided by it, so 10 ml are 20 min.
    # A column already in the target unit stays as it is; one in another unit is not touched.
    data = pd.DataFrame([[10.0, 5.0, 3.0, 7.0, 4.0, 1.0]], columns=[
        "UV 1_280 (ml)", "UV 1_280 (mAU)", "Cond (min)", "Cond (mS/cm)", "Conc (CV)", "Conc (%)"])
    converted = reader.convert_x_unit(data, "ml", "min", 0.5)
    assert list(converted.columns) == [
        "UV 1_280 (min)", "UV 1_280 (mAU)", "Cond (min)", "Cond (mS/cm)", "Conc (CV)", "Conc (%)"]
    assert converted.iloc[0].tolist() == [20.0, 5.0, 3.0, 7.0, 4.0, 1.0]
    assert data.iloc[0, 0] == 10.0  # the original is not changed


def test_convert_x_unit_always_divides_so_the_user_gives_the_factor_that_fits_the_units():
    # From min to ml with 2: the factor is the one that the user needs for those units, still a division.
    data = pd.DataFrame([[10.0, 5.0]], columns=["UV 1_280 (min)", "UV 1_280 (mAU)"])
    converted = reader.convert_x_unit(data, "min", "ml", 2)
    assert list(converted.columns) == ["UV 1_280 (ml)", "UV 1_280 (mAU)"]
    assert converted.iloc[0].tolist() == [5.0, 5.0]


@pytest.mark.parametrize("factor", [0, -1, 0.0])
def test_convert_x_unit_needs_a_factor_greater_than_zero(factor):
    data = pd.DataFrame([[10.0, 5.0]], columns=["UV 1_280 (ml)", "UV 1_280 (mAU)"])
    with pytest.raises(ValueError, match="greater than zero"):
        reader.convert_x_unit(data, "ml", "min", factor)


def test_sort_units_puts_ml_first_then_min_then_the_others_alphabetically():
    assert reader.sort_units({"s", "CV", "min", "ml"}) == ["ml", "min", "CV", "s"]
    assert reader.sort_units({"min"}) == ["min"]
    assert reader.sort_units(set()) == []


def test_scan_folder_gives_the_x_axis_units_of_the_files(tmp_path):
    # The window fills the "Detected X Unit(s)" box with them: ml first, then min, then the others.
    write_x_unit_file(tmp_path / "a.asc", "min")
    write_x_unit_file(tmp_path / "b.asc", "ml")
    write_x_unit_file(tmp_path / "c.asc", "CV")
    assert scan_folder(tmp_path)[2] == ["ml", "min", "CV"]


def test_scan_folder_gives_the_unit_of_the_x_axis_of_each_curve_in_x_unit_and_user_x_unit(tmp_path):
    # The unit of the x axis column of the curve in the file; a column with no unit has NO_UNIT. The user_x_unit
    # starts equal to it.
    write_x_unit_file(tmp_path / "a.asc", "min")
    write_x_unit_file(tmp_path / "no_unit.asc", "")
    curves = scan_folder(tmp_path)[3]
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


@pytest.mark.parametrize("path", EXAMPLE_FILES)
def test_reading_only_the_header_gives_the_same_column_names(path):
    # nrows=0 reads only the header (fast, used when listing the wavelengths of a folder):
    # the column names must be the same as when the whole file is read, with no data.
    header_only = read_unicorn_file(path, nrows=0)
    assert list(header_only.columns) == list(read_unicorn_file(path).columns)
    assert len(header_only) == 0


def test_scan_folder_reads_only_the_header_and_once_for_each_file(tmp_path, monkeypatch):
    # Reading whole files could freeze the window when the Source folder is chosen. The four sets of names
    # (curves and free x and y columns, each one also with the full names) come from one reading of the header.
    write_uv_file(tmp_path / "a.asc", ["UV1_280nm"])
    write_uv_file(tmp_path / "b.asc", ["UV1_280nm"])
    header_reads = []
    original = reader.read_header_columns
    monkeypatch.setattr(reader, "read_header_columns", lambda path: header_reads.append(path) or original(path))
    monkeypatch.setattr(reader, "read_unicorn_file", lambda *args, **kwargs: pytest.fail("whole file reading"))
    scan_folder(tmp_path)
    assert len(header_reads) == 2


@pytest.mark.parametrize("path", EXAMPLE_FILES)
def test_read_header_columns_gives_the_names_that_reading_only_the_header_gives(path):
    # The same columns, with the same names, as the four readings that scan_folder did before.
    header = reader.read_header_columns(path)
    for options in [{"default_unit": "", "fractions_num": False},
                    {"default_unit": "", "fractions_num": False, "full_names": True},
                    {"all_x": True},
                    {"all_x": True, "full_names": True}]:
        assert new_column_names(header, **options) == list(read_unicorn_file(path, nrows=0, **options).columns)


def test_read_header_columns_gives_the_cells_of_each_column_without_the_empty_ones(tmp_path):
    # The line of "UV 1_280" has an empty cell (the value column) and every line ends with a tab: that last
    # column has no header, so it is left out (with no data read, as in the reading of only the header).
    path = write_header_file(tmp_path / "a.asc", [["UV 1_280", "", ""], ["ml", "mAU", ""]],
                             [["1,0", "10,0", ""], ["2,0", "20,0", ""]])
    assert reader.read_header_columns(path) == [("UV 1_280", "ml"), ("", "mAU")]


def test_scan_folder_gives_the_fraction_curve_with_the_unit_of_the_file(tmp_path):
    path = write_header_file(tmp_path / "fraction.asc", [["Fraction", ""], ["ml", "Fraction"]], [["1,5", '"A1"']])
    assert scan_folder(tmp_path)[3].values.tolist() == [
        ["fraction.asc", "Fraction", "Fraction", "Fraction ml", "Fraction ml (Fraction)", "Fraction", "", "ml",
         "Fraction", "ml"]]


def test_scan_folder_gives_uv_to_a_curve_found_only_by_the_unit(tmp_path):
    write_header_file(tmp_path / "a.asc", [["Sample", ""], ["ml", "mAU"]], [["1,0", "10,0"]])
    assert scan_folder(tmp_path)[3].values.tolist() == [
        ["a.asc", "Sample", "mAU", "Sample ml", "Sample ml (mAU)", "UV", "", "ml", "mAU", "ml"]]


def test_scan_folder_of_missing_folder_is_empty(tmp_path):
    # A folder that does not exist (e.g. a wrong path typed by the user) gives no
    # curves instead of an error.
    unreadable, file_count, units, curves, columns = scan_folder(tmp_path / "missing")
    assert (unreadable, file_count, units) == ([], 0, [])
    assert curves.empty and columns.empty
    assert list(curves.columns) == reader.TABLE_COLUMNS
    assert list(columns.columns) == reader.TABLE_COLUMNS


def test_find_columns_ignores_wavelength_in_run_name():
    # "280" in the run name is not a UV curve: only "UV<number>_280" counts.
    columns = ["Sample 280:10_Cond (ml)", "Sample 280:10_Cond (mS/cm)"]
    assert find_columns(columns, "UV", "280") == (None, None)


def test_find_columns_does_not_take_a_longer_wavelength():
    # 280 must not match the 2800 curve.
    columns = ["UV 1_2800 (ml)", "UV 1_2800 (mAU)"]
    assert find_columns(columns, "UV", "280") == (None, None)


def test_find_columns_finds_every_curve_in_both_formats():
    # New exports ("Cond") and old ones with a run prefix ("Run:10_Cond"); "Fractions" in plural too.
    columns = [
        "Run:10_Cond (ml)", "Run:10_Cond (mS/cm)",
        "Conc B (ml)", "Conc B (%)",
        "Fractions (ml)", "Fractions ((Fractions))",
    ]
    assert find_columns(columns, "Cond") == ("Run:10_Cond (ml)", "Run:10_Cond (mS/cm)")
    assert find_columns(columns, "Conc") == ("Conc B (ml)", "Conc B (%)")
    assert find_columns(columns, "Fraction") == ("Fractions (ml)", "Fractions ((Fractions))")


def test_find_columns_finds_the_fraction_named_only_frac():
    # "Frac" alone is found too; "Fraction" and "Fractions" still are (see the test above).
    columns = ["Frac (ml)", "Frac (num)"]
    assert find_columns(columns, "Fraction") == ("Frac (ml)", "Frac (num)")


@pytest.mark.parametrize("curve, name, unit", [
    ("Cond", "Conductivity", "mS/cm"),
    ("Conc", "Concentration B", "%"),
])
def test_find_columns_finds_the_curve_with_the_full_word_in_the_name(curve, name, unit):
    # "Cond" and "Conc" are the start of the word: "Conductivity" and "Concentration" are found too.
    columns = [f"{name} (ml)", f"{name} ({unit})"]
    assert find_columns(columns, curve) == (f"{name} (ml)", f"{name} ({unit})")


@pytest.mark.parametrize("curve, name, unit", [
    ("Cond", "cond", "mS/cm"),
    ("Cond", "COND", "mS/cm"),
    ("Conc", "conc b", "%"),
    ("Fraction", "fractions", "Fractions"),
    ("Fraction", "Run:10_frac", "num"),
])
def test_find_columns_finds_the_curve_written_in_lower_or_upper_case(curve, name, unit):
    # Second try of the curve: upper or lower case does not matter.
    columns = [f"{name} (ml)", f"{name} ({unit})"]
    assert find_columns(columns, curve) == (f"{name} (ml)", f"{name} ({unit})")


@pytest.mark.parametrize("curve, name", [
    ("Cond", "Seconds"),
    ("Fraction", "Refractive Index"),
    ("Conc", "inconclusive"),
])
def test_find_columns_does_not_take_the_curve_name_inside_another_word(curve, name):
    # Ignoring the case, "cond" is inside "Seconds" and "frac" inside "Refractive": a letter before it
    # means it is another word.
    assert find_columns([f"{name} (ml)", f"{name} (x)"], curve) == (None, None)


def test_find_columns_prefers_the_curve_name_with_upper_case():
    # The first try (as UNICORN writes it) comes before the one that ignores the case.
    columns = ["cond (ml)", "cond (mS/cm)", "Cond (ml)", "Cond (mS/cm)"]
    assert find_columns(columns, "Cond") == ("Cond (ml)", "Cond (mS/cm)")


def test_find_columns_uses_the_user_pattern_as_plain_text():
    # The user's text is searched as it is: "Conc C" finds the C gradient, not "Conc B",
    # and a "." is a dot, not "any character" as in regex.
    columns = ["Conc B (ml)", "Conc B (%)", "Conc C (ml)", "Conc C (%)", "UV 1_280 (ml)", "UV 1_280 (mAU)"]
    assert find_columns(columns, "Conc", user_pattern="Conc C") == ("Conc C (ml)", "Conc C (%)")
    assert find_columns(columns, "UV", "280", user_pattern="UV.1") == (None, None)


def test_find_columns_tries_the_patterns_in_order(monkeypatch):
    # When the first pattern finds nothing, the next one in the list is tried.
    monkeypatch.setitem(reader.CURVE_PATTERNS, 'Cond', [r'NoSuchCurve', r'(^|_)Cond'])
    assert find_columns(["Cond (ml)", "Cond (mS/cm)"], "Cond") == ("Cond (ml)", "Cond (mS/cm)")


@pytest.mark.parametrize("path", EXAMPLE_FILES)
def test_example_files_have_no_column_without_unit(path):
    # A tab at the end of each line used to create an extra empty column, with no name and no unit.
    assert not [column for column in read_unicorn_file(path).columns if column.startswith(reader.UNTITLED_COLUMN)]


def test_find_columns_prefers_the_curve_with_less_text_after_the_match():
    # A run prefix makes the real curve's name longer than the derived "_CUT_TEMP" curve:
    # the choice must look at the text after the matched part, not the whole name.
    columns = [
        "Desalting HiPrep 2610:10_UV1_280nm (ml)", "Desalting HiPrep 2610:10_UV1_280nm (mAU)",
        "UV 1_280_CUT_TEMP@100,BASEM (ml)", "UV 1_280_CUT_TEMP@100,BASEM (mAU)",
    ]
    assert find_columns(columns, "UV", "280") == (
        "Desalting HiPrep 2610:10_UV1_280nm (ml)", "Desalting HiPrep 2610:10_UV1_280nm (mAU)")


def test_find_columns_falls_back_to_the_wavelength_alone():
    # A UV curve not named "UV<number>_280" is still found by its wavelength (second pattern).
    columns = ["280 (ml)", "280 (mAU)"]
    assert find_columns(columns, "UV", "280") == ("280 (ml)", "280 (mAU)")


def test_find_columns_ignores_curve_names_inside_a_run_name_with_underscore():
    # "_280" and "_Cond" inside the run name (before ":10_") are not curves.
    assert find_columns(["Run_280:10_Cond (ml)", "Run_280:10_Cond (mS/cm)"], "UV", "280") == (None, None)
    assert find_columns(["Test_Cond:10_UV1_280nm (ml)", "Test_Cond:10_UV1_280nm (mAU)"], "Cond") == (None, None)


ELUTION_COLUMNS = [
    "Run Log (ml)", "Run Log (Logbook)",
    "UV 1_330 (min)", "UV 1_330 (mAU)",
    "Cond (ml)", "Cond (mS/cm)",
]


def test_find_elution_unit_takes_the_first_wanted_column_in_the_file():
    # "Run Log" is not wanted and is skipped; the first wanted column is UV 330, in minutes.
    # File order counts, not the order of the wanted curves.
    assert find_elution_unit(ELUTION_COLUMNS, [("UV", "330"), ("Cond", None)]) == "min"
    assert find_elution_unit(ELUTION_COLUMNS, [("Cond", None), ("UV", "330")]) == "min"
    assert find_elution_unit(ELUTION_COLUMNS, [("Cond", None)]) == "ml"


def test_find_elution_unit_without_wanted_curves_is_none():
    assert find_elution_unit(ELUTION_COLUMNS, [("UV", "280")]) is None


def test_find_columns_uses_the_elution_unit_for_the_x_axis():
    # With the x axis in minutes, the curve is found only when the elution unit is "min";
    # the default is still "ml".
    columns = ["UV 1_280 (min)", "UV 1_280 (mAU)"]
    assert find_columns(columns, "UV", "280", elution_unit="min") == ("UV 1_280 (min)", "UV 1_280 (mAU)")
    assert find_columns(columns, "UV", "280") == (None, None)


def test_find_elution_unit_without_curves_takes_the_first_x_axis_with_a_unit():
    # No wanted curve: any curve gives the unit. Columns come in pairs (x axis, value),
    # so only the 1st, 3rd, 5th... columns are x axes; one without unit is skipped.
    columns = [
        "Untitled (NaN)", "Run Log (Logbook)",
        "Injection (min)", "Injection (num)",
        "UV 1_254 (ml)", "UV 1_254 (mAU)",
    ]
    assert find_elution_unit(columns) == "min"
    assert find_elution_unit(["Untitled (NaN)", "Run Log (Logbook)"]) is None


def test_curve_patterns_put_the_wavelength_in_the_patterns():
    # No "{wavelength}" is left in the patterns, and they all have the wavelength.
    patterns = curve_patterns("UV", "280")
    assert patterns
    assert not any('{wavelength}' in pattern for pattern in patterns)
    assert all('280' in pattern for pattern in patterns)
    # A curve without wavelength gets its patterns as they are.
    assert curve_patterns("Cond") == reader.CURVE_PATTERNS['Cond']


def test_columns_by_pattern_gives_first_the_columns_of_the_first_pattern_that_finds_something():
    # As find_columns uses it: the first result is the one that counts. The "UV<number>_280"
    # pattern finds "UV 1_280 (ml)" first, even with a "280 (min)" column in the file.
    columns = ["280 (min)", "UV 1_280 (ml)", "Cond (ml)"]
    _, matching = next(columns_by_pattern(columns, curve_patterns("UV", "280")))
    assert matching == ["UV 1_280 (ml)"]
    # The conductivity is found by its own patterns.
    _, cond_matching = next(columns_by_pattern(columns, curve_patterns("Cond")))
    assert cond_matching == ["Cond (ml)"]


def test_find_columns_finds_a_curve_with_the_chromatogram_name_in_front():
    # "Chrom.1" before the curve name: the strict patterns (name at the start) do not find it,
    # the last, loose one does.
    columns = ["Chrom.1 UV 1_280 (ml)", "Chrom.1 UV 1_280 (mAU)"]
    assert find_columns(columns, "UV", "280") == ("Chrom.1 UV 1_280 (ml)", "Chrom.1 UV 1_280 (mAU)")


def test_columns_by_pattern_leaves_out_the_patterns_that_find_nothing():
    assert list(columns_by_pattern(["Cond (ml)", "Cond (mS/cm)"], curve_patterns("UV", "280"))) == []


def test_find_elution_unit_takes_the_column_of_the_first_pattern_like_find_columns():
    # "280 (min)" only matches the second UV pattern; "UV 1_280 (ml)" matches the first one,
    # which comes first in the list. find_columns uses the "ml" curve, so the unit must be "ml" too.
    columns = ["280 (min)", "280 (mAU)", "UV 1_280 (ml)", "UV 1_280 (mAU)"]
    assert find_columns(columns, "UV", "280") == ("UV 1_280 (ml)", "UV 1_280 (mAU)")
    assert find_elution_unit(columns, [("UV", "280")]) == "ml"
