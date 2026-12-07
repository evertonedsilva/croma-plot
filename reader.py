"""Reading of files exported by ÄKTA/Unicorn (.txt or .asc, tab-separated)."""
import os
import re

import pandas as pd


def read_unicorn_file(file_path):
    """Read a Unicorn file and return a DataFrame with single-level columns.

    The file has two header lines (curve name and unit). Each curve takes two
    columns: the x axis (ml) and the value. The columns become, for example,
    'UV 1_280 (ml)' and 'UV 1_280 (mAU)'. When the second column has the same
    unit as the name (e.g. Fraction/Fraction), it becomes 'Fraction (num)'.
    Also reads older exports (.asc, not UTF-16, with decimal comma).
    """
    # UTF-16 files start with a byte order mark; older exports are plain text.
    with open(file_path, 'rb') as file:
        encoding = 'utf-16' if file.read(2) in (b'\xff\xfe', b'\xfe\xff') else 'latin-1'
    # skipinitialspace: older exports put spaces before values (' "F2"', ' mAU').
    df = pd.read_table(file_path, header=[1, 2], encoding=encoding, skipinitialspace=True)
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


def find_wavelengths(columns):
    """Return the UV wavelengths in the column names, e.g. ["260", "280"].

    Each wavelength appears once, sorted by number. Names look like
    'UV 1_280 (mAU)' or, in older exports, 'Run:10_UV1_280nm (mAU)'.
    """
    wavelengths = set()
    for column in columns:
        match = re.search(r'UV ?\d+_(\d+)', column)
        if match:
            wavelengths.add(match.group(1))
    return sorted(wavelengths, key=int)


def find_folder_wavelengths(folder):
    """Return the UV wavelengths of every .txt/.asc file in folder, e.g. ["254", "280"].

    Files that cannot be read are skipped; a missing folder gives [].
    """
    if not os.path.isdir(folder):
        return []
    wavelengths = set()
    for name in os.listdir(folder):
        if name.endswith(('.txt', '.asc')):
            try:
                wavelengths.update(find_wavelengths(read_unicorn_file(os.path.join(folder, name)).columns))
            except Exception:
                pass  # Not a Unicorn file: read_files reports it when plotting.
    return sorted(wavelengths, key=int)
