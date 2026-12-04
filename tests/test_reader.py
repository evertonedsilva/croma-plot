from reader import read_unicorn_file

ARQUIVO = "exemples/Desalting HiPrep 2610.txt"


def test_nomes_das_colunas_do_arquivo_de_exemplo():
    # Not every file has fractions or conductivity; here we only check
    # the "name (unit)" format on the example file.
    df = read_unicorn_file(ARQUIVO)
    assert "UV 1_280 (ml)" in df.columns
    assert "UV 1_280 (mAU)" in df.columns
    assert "Fraction (num)" in df.columns