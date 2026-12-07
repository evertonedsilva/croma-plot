"""Leitura de arquivos exportados pelo ÄKTA/Unicorn (.txt ou .asc, tabulado)."""
import pandas as pd


def read_unicorn_file(caminho_arquivo):
    """Lê um arquivo do Unicorn e devolve um DataFrame com colunas de nível único.

    O arquivo tem duas linhas de cabeçalho (nome da curva e unidade). Cada curva
    ocupa duas colunas: o eixo x (ml) e o valor. As colunas viram, por exemplo,
    'UV 1_280 (ml)' e 'UV 1_280 (mAU)'. Quando a segunda coluna tem a mesma
    unidade do nome (ex.: Fraction/Fraction), ela vira 'Fraction (num)'.
    Também lê exportações antigas (.asc, sem UTF-16, com vírgula decimal).
    """
    # UTF-16 files start with a byte order mark; older exports are plain text.
    with open(caminho_arquivo, 'rb') as file:
        encoding = 'utf-16' if file.read(2) in (b'\xff\xfe', b'\xfe\xff') else 'latin-1'
    # skipinitialspace: older exports put spaces before values (' "F2"', ' mAU').
    df = pd.read_table(caminho_arquivo, header=[1, 2], encoding=encoding, skipinitialspace=True)
    df.columns = df.columns.to_flat_index()

    new_columns = []
    ref_x = ''
    for col in df.columns:
        if ref_x == col[1]:
            new_columns.append(ref_x + ' (num)')
        elif 'Unnamed' in col[0]:
            new_columns.append(ref_x + ' (' + col[1] + ')')
        else:
            new_columns.append(col[0] + ' (' + col[1] + ')')
            ref_x = col[0]
    df.columns = new_columns

    # Columns read as text may be numbers with a decimal comma ("3,679"):
    # convert them. Columns with real text (e.g. fraction names) stay as they are.
    for column in df.columns:
        if not pd.api.types.is_numeric_dtype(df[column]):
            converted = pd.to_numeric(df[column].str.replace(',', '.'), errors='coerce')
            if converted.notna().sum() == df[column].notna().sum():
                df[column] = converted
    return df


def find_columns(columns, keyword):
    """Return a tuple of strings (volume, value) with the column names of the
    curve whose name contains keyword, e.g. "280", "Cond", "Conc" or "Fraction".
    Returns (None, None) if the curve is missing from the file.
    """
    matching = [column for column in columns if keyword in column]
    # Look only at the unit at the end: the run name may also contain "ml" (e.g. "5ml").
    volume_columns = [column for column in matching if column.endswith('(ml)')]
    value_columns = [column for column in matching if not column.endswith('(ml)')]
    if not volume_columns or not value_columns:
        return None, None

    # Several columns may match (e.g. 'UV 1_280_CUT_TEMP@100,BASEM (mAU)'):
    # use the one with the least text after the keyword.
    def text_after_keyword(column):
        return len(column.split(keyword)[-1])

    return min(volume_columns, key=text_after_keyword), min(value_columns, key=text_after_keyword)
