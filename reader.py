"""Reading of exported chromatography files (EXTENSIONS)."""
import csv
import os
import re
from collections import Counter, namedtuple
from dataclasses import dataclass
from itertools import islice

import pandas as pd

# The files of a folder that are read.
EXTENSIONS = ('.txt', '.asc', '.csv')


@dataclass(frozen=True)
class ImportOptions:
    """How the files are read ("Import Options"): the number of header lines (None: found by itself, see
    find_header_size), the character between the cells (" ": any number of spaces; None: see find_separator) and the
    encoding (None: see find_encoding)."""
    header_lines: int | None = None
    separator: str | None = None
    encoding: str | None = None


# How many lines at the start of a file are looked at to find where the header ends.
HEADER_SEARCH_LINES = 20
# How many lines of data, after the header, are checked to see if the file is a chromatography export.
DATA_CHECK_LINES = 20

# A number with decimal comma or point and an optional exponent: "-0,048", "15.83", "1e-05".
NUMBER_PATTERN = re.compile(r'[+-]?(?:\d+(?:[.,]\d*)?|[.,]\d+)(?:[eE][+-]?\d+)?')

# Name of a column with no name in the header; with no unit either, it is UNTITLED_COLUMN.
UNTITLED_NAME = "Untitled"
UNTITLED_COLUMN = f"{UNTITLED_NAME} (NaN)"

# The unit of a column: what the last word of its header can be (see is_accepted_unit).
# Up to this many characters, or with "/" or "^" (m/s^2), it is accepted as it is.
SHORT_UNIT_MAX_LENGTH = 3
# The text that means "no unit": used when the header has no unit and the user did not give one.
# It is shown in the plot, as "Elution (NaN)", like the "Untitled (NaN)" columns.
NO_UNIT = 'NaN'
# Units longer than SHORT_UNIT_MAX_LENGTH, accepted when they are the whole last word of a header (the short ones are
# accepted by their length).
LONG_UNITS = (
    'milliliters', 'milliliter', 'mililitros', 'mililitro', 'millilitres', 'millilitre',
    'minutes', 'minute', 'minutos', 'minuto',
    'liters', 'liter', 'litros', 'litro', 'litres', 'litre',
    'seconds', 'second', 'segundos', 'segundo',
    'hours', 'hour', 'horas', 'hora',
    'volumes', 'volume',
)
# Units looked for inside the last word of a header that is not a unit as a whole ("corrida1CV091226"), but not
# inside other words ("min" is not in "minimum"). Units of one letter (s, h, l) are not here: they would be found
# in too many words.
HIDDEN_UNITS = (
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


def find_text_columns(data_lines):
    """The positions of the columns with text in the lines of data (lists of cells): any cell that is not empty, a number
    or "nan"."""
    return {position for cells in data_lines for position, cell in enumerate(cells)
            if (text := cell.strip(' "')) and not is_number(text) and text.lower() != "nan"}


def find_header_size(lines):
    """Number of header lines: the lines before the first line of data.

    lines are the first lines of the file, each one a list of cells. A line is data if any of its cells
    is a number (the x axis column always is, even in a file with only fractions).
    The search starts at the 2nd line: older exports may have numbers in the 1st one, with empty cells between them. Only
    a 1st line with a number in every cell, and data in the 2nd one, is data too: the file has no header (0).
    """
    first_cells = "\t".join(lines[0]).rstrip().split("\t") if len(lines) > 1 else []
    if len(first_cells) > 1 and all(map(is_number, first_cells)) and any(map(is_number, lines[1])):
        return 0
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


def header_text(cells):
    """The header of a column as it is: its cells (one per header line) joined, with one space between the words,
    e.g. ("UV 1_280", "ml") -> "UV 1_280 ml"; "" for a column with no header."""
    return ' '.join(' '.join(cells).split())


def header_columns(header_lines, width):
    """The cells of each of the width columns, as tuples with a cell per header line, without spaces.

    header_lines are lists of cells. The width is the one of the data: a header line with fewer
    cells gives blank cells (""), and the extra cells of a longer one are left out.
    """
    return [tuple(line[j].strip() if j < len(line) else '' for line in header_lines) for j in range(width)]


def drop_empty_columns(df, columns):
    """The DataFrame and the columns (tuples of header cells) without the empty columns at the end.

    Some exports end every line with a tab, which adds a column with no header (all cells blank).
    It is dropped only if it is also empty, so no data is lost. A column with no header in the middle is kept, even
    with no data, as the reading of only the header keeps it (see read_header_columns): both have the same pairs.
    """
    kept = len(columns)
    while kept and not any(columns[kept - 1]) and df.iloc[:, kept - 1].isna().all():
        kept -= 1
    return df.iloc[:, :kept], columns[:kept]


def find_unit_in_vocabulary(text, vocabulary=HIDDEN_UNITS):
    """The first entry of the vocabulary (HIDDEN_UNITS or LONG_UNITS) found in text, as written there, or None.

    An entry counts only with no letter right before or after it (digits and symbols may be
    there): "corrida1CV091226" has "CV", but "minimum" has no "min". Upper or lower case.
    """
    for entry in vocabulary:
        match = re.search(rf'(?<![^\W\d_]){re.escape(entry)}(?![^\W\d_])', text, re.IGNORECASE)
        if match:
            return match.group()
    return None


def is_accepted_unit(word):
    """True if the word (already without the special characters at its ends) is accepted as a unit.

    Not only digits, and short (see SHORT_UNIT_MAX_LENGTH), with "/" or "^", letters with a dot between them
    ("mg.mL"), or the whole word is an entry of LONG_UNITS.
    """
    if not word or is_number(word):
        return False
    return (len(word) <= SHORT_UNIT_MAX_LENGTH or '/' in word or '^' in word
            or re.fullmatch(r'[^\W\d_]+\.[^\W\d_]+', word) is not None
            or find_unit_in_vocabulary(word, LONG_UNITS) == word)


def is_buffer_letter(words):
    """True if the last word is the letter of a buffer after "Conc" ("Conc B", "Run:10_Conc B"): part of the
    name, not a unit."""
    return len(words) > 1 and words[-2].lower().endswith('conc') and len(words[-1]) == 1 and words[-1].isalpha()


def is_whole_unit(words):
    """True if the last of the words (the header of a column), without the special characters at its ends, is a
    unit as a whole: accepted (see is_accepted_unit) and not the letter of "Conc B" (see is_buffer_letter)."""
    return bool(words) and is_accepted_unit(clean_unit(words[-1])) and not is_buffer_letter(words)


def split_name_and_unit(words):
    """(name, unit) of any column, x or value, from the words of its header; the unit is None if it has none.

    The last word, without the special characters at its ends, is the unit when it is one as a whole (see
    is_whole_unit): it leaves the name. Otherwise a unit of HIDDEN_UNITS inside it ("corrida1CV091226") is the unit,
    and the word stays in the name. Otherwise there is no unit, and the name has all the words.
    """
    last_word = clean_unit(words[-1])
    if is_whole_unit(words):
        return ' '.join(words[:-1]), last_word
    if last_word and not is_number(last_word):
        unit = find_unit_in_vocabulary(last_word)
        if unit:
            return ' '.join(words), unit
    return ' '.join(words), None


def split_x_name_and_unit(words, default_unit=NO_UNIT):
    """(name, unit) of an x axis column, from the words of its header (see split_name_and_unit). If there is no
    unit, it is default_unit (the user's choice; NO_UNIT if none)."""
    name, unit = split_name_and_unit(words)
    return name, unit or default_unit


def split_value_name_and_unit(words, x_name):
    """(name, unit) of a value column (a curve), from the words of its header (see split_name_and_unit); the unit
    is None if it has none.

    x_name is the name of the x axis column right before it. With no name of its own, the column takes x_name.
    A last word that is not a unit stays in the name: the column has no unit, so the name is alone, and it
    is different from the x axis column ("UV 1_280 (NaN)"). A header that only repeats x_name (pandas adds ".1" to
    a repeat) has no unit, unless its last word is a unit ("pH" after "pH"), which is then the unit.
    """
    repeats_x_name = re.sub(r'\.\d+$', '', ' '.join(words)) == x_name and not is_whole_unit(words)
    if not words or repeats_x_name:
        return x_name, None
    name, unit = split_name_and_unit(words)
    return name or x_name, unit


def column_pieces(words, x_pieces=None, default_unit=NO_UNIT):
    """(full_name, name, unit) of a column, from the words of its header.

    full_name is the name of the column as if the unit that was found were wrong: an x axis column keeps all its
    words ("UV 1_280 ml"), the word of the unit too. name has not the word that is the unit ("UV 1_280"), and unit
    is the one found ("ml"; None if a value column has none).
    x_pieces is None for an x axis column (1st, 3rd...). For a value column (2nd, 4th...) it is the
    (full_name, name) of the x axis column right before it: a value column with no name of its own takes them.
    default_unit is as in split_x_name_and_unit.
    """
    if x_pieces is None:
        if not words:
            return '', '', None
        name, unit = split_x_name_and_unit(words, default_unit)
        return ' '.join(words), name, unit
    x_full_name, x_name = x_pieces
    full_name, _ = split_value_name_and_unit(words, x_full_name)
    name, unit = split_value_name_and_unit(words, x_name)
    return full_name, name, unit


def column_letter(position):
    """Letter of a column from its position (0 is the 1st), as in a spreadsheet: A ... Z, AA, AB ..."""
    letters = ''
    position += 1
    while position:
        position, rest = divmod(position - 1, 26)
        letters = chr(ord('A') + rest) + letters
    return letters


def column_before(column_id):
    """The letter of the column right before the one of the letter column_id (see column_letter): "B" -> "A"; "" for the
    first one."""
    position = 0
    for letter in column_id:
        position = position * 26 + ord(letter) - ord('A') + 1
    return column_letter(position - 2) if position > 1 else ""


def own_x_columns(table):
    """The column_id of the x column that each row of the table has in its file: the column right before a curve, and ""
    for an x axis column."""
    return [column_before(column_id) if curve else "" for column_id, curve in zip(table["column_id"], table["curve"])]


def all_x_column_names(columns, default_unit=NO_UNIT):
    """Names "<name> (<unit>)" of the columns, all of them by the rule of the x axis (split_x_name_and_unit),
    whatever their position: any column can then be chosen as x or y.

    columns are tuples with a cell per header line. default_unit is the unit of a column whose header has
    no unit.
    A column with no name is "Col <letter>" (see column_letter), with NO_UNIT when it has no unit either.
    A name that repeats gets " - Col <letter>" before the unit, in every column with it, so every name
    stays different ("UV 1_280 - Col A (ml)", "UV 1_280 - Col B (ml)").
    """
    names_and_units = []
    for col in columns:
        words = ' '.join(col).split()
        name, unit = split_x_name_and_unit(words, default_unit) if words else ('', NO_UNIT)
        names_and_units.append((name, unit))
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


def number_untitled(column, counts):
    """The column, with a number when it is an "Untitled" name that already came: the 2nd "Untitled (mAU)" is
    "Untitled 2 (mAU)", the 3rd "Untitled 3 (mAU)"... so every name stays different. counts (a Counter) keeps how many
    times each name came, and is updated."""
    if not column.startswith(UNTITLED_NAME):
        return column
    counts[column] += 1
    if counts[column] == 1:
        return column
    return column.replace(UNTITLED_NAME, f"{UNTITLED_NAME} {counts[column]}", 1)


def new_column_names(columns, default_unit=NO_UNIT, all_x=False, full_names=False):
    """Names "<name> (<unit>)" of the columns, each one a tuple with a cell per header line.

    default_unit is the unit of an x axis column whose header has no unit.
    all_x: every column is named by the rule of the x axis, with no pairs (see all_x_column_names); full_names is
    then not used.
    full_names: the name of an x axis column keeps all the words of its header, the word of the unit that was found
    too ("UV 1_280 ml (ml)"), and a value column with no name of its own takes it (see column_pieces).

    The cells are joined (blank ones add nothing). Columns come in pairs (x axis, value). In an x axis
    column (1st, 3rd...) the name and the unit come from split_x_name_and_unit. In a value column
    (2nd, 4th...) they come from split_value_name_and_unit; with no unit the column is only its name. Both find the
    unit by the same rule (see split_name_and_unit).
    Any other column with no name is "Untitled". A column with no name and no unit is "Untitled (NaN)".
    The names "Untitled ..." that repeat get a number, so every name stays different (see number_untitled).
    """
    if all_x:
        return all_x_column_names(columns, default_unit)
    new_columns = []
    untitled_counts = Counter()
    for i, col in enumerate(columns):
        words = ' '.join(col).split()
        if i % 2 == 1:
            full_name, name, unit = column_pieces(words, x_pieces)
        else:
            full_name, name, unit = column_pieces(words, default_unit=default_unit)
            x_pieces = (full_name, name)  # what the x axis column leaves for the value column right after it
        # A column with no name of its own (e.g. only the unit "ml") is "Untitled" with the full names too: otherwise
        # the names would repeat ("ml (ml)", "ml (ml)").
        if full_names and name:
            name = full_name
        if not name and unit is None:
            column = UNTITLED_COLUMN
        else:
            name = name or UNTITLED_NAME
            column = name if unit is None else f"{name} ({unit})"
        new_columns.append(number_untitled(column, untitled_counts))
    return new_columns


def split_cells(line, separator):
    """The cells of a line. Only with a separator that is not the tab the quotes around a cell are taken out."""
    if separator == "\t":
        return line.split("\t")
    return (line.split() if separator == " " else next(csv.reader([line], delimiter=separator), [])) or [""]


def find_separator(lines):
    """The character between the cells of the first lines of a file: the tab if there is one; else the first that puts a
    number at the start of the last line and something after it (for the spaces, only numbers); else the tab."""
    last_line = next((line for line in reversed(lines) if line.strip()), "")
    for separator in () if any("\t" in line for line in lines) else (";", "|", " ", ","):
        cells = split_cells(last_line, separator)
        if len(cells) > 1 and all(map(is_number, cells if separator == " " else cells[:1])):
            return separator
    return "\t"


def find_encoding(file_path):
    """The encoding of a file: UTF-16 with its mark at the start, else UTF-8 (with or without its mark) if the whole file is
    valid in it, else Latin-1, the one of older exports (a letter with an accent in Latin-1 is not valid in UTF-8)."""
    with open(file_path, 'rb') as file:
        content = file.read()
    if content.startswith((b'\xff\xfe', b'\xfe\xff')):
        return 'utf-16'
    try:
        content.decode('utf-8')
    except UnicodeDecodeError:
        return 'latin-1'
    return 'utf-8-sig'


def read_header(file_path, options=ImportOptions()):
    """Read the header of an exported file and return (encoding, separator, header_size, columns, text_columns).

    columns are the cells of each column (see header_columns), as wide as the data, with the
    columns that have no header too. text_columns are the positions of the ones with text in the first lines of data (see
    find_text_columns). Raises ValueError if the file is not an export (see read_export_file).
    """
    encoding = options.encoding or find_encoding(file_path)
    with open(file_path, encoding=encoding) as file:
        # The lines to find the header and, after it, the lines of data to check: read once.
        first_lines = [line.rstrip('\r\n')
                       for line in islice(file, (options.header_lines or HEADER_SEARCH_LINES) + DATA_CHECK_LINES)]
    separator = options.separator or find_separator(first_lines)
    first_lines = [split_cells(line, separator) for line in first_lines]
    header_size = options.header_lines
    if header_size is None:
        header_size = find_header_size(first_lines[:HEADER_SEARCH_LINES])
    elif len(first_lines) <= header_size:
        raise ValueError(f"no data after {header_size} header lines")
    check_first_x_column(take_data_lines(first_lines, header_size))
    text_columns = find_text_columns(first_lines[header_size:])
    header_lines = first_lines[:header_size]
    first_header_line = len(exclude_monotone_line(header_lines))
    # The width is the widest line read, not only the first of data: a later line with one more
    # field would stop the reading. Extra columns with no header and no data are dropped later.
    width = max(len(cells) for cells in first_lines[header_size:])
    if header_size == 0:
        # No header: a column with data is named by its letter, in one word, so no part of it is taken as a unit.
        return encoding, separator, 0, [(f"Column_{column_letter(j)}" if any("".join(cells[j:j + 1]).strip() for cells in first_lines)
                              else '',) for j in range(width)], text_columns
    return encoding, separator, header_size, header_columns(header_lines[first_header_line:], width), text_columns


def read_header_columns(file_path, options=ImportOptions()):
    """The cells of each column of the header of an exported file (see header_columns), as a header-only
    reading gives them: the columns with no header at the end are left out (the tab at the end of every line), since
    no data is read to keep them. The ones in the middle are kept, as the reading of the whole file keeps them (see
    drop_empty_columns): otherwise the pairs after them would not be the same.
    """
    return read_columns_and_text(file_path, options)[0]


def read_columns_and_text(file_path, options=ImportOptions()):
    """(columns, text_columns) of an exported file: see read_header_columns and find_text_columns."""
    *_, columns, text_columns = read_header(file_path, options)
    kept = len(columns)
    while kept and not any(columns[kept - 1]):
        kept -= 1
    return columns[:kept], text_columns


def read_export_file(file_path, column_ids=False, options=ImportOptions()):
    """Read an exported file and return a DataFrame with single-level columns.

    column_ids: the columns are named by their letters ("A", "B"...: see column_letter), as the column_id of the
    tables of scan_folder; else by new_column_names.

    The header goes from the first line to the line before the first one with a number
    (see find_header_size), without the first lines that only repeat a word (see
    exclude_monotone_line): usually the curve name and the unit, but there may be only one line.
    The cells of each column are joined and the last word is the unit, if it is accepted as one
    (see split_name_and_unit); a curve with no unit is only its name. Each curve takes two
    columns: the x axis (ml) and the value. The columns become, for example,
    'UV 1_280 (ml)' and 'UV 1_280 (mAU)'. A fraction curve (e.g. Fraction/Fraction) becomes
    'Fraction': "Fraction" is not a unit.
    Also reads older exports (.asc, not UTF-16, with decimal comma).

    Raises ValueError if the file is not an export: a line of the first DATA_CHECK_LINES after the
    header that starts with text instead of a number (see check_first_x_column) is "invalid char (line N)".
    """
    encoding, separator, header_size, columns, _ = read_header(file_path, options)
    # The data only: pandas does not read the header, so the width is the one of the data (with a
    # header it could take the first column as the index when the data is wider) and a repeated
    # name gets no ".1". The names come from the header cells read above.
    # skipinitialspace: older exports put spaces before values (' "F2"', ' mAU').
    # low_memory False: the type of a column comes from the whole file. In parts, a column with "0" in one and "0,5" in
    # another would have numbers and texts, and the commas below would not be converted. pandas does not accept False
    # with a separator that is not ASCII, but then it does not read in parts either.
    df = pd.read_table(file_path, header=None, names=range(len(columns)), skiprows=header_size, encoding=encoding,
                       skipinitialspace=True, sep=r'\s+' if separator == " " else separator,
                       low_memory=not separator.isascii())
    df, columns = drop_empty_columns(df, columns)
    if column_ids:
        df.columns = [column_letter(position) for position in range(len(columns))]
    else:
        df.columns = new_column_names(columns)

    # Columns read as text may be numbers with a decimal comma ("3,679"):
    # convert them. Columns with real text (e.g. fraction names) stay as they are.
    for column in df.columns:
        if not pd.api.types.is_numeric_dtype(df[column]):
            converted = pd.to_numeric(df[column].str.replace(',', '.'), errors='coerce')
            if converted.notna().sum() == df[column].notna().sum():
                df[column] = converted
    return df


# Regex patterns of the column names of Cond, Conc and Fraction, tried in order by search_columns: the first one
# that finds a curve is used. The name can be anywhere in the column name ("Cond", "Run:10_Cond"), but with no
# special character (anything that is not a letter, digit, "_" or space) next to it, so text in the run name
# ("Test_Cond:10_UV1_280nm") is not taken.
# The second try ignores the case ("cond", "COND"), with no letter before the name, so "cond" in "Seconds" and
# "frac" in "Refractive" are not taken.
CURVE_PATTERNS = {
    'Cond': [r'Cond(?![^\w ])', r'(?i)(?<![a-z])cond(?![^\w ])'],
    'Conc': [r'Conc(?![^\w ])', r'(?i)(?<![a-z])conc(?![^\w ])'],
    'Fraction': [r'Frac(?![^\w ])', r'(?i)(?<![a-z])frac(?![^\w ])'],
}


def is_untitled_without_unit(column):
    """True for a column with no name and no unit: "Untitled (NaN)", "Untitled 2 (NaN)"..."""
    return re.fullmatch(rf'{UNTITLED_NAME}(?: \d+)? \(NaN\)', column) is not None


def find_elution_unit(columns):
    """Return the unit of the x axis, e.g. "ml" or "min", or None if it is not found: the unit of the first x axis
    column (1st, 3rd, 5th...) with a unit.
    """
    # Columns come in pairs (x axis, value); a column with no name and no unit is skipped.
    x_columns = [column for column in list(columns)[::2] if not is_untitled_without_unit(column)]
    if not x_columns:
        return None
    # read_export_file always ends the name with the unit in parentheses.
    return re.search(r'\(([^()]*)\)$', x_columns[0]).group(1)


def split_column_name(column):
    """(name, unit) of a column name, e.g. 'Cond (mS/cm)' -> ("Cond", "mS/cm").

    A column with no unit gets NO_UNIT.
    """
    match = re.fullmatch(r'(.*) \(([^()]*)\)', column)
    return (match.group(1), match.group(2)) if match else (column, NO_UNIT)


# Ends of the names of the columns that are filled by the rule of the curves (pairs of x and value columns) or by the
# rule of the columns (any column as x, see all_x_column_names): name, full_name and user_full_name (e.g. name_curve
# and name_column). They also say by which rule a function finds the curves in the table of a folder (see
# scan_folder): the curves, or any column with "Any Columns as X or Y".
CURVE, COLUMN = "_curve", "_column"

# Columns of a row of the table of a folder (see scan_folder): the name of the file, the name by the rule of the curves
# (name_curve; "" for an x axis column) and by the rule of the columns (name_column), the unit that the files have,
# full_name (the header of the column as it is, all its words), full_name_curve (by the rule of the curves, see
# column_pieces; "" for an x axis column), the column_id (the letter of the column in its file, see column_letter: the
# plot finds the column in the data by it, see read_export_file), and the kind and the wavelength of the curve (see
# search_columns; "" for an x axis column), and the unit of the x axis of the curve in the file (x_unit: NO_UNIT if it
# has none; "" for an x axis column), and curve: True for a value column (2nd, 4th...), the curves, and False for an
# x axis column.
ROW_COLUMNS = ["file", f"name{CURVE}", f"name{COLUMN}", "unit", "full_name", f"full_name{CURVE}", "column_id", "kind",
               "wavelength", "x_unit", "curve"]
# Columns of the table of a folder: the ones of ROW_COLUMNS, then the units that the
# plot uses: user_unit (of the curve) and user_x_unit (of its x axis), which start as unit and x_unit and which the
# window changes. Then the kind, the wavelength and the names that the user can edit: user_kind and user_wavelength
# start as kind and wavelength, and user_full_name_curve and user_full_name_column as name_curve and name_column.
# Then user_y1, user_y2 and user_y3: the curve is in the y axis in this file (True or False, False at the start; a curve
# in none has the one of its kind in the standard plot, see curve_axes of plotting.py). Then user_x_column:
# the column_id of the x column that the free x axis draws the column against (the one of its file at the start, see
# own_x_columns; "" = none, and the column is not a y). Last, user_enabled: the plot can use the row in this file (True
# at the start; "Enable" of "Manual Edit" turns it off). Then data_type ("numeric", or "categorical" for a
# column of names) and draw_as ("line", "point" or "bar"): how the curve is drawn, as its kind and its first lines of data
# give it (see drawing_of_kind); user_data_type and user_draw_as start as them, and user_formatted: they were chosen in "Manual
# Format", so the Type of a custom axis no longer changes them by itself (False at the start). Last, color (e.g.
# "#ff0000"; "" = the automatic one of the plot), line_size (points) and line_style (LINE_STYLES of plotting.py),
# and user_color, user_line_size and user_line_style, which start as them. And bar_size (% of the space of the bar) and
# user_bar_size, which starts as it, and user_bar_sized: it was chosen in "Manual Format", so it no longer follows the
# bar sizes of the main window. And marker (the shape of the points, MARKERS of plotting.py) and user_marker, which
# starts as it. And user_named_curve and user_named_column: the user_full_name_curve or the user_full_name_column was
# typed in "Manual Format", so it no longer follows the units (False at the start). And user_selected_fractions: the
# selected values of a curve of text, as typed in the main window, e.g. "2,3,4,5" ("" at the start and in the curves of
# numbers). And user_bar_unit and user_line_unit: the units of user_bar_size and of user_line_size, "%" (of the x interval
# of the fractions) and "pt" at the start; only a fraction curve can have the other one. Last, AXIS_LABEL_COLUMNS: the
# labels that the user gave to the axes of the file, the same in all its rows ("" = the one of the plot). And flat: a
# column of numbers with none above 0, e.g. a gradient that never leaves 0 %. And obs: the problems of a curve
# found in the reading (see read_issues), "" with none. The columns with no user_ keep what came from the files and are
# never edited.
AXIS_LABEL_COLUMNS = ["user_x_label", "user_y1_label", "user_y2_label", "user_y3_label"]
TABLE_COLUMNS = ROW_COLUMNS + ["user_unit", "user_x_unit", "user_kind", "user_wavelength", f"user_full_name{CURVE}",
                               f"user_full_name{COLUMN}", "user_y1", "user_y2", "user_y3", "user_x_column",
                               "user_enabled", "data_type", "draw_as", "user_data_type", "user_draw_as",
                               "user_formatted", "color", "line_size", "line_style", "user_color", "user_line_size",
                               "user_line_style", "bar_size", "user_bar_size", "user_bar_sized",
                               "marker", "user_marker", f"user_named{CURVE}", f"user_named{COLUMN}",
                               "user_selected_fractions", "user_bar_unit", "user_line_unit"] + AXIS_LABEL_COLUMNS + [
                                   "flat", "obs"]


def drawing_of_kind(kind, has_text=False):
    """(data_type, draw_as) of a curve of the kind: the values of the fractions, and of a curve with text in its data
    (has_text), are names, drawn as bars; the other curves are numbers, drawn as a line."""
    return ("categorical", "bar") if kind == "Fraction" or has_text else ("numeric", "line")


def table_full_name(suffix):
    """The column of the full name by which the curves are found in the table of a folder: by the rule of the curves
    (suffix CURVE), full_name_curve; by the rule of the columns (COLUMN), full_name, the header as it is."""
    return f"full_name{CURVE}" if suffix == CURVE else "full_name"


def column_key(table, suffix):
    """The full name by which the same curve (suffix CURVE) or column (COLUMN) is found in every file, with its unit:
    the full_name_curve of each row for the curves; for the columns, the full_name (the header as it is) of an x axis
    column and the full_name_curve of a value column, as the header of a value column can be only its unit (e.g.
    "mAU"), the same for the value columns of different curves."""
    if suffix == CURVE:
        return table[table_full_name(CURVE)]
    return table[table_full_name(CURVE)].where(table["curve"].astype(bool), table[table_full_name(COLUMN)])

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
    the part found (on a tie, the first); none, if a row already has it. The others keep the wavelength "" and get the
    kind "UV_extra" (e.g. "UV 2_280" or "UV 1_280_CUT" next to "UV 1_280"), that "Plot All Unique UV" leaves out: it
    plots one curve for each wavelength.
    """
    wavelength = ROW_COLUMNS.index("wavelength")
    kind = ROW_COLUMNS.index("kind")
    used = {row[wavelength] for row in rows}
    for number in dict.fromkeys(match.group(1) for _, match in found):
        givers = [item for item in found if item[1].group(1) == number]
        chosen = None if number in used else min(givers, key=lambda item: text_after(item[1]))[0]
        if chosen is not None:
            rows[chosen][wavelength] = number
        for index, _ in givers:
            if index != chosen:
                rows[index][kind] = "UV_extra"


def search_columns(columns, rows):
    """Write the kind and the wavelength of each curve of a file in its row.

    columns are the names of the columns of the file, read in pairs (x axis, value), and rows the rows of its curves
    (ROW_COLUMNS, as lists), one for each value column, in the same order. The steps of SEARCH_STEPS are taken in
    order, each one only on the pairs that the ones before did not classify (a curve has one kind):
    Cond, Conc and Fraction give one curve each, the one with the least text after the name found (the run name
    before it does not count; on a tie, the first); every curve found by a step of UV is UV, and each wavelength goes
    to one curve only, the others with it being "UV_extra" (see give_wavelengths). Then, the number of the UV found
    with no wavelength (by the word "UV" or by the unit "mAU") is looked for: three digits on their own. A curve not
    found keeps the kind "".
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


def sort_key(values):
    """What make_table sorts a column of the table by: the column_id in the order of the file (the shorter letters
    first, so "B" comes before "AA"), any other column in alphabetical order (the case does not count)."""
    if values.name == "column_id":
        return values.str.rjust(3)
    return values.str.lower()


def make_table(rows, sort_by, text_columns=(), flat_columns=(), issues=None):
    """A table (TABLE_COLUMNS) with the rows (ROW_COLUMNS), each one once, in the order of the columns of sort_by,
    e.g. ["name_curve", "unit"] (see sort_key). The user_unit and the user_x_unit of every row are
    the units of the files (unit and x_unit), the user_kind and the user_wavelength are the kind and the wavelength,
    the user_full_name_curve and the user_full_name_column are the name_curve and the name_column (the x unit is not
    corrected yet), the user_y1, user_y2 and user_y3 are False, the user_x_column is the one of the file, and the
    user_enabled is True. The data_type and the draw_as come from the kind and from text_columns, the (file, column_id)
    of the columns with text (drawing_of_kind), and so do the user_ ones. flat is True for the ones of flat_columns, also
    (file, column_id), and obs is the text of issues, (file, column_id) -> text, "" if not in it."""
    table = pd.DataFrame(rows, columns=ROW_COLUMNS).drop_duplicates()
    table = table.assign(user_unit=table["unit"], user_x_unit=table["x_unit"], user_kind=table["kind"],
                         user_wavelength=table["wavelength"], **{f"user_full_name{CURVE}": table[f"name{CURVE}"],
                                                                 f"user_full_name{COLUMN}": table[f"name{COLUMN}"]},
                         user_y1=False, user_y2=False, user_y3=False,
                         user_x_column=own_x_columns(table), user_enabled=True)
    types = [drawing_of_kind(kind, column in text_columns)
             for kind, column in zip(table["kind"], zip(table["file"], table["column_id"]))]
    data_types, drawings = [data_type for data_type, _ in types], [draw_as for _, draw_as in types]
    table = table.assign(data_type=data_types, draw_as=drawings, user_data_type=data_types, user_draw_as=drawings,
                         user_formatted=False, color="", line_size=1.0, line_style="solid")
    table = table.assign(user_color=table["color"], user_line_size=table["line_size"],
                         user_line_style=table["line_style"], bar_size=80.0, user_bar_size=80.0, user_bar_sized=False,
                         marker="o", user_marker="o", **{f"user_named{CURVE}": False, f"user_named{COLUMN}": False},
                         user_selected_fractions="", user_bar_unit="%", user_line_unit="pt",
                         **dict.fromkeys(AXIS_LABEL_COLUMNS, ""),
                         flat=[column in flat_columns for column in zip(table["file"], table["column_id"])],
                         obs=[(issues or {}).get(column, "") for column in zip(table["file"], table["column_id"])])
    return table.sort_values(sort_by, key=sort_key, ignore_index=True)


def curves_of(table):
    """The rows of the curves of a table (curve True; see scan_folder), in its order, with their index."""
    return table[table["curve"].astype(bool)]


def sort_units(units):
    """The units as a list: "ml" first, then "min", then the others in alphabetical order."""
    first = [unit for unit in ('ml', 'min') if unit in units]
    others = sorted((unit for unit in units if unit not in first), key=str.lower)
    return first + others


def table_wavelengths(table):
    """The UV wavelengths of the curves of a table (see scan_folder), each one once, sorted by number,
    e.g. ["254", "280"], by user_kind and user_wavelength. A UV with no wavelength ("") is left out."""
    uv_with_wavelength = (table["user_kind"] == "UV") & (table["user_wavelength"] != "")
    return sorted(set(table.loc[uv_with_wavelength, "user_wavelength"]), key=int)


def is_flat(values):
    """True for a column of numbers with none above 0, e.g. a gradient (% B) that never leaves 0 %."""
    return pd.api.types.is_numeric_dtype(values) and not values.max() > 0


def read_issues(kind, x_unit, values):
    """The problems of a curve found in the reading, for the user to see in "Manual Edit", e.g. "Never leaves 0 %; No x unit";
    "" with none. kind and x_unit are the ones of the file (see ROW_COLUMNS), and values the ones of its column."""
    issues = []
    if values.isna().all():
        issues.append("Empty")
    elif kind == "Conc" and is_flat(values):
        issues.append("Never leaves 0 %")
    if x_unit == NO_UNIT:
        issues.append("No x unit")
    if kind == "UV_extra":
        issues.append("Same nm as another curve")
    return "; ".join(issues)


def scan_folder(folder, options=ImportOptions()):
    """Return (unreadable, file_count, units, table, data) of the files in folder (EXTENSIONS), read with the options.

    unreadable are the files that could not be read, as (file name, error message); they do not stop the others.
    file_count is how many of these files the folder has, readable or not. units are the units of
    the x axis of the files, each one once, as sort_units gives them, e.g. ["ml", "min"]: the unit
    of a file is the one find_elution_unit gives; a file with no unit has none.
    table (TABLE_COLUMNS) has a row for each column of every file read with all_x (for the free x and y columns), in
    alphabetical order of file and then in the order of the columns in the file: file is the name of the file (the same
    column in two files has a row for each), unit is the one of the file, name_column is the name by the rule of the
    columns (all_x), full_name is the header of the column as it is (see header_text), and column_id is the letter of
    the column in the file. A value column (2nd, 4th...) is a curve (curve True, see curves_of): name_curve is the one
    of the files and full_name_curve comes from the reading with all the words of the header (full_names). An x axis
    column has no name_curve, no full_name_curve, no kind, no wavelength and no x_unit (""), and the unit of the
    reading with all_x (NO_UNIT if it has none).
    data has the values of each file that was read: name of the file -> DataFrame (see read_export_file, with column_ids).
    A missing folder gives ([], 0, [], an empty table, {}).
    """
    if not os.path.isdir(folder):
        return [], 0, [], empty_table(), {}
    units = set()
    column_rows = []
    text_columns = set()
    flat_columns = set()
    issues = {}
    data = {}
    unreadable = []
    file_count = 0
    for name in os.listdir(folder):
        if name.lower().endswith(EXTENSIONS):
            file_count += 1
            try:
                # A file with no unit (NO_UNIT) is not counted in the units; when plotting it gets
                # the unit that the user chose.
                # The header is read once; the sets of names below come from it.
                header, text_positions = read_columns_and_text(os.path.join(folder, name), options)
                values = read_export_file(os.path.join(folder, name), column_ids=True, options=options)
                columns = new_column_names(header)
                # The same columns, in the same order, named with all the words of the header (full_names).
                full_columns = new_column_names(header, full_names=True)
                # The same columns, each one named by the rule of the x axis (all_x): any column can be x or y.
                all_x_columns = new_column_names(header, all_x=True)
                # The header of each column as it is, with no rule.
                texts = [header_text(col) for col in header]
                unit = find_elution_unit(columns)
                if unit and unit != NO_UNIT:
                    units.add(unit)
                # The names of each column by the rule of the curves (only the value columns, the 2nd, 4th...: "" for
                # the x axis columns) and by the rule of the columns.
                curve_names = ["" if position % 2 == 0 else split_column_name(column)[0]
                               for position, column in enumerate(columns)]
                full_curve_names = ["" if position % 2 == 0 else split_column_name(column)[0]
                                    for position, column in enumerate(full_columns)]
                column_names = [split_column_name(column)[0] for column in all_x_columns]
                # The curves are the value columns (2nd, 4th...): one row of the table for each, with the kind
                # and the wavelength that search_columns writes.
                rows = []
                for position in range(1, len(columns), 2):
                    rows.append([name, curve_names[position], column_names[position],
                                 split_column_name(columns[position])[1], texts[position], full_curve_names[position],
                                 column_letter(position), "", "", split_column_name(columns[position - 1])[1],
                                 True])
                search_columns(columns, rows)
                # A value column has the row of its curve; an x axis column has no kind, no wavelength and no x_unit.
                # The unit of the x axis is chosen only later: a column with no unit has NO_UNIT here.
                curves_at = dict(zip(range(1, len(columns), 2), rows))
                for position, column in enumerate(all_x_columns):
                    if position in curves_at:
                        column_rows.append(tuple(curves_at[position]))
                    else:
                        column_rows.append((name, curve_names[position], column_names[position],
                                            split_column_name(column)[1], texts[position], full_curve_names[position],
                                            column_letter(position), "", "", "", False))
                text_columns.update((name, column_letter(position)) for position in text_positions)
                flat_columns.update((name, column) for column in values if is_flat(values[column]))
                for row in rows:
                    curve = dict(zip(ROW_COLUMNS, row))
                    issues[name, curve["column_id"]] = read_issues(curve["kind"], curve["x_unit"],
                                                                  values[curve["column_id"]])
                data[name] = values
            except Exception as error:
                unreadable.append((name, str(error)))
    table = make_table(column_rows, ["file", "column_id"], text_columns, flat_columns, issues)
    return unreadable, file_count, sort_units(units), table, data
