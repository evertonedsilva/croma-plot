from reader import read_unicorn_file, find_absorbance_columns
import glob
import pytest

EXAMPLE_FILE = "exemples/Desalting HiPrep 2610.txt"
EXAMPLE_FILES = glob.glob("exemples/*.txt")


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
    assert "UV 1_280 (ml)" in df.columns
    assert "UV 1_280 (mAU)" in df.columns
    assert len(df) > 0


def test_find_absorbance_columns_picks_shortest_names():
    columns = [
        "UV 1_280 (ml)", "UV 1_280 (mAU)",
        "Cond (ml)", "Cond (mS/cm)",
        "UV 1_280_CUT_TEMP@100,BASEM (ml)", "UV 1_280_CUT_TEMP@100,BASEM (mAU)",
    ]
    assert find_absorbance_columns(columns, "280") == ("UV 1_280 (ml)", "UV 1_280 (mAU)")


def test_find_absorbance_columns_picks_requested_wavelength():
    columns = ["UV 1_280 (ml)", "UV 1_280 (mAU)", "UV 2_260 (ml)", "UV 2_260 (mAU)"]
    assert find_absorbance_columns(columns, "260") == ("UV 2_260 (ml)", "UV 2_260 (mAU)")