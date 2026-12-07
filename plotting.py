
import matplotlib.pyplot as plt
import pandas as pd
import numpy as np
from mpl_toolkits.axes_grid1 import host_subplot
import mpl_toolkits.axisartist as AA
import pandas as pd
import re
import os
import math
from reader import read_unicorn_file, find_columns

# Possible distances between the tick marks of an axis.
AXIS_STEPS = [0.05, 0.1, 0.2, 0.5, 1, 2, 3, 5, 10, 20, 25, 40, 50, 100, 200, 250, 300, 400,
              500, 750, 1000, 1500, 2000, 2500, 3000, 5000, 10000]


def axis_step(axis_min, axis_max, divisions):
    """Distance between tick marks: the step in AXIS_STEPS nearest to range / divisions."""
    target = (axis_max - axis_min) / divisions
    return min(AXIS_STEPS, key=lambda step: abs(step - target))


def parse_selected_fractions(text):
    """Split the fractions typed by the user, e.g. "10, 11" -> ["10", "11"]."""
    return [name.strip() for name in text.split(',') if name.strip()]


def mean_fraction_width(widths):
    """Mean width (ml) of the fraction bars, used to size the fraction labels."""
    return widths.mean()


def round_axis_min(value):
    """Round an axis minimum to an integer, never above the original value."""
    return math.floor(value)


def akta_ploting(cfg,caminho_arquivo, diretorio_destino ):
    

    #tamanho da figura
    fig_width_cm = cfg.fig_width_cm
    fig_height_cm = cfg.fig_height_cm

    #selecione a linguagem:
    lang =  cfg.lang
    #pt ou en
    
    
    #comprimento de onda desejado
    comprimento_de_onda = cfg.wavelength
    plot_grad = cfg.plot_grad
    plot_cond = cfg.plot_cond
    plot_frac = cfg.plot_frac
    plot_frac_names= cfg.plot_frac_names
    second_y_axes_dist = cfg.second_y_axes_dist

     
    
    fonte = cfg.fonte
    size_font = cfg.size_font
    font_weight =  cfg.weight_text




    size_line =  cfg.size_line

    


    


    #disposicao dos itens da legenda (numero de colunas dos itens da legenda)
    labcol= cfg.legcol
    legend_position = 'upper left'
    # outra opção: 'upper right'
    size_font_leg = cfg.size_font_leg
    

    

    #título
    fonte_titulo = {'family': cfg.fonte_titulo, 'size':  cfg.size_title, 'weight': cfg.weight_title, 'fontstyle': cfg.fontstyle_title}
    distancia_titulo = cfg.distancia_titulo

    # se desejar a escolha de escalas automatica coloque 'y'
    y_min_aut = cfg.y_min_aut
    ymin=cfg.ymin

    y_max_aut = cfg.y_max_aut
    ymax=cfg.ymax

    x_min_aut = cfg.x_min_aut
    xmin = cfg.xmin

    x_max_aut = cfg.x_max_aut
    xmax=cfg.xmax

    #proporcao das dimensoes do gráfico em y em relacao aos dados
    percLine_ymax=1.1
    percLine_ymin=0.01

    

    #informe se deseja todas as frações ou só as selecionadas
    #'n' ---> vai considerar todas selecionadas
    fraction_names_aut = cfg.fraction_names_aut
    
    #informe nos colchetes as fracoes que deseja destacar
    gelFractions=cfg.gelFractions

    #gelFractions=[1,2,3,4,5]
    size_values = cfg.marker_size
    #proporcoes das fracoes normais
    percBar_width=cfg.percBar_width
    percBar_high= cfg.percBar_high 
    #proporcoes das fraçoes destacadas

    percBar_width_selec_frac = cfg.percBar_width_selec_frac
    percBar_high_selec_frac=cfg.percBar_high_selec_frac

    
    #distancia minima do label e da barra destacada
    label_frac_bar_dist = cfg.label_frac_bar_dist
    #tamanho dos labels
    label_frac_perc = cfg.label_frac_perc
    #distancia vertical entre labels
    label_relative_position_perc = cfg.label_relative_position_perc
    #obs: o tamanho dos labels das fracoes é baseada na largura das barras
    # centralizacao do label em relacao a barra:
    label_perc_center=cfg.label_perc_center
    #aqui selecione a intensidade das barras:
    bar_all_inten = cfg.bar_all_inten
    bar_selct_inten = cfg.bar_selct_inten
    

    #dados de arredondamento:
    convert_int='y'
    #numero de casas decimais
    dec=1


    #fim das opções-----------------------------------------------------------------

    nome_arquivo = os.path.basename(caminho_arquivo)
    nome_arquivo = nome_arquivo.split('.')[0]

    #escalas da absorbância

    #lendo o arquivo
    df_data_raw = read_unicorn_file(caminho_arquivo)

    #print (df_data_raw.columns)

    #print (df_data_raw)
    # selecionando a coluna que possui o comprimento de onda:
    # Usa expressão regular para extrair apenas os números
    comprimento_de_onda = re.findall(r'\d+', comprimento_de_onda)

    # Combina os números em uma única string (ou converte para inteiros se necessário)
    comprimento_de_onda = ''.join(comprimento_de_onda)

    abs_X, abs_Y = find_columns(df_data_raw.columns, comprimento_de_onda)
    cond_X, cond_Y = find_columns(df_data_raw.columns, "Cond")
    grad_X, grad_Y = find_columns(df_data_raw.columns, "Conc")
    frac_X, frac_num = find_columns(df_data_raw.columns, "Fraction")

    #encontrando a abrangencia da plotagem no eixo x
    if x_max_aut == 'y':
        xmax= df_data_raw[abs_X].max()
    
    if x_min_aut == 'y':
        xmin= df_data_raw[abs_X].min()

    xscale = axis_step(xmin, xmax, 12)
    x_trick_min= math.ceil(xmin / xscale) * xscale
    deltaX=xmax-xmin
    
    #cortando os dados na faixa desejada:-----------------------------------------------
    df_data = df_data_raw[(df_data_raw[abs_X] >= xmin) & (df_data_raw[abs_X] <= xmax)]

    #encontrando a abrangencia da plotagem no eixo y
    if y_max_aut == 'y':
        ymax = df_data[abs_Y].max()
        ymax=ymax*percLine_ymax
    
    if y_min_aut == 'y':
        ymin=df_data[abs_Y].min()
        ymin=ymin-(ymax-ymin)*percLine_ymin
    
    if df_data[abs_Y].isna().all():
        print((f"O arquivo {nome_arquivo} não possui valores de absorbância para a faixa fornecida"))
        ymin=0
        ymax=1
    
    yscale = axis_step(ymin, ymax, 7)
    y_trick_min = math.ceil(ymin / yscale) * yscale
    deltaY=ymax-ymin
    #----------------------------------------------------
    if frac_X is None and plot_frac == 1:
        print(f"O arquivo {nome_arquivo} não possui dados das frações")
        plot_frac = 0
    
    if cond_X is None and plot_cond == 1:
        print(f"O arquivo {nome_arquivo} não possui dados de condutância")
        plot_cond = 0

    if grad_X is None and plot_grad == 1:
        print(f"O arquivo {nome_arquivo} não possui dados de gradiente")
        plot_grad = 0
    
    #dicionários
    dict_lang = {}
    pt = {
    'elu': 'Eluição',
    'abs': 'Absorbância',
    'abs_unit': 'mUA',
    'cond': 'Condutividade',
    'grad': 'Gradiente',
    'frac' : 'Frações'
        }
    
    en = {
    'elu': 'Elution',
    'abs': 'Absorbance',
    'abs_unit': 'mAU',
    'cond': 'Conductivity',
    'grad': 'Gradient',
    'frac' : 'Fractions'
        }
    
    if lang == 'pt':
        dict_lang = pt
    else:
        dict_lang = en


    #inicio da plotagem-------------------------------------------------------------
    #plotando a absorbancia (obrigatorio)-------------------------
    plt.figure(figsize=(fig_width_cm* 0.3937, fig_height_cm* 0.3937))
    #plt.figure(figsize=(8.27, 11.69)) ->tamanho do pdf
    #plt.figure(figsize=(18,12))

    ax1 = plt.gca()

    #alllegend armazena os dados para a legenda
    alllegend=[]
    absorbance,=plt.plot(df_data[abs_X],df_data[abs_Y],
                         color='r',
                         linestyle='-',
                         linewidth=size_line,
                         label=dict_lang['elu'])

    alllegend.append(absorbance)

    plt.xlabel(f"{dict_lang['elu']} (mL)",size=size_font,fontname=fonte,fontweight=font_weight)
    plt.ylabel(f"{dict_lang['abs']} {comprimento_de_onda}nm ({dict_lang['abs_unit']})",size=size_font ,fontname=fonte,fontweight=font_weight)
    plt.xlim([xmin, xmax])
    plt.ylim([ymin, ymax])
    plt.xticks(np.arange(x_trick_min,xmax, xscale),size=size_values, fontname = fonte,fontweight=font_weight)
    plt.yticks(np.arange(y_trick_min, ymax, yscale),size=size_values, fontname = fonte,fontweight=font_weight)

    #Plotando todos as fracoes do Akta como barras---------------------------------
    if plot_frac == 1:
        #tem que usar o raw pq os volumes de fracao e absorbacia não estao na mesma linha
        fraction_data = df_data_raw[df_data_raw[frac_X].notna()]
        fraction_data = fraction_data[[frac_X, frac_num]]

        if not fraction_data.empty:
            #calculando o volume das frações
            fraction_data['bar_width'] =fraction_data[frac_X].diff()
            fraction_data['bar_width']=fraction_data['bar_width'].shift(-1)
            fraction_data['bar_width']=fraction_data['bar_width'].round(2)

            #A ultima fração fecha o volume (geralmente é a fracao Waste)
            fraction_data.at[fraction_data.index[-1], 'bar_width'] = 0

            #Desconsiderar o calculo quando se trata de mudança pro Waste ou Out 1
            valores_nao_permitidos=['Waste', 'Out 1']
            fraction_data['bar_width'] = np.where(fraction_data[frac_num].isin(valores_nao_permitidos), 0, fraction_data['bar_width'])

            #fraction_data.to_csv('dados.csv',  sep='\t', index=False) 
            fraction_data = fraction_data[(fraction_data[frac_num] != 'Waste') & (fraction_data[frac_num] != 'Out 1')]

            if cfg.only_selected_frac_bars == 0:
                bar=plt.bar(fraction_data[frac_X],deltaY*percBar_high,
                            color='b',
                            label=dict_lang['frac'],
                            width=fraction_data['bar_width']*percBar_width,
                            bottom=ymin,
                            align='edge',
                            alpha = bar_all_inten )
                alllegend.append(bar)

            #destacando algumas frações
                #criando um novo dataframe com as fracoes do gel
            if len(gelFractions) > 0 or fraction_names_aut == 'y':
                gelFractions = parse_selected_fractions(gelFractions)
                df_gel_fractions=pd.DataFrame({"select fractions":gelFractions})

                fractions_X_in = fraction_data[(fraction_data[frac_X] >= xmin) & (fraction_data[frac_X] <= xmax)]
                fractions_X_in = fractions_X_in[(fractions_X_in[frac_num] != 'Waste') & (fractions_X_in[frac_num] != 'Out 1')]

                #Plotando as fracoes que foram para o gel como barras maiores
                if not fractions_X_in.empty:

                    if fraction_names_aut == 'y':
                        merged_fractions = fractions_X_in
                    else:
                        merged_fractions = pd.merge(fractions_X_in,df_gel_fractions , left_on=frac_num, right_on="select fractions", how='inner') 

                                      
                    if not merged_fractions.empty:
                        if cfg.emphasize_selected_frac_bars == 1:
                            plt.bar(merged_fractions[frac_X],deltaY*percBar_high_selec_frac, #merged_fractions[frac_X],deltaY*
                                    color='b',
                                    label=dict_lang['frac'],
                                    width=merged_fractions['bar_width']*percBar_width_selec_frac,
                                    bottom=ymin,
                                    align='edge',
                                    alpha=bar_selct_inten)
#
                #Plotando rotulos para as fracoes que foram para o gel   
                        if plot_frac_names == 1:

                            bar_width_mean = mean_fraction_width(merged_fractions['bar_width'])
                            #bar_width_mean=bar_width_mean*percBar_width

                            fontsize = label_frac_perc*bar_width_mean*500/deltaX
                            if fontsize > size_values:
                               fontsize = size_values

                            sumup=(deltaY/deltaX)*label_frac_bar_dist
                            # 1 pt = 0,03515 cm = 0,0138 inch
                            # 1cm = 0.393701 inch
                            updown=fontsize*label_relative_position_perc*deltaY*0.005

                            label_position_fix=(deltaY*percBar_high_selec_frac + sumup)
                            label_position = label_position_fix
                            label_center = label_perc_center*bar_width_mean/2
                            i = 0
                            for index, row in merged_fractions.iterrows():
                                i=i+1                
                                plt.text(row[frac_X]+label_center,label_position,row[frac_num],
                                         ha='center',
                                         fontsize=fontsize,
                                         fontname = fonte,
                                         weight=font_weight,
                                         color='b')               

                                label_position = label_position_fix + (i % 2)*updown

    #Plotando a curva do gradiente de B------------
    if plot_grad ==1:
        df_data = df_data_raw[(df_data_raw[grad_X] >= xmin) & (df_data_raw[grad_X] <= xmax)]
        #plota o gradiente apenas se em qualquer momento, mesmo fora do range fornecido, o valor Conc B (%) saiu do zero
        yGradMax = df_data_raw[grad_Y].max()

        if yGradMax > 0:
            ax2 = ax1.twinx()
            gradiente, =plt.plot(df_data[grad_X],df_data[grad_Y],
                                 color='y',
                                 linestyle='-',linewidth=size_line,
                                 label=dict_lang['grad'])
            alllegend.append(gradiente)

            plt.ylabel(f"{dict_lang['grad']} (%)",size=size_font ,fontname=fonte,fontweight=font_weight)

            plt.xlim([xmin, xmax ])
            plt.ylim([-1, 101])

            plt.xticks(np.arange(x_trick_min, xmax, xscale),size=size_values, fontname = fonte,fontweight=font_weight)
            plt.yticks(np.arange(0, 101, 10),size=size_values, fontname = fonte,fontweight=font_weight)

        else:
            plot_grad = 0
            print((f"O arquivo {nome_arquivo} possui dados de gradiente que não sairam de 0 %"))

    #plotando a condutividade------------------------------------------
    if plot_cond ==1:
        df_data = df_data_raw[(df_data_raw[cond_X] >= xmin) & (df_data_raw[cond_X] <= xmax)]
        #definindo as escalas para condutividade
        yCondMax = df_data[cond_Y].max()
        yCondMin=df_data[cond_Y].min()

        #se não houver dados de condutância na faixa especificada ele pega o limite dos dados brutos
        if math.isnan(yCondMax):
            yCondMax = df_data_raw[cond_Y].max()
        if math.isnan(yCondMin):
            yCondMin = df_data_raw[cond_Y].min()

        deltaCond=yCondMax-yCondMin
        yCondMax=yCondMax+deltaCond*0.4

        yCondMin=yCondMin-deltaCond*0.02
        yCondMin=round(yCondMin, dec)

        #define se vai arredendar os dados ou não
        if convert_int=='y':
            yCondMin=round_axis_min(yCondMin)

        yCondscl = axis_step(yCondMin, yCondMax, 7)
        ax3 = ax1.twinx()

        #se já houver o plot do grad cria um novo eixo deslocado
        if plot_grad == 1:
            ax3.spines['right'].set_position(('outward', second_y_axes_dist))

        condut, =plt.plot(df_data[cond_X],df_data[cond_Y],
                             color='tab:brown',
                             linestyle='-',
                             linewidth=size_line,
                             label=dict_lang['cond'])
        alllegend.append(condut)
        plt.xticks(np.arange(x_trick_min, xmax, xscale),size=size_values, fontname = fonte,fontweight=font_weight)
        plt.ylabel(f"{dict_lang['cond']} (mS/cm)",size=size_font ,fontname=fonte,fontweight=font_weight)
        # Ticks start at the first multiple of the step, so they are round numbers (0, 10, 20...).
        y_cond_trick_min = math.ceil(yCondMin / yCondscl) * yCondscl
        plt.yticks(np.arange(y_cond_trick_min, yCondMax, yCondscl),size=size_values, fontname = fonte,fontweight=font_weight)
        plt.xlim([xmin, xmax ])
        plt.ylim([yCondMin, yCondMax])


    #Plotando a legenda de tudo que foi plotado-------------
    plt.legend(handles=alllegend,prop={"size":size_font_leg,'family': fonte,'weight':font_weight},frameon=False, ncol = labcol,
                   loc=legend_position)

    #plotando o título no gráfico
    
    plt.title(nome_arquivo, fontdict=fonte_titulo, pad=distancia_titulo, loc='center')
    plt.tight_layout()
      
    # Salva o gráfico como PDF no diretório de destino
    if cfg.plot_pdf:
        caminho_arquivo = os.path.join(diretorio_destino, f'{nome_arquivo}.pdf')
        plt.savefig(caminho_arquivo, format='pdf', bbox_inches='tight', dpi = cfg.plot_resolution)
    
    if cfg.plot_png:
        caminho_arquivo = os.path.join(diretorio_destino, f'{nome_arquivo}.png')
        plt.savefig(caminho_arquivo, format='png', bbox_inches='tight', dpi = cfg.plot_resolution)

    plt.close()
#fim da funcao-------------------------------------------------------------

def  read_files(cfg,diretorio_fonte, diretorio_destino):
    #opções-------------------------------------------------------------------------
   
    
    # Obtém a lista de arquivos no diretório
    lista_arquivos = os.listdir(diretorio_fonte)
    # Itera sobre a lista de arquivos e aplica a função a cada arquivo
    # Returns a list of (file name, error message) for the files that failed.
    failures = []
    for arquivo in lista_arquivos:
        if arquivo.endswith(('.txt', '.asc')):
            caminho_arquivo = os.path.join(diretorio_fonte, arquivo)
            # One bad file must not stop the others.
            try:
                akta_ploting(cfg,caminho_arquivo, diretorio_destino)
            except Exception as error:
                failures.append((arquivo, str(error)))
    return failures

