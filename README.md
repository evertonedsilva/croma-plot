# croma-plot

Desktop tool that turns liquid chromatography runs exported from ÄKTA systems
(UNICORN software) into publication-ready plots.

![Example plot](tests/reference/Desalting%20HiPrep%202610.png)

## Features

- Plots every run in a folder in one go
- Absorbance curve at the chosen wavelength, with optional:
  - conductivity curve
  - gradient (% B) curve
  - fraction bars and fraction names, with the option to highlight selected fractions
- Axis limits, fonts, sizes and fraction bar opacity set from the interface
- English or Portuguese labels
- Saves PNG and/or PDF

## Input

Text files (`.txt`) exported from UNICORN: tab-separated, UTF-16, with two
header lines (curve name and unit). Curves are found by keyword ("280",
"Cond", "Conc", "Fraction"), so headers with a run-name prefix
(e.g. `Run 01:10_Cond`) are also read. Example files are in
[`examples/`](examples/).

## Installation

Requires Python 3.10+.

```bash
python -m venv .venv
# Windows: .venv\Scripts\activate    Linux/macOS: source .venv/bin/activate
pip install -r requirements.txt
```

## Usage

```bash
python chroma_plot.py
```

1. Choose the **Source** folder (the exported `.txt` files).
2. Choose the **Destination** folder (where the plots are saved).
3. Adjust the options and click **PLOT**.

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
| `chroma_plot.py` | Interface (Tkinter) and plotting |
| `reader.py` | Reads exported files and finds the curve columns |
| `config.py` | Plot settings (`PlotConfig`) |
| `tests/` | Tests and reference images |

## Disclaimer

This project is not affiliated with, endorsed by or sponsored by Cytiva.
ÄKTA and UNICORN are trademarks of Cytiva.
