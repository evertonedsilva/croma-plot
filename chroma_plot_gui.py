"""The main window: choose the folders and plot settings, then plot every file."""
from tkinter import *
from tkinter import filedialog
from tkinter import messagebox
from tkinter import scrolledtext
from tkinter import ttk

from config import PlotConfig
from plotting import check_and_process_files_to_plot, default_labels, edited_labels, plotted_rows
from reader import (AXIS_LABEL_COLUMNS, COLUMN, column_key, CURVE, curves_of, empty_table, ImportOptions, NO_UNIT,
                    scan_folder, table_wavelengths)
from gui_rules import (AS_IN_FILES, bars_problem, choice_button_text, CHOICE_NAME_MAX, curve_label,
                       custom_axes_settings,
                       default_font, default_wavelengths, figure_size_problem, fill_axis_types, fill_bar_sizes,
                       fill_column_full_names, fill_default_axes, fill_full_names, fill_line_sizes, fill_new_fractions,
                       fill_selected_fractions,
                       fill_typed_units, fill_x_units, has_x_column,
                       folder_fractions, folder_message, folders_missing, font_sizes_problem,
                       forget_drawings_of_axis,
                       installed_fonts, in_y_axis,
                       kept_wavelengths, kept_x_unit, legend_columns_problem, limits_order_problem,
                       line_size_problem, mark_axis, named_rows, NO_CHOICE, NO_X_UNIT, nothing_to_plot, number_problem,
                       options_still_on, output_problem, plotted_wavelengths, report_text, screen_choice_rows,
                       SELECTED_FORMAT_DEFAULTS, selected_format_settings,
                       selected_fractions_problem, selected_fractions_text, set_x_column, shown_rows, standard_rows,
                       table_x_units, text_rows, title_distance_problem, toggle_choice, turn_on_x, use_own_x, uv_options, Y_AXES,
                       without_field_name, x_unit_settings, y_axes_distance_problem)
from manual_windows import AxisLabelsByFile, ImportOptionsWindow, ManualEdit, ManualFormat, MarksFormat, NamesFormat, pick_fractions

# Fixed width (in characters) of the button that opens a list, and the longest name shown on it, so
# "Select ..." always fits.
CHOICE_BUTTON_WIDTH = 42
# Width (in characters) of the fields that show the Source and Destination folders.
FOLDER_FIELD_WIDTH = 60
# Width (in characters) of the field to type the selected fractions, e.g. "2,3,4,5".
SELECTED_FRACTIONS_FIELD_WIDTH = 35
# Width (pixels) of each column of the PLOT OPTIONS block: it keeps the spacing the block had before.
# Column 1 is left out (it was empty space), so the block starts further to the left.
PLOT_OPTIONS_COLUMN_WIDTHS = {2: 110, 3: 111, 4: 127, 5: 125, 6: 131, 7: 105, 8: 107, 9: 101}
# Minimum width (pixels) of a column of the main window: the Height field of PLOT OPTIONS was what gave
# column 5 its width, and with it moved to its own frame the column keeps the width the rows below had.
CONTENT_COLUMN_WIDTHS = {5: 80}
# Width (in characters) of the boxes to choose the font of the title and of the graphic.
FONT_BOX_WIDTH = 25
# Figure size when the window opens, and the value a field goes back to when its size is not accepted:
# a width of 17 cm (two columns of an article) and a height that follows the golden ratio.
DEFAULT_DPI = 300
DEFAULT_WIDTH_CM = 17
DEFAULT_HEIGHT_CM = 10.5
# Bars when the window opens (Width %, Height %, Opacity %); Width and Height accept up to MAX_BAR_PERCENT (a bar wider
# or taller than its space is fine, e.g. to go over the neighbors).
DEFAULT_BAR_WIDTH = 80
DEFAULT_BAR_HEIGHT = 20
DEFAULT_BAR_OPACITY = 50
# The names of the fractions (Size % of the bar width, Distance % of the bar height, Height Oscillate, Position).
DEFAULT_LABEL_SIZE_PERCENT = 100
DEFAULT_LABEL_DISTANCE = 20
DEFAULT_LABEL_OSCILLATE = 75
DEFAULT_LABEL_POSITION = 40
# Limits of the axes when the window opens (typed in the fields; they are used only with "Custom:").
DEFAULT_X_MIN = 3
DEFAULT_X_MAX = 160
# Distance (points) of the third y axis from the second one, when the window opens, and the largest accepted.
DEFAULT_Y_AXES_DISTANCE = 50
# What the field of an axis label shows when the files have different ones; a click clears it.
ONE_LABEL_FOR_ALL = 'Click to use one for all'
# Fractions typed after "Selected:" when the window opens.
DEFAULT_SELECTED_FRACTIONS = '2,3,4,5'
# Columns of the legend when the window opens, and the most that fit in the plot.
DEFAULT_LEGEND_COLUMNS = 4
# Thickness (points) of the lines of the curves when the window opens, and the largest accepted.
DEFAULT_LINE_SIZE = 1
# Distance (points) between the title and the graphic when the window opens, and the largest accepted (up or down).
DEFAULT_TITLE_DISTANCE = 10
# Font sizes (points) when the window opens, and the range accepted for all of them.
DEFAULT_TITLE_FONT_SIZE = 12
DEFAULT_GRAPHIC_FONT_SIZE = 10
DEFAULT_TICKS_SIZE = 8
DEFAULT_LEGEND_FONT_SIZE = 8
DEFAULT_NAME_LABEL_SIZE = 8
# The tables of a folder that the window keeps (see scan_folder), and the end of the names of the columns that each one
# finds its curves by (see named_rows).
TABLE_SUFFIXES = {'curves': CURVE, 'columns': COLUMN}


def show_report(text, title="Plot report"):
    """Window with a scroll bar showing the report; it stays open until closed."""
    window = Toplevel()
    window.title(title)
    box = scrolledtext.ScrolledText(window, width=70, height=20)
    box.insert(END, text)
    box.config(state=DISABLED)  # read-only
    box.pack(fill=BOTH, expand=True, padx=5, pady=5)
    Button(window, text="OK", command=window.destroy).pack(pady=5)


class ErrorBalloon:
    """Small balloon with an error text, under a widget. It closes with a click anywhere in the window, or after a while."""
    CLOSE_AFTER_MS = 5000
    # The click that opens the balloon (e.g. on another field) must not close it right away.
    IGNORE_CLICKS_MS = 300

    def __init__(self, window):
        self.window = None
        self.accepts_click = False
        window.bind_all('<Button-1>', self.close_on_click, add='+')

    def show(self, widget, text):
        self.close()
        self.accepts_click = False
        self.window = Toplevel(widget)
        self.window.overrideredirect(True)  # no title bar or border: only the text
        self.window.geometry(f"+{widget.winfo_rootx()}+{widget.winfo_rooty() + widget.winfo_height() + 2}")
        Label(self.window, text=text, bg='lightyellow', fg='red', relief=SOLID, borderwidth=1,
              padx=4, pady=2).pack()
        self.window.after(self.CLOSE_AFTER_MS, self.close)
        self.window.after(self.IGNORE_CLICKS_MS, self.accept_click)

    def accept_click(self):
        self.accepts_click = True

    def close_on_click(self, event):
        if self.accepts_click:
            self.close()

    def close(self):
        if self.window is not None:
            self.window.destroy()
            self.window = None


def select_directory(path_var):
    """Ask for a folder and put it in path_var. True if one was chosen, False if the dialog was canceled."""
    directory = filedialog.askdirectory()
    if directory:
        path_var.set(directory)
    return bool(directory)


def set_enabled(enabled, widgets):
    """Turn the widgets on (True) or off (False)."""
    for widget in widgets:
        widget.config(state=NORMAL if enabled else DISABLED)


class Folders:
    """The rows of the Source and Destination folders and of the output formats."""

    def __init__(self, window):
        self.window = window
        self.make_folders()

    def make_folders(self):
        """The rows of the Source and Destination folders and of the output formats."""
        self.window.row_interface = 1
        # Instruction shown at the top of the window.

        Label(self.window.content_frame,
              text = "Only choose your directories and press PLOT if you don't know what to do.",
              font= ('Helvetica 10 bold')).grid(column=0, row=self.window.row_interface,padx = 2, pady=5, sticky='we',
                                                columnspan=20)

        self.window.row_interface +=1

        # Source row: the folder with the files to plot. The Destination folder is in the next row.
        Label(self.window.content_frame, text = 'DIRECTORY:').grid(column=0, row=self.window.row_interface,padx = 2,
                                                                   pady=1, sticky='e')
        self.source_dir_var = StringVar(value='C:/')
        # True once a folder was chosen with the button: the "C:/" at the start is only a hint.
        self.source_chosen = BooleanVar(value=False)

        # Button to choose the folder
        Button(self.window.content_frame, text="Source:", command=self.choose_source_directory).grid(
            column=1, row=self.window.row_interface, padx=2, pady=5, sticky='e')
        # Read-only field with the path: it changes only through the Source button, which also fills the boxes.
        source_row = Frame(self.window.content_frame)
        source_row.grid(column=2, row=self.window.row_interface, padx=4, pady=5, sticky='w', columnspan=20)
        Entry(source_row, textvariable=self.source_dir_var, width=FOLDER_FIELD_WIDTH, state='readonly').pack(side=LEFT)
        # Reads the folder again, as if it was chosen now; on only after a folder is chosen.
        self.refresh_button = Button(source_row, text="Refresh", state=DISABLED,
                                     command=self.window.update_wavelength_list)
        self.refresh_button.pack(side=LEFT, padx=(10, 0))
        self.import_options = ImportOptions()
        Button(source_row, text="Import Options", command=lambda: ImportOptionsWindow(
            self.import_options, self.use_import_options)).pack(side=LEFT, padx=(10, 0))
        self.join_files = BooleanVar(value=False)
        self.separate_curves = BooleanVar(value=False)
        # The two are never both marked: marking one unmarks the other.
        for text, option, other in (("Join All Files", self.join_files, self.separate_curves),
                                    ("One Plot per Curve", self.separate_curves, self.join_files)):
            Checkbutton(source_row, text=text, variable=option,
                        command=lambda option=option, other=other: other.set(other.get() and not option.get())).pack(
                side=LEFT, padx=(15, 0))

        self.window.row_interface += 1

        self.destination_dir_var = StringVar(value='C:/')
        self.destination_chosen = BooleanVar(value=False)

        # Button to choose the folder
        Button(self.window.content_frame, text="Destination:", command=self.choose_destination_directory).grid(
            column=1, row=self.window.row_interface, padx=2, pady=5, sticky='e')

        # Destination field and output options in one frame, so the options stay right after the field.
        destination_row = Frame(self.window.content_frame)
        destination_row.grid(column=2, row=self.window.row_interface, padx=4, pady=5, sticky='w', columnspan=20)

        # Read-only field with the path: it changes only through the Destination button.
        Entry(destination_row, textvariable=self.destination_dir_var, width=FOLDER_FIELD_WIDTH,
              state='readonly').pack(side=LEFT)

        Label(destination_row, text = 'Output format:').pack(side=LEFT, padx=(25, 2))

        self.plot_pdf = BooleanVar(value=True)
        pdf_button = Checkbutton(destination_row, text="PDF", variable=self.plot_pdf,
                                 command=lambda: self.keep_one_output(self.plot_pdf, pdf_button))
        pdf_button.pack(side=LEFT)

        self.plot_png = BooleanVar(value=True)
        png_button = Checkbutton(destination_row, text="PNG", variable=self.plot_png,
                                 command=lambda: self.keep_one_output(self.plot_png, png_button))
        png_button.pack(side=LEFT)

        Label(destination_row, text="DPI:").pack(side=LEFT, padx=(5, 2))
        self.plot_resolution = DoubleVar(value=DEFAULT_DPI)
        self.dpi_field = Entry(destination_row, textvariable=self.plot_resolution, width=5)
        self.dpi_field.pack(side=LEFT, padx=(2, 5))

        # Empty row that separates the rows above from the next block.
        Label(self.window.content_frame, text = '').grid(column=0, row=self.window.row_interface,padx = 2, pady=2,
                                                         sticky='e')
        self.window.row_interface +=1

    def choose_source_directory(self):
        # Only a chosen folder updates the fields; canceling the dialog keeps everything as it was.
        if select_directory(self.source_dir_var):
            self.source_chosen.set(True)
            self.refresh_button.config(state=NORMAL)
            self.window.update_wavelength_list()

    def use_import_options(self, options):
        """OK in "Import Options": the folder, if there is one, is read again with them."""
        self.import_options = options
        if self.source_chosen.get():
            self.window.update_wavelength_list()

    def choose_destination_directory(self):
        if select_directory(self.destination_dir_var):
            self.destination_chosen.set(True)

    def keep_one_output(self, variable, button):
        """Called by the PDF and PNG boxes: the last one marked cannot be unmarked, and the balloon tells why."""
        problem = output_problem(self.plot_pdf.get(), self.plot_png.get())
        if problem:
            variable.set(True)
            self.window.error_balloon.show(button, problem)


class PlotOptions:
    """The block PLOT OPTIONS: the figure and the curves; and the block FRACTIONS."""

    def __init__(self, window):
        self.window = window
        self.make_plot_options()
        self.make_wavelengths()
        self.make_curve_options()

    def make_plot_options(self):
        """The start of the block PLOT OPTIONS: the size of the figure and the language."""
        # Its title is the button that opens and closes it (make_collapsible, after the last widget); it starts open.
        self.plot_first_row = self.window.row_interface
        self.plot_title = Button(self.window.content_frame, relief=FLAT, anchor='w')
        self.plot_title.grid(column=0, row=self.window.row_interface, padx=2, pady=1, sticky='nw')

        # The first three rows of the block (figure size, XY pairs or any columns, and curves) are in their own frame,
        # so their spacing does not depend on the columns of the rows below.
        self.first_rows = Frame(self.window.content_frame)
        self.first_rows.grid(column=1, row=self.window.row_interface, padx=(41, 0), pady=1, sticky='nw', columnspan=20)

        # Figure size.
        size_row = Frame(self.first_rows)
        size_row.pack(anchor='w')
        Label(size_row, text="Width (cm):").pack(side=LEFT, padx=(5, 2))
        width_default = StringVar(value=DEFAULT_WIDTH_CM)
        self.fig_width_cm_field = Entry(size_row, textvariable=width_default, width=5)
        self.fig_width_cm_field.pack(side=LEFT, padx=(2, 5))
        Label(size_row, text="Height (cm):").pack(side=LEFT, padx=(5, 2))
        height_default = StringVar(value=DEFAULT_HEIGHT_CM)
        self.fig_height_cm_field = Entry(size_row, textvariable=height_default, width=5)
        self.fig_height_cm_field.pack(side=LEFT, padx=(2, 5))
        # Language of the texts of the plot, in the same row.
        Label(size_row, text="Language:").pack(side=LEFT, padx=(45, 2))
        self.lang = StringVar(value='en')
        Radiobutton(size_row, text="English", variable=self.lang, value='en').pack(side=LEFT)
        Radiobutton(size_row, text="Português", variable=self.lang, value='pt').pack(side=LEFT, padx=(10, 0))
        # Small balloon, under the field, with the problem of the figure size (DPI, Width, Height). It opens when one of
        # the three fields loses the focus (and that field goes back to its default), and closes with a click
        # anywhere in the window, or after 5 seconds.
        self.window.error_balloon = ErrorBalloon(self.window.main_window)

        self.window.balloon_on_focus_out({self.window.folders.dpi_field: (self.window.folders.plot_resolution,
                                                                          DEFAULT_DPI),
                                          self.fig_width_cm_field: (width_default, DEFAULT_WIDTH_CM),
                                          self.fig_height_cm_field: (height_default, DEFAULT_HEIGHT_CM)},
                                         lambda: figure_size_problem(self.window.folders.dpi_field.get(),
                                                                     self.fig_width_cm_field.get(),
                                                                     self.fig_height_cm_field.get()))

        # The row of the buttons "XY | XY Pair Curves" and "Any Columns as X or Y" (made by CustomAxes), with the names and
        # the units of the curves after them.
        mode_row = Frame(self.first_rows)
        mode_row.pack(anchor='w', pady=2)
        self.mode_buttons = Frame(mode_row)
        self.mode_buttons.pack(side=LEFT, padx=(5, 0))
        self.names_row = Frame(mode_row)
        self.names_row.pack(side=LEFT, padx=(20, 0))
        # Names of the curves from the table (user_full_name_curve), with no translation; only the names, the units come
        # from "Use File Units". The columns chosen with the free x axis always use the two.
        self.raw_col_names = BooleanVar(value=False)
        # The units of the curves with a kind: the ones of the files, or the fixed ones (FIXED_UNITS). It writes in the
        # table of the folder when it is changed (write_typed_units), and again when a folder is chosen.
        self.use_file_units = BooleanVar(value=False)
        self.add_file_checks(self.names_row)

        self.window.row_interface +=2
        self.plot_last_row = self.window.row_interface - 1

    def add_file_checks(self, parent, when_clicked=lambda: None):
        """Put "Use File Y Names" and "Use File Units" in parent: they are in PLOT OPTIONS and in "Axis Labels By File", with
        the same marks. when_clicked is called after a click."""
        def click_units():
            self.window.custom_axes.write_typed_units(start_again=True)
            when_clicked()

        Checkbutton(parent, text="Use File Y Names", variable=self.raw_col_names, command=when_clicked).pack(side=LEFT)
        Checkbutton(parent, text="Use File Units", variable=self.use_file_units, command=click_units).pack(
            side=LEFT, padx=(20, 0))

    def make_wavelengths(self):
        """The start of the row of PLOT OPTIONS with the curves to plot: the wavelengths."""
        self.wavelength_row = Frame(self.first_rows)
        self.wavelength_row.pack(anchor='w')
        Label(self.wavelength_row, text="Wavelength (nm):").pack(side=LEFT, padx=(5, 2))
        # "Plot All Unique UV" plots one UV curve of each file for each wavelength, and the UV curves with no wavelength,
        # and unmarks "Pick Found Ones" (see uv_options). It starts marked.
        self.all_wavelengths = BooleanVar(value=PlotConfig().all_wavelengths)
        Checkbutton(self.wavelength_row, text="Plot All Unique UV", variable=self.all_wavelengths,
                    command=lambda: self.toggle_uv_options("all")).pack(side=LEFT)
        # "Pick Found Ones": while marked, the button that opens the list of the wavelengths of the Source folder, each
        # one with a box to mark, is on, and "Plot All Unique UV" is unmarked; the list is filled when the folder is
        # chosen. It starts unmarked when "Plot All Unique UV" starts marked.
        self.pick_wavelengths = BooleanVar(value=not self.all_wavelengths.get())
        Checkbutton(self.wavelength_row, text="Pick Found Ones", variable=self.pick_wavelengths,
                    command=lambda: self.toggle_uv_options("pick")).pack(side=LEFT, padx=(0, 2))
        self.chosen_wavelengths = []  # the marked wavelengths, in the order of the clicks
        self.wavelength_marks = {}  # the variable of the box of each wavelength in the list
        # Greyed out while "Pick Found Ones" is unmarked.
        self.wavelength_button = Menubutton(self.wavelength_row, text=choice_button_text(self.chosen_wavelengths),
                                            relief=RAISED,
                                            state=NORMAL if self.pick_wavelengths.get() else DISABLED)
        self.wavelength_menu = Menu(self.wavelength_button, tearoff=0)
        self.wavelength_button.config(menu=self.wavelength_menu)
        self.wavelength_button.pack(side=LEFT, padx=(2, 5))

    def clear_choices(self, chosen, marks, button):
        # Called by "—" in a list (the wavelengths, the curves of a y axis): unmarks everything.
        chosen.clear()
        for mark in marks.values():
            mark.set(False)
        button.config(text=choice_button_text(chosen))

    def chosen_rows(self, table):
        """Which rows of the table the options choose (see screen_choice_rows)."""
        return screen_choice_rows(table, plotted_wavelengths(self.pick_wavelengths.get(), self.chosen_wavelengths),
                                  self.all_wavelengths.get(), self.plot_grad.get(), self.plot_cond.get(),
                                  self.plot_frac.get())

    def sync_enabled(self, rows=None):
        """The options turn on (user_enabled) the curves they choose and off the others (see screen_choice_rows), in all
        their files: only in the rows given (the ones of the option clicked), else in every row (a new folder). Manual
        Edit and the lists of the y axes can then turn each one on or off."""
        table = self.window.folder['table']
        chosen = self.chosen_rows(table)
        if rows is None:
            table["user_enabled"] = chosen
            self.window.custom_axes.forget_groups()
        else:
            table.loc[rows, "user_enabled"] = chosen[rows]
        self.window.custom_axes.show_axes()

    def show_enabled(self):
        """The options follow the curves that are on, after they were turned on or off in another place: an option with all
        its curves off is unmarked. With no curves (no folder yet) they stay as they are, for the next folder."""
        table = self.window.folder['table']
        if curves_of(table).empty:
            return
        wavelengths = table_wavelengths(curves_of(table))
        # The kinds and the wavelengths may have changed: the list is made again, keeping marked the wavelengths still in it.
        still_on = options_still_on(table, kept_wavelengths(self.chosen_wavelengths, wavelengths),
                                    self.all_wavelengths.get(), self.plot_grad.get(), self.plot_cond.get(),
                                    self.plot_frac.get())
        for option, name in ((self.all_wavelengths, "all_wavelengths"), (self.plot_grad, "plot_grad"),
                             (self.plot_cond, "plot_cond"), (self.plot_frac, "plot_frac")):
            option.set(still_on[name])
        self.fill_wavelength_list(wavelengths, still_on["wavelengths"])

    def toggle_uv_options(self, clicked):
        # Called by "Plot All Unique UV" ("all") and "Pick Found Ones" ("pick"): never both marked. The UV curves
        # follow them (sync_enabled).
        all_on, pick_on = uv_options(clicked, self.all_wavelengths.get(), self.pick_wavelengths.get())
        self.all_wavelengths.set(all_on)
        self.pick_wavelengths.set(pick_on)
        self.wavelength_button.config(state=NORMAL if pick_on else DISABLED)
        self.sync_enabled(standard_rows(self.window.folder['table'], "UV"))

    def mark_wavelength(self, wavelength):
        # Called by a box of the list: marks or unmarks its wavelength and shows the result on the button. Its UV
        # curves follow it (sync_enabled).
        self.chosen_wavelengths[:] = toggle_choice(self.chosen_wavelengths, wavelength)
        self.wavelength_button.config(text=choice_button_text(self.chosen_wavelengths))
        self.sync_enabled(standard_rows(self.window.folder['table'], "UV", wavelength))

    def clear_wavelengths(self):
        # Called by "—" in the list of the wavelengths: unmarks them all, and their UV curves follow (sync_enabled).
        self.clear_choices(self.chosen_wavelengths, self.wavelength_marks, self.wavelength_button)
        self.sync_enabled(standard_rows(self.window.folder['table'], "UV"))

    def sync_kind(self, kind):
        # Called by "Plot Gradient", "Plot Conductivity" and "Plot Fractions": their curves follow them.
        self.sync_enabled(standard_rows(self.window.folder['table'], kind))

    def fill_wavelength_list(self, wavelengths, chosen):
        """Put the wavelengths of the folder in the list, with the chosen ones marked, after "—" (none)."""
        self.chosen_wavelengths[:] = chosen
        self.wavelength_menu.delete(0, END)
        self.wavelength_marks.clear()
        if wavelengths:
            self.wavelength_menu.add_command(label=NO_CHOICE, command=self.clear_wavelengths)
        for wavelength in wavelengths:
            self.wavelength_marks[wavelength] = BooleanVar(value=wavelength in self.chosen_wavelengths)
            self.wavelength_menu.add_checkbutton(label=wavelength, variable=self.wavelength_marks[wavelength],
                                                 command=lambda wavelength=wavelength: self.mark_wavelength(wavelength))
        self.wavelength_button.config(text=choice_button_text(self.chosen_wavelengths))

    def make_curve_options(self):
        """The other curves to plot, on the row of the wavelengths, and the button of "Manual Edit"."""
        # Plot the gradient (Conc) curve.
        self.plot_grad = BooleanVar(value=True)
        Checkbutton(self.wavelength_row, text="Plot Gradient", variable=self.plot_grad,
                    command=lambda: self.sync_kind("Conc")).pack(side=LEFT, padx=(25, 0))
        # Plot the conductivity curve.
        self.plot_cond = BooleanVar(value=True)
        Checkbutton(self.wavelength_row, text="Plot Conductivity", variable=self.plot_cond,
                    command=lambda: self.sync_kind("Cond")).pack(side=LEFT, padx=(10, 0))
        # Plot the bars of the fractions.
        self.plot_frac = BooleanVar(value=True)
        Checkbutton(self.wavelength_row, text="Plot Fractions", variable=self.plot_frac,
                    command=lambda: self.sync_kind("Fraction")).pack(side=LEFT, padx=(10, 0))
        # Button of the window to edit the curves by hand (the columns with the free x and y columns: see
        # open_edit_curves): alone in its row, in the center, as "Manual Format".
        Button(self.window.content_frame, text="Manual Curve Edit", command=self.window.open_edit_curves).grid(
            column=0, row=self.plot_first_row + 1, pady=(2, 10), columnspan=21)

    def make_fraction_options(self):
        """The block FRACTIONS. It is under GRAPHIC AXES, so the main window calls this after making it."""
        self.fractions_row = self.window.row_interface
        self.window.row_interface +=1
        self.fractions_title = Button(self.window.content_frame, relief=FLAT, anchor='w')
        self.fractions_title.grid(column=0, row=self.fractions_row, padx=2, pady=(10, 1), sticky='nw')
        # In its own frame, with fixed column widths, so its spacing does not depend on the other rows.
        self.plot_options = Frame(self.window.content_frame)
        self.plot_options.grid(column=1, row=self.fractions_row, pady=(10, 1), sticky='nw', columnspan=20)
        for column, width in PLOT_OPTIONS_COLUMN_WIDTHS.items():
            self.plot_options.columnconfigure(column, minsize=width)
        self.selected = SelectedValues(self.window, self.plot_options, True)

    def show_rows(self, shown):
        """Show the options that choose the curves, or take them out: the free x axis does not use them."""
        if shown:
            self.wavelength_row.pack(anchor='w')
        else:
            self.wavelength_row.pack_forget()


class SelectedValues:
    """The rows that choose which values of the curves of text have names and marks, and the format of the selected ones:
    of the fractions in FRACTIONS and, with fractions False, of the other curves in TEXT VALUES (see text_rows)."""

    def __init__(self, window, parent, fractions):
        self.window = window
        self.fractions = fractions
        # The format of the selected values; the button of each part is on only with the "Show Selected" of its row.
        self.selected_format = dict(SELECTED_FORMAT_DEFAULTS)
        names_text, marks_text, selected_text, pick_text = (
            ("Fraction Names:", "Fraction Marks:", "Selected Fractions:", "Pick Fractions") if fractions else
            ("Names:", "Marks:", "Selected Values:", "Pick Values"))
        # Which values have their names in the plot: with both, the selected ones have their own format.
        self.names_all, self.names_selected, self.names_format_button = self.make_row(
            parent, 2, names_text, "Name Selected Format", NamesFormat)
        # Which values have their marks (bars, line or dots): with both, the selected ones are over the others.
        self.marks_all, self.marks_selected, self.marks_format_button = self.make_row(
            parent, 3, marks_text, "Mark Selected Format", MarksFormat)

        # The selected values, separated by commas, and the window to choose them: on only while the names or the
        # marks are of them. On the row of the names, after its button.
        selected_row = Frame(self.names_format_button.master)
        selected_row.pack(side=LEFT)
        Label(selected_row, text=selected_text).pack(side=LEFT, padx=(15, 2))
        self.default = DEFAULT_SELECTED_FRACTIONS if fractions else ''
        self.text = StringVar(value=self.default)
        self.text.trace_add('write', self.write)
        self.field = Entry(selected_row, state=DISABLED, textvariable=self.text, width=SELECTED_FRACTIONS_FIELD_WIDTH)
        self.field.pack(side=LEFT, padx=(2, 5))
        self.window.balloon_on_focus_out({self.field: (self.text, self.default)}, self.problem)
        self.pick_button = Button(selected_row, text=pick_text, state=DISABLED, command=self.open_pick)
        self.pick_button.pack(side=LEFT, padx=5)

    def make_row(self, parent, row, title, format_text, format_window):
        """Put on the row "Show All", "Show Selected" and the button of the format of the selected ones, that opens format_window.
        Returns the variables of the two and the button."""
        frame = Frame(parent)
        frame.grid(column=1, row=row, columnspan=9, sticky='w', pady=1)
        Label(frame, text=title, width=18, anchor='e').pack(side=LEFT, padx=(5, 2))
        show_all, selected = BooleanVar(value=True), BooleanVar(value=False)
        Checkbutton(frame, text="Show All", variable=show_all).pack(side=LEFT)
        Checkbutton(frame, text="Show Selected", variable=selected, command=self.apply_selected).pack(side=LEFT)
        button = Button(frame, text=format_text, state=DISABLED,
                        command=lambda: format_window(self.selected_format, self.selected_format.update))
        button.pack(side=LEFT, padx=(10, 5))
        return show_all, selected, button

    def write(self, *_):
        # The field writes in the table of the folder, in all the files, when it is typed or a folder is chosen.
        fill_selected_fractions(self.window.folder['table'], self.text.get(), self.fractions)

    def start_folder(self):
        """A new folder: the field writes in its table."""
        if self.text.get() == AS_IN_FILES:
            # The selected values of each curve were of the other folder.
            self.text.set(self.default)
        self.write()

    def fill_new(self, old_table, table):
        """The curves that came to the block (old_table: the table before) get the values of the field."""
        fill_new_fractions(old_table, table, self.text.get(), self.fractions)

    def show(self):
        """The field shows the selected values of the table after "Manual Edit", which can have others in each curve."""
        text = selected_fractions_text(self.window.folder['table'], self.fractions)
        if text is not None:
            self.text.set(text)

    def has_selected(self):
        """True while the names or the marks are of the selected values."""
        return self.names_selected.get() or self.marks_selected.get()

    def problem(self):
        return selected_fractions_problem(self.field.get(), self.fractions)

    def apply_selected(self):
        set_enabled(self.names_selected.get(), [self.names_format_button])
        set_enabled(self.marks_selected.get(), [self.marks_format_button])
        set_enabled(self.has_selected(), [self.field, self.pick_button])

    def open_pick(self):
        table = self.window.folder['table']
        names = folder_fractions(table[text_rows(table, self.fractions)], self.window.folder['data'])
        pick_fractions(names, self.text, self.window.main_window, self.fractions)

    def parameters(self):
        """The settings of PlotConfig that the rows give."""
        return {'fraction_names_auto': self.names_all.get(), 'frac_names_selected': self.names_selected.get(),
                'frac_marks_all': self.marks_all.get(), 'frac_marks_selected': self.marks_selected.get(),
                **selected_format_settings(self.selected_format)}


class XUnit:
    """The unit of the x axis and its conversion, in GRAPHIC AXES, right of the limits of the x axis."""

    def __init__(self, window):
        self.window = window
        # What the Plot Only With X in box had before "Correct All X Units To" was marked; None while it is not marked.
        self.unit_before = None
        self.make_x_unit_rows()

    def make_x_unit_rows(self):
        """The unit of the x axis on the row of X min and its conversion on the row of X max."""
        x_unit_row = Frame(self.window.limits.x_limits)
        x_unit_row.grid(column=4, row=0, padx=(15, 0), sticky='w')
        Label(x_unit_row, text="Plot Only With X in:").pack(side=LEFT, padx=(5, 2))
        # The units of the files of the Source folder, filled when the folder is chosen.
        self.detected_x_units_box = ttk.Combobox(x_unit_row, values=[NO_X_UNIT], state='readonly', width=6)
        self.detected_x_units_box.set(NO_X_UNIT)
        self.detected_x_units_box.pack(side=LEFT, padx=(2, 15))
        # "Correct All X Units To": the user types the unit, and it replaces the one of the files.
        self.correct_all_x_units = BooleanVar(value=False)
        self.correct_all_x_units_button = Checkbutton(x_unit_row, text="Correct All X Units To",
                                                      variable=self.correct_all_x_units,
                                                      command=self.toggle_correct_all_x_units)
        self.correct_all_x_units_button.pack(side=LEFT)
        self.correct_all_x_units_text = StringVar(value=NO_X_UNIT)
        self.correct_all_x_units_field = Entry(x_unit_row, textvariable=self.correct_all_x_units_text, width=8,
                                               state=DISABLED)
        self.correct_all_x_units_field.pack(side=LEFT, padx=(2, 5))

        # Conversion, on the row of X max: the files are in the unit above and go to "Convert To".
        conversion_row = Frame(self.window.limits.x_limits)
        conversion_row.grid(column=4, row=1, padx=(15, 0), sticky='we')
        self.conversion_on = BooleanVar(value=False)
        Checkbutton(conversion_row, text="Convert X Unit To", variable=self.conversion_on,
                    command=self.toggle_conversion).pack(side=LEFT)
        self.convert_to_text = StringVar(value='min')
        self.convert_to_field = Entry(conversion_row, textvariable=self.convert_to_text, width=8, state=DISABLED)
        self.convert_to_field.pack(side=LEFT, padx=(2, 10))
        # On the right side, so its field ends where the one of "Correct All X Units To", above it, ends.
        self.conversion_factor_text = StringVar(value='0.5')
        self.conversion_factor_field = Entry(conversion_row, textvariable=self.conversion_factor_text, width=8,
                                             state=DISABLED)
        self.conversion_factor_field.pack(side=RIGHT, padx=(2, 5))
        Label(conversion_row, text="Conversion Factor:").pack(side=RIGHT, padx=(5, 2))

        self.correct_all_x_units.trace_add('write', self.write_x_units)
        self.correct_all_x_units_text.trace_add('write', self.write_x_units)

    def toggle_correct_all_x_units(self):
        # The field of "Correct All X Units To" is on only while its button is marked.
        if self.correct_all_x_units.get():
            if self.correct_all_x_units_text.get() == NO_X_UNIT:
                self.correct_all_x_units_text.set('')
            self.correct_all_x_units_field.config(state=NORMAL)
        else:
            self.correct_all_x_units_field.config(state=DISABLED)

    def write_x_units(self, *_):
        # "Correct All X Units To" writes in the table of the folder as soon as it is marked or its unit typed, not at
        # PLOT: the unit of the x axis of each curve, and then its name, so the table shows what will be plotted.
        # Unmarked, the Plot Only With X in box has again the unit that it had before.
        correcting = self.correct_all_x_units.get()
        if correcting and self.unit_before is None:
            self.unit_before = self.detected_x_units_box.get()
        x_unit = x_unit_settings(self.detected_x_units_box.get(), self.correct_all_x_units.get(),
                                 self.correct_all_x_units_text.get(), False, '', '')[0]['x_unit']
        fill_x_units(self.window.folder['table'], x_unit, self.correct_all_x_units.get(),
                     not self.window.edit_state['edit_window_opened'])
        if not self.window.edit_state['edit_window_opened']:
            fill_full_names(self.window.folder['table'])
        if not correcting and self.unit_before is not None:
            self.detected_x_units_box.set(self.unit_before)
            self.unit_before = None
        self.refresh_x_units_box()

    def refresh_x_units_box(self):
        """Make the list of the Plot Only With X in box again from the x units of the table (table_x_units), keeping
        the chosen unit while it is in it (kept_x_unit); with no unit, the box is locked on "—"."""
        units = table_x_units(self.window.folder['table'])
        self.detected_x_units_box.config(values=units or [NO_X_UNIT])
        self.detected_x_units_box.set(kept_x_unit(self.detected_x_units_box.get(), units))
        self.detected_x_units_box.config(state='readonly' if units else 'disabled')
        self.window.axis_labels.show()

    def toggle_conversion(self):
        # The fields of the conversion are on only while its button is marked.
        state = NORMAL if self.conversion_on.get() else DISABLED
        self.convert_to_field.config(state=state)
        self.conversion_factor_field.config(state=state)

    def apply_x_unit_state(self, units):
        """The fields of the x unit for the units of a new folder (see table_x_units): with units, the first one is
        chosen and "Correct All X Units To" is free; without any, it is marked and locked, with NO_UNIT in its field.
        The list of the box is made by write_x_units, called when the variables below change."""
        self.unit_before = None
        self.detected_x_units_box.set(units[0] if units else NO_X_UNIT)
        self.correct_all_x_units.set(not units)
        self.correct_all_x_units_button.config(state=NORMAL if units else DISABLED)
        self.correct_all_x_units_text.set(NO_X_UNIT if units else NO_UNIT)
        self.correct_all_x_units_field.config(state=DISABLED if units else NORMAL)


class AxisLimits:
    """The start of the block GRAPHIC AXES: the limits of the x axis (the ones of the y axes are in CustomAxes)."""

    def __init__(self, window):
        self.window = window
        self.make_graphic_axes()

    def make_graphic_axes(self):
        """The start of the block GRAPHIC AXES: its title and the limits of the x axis."""
        # The blocks GRAPHIC AXES, FORMAT and TEXT VALUES open and close with the button that is their title
        # (make_collapsible, after the last widget). The rows of each block are noted along the way.
        self.axes_first_row = self.window.row_interface

        # Limits of the x axis, right under the plot options: automatic, or typed by the user.
        self.axes_title = Button(self.window.content_frame, relief=FLAT, anchor='w')
        self.axes_title.grid(column=0, row=self.window.row_interface, padx=2, pady=(4, 1), sticky='nw')
        # The unit of the x axis and its conversion go in x_limits too, right of the limits (XUnit).
        self.x_limits = Frame(self.window.content_frame)
        self.x_limits.grid(column=1, row=self.window.row_interface, columnspan=20, pady=1, sticky='nw')

        self.x_min_aut, self.x_min_user, self.x_min_user_field = self.make_limit(self.x_limits, 0, "X min",
                                                                                 DEFAULT_X_MIN)
        self.x_max_aut, self.x_max_user, self.x_max_user_field = self.make_limit(self.x_limits, 1, "X max",
                                                                                 DEFAULT_X_MAX)
        self.window.balloon_for_limits("X", (self.x_min_user_field, self.x_min_user, DEFAULT_X_MIN, self.x_min_aut),
                                       (self.x_max_user_field, self.x_max_user, DEFAULT_X_MAX, self.x_max_aut))

        self.window.row_interface +=1

    def make_limit(self, parent, row, name, default):
        """Put on the row the limit of an axis (name, e.g. "X min"), "Automatic" or "Custom" (typed). Returns the variable
        of Automatic/Custom, the one of the typed value and its field."""
        auto = BooleanVar(value=True)
        value = DoubleVar(value=default)
        Label(parent, text=f"{name}:").grid(column=0, row=row, padx=(5, 2), pady=1, sticky='e')
        Radiobutton(parent, text="Automatic", variable=auto, value=True,
                    command=lambda: set_enabled(False, [field])).grid(column=1, row=row, sticky="we")
        Radiobutton(parent, text="Custom:", variable=auto, value=False,
                    command=lambda: set_enabled(True, [field])).grid(column=2, row=row, sticky="we")
        field = Entry(parent, state=DISABLED, textvariable=value, width=5)
        field.grid(column=3, row=row, padx=(2, 5), pady=1, sticky='w')
        return auto, value, field


# "Any Columns as X or Y": the choice of the lists of the axes that plots the curves of "XY Pair Curves", and what the
# button of an x axis shows when "Manual Edit" gave the curves of its y axis different x columns.
DEFAULT_CHOICE = "Default"
X_BY_HAND = "Manual Edit"


class CustomAxes:
    """The part of GRAPHIC AXES with Y1 to Y3 and, with the free x axis, X1 to X3."""

    def __init__(self, window):
        self.window = window
        self.make_custom_axes()

    def make_custom_axes(self):
        # Block of the axes, under the unit of the x axis: one column for each y axis, with its x above it (apply_free_x).
        self.custom_axes_block = Frame(self.window.content_frame)
        self.custom_axes_block.grid(column=1, row=self.window.row_interface, columnspan=20, sticky='w', pady=(8, 1))
        self.free_x = BooleanVar(value=False)
        self.free_x_shown = False  # what apply_free_x showed last
        # True while the axes of the table are the groups that the user made with "Any Columns as X or Y" (each x column with
        # its y columns); else they are the ones of the pairs. other_axes keeps the ones that are not in the table.
        self.with_groups = False
        self.other_axes = None
        # The two buttons are in PLOT OPTIONS (mode_buttons). Without the circle (indicatoron) they look like buttons: the
        # chosen one stays pressed, with its text in bold.
        free_x_row = self.window.options.mode_buttons
        self.free_x_buttons = {}
        for text, value in (("XY | XY Pair Curves", False), ("Any Columns as X or Y", True)):
            self.free_x_buttons[value] = Radiobutton(
                free_x_row, text=text, variable=self.free_x, value=value, indicatoron=False, width=20,
                selectcolor=free_x_row.cget('background'), command=self.apply_free_x)
            self.free_x_buttons[value].pack(side=LEFT, padx=(0, 6))
        self.show_free_x_button()
        axes_row = Frame(self.custom_axes_block)
        axes_row.pack(side=TOP, anchor='w')
        self.x_axes_boxes = []
        self.y_axes_columns = []
        for y_name in ("Y1", "Y2", "Y3"):
            axes_column = Frame(axes_row)
            axes_column.pack(side=LEFT, anchor='n', padx=(5, 15))
            self.x_axes_boxes.append(self.make_x_axis_box(axes_column, int(y_name[1:])))
            self.y_axes_columns.append(self.make_y_axis_column(axes_column, y_name))
        self.window.row_interface +=1

        # Distance of the third y axis from the second one (both on the right): under the y limits, or the column of Y3.
        axes_distance_row = Frame(self.window.content_frame)
        axes_distance_row.grid(column=1, row=self.window.row_interface, columnspan=20, sticky='w', padx=(690, 0), pady=(8, 1))
        Label(axes_distance_row, text="Y2-Y3 Distance:").pack(side=LEFT, padx=(5, 2))
        self.second_y_axes_dist = DoubleVar(value=DEFAULT_Y_AXES_DISTANCE)
        self.second_y_axes_dist_field = Entry(axes_distance_row, textvariable=self.second_y_axes_dist, width=5)
        self.second_y_axes_dist_field.pack(side=LEFT, padx=(2, 5))
        self.window.balloon_on_focus_out({self.second_y_axes_dist_field: (self.second_y_axes_dist,
                                                                          DEFAULT_Y_AXES_DISTANCE)},
                                         lambda: y_axes_distance_problem(self.second_y_axes_dist_field.get()))
        self.window.row_interface +=1
        self.axes_last_row = self.window.row_interface - 1

        self.window.row_interface +=1

    def make_y_axis_column(self, parent, axis):
        """Make the column of one y axis ("Y1", "Y2" or "Y3") and return its variables: its number, the
        button and menu of the list of its curves, the unit options, the type and the limits."""
        column = Frame(parent)
        column.pack(side=TOP, anchor='w')
        # List of the curves of the Source folder, filled when the folder is chosen.
        list_row = Frame(column)
        list_row.grid(column=0, row=1, columnspan=4, sticky='w', pady=1)
        Label(list_row, text=axis).pack(side=LEFT)
        button = Menubutton(list_row, text=choice_button_text([]), relief=RAISED, width=CHOICE_BUTTON_WIDTH)
        menu = Menu(button, tearoff=0)
        button.config(menu=menu)
        button.pack(side=LEFT)
        # The unit of the axis: the one found in the files, or the one typed with "Correct All Yn Units To"
        # (its field is on only while the button is marked).
        correct_all_unit = BooleanVar(value=False)
        unit_text = StringVar(value='')
        # The button and the field in one frame, so the field stays right after the button, as in the x axis.
        unit_row = Frame(column)
        unit_row.grid(column=0, row=2, columnspan=4, sticky='w')
        Checkbutton(unit_row, text=f"Correct All {axis} Units To", variable=correct_all_unit,
                    command=lambda: set_enabled(correct_all_unit.get(), [unit_field])
                    ).pack(side=LEFT)
        unit_field = Entry(unit_row, textvariable=unit_text, width=8, state=DISABLED)
        unit_field.pack(side=LEFT, padx=(2, 0))
        correct_all_unit.trace_add('write', self.write_typed_units)
        unit_text.trace_add('write', self.write_typed_units)
        # Type of the axis: lines (numbers) or bars with names (text values).
        axis_type = StringVar(value='num')
        type_row = Frame(column)
        type_row.grid(column=0, row=4, columnspan=4, sticky='w')
        Label(type_row, text="Type:").pack(side=LEFT)
        Radiobutton(type_row, text="Numeric", variable=axis_type, value='num',
                    command=lambda: self.click_axis_type(int(axis[1:]))).pack(side=LEFT)
        Radiobutton(type_row, text="Text Values", variable=axis_type, value='cat',
                    command=lambda: self.click_axis_type(int(axis[1:]))).pack(side=LEFT)
        # Limits of the axis: automatic, or typed by the user (the field is on only with "Custom:").
        min_auto, min_value, min_field = self.window.limits.make_limit(column, 5, f"{axis} min", 0)
        max_auto, max_value, max_field = self.window.limits.make_limit(column, 6, f"{axis} max", 100)
        self.window.balloon_for_limits(axis, (min_field, min_value, 0, min_auto), (max_field, max_value, 100, max_auto))
        return {'frame': column, 'number': int(axis[1:]), 'button': button, 'menu': menu, 'marks': {}, 'columns': {},
                'correct_all_unit': correct_all_unit, 'unit': unit_text, 'type': axis_type,
                'limits': {'min': (min_auto, min_value, min_field), 'max': (max_auto, max_value, max_field)}}

    def make_x_axis_box(self, parent, number):
        """Make the list of the x column of the y axis of the same number, not shown yet, and return its variables."""
        box = Frame(parent)
        Label(box, text=f"X{number}").pack(side=LEFT)
        button = Menubutton(box, text=DEFAULT_CHOICE, relief=RAISED, width=CHOICE_BUTTON_WIDTH)
        menu = Menu(button, tearoff=0)
        button.config(menu=menu)
        button.pack(side=LEFT, pady=1)
        return {'frame': box, 'number': number, 'chosen': StringVar(value=DEFAULT_CHOICE), 'button': button, 'menu': menu,
                'columns': {}}

    def fill_x_list(self, x_axis, items):
        """Put "—" (none), DEFAULT_CHOICE and the columns of the folder in the list of an x axis (items as in fill_curve_list)."""
        x_axis['menu'].delete(0, END)
        x_axis['columns'] = dict(items)
        for label in [NO_CHOICE, DEFAULT_CHOICE, *x_axis['columns']] if items else []:
            x_axis['menu'].add_radiobutton(label=label, variable=x_axis['chosen'], value=label,
                                           command=lambda: self.choose_x(x_axis))

    def in_axis(self, number):
        """Which rows of the table are on and in the y axis."""
        table = self.window.folder['table']
        return table[f"user_y{number}"].astype(bool) & table["user_enabled"].astype(bool)

    def write_x(self, x_axis, rows):
        """Give the rows the x column chosen in the list of an x axis, or the one of their file."""
        table, chosen = self.window.folder['table'], x_axis['chosen'].get()
        if chosen in x_axis['columns']:
            set_x_column(table, named_rows(table, x_axis['columns'][chosen], COLUMN), rows)
        else:
            use_own_x(table, rows)
        turn_on_x(table)

    def choose_x(self, x_axis):
        # Called by an item of the list of an x axis: all the columns of its y axis have that x column ("—": none).
        chosen = x_axis['chosen'].get()
        if chosen == DEFAULT_CHOICE:
            self.choose_default()
            return
        if chosen in x_axis['columns']:
            self.use_groups(True)
            self.write_x(x_axis, self.in_axis(x_axis['number']))
        elif self.with_groups:
            self.window.folder['table'].loc[self.in_axis(x_axis['number']), "user_x_column"] = ""
        self.show_groups()

    def show_x_axis(self, x_axis):
        """The list of an x axis shows the x column of the columns of its y axis; with none, what was chosen stays."""
        table, rows = self.window.folder['table'], self.in_axis(x_axis['number'])

        def is_x(label):
            return label in x_axis['columns'] and has_x_column(
                table, named_rows(table, x_axis['columns'][label], COLUMN), rows)

        chosen = x_axis['chosen'].get()
        if not self.with_groups or not rows.any():
            chosen = chosen if chosen in x_axis['columns'] else NO_CHOICE if self.with_groups else DEFAULT_CHOICE
        elif (table.loc[rows, "user_x_column"] == "").all():
            chosen = NO_CHOICE
        elif not is_x(chosen):
            chosen = next(filter(is_x, x_axis['columns']), X_BY_HAND)
        x_axis['chosen'].set(chosen)
        x_axis['button'].config(text=choice_button_text([]) if chosen == NO_CHOICE else f"{chosen[:CHOICE_NAME_MAX]}   ▼")

    def list_kind(self):
        """What the lists of the y axes show: 'columns' with "Any Columns as X or Y", else 'curves'."""
        return 'columns' if self.free_x.get() else 'curves'

    def table_with_axes(self):
        """The table of the folder with the y axes that the plot gives to the curves on that are in none, written only in
        a copy (see fill_default_axes). The free x axis has only the ones chosen."""
        table = self.window.folder['table']
        if not self.with_groups:
            table = table.copy()
            fill_default_axes(table)
        return table

    def axis_labels(self, y_axis, table):
        """The curves (labels of the list) of a y axis: the ones on and in it in at least one file of the table (see
        table_with_axes), in the order of the list."""
        marked = table[f"user_y{y_axis['number']}"].astype(bool) & table["user_enabled"].astype(bool)
        return [label for label, curve in y_axis['columns'].items()
                if marked[named_rows(table, curve, TABLE_SUFFIXES[self.list_kind()])].any()]

    def show_axes(self):
        """The lists and the buttons of the y axes show the curves in them in the table (see axis_labels), and their units
        and types follow their axes."""
        table = self.table_with_axes()
        default = self.free_x.get() and not self.with_groups
        for y_axis in self.y_axes_columns:
            labels = [] if default else self.axis_labels(y_axis, table)
            for label, mark in y_axis['marks'].items():
                mark.set(label in labels)
            y_axis['button'].config(text=f"{DEFAULT_CHOICE}   ▼" if default else choice_button_text(labels))
        if self.free_x.get():
            for x_axis in self.x_axes_boxes:
                self.show_x_axis(x_axis)
        self.write_typed_units()

    def write_axes(self, always=False):
        """Write in the table the y axes that the lists show, for what looks for them there: the unit and the type of an
        axis. Else they are only shown, so the plot goes on choosing them by itself, until the user changes one
        (always)."""
        needed = any(y_axis['type'].get() == 'cat' or (y_axis['correct_all_unit'].get() and y_axis['unit'].get().strip())
                     for y_axis in self.y_axes_columns)
        if (always or needed) and not self.with_groups:
            fill_default_axes(self.window.folder['table'])

    def mark_curve(self, y_axis, label):
        # Called by a box of the list of a y axis: puts its curve in the axis in all its files, or takes it out.
        if self.free_x.get():
            self.mark_group_column(y_axis, label)
            return
        self.write_axes(always=True)
        table = self.window.folder['table']
        rows = named_rows(table, y_axis['columns'][label], TABLE_SUFFIXES[self.list_kind()])
        in_axis = y_axis['marks'][label].get()
        mark_axis(table, rows, y_axis['number'], in_axis)
        if in_axis:
            # The option of a curve that is on again is marked again.
            for kind, option in (("Conc", self.window.options.plot_grad), ("Cond", self.window.options.plot_cond),
                                 ("Fraction", self.window.options.plot_frac)):
                if (rows & standard_rows(table, kind)).any():
                    option.set(True)
        self.show_changed_axes()

    def mark_group_column(self, y_axis, label):
        """mark_curve of the free x axis: the column is only in this y axis, with the x column of the x axis of the same
        number, or the one of its file if none was chosen."""
        in_axis = y_axis['marks'][label].get()
        self.use_groups(True)
        table = self.window.folder['table']
        rows = named_rows(table, y_axis['columns'][label], COLUMN)
        if in_axis:
            table.loc[rows, Y_AXES] = False
        mark_axis(table, rows, y_axis['number'], in_axis, True)
        if in_axis:
            self.write_x(self.x_axes_boxes[y_axis['number'] - 1], rows)
        self.show_groups()

    def has_groups(self, table):
        """True if the user chose anything in the lists of the free x axis: a column for an x axis, or for a y axis (a table
        has it on and in the axis)."""
        return any(x_axis['chosen'].get() not in (NO_CHOICE, DEFAULT_CHOICE) for x_axis in self.x_axes_boxes) or bool(
            (table["user_enabled"].astype(bool) & in_y_axis(table)).any())

    def use_groups(self, on):
        """Put in the table the axes of the groups of the user (on), empty at the start, or the ones of the pairs."""
        if on == self.with_groups:
            return
        table, columns = self.window.folder['table'], [*Y_AXES, "user_enabled", "user_x_column"]
        axes = table[columns].copy()
        if self.other_axes is None:
            table[columns[:-1]] = False
            table["user_x_column"] = ""
        else:
            table[columns] = self.other_axes
        self.other_axes, self.with_groups = axes, on

    def show_groups(self):
        """Show the lists of the free x axis after a change: with nothing chosen, the plot is again the one of the pairs."""
        if self.with_groups and not self.has_groups(self.window.folder['table']):
            self.use_groups(False)
        self.show_axes()

    def forget_groups(self):
        # Called with a new folder, and by DEFAULT_CHOICE.
        self.with_groups, self.other_axes = False, None
        for x_axis in self.x_axes_boxes:
            x_axis['chosen'].set(DEFAULT_CHOICE)

    def choose_default(self):
        # Called by DEFAULT_CHOICE in any list: the groups go away, and the plot is again the one of the pairs.
        self.use_groups(False)
        self.forget_groups()
        self.show_axes()

    def clear_curves(self, y_axis):
        # Called by "—" in the list of a y axis: takes every curve out of it, and its typed unit goes away from them.
        table = self.window.folder['table']
        if self.free_x.get():
            if self.with_groups:
                mark_axis(table, self.in_axis(y_axis['number']), y_axis['number'], False, True)
            self.show_groups()
            return
        self.write_axes(always=True)
        mark_axis(table, table[f"user_y{y_axis['number']}"].astype(bool), y_axis['number'], False)
        self.show_changed_axes()

    def show_changed_axes(self):
        # The options are not there with the free x axis: they follow the curves when it is left (see apply_free_x).
        if not self.free_x.get():
            self.window.options.show_enabled()
        self.show_axes()

    def write_typed_units(self, *_, start_again=False):
        # "Correct All Yn Units To" writes in the table of the folder as soon as it is marked, its unit typed or a
        # curve of its axis marked, not at PLOT; "Use File Units" too, when it is marked or unmarked. Only what
        # fill_typed_units reads, so a field being typed in (e.g. a limit) does not matter. The free x axis does not
        # use the kinds: it always takes the units of the files, as with "Use File Units" marked. After "Manual
        # Edit" was opened the units stay (see fill_typed_units), unless start_again ("Use File Units" clicked).
        self.write_axes()
        y_axes = [{"correct_all_checked": y_axis['correct_all_unit'].get(), "unit": y_axis['unit'].get()}
                  for y_axis in self.y_axes_columns]
        take_file_units = self.window.options.use_file_units.get() or self.with_groups
        fill_typed_units(self.window.folder['table'], y_axes, take_file_units,
                         start_again or not self.window.edit_state['edit_window_opened'])
        # The names of the columns (free x axis) follow their units, until "Manual Edit" is opened.
        if not self.window.edit_state['edit_window_opened']:
            fill_column_full_names(self.window.folder['table'])
        self.write_axis_types()
        self.window.format.write_bar_sizes()
        self.window.axis_labels.show()

    def click_axis_type(self, number):
        # Called by the Type of a y axis: it sets all the curves of the axis, the ones of "Manual Format" too.
        self.write_axes(always=True)
        forget_drawings_of_axis(self.window.folder['table'], number)
        self.write_axis_types()

    def write_axis_types(self):
        # The Type of the y axes writes in the table of the folder as soon as it is clicked or a curve of an axis is marked.
        table = self.window.folder['table']
        old_table = table.copy()
        fill_axis_types(table, [{"type": y_axis['type'].get()} for y_axis in self.y_axes_columns])
        # A curve that became text gets the selected values of its block, and the list of the block has its values too.
        for selected in self.window.selected_blocks():
            selected.fill_new(old_table, table)

    def y_axes_values(self):
        """What the window shows of the y axes, as custom_axes_settings wants it."""
        table = self.table_with_axes()
        return [{"chosen": [y_axis['columns'][label] for label in self.axis_labels(y_axis, table)],
                 "has_x": bool((table.loc[self.in_axis(y_axis['number']), "user_x_column"] != "").any()),
                 "limits": {limit: (auto.get(), value.get()) for limit, (auto, value, _) in y_axis['limits'].items()}}
                for y_axis in self.y_axes_columns]

    def fill_curve_list(self, y_axis, items):
        """Put the curves (or the columns) of the folder in the list of a y axis, with none marked: show_axes marks the
        ones in the axis. items are (label, (full_name, unit) of the column): the list shows the
        label, and the full_name and the unit are kept. "—" (none) comes first and unmarks everything."""
        y_axis['menu'].delete(0, END)
        y_axis['marks'].clear()
        y_axis['columns'].clear()
        if items:
            y_axis['menu'].add_command(label=NO_CHOICE, command=lambda: self.clear_curves(y_axis))
            if self.free_x.get():
                y_axis['menu'].add_command(label=DEFAULT_CHOICE, command=self.choose_default)
        for label, column in items:
            y_axis['columns'][label] = column
            y_axis['marks'][label] = BooleanVar(value=False)
            y_axis['menu'].add_checkbutton(label=label, variable=y_axis['marks'][label],
                                           command=lambda label=label: self.mark_curve(y_axis, label))
        y_axis['button'].config(text=choice_button_text([]))

    def list_items(self, kind):
        """(text, (full name, unit)) of each curve of the table of the folder of the kind ('curves': only the curves,
        see curves_of; 'columns': every column; see scan_folder), for a list: the plot finds the curve in each file by
        its full name and unit (as the files have them, see column_key).

        The same full name and unit can have more than one row (e.g. several files): once in the list. Two curves with
        the same text (e.g. files with the x axis in ml and in min) show "<full name> (<unit>)", so they can be told
        apart."""
        suffix = TABLE_SUFFIXES[kind]
        table = self.window.folder['table']
        table = curves_of(table) if kind == 'curves' else table
        table = table.assign(key=column_key(table, suffix)).drop_duplicates(['key', 'unit'])
        items = [(curve_label(name, unit), (full_name, unit)) for name, full_name, unit
                 in zip(table[f'name{suffix}'], table['key'], table['unit'])]
        shown = [text for text, _ in items]
        return [(text if shown.count(text) == 1 else f"{curve[0]} ({curve[1]})", curve) for text, curve in items]

    def fill_axes_lists(self):
        """Fill the lists of the y axes with the curves of the Source folder or, with "Any Columns as X or Y", with its
        columns, and so the ones of the x axes (show_axes marks the ones in each axis)."""
        items = self.list_items(self.list_kind())
        for y_axis in self.y_axes_columns:
            self.fill_curve_list(y_axis, items)
        for x_axis in self.x_axes_boxes:
            self.fill_x_list(x_axis, items if self.free_x.get() else [])

    def show_free_x_button(self):
        for value, button in self.free_x_buttons.items():
            button.config(font=('Segoe UI', 9, 'bold') if value == self.free_x.get() else 'TkDefaultFont')

    def apply_free_x(self):
        """With "Any Columns as X or Y", show X1, X2 and X3, and the lists have the columns, for the user to make groups: an x
        column with its y columns. With nothing chosen (DEFAULT_CHOICE), the plot is the one of the pairs. Without it, show the
        options and the lists of the curves. Each mode keeps its axes (see use_groups). A click on the button that is already
        pressed changes nothing."""
        if self.free_x.get() == self.free_x_shown:
            return
        self.free_x_shown = self.free_x.get()
        self.show_free_x_button()
        self.use_groups(self.free_x.get() and self.other_axes is not None and self.has_groups(self.other_axes))
        self.window.options.show_rows(not self.free_x.get())
        for x_axis, y_axis in zip(self.x_axes_boxes, self.y_axes_columns):
            if self.free_x.get():
                x_axis['frame'].pack(side=TOP, anchor='w', before=y_axis['frame'])
            else:
                x_axis['frame'].pack_forget()
        self.fill_axes_lists()
        self.show_changed_axes()


class AxisLabels:
    """The rows of FORMAT before the legend: the labels of the axes, the same in all the files, and the window to edit them
    by file. The fields show the labels of the plot (see default_labels) until they are edited; an erased one goes back."""

    def __init__(self, window):
        self.window = window
        frame = Frame(self.window.content_frame)
        frame.grid(column=1, row=self.window.row_interface, columnspan=20, sticky='w', pady=(8, 1))
        # What each field shows, to tell what the user types from what the program writes.
        self.shown = [""] * len(AXIS_LABEL_COLUMNS)
        self.texts = []
        self.fields = []
        for axis, (title, row, column) in enumerate((("X Label", 0, 0), ("Y1 Label", 1, 0), ("Y2 Label", 1, 2),
                                                     ("Y3 Label", 1, 4))):
            Label(frame, text=title).grid(row=row, column=column, padx=(5, 2))
            self.texts.append(StringVar())
            self.fields.append(Entry(frame, textvariable=self.texts[axis], width=32, state=DISABLED))
            self.fields[axis].grid(row=row, column=column + 1, padx=(2, 15), pady=2)
            self.fields[axis].bind('<FocusIn>', lambda event, axis=axis: self.clear_hint(axis))
            self.fields[axis].bind('<FocusOut>', self.show)
            self.texts[axis].trace_add('write', lambda *_, axis=axis: self.type_label(axis))
        Button(frame, text="Axis Labels By File", command=self.open_by_file).grid(row=0, column=2, columnspan=2)
        self.window.row_interface += 1
        # The other options that change the labels call show when they write in the table.
        for variable in (self.window.options.lang, self.window.options.raw_col_names, self.window.x_unit.conversion_on,
                         self.window.x_unit.convert_to_text):
            variable.trace_add('write', self.show)
        self.window.x_unit.detected_x_units_box.bind('<<ComboboxSelected>>', self.show)

    def config(self):
        """The settings that the labels and the curves of each axis depend on."""
        options, x_unit, free_x = self.window.options, self.window.x_unit, self.window.custom_axes.with_groups
        return PlotConfig(lang=options.lang.get(), raw_col_names=options.raw_col_names.get(),
                          custom_y_axes=free_x, free_x=free_x,
                          **x_unit_settings(x_unit.detected_x_units_box.get(), x_unit.correct_all_x_units.get(),
                                            x_unit.correct_all_x_units_text.get(), x_unit.conversion_on.get(),
                                            x_unit.convert_to_text.get(), x_unit.conversion_factor_text.get())[0])

    def labels(self):
        """The labels of the axes of each file: file -> [X, Y1, Y2, Y3], "" for an axis with no curve."""
        table, cfg = self.window.folder['table'], self.config()
        if not cfg.free_x:
            # A column that is not a curve can only be in the axes of the free x axis.
            table = curves_of(table)
        return {file: [default and (edited or default) for default, edited in zip(
            default_labels(cfg, table, file), edited_labels(table, file))] for file in table["file"].unique()}

    def show(self, *_):
        for axis, labels in enumerate(zip(*self.labels().values()) if len(self.window.folder['table']) else [()] * 4):
            found = set(labels) - {""}
            self.shown[axis] = ONE_LABEL_FOR_ALL if len(found) > 1 else "".join(found)
            self.texts[axis].set(self.shown[axis])
            self.fields[axis].config(state=NORMAL if found else DISABLED)

    def clear_hint(self, axis):
        # Nothing is written: left empty, the field shows the hint again (show).
        if self.shown[axis] == ONE_LABEL_FOR_ALL:
            self.shown[axis] = ""
            self.texts[axis].set("")

    def type_label(self, axis):
        text = self.texts[axis].get()
        if text != self.shown[axis]:
            self.shown[axis] = text
            self.window.folder['table'][AXIS_LABEL_COLUMNS[axis]] = text.strip()

    def open_by_file(self):
        labels = self.labels()
        if not labels:
            messagebox.showwarning("Axis Labels By File", "Choose a Source folder with curves first")
            return

        def use_labels(new_labels):
            table, old_labels = self.window.folder['table'], self.labels()
            for file, texts in new_labels.items():
                for column, text, old_text in zip(AXIS_LABEL_COLUMNS, texts, old_labels[file]):
                    if text != old_text:
                        table.loc[table["file"] == file, column] = text.strip()
            self.show()

        by_file = AxisLabelsByFile(labels, use_labels)
        self.window.options.add_file_checks(by_file.checks, lambda: by_file.show(self.labels()))


class FormatBlock:
    """The block FORMAT: the title, the graphic, the sizes and the legend."""

    def __init__(self, window):
        self.window = window
        self.make_format()

    def write_bar_sizes(self):
        # "Bar Width" writes in the table of the folder, for the curves with no size of "Manual Format": when it is typed,
        # a folder is chosen or the mode changes.
        fill_bar_sizes(self.window.folder['table'], self.cat_bar_width_field.get())

    def type_bar_size(self, *_):
        # Called while "Bar Width" is typed: it sets all the curves, the ones of "Manual Format" too.
        self.window.folder['table']["user_bar_sized"] = False
        self.write_bar_sizes()

    def make_format(self):
        """The block FORMAT: the title, the graphic, the sizes and the legend."""
        # Small empty row, so the format rows stay close to the plot options.
        Label(self.window.content_frame, text = '', font=('TkDefaultFont', 3)).grid(column=0,
                                                                                    row=self.window.row_interface,
                                                                                    padx = 2, pady=0, sticky='e')
        self.window.row_interface +=1

        self.format_first_row = self.window.row_interface

        # Title format: font, size, bold, italic and distance to the plot.
        # Like TEXT VALUES: the button of the block and "TITLE:" share the cell of the first column.
        self.format_cell = Frame(self.window.content_frame)
        self.format_cell.grid(column=0, row=self.window.row_interface, padx=2, pady=1, sticky='we')
        self.format_cell.columnconfigure(1, weight=1)
        self.format_title = Button(self.format_cell, relief=FLAT, anchor='w')
        self.format_title.grid(column=0, row=0, sticky='w')
        self.format_name = Label(self.format_cell, text='TITLE:')
        self.format_name.grid(column=1, row=0, sticky='e', padx=(10, 0))
        # The title options are in one frame, so the row does not depend on the columns of the other rows.
        Label(self.window.content_frame, text="Title Font:").grid(column=1, row=self.window.row_interface, padx=(5, 2),
                                                                  pady=1, sticky='we')
        title_row = Frame(self.window.content_frame)
        title_row.grid(column=2, row=self.window.row_interface, pady=1, sticky='w', columnspan=20)
        # The fonts that the plot can use, for the boxes of the title and of the graphic.
        fonts = installed_fonts()
        # Box to choose the font of the title.
        self.title_font_box = ttk.Combobox(title_row, values=fonts, state='readonly', width=FONT_BOX_WIDTH)
        self.title_font_box.set(default_font(fonts))
        self.title_font_box.pack(side=LEFT, padx=(5, 10))

        # Title size field
        Label(title_row, text="Title Font Size:", width=14, anchor='e').pack(side=LEFT, padx=(5, 2))
        self.size_title = IntVar(value=DEFAULT_TITLE_FONT_SIZE)
        self.size_title_field = Entry(title_row, textvariable=self.size_title, width=5)
        self.size_title_field.pack(side=LEFT, padx=(2, 5))
        self.window.balloon_for_font_size(self.size_title_field, self.size_title, DEFAULT_TITLE_FONT_SIZE,
                                          "Title Font Size", True)

        # button to make the title bold
        self.title_bold = BooleanVar(value=True)
        Checkbutton(title_row, text="Title Bold", variable=self.title_bold).pack(side=LEFT)
        # button to make the title italic
        self.title_italic = BooleanVar(value=False)
        Checkbutton(title_row, text="Title Italic", variable=self.title_italic).pack(side=LEFT)

        # Distance between the title and the plot.
        Label(title_row, text="Distance Title-Graphic:").pack(side=LEFT, padx=(10, 2))
        self.title_distance = DoubleVar(value=DEFAULT_TITLE_DISTANCE)
        self.title_distance_field = Entry(title_row, textvariable=self.title_distance, width=5)
        self.title_distance_field.pack(side=LEFT, padx=(2, 5))
        self.window.balloon_on_focus_out({self.title_distance_field: (self.title_distance, DEFAULT_TITLE_DISTANCE)},
                                         lambda: title_distance_problem(self.title_distance_field.get()))
        self.window.row_interface +=1

        # Graphic format: font, size of the axis names and bold, in a frame like the title row.
        Label(self.window.content_frame, text = 'GRAPHIC:').grid(column=0, row=self.window.row_interface, padx=2,
                                                                 pady=1, sticky='e')
        Label(self.window.content_frame, text="Graphic Font:").grid(column=1, row=self.window.row_interface,
                                                                    padx=(5, 2), pady=1, sticky='we')

        graphic_row = Frame(self.window.content_frame)
        graphic_row.grid(column=2, row=self.window.row_interface, pady=1, sticky='w', columnspan=20)
        # Box to choose the font of the texts of the plot.
        self.graphic_font_box = ttk.Combobox(graphic_row, values=fonts, state='readonly', width=FONT_BOX_WIDTH)
        self.graphic_font_box.set(default_font(fonts))
        self.graphic_font_box.pack(side=LEFT, padx=(5, 10))

        # Size of the names of the axes (X and Y).
        Label(graphic_row, text="Label XY Size:", width=14, anchor='e').pack(side=LEFT, padx=(5, 2))
        self.graphic_font_size = IntVar(value=DEFAULT_GRAPHIC_FONT_SIZE)
        self.graphic_font_size_field = Entry(graphic_row, textvariable=self.graphic_font_size, width=5)
        self.graphic_font_size_field.pack(side=LEFT, padx=(2, 5))
        self.window.balloon_for_font_size(self.graphic_font_size_field, self.graphic_font_size,
                                          DEFAULT_GRAPHIC_FONT_SIZE, "Label XY Size", True)
        # Bold for the texts of the plot.
        self.graphic_bold = BooleanVar(value=True)
        graphic_bold_opt = Checkbutton(graphic_row, text="Graphic Bold", variable=self.graphic_bold)
        graphic_bold_opt.pack(side=LEFT)
        self.window.row_interface +=1

        # Row below "Graphic Font": size of the numbers of the axes, thickness of the lines and width of the bars.
        # The fields are in the same columns as the ones of the legend row.
        Label(self.window.content_frame, text="Ticks Size:").grid(column=1, row=self.window.row_interface, padx=(5, 2),
                                                                  pady=1, sticky='e', columnspan=2)
        self.tick_label_size = DoubleVar(value=DEFAULT_TICKS_SIZE)
        self.tick_label_size_field = Entry(self.window.content_frame, textvariable=self.tick_label_size, width=5)
        self.tick_label_size_field.grid(column=3, row=self.window.row_interface, padx=(2, 5), pady=1, sticky='w')
        self.window.balloon_for_font_size(self.tick_label_size_field, self.tick_label_size, DEFAULT_TICKS_SIZE,
                                          "Ticks Size", False)

        # Thickness of the lines of all the curves.
        self.set_line_sizes = BooleanVar(value=False)
        Checkbutton(self.window.content_frame, text="Set All Line Sizes To", variable=self.set_line_sizes,
                    command=self.write_line_sizes).grid(
            column=4, row=self.window.row_interface, padx=(5, 2), pady=1, sticky='e', columnspan=2)
        self.line_size = StringVar(value=str(DEFAULT_LINE_SIZE))
        self.line_size.trace_add('write', self.write_line_sizes)
        self.line_size_field = Entry(self.window.content_frame, textvariable=self.line_size, width=5, state=DISABLED)
        self.line_size_field.grid(column=6, row=self.window.row_interface, padx=(2, 5), pady=1, sticky='w')
        # The width of the bars is in a frame, so it does not depend on the columns of the other rows.
        bar_width_row = Frame(self.window.content_frame)
        bar_width_row.grid(column=7, row=self.window.row_interface, pady=1, sticky='w', columnspan=20)
        Label(bar_width_row, text="Bar Width (% X Interval):").pack(side=LEFT, padx=(20, 2))
        self.cat_bar_width_percent = DoubleVar(value=DEFAULT_BAR_WIDTH)
        self.cat_bar_width_percent.trace_add('write', self.type_bar_size)
        self.cat_bar_width_field = Entry(bar_width_row, textvariable=self.cat_bar_width_percent, width=5)
        self.cat_bar_width_field.pack(side=LEFT, padx=(2, 5))
        self.window.balloon_on_focus_out({self.line_size_field: (self.line_size, DEFAULT_LINE_SIZE)},
                                         lambda: line_size_problem(self.line_size_field.get()))
        self.window.row_interface +=1

        # Window to choose how each curve is drawn: its button is alone in the row, in the center.
        Button(self.window.content_frame, text="Manual Curve Format", command=self.window.open_manual_format).grid(
            column=0, row=self.window.row_interface, pady=5, columnspan=21)
        self.window.row_interface +=1

        self.window.axis_labels = AxisLabels(self.window)

        Label(self.window.content_frame, text = 'LEGEND:').grid(column=0, row=self.window.row_interface,padx = 2,
                                                                pady=5, sticky='e')
        Label(self.window.content_frame, text="Legend Font Size:").grid(column=1, row=self.window.row_interface,
                                                                        padx=(5, 2), pady=1, sticky='e', columnspan=2)
        self.legend_font_size = IntVar(value=DEFAULT_LEGEND_FONT_SIZE)
        self.legend_font_size_field = Entry(self.window.content_frame, textvariable=self.legend_font_size, width=5)
        self.legend_font_size_field.grid(column=3, row=self.window.row_interface, padx=(2, 5), pady=1, sticky='w')
        self.window.balloon_for_font_size(self.legend_font_size_field, self.legend_font_size, DEFAULT_LEGEND_FONT_SIZE,
                                          "Legend Font Size", True)

        Label(self.window.content_frame, text="Legend Columns:").grid(column=4, row=self.window.row_interface,
                                                                      padx=(5, 2), pady=1, sticky='e', columnspan=2)
        self.legcol = IntVar(value=DEFAULT_LEGEND_COLUMNS)
        self.legcol_field = Entry(self.window.content_frame, textvariable=self.legcol, width=5)
        self.legcol_field.grid(column=6, row=self.window.row_interface, padx=(2, 5), pady=1, sticky='w')
        self.window.balloon_on_focus_out({self.legcol_field: (self.legcol, DEFAULT_LEGEND_COLUMNS)},
                                         lambda: legend_columns_problem(self.legcol_field.get()))

        self.window.row_interface +=1

        self.window.row_interface +=1
        self.format_last_row = self.window.row_interface - 1

    def write_line_sizes(self, *_):
        # "Set All Line Sizes To" writes in the table of the folder as soon as it is marked, its size typed or a folder
        # chosen. Unmarked, each curve keeps its size ("Manual Format" changes them one by one).
        self.line_size_field.config(state=NORMAL if self.set_line_sizes.get() else DISABLED)
        if self.set_line_sizes.get():
            fill_line_sizes(self.window.folder['table'], self.line_size.get())


class TextValues:
    """The block TEXT VALUES: the marks of the categorical values and their names."""

    def __init__(self, window):
        self.window = window
        self.make_text_values()

    def make_text_values(self):
        """The block TEXT VALUES: the marks and their names."""
        self.bars_first_row = self.window.row_interface

        # Empty row that separates the blocks.
        Label(self.window.content_frame, text = '').grid(column=0, row=self.window.row_interface,padx = 2, pady=10,
                                                         sticky='e')

        # Height and opacity of the bars of the categorical values (their width is in FORMAT), in one frame,
        # so their texts are not cut by the columns of the other rows.
        # Centered in the row, like the fields beside it (the empty row above makes the row taller).
        # The button of the block and "MARKS:" share the cell of the first column: the button on the left and
        # "MARKS:" at the right edge, where "GRAPHIC:", "LEGEND:" and "LABELS:" also end.
        self.bars_cell = Frame(self.window.content_frame)
        self.bars_cell.grid(column=0, row=self.window.row_interface, padx=2, pady=(10, 2), sticky='we')
        self.bars_cell.columnconfigure(1, weight=1)
        self.bars_title = Button(self.bars_cell, relief=FLAT, anchor='w')
        self.bars_title.grid(column=0, row=0, sticky='w')
        self.bars_name = Label(self.bars_cell, text='MARKS:')
        self.bars_name.grid(column=1, row=0, sticky='e', padx=(10, 0))
        frac_bars = Frame(self.window.content_frame)
        frac_bars.grid(column=1, row=self.window.row_interface, pady=1, sticky='w', columnspan=20)
        # First row: the bars of all the categorical values (all the fractions).
        # The space at the left of the two texts puts their fields right above the ones of LABELS.
        Label(frac_bars, text="Height (Y %):").grid(column=0, row=0, padx=(77, 2), pady=1, sticky='e')
        self.cat_bar_height_percent = DoubleVar(value=DEFAULT_BAR_HEIGHT)
        cat_bar_height_field = Entry(frac_bars, textvariable=self.cat_bar_height_percent, width=5)
        cat_bar_height_field.grid(column=1, row=0, padx=(2, 5), pady=1, sticky='w')

        Label(frac_bars, text="Opacity (%):").grid(column=2, row=0, padx=(92, 2), pady=1, sticky='e')
        self.cat_bar_opacity_percent = DoubleVar(value=DEFAULT_BAR_OPACITY)
        cat_bar_opacity_field = Entry(frac_bars, textvariable=self.cat_bar_opacity_percent, width=5)
        cat_bar_opacity_field.grid(column=3, row=0, padx=(2, 5), pady=1, sticky='w')

        self.window.row_interface +=1
        # Size and position of the names of the fractions, in one frame,
        # so their texts are not cut by the columns of the other rows.
        Label(self.window.content_frame, text = 'LABELS:').grid(column=0, row=self.window.row_interface, padx=2, pady=1,
                                                                sticky='ne')
        frac_labels = Frame(self.window.content_frame)
        # At the top of the row, like the title, so the title stays at the height of the first row of fields.
        frac_labels.grid(column=1, row=self.window.row_interface, pady=1, sticky='nw', columnspan=20)
        # Largest size of the names of the categorical values (the fractions).
        Label(frac_labels, text="Name Size:").grid(column=0, row=0, padx=(5, 2), pady=1, sticky='e')
        self.cat_label_size = DoubleVar(value=DEFAULT_NAME_LABEL_SIZE)
        self.cat_label_size_field = Entry(frac_labels, textvariable=self.cat_label_size, width=5)
        self.cat_label_size_field.grid(column=1, row=0, padx=(2, 5), pady=1, sticky='w')
        self.window.balloon_for_font_size(self.cat_label_size_field, self.cat_label_size, DEFAULT_NAME_LABEL_SIZE,
                                          "Name Label Size", False)

        Label(frac_labels, text="Name Size (% X Interval):").grid(column=2, row=0, padx=(25, 2), pady=1, sticky='e')
        self.cat_label_size_percent = DoubleVar(value=DEFAULT_LABEL_SIZE_PERCENT)
        cat_label_size_percent_field = Entry(frac_labels, textvariable=self.cat_label_size_percent, width=5)
        cat_label_size_percent_field.grid(column=3, row=0, padx=(2, 5), pady=1, sticky='w')

        Label(frac_labels, text="Name Distance (% Mark Height):").grid(column=4, row=0, padx=(25, 2), pady=1,
                                                                       sticky='e')
        self.cat_label_distance_percent = DoubleVar(value=DEFAULT_LABEL_DISTANCE)
        cat_label_distance_field = Entry(frac_labels, textvariable=self.cat_label_distance_percent, width=5)
        cat_label_distance_field.grid(column=5, row=0, padx=(2, 5), pady=1, sticky='w')

        Label(frac_labels, text="Name Height Oscillate (%):").grid(column=0, row=1, padx=(5, 2), pady=1, sticky='e')
        self.cat_label_height_offset_percent = DoubleVar(value=DEFAULT_LABEL_OSCILLATE)
        cat_label_oscillate_field = Entry(frac_labels, textvariable=self.cat_label_height_offset_percent, width=5)
        cat_label_oscillate_field.grid(column=1, row=1, padx=(2, 5), pady=1, sticky='w')

        Label(frac_labels, text="Name Horizontal Shift (% X Interval):").grid(column=2, row=1, padx=(25, 2), pady=1, sticky='e')
        self.cat_label_center_percent = DoubleVar(value=DEFAULT_LABEL_POSITION)
        cat_label_position_field = Entry(frac_labels, textvariable=self.cat_label_center_percent, width=5)
        cat_label_position_field.grid(column=3, row=1, padx=(2, 5), pady=1, sticky='w')

        # The percentages of the bars (of FORMAT, of TEXT VALUES and of the names of the fractions) are checked together,
        # in the order of BAR_PERCENT_FIELDS: the fields, each with its variable and default value.
        self.bar_percent_fields = [
            (self.window.format.cat_bar_width_field, self.window.format.cat_bar_width_percent, DEFAULT_BAR_WIDTH),
            (cat_bar_height_field, self.cat_bar_height_percent, DEFAULT_BAR_HEIGHT),
            (cat_bar_opacity_field, self.cat_bar_opacity_percent, DEFAULT_BAR_OPACITY),
            (cat_label_size_percent_field, self.cat_label_size_percent, DEFAULT_LABEL_SIZE_PERCENT),
            (cat_label_distance_field, self.cat_label_distance_percent, DEFAULT_LABEL_DISTANCE),
            (cat_label_oscillate_field, self.cat_label_height_offset_percent, DEFAULT_LABEL_OSCILLATE),
            (cat_label_position_field, self.cat_label_center_percent, DEFAULT_LABEL_POSITION)]

        self.window.balloon_on_focus_out({field: (variable, default) for field, variable,
                                          default in self.bar_percent_fields},
                                         self.bar_percent_problem)

        self.window.row_interface +=1
        # The options of FRACTIONS, for the curves of text that are not fractions, with a space before the button PLOT.
        Label(self.window.content_frame, text='PRESENTATION:').grid(column=0, row=self.window.row_interface, padx=2,
                                                                    pady=(8, 1), sticky='ne')
        selected_frame = Frame(self.window.content_frame)
        selected_frame.grid(column=1, row=self.window.row_interface, pady=(4, 16), sticky='nw', columnspan=20)
        self.selected = SelectedValues(self.window, selected_frame, False)

        self.window.row_interface +=1
        self.bars_last_row = self.window.row_interface - 1

    def bar_percent_problem(self):
        return bars_problem([field.get() for field, _, _ in self.bar_percent_fields])


class DataBlock:
    """The block DATA VISUALIZATION, under PLOT: the first rows of a file of the Source folder, only to see them. The title
    of each column has its letter and its header, as they are in the file."""
    ROWS = 40

    def __init__(self, window):
        self.window = window
        self.opened = False
        self.row = self.window.row_interface
        self.title = Button(self.window.content_frame, relief=FLAT, anchor='w')
        self.title.grid(column=0, row=self.row, columnspan=20, padx=2, pady=1, sticky='nw')
        # A fixed size: a file can have many columns, seen with the scroll bar.
        frame = Frame(self.window.content_frame, width=900, height=300)
        frame.grid(column=1, row=self.row + 1, columnspan=20, pady=(1, 10), sticky='w')
        frame.pack_propagate(False)
        self.file_box = ttk.Combobox(frame, state='readonly', width=FOLDER_FIELD_WIDTH)
        self.file_box.pack(side=TOP, anchor='w', pady=(0, 5))
        self.file_box.bind('<<ComboboxSelected>>', lambda event: self.show())
        self.cells = ttk.Treeview(frame, show='headings')
        for orient, side, fill, view, option in ((VERTICAL, RIGHT, Y, self.cells.yview, 'yscrollcommand'),
                                                 (HORIZONTAL, BOTTOM, X, self.cells.xview, 'xscrollcommand')):
            scroll_bar = Scrollbar(frame, orient=orient, command=view)
            scroll_bar.pack(side=side, fill=fill)
            self.cells.config(**{option: scroll_bar.set})
        self.cells.pack(side=LEFT, fill=BOTH, expand=True)

    def open(self, opened):
        self.opened = opened
        self.show()

    def show(self):
        table = self.window.folder['table']
        files = list(table["file"].unique())
        self.file_box.config(values=files)
        if self.file_box.get() not in files:
            self.file_box.set(files[0] if files else '')
        self.cells.delete(*self.cells.get_children())
        self.cells.config(columns=())
        if not (self.opened and files):
            return
        file = self.file_box.get()
        data = self.window.folder['data'][file].head(self.ROWS)
        rows = table[table["file"] == file]
        headers = dict(zip(rows["column_id"], rows["full_name"]))
        self.cells.config(columns=list(data.columns))
        for column in data.columns:
            self.cells.heading(column, text=f"{column}: {headers.get(column, '')}")
            self.cells.column(column, width=140, stretch=False)
        for values in data.astype(object).where(data.notna(), '').values.tolist():
            self.cells.insert('', END, values=values)


class MainWindow:
    """The main window: what its blocks share (e.g. the table of the folder), the windows that it opens and PLOT.
    Each block is a class, that finds the others by its window. row_interface is the row of content_frame where
    the next fields go."""

    def __init__(self):
        # What the Source folder has for the lists of the axes and for the plot: its table (scan_folder).
        # And the values of its files, read only once: name of the file -> DataFrame, and the files that could not be read,
        # (name, error).
        self.folder = {'table': empty_table(), 'data': {}, 'unreadable': []}
        # After the first OK in "Manual Edit", the names are the ones of that window (copy_full_names):
        # "Correct All X" no longer changes them (write_x_units), until a folder is read again.
        self.edit_state = {'edit_window_opened': False}
        self.make_scroll_area()
        self.folders = Folders(self)
        self.options = PlotOptions(self)
        self.limits = AxisLimits(self)
        self.x_unit = XUnit(self)
        self.custom_axes = CustomAxes(self)
        self.options.make_fraction_options()
        self.format = FormatBlock(self)
        self.text_values = TextValues(self)
        self.make_blocks()
        self.make_plot_button()
        self.data = DataBlock(self)
        self.blocks.append(self.make_collapsible(self.data.title, "DATA VISUALIZATION", self.data.row, self.data.row + 1,
                                                 on_change=self.data.open))
        self.set_size()

    def make_scroll_area(self):
        """The window, its scroll bars and the frame with all the fields (content_frame)."""
        self.main_window = Tk()
        self.main_window.title('Chromatography Plot Generator')

        # Outer frame that holds the canvas and the scroll bars.
        self.main_frame = Frame(self.main_window)
        self.main_frame.grid(row=0, column=0, sticky="nsew")

        # The canvas is what scrolls: the content frame (below) goes inside it.
        self.canvas = Canvas(self.main_frame)
        self.canvas.grid(row=0, column=0, sticky="nsew")

        scrollbar_y = Scrollbar(self.main_frame, orient="vertical", command=self.canvas.yview)
        scrollbar_y.grid(row=0, column=1, sticky="ns")
        self.canvas.configure(yscrollcommand=scrollbar_y.set)

        scrollbar_x = Scrollbar(self.main_frame, orient="horizontal", command=self.canvas.xview)
        scrollbar_x.grid(row=1, column=0, sticky="ew")
        self.canvas.configure(xscrollcommand=scrollbar_x.set)

        # Frame with all the fields and buttons; it is placed inside the canvas.
        self.content_frame = Frame(self.canvas)
        self.canvas.create_window((0, 0), window=self.content_frame, anchor="nw")
        # The canvas scrolls over the whole content, and follows it when it changes size (e.g. in the other plot mode).
        self.content_frame.bind("<Configure>", lambda event: self.canvas.config(scrollregion=self.canvas.bbox("all")))

        self.main_window.bind_all("<MouseWheel>", self.scroll_with_mouse_wheel)

        self.content_frame.columnconfigure((0,1,2,3,4,5,6,7,8,9,10,11,12,13,14,15,16,17,18,19,20), weight=1)
        for column, width in CONTENT_COLUMN_WIDTHS.items():
            self.content_frame.columnconfigure(column, minsize=width)

    def scroll_with_mouse_wheel(self, event):
        # Only in the main window (the report window has its own scroll). On Windows, event.delta is 120 for each
        # step of the wheel, positive when it turns up.
        # Over the open list of a font box, tkinter gives the widget as a text: that list is not the main window.
        if isinstance(event.widget, str):
            return
        if event.widget.winfo_toplevel() is self.main_window:
            self.canvas.yview_scroll(-(event.delta // 120), "units")

    def balloon_on_focus_out(self, defaults, problem_of):
        """When a field of defaults loses the focus, show problem_of() (None if all is fine) in the balloon and
        send that field back to its default value. defaults is {field: (variable, default value)}."""
        def show_problem(event):
            self.error_balloon.close()
            problem = problem_of()
            if not problem:
                return
            variable, default = defaults[event.widget]
            variable.set(default)
            self.error_balloon.show(event.widget, without_field_name(problem))

        for field in defaults:
            field.bind('<FocusOut>', show_problem)

    def balloon_for_limits(self, name, min_limit, max_limit):
        """balloon_on_focus_out for the minimum and maximum fields of an axis (name, e.g. "X"): each one has to be a
        number, and the minimum less than the maximum when both are typed. Each limit is (field, variable,
        default value, variable of Automatic/Custom)."""
        min_field, min_variable, min_default, min_auto = min_limit
        max_field, max_variable, max_default, max_auto = max_limit

        def problem():
            return (number_problem([(f"{name} min", min_field.get()), (f"{name} max", max_field.get())])
                    or limits_order_problem([(name, min_auto.get(), min_field.get(), max_auto.get(),
                                              max_field.get())]))

        self.balloon_on_focus_out({min_field: (min_variable, min_default), max_field: (max_variable, max_default)},
                                  problem)

    def balloon_for_font_size(self, field, variable, default, name, whole):
        """balloon_on_focus_out for the field of a font size; whole is True when it must be a whole number."""
        self.balloon_on_focus_out({field: (variable, default)},
                                  lambda: font_sizes_problem([(name, field.get(), whole)]))

    def update_wavelength_list(self):
        """Fill the wavelength list and the x unit fields from the files in the Source folder."""
        unreadable, file_count, _, table, data = scan_folder(self.folders.source_dir_var.get(),
                                                             self.folders.import_options)
        message = folder_message(unreadable, file_count)
        # A long list of files goes in a window with a scroll bar; the short messages go in a small pop-up.
        if unreadable:
            show_report(message, "Source folder report")
        elif file_count == 0:
            messagebox.showwarning("Source folder", message)
        else:
            messagebox.showinfo("Source folder", message)
        # The UV wavelengths of the curves fill the list; none found (e.g. empty folder): an empty list, and the
        # button shows "—". Only the default one is marked.
        wavelengths = table_wavelengths(curves_of(table))
        self.options.fill_wavelength_list(wavelengths, default_wavelengths(wavelengths))
        # The curves and the columns of the files fill the lists of the axes. The table comes
        # before the x unit fields: "Correct All X" writes in it (write_x_units).
        self.folder.update(table=table, data=data, unreadable=unreadable)
        # A new folder: the names follow "Correct All X" again.
        self.edit_state['edit_window_opened'] = False
        # The x units of the curves fill the Plot Only With X in box (or lock the fields if there is none).
        self.x_unit.apply_x_unit_state(table_x_units(table))
        self.custom_axes.fill_axes_lists()
        # Only the curves that the options choose are on, and the lists of the y axes show them (sync_enabled).
        self.options.sync_enabled()
        for selected in self.selected_blocks():
            selected.start_folder()
        self.format.write_line_sizes()
        self.data.show()

    def selected_blocks(self):
        """The SelectedValues of FRACTIONS and of TEXT VALUES."""
        return self.options.selected, self.text_values.selected

    def manual_suffix(self, title):
        """What the window "Manual Edit" or "Manual Format" (title) shows: the columns (COLUMN) with the groups of "Any
        Columns as X or Y", else the curves (CURVE); None, with a warning, with nothing to show."""
        suffix = COLUMN if self.custom_axes.with_groups else CURVE
        if shown_rows(self.folder['table'], suffix).empty:
            messagebox.showwarning(title, "Choose a Source folder with curves first")
            return None
        return suffix

    def open_edit_curves(self):
        suffix = self.manual_suffix("Manual Curve Edit")
        if suffix is None:
            return
        ManualEdit(self.folder['table'], suffix, self.use_edited_curves,
                   self.options.use_file_units.get(), self.folder['data'], self.options.chosen_rows,
                   self.x_unit.detected_x_units_box.get(), not self.edit_state['edit_window_opened'],
                   self.folder['unreadable'],
                   self.x_unit.convert_to_text.get().strip() if self.x_unit.conversion_on.get() else "")

    def use_edited_curves(self, table, x_unit):
        """OK in "Manual Edit": its table and its "Plot Only With X in" are the ones of the main window. A warning tells the
        curves that the x unit typed there leaves out of the plot (none with the free x axis, which does not use it)."""
        self.edit_state['edit_window_opened'] = True
        changed = table["user_x_unit"] != self.folder['table']["user_x_unit"]
        self.x_unit.detected_x_units_box.set(x_unit)
        self.use_edited_table(table)
        if self.custom_axes.with_groups:
            return
        rows = table[changed & table["user_enabled"].astype(bool)]
        cfg = self.axis_labels.config()
        left_out = [f"{row.file}: {row.user_full_name_curve} ({row.user_x_unit})" for row in rows.itertuples()
                    if row.Index not in plotted_rows(cfg, table, row.file)[0].index]
        if left_out:
            messagebox.showwarning("X unit", "\n".join(
                [f"Not plotted: the x unit is not the one of Plot Only With X in ({x_unit})"] + left_out))

    def use_edited_table(self, table):
        """OK in "Manual Edit" or "Manual Format": its table is the one of the folder, and the main window follows it."""
        for selected in self.selected_blocks():
            selected.fill_new(self.folder['table'], table)
        self.folder['table'] = table
        # A curve that became a fraction, or stopped being one, has the other bar size of the main window.
        self.format.write_bar_sizes()
        for selected in self.selected_blocks():
            selected.show()
        # The x units may have changed: the list of the Plot Only With X in box is made again.
        self.x_unit.refresh_x_units_box()
        if not self.custom_axes.with_groups:
            self.options.show_enabled()
        # The lists of the y axes show the curves marked in the window, now in the table, and the ones of the x axes
        # their x columns.
        self.custom_axes.show_groups()

    def open_manual_format(self):
        suffix = self.manual_suffix("Manual Curve Format")
        if suffix is not None:
            ManualFormat(self.folder['table'], suffix, self.use_edited_table)

    def make_blocks(self):
        """Make the blocks open and close with their titles."""
        self.plot_options_block = self.make_collapsible(self.options.plot_title, "PLOT OPTIONS",
                                                        self.options.plot_first_row, self.options.plot_last_row)
        self.axes_block = self.make_collapsible(self.limits.axes_title, "GRAPHIC AXES", self.limits.axes_first_row,
                                                self.custom_axes.axes_last_row)
        self.blocks = [self.plot_options_block, self.axes_block,
                       self.make_collapsible(self.options.fractions_title, "FRACTIONS",
                                             self.options.fractions_row, self.options.fractions_row),
                       self.make_collapsible(self.format.format_title, "FORMAT", self.format.format_first_row,
                                             self.format.format_last_row,
                                             keep=(self.format.format_cell,), also_hide=(self.format.format_name,)),
                       self.make_collapsible(self.text_values.bars_title, "TEXT VALUES",
                                             self.text_values.bars_first_row, self.text_values.bars_last_row,
                                             keep=(self.text_values.bars_cell,),
                                             also_hide=(self.text_values.bars_name,))]

    def make_collapsible(self, title_button, title, first_row, last_row, keep=(), also_hide=(), on_change=None):
        """Make title_button open and close a block: it shows or hides everything on the rows first_row to
        last_row of the window, but the button itself and the widgets in keep, and also the widgets in
        also_hide (that are inside one of the kept ones). on_change, if given, is called with True or False
        each time the block opens or closes. The block starts closed.
        Returns the function that opens it (show(True)) or closes it (show(False))."""
        widgets = [widget for widget in self.content_frame.grid_slaves()
                   if first_row <= int(widget.grid_info()['row']) <= last_row
                   and widget is not title_button and widget not in keep] + list(also_hide)

        def show(opened):
            for widget in widgets:
                if opened:
                    widget.grid()
                else:
                    widget.grid_remove()
            title_button.config(text=f"{'▼' if opened else '▶'} {title}", command=lambda: show(not opened))
            if on_change:
                on_change(opened)

        show(False)
        return show

    def get_parameters(self):
        if folders_missing(self.folders.source_chosen.get(), self.folders.destination_chosen.get()):
            messagebox.showwarning("No folder", "Choose the Source and Destination folders")
            return
        # Every axis with its limits: (name, (Automatic, value, field) of the min, the same of the max).
        axes_limits = [("X", (self.limits.x_min_aut, self.limits.x_min_user, self.limits.x_min_user_field),
                        (self.limits.x_max_aut, self.limits.x_max_user, self.limits.x_max_user_field))]
        axes_limits += [(f"Y{y_axis['number']}", y_axis['limits']['min'], y_axis['limits']['max'])
                        for y_axis in self.custom_axes.y_axes_columns]
        # Title of the warning and the problem (None if fine), in the order of the window: the first problem is told.
        for title, problem in (
                ("Figure size", figure_size_problem(self.folders.dpi_field.get(), self.options.fig_width_cm_field.get(),
                                                    self.options.fig_height_cm_field.get())),
                ("Bars", self.text_values.bar_percent_problem()),
                ("Axis limits", number_problem([(f"{name} {limit}", field.get()) for name, low, high in axes_limits
                                                for limit, (_, _, field) in (("min", low), ("max", high))])
                 or limits_order_problem([(name, low[0].get(), low[2].get(), high[0].get(), high[2].get())
                                          for name, low, high in axes_limits])),
                ("Y axes distance", y_axes_distance_problem(self.custom_axes.second_y_axes_dist_field.get())),
                ("Font sizes", font_sizes_problem([
                    ("Title Font Size", self.format.size_title_field.get(), True),
                    ("Label XY Size", self.format.graphic_font_size_field.get(), True),
                    ("Ticks Size", self.format.tick_label_size_field.get(), False),
                    ("Legend Font Size", self.format.legend_font_size_field.get(), True),
                    ("Name Label Size", self.text_values.cat_label_size_field.get(), False)])),
                ("Title distance", title_distance_problem(self.format.title_distance_field.get())),
                ("Line size",
                 line_size_problem(self.format.line_size.get()) if self.format.set_line_sizes.get() else None),
                ("Legend columns", legend_columns_problem(self.format.legcol_field.get())),
                # The typed lists are used only with "Show Selected".
                *((title, selected.problem() if selected.has_selected() else None)
                  for title, selected in zip(("Selected fractions", "Selected values"), self.selected_blocks()))):
            if problem:
                messagebox.showwarning(title, problem)
                return
        parameters = {}
        source_dir = self.folders.source_dir_var.get()

        destination_dir = self.folders.destination_dir_var.get()

        parameters['plot_pdf']=self.folders.plot_pdf.get()

        parameters['plot_png']=self.folders.plot_png.get()
        parameters['join_files'] = self.folders.join_files.get()
        parameters['separate_curves'] = self.folders.separate_curves.get()
        parameters['import_options'] = self.folders.import_options

        parameters['plot_resolution']=self.folders.plot_resolution.get()

        parameters['fig_width_cm']=float(self.options.fig_width_cm_field.get())
        parameters['fig_height_cm']=float(self.options.fig_height_cm_field.get())

        # The groups plot only the columns chosen for Y1, Y2 and Y3; the options of the curves are not used. With no group,
        # "Any Columns as X or Y" plots the pairs.
        free_x = self.custom_axes.with_groups
        custom_parameters, custom_problem = custom_axes_settings(free_x, self.custom_axes.y_axes_values())
        if custom_problem:
            messagebox.showwarning("Nothing to plot", custom_problem[0].upper() + custom_problem[1:])
            return
        parameters.update(custom_parameters)

        parameters['wavelengths'] = plotted_wavelengths(self.options.pick_wavelengths.get(),
                                                        self.options.chosen_wavelengths)
        parameters['all_wavelengths']=self.options.all_wavelengths.get()
        if not free_x and nothing_to_plot(self.folder['table']):
            messagebox.showwarning("Nothing to plot", "Choose a wavelength, Plot All Unique UV or another curve")
            return

        x_unit_parameters, x_unit_problem, x_unit_notes = x_unit_settings(
            self.x_unit.detected_x_units_box.get(), self.x_unit.correct_all_x_units.get(),
            self.x_unit.correct_all_x_units_text.get(),
            self.x_unit.conversion_on.get(), self.x_unit.convert_to_text.get(),
            self.x_unit.conversion_factor_text.get())
        if x_unit_problem:
            messagebox.showwarning("X unit", x_unit_problem[0].upper() + x_unit_problem[1:])
            return
        parameters.update(x_unit_parameters)
        if self.x_unit.correct_all_x_units.get():
            # Shows in the field the unit that is used (the default one, if the field was empty).
            self.x_unit.correct_all_x_units_text.set(x_unit_parameters['x_unit'])

        parameters['plot_grad']=self.options.plot_grad.get()
        parameters['plot_cond']=self.options.plot_cond.get()
        parameters['plot_frac']=self.options.plot_frac.get()
        parameters['raw_col_names']=self.options.raw_col_names.get()

        parameters['second_y_axis_distance']=self.custom_axes.second_y_axes_dist.get()

        parameters['lang']=self.options.lang.get()


        parameters.update(self.options.selected.parameters())
        parameters['text_options'] = self.text_values.selected.parameters()


        # Title settings.
        parameters['title_font']=self.format.title_font_box.get()

        parameters['title_size']=self.format.size_title.get()

        parameters['title_weight'] = 'bold' if self.format.title_bold.get() else 'normal'
        parameters['title_style'] = 'italic' if self.format.title_italic.get() else 'normal'
        parameters['title_distance']= self.format.title_distance.get()

        # Settings of the texts of the plot.
        parameters['font_size']=self.format.graphic_font_size.get()

        parameters['font']=self.format.graphic_font_box.get()

        parameters['font_weight'] = 'bold' if self.format.graphic_bold.get() else 'normal'

        # Legend settings.
        parameters['legend_columns']=self.format.legcol.get()
        parameters['legend_font_size']=self.format.legend_font_size.get()



        parameters['x_min_auto'] = self.limits.x_min_aut.get()
        parameters['xmin'] = self.limits.x_min_user.get()
        parameters['x_max_auto'] = self.limits.x_max_aut.get()
        parameters['xmax']= self.limits.x_max_user.get()


        # Sizes of the categorical names and of the numbers of the axes, and the bars.
        # The values typed in % are sent as 0 to 1.
        parameters['cat_label_size'] = self.text_values.cat_label_size.get()
        parameters['tick_label_size'] = self.format.tick_label_size.get()

        parameters['cat_bar_width'] = self.format.cat_bar_width_percent.get()/100

        parameters['cat_bar_height'] = self.text_values.cat_bar_height_percent.get()/100


        parameters['cat_label_distance'] = self.text_values.cat_label_distance_percent.get()/100

        parameters['cat_label_size_ratio'] = self.text_values.cat_label_size_percent.get()/100

        parameters['cat_label_height_offset'] = self.text_values.cat_label_height_offset_percent.get()/100

        parameters['cat_label_center'] = self.text_values.cat_label_center_percent.get()/100

        parameters['cat_bar_opacity'] = self.text_values.cat_bar_opacity_percent.get()/100


        # The plot needs the rows of the mode: every column with the free x axis, only the curves with the others. The
        # PLOT changes nothing in the table: the units and the names were written when the boxes were changed
        # (write_x_units, write_typed_units).
        table = self.folder['table'] if free_x else curves_of(self.folder['table'])
        failures, warnings = check_and_process_files_to_plot(PlotConfig(**parameters),source_dir, destination_dir,
                                                             table, self.folder['data'])
        # The notes about the x unit come first in the warnings of the report.
        warnings = [("X unit", note) for note in x_unit_notes] + warnings
        text = report_text(failures, warnings)
        if text:
            show_report(text)

    def make_plot_button(self):
        """The button PLOT."""
        # PLOT button: reads the window and plots every file of the Source folder.
        plot_button = Button(self.content_frame, text="PLOT", command=self.get_parameters)

        plot_button.grid(column=1, row=self.row_interface, columnspan=20)
        self.row_interface +=1

    def set_size(self):
        """The size of the window and the width of its columns."""
        self.main_window.geometry("1080x600")
        for show in self.blocks:
            show(True)
        self.content_frame.update_idletasks()
        # Every column keeps the width it has with all the blocks open, so opening or closing a block does not
        # move the rest of the window sideways.
        for column in range(self.content_frame.grid_size()[0]):
            self.content_frame.columnconfigure(column, minsize=self.content_frame.grid_bbox(column, 0)[2])
        for show in self.blocks:
            show(False)
        self.plot_options_block(True)  # PLOT OPTIONS is the only block that starts open

        # The content grows with the window.
        self.main_window.grid_rowconfigure(0, weight=1)
        self.main_window.grid_columnconfigure(0, weight=200)
        self.main_frame.grid_rowconfigure(0, weight=1)
        self.main_frame.grid_columnconfigure(0, weight=1)


def create_interface():
    """Open the main window and wait for the user."""
    MainWindow().main_window.mainloop()


def main():
    create_interface()


if __name__ == "__main__":
    main()
