from reader import read_unicorn_file
import glob
import pytest

ARQUIVO = "exemples/Desalting HiPrep 2610.txt"
EXAMPLE_FILES = glob.glob("exemples/*.txt")


def test_nomes_das_colunas_do_arquivo_de_exemplo():
    # Not every file has fractions or conductivity; here we only check
    # the "name (unit)" format on the example file.
    df = read_unicorn_file(ARQUIVO)
    assert "UV 1_280 (ml)" in df.columns
    assert "UV 1_280 (mAU)" in df.columns
    assert "Fraction (num)" in df.columns

# Runs once per example file (pytest "parametrize"), so a new file in
# exemples/ is tested automatically.
@pytest.mark.parametrize("path", EXAMPLE_FILES)
def test_every_example_file_has_uv_columns_and_data(path):
    df = read_unicorn_file(path)
    assert "UV 1_280 (ml)" in df.columns
    assert "UV 1_280 (mAU)" in df.columns
    assert len(df) > 0