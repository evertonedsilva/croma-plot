"""Window to choose the folders and plot settings, then plot every file."""
from tkinter import *
from tkinter import filedialog
from tkinter import messagebox
from tkinter import scrolledtext
from tkinter import ttk

from plotting import read_files
from reader import find_folder_wavelengths
from config import PlotConfig

# Option of the second wavelength box meaning "no second wavelength".
NO_WAVELENGTH = '—'
# Default of the first box: the first of these found in the files, else the lowest wavelength.
PREFERRED_WAVELENGTHS = ('280', '220', '254')


def first_default_wavelength(wavelengths):
    """Default of the first wavelength box, e.g. '280'; NO_WAVELENGTH if there is no wavelength."""
    for wavelength in PREFERRED_WAVELENGTHS:
        if wavelength in wavelengths:
            return wavelength
    return min(wavelengths, key=int) if wavelengths else NO_WAVELENGTH


def selected_wavelengths(first, second):
    """Wavelengths chosen in the two boxes, without the empty option and repeats."""
    chosen = [wavelength for wavelength in (first, second) if wavelength and wavelength != NO_WAVELENGTH]
    return tuple(dict.fromkeys(chosen))


def wavelength_missing(wavelengths, all_wavelengths):
    """True when no wavelength is chosen and "All" is off: nothing to plot."""
    return not wavelengths and not all_wavelengths


def folders_missing(source_chosen, destination_chosen):
    """True unless both the Source and the Destination folder were chosen with their buttons."""
    return not (source_chosen and destination_chosen)


def section_text(title, items):
    """The title and one line per (file name, message) in items."""
    return "\n".join([title] + [f"  {name}: {message}" for name, message in items])


def report_text(failures, warnings):
    """Text of the window shown after plotting: files not plotted, then warnings, one line each.

    failures and warnings are lists of (file name, message). Empty parts are left out.
    """
    parts = [section_text(title, items)
             for title, items in (("Not plotted", failures), ("Warnings", warnings)) if items]
    return "\n\n".join(parts)


def folder_message(unreadable, file_count):
    """Text of the window shown when the Source folder is chosen.

    The files that could not be read; or, if there are none, that the folder has no .txt/.asc
    files; or how many files were read (the number helps to notice a wrong folder).
    """
    if unreadable:
        return section_text("Not read", unreadable)
    if file_count == 0:
        return "Empty folder: no .txt or .asc files found"
    if file_count == 1:
        return "1 file was read successfully"
    return f"{file_count} files were read successfully"


def show_report(text, title="Plot report"):
    """Window with a scroll bar showing the report; it stays open until closed."""
    window = Toplevel()
    window.title(title)
    box = scrolledtext.ScrolledText(window, width=70, height=20)
    box.insert(END, text)
    box.config(state=DISABLED)  # read-only
    box.pack(fill=BOTH, expand=True, padx=5, pady=5)
    Button(window, text="OK", command=window.destroy).pack(pady=5)


def select_directory(path_var):
    """Ask for a folder and put it in path_var. True if one was chosen, False if the dialog was canceled."""
    directory = filedialog.askdirectory()
    if directory:
        path_var.set(directory)
    return bool(directory)

def toggle_entries_n(option, entry_list):
    if option == "n":
        for entry in entry_list:
            entry.config(state=NORMAL)
    else:
        for entry in entry_list:
            entry.config(state=DISABLED)

def toggle_entries_y(option, entry_list):
    if option == "y":
        for entry in entry_list:
            entry.config(state=NORMAL)
    else:
        for entry in entry_list:
            entry.config(state=DISABLED)

def create_interface():
    main_window = Tk()
    main_window.title('Akta Plot Generator')
    main_window.geometry("1650x700")

    # Main frame
    main_frame = Frame(main_window)
    main_frame.grid(row=0, column=0, sticky="nsew")

    # Setting up the canvas and the scrollbars
    canvas = Canvas(main_frame)
    canvas.grid(row=0, column=0, sticky="nsew")

    scrollbar_y = Scrollbar(main_frame, orient="vertical", command=canvas.yview)
    scrollbar_y.grid(row=0, column=1, sticky="ns")
    canvas.configure(yscrollcommand=scrollbar_y.set)

    scrollbar_x = Scrollbar(main_frame, orient="horizontal", command=canvas.xview)
    scrollbar_x.grid(row=1, column=0, sticky="ew")
    canvas.configure(xscrollcommand=scrollbar_x.set)

    # Frame that holds the widgets
    content_frame = Frame(canvas)
    canvas.create_window((0, 0), window=content_frame, anchor="nw")

    content_frame.columnconfigure(0, weight=2)
    content_frame.columnconfigure((0,1,2,3,4,5,6,7,8,9,10,11,12,13,14,15,16,17,18,19,20), weight=1)

    #Label(win, text= "New Line Text", font= ('Helvetica 15 underline'),background="gray74").pack(pady=10, side= TOP, anchor="w")
    row_interface = 1
    # authorship

    Label(content_frame, text = "Only choose your directories and press PLOT if you don't know what to do.", 
          font= ('Helvetica 10 bold')).grid(column=0, row=row_interface,padx = 2, pady=5, stick='we',  columnspan=20)
    
    row_interface +=1

     #row with the source and destination folders of the data and plots
    Label(content_frame, text = 'DIRECTORY:').grid(column=0, row=row_interface,padx = 2, pady=1, stick='e')
    source_dir_var = StringVar(value='C:/')
    # True once a folder was chosen with the button: the "C:/" at the start is only a hint.
    source_chosen = BooleanVar(value=False)

    def choose_source_directory():
        # Only a chosen folder updates the boxes; canceling the dialog keeps everything as it was.
        if select_directory(source_dir_var):
            source_chosen.set(True)
            update_wavelength_boxes()

    # Button to choose the folder
    Button(content_frame, text="Source :", command=choose_source_directory).grid(column=1, row=row_interface,padx = 2, pady=5, stick='e')
    # Label to show the folder path
    # Read-only: the path changes only through the Source button, which also updates the wavelength boxes.
    Entry(content_frame, textvariable=source_dir_var, width=8, state='readonly').grid(column=2, row=row_interface,padx = 4, pady=5, stick='we', columnspan=7)

    row_interface += 1

    destination_dir_var = StringVar(value='C:/')
    destination_chosen = BooleanVar(value=False)

    def choose_destination_directory():
        if select_directory(destination_dir_var):
            destination_chosen.set(True)

    # Button to choose the folder
    Button(content_frame, text="Destination :", command=choose_destination_directory).grid(column=1, row=row_interface,padx = 2, pady=5, stick='e')

    # Label to show the folder path
    # Read-only, like Source: the path changes only through the Destination button.
    Entry(content_frame, textvariable=destination_dir_var, width=8, state='readonly').grid(column=2, row=row_interface,padx = 4, pady=5, stick='we', columnspan=7)

    Label(content_frame, text = 'Output format:').grid(column=10, row=row_interface,padx = 2, pady=1, stick='e')

    plot_pdf = IntVar(value=1)
    Checkbutton(content_frame, text="PDF", variable=plot_pdf).grid(column=11, row=row_interface, sticky="w")

    plot_png = IntVar(value=1)
    Checkbutton(content_frame, text="PNG", variable=plot_png ).grid(column=12, row=row_interface, sticky="w")
    
    Label(content_frame, text="DPI:").grid(column=13, row=row_interface, padx=(5, 2), pady=1, stick='e')
    plot_resolution = DoubleVar(value=300)
    dpi_field = Entry(content_frame, textvariable=plot_resolution, width=5)
    dpi_field.grid(column=14, row=row_interface, padx=(2, 5), pady=1, stick='w')

    row_interface +=1
   
    #row with the plot size options
    Label(content_frame, text = 'GRAPHIC GENERAL:').grid(column=0, row=row_interface,padx = 2, pady=1, stick='e')
    #plot width field------------------------------------------------------------------------------
    Label(content_frame, text="Weight (cm):").grid(column=2, row=row_interface, padx=(5, 2), pady=1, stick='e')
    weight_default = StringVar(value=18)
    fig_width_cm_field = Entry(content_frame, textvariable=weight_default, width=5)
    fig_width_cm_field.grid(column=3, row=row_interface, padx=(2, 5), pady=1, stick='w')
    #plot height field
    Label(content_frame, text="Height (cm):").grid(column=5, row=row_interface, padx=(5, 2), pady=1, stick='e')
    height_default = StringVar(value=10)
    fig_height_cm_field = Entry(content_frame, textvariable=height_default, width=5)
    fig_height_cm_field.grid(column=6, row=row_interface, padx=(2, 5), pady=1, stick='w')

    
    row_interface +=1
    #spacing row
    Label(content_frame, text = '').grid(column=0, row=row_interface,padx = 2, pady=2, stick='e')
    row_interface +=1
    
    #row with the plot size options---------------------------------------------------------------
    Label(content_frame, text = 'PLOT OPTIONS:').grid(column=0, row=row_interface,padx = 2, pady = 1, stick='ne')
    Label(content_frame, text=" Wavelength (nm):").grid(column=3, row=row_interface, padx=(5, 2), pady=1, stick='e')
    # "All" plots every wavelength of each file and greys out the two boxes.
    all_wavelengths = IntVar(value=0)
    Checkbutton(content_frame, text="All", variable=all_wavelengths, command=lambda: toggle_wavelength_boxes()).grid(column=4, row=row_interface, sticky="w")
    # Two boxes with the wavelengths of the Source folder, filled when the folder is chosen.
    first_wavelength_box = ttk.Combobox(content_frame, values=[NO_WAVELENGTH], state='readonly', width=6)
    first_wavelength_box.set(NO_WAVELENGTH)
    first_wavelength_box.grid(column=5, row=row_interface, padx=(2, 5), pady=1, stick='w')
    second_wavelength_box = ttk.Combobox(content_frame, values=[NO_WAVELENGTH], state='readonly', width=6)
    second_wavelength_box.set(NO_WAVELENGTH)
    second_wavelength_box.grid(column=6, row=row_interface, padx=(2, 5), pady=1, stick='w')

    def toggle_wavelength_boxes():
        state = 'disabled' if all_wavelengths.get() else 'readonly'
        first_wavelength_box.config(state=state)
        second_wavelength_box.config(state=state)

    def update_wavelength_boxes():
        """Fill the boxes with the wavelengths of the files in the Source folder."""
        wavelengths, unreadable, file_count = find_folder_wavelengths(source_dir_var.get())
        message = folder_message(unreadable, file_count)
        # The list of files may be long: the window with a scroll bar. The short messages: a small pop-up.
        if unreadable:
            show_report(message, "Source folder report")
        elif file_count == 0:
            messagebox.showwarning("Source folder", message)
        else:
            messagebox.showinfo("Source folder", message)
        # No wavelength found (e.g. empty folder): only the empty option "—".
        first_wavelength_box.config(values=wavelengths or [NO_WAVELENGTH])
        first_wavelength_box.set(first_default_wavelength(wavelengths))
        # With a single wavelength, the second box only has the empty option.
        second_wavelength_box.config(values=[NO_WAVELENGTH] + (wavelengths if len(wavelengths) > 1 else []))
        second_wavelength_box.set(NO_WAVELENGTH)

    row_interface +=1

    # #Create gradient option button
    plot_grad = IntVar(value=1)
    Checkbutton(content_frame, text="Plot Gradient", variable=plot_grad).grid(column=1, row=row_interface, sticky="e", columnspan=3)
     #Create conductivity option button
    plot_cond = IntVar(value=1)
    Checkbutton(content_frame, text="Plot Condutance", variable=plot_cond).grid(column=3, row=row_interface, sticky="e", columnspan=3)
     #Create fractions option button
    plot_frac = IntVar(value=1)
    Checkbutton(content_frame, text="Plot Fractions", variable=plot_frac).grid(column=5, row=row_interface, sticky="e", columnspan=3)
    #Create fraction names option button
    plot_frac_names = IntVar(value=1)
    Checkbutton(content_frame, text="Plot Fractions Names", variable=plot_frac_names).grid(column=7, row=row_interface, sticky="e", columnspan=3)


    row_interface +=1

    Label(content_frame, text="Second-Third Y Axes (Right) Distance:").grid(column=1, row=row_interface, padx=(5, 2), pady=1, stick='e', columnspan=3)
    second_y_axes_dist = DoubleVar(value=50)
    Entry(content_frame, textvariable=second_y_axes_dist, width=5).grid(column=4, row=row_interface, padx=(2, 5), pady=1, stick='w', columnspan=3)

    # fractions names ----------------------------------------------------
    Label(content_frame, text="Show Fraction Names:").grid(column=6, row=row_interface, padx=(5, 2), pady=1, stick='w')
    fraction_names_aut = StringVar(value='y') 
    # button to choose the title
    fraction_names_name_aut_button = Radiobutton(content_frame, text="All", variable=fraction_names_aut, value="y", command=lambda: toggle_entries_n("All", [fraction_names_field, only_selected_frac_bars_button, emphasize_selected_frac_bars_button]), state=NORMAL) 
    fraction_names_name_aut_button.grid(column=7, row=row_interface, sticky="w")
    fraction_names_name_user_button = Radiobutton(content_frame, text="Selected:", variable=fraction_names_aut, value="n", command=lambda: toggle_entries_n("n", [fraction_names_field, only_selected_frac_bars_button, emphasize_selected_frac_bars_button]), state=NORMAL)
    fraction_names_name_user_button.grid(column=8, row=row_interface, sticky="w")
    # user input field
    fraction_names_user = StringVar(value='2,3,4,5') #user input
    fraction_names_field = Entry(content_frame, state=DISABLED, textvariable=fraction_names_user, width=5)
    fraction_names_field.grid(column=9, row=row_interface, padx=(2, 5), pady=1, stick='we',columnspan=3)

    row_interface +=1

    #show only highlighted fractions
    only_selected_frac_bars = IntVar(value=1)
    only_selected_frac_bars_button = Checkbutton(content_frame, text="Show Only Bars Selected", variable=only_selected_frac_bars, state = DISABLED)
    only_selected_frac_bars_button.grid(column=4, row=row_interface, sticky="e", columnspan=3)
    

    #show highlighted bars for the selected fractions 
    emphasize_selected_frac_bars = IntVar(value=1)
    emphasize_selected_frac_bars_button = Checkbutton(content_frame, text="Emphatize Selected Frac(s)", variable=emphasize_selected_frac_bars, state = DISABLED)
    emphasize_selected_frac_bars_button.grid(column=6, row=row_interface, sticky="e", columnspan=3)
            
    Label(content_frame, text="Language:").grid(column=1, row=row_interface, padx=(5, 2), pady=1, stick='e', columnspan=2)
                        
    lang = StringVar(value='en') 
    # button to choose the left position
    Radiobutton(content_frame, text="English", variable=lang, value='en').grid(column=3, row=row_interface, sticky="w")
    # button to choose the center position
    Radiobutton(content_frame, text="Português", variable=lang, value='pt').grid(column=4, row=row_interface, sticky="w")
    row_interface +=1

    
    row_interface +=1
    #spacing row
    Label(content_frame, text = '').grid(column=0, row=row_interface,padx = 2, pady=5, stick='e')
    row_interface +=1

    #rows with layout and formatting options--------------------------------------------------------
    Label(content_frame, text = 'FORMAT:').grid(column=0, row=row_interface,padx = 2, pady=1, stick='e')
    # title font options--------------------------------------------------
    Label(content_frame, text="Title Font:").grid(column=1, row=row_interface, padx=(5, 2), pady=1, stick='we')
    title_font = StringVar(value='Arial') #default input
    title_font_user = StringVar(value='')#user input
    # button to choose Arial
    Radiobutton(content_frame, text="Arial", variable=title_font, value="Arial", command=lambda: toggle_entries_n("Arial", [title_font_user_field])).grid(column=2, row=row_interface, sticky="we")
    # button to choose Times
    Radiobutton(content_frame, text="Times New Roman", variable=title_font, value="Times New Roman", command=lambda: toggle_entries_n("Times New Roman", [title_font_user_field])).grid(column=3, row=row_interface, sticky="we", columnspan=2)
    # button to choose another font typed by the user
    Radiobutton(content_frame, text="Other", variable=title_font, value="y", command=lambda: toggle_entries_y("y", [title_font_user_field])).grid(column=5, row=row_interface, sticky="we")
    # user input field
    title_font_user_field = Entry(content_frame, state=DISABLED, textvariable=title_font_user)
    title_font_user_field.grid(column=6, row=row_interface, sticky="we", columnspan=2)
    
    # Title size field
    Label(content_frame, text="Title Font Size:").grid(column=9, row=row_interface, padx=(5, 2), pady=1, stick='e')
    size_title = IntVar(value=12)
    Entry(content_frame, textvariable=size_title, width=5).grid(column=10, row=row_interface, padx=(2, 5), pady=1, stick='w')
    
    # button to make the title bold
    title_bold = IntVar(value=1)
    Checkbutton(content_frame, text="Title Bold", variable=title_bold).grid(column=11, row=row_interface, sticky="we")
    # button to make the title italic
    title_italic = IntVar(value=0)
    Checkbutton(content_frame, text="Title Italic", variable=title_italic).grid(column=12, row=row_interface, sticky="we")
    
    # Title-plot distance field
    Label(content_frame, text="Distance Title-Graphic:").grid(column=14, row=row_interface, padx=(5, 2), pady=1, stick='e')
    title_distance = DoubleVar(value=10)
    Entry(content_frame, textvariable=title_distance, width=5).grid(column=15, row=row_interface, padx=(2, 5), pady=1, stick='w')
    row_interface +=1
#
    ## plot font row---------------------------------------------------
    Label(content_frame, text="Graphic Font:").grid(column=1, row=row_interface, padx=(5, 2), pady=1, stick='we')

    graphic_font = StringVar(value='Arial') #default inputs
    graphic_font_user = StringVar(value='') #user input
    # button to choose Arial
    Radiobutton(content_frame, text="Arial", variable=graphic_font, value="Arial", command=lambda: toggle_entries_y("Arial", [graphic_font_user_field])).grid(column=2, row=row_interface, sticky="we")
    # button to choose Times
    Radiobutton(content_frame, text="Times New Roman", variable=graphic_font, value="Times New Roman", command=lambda: toggle_entries_y("Times New Roman", [graphic_font_user_field])).grid(column=3, row=row_interface, sticky="we", columnspan=2)
    # button to choose another font typed by the user
    Radiobutton(content_frame, text="Other", variable=graphic_font, value="y", command=lambda: toggle_entries_y("y", [graphic_font_user_field])).grid(column=5, row=row_interface, sticky="we")
    # user input field
    graphic_font_user_field = Entry(content_frame, state=DISABLED, textvariable=graphic_font_user)
    graphic_font_user_field.grid(column=6, row=row_interface, sticky="we", columnspan=2)
    
    # Plot text font size field
    Label(content_frame, text="Label XY Size:").grid(column=9, row=row_interface, padx=(5, 2), pady=1, stick='e')
    graphic_font_size = IntVar(value=10)
    graphic_font_size_field = Entry(content_frame, textvariable=graphic_font_size, width=5)
    graphic_font_size_field.grid(column=10, row=row_interface, padx=(2, 5), pady=1, stick='w')
    # button to make the plot text bold
    graphic_bold = IntVar(value=1)
    graphic_bold_opt = Checkbutton(content_frame, text="Graphic Bold", variable=graphic_bold)
    graphic_bold_opt.grid(column=11, row=row_interface, sticky="we")
    row_interface +=1

    # Size of the numbers of the axes, in a row below "Graphic Font", with the field in the same
    # column as the other size fields ("Line Signals Size", "Legend Font Size")
    Label(content_frame, text="Ticks Size:").grid(column=1, row=row_interface, padx=(5, 2), pady=1, stick='e', columnspan=2)
    tick_label_size = DoubleVar(value=8)
    tick_label_size_field = Entry(content_frame, textvariable=tick_label_size, width=5)
    tick_label_size_field.grid(column=3, row=row_interface, padx=(2, 5), pady=1, stick='w')
    row_interface +=1

   
    row_interface +=1
#
    #row with plot settings
    Label(content_frame, text = 'GRAPHIC FORMAT:').grid(column=0, row=row_interface,padx = 2, pady=5, stick='e')
    Label(content_frame, text="Line Signals Size:").grid(column=1, row=row_interface, padx=(5, 2), pady=1, stick='e', columnspan=2)
    line_size = IntVar(value=1)
    line_size_field = Entry(content_frame, textvariable=line_size, width=5)
    line_size_field.grid(column=3, row=row_interface, padx=(2, 5), pady=1, stick='w')
    
    row_interface +=1

    
    row_interface +=1

    Label(content_frame, text = 'LEGEND:').grid(column=0, row=row_interface,padx = 2, pady=5, stick='e')
    Label(content_frame, text="Legend Font Size:").grid(column=1, row=row_interface, padx=(5, 2), pady=1, stick='e', columnspan=2)
    legend_font_size = IntVar(value=8)
    Entry(content_frame, textvariable=legend_font_size, width=5).grid(column=3, row=row_interface, padx=(2, 5), pady=1, stick='w')

    Label(content_frame, text="Legend Columns:").grid(column=4, row=row_interface, padx=(5, 2), pady=1, stick='e', columnspan=2)
    legcol = IntVar(value=4)
    Entry(content_frame, textvariable=legcol, width=5).grid(column=6, row=row_interface, padx=(2, 5), pady=1, stick='w')

    # Title-plot distance field
    #Label(content_frame, text="Distance Legend-Graphic:").grid(column=4, row=row_interface, padx=(5, 2), pady=1, stick='e', columnspan=2)
    #legend_distance = DoubleVar(value=10)
    #Entry(content_frame, textvariable=legend_distance, width=5).grid(column=9, row=row_interface, padx=(2, 5), pady=1, stick='w')


    row_interface +=1

     #row with plot settings
    Label(content_frame, text = 'GRAPHIC AXES:').grid(column=0, row=row_interface,padx = 2, pady=1, stick='e')
    # xmin ----------------------------------------------------
    Label(content_frame, text="X min:").grid(column=1, row=row_interface, padx=(5, 2), pady=1, stick='e')
    x_min_aut = StringVar(value='y') 
    # button to choose x_min
    Radiobutton(content_frame, text="Automatic", variable=x_min_aut, value="y", command=lambda: toggle_entries_n("Automatic", [x_min_user_field])).grid(column=2, row=row_interface, sticky="we")
    Radiobutton(content_frame, text="Custom:", variable=x_min_aut, value="n", command=lambda: toggle_entries_n("n", [x_min_user_field])).grid(column=3, row=row_interface, sticky="we")
    # user input field
    x_min_user = DoubleVar(value=3) #user input
    x_min_user_field = Entry(content_frame, state=DISABLED, textvariable=x_min_user, width=5)
    x_min_user_field.grid(column=4, row=row_interface, padx=(2, 5), pady=1, stick='w')

    # xmax ----------------------------------------------------
    Label(content_frame, text="X max:").grid(column=5, row=row_interface, padx=(5, 2), pady=1, stick='e')
    x_max_aut = StringVar(value='y') 
    # button to choose x_max
    Radiobutton(content_frame, text="Automatic", variable=x_max_aut, value="y", command=lambda: toggle_entries_n("Automatic", [x_max_user_field])).grid(column=6, row=row_interface, sticky="we")
    Radiobutton(content_frame, text="Custom:", variable=x_max_aut, value="n", command=lambda: toggle_entries_n("n", [x_max_user_field])).grid(column=7, row=row_interface, sticky="we")
    # user input field
    x_max_user = DoubleVar(value=160)
    x_max_user_field = Entry(content_frame, state=DISABLED, textvariable=x_max_user, width=5)
    x_max_user_field.grid(column=8, row=row_interface, padx=(2, 5), pady=1, stick='w')

    row_interface +=1

     # ymin ----------------------------------------------------
    Label(content_frame, text="Y min:").grid(column=1, row=row_interface, padx=(5, 2), pady=1, stick='e')
                
    y_min_aut = StringVar(value='y') 
    # button to choose y_min
    Radiobutton(content_frame, text="Automatic", variable=y_min_aut, value="y", command=lambda: toggle_entries_n("Automatic", [y_min_user_field])).grid(column=2, row=row_interface, sticky="we")
    Radiobutton(content_frame, text="Custom:", variable=y_min_aut, value="n", command=lambda: toggle_entries_n("n",[y_min_user_field])).grid(column=3, row=row_interface, sticky="we")
    # user input field
    y_min_user = DoubleVar(value=-0.2)
    y_min_user_field = Entry(content_frame, state=DISABLED, textvariable=y_min_user, width=5)
    y_min_user_field.grid(column=4, row=row_interface, padx=(2, 5), pady=1, stick='w')

    # ymax ----------------------------------------------------
    Label(content_frame, text="Y max:").grid(column=5, row=row_interface, padx=(5, 2), pady=1, stick='e')
    y_max_aut = StringVar(value='y')  #default inputs
    # button to choose y_max
    Radiobutton(content_frame, text="Automatic", variable=y_max_aut, value="y", command=lambda: toggle_entries_n("Automatic", [y_max_user_field])).grid(column=6, row=row_interface, sticky="we")
    Radiobutton(content_frame, text="Custom:", variable=y_max_aut, value="n", command=lambda: toggle_entries_n("n", [y_max_user_field])).grid(column=7, row=row_interface, sticky="we")
    # user input field
    y_max_user = DoubleVar(value=305)
    y_max_user_field = Entry(content_frame, state=DISABLED, textvariable=y_max_user, width=5)
    y_max_user_field.grid(column=8, row=row_interface, padx=(2, 5), pady=1, stick='w')


    row_interface +=1
    #spacing row
    Label(content_frame, text = '').grid(column=0, row=row_interface,padx = 2, pady=10, stick='e')

    #row with fraction bar options
    Label(content_frame, text = 'FRAC BARS:').grid(column=0, row=row_interface,padx = 2, pady=1, stick='e')
    # t
    Label(content_frame, text="General Frac Bar Size (Frac Volumn %):").grid(column=1, row=row_interface, padx=(5, 2), pady=1, stick='e', columnspan=2)
    percBar_width = DoubleVar(value=80)
    percBar_width_field = Entry(content_frame, textvariable=percBar_width, width=5)
    percBar_width_field.grid(column=3, row=row_interface, padx=(2, 5), pady=1, stick='w')

    Label(content_frame, text="General Frac Bar Height (Y %):").grid(column=4, row=row_interface, padx=(5, 2), pady=1, stick='e', columnspan=2)
    percBar_high = DoubleVar(value=20)
    percBar_high_field = Entry(content_frame, textvariable=percBar_high, width=5)
    percBar_high_field.grid(column=6, row=row_interface, padx=(2, 5), pady=1, stick='w')

    Label(content_frame, text="General Frac Bar opacity (%):").grid(column=7, row=row_interface, padx=(5, 2), pady=1, stick='e', columnspan=2)
    bar_all_inten = DoubleVar(value=50)
    bar_all_inten_field = Entry(content_frame, textvariable=bar_all_inten, width=5)
    bar_all_inten_field.grid(column=9, row=row_interface, padx=(2, 5), pady=1, stick='w')

    row_interface +=1

    Label(content_frame, text="Selected Frac Bar Size (Frac Volumn %):").grid(column=1, row=row_interface, padx=(5, 2), pady=1, stick='e', columnspan=2)
    percBar_width_selec_frac = DoubleVar(value=80)
    percBar_width_selec_frac_field = Entry(content_frame, textvariable=percBar_width_selec_frac, width=5)
    percBar_width_selec_frac_field.grid(column=3, row=row_interface, padx=(2, 5), pady=1, stick='w')

    Label(content_frame, text="Selected Frac Bar Height (Y %):").grid(column=4, row=row_interface, padx=(5, 2), pady=1, stick='e', columnspan=2)
    percBar_high_selec_frac = DoubleVar(value=20)
    percBar_high_selec_frac_field = Entry(content_frame, textvariable=percBar_high_selec_frac, width=5)
    percBar_high_selec_frac_field.grid(column=6, row=row_interface, padx=(2, 5), pady=1, stick='w')

    Label(content_frame, text="Selected Frac Bar opacity (%):").grid(column=7, row=row_interface, padx=(5, 2), pady=1, stick='e', columnspan=2)
    bar_selct_inten = DoubleVar(value=50)
    bar_selct_inten_field = Entry(content_frame, textvariable=bar_selct_inten, width=5)
    bar_selct_inten_field.grid(column=9, row=row_interface, padx=(2, 5), pady=1, stick='w')


    row_interface +=1
    #spacing row
    Label(content_frame, text = '').grid(column=0, row=row_interface,padx = 2, pady=20, stick='e')

     #row with fraction name options
    Label(content_frame, text = 'FRAC LABELS:').grid(column=0, row=row_interface,padx = 2, pady=1, stick='e')
    # font size
    Label(content_frame, text="Label Frac Size:").grid(column=1, row=row_interface, padx=(5, 2), pady=1, stick='e', columnspan=2)
    fraction_label_size = DoubleVar(value=8)
    fraction_label_size_field = Entry(content_frame, textvariable=fraction_label_size, width=5)
    fraction_label_size_field.grid(column=3, row=row_interface, padx=(2, 5), pady=1, stick='w')

    Label(content_frame, text="Label Frac Size Relative to Bar Weight (%):").grid(column=4, row=row_interface, padx=(5, 2), pady=1, stick='e', columnspan=2)
    label_frac_perc = DoubleVar(value=100)
    label_frac_perc_field = Entry(content_frame, textvariable=label_frac_perc, width=5)
    label_frac_perc_field.grid(column=6, row=row_interface, padx=(2, 5), pady=1, stick='w')

    Label(content_frame, text="Label Bar Distance (% Bar Height):").grid(column=7, row=row_interface, padx=(5, 2), pady=1, stick='e', columnspan=2)
    label_frac_bar_dist = DoubleVar(value=20)
    label_frac_bar_dist_field = Entry(content_frame, textvariable=label_frac_bar_dist, width=5)
    label_frac_bar_dist_field.grid(column=9, row=row_interface, padx=(2, 5), pady=1, stick='w')

    row_interface +=1

    Label(content_frame, text="Label Frac Height Oscilate (%):").grid(column=1, row=row_interface, padx=(5, 2), pady=1, stick='e', columnspan=2)
    label_relative_position_perc = DoubleVar(value=75)
    label_relative_position_perc_field = Entry(content_frame, textvariable=label_relative_position_perc, width=5)
    label_relative_position_perc_field.grid(column=3, row=row_interface, padx=(2, 5), pady=1, stick='w')

    Label(content_frame, text="Label Frac Disposition (%):").grid(column=4, row=row_interface, padx=(5, 2), pady=1, stick='e', columnspan=2)
    label_perc_center = DoubleVar(value=75)
    label_perc_center_field = Entry(content_frame, textvariable=label_perc_center, width=5)
    label_perc_center_field.grid(column=6, row=row_interface, padx=(2, 5), pady=1, stick='w')

    row_interface +=1

    def get_parameters():
        if folders_missing(source_chosen.get(), destination_chosen.get()):
            messagebox.showwarning("No folder", "Choose the Source and Destination folders")
            return
        parameters = {}
        source_dir = source_dir_var.get().replace("/", '\\\\')

        destination_dir = destination_dir_var.get().replace("/", '\\\\')

        parameters['plot_pdf']=plot_pdf.get()

        parameters['plot_png']=plot_png.get()

        parameters['plot_resolution']=plot_resolution.get()

        parameters['fig_width_cm']=float(fig_width_cm_field.get())
        parameters['fig_height_cm']=float(fig_height_cm_field.get())

        parameters['wavelengths']=selected_wavelengths(first_wavelength_box.get(), second_wavelength_box.get())
        parameters['all_wavelengths']=all_wavelengths.get()
        if wavelength_missing(parameters['wavelengths'], parameters['all_wavelengths']):
            messagebox.showwarning("No wavelength", "Choose a wavelength or All")
            return

        parameters['plot_grad']=plot_grad.get()
        parameters['plot_cond']=plot_cond.get()
        parameters['plot_frac']=plot_frac.get()
        parameters['plot_frac_names']=plot_frac_names.get()

        parameters['second_y_axis_distance']=second_y_axes_dist.get()

        parameters['lang']=lang.get()


        parameters['selected_fractions']= fraction_names_user.get()
        parameters['fraction_names_auto']=fraction_names_aut.get()
        parameters['only_selected_frac_bars']=only_selected_frac_bars.get()
        parameters['emphasize_selected_frac_bars']=emphasize_selected_frac_bars.get()


        #title
        if title_font.get()=='y':
            parameters['title_font']=title_font_user_field.get()
        else:
            parameters['title_font']=title_font.get()

        parameters['title_size']=size_title.get()
#
        if title_bold.get():
            parameters['title_weight']='bold'
        else:
            parameters['title_weight']='normal'
        
        if title_italic.get():
            parameters['title_style']='italic'
        else:
            parameters['title_style']='normal'
        
        parameters['title_distance']= title_distance.get()

        #plot
        parameters['font_size']=graphic_font_size.get()

        if graphic_font.get()=='y':
            parameters['font']=graphic_font_user_field.get()
        else:
            parameters['font']=graphic_font.get()

        if graphic_bold.get():
            parameters['font_weight']='bold'
        else:
            parameters['font_weight']='normal'

        #legend
        parameters['legend_columns']=legcol.get()
        #parameters['leg_graph_dis']= legend_distance.get()
        parameters['legend_font_size']=legend_font_size.get()
        

        parameters['line_width'] = int(line_size.get())

        parameters['x_min_auto'] = x_min_aut.get()
        parameters['xmin'] = x_min_user.get()
        parameters['x_max_auto'] = x_max_aut.get()
        parameters['xmax']= x_max_user.get()

        parameters['y_min_auto'] = y_min_aut.get()
        parameters['ymin']=y_min_user.get()
        parameters['y_max_auto'] = y_max_aut.get()
        parameters['ymax']=y_max_user.get()


        #markers/fraction names
        parameters['fraction_label_size'] = fraction_label_size.get()
        parameters['tick_label_size'] = tick_label_size.get()

        parameters['bar_width'] = percBar_width.get()/100

        parameters['bar_height'] = percBar_high.get()/100

        parameters['selected_bar_width'] = percBar_width_selec_frac.get()/100

        parameters['selected_bar_height'] = percBar_high_selec_frac.get()/100

        parameters['label_bar_distance'] = label_frac_bar_dist.get()/100

        parameters['label_size_ratio'] = label_frac_perc.get()/100

        parameters['label_height_offset'] = label_relative_position_perc.get()/100

        parameters['label_center'] = label_perc_center.get()/100

        parameters['bar_opacity'] = bar_all_inten.get()/100

        parameters['selected_bar_opacity'] = bar_selct_inten.get()/100

        
        failures, warnings = read_files(PlotConfig(**parameters),source_dir, destination_dir)
        text = report_text(failures, warnings)
        if text:
            show_report(text)

    # Run button
    plot_button = Button(content_frame, text="PLOT", command=get_parameters)
    
    plot_button.grid(column=1, row=row_interface, columnspan=20)
    row_interface +=1


     # Set the column expansion in content_frame
    for i in range(3):
        content_frame.grid_columnconfigure(i, weight=1)

    # Update the scroll region
    content_frame.update_idletasks()
    canvas.config(scrollregion=canvas.bbox("all"))

    # Set the cell expansion in the main window
    main_window.grid_rowconfigure(0, weight=1)
    main_window.grid_columnconfigure(0, weight=200)
    main_frame.grid_rowconfigure(0, weight=1)
    main_frame.grid_columnconfigure(0, weight=1)

    # Start the event loop
    main_window.mainloop()


def main():
    create_interface()


if __name__ == "__main__":
    main()

