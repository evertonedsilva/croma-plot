# chroma-plot

Desktop tool that turns liquid chromatography runs, exported as text files, into
publication-ready plots. One possible use is the runs exported from ÄKTA systems (UNICORN software).

![Example plot](tests/reference/Superose.png)

## Features

- Plots every run in a folder in one go, one plot for each file, one for each curve or all the files in the same plot
- Finds the curves by itself and puts them on up to three y axes; you can choose the curves of each one, or any column of
  the files as x or y (**Any Columns as X or Y**)
- Absorbance at the chosen wavelengths, or at all the wavelengths of each file
- Optional curves:
  - conductivity
  - gradient (% B); one that never leaves 0 % starts off, and can be turned on in **Manual Curve Edit**
  - marks (bars, line or dots) and names of the fractions; the selected fractions can have their own format
- Files without absorbance (only fractions, conductivity or gradient) are plotted too
- Unit of the x axis (elution):
  - read from the files (ml, min, CV...) and listed in the window
  - or typed by hand, replacing the one of the files
  - or converted to another unit with a flow factor (e.g. ml to min)
  - a file with no unit is shown as `NaN`
- Shows the plot of each file while you change the options, with the values of the curves under the cursor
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
   many files were read, each one has a tab with its plot, and the wavelength and unit boxes are filled from them.
2. Choose the **Destination** folder (where the plots are saved).
3. Keep **Plot All Unique UV**, or choose the wavelengths in **Pick Found Ones**.
4. Click the fractions to select, on their tubes or on the plot: the darker the tube, the higher the mean absorbance.
5. Adjust the options (see below) and click **PLOT**. The plots saved are as the ones shown.
6. If a file was not plotted or has warnings, a report window opens.

The window has these groups of options:

| Group | What it sets |
| --- | --- |
| DIRECTORY | Folders, **Refresh** (reads the Source folder again), **Join All Files**, **One Plot per Curve**, PDF, PNG and DPI |
| CURVES | Wavelengths and curves to plot |
| FIGURE | Figure size and language |
| Graphic Axes | **XY Pair Curves** or **Any Columns as X or Y**, names and units of the files, limits and unit of each axis, and the curves of each y axis (and their x column, with **Any Columns as X or Y**). The options of the y axes are in **CUSTOM**, that opens with a click |
| Fractions | Which fractions have names and marks, the selected fractions of the open file and their format. **Use in All Files** selects them in the other files too, and **Low Marks for the Others** gives a low mark to the ones that are not selected |
| Format | Fonts, sizes, labels of the axes and legend |
| Text Values | Size of the marks and names of the fractions and of the other curves of text, and, only for the other curves, which values have names and marks |
| Data Visualization | The first 40 rows of the open file, or of another one chosen in its list, only to see them |

These buttons open other windows:

| Button | What it does |
| --- | --- |
| Manual Curve Edit | Name, type, wavelength and units of each curve, and the selected values of each curve of text |
| Manual Curve Format | Name, color, size and style of each curve, drawn as a line, points or bars |
| Name Selected Format, Mark Selected Format | How the names and the marks of the selected values are drawn |
| Pick Values | Marks the selected values in a list with the ones of the files |
| Import Options | Header lines, separator (tab, comma, semicolon, space or other) and encoding of the files |
| Axis Labels By File | The labels of the axes of each file, and whether they have the names and units of the files |

In Manual Curve Edit and Manual Curve Format, **Select By: Curve** changes a curve in all the files and **File** only in
one, and **Enable** turns it on or off. Choosing a folder, or **Refresh**, discards what was edited.

In Manual Curve Edit, **Obs** tells the problems found when the files were read, if there are any: the curve is empty, the
gradient never leaves 0 %, there is no x unit, or another curve of the file has the same nm. It also tells the curves
whose x unit is not the one of **Plot Only With X in**, which are not plotted. **File** also lists the files that could not be read, with
the reason.

Names that are not of fractions, such as `Waste`, `Out 1` or `Injection` (more than 3 characters that are not
digits), are plotted only when they are selected (the columns chosen with **Any Columns as X or Y**, always).

### Any columns as x or y

**XY Pair Curves** draws each curve against the x column right before it in the file. **Any Columns as X or Y** lets you
choose them:

1. **X1**, **X2** and **X3** are the x columns of the ones chosen in **Y1**, **Y2** and **Y3**. A column can be in only one
   of the y axes. A y column chosen before its x column gets the one of the file.
2. All the lists start in **Default**: the plot is the one of XY Pair Curves. After the first choice, only what is chosen
   is plotted; choose **Default** in any list to go back.
3. The two columns are matched line by line, so they must have been measured together.
4. After a choice, **Manual Curve Edit** shows all the columns: **Set X** makes one an x column, with its y columns in
   **Column Y**, so a y axis can have more than one x column.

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
| `chroma_plot_gui.py` | Main window (PySide6): each block is a class |
| `manual_windows.py` | The windows that the buttons open |
| `qt_widgets.py` | The pieces of the windows: colors, switches, fields and messages |
| `folder_model.py` | The files of the Source folder, the table that the options change and the plot of each file |
| `edit_model.py` | What Manual Curve Edit and Manual Curve Format change |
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
