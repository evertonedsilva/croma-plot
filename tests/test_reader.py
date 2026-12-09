import reader
from reader import (read_unicorn_file, find_columns, find_wavelengths, find_folder_wavelengths, find_elution_unit,
                    curve_patterns, columns_by_pattern)
import glob
import pytest

EXAMPLE_FILE = "examples/Desalting HiPrep.txt"
EXAMPLE_FILES = glob.glob("examples/*.txt") + glob.glob("examples/*.asc")
# "frac only" has fractions and no absorbance, so it is left out of the UV test.
EXAMPLE_FILES_WITH_UV = [path for path in EXAMPLE_FILES if "frac only" not in path]


def test_example_files_are_found():
    # Without files, the parametrized tests would silently run zero times.
    assert len(EXAMPLE_FILES) > 0


def test_column_names_of_example_file():
    # Not every file has fractions or conductivity; here we only check
    # the "name (unit)" format on the example file.
    df = read_unicorn_file(EXAMPLE_FILE)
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


def test_example_file_has_all_curve_columns():
    # Fixed column names that plotting uses for conductivity,
    # gradient and fractions.
    df = read_unicorn_file(EXAMPLE_FILE)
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


def test_find_folder_wavelengths_joins_every_file_and_skips_bad_ones(tmp_path):
    # The boxes of the window list the wavelengths of all files in the folder.
    write_uv_file(tmp_path / "a.asc", ["UV1_280nm"])
    write_uv_file(tmp_path / "b.asc", ["UV1_280nm", "UV2_254nm"])
    (tmp_path / "c.txt").write_text("not a chromatography file")
    (tmp_path / "notes.doc").write_text("ignored: not .txt or .asc")
    assert find_folder_wavelengths(tmp_path) == ["254", "280"]


@pytest.mark.parametrize("path", EXAMPLE_FILES)
def test_reading_only_the_header_gives_the_same_column_names(path):
    # nrows=0 reads only the header (fast, used when listing the wavelengths of a folder):
    # the column names must be the same as when the whole file is read, with no data.
    header_only = read_unicorn_file(path, nrows=0)
    assert list(header_only.columns) == list(read_unicorn_file(path).columns)
    assert len(header_only) == 0


def test_find_folder_wavelengths_reads_only_the_header(tmp_path, monkeypatch):
    # Reading whole files could freeze the window when the Source folder is chosen.
    write_uv_file(tmp_path / "a.asc", ["UV1_280nm"])
    calls = []
    original = reader.read_unicorn_file
    monkeypatch.setattr(reader, "read_unicorn_file",
                        lambda path, **kwargs: calls.append(kwargs) or original(path, **kwargs))
    assert find_folder_wavelengths(tmp_path) == ["280"]
    assert calls == [{"nrows": 0}]


def test_find_folder_wavelengths_of_missing_folder_is_empty(tmp_path):
    # A folder that does not exist (e.g. a wrong path typed by the user) gives no
    # wavelengths instead of an error.
    assert find_folder_wavelengths(tmp_path / "missing") == []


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
    # A tab at the end of each line used to create an extra empty "Unnamed" column.
    assert not [column for column in read_unicorn_file(path).columns if 'Unnamed' in column]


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
        "Run Log (Unnamed: 0_level_1)", "Run Log (Logbook)",
        "Injection (min)", "Injection (num)",
        "UV 1_254 (ml)", "UV 1_254 (mAU)",
    ]
    assert find_elution_unit(columns) == "min"
    assert find_elution_unit(["Run Log (Unnamed: 0_level_1)", "Run Log (Logbook)"]) is None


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
