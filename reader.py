"""Reading of files exported by ÄKTA/Unicorn (.txt or .asc, tab-separated)."""
import os
import re
from itertools import islice

import pandas as pd

# How many lines at the start of a file are looked at to find where the header ends.
HEADER_SEARCH_LINES = 20
# How many lines of data, after the header, are checked to see if the file is a chromatography export.
DATA_CHECK_LINES = 20

# A number with decimal comma or point and an optional exponent: "-0,048", "15.83", "1e-05".
NUMBER_PATTERN = re.compile(r'[+-]?(?:\d+(?:[.,]\d*)?|[.,]\d+)(?:[eE][+-]?\d+)?')

# Name of a column with no name in the header; with no unit either, it is UNTITLED_COLUMN.
UNTITLED_NAME = "Untitled"
UNTITLED_COLUMN = f"{UNTITLED_NAME} (NaN)"


def is_number(cell):
    """True if the whole cell is a number, with decimal comma or point, e.g. "-0,048" or "15.83".

    Text with digits ("UV 1_280"), "nan", "inf" and empty cells are not numbers.
    """
    return NUMBER_PATTERN.fullmatch(cell.strip()) is not None


def find_header_size(lines):
    """Number of header lines: the lines before the first line of data.

    lines are the first lines of the file, each one a list of cells. A line is data if any of its cells
    is a number (the x axis column always is, even in a file with only fractions).
    The search starts at the 2nd line: the 1st one is always header, and older exports
    may have numbers in it.
    """
    for index in range(1, len(lines)):
        if any(is_number(cell) for cell in lines[index]):
            return index
    raise ValueError(f"no data found in the first {HEADER_SEARCH_LINES} lines")


def take_data_lines(lines, header_size):
    """The first DATA_CHECK_LINES lines after the header, as (line number, cells).

    lines are the first lines of the file, each one a list of cells. The line number counts from 1
    at the start of the file, header included. With fewer lines of data, only the lines there are.
    """
    data_lines = lines[header_size:header_size + DATA_CHECK_LINES]
    return list(enumerate(data_lines, start=header_size + 1))


def check_first_x_column(data_lines):
    """Raise ValueError if the first cell (the x axis column) of a line of data is not a number.

    data_lines are (line number, cells), as take_data_lines gives. A blank cell is accepted, so an
    empty line is too (the plot ignores it as well): only text proves that the file is not an export.
    """
    for number, cells in data_lines:
        x_cell = cells[0].strip()
        if x_cell and not is_number(x_cell):
            raise ValueError(f"invalid char (line {number})")


def exclude_monotone_line(header_lines):
    """Indices of the first header lines (lists of cells) that are monotone, up to the first that is not.

    A line is monotone when it has 2 or more words that are all the same, e.g. "Chrom.1 Chrom.1
    Chrom.1": the name of the chromatogram, repeated. A line with a single word (a file with one
    curve) or with different words is not. The last header line, the units, is never taken.
    """
    monotone = []
    for index, line in enumerate(header_lines[:-1]):
        words = [cell.strip() for cell in line if cell.strip()]
        if not (len(words) >= 2 and len(set(words)) == 1):
            break
        monotone.append(index)
    return monotone


def clean_unit(text):
    """Unit without the special characters at its ends: "(_ml)*" -> "ml". "mS/cm" and "%B" stay."""
    return re.sub(r'^(?:[^\w%]|_)+|(?:[^\w%]|_)+$', '', text)


def drop_empty_columns(df, columns):
    """The DataFrame and the columns (tuples of header cells) without the empty column at the end.

    Some exports end every line with a tab, which adds a column with no header ("Unnamed" in
    every cell). It is dropped only if it is also empty, so no data is lost.
    """
    kept = [i for i, col in enumerate(columns)
            if not (all('Unnamed' in cell for cell in col) and df.iloc[:, i].isna().all())]
    return df.iloc[:, kept], [columns[i] for i in kept]


def new_column_names(columns):
    """Names "<name> (<unit>)" of the columns, each one a tuple with a cell per header line.

    The cells that are not "Unnamed" are joined and the last word is the unit. Columns come in
    pairs (x axis, value): a value column (2nd, 4th...) with only the unit takes the name of the x
    axis column right before it, and only that one. Any other column with no name is "Untitled".
    A unit equal to the end of the name becomes "num" (e.g. Fraction/Fraction). A column with no
    name and no unit is "Untitled (NaN)". The names "Untitled ..." that repeat get ".<position>"
    at the end, so every name stays different.
    """
    new_columns = []
    ref_x = ''  # name that the column before leaves for this one; forgotten right after
    for i, col in enumerate(columns):
        borrowed_name, ref_x = ref_x, ''
        words = ' '.join(cell for cell in col if 'Unnamed' not in cell).split()
        if not words:
            column = UNTITLED_COLUMN
        else:
            unit = clean_unit(words[-1])
            name = ' '.join(words[:-1])
            if name:
                ref_x = name
            else:
                is_value_column = i % 2 == 1
                name = borrowed_name if is_value_column and borrowed_name else UNTITLED_NAME
            if name.split()[-1:] == [unit]:
                unit = 'num'
            column = f"{name} ({unit})".strip()
        if column.startswith(UNTITLED_NAME) and column in new_columns:
            column = f"{column}.{i}"
        new_columns.append(column)
    return new_columns


def read_unicorn_file(file_path, nrows=None):
    """Read a Unicorn file and return a DataFrame with single-level columns.

    nrows: number of data rows to read; None reads all, 0 only the header (column names).

    The header goes from the first line to the line before the first one with a number
    (see find_header_size), without the first lines that only repeat a word (see
    exclude_monotone_line): usually the curve name and the unit, but there may be only one line.
    The cells of each column are joined and the last word is the unit. Each curve takes two
    columns: the x axis (ml) and the value. The columns become, for example,
    'UV 1_280 (ml)' and 'UV 1_280 (mAU)'. When the unit is the same as the end of the name
    (e.g. Fraction/Fraction), it becomes 'Fraction (num)'.
    Also reads older exports (.asc, not UTF-16, with decimal comma).

    Raises ValueError if the file is not an export: a line of the first DATA_CHECK_LINES after the
    header that starts with text instead of a number (see check_first_x_column) is "invalid char (line N)".
    """
    # UTF-16 files start with a byte order mark; older exports are plain text.
    with open(file_path, 'rb') as file:
        encoding = 'utf-16' if file.read(2) in (b'\xff\xfe', b'\xfe\xff') else 'latin-1'
    with open(file_path, encoding=encoding) as file:
        # The lines to find the header and, after it, the lines of data to check: read once.
        first_lines = [line.rstrip('\r\n').split('\t')
                       for line in islice(file, HEADER_SEARCH_LINES + DATA_CHECK_LINES)]
    header_size = find_header_size(first_lines[:HEADER_SEARCH_LINES])
    check_first_x_column(take_data_lines(first_lines, header_size))
    header_lines = first_lines[:header_size]
    first_header_line = len(exclude_monotone_line(header_lines))
    # skipinitialspace: older exports put spaces before values (' "F2"', ' mAU').
    df = pd.read_table(file_path, header=list(range(first_header_line, header_size)), encoding=encoding,
                       skipinitialspace=True, nrows=nrows)
    # Several header lines give each column as a tuple of cells; a single one gives text.
    columns = [col if isinstance(col, tuple) else (col,) for col in df.columns]
    df, columns = drop_empty_columns(df, columns)
    df.columns = new_column_names(columns)

    # Columns read as text may be numbers with a decimal comma ("3,679"):
    # convert them. Columns with real text (e.g. fraction names) stay as they are.
    for column in df.columns:
        if not pd.api.types.is_numeric_dtype(df[column]):
            converted = pd.to_numeric(df[column].str.replace(',', '.'), errors='coerce')
            if converted.notna().sum() == df[column].notna().sum():
                df[column] = converted
    return df


# Regex patterns of the column names of each curve, tried in order: the first one that
# finds the curve is used. {wavelength} is replaced by the wavelength, e.g. 280.
# The name can be anywhere in the column name ("UV 1_280", "Chrom.1 UV 1_280", "Run:10_UV1_280nm"),
# but with no special character (anything that is not a letter, digit, "_" or space) next to it,
# so text in the run name ("Sample 280:10_Cond") is not taken. For the wavelength, no digit
# next to it either (280 is not 2800 nor 1280).
CURVE_PATTERNS = {
    'UV': [r'(?<![^\w ]|\d)UV ?\d+_{wavelength}(?![^\w ]|\d)',
           r'(?<![^\w ]|\d){wavelength}(?![^\w ]|\d)'],
    'Cond': [r'Cond(?![^\w ])'],
    'Conc': [r'Conc(?![^\w ])'],
    'Fraction': [r'Frac(?![^\w ])'],
}


def curve_patterns(curve, wavelength=None):
    """Regex patterns of a curve, in the order they are tried, with the wavelength put in."""
    # replace, not format: regex patterns may have other braces, e.g. \d{3}.
    return [pattern.replace('{wavelength}', str(wavelength)) for pattern in CURVE_PATTERNS[curve]]


def columns_by_pattern(columns, patterns):
    """For each pattern, in order, yield (pattern, columns that match it), in file order.

    Patterns that match no column are left out.
    """
    for pattern in patterns:
        matching = [column for column in columns if re.search(pattern, column)]
        if matching:
            yield pattern, matching


def find_elution_unit(columns, curves=None):
    """Return the unit of the x axis, e.g. "ml" or "min", or None if it is not found.

    curves are the wanted curves, e.g. [("UV", "330"), ("Cond", None)]. For each curve, its
    column is the first one, in file order, that matches its first pattern that finds anything
    (the same patterns, in the same order, as find_columns). The unit is taken from the first of
    these columns in the file: each curve starts with its x axis column, e.g. 'UV 1_330 (min)' -> "min".
    Without curves, any curve counts: the first x axis column (1st, 3rd, 5th...) with a unit.
    """
    columns = list(columns)
    if curves is None:
        # Columns come in pairs (x axis, value); a column with no name and no unit is "Untitled (NaN)".
        x_columns = [column for column in columns[::2] if not column.startswith(UNTITLED_COLUMN)]
    else:
        x_columns = []
        for curve, wavelength in curves:
            # The first column of the first pattern that finds the curve.
            for _, matching in columns_by_pattern(columns, curve_patterns(curve, wavelength)):
                x_columns.append(matching[0])
                break
        x_columns.sort(key=columns.index)
    if not x_columns:
        return None
    # read_unicorn_file always ends the name with the unit in parentheses.
    return re.search(r'\(([^()]*)\)$', x_columns[0]).group(1)


def find_columns(columns, curve, wavelength=None, user_pattern=None, elution_unit='ml'):
    """Return a tuple of strings (volume, value) with the column names of a curve.

    curve is "UV" (with wavelength, e.g. "280"), "Cond", "Conc" or "Fraction".
    user_pattern, if given, is plain text searched in the column names instead
    of CURVE_PATTERNS; curve and wavelength are then not used.
    elution_unit is the unit of the x axis column, e.g. "ml" or "min" (see find_elution_unit).
    Returns (None, None) if the curve is missing from the file.
    """
    if user_pattern is not None:
        patterns = [re.escape(user_pattern)]
    else:
        patterns = curve_patterns(curve, wavelength)

    for pattern, matching in columns_by_pattern(columns, patterns):
        # Look only at the unit at the end: the run name may also contain "ml" (e.g. "5ml").
        volume_columns = [column for column in matching if column.endswith(f'({elution_unit})')]
        value_columns = [column for column in matching if not column.endswith(f'({elution_unit})')]
        if volume_columns and value_columns:
            # Several columns may match (e.g. 'UV 1_280_CUT_TEMP@100,BASEM (mAU)'): use the one
            # with the least text after the matched part (the run name before it does not count);
            # on a tie, the first one.
            def text_after_match(column):
                return len(column) - re.search(pattern, column).end()

            return min(volume_columns, key=text_after_match), min(value_columns, key=text_after_match)
    return None, None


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
    """Return (wavelengths, unreadable, file_count) of the .txt/.asc files in folder.

    wavelengths are the UV wavelengths of every file, e.g. ["254", "280"]. unreadable are the
    files that could not be read, as (file name, error message); they do not stop the others.
    file_count is how many .txt/.asc files the folder has, readable or not.
    A missing folder gives ([], [], 0).
    """
    if not os.path.isdir(folder):
        return [], [], 0
    wavelengths = set()
    unreadable = []
    file_count = 0
    for name in os.listdir(folder):
        if name.endswith(('.txt', '.asc')):
            file_count += 1
            try:
                # Only the header: reading whole files could freeze the window.
                columns = read_unicorn_file(os.path.join(folder, name), nrows=0).columns
                wavelengths.update(find_wavelengths(columns))
            except Exception as error:
                unreadable.append((name, str(error)))
    return sorted(wavelengths, key=int), unreadable, file_count
