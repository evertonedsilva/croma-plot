# chroma-plot

Desktop tool that turns liquid chromatography runs, exported as text files, into
publication-ready plots. One possible use is the runs exported from ÄKTA systems (UNICORN software).

![Example plot](tests/reference/HTP%20Superose.png)

## Features

- Plots every run in a folder in one go, one plot for each file or all the files in the same plot
- Finds the curves by itself and puts them on up to three y axes; you can choose the curves of each one, or any column of
  the files as x or y (**Any Columns as X or Y**)
- Absorbance at the chosen wavelengths, or at all the wavelengths of each file
- Optional curves:
  - conductivity
  - gradient (% B)
  - marks (bars, line or dots) and names of the fractions; the selected fractions can have their own format
- Files without absorbance (only fractions, conductivity or gradient) are plotted too
- Unit of the x axis (elution):
  - read from the files (ml, min, CV...) and listed in the window
  - or typed by hand, replacing the one of the files
  - or converted to another unit with a flow factor (e.g. ml to min)
  - a file with no unit is shown as `NaN`
- Axis limits and labels, fonts, sizes, legend and the look of each curve set from the interface
- Names, types and units of the curves can be edited, in all the files or only in one
- English or Portuguese labels
- Saves PNG and/or PDF, with the DPI you choose (300 by default)
- Reports on screen: how many files were read when the Source folder is chosen, and which
  files were not plotted or had warnings (a curve missing, empty or in another unit) after plotting

## Input

Tab-separated text files, with two columns (x and value) for each curve, e.g. the ones exported from UNICORN:

- `.txt` files (UTF-16)
- older `.asc` exports (plain text, decimal comma or point)
- `.csv` files and files with another separator (semicolon, `|`, spaces or comma), which is found by itself
- what is not found by itself (header lines, separator, encoding) can be set in **Import Options**

The header is detected by itself: it is every line before the first line of data (usually
two lines, the curve name and the unit). A file whose first column is not a number is
rejected and listed in the report.

Curves are found by keyword (the chosen wavelength, e.g. "280", and "Cond",
"Conc", "Frac"), so headers with a run-name prefix (e.g. `Run 01:10_Cond`)
are also read. The unit of the x axis is the last word of its header (e.g. `ml`, `min`, `CV`).
Example files are in [`examples/`](examples/).

## Installation

Tested with Python 3.12.

```bash
python -m venv .venv
# Windows: .venv\Scripts\activate    Linux/macOS: source .venv/bin/activate
pip install -r requirements.txt
```

## Usage

```bash
python chroma_plot_gui.py
```

![Window of the program](docs/window.png)

1. Choose the **Source** folder (the exported `.txt`, `.asc` or `.csv` files). A message says how
   many files were read, and the wavelength and unit boxes are filled from them.
2. Choose the **Destination** folder (where the plots are saved).
3. Keep **Plot All Unique UV**, or choose the wavelengths in **Pick Found Ones**.
4. Adjust the options (see below) and click **PLOT**.
5. If a file was not plotted or has warnings, a report window opens.

The window has these groups of options:

| Group | What it sets |
| --- | --- |
| DIRECTORY | Folders, **Refresh** (reads the Source folder again), **Join All Files**, PDF, PNG and DPI |
| PLOT OPTIONS | Figure size, language, wavelengths and curves to plot |
| GRAPHIC AXES | Limits and unit of each axis, and the curves of each y axis |
| FRACTIONS | Which fractions have names and marks, the selected fractions and their format |
| FORMAT | Fonts, sizes, labels of the axes and legend |
| TEXT VALUES | Size of the marks and names of the fractions and of the other curves of text, and, only for the other curves, the same options as FRACTIONS |
| DATA VISUALIZATION | The first 40 rows of a file, only to see them |

These buttons open other windows:

| Button | What it does |
| --- | --- |
| Manual Curve Edit | Name, type, wavelength and units of each curve, and the selected values of each curve of text |
| Manual Curve Format | Name, color, size and style of each curve, drawn as a line, points or bars |
| Name Selected Format, Mark Selected Format | How the names and the marks of the selected values are drawn |
| Pick Fractions, Pick Values | Marks the selected values in a list with the ones of the files |
| Import Options | Header lines, separator (tab, comma, semicolon, space or other) and encoding of the files |
| Axis Labels By File | The labels of the axes of each file |

In Manual Curve Edit and Manual Curve Format, **Select By: Curve** changes a curve in all the files and **File** only in
one, and **Enable** turns it on or off. Choosing a folder, or **Refresh**, discards what was edited.

Names that are not of fractions, such as `Waste`, `Out 1` or `Injection` (more than 3 characters that are not
digits), are plotted only when they are selected (with **Any Columns as X or Y**, always).

### X axis unit

1. **Plot Only With X in**: the x units of the curves of the Source folder, with the ones corrected by
   **Correct All X Units To** or **Manual Curve Edit**. Only the curves whose x axis is in the chosen unit
   are plotted. The last option, **—**, plots only the curves with no unit.
2. **Correct All X Units To**: type a unit; it replaces the one of the files (or sets one when the files
   have none).
3. **Convert X Unit To**: the files in the unit above are plotted in the unit typed here.
   The x axis is divided by the **Conversion Factor** (a flow, e.g. 0.5 ml/min: 10 ml become 20 min).
   A file already in this unit is kept as it is, and a file in any other unit is
   skipped and reported.

## Tests

```bash
pip install -r requirements.txt -r requirements-dev.txt
python -m pytest
```

The tests check the file reader and compare the plots of the example files
with reference images in `tests/reference/`. After an intentional change to
the plots, regenerate them with:

```bash
python tests/update_reference_images.py
```

## Project structure

| File | Purpose |
| --- | --- |
| `chroma_plot_gui.py` | Main window (Tkinter): each block is a class |
| `manual_windows.py` | The windows that the buttons open |
| `gui_rules.py` | What the windows calculate and check |
| `plotting.py` | Plotting |
| `reader.py` | Reads exported files and finds the curve columns |
| `config.py` | Plot settings (`PlotConfig`) |
| `tests/` | Tests and reference images |

## License

Released under the [MIT License](LICENSE).

## Disclaimer

This project is not affiliated with, endorsed by or sponsored by Cytiva.
ÄKTA and UNICORN are trademarks of Cytiva.
