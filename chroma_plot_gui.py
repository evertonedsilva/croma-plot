"""Window to choose the folders and plot settings, then plot every file."""
from tkinter import *
from tkinter import filedialog
from tkinter import messagebox

from plotting import read_files
from config import PlotConfig


def selecionar_diretorio(caminho_var):
    diretorio = filedialog.askdirectory()
    if diretorio:
        caminho_var.set(diretorio)

def alternar_entrada_n(opcao, entry_list):
    if opcao == "n":
        for entry in entry_list:
            entry.config(state=NORMAL)
    else:
        for entry in entry_list:
            entry.config(state=DISABLED)

def alternar_entrada_y(opcao, entry_list):
    if opcao == "y":
        for entry in entry_list:
            entry.config(state=NORMAL)
    else:
        for entry in entry_list:
            entry.config(state=DISABLED)

def create_interface():
    main_window = Tk()
    main_window.title('Gerador de Gráficos do Akta')
    main_window.geometry("1650x700")

    # Frame principal
    main_frame = Frame(main_window)
    main_frame.grid(row=0, column=0, sticky="nsew")

    # Configurando o Canvas e a Scrollbar
    canvas = Canvas(main_frame)
    canvas.grid(row=0, column=0, sticky="nsew")

    scrollbar_y = Scrollbar(main_frame, orient="vertical", command=canvas.yview)
    scrollbar_y.grid(row=0, column=1, sticky="ns")
    canvas.configure(yscrollcommand=scrollbar_y.set)

    scrollbar_x = Scrollbar(main_frame, orient="horizontal", command=canvas.xview)
    scrollbar_x.grid(row=1, column=0, sticky="ew")
    canvas.configure(xscrollcommand=scrollbar_x.set)

    # Frame para conter os widgets
    frame_conteudo = Frame(canvas)
    canvas.create_window((0, 0), window=frame_conteudo, anchor="nw")

    frame_conteudo.columnconfigure(0, weight=2)
    frame_conteudo.columnconfigure((0,1,2,3,4,5,6,7,8,9,10,11,12,13,14,15,16,17,18,19,20), weight=1)

    #Label(win, text= "New Line Text", font= ('Helvetica 15 underline'),background="gray74").pack(pady=10, side= TOP, anchor="w")
    row_interface = 1
    # autoria

    Label(frame_conteudo, text = "Only choose your directories and press PLOT if you don't know what to do.", 
          font= ('Helvetica 10 bold')).grid(column=0, row=row_interface,padx = 2, pady=5, stick='we',  columnspan=20)
    
    row_interface +=1

     #linha de opções de fonte e destino dos dados e dos gráficos
    Label(frame_conteudo, text = 'DIRECTORY:').grid(column=0, row=row_interface,padx = 2, pady=1, stick='e')
    diretorio_fonte_var = StringVar(value='C:/')
    
    # Botão para selecionar o diretório
    Button(frame_conteudo, text="Source :", command=lambda: selecionar_diretorio(diretorio_fonte_var)).grid(column=1, row=row_interface,padx = 2, pady=5, stick='e')
    # Label para exibir o caminho do diretório
    Entry(frame_conteudo, textvariable=diretorio_fonte_var,width=8).grid(column=2, row=row_interface,padx = 4, pady=5, stick='we', columnspan=7)

    row_interface += 1

    diretorio_destino_var = StringVar(value='C:/')
    # Botão para selecionar o diretório
    Button(frame_conteudo, text="Destination :", command=lambda: selecionar_diretorio(diretorio_destino_var)).grid(column=1, row=row_interface,padx = 2, pady=5, stick='e')

    # Label para exibir o caminho do diretório
    Entry(frame_conteudo, textvariable=diretorio_destino_var,width=8).grid(column=2, row=row_interface,padx = 4, pady=5, stick='we', columnspan=7)

    Label(frame_conteudo, text = 'Output format:').grid(column=10, row=row_interface,padx = 2, pady=1, stick='e')

    plot_pdf = IntVar(value=1)
    Checkbutton(frame_conteudo, text="PDF", variable=plot_pdf).grid(column=11, row=row_interface, sticky="w")

    plot_png = IntVar(value=1)
    Checkbutton(frame_conteudo, text="PNG", variable=plot_png ).grid(column=12, row=row_interface, sticky="w")
    
    Label(frame_conteudo, text="DPI:").grid(column=13, row=row_interface, padx=(5, 2), pady=1, stick='e')
    plot_resolution = DoubleVar(value=300)
    dpi_field = Entry(frame_conteudo, textvariable=plot_resolution, width=5)
    dpi_field.grid(column=14, row=row_interface, padx=(2, 5), pady=1, stick='w')

    row_interface +=1
   
    #linha de opções das dimensões do gráfico
    Label(frame_conteudo, text = 'GRAPHIC GENERAL:').grid(column=0, row=row_interface,padx = 2, pady=1, stick='e')
    #campo da largura do gráfico------------------------------------------------------------------------------
    Label(frame_conteudo, text="Weight (cm):").grid(column=2, row=row_interface, padx=(5, 2), pady=1, stick='e')
    weight_default = StringVar(value=18)
    fig_width_cm_field = Entry(frame_conteudo, textvariable=weight_default, width=5)
    fig_width_cm_field.grid(column=3, row=row_interface, padx=(2, 5), pady=1, stick='w')
    #campo da altura do gráfico
    Label(frame_conteudo, text="Height (cm):").grid(column=5, row=row_interface, padx=(5, 2), pady=1, stick='e')
    height_default = StringVar(value=10)
    fig_height_cm_field = Entry(frame_conteudo, textvariable=height_default, width=5)
    fig_height_cm_field.grid(column=6, row=row_interface, padx=(2, 5), pady=1, stick='w')

    
    row_interface +=1
    #linha de espaçamento
    Label(frame_conteudo, text = '').grid(column=0, row=row_interface,padx = 2, pady=2, stick='e')
    row_interface +=1
    
    #linha de opções das dimensões do gráfico---------------------------------------------------------------
    Label(frame_conteudo, text = 'PLOT OPTIONS:').grid(column=0, row=row_interface,padx = 2, pady = 1, stick='ne')
    Label(frame_conteudo, text=" Wavelength (nm):").grid(column=3, row=row_interface, padx=(5, 2), pady=1, stick='e')
    # #Criar botão de opção de Gradiente
    wavelength= StringVar(value=280)
    Entry(frame_conteudo, textvariable= wavelength, width=5).grid(column=4, row=row_interface, padx=(2, 5), pady=1, stick='w', columnspan=2)

    row_interface +=1

    # #Criar botão de opção de Gradiente
    plot_grad = IntVar(value=1)
    Checkbutton(frame_conteudo, text="Plot Gradient", variable=plot_grad).grid(column=1, row=row_interface, sticky="e", columnspan=3)
     #Criar botão de opção de Condutancia
    plot_cond = IntVar(value=1)
    Checkbutton(frame_conteudo, text="Plot Condutance", variable=plot_cond).grid(column=3, row=row_interface, sticky="e", columnspan=3)
     #Criar botão de opção de Fracoes
    plot_frac = IntVar(value=1)
    Checkbutton(frame_conteudo, text="Plot Fractions", variable=plot_frac).grid(column=5, row=row_interface, sticky="e", columnspan=3)
    #Criar botão de opção para nomes das fraçoes
    plot_frac_names = IntVar(value=1)
    Checkbutton(frame_conteudo, text="Plot Fractions Names", variable=plot_frac_names).grid(column=7, row=row_interface, sticky="e", columnspan=3)


    row_interface +=1

    Label(frame_conteudo, text="Second-Third Y Axes (Right) Distance:").grid(column=1, row=row_interface, padx=(5, 2), pady=1, stick='e', columnspan=3)
    second_y_axes_dist = DoubleVar(value=50)
    Entry(frame_conteudo, textvariable=second_y_axes_dist, width=5).grid(column=4, row=row_interface, padx=(2, 5), pady=1, stick='w', columnspan=3)

    # fractions names ----------------------------------------------------
    Label(frame_conteudo, text="Show Fraction Names:").grid(column=6, row=row_interface, padx=(5, 2), pady=1, stick='w')
    fraction_names_aut = StringVar(value='y') 
    # botão para escolha do título
    fraction_names_name_aut_button = Radiobutton(frame_conteudo, text="All", variable=fraction_names_aut, value="y", command=lambda: alternar_entrada_n("All", [fraction_names_field, only_selected_frac_bars_button, emphasize_selected_frac_bars_button]), state=NORMAL) 
    fraction_names_name_aut_button.grid(column=7, row=row_interface, sticky="w")
    fraction_names_name_user_button = Radiobutton(frame_conteudo, text="Selected:", variable=fraction_names_aut, value="n", command=lambda: alternar_entrada_n("n", [fraction_names_field, only_selected_frac_bars_button, emphasize_selected_frac_bars_button]), state=NORMAL)
    fraction_names_name_user_button.grid(column=8, row=row_interface, sticky="w")
    # campo de entrada do usuário
    fraction_names_user = StringVar(value='2,3,4,5') #entrada do usuário
    fraction_names_field = Entry(frame_conteudo, state=DISABLED, textvariable=fraction_names_user, width=5)
    fraction_names_field.grid(column=9, row=row_interface, padx=(2, 5), pady=1, stick='we',columnspan=3)

    row_interface +=1

    #mostrar apenas fracoes destacadas
    only_selected_frac_bars = IntVar(value=1)
    only_selected_frac_bars_button = Checkbutton(frame_conteudo, text="Show Only Bars Selected", variable=only_selected_frac_bars, state = DISABLED)
    only_selected_frac_bars_button.grid(column=4, row=row_interface, sticky="e", columnspan=3)
    

    #mostrar barras em destaque das fracoes selecionadas 
    emphasize_selected_frac_bars = IntVar(value=1)
    emphasize_selected_frac_bars_button = Checkbutton(frame_conteudo, text="Emphatize Selected Frac(s)", variable=emphasize_selected_frac_bars, state = DISABLED)
    emphasize_selected_frac_bars_button.grid(column=6, row=row_interface, sticky="e", columnspan=3)
            
    Label(frame_conteudo, text="Language:").grid(column=1, row=row_interface, padx=(5, 2), pady=1, stick='e', columnspan=2)
                        
    lang = StringVar(value='en') 
    # botão para escolha da posição esquerda
    Radiobutton(frame_conteudo, text="English", variable=lang, value='en').grid(column=3, row=row_interface, sticky="w")
    # botão para escolha da posição centro
    Radiobutton(frame_conteudo, text="Português", variable=lang, value='pt').grid(column=4, row=row_interface, sticky="w")
    row_interface +=1

    
    row_interface +=1
    #linha de espaçamento
    Label(frame_conteudo, text = '').grid(column=0, row=row_interface,padx = 2, pady=2, stick='e')
    

    #linhas de opções das layout e formatação--------------------------------------------------------
    Label(frame_conteudo, text = 'FORMAT:').grid(column=0, row=row_interface,padx = 2, pady=30, stick='e')
    # opções de fontes para o título--------------------------------------------------
    Label(frame_conteudo, text="Title Font:").grid(column=1, row=row_interface, padx=(5, 2), pady=1, stick='we')
    title_font = StringVar(value='Arial') #entrada padrão
    title_font_user = StringVar(value='')#entrada do usuário
    # botão para escolha da fonte Arial
    Radiobutton(frame_conteudo, text="Arial", variable=title_font, value="Arial", command=lambda: alternar_entrada_n("Arial", [title_font_user_field])).grid(column=2, row=row_interface, sticky="we")
    # botão para escolha de fonte Times
    Radiobutton(frame_conteudo, text="Times New Roman", variable=title_font, value="Times New Roman", command=lambda: alternar_entrada_n("Times New Roman", [title_font_user_field])).grid(column=3, row=row_interface, sticky="we", columnspan=2)
    # botão para escolha de outra fonte com entrada do usuário
    Radiobutton(frame_conteudo, text="Other", variable=title_font, value="y", command=lambda: alternar_entrada_y("y", [title_font_user_field])).grid(column=5, row=row_interface, sticky="we")
    # campo de entrada do usuário
    title_font_user_field = Entry(frame_conteudo, state=DISABLED, textvariable=title_font_user)
    title_font_user_field.grid(column=6, row=row_interface, sticky="we", columnspan=2)
    
    # Campo do tamanho do título
    Label(frame_conteudo, text="Title Font Size:").grid(column=9, row=row_interface, padx=(5, 2), pady=1, stick='e')
    size_title = IntVar(value=12)
    Entry(frame_conteudo, textvariable=size_title, width=5).grid(column=10, row=row_interface, padx=(2, 5), pady=1, stick='w')
    
    # botão de escolha da fonte do titulo em negrito
    title_bold = IntVar(value=1)
    Checkbutton(frame_conteudo, text="Title Bold", variable=title_bold).grid(column=11, row=row_interface, sticky="we")
    # botão de escolha da fonte do título em italico
    title_italic = IntVar(value=0)
    Checkbutton(frame_conteudo, text="Title Italic", variable=title_italic).grid(column=12, row=row_interface, sticky="we")
    
    # Campo da distância título-gráfico
    Label(frame_conteudo, text="Distance Title-Graphic:").grid(column=14, row=row_interface, padx=(5, 2), pady=1, stick='e')
    title_distance = DoubleVar(value=10)
    Entry(frame_conteudo, textvariable=title_distance, width=5).grid(column=15, row=row_interface, padx=(2, 5), pady=1, stick='w')
    row_interface +=1
#
    ## linha de fontes para o gráfico---------------------------------------------------
    Label(frame_conteudo, text="Graphic Font:").grid(column=1, row=row_interface, padx=(5, 2), pady=1, stick='we')

    graphic_font = StringVar(value='Arial') #entradas padrão
    graphic_font_user = StringVar(value='') #entrada do usuário
    # botão para escolha da fonte Arial
    Radiobutton(frame_conteudo, text="Arial", variable=graphic_font, value="Arial", command=lambda: alternar_entrada_y("Arial", [graphic_font_user_field])).grid(column=2, row=row_interface, sticky="we")
    # botão para escolha de fonte Times
    Radiobutton(frame_conteudo, text="Times New Roman", variable=graphic_font, value="Times New Roman", command=lambda: alternar_entrada_y("Times New Roman", [graphic_font_user_field])).grid(column=3, row=row_interface, sticky="we", columnspan=2)
    # botão para escolha de outra fonte com entrada do usuário
    Radiobutton(frame_conteudo, text="Other", variable=graphic_font, value="y", command=lambda: alternar_entrada_y("y", [graphic_font_user_field])).grid(column=5, row=row_interface, sticky="we")
    # campo de entrada do usuário
    graphic_font_user_field = Entry(frame_conteudo, state=DISABLED, textvariable=graphic_font_user)
    graphic_font_user_field.grid(column=6, row=row_interface, sticky="we", columnspan=2)
    
    # Campo do tamanho da fonte do texto do gráfico
    Label(frame_conteudo, text="Graphic Font Size:").grid(column=9, row=row_interface, padx=(5, 2), pady=1, stick='e')
    graphic_font_size = IntVar(value=10)
    graphic_font_size_field = Entry(frame_conteudo, textvariable=graphic_font_size, width=5)
    graphic_font_size_field.grid(column=10, row=row_interface, padx=(2, 5), pady=1, stick='w') 
    # botão de escolha da fonte do grafico em negrito
    graphic_bold = IntVar(value=1)
    graphic_bold_opt = Checkbutton(frame_conteudo, text="Graphic Bold", variable=graphic_bold)
    graphic_bold_opt.grid(column=11, row=row_interface, sticky="we")
    row_interface +=1

   
    row_interface +=1
#
    #linha de opções de configurações do gráfico
    Label(frame_conteudo, text = 'GRAPHIC FORMAT:').grid(column=0, row=row_interface,padx = 2, pady=5, stick='e')
    Label(frame_conteudo, text="Line Signals Size:").grid(column=1, row=row_interface, padx=(5, 2), pady=1, stick='e', columnspan=2)
    line_size = IntVar(value=1)
    line_size_field = Entry(frame_conteudo, textvariable=line_size, width=5)
    line_size_field.grid(column=3, row=row_interface, padx=(2, 5), pady=1, stick='w')
    
    row_interface +=1

    
    row_interface +=1

    Label(frame_conteudo, text = 'LEGEND:').grid(column=0, row=row_interface,padx = 2, pady=5, stick='e')
    Label(frame_conteudo, text="Legend Font Size:").grid(column=1, row=row_interface, padx=(5, 2), pady=1, stick='e', columnspan=2)
    legend_font_size = IntVar(value=8)
    Entry(frame_conteudo, textvariable=legend_font_size, width=5).grid(column=3, row=row_interface, padx=(2, 5), pady=1, stick='w')

    Label(frame_conteudo, text="Legend Columns:").grid(column=4, row=row_interface, padx=(5, 2), pady=1, stick='e', columnspan=2)
    legcol = IntVar(value=4)
    Entry(frame_conteudo, textvariable=legcol, width=5).grid(column=6, row=row_interface, padx=(2, 5), pady=1, stick='w')

    # Campo da distância título-gráfico
    #Label(frame_conteudo, text="Distance Legend-Graphic:").grid(column=4, row=row_interface, padx=(5, 2), pady=1, stick='e', columnspan=2)
    #legend_distance = DoubleVar(value=10)
    #Entry(frame_conteudo, textvariable=legend_distance, width=5).grid(column=9, row=row_interface, padx=(2, 5), pady=1, stick='w')


    row_interface +=1

     #linha de opções de configurações do gráfico
    Label(frame_conteudo, text = 'GRAPHIC AXES:').grid(column=0, row=row_interface,padx = 2, pady=1, stick='e')
    # xmin ----------------------------------------------------
    Label(frame_conteudo, text="X min:").grid(column=1, row=row_interface, padx=(5, 2), pady=1, stick='e')
    x_min_aut = StringVar(value='y') 
    # botão para escolha do x_min
    Radiobutton(frame_conteudo, text="Automatic", variable=x_min_aut, value="y", command=lambda: alternar_entrada_n("Automatic", [x_min_user_field])).grid(column=2, row=row_interface, sticky="we")
    Radiobutton(frame_conteudo, text="Custom:", variable=x_min_aut, value="n", command=lambda: alternar_entrada_n("n", [x_min_user_field])).grid(column=3, row=row_interface, sticky="we")
    # campo de entrada do usuário
    x_min_user = DoubleVar(value=3) #entrada do usuário
    x_min_user_field = Entry(frame_conteudo, state=DISABLED, textvariable=x_min_user, width=5)
    x_min_user_field.grid(column=4, row=row_interface, padx=(2, 5), pady=1, stick='w')

    # xmax ----------------------------------------------------
    Label(frame_conteudo, text="X max:").grid(column=5, row=row_interface, padx=(5, 2), pady=1, stick='e')
    x_max_aut = StringVar(value='y') 
    # botão para escolha do x_max
    Radiobutton(frame_conteudo, text="Automatic", variable=x_max_aut, value="y", command=lambda: alternar_entrada_n("Automatic", [x_max_user_field])).grid(column=6, row=row_interface, sticky="we")
    Radiobutton(frame_conteudo, text="Custom:", variable=x_max_aut, value="n", command=lambda: alternar_entrada_n("n", [x_max_user_field])).grid(column=7, row=row_interface, sticky="we")
    # campo de entrada do usuário
    x_max_user = DoubleVar(value=160)
    x_max_user_field = Entry(frame_conteudo, state=DISABLED, textvariable=x_max_user, width=5)
    x_max_user_field.grid(column=8, row=row_interface, padx=(2, 5), pady=1, stick='w')

    row_interface +=1

     # ymin ----------------------------------------------------
    Label(frame_conteudo, text="Y min:").grid(column=1, row=row_interface, padx=(5, 2), pady=1, stick='e')
                
    y_min_aut = StringVar(value='y') 
    # botão para escolha do y_min
    Radiobutton(frame_conteudo, text="Automatic", variable=y_min_aut, value="y", command=lambda: alternar_entrada_n("Automatic", [y_min_user_field])).grid(column=2, row=row_interface, sticky="we")
    Radiobutton(frame_conteudo, text="Custom:", variable=y_min_aut, value="n", command=lambda: alternar_entrada_n("n",[y_min_user_field])).grid(column=3, row=row_interface, sticky="we")
    # campo de entrada do usuário
    y_min_user = DoubleVar(value=-0.2)
    y_min_user_field = Entry(frame_conteudo, state=DISABLED, textvariable=y_min_user, width=5)
    y_min_user_field.grid(column=4, row=row_interface, padx=(2, 5), pady=1, stick='w')

    # ymax ----------------------------------------------------
    Label(frame_conteudo, text="Y max:").grid(column=5, row=row_interface, padx=(5, 2), pady=1, stick='e')
    y_max_aut = StringVar(value='y')  #entradas padrão
    # botão para escolha do y_max
    Radiobutton(frame_conteudo, text="Automatic", variable=y_max_aut, value="y", command=lambda: alternar_entrada_n("Automatic", [y_max_user_field])).grid(column=6, row=row_interface, sticky="we")
    Radiobutton(frame_conteudo, text="Custom:", variable=y_max_aut, value="n", command=lambda: alternar_entrada_n("n", [y_max_user_field])).grid(column=7, row=row_interface, sticky="we")
    # campo de entrada do usuário
    y_max_user = DoubleVar(value=305)
    y_max_user_field = Entry(frame_conteudo, state=DISABLED, textvariable=y_max_user, width=5)
    y_max_user_field.grid(column=8, row=row_interface, padx=(2, 5), pady=1, stick='w')


    row_interface +=1
    #linha de espaçamento
    Label(frame_conteudo, text = '').grid(column=0, row=row_interface,padx = 2, pady=10, stick='e')

    #linha de opções das barras das frações
    Label(frame_conteudo, text = 'FRAC BARS:').grid(column=0, row=row_interface,padx = 2, pady=1, stick='e')
    # t
    Label(frame_conteudo, text="General Frac Bar Size (Frac Volumn %):").grid(column=1, row=row_interface, padx=(5, 2), pady=1, stick='e', columnspan=2)
    percBar_width = DoubleVar(value=80)
    percBar_width_field = Entry(frame_conteudo, textvariable=percBar_width, width=5)
    percBar_width_field.grid(column=3, row=row_interface, padx=(2, 5), pady=1, stick='w')

    Label(frame_conteudo, text="General Frac Bar Height (Y %):").grid(column=4, row=row_interface, padx=(5, 2), pady=1, stick='e', columnspan=2)
    percBar_high = DoubleVar(value=20)
    percBar_high_field = Entry(frame_conteudo, textvariable=percBar_high, width=5)
    percBar_high_field.grid(column=6, row=row_interface, padx=(2, 5), pady=1, stick='w')

    Label(frame_conteudo, text="General Frac Bar opacity (%):").grid(column=7, row=row_interface, padx=(5, 2), pady=1, stick='e', columnspan=2)
    bar_all_inten = DoubleVar(value=50)
    bar_all_inten_field = Entry(frame_conteudo, textvariable=bar_all_inten, width=5)
    bar_all_inten_field.grid(column=9, row=row_interface, padx=(2, 5), pady=1, stick='w')

    row_interface +=1

    Label(frame_conteudo, text="Selected Frac Bar Size (Frac Volumn %):").grid(column=1, row=row_interface, padx=(5, 2), pady=1, stick='e', columnspan=2)
    percBar_width_selec_frac = DoubleVar(value=80)
    percBar_width_selec_frac_field = Entry(frame_conteudo, textvariable=percBar_width_selec_frac, width=5)
    percBar_width_selec_frac_field.grid(column=3, row=row_interface, padx=(2, 5), pady=1, stick='w')

    Label(frame_conteudo, text="Selected Frac Bar Height (Y %):").grid(column=4, row=row_interface, padx=(5, 2), pady=1, stick='e', columnspan=2)
    percBar_high_selec_frac = DoubleVar(value=20)
    percBar_high_selec_frac_field = Entry(frame_conteudo, textvariable=percBar_high_selec_frac, width=5)
    percBar_high_selec_frac_field.grid(column=6, row=row_interface, padx=(2, 5), pady=1, stick='w')

    Label(frame_conteudo, text="Selected Frac Bar opacity (%):").grid(column=7, row=row_interface, padx=(5, 2), pady=1, stick='e', columnspan=2)
    bar_selct_inten = DoubleVar(value=50)
    bar_selct_inten_field = Entry(frame_conteudo, textvariable=bar_selct_inten, width=5)
    bar_selct_inten_field.grid(column=9, row=row_interface, padx=(2, 5), pady=1, stick='w')


    row_interface +=1
    #linha de espaçamento
    Label(frame_conteudo, text = '').grid(column=0, row=row_interface,padx = 2, pady=20, stick='e')

     #linha de opções dos nomes das frações
    Label(frame_conteudo, text = 'FRAC LABELS:').grid(column=0, row=row_interface,padx = 2, pady=1, stick='e')
    # tamanho da fonte
    Label(frame_conteudo, text="Label Frac Size:").grid(column=1, row=row_interface, padx=(5, 2), pady=1, stick='e', columnspan=2)
    marker_size = DoubleVar(value=8)
    marker_size_field = Entry(frame_conteudo, textvariable=marker_size, width=5)
    marker_size_field.grid(column=3, row=row_interface, padx=(2, 5), pady=1, stick='w')

    Label(frame_conteudo, text="Label Frac Size Relative to Bar Weight (%):").grid(column=4, row=row_interface, padx=(5, 2), pady=1, stick='e', columnspan=2)
    label_frac_perc = DoubleVar(value=100)
    label_frac_perc_field = Entry(frame_conteudo, textvariable=label_frac_perc, width=5)
    label_frac_perc_field.grid(column=6, row=row_interface, padx=(2, 5), pady=1, stick='w')

    Label(frame_conteudo, text="Label Bar Distance (% Bar Height):").grid(column=7, row=row_interface, padx=(5, 2), pady=1, stick='e', columnspan=2)
    label_frac_bar_dist = DoubleVar(value=20)
    label_frac_bar_dist_field = Entry(frame_conteudo, textvariable=label_frac_bar_dist, width=5)
    label_frac_bar_dist_field.grid(column=9, row=row_interface, padx=(2, 5), pady=1, stick='w')

    row_interface +=1

    Label(frame_conteudo, text="Label Frac Height Oscilate (%):").grid(column=1, row=row_interface, padx=(5, 2), pady=1, stick='e', columnspan=2)
    label_relative_position_perc = DoubleVar(value=75)
    label_relative_position_perc_field = Entry(frame_conteudo, textvariable=label_relative_position_perc, width=5)
    label_relative_position_perc_field.grid(column=3, row=row_interface, padx=(2, 5), pady=1, stick='w')

    Label(frame_conteudo, text="Label Frac Disposition (%):").grid(column=4, row=row_interface, padx=(5, 2), pady=1, stick='e', columnspan=2)
    label_perc_center = DoubleVar(value=75)
    label_perc_center_field = Entry(frame_conteudo, textvariable=label_perc_center, width=5)
    label_perc_center_field.grid(column=6, row=row_interface, padx=(2, 5), pady=1, stick='w')

    row_interface +=1

    def obter_parametros():
        parametros = {}
        diretorio_fonte = diretorio_fonte_var.get().replace("/", '\\\\')

        diretorio_destino = diretorio_destino_var.get().replace("/", '\\\\')

        parametros['plot_pdf']=plot_pdf.get()

        parametros['plot_png']=plot_png.get()

        parametros['plot_resolution']=plot_resolution.get()

        parametros['fig_width_cm']=float(fig_width_cm_field.get())
        parametros['fig_height_cm']=float(fig_height_cm_field.get())

        parametros['wavelength']=wavelength.get()+ " nm"

        parametros['plot_grad']=plot_grad.get()
        parametros['plot_cond']=plot_cond.get()
        parametros['plot_frac']=plot_frac.get()
        parametros['plot_frac_names']=plot_frac_names.get()

        parametros['second_y_axes_dist']=second_y_axes_dist.get()

        parametros['lang']=lang.get()


        parametros['gelFractions']= fraction_names_user.get()
        parametros['fraction_names_aut']=fraction_names_aut.get()
        parametros['only_selected_frac_bars']=only_selected_frac_bars.get()
        parametros['emphasize_selected_frac_bars']=emphasize_selected_frac_bars.get()


        #titulo
        if title_font.get()=='y':
            parametros['fonte_titulo']=title_font_user_field.get()
        else:
            parametros['fonte_titulo']=title_font.get()

        parametros['size_title']=size_title.get()
#
        if title_bold.get():
            parametros['weight_title']='bold'
        else:
            parametros['weight_title']='normal'
        
        if title_italic.get():
            parametros['fontstyle_title']='italic'
        else:
            parametros['fontstyle_title']='normal'
        
        parametros['distancia_titulo']= title_distance.get()

        #grafico
        parametros['size_font']=graphic_font_size.get()

        if graphic_font.get()=='y':
            parametros['fonte']=graphic_font_user_field.get()
        else:
            parametros['fonte']=graphic_font.get()

        if graphic_bold.get():
            parametros['weight_text']='bold'
        else:
            parametros['weight_text']='normal'

        #legenda
        parametros['legcol']=legcol.get()
        #parametros['leg_graph_dis']= legend_distance.get()
        parametros['size_font_leg']=legend_font_size.get()
        

        parametros['size_line'] = int(line_size.get())

        parametros['x_min_aut'] = x_min_aut.get()
        parametros['xmin'] = x_min_user.get()
        parametros['x_max_aut'] = x_max_aut.get()
        parametros['xmax']= x_max_user.get()

        parametros['y_min_aut'] = y_min_aut.get()
        parametros['ymin']=y_min_user.get()
        parametros['y_max_aut'] = y_max_aut.get()
        parametros['ymax']=y_max_user.get()


        #marcadores/nomes das frações
        parametros['marker_size'] = marker_size.get()

        parametros['percBar_width'] = percBar_width.get()/100

        parametros['percBar_high'] = percBar_high.get()/100

        parametros['percBar_width_selec_frac'] = percBar_width_selec_frac.get()/100

        parametros['percBar_high_selec_frac'] = percBar_high_selec_frac.get()/100

        parametros['label_frac_bar_dist'] = label_frac_bar_dist.get()/100

        parametros['label_frac_perc'] = label_frac_perc.get()/100

        parametros['label_relative_position_perc'] = label_relative_position_perc.get()/100

        parametros['label_perc_center'] = label_perc_center.get()/100

        parametros['bar_all_inten'] = bar_all_inten.get()/100

        parametros['bar_selct_inten'] = bar_selct_inten.get()/100

        
        failures = read_files(PlotConfig(**parametros),diretorio_fonte, diretorio_destino)
        if failures:
            message = "\n".join(f"{name}: {error}" for name, error in failures)
            messagebox.showwarning("Files not plotted", message)

    # Botão de execução
    botao = Button(frame_conteudo, text="PLOT", command=obter_parametros)
    
    botao.grid(column=1, row=row_interface, columnspan=20)
    row_interface +=1


     # Configurar a expansão das colunas no frame_conteudo
    for i in range(3):
        frame_conteudo.grid_columnconfigure(i, weight=1)

    # Atualizar a região de rolagem
    frame_conteudo.update_idletasks()
    canvas.config(scrollregion=canvas.bbox("all"))

    # Configurar a expansão das células na janela principal
    main_window.grid_rowconfigure(0, weight=1)
    main_window.grid_columnconfigure(0, weight=200)
    main_frame.grid_rowconfigure(0, weight=1)
    main_frame.grid_columnconfigure(0, weight=1)

    # Iniciar loop de eventos
    main_window.mainloop()


def main():
    create_interface()


if __name__ == "__main__":
    main()

