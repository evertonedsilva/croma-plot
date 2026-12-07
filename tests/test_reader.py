from reader import read_unicorn_file, find_columns, find_wavelengths, find_folder_wavelengths
import glob
import pytest

EXAMPLE_FILE = "examples/Desalting HiPrep.txt"
EXAMPLE_FILES = glob.glob("examples/*.txt") + glob.glob("examples/*.asc")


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

@pytest.mark.parametrize("path", EXAMPLE_FILES)
def test_every_example_file_has_uv_columns_and_data(path):
    df = read_unicorn_file(path)
    volume, absorbance = find_columns(df.columns, "280")
    assert volume is not None
    assert absorbance is not None
    assert len(df) > 0


def test_find_columns_picks_shortest_names():
    columns = [
        "UV 1_280 (ml)", "UV 1_280 (mAU)",
        "Cond (ml)", "Cond (mS/cm)",
        "UV 1_280_CUT_TEMP@100,BASEM (ml)", "UV 1_280_CUT_TEMP@100,BASEM (mAU)",
    ]
    assert find_columns(columns, "280") == ("UV 1_280 (ml)", "UV 1_280 (mAU)")


def test_find_columns_ignores_ml_in_run_name():
    # "5ml" in the run name must not turn the absorbance into a volume column.
    columns = ["Run 5ml:10_UV1_280nm (ml)", "Run 5ml:10_UV1_280nm (mAU)"]
    assert find_columns(columns, "280") == ("Run 5ml:10_UV1_280nm (ml)", "Run 5ml:10_UV1_280nm (mAU)")


def test_find_columns_picks_requested_wavelength():
    columns = ["UV 1_280 (ml)", "UV 1_280 (mAU)", "UV 2_260 (ml)", "UV 2_260 (mAU)"]
    assert find_columns(columns, "260") == ("UV 2_260 (ml)", "UV 2_260 (mAU)")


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


def test_find_folder_wavelengths_of_missing_folder_is_empty(tmp_path):
    # A folder that does not exist (e.g. a wrong path typed by the user) gives no
    # wavelengths instead of an error.
    assert find_folder_wavelengths(tmp_path / "missing") == []
