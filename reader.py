"""Reading of files exported by ÄKTA/Unicorn (.txt or .asc, tab-separated)."""
import os
import re
from collections import Counter, namedtuple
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

# The unit of the x axis: what the last word of its header can be.
# Up to this many characters, or with "/" or "^" (m/s^2), it is accepted as it is.
SHORT_UNIT_MAX_LENGTH = 3
# The text that means "no unit": used when the header has no unit and the user did not give one.
# It is shown in the plot, as "Elution (NaN)", like the "Untitled (NaN)" columns.
NO_UNIT = 'NaN'
# Longer units, searched in the last word (not inside other words: "min" is not in "minimum").
# Units of one letter (s, h, l) are not here: they are short, so they are accepted as they are.
UNIT_VOCABULARY = (
    'ml', 'milliliters', 'milliliter', 'mililitros', 'mililitro', 'millilitres', 'millilitre',
    'min', 'minutes', 'minute', 'minutos', 'minuto',
    'CV',
    'liters', 'liter', 'litros', 'litro', 'litres', 'litre',
    'sec', 'seconds', 'second', 'segundos', 'segundo',
    'hr', 'hours', 'hour', 'horas', 'hora',
    'volumes', 'volume',
)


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


def header_columns(header_lines, width):
    """The cells of each of the width columns, as tuples with a cell per header line, without spaces.

    header_lines are lists of cells. The width is the one of the data: a header line with fewer
    cells gives blank cells (""), and the extra cells of a longer one are left out.
    """
    return [tuple(line[j].strip() if j < len(line) else '' for line in header_lines) for j in range(width)]


def drop_empty_columns(df, columns):
    """The DataFrame and the columns (tuples of header cells) without the empty columns.

    Some exports end every line with a tab, which adds a column with no header (all cells blank).
    It is dropped only if it is also empty, so no data is lost.
    """
    kept = [i for i, col in enumerate(columns) if any(col) or df.iloc[:, i].notna().any()]
    return df.iloc[:, kept], [columns[i] for i in kept]


def find_unit_in_vocabulary(text):
    """The first entry of UNIT_VOCABULARY found in text, as written there, or None.

    An entry counts only with no letter right before or after it (digits and symbols may be
    there): "corrida1CV091226" has "CV", but "minimum" has no "min". Upper or lower case.
    """
    for entry in UNIT_VOCABULARY:
        match = re.search(rf'(?<![^\W\d_]){re.escape(entry)}(?![^\W\d_])', text, re.IGNORECASE)
        if match:
            return match.group()
    return None


def is_accepted_unit(word):
    """True if the word (already without the special characters at its ends) is accepted as a unit.

    Not only digits, and short (see SHORT_UNIT_MAX_LENGTH) or with "/" or "^", or the whole word is an
    entry of the vocabulary.
    """
    if not word or is_number(word):
        return False
    return (len(word) <= SHORT_UNIT_MAX_LENGTH or '/' in word or '^' in word
            or find_unit_in_vocabulary(word) == word)


def is_fraction_unit(word):
    """True if the word means a fraction: "Frac", "Fraction" or "Fractions", in any case."""
    return re.fullmatch(r'frac(?:tions?)?', word, re.IGNORECASE) is not None


def split_x_name_and_unit(words, default_unit=NO_UNIT):
    """(name, unit) of an x axis column, from the words of its header (the last word has the unit).

    The last word, without the special characters at its ends, is the unit when it is accepted
    (see is_accepted_unit). The unit leaves the name only when it is the whole last word; one found
    inside a longer word ("corrida1CV091226") stays in the name. If there is no unit, it is
    default_unit (the user's choice; NO_UNIT if none) and the name has all the words.
    """
    last_word = clean_unit(words[-1])
    if is_accepted_unit(last_word):
        return ' '.join(words[:-1]), last_word
    if last_word and not is_number(last_word):
        unit = find_unit_in_vocabulary(last_word)
        if unit:
            return ' '.join(words), unit
    return ' '.join(words), default_unit


def is_buffer_letter(words):
    """True if the last word is the letter of a buffer after "Conc" ("Conc B", "Run:10_Conc B"): part of the
    name, not a unit."""
    return len(words) > 1 and words[-2].lower().endswith('conc') and len(words[-1]) == 1 and words[-1].isalpha()


def split_value_name_and_unit(words, x_name, fractions_num=False, last_word_in_units_line=False):
    """(name, unit) of a value column (a curve), from the words of its header; the unit is None if it has none.

    x_name is the name of the x axis column right before it. last_word_in_units_line: the last word is
    in the last header line of the column (the units line); then it is the unit, whatever it is
    ("absorbância"). Otherwise the last word, without the special characters at its ends, is the unit
    only when it is accepted (see is_accepted_unit) and it is not the letter of "Conc B" (is_buffer_letter).
    With no name of its own, the column takes x_name.
    A last word that is not a unit stays in the name: the column has no unit, so the name is alone, and it
    is different from the x axis column ("UV 1_280 (NaN)").
    A fraction unit ("Frac", "Fraction"...) is "num", only with fractions_num. A header that only
    repeats x_name (pandas adds ".1" to a repeat) has no unit, or "num" if it ends in a fraction word;
    unless its last word is a unit ("pH" after "pH"), which is then the unit.
    """
    last_word = clean_unit(words[-1]) if words else ''
    is_unit = last_word and (last_word_in_units_line or (is_accepted_unit(last_word) and not is_buffer_letter(words)))
    repeats_x_name = re.sub(r'\.\d+$', '', ' '.join(words)) == x_name and not is_unit
    if not words or repeats_x_name:
        ends_in_fraction = fractions_num and bool(x_name) and is_fraction_unit(x_name.split()[-1])
        return x_name, 'num' if ends_in_fraction else None
    if fractions_num and is_fraction_unit(last_word):
        return ' '.join(words[:-1]) or x_name, 'num'
    if is_unit:
        return ' '.join(words[:-1]) or x_name, last_word
    return ' '.join(words), None


def column_pieces(words, x_pieces=None, default_unit=NO_UNIT, fractions_num=False, in_units_line=False):
    """(full_name, name, unit) of a column, from the words of its header.

    full_name is the name of the column as if the unit that was found were wrong: an x axis column keeps all its
    words ("UV 1_280 ml"), the word of the unit too. name has not the word that is the unit ("UV 1_280"), and unit
    is the one found ("ml"; None if a value column has none).
    x_pieces is None for an x axis column (1st, 3rd...). For a value column (2nd, 4th...) it is the
    (full_name, name) of the x axis column right before it: a value column with no name of its own takes them.
    default_unit, fractions_num and in_units_line are as in split_x_name_and_unit and split_value_name_and_unit.
    """
    if x_pieces is None:
        if not words:
            return '', '', None
        name, unit = split_x_name_and_unit(words, default_unit)
        return ' '.join(words), name, unit
    x_full_name, x_name = x_pieces
    full_name, _ = split_value_name_and_unit(words, x_full_name, fractions_num, in_units_line)
    name, unit = split_value_name_and_unit(words, x_name, fractions_num, in_units_line)
    return full_name, name, unit


def column_letter(position):
    """Letter of a column from its position (0 is the 1st), as in a spreadsheet: A ... Z, AA, AB ..."""
    letters = ''
    position += 1
    while position:
        position, rest = divmod(position - 1, 26)
        letters = chr(ord('A') + rest) + letters
    return letters


def all_x_column_names(columns, default_unit=NO_UNIT, full_names=False):
    """Names "<name> (<unit>)" of the columns, all of them by the rule of the x axis (split_x_name_and_unit),
    whatever their position: any column can then be chosen as x or y.

    columns are tuples with a cell per header line. default_unit is the unit of a column whose header has
    no unit. As in an x axis column of new_column_names, a unit equal to the end of the name becomes "num".
    full_names: the name keeps all the words of the header, the word of the unit too ("UV 1_280 ml (ml)").
    A column with no name is "Col <letter>" (see column_letter), with NO_UNIT when it has no unit either.
    A name that repeats gets " - Col <letter>" before the unit, in every column with it, so every name
    stays different ("UV 1_280 - Col A (ml)", "UV 1_280 - Col B (ml)").
    """
    names_and_units = []
    for col in columns:
        words = ' '.join(col).split()
        name, unit = split_x_name_and_unit(words, default_unit) if words else ('', NO_UNIT)
        if name.split()[-1:] == [unit]:
            unit = 'num'
        names_and_units.append((' '.join(words) if full_names else name, unit))
    repeats = Counter(name_and_unit for name_and_unit in names_and_units if name_and_unit[0])
    new_columns = []
    for position, (name, unit) in enumerate(names_and_units):
        letter = column_letter(position)
        if not name:
            name = f"Col {letter}"
        elif repeats[(name, unit)] > 1:
            name = f"{name} - Col {letter}"
        new_columns.append(f"{name} ({unit})")
    return new_columns


def full_column_names(columns, default_unit=NO_UNIT, fractions_num=False):
    """Names "<full name> (<unit>)" of the columns, each one a tuple with a cell per header line.

    As new_column_names, but the name of an x axis column keeps all the words of its header, the word of the unit
    that was found too ("UV 1_280 ml (ml)"), and a value column with no name of its own takes it (see column_pieces).
    """
    new_columns = []
    x_pieces = ('', '')  # (full name, name) that the x axis column leaves for the value column right after it
    for i, col in enumerate(columns):
        words = ' '.join(col).split()
        if i % 2 == 1:
            # With more than one header line, the last one is the units line: a word there is the unit.
            in_units_line = len(col) > 1 and bool(col[-1].split())
            full_name, name, unit = column_pieces(words, x_pieces, fractions_num=fractions_num,
                                                  in_units_line=in_units_line)
            x_pieces = ('', '')
        else:
            full_name, name, unit = column_pieces(words, default_unit=default_unit)
            x_pieces = (full_name, name)
        if not full_name and unit is None:
            column = UNTITLED_COLUMN
        else:
            full_name = full_name or UNTITLED_NAME
            if i % 2 == 0 and (name or UNTITLED_NAME).split()[-1:] == [unit]:
                unit = 'num'
            column = full_name if unit is None else f"{full_name} ({unit})"
        if column.startswith(UNTITLED_NAME) and column in new_columns:
            column = f"{column}.{i}"
        new_columns.append(column)
    return new_columns


def new_column_names(columns, default_unit=NO_UNIT, fractions_num=False, override_unit=None, all_x=False,
                     full_names=False):
    """Names "<name> (<unit>)" of the columns, each one a tuple with a cell per header line.

    default_unit is the unit of an x axis column whose header has no unit. fractions_num: a value
    column in a fraction unit ("Frac", "Fraction"...) ends in "num"; with it off, it is like the others.
    override_unit ("Correct All X Units To"): an x axis column with another unit takes it, and its name keeps
    all the words of the header ("UV 1_280 ml" -> "UV 1_280 ml (min)"); with the same unit, nothing changes.
    all_x: every column is named by the rule of the x axis, with no pairs (see all_x_column_names);
    fractions_num and override_unit are then not used.
    full_names: the names keep all the words of the header, as if the unit found were wrong (see
    full_column_names); override_unit is then not used.

    The cells are joined (blank ones add nothing). Columns come in pairs (x axis, value). In an x axis
    column (1st, 3rd...) the name and the unit come from split_x_name_and_unit. In a value column
    (2nd, 4th...) they come from split_value_name_and_unit: a word in the last header line (the units
    line) is the unit; with no unit the column is only its name.
    Any other column with no name is "Untitled". In an x axis column, a unit equal to the end of the
    name becomes "num" (e.g. Fraction/Fraction). A column with no name and no unit is "Untitled (NaN)".
    The names "Untitled ..." that repeat get ".<position>" at the end, so every name stays different.
    """
    if all_x:
        return all_x_column_names(columns, default_unit, full_names)
    if full_names:
        return full_column_names(columns, default_unit, fractions_num)
    new_columns = []
    ref_x = ''  # name that the x axis column leaves for the value column; forgotten right after
    for i, col in enumerate(columns):
        borrowed_name, ref_x = ref_x, ''
        words = ' '.join(col).split()
        unit = None
        if i % 2 == 1:
            # With more than one header line, the last one is the units line: a word there is the unit.
            in_units_line = len(col) > 1 and bool(col[-1].split())
            name, unit = split_value_name_and_unit(words, borrowed_name, fractions_num, in_units_line)
        elif words:
            name, unit = split_x_name_and_unit(words, default_unit)
            if override_unit and unit != override_unit:
                # The header keeps all its words in the name, and the unit is the one that the user set.
                name, unit = ' '.join(words), override_unit
            ref_x = name
        else:
            name = ''
        if not name and unit is None:
            column = UNTITLED_COLUMN
        else:
            name = name or UNTITLED_NAME
            if i % 2 == 0 and name.split()[-1:] == [unit]:
                unit = 'num'
            column = name if unit is None else f"{name} ({unit})"
        if column.startswith(UNTITLED_NAME) and column in new_columns:
            column = f"{column}.{i}"
        new_columns.append(column)
    return new_columns


def replace_x_unit(df, unit):
    """A copy of df with the unit of its x axis columns (the 1st, 3rd...) changed to unit.

    The names end with the unit in parentheses ("UV 1_280 (ml)" -> "UV 1_280 (min)"). A column with
    no unit ("Untitled (NaN)") and the value columns are left as they are; the values do not change.
    """
    renamed = {}
    for position, column in enumerate(df.columns):
        if position % 2 == 0 and column != UNTITLED_COLUMN:
            renamed[column] = re.sub(r'\([^()]*\)$', f'({unit})', column)
    return df.rename(columns=renamed)


def convert_x_unit(df, source_unit, target_unit, factor):
    """A copy of df with the x axis columns in source_unit converted to target_unit.

    The factor is a flow (source units per target unit, e.g. 0.5 ml/min), so the values of those
    columns are divided by it (10 ml are 20 min) and their names end with target_unit. An x axis column
    (the 1st, 3rd...) already in target_unit, or in any other unit, is left as it is, and so are the
    value columns. Raises ValueError if the factor is not greater than zero.
    """
    if not factor > 0:
        raise ValueError("the conversion factor must be greater than zero")
    converted = df.copy()
    renamed = {}
    for position, column in enumerate(df.columns):
        if position % 2 == 0 and column.endswith(f'({source_unit})'):
            converted[column] = df[column] / factor
            renamed[column] = column[:-len(f'({source_unit})')] + f'({target_unit})'
    return converted.rename(columns=renamed)


def read_header(file_path):
    """Read the header of a Unicorn file and return (encoding, header_size, columns).

    columns are the cells of each column (see header_columns), as wide as the data, with the
    columns that have no header too. Raises ValueError if the file is not an export (see read_unicorn_file).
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
    # The width is the widest line read, not only the first of data: a later line with one more
    # field would stop the reading. Extra columns with no header and no data are dropped later.
    width = max(len(cells) for cells in first_lines[header_size:])
    return encoding, header_size, header_columns(header_lines[first_header_line:], width)


def read_header_columns(file_path):
    """The cells of each column of the header of a Unicorn file (see header_columns), as a header-only
    reading gives them: the columns with no header are left out, since no data is read to keep them.
    """
    _, _, columns = read_header(file_path)
    return [column for column in columns if any(column)]


def read_unicorn_file(file_path, nrows=None, default_unit=NO_UNIT, fractions_num=False, override_unit=None,
                      all_x=False, full_names=False):
    """Read a Unicorn file and return a DataFrame with single-level columns.

    nrows: number of data rows to read; None reads all, 0 only the header (column names).
    default_unit: the unit of the x axis of a column whose header has no unit.
    fractions_num: a curve in a fraction unit ("Frac", "Fraction"...) ends in "num" (see new_column_names).
    override_unit: the unit set by the user for the x axis ("Correct All X Units To"; see new_column_names).
    all_x: every column is named by the rule of the x axis, with no pairs (see new_column_names).
    full_names: the names keep all the words of the header (see new_column_names).

    The header goes from the first line to the line before the first one with a number
    (see find_header_size), without the first lines that only repeat a word (see
    exclude_monotone_line): usually the curve name and the unit, but there may be only one line.
    The cells of each column are joined and the last word is the unit, if it is accepted as one
    (see is_accepted_unit); a curve with no unit is only its name. Each curve takes two
    columns: the x axis (ml) and the value. The columns become, for example,
    'UV 1_280 (ml)' and 'UV 1_280 (mAU)'. A fraction curve (e.g. Fraction/Fraction) becomes
    'Fraction (num)'.
    Also reads older exports (.asc, not UTF-16, with decimal comma).

    Raises ValueError if the file is not an export: a line of the first DATA_CHECK_LINES after the
    header that starts with text instead of a number (see check_first_x_column) is "invalid char (line N)".
    """
    encoding, header_size, columns = read_header(file_path)
    # The data only: pandas does not read the header, so the width is the one of the data (with a
    # header it could take the first column as the index when the data is wider) and a repeated
    # name gets no ".1". The names come from the header cells read above.
    # skipinitialspace: older exports put spaces before values (' "F2"', ' mAU').
    df = pd.read_table(file_path, header=None, names=range(len(columns)), skiprows=header_size, encoding=encoding,
                       skipinitialspace=True, nrows=nrows)
    df, columns = drop_empty_columns(df, columns)
    df.columns = new_column_names(columns, default_unit, fractions_num, override_unit, all_x, full_names)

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
# The second try of Cond, Conc and Fraction ignores the case ("cond", "COND"), with no letter before
# the name, so "cond" in "Seconds" and "frac" in "Refractive" are not taken.
CURVE_PATTERNS = {
    'UV': [r'(?<![^\w ]|\d)UV ?\d+_{wavelength}(?![^\w ]|\d)',
           r'(?<![^\w ]|\d){wavelength}(?![^\w ]|\d)'],
    'Cond': [r'Cond(?![^\w ])', r'(?i)(?<![a-z])cond(?![^\w ])'],
    'Conc': [r'Conc(?![^\w ])', r'(?i)(?<![a-z])conc(?![^\w ])'],
    'Fraction': [r'Frac(?![^\w ])', r'(?i)(?<![a-z])frac(?![^\w ])'],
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


def split_column_name(column):
    """(name, unit) of a column name, e.g. 'Cond (mS/cm)' -> ("Cond", "mS/cm").

    A column with no unit gets NO_UNIT, and the ".<position>" that repeated "Untitled" names get is left out.
    """
    column = re.sub(r'\.\d+$', '', column)
    match = re.fullmatch(r'(.*) \(([^()]*)\)', column)
    return (match.group(1), match.group(2)) if match else (column, NO_UNIT)


# Columns of the tables of the curves and of the columns of a folder (see scan_folder): the name of the file,
# the name and unit that the files have, the full name (all the words of the header, the one of the unit too), the
# key (full name + unit, as read with full_names: the name of the column that the plot looks for), and the kind and
# the wavelength of the curve (see search_columns; "" in the table of the columns), and the unit of the x axis of the
# curve in the file (x_unit: NO_UNIT if it has none; "" in the table of the columns, which has no pairs). Then the
# units that the plot uses: user_unit (of the curve) and user_x_unit (of its x axis), which start as unit and x_unit
# and which the window changes.
ROW_COLUMNS = ["file", "name", "unit", "full_name", "key", "kind", "wavelength", "x_unit"]
TABLE_COLUMNS = ROW_COLUMNS + ["user_unit", "user_x_unit"]

# Patterns of the UV curves (see search_columns), with no special character (not a letter, digit, "_" or space)
# next to them, as in CURVE_PATTERNS. The group, if there is one, is the wavelength.
# "UV 1_280": up to 3 digits ("UV 1_2800" is 280). The group is atomic (?>...) so that, with a symbol right after the
# digits ("UV 1_280@x"), it does not give up a digit to get past it ("28").
UV_NUMBER = r'(?<![^\w ]|\d)UV ?\d+_((?>\d{1,3}))(?![^\w ])'
UV_THREE_DIGITS = r'(?<![^\w ]|\d)UV ?(\d{3})(?![^\w ]|\d)'       # "UV280", "UV 280"
UV_WORD = r'\bUV\b'
UV_UNIT = r'\bm?AU\b'
THREE_DIGITS = r'(?<![^\w ]|\d)(\d{3})(?![^\w ]|\d)'              # the number of a UV found with no wavelength

X_SIDE, Y_SIDE = 0, 1


# A step of search_columns. kind: the kind that it gives. patterns: tried in order, up to the first one that
# finds something. side: the column of the pair where it looks (X_SIDE or Y_SIDE). number: the group of the
# pattern is the wavelength. number_sides: where the number of a UV found with no wavelength is looked for
# later, in order (the x and then the y, or only the y); () if it is not looked for.
SearchStep = namedtuple("SearchStep", "kind patterns side number number_sides")

SEARCH_STEPS = [
    SearchStep("Cond", CURVE_PATTERNS["Cond"], Y_SIDE, False, ()),
    SearchStep("Conc", CURVE_PATTERNS["Conc"], Y_SIDE, False, ()),
    SearchStep("Fraction", CURVE_PATTERNS["Fraction"], Y_SIDE, False, ()),
    SearchStep("UV", [UV_NUMBER], X_SIDE, True, ()),
    SearchStep("UV", [UV_NUMBER], Y_SIDE, True, ()),
    SearchStep("UV", [UV_THREE_DIGITS], X_SIDE, True, ()),
    SearchStep("UV", [UV_THREE_DIGITS], Y_SIDE, True, ()),
    SearchStep("UV", [UV_WORD], X_SIDE, False, (X_SIDE, Y_SIDE)),
    SearchStep("UV", [UV_WORD], Y_SIDE, False, (X_SIDE, Y_SIDE)),
    SearchStep("UV", [UV_UNIT], Y_SIDE, False, (Y_SIDE,)),
]


def text_after(match):
    """How much text the column name has after the part that the pattern found."""
    return len(match.string) - match.end()


def give_wavelengths(rows, found):
    """Write in the rows the wavelengths of found, a list of (index of the row, match whose group is the wavelength).

    Each wavelength goes to one row of the file only: among the ones that give it, the one with the least text after
    the part found (on a tie, the first); none, if a row already has it. The others keep the wavelength "".
    """
    wavelength = ROW_COLUMNS.index("wavelength")
    used = {row[wavelength] for row in rows}
    for number in dict.fromkeys(match.group(1) for _, match in found):
        if number not in used:
            index, _ = min((item for item in found if item[1].group(1) == number), key=lambda item: text_after(item[1]))
            rows[index][wavelength] = number


def search_columns(columns, rows):
    """Write the kind and the wavelength of each curve of a file in its row.

    columns are the names of the columns of the file, read in pairs (x axis, value), and rows the rows of its curves
    (ROW_COLUMNS, as lists), one for each value column, in the same order. The steps of SEARCH_STEPS are taken in
    order, each one only on the pairs that the ones before did not classify (a curve has one kind):
    Cond, Conc and Fraction give one curve each, the one with the least text after the name found (the run name
    before it does not count; on a tie, the first); every curve found by a step of UV is UV, and each wavelength goes
    to one curve only (see give_wavelengths). Then, the number of the UV found with no wavelength (by the word "UV"
    or by the unit "mAU") is looked for: three digits on their own. A curve not found keeps the kind "".
    """
    kind = ROW_COLUMNS.index("kind")
    pairs = list(zip(columns[0::2], columns[1::2]))
    remaining = list(range(len(pairs)))
    no_number = []  # (index of the pair, sides where its number is looked for)
    for step in SEARCH_STEPS:
        found = []
        for pattern in step.patterns:
            found = [(index, re.search(pattern, pairs[index][step.side])) for index in remaining]
            found = [(index, match) for index, match in found if match]
            if found:
                break
        if found and step.kind != "UV":
            found = [min(found, key=lambda item: text_after(item[1]))]
        for index, _ in found:
            rows[index][kind] = step.kind
            remaining.remove(index)
        if step.number:
            give_wavelengths(rows, found)
        if step.number_sides:
            no_number += [(index, step.number_sides) for index, _ in found]

    found = []
    for index, sides in sorted(no_number):
        for side in sides:
            match = re.search(THREE_DIGITS, pairs[index][side])
            if match:
                found.append((index, match))
                break
    give_wavelengths(rows, found)


def empty_table():
    """A table (TABLE_COLUMNS) with no row."""
    return pd.DataFrame(columns=TABLE_COLUMNS)


def make_table(rows, sort_by):
    """A table (TABLE_COLUMNS) with the rows (ROW_COLUMNS), each one once, in alphabetical order of the
    columns of sort_by, e.g. ["name", "unit"] (the case does not count). The user_unit and the user_x_unit of every
    row are the units of the files (unit and x_unit)."""
    table = pd.DataFrame(rows, columns=ROW_COLUMNS).drop_duplicates()
    table = table.assign(user_unit=table["unit"], user_x_unit=table["x_unit"])
    return table.sort_values(sort_by, key=lambda values: values.str.lower(), ignore_index=True)


def sort_units(units):
    """The units as a list: "ml" first, then "min", then the others in alphabetical order."""
    first = [unit for unit in ('ml', 'min') if unit in units]
    others = sorted((unit for unit in units if unit not in first), key=str.lower)
    return first + others


def table_wavelengths(table):
    """The UV wavelengths of the curves of a table (see scan_folder), each one once, sorted by number,
    e.g. ["254", "280"]. A UV with no wavelength ("") is left out."""
    uv_with_wavelength = (table["kind"] == "UV") & (table["wavelength"] != "")
    return sorted(set(table.loc[uv_with_wavelength, "wavelength"]), key=int)


def scan_folder(folder):
    """Return (unreadable, file_count, units, curves, columns) of the .txt/.asc files in folder.

    unreadable are the files that could not be read, as (file name, error message); they do not stop the others.
    file_count is how many .txt/.asc files the folder has, readable or not. units are the units of
    the x axis of the files, each one once, as sort_units gives them, e.g. ["ml", "min"]: the unit
    of a file is the one find_elution_unit gives; a file with no unit has none. curves is a table (TABLE_COLUMNS)
    with a row for each curve of every file (its value columns, the 2nd, 4th...), in alphabetical order of file
    and then of name: file is the name of the file (the same curve in two files has a row for each), name and
    unit are the ones of the files, and full_name and key come from the reading with all the words of the header
    (full_names).
    columns is a table (TABLE_COLUMNS) with a row for each column of every file read with all_x (for the free x
    and y columns), in the same order as the curves; a column with no unit has NO_UNIT.
    A missing folder gives ([], 0, [], an empty table, an empty table).
    """
    if not os.path.isdir(folder):
        return [], 0, [], empty_table(), empty_table()
    units = set()
    curve_rows = []
    column_rows = []
    unreadable = []
    file_count = 0
    for name in os.listdir(folder):
        if name.endswith(('.txt', '.asc')):
            file_count += 1
            try:
                # Only the header: reading whole files could freeze the window.
                # A file with no unit (NO_UNIT) is not counted in the units; when plotting it gets
                # the unit that the user chose.
                # fractions_num False: the lists of the custom y axes show the unit of the file for a fraction too.
                # The header is read once; the sets of names below come from it.
                header = read_header_columns(os.path.join(folder, name))
                columns = new_column_names(header, fractions_num=False)
                # The same columns, in the same order, named with all the words of the header (full_names).
                full_columns = new_column_names(header, fractions_num=False, full_names=True)
                unit = find_elution_unit(columns)
                if unit and unit != NO_UNIT:
                    units.add(unit)
                # The curves are the value columns (2nd, 4th...): one row of the table for each, with the kind
                # and the wavelength that search_columns writes.
                rows = []
                for x_column, column, full_column in zip(columns[0::2], columns[1::2], full_columns[1::2]):
                    curve_name, curve_unit = split_column_name(column)
                    rows.append([name, curve_name, curve_unit, split_column_name(full_column)[0], full_column, "", "",
                                 split_column_name(x_column)[1]])
                search_columns(columns, rows)
                curve_rows += rows
                # The unit of the x axis is chosen only later: a column with no unit has NO_UNIT here,
                # and the plot finds it by this name.
                all_x_columns = new_column_names(header, all_x=True)
                all_x_full_columns = new_column_names(header, all_x=True, full_names=True)
                for column, full_column in zip(all_x_columns, all_x_full_columns):
                    column_name, column_unit = split_column_name(column)
                    column_rows.append((name, column_name, column_unit, split_column_name(full_column)[0],
                                        full_column, "", "", ""))
            except Exception as error:
                unreadable.append((name, str(error)))
    return (unreadable, file_count, sort_units(units),
            make_table(curve_rows, ["file", "name", "unit"]), make_table(column_rows, ["file", "name", "unit"]))
