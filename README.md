# chroma-plot

Desktop tool that turns liquid chromatography runs exported from ÄKTA systems
(UNICORN software) into publication-ready plots.

![Example plot](tests/reference/HTP%20Superose.png)

## Features

- Plots every run in a folder in one go
- Absorbance at one or two chosen wavelengths, or at all the wavelengths of each file
- Optional curves:
  - conductivity
  - gradient (% B)
  - fraction bars and fraction names, with the option to show only the selected fractions
    and highlight them
- Files without absorbance (only fractions, conductivity or gradient) are plotted too
- Unit of the x axis (elution):
  - read from the files (ml, min, CV...) and listed in the window
  - or typed by hand, replacing the one of the files
  - or converted to another unit with a flow factor (e.g. ml to min)
  - a file with no unit is shown as `NaN`
- Axis limits, fonts, sizes, line width, legend and fraction bars set from the interface
- English or Portuguese labels
- Saves PNG and/or PDF, with the DPI you choose (300 by default)
- Reports on screen: how many files were read when the Source folder is chosen, and which
  files were not plotted or had warnings (a curve missing, empty or in another unit) after plotting

## Input

Tab-separated text files exported from UNICORN:

- `.txt` files (UTF-16)
- older `.asc` exports (plain text, decimal comma or point)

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

1. Choose the **Source** folder (the exported `.txt` or `.asc` files). A message says how
   many files were read, and the wavelength and unit boxes are filled from them.
2. Choose the **Destination** folder (where the plots are saved).
3. Choose the **Wavelength** in the boxes, or tick **All**.
4. Adjust the options (see below) and click **PLOT**.
5. If a file was not plotted or has warnings, a report window opens.

The window has these groups of options:

| Group | What it sets |
| --- | --- |
| Output format | PDF, PNG and DPI |
| PLOT OPTIONS | Figure size, wavelengths, curves to plot, fraction names, language, x axis unit |
| FORMAT | Fonts and sizes of the title and of the graphic, line width |
| LEGEND | Font size and number of columns |
| GRAPHIC AXES | Automatic or typed limits of the x and y axes |
| FRAC BARS | Size, height and opacity of the fraction bars (all and selected) |
| FRAC LABELS | Size and position of the fraction names |

### X axis unit

1. **Use Only X Data In**: the x units of the curves of the Source folder, with the ones corrected by
   **Correct All X Units To** or **Manual Curve Edit**. Only the curves whose x axis is in the chosen unit
   are plotted. The last option, **—**, plots only the curves with no unit.
2. **Correct All X Units To**: type a unit; it replaces the one of the files (or sets one when the files
   have none).
3. **Convert X Unit**: the files in the unit above are plotted in the unit of **Convert To**.
   The x axis is divided by the **Conversion Factor** (a flow, e.g. 0.5 ml/min: 10 ml become 20 min).
   A file already in the unit of **Convert To** is kept as it is, and a file in any other unit is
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
| `manual_windows.py` | The windows Manual Curve Edit and Manual Curve Format |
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
