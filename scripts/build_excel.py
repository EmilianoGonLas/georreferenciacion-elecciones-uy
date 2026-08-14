"""Arma el Excel unificado a partir de los CSV de out/."""

import os

import numpy as np
import pandas as pd
from openpyxl import Workbook
from openpyxl.styles import Font, Alignment, PatternFill, Border, Side
from openpyxl.utils import get_column_letter

BASE = '/root/georef'
OUT = os.path.join(BASE, 'out')
XLSX = os.path.join(OUT, 'elecciones_2024_georeferenciado.xlsx')

FONT = 'Arial'
HDR_FILL = PatternFill('solid', fgColor='1F3864')
SUB_FILL = PatternFill('solid', fgColor='D9E2F3')
THIN = Side(style='thin', color='BFBFBF')


def write_sheet(ws, df, freeze='A2', pct_cols=(), int_cols=(), coord_cols=()):
    headers = list(df.columns)
    ws.append(headers)
    for i, h in enumerate(headers, start=1):
        c = ws.cell(row=1, column=i)
        c.font = Font(name=FONT, bold=True, size=10, color='FFFFFF')
        c.fill = HDR_FILL
        c.alignment = Alignment(horizontal='center', vertical='center', wrap_text=True)
        c.border = Border(bottom=THIN)

    # Escribir los datos en bloque (mucho mas rapido que celda por celda)
    values = df.where(pd.notnull(df), None).values.tolist()
    for row in values:
        ws.append([None if (isinstance(v, float) and np.isnan(v)) else v for v in row])

    ws.freeze_panes = freeze
    ws.auto_filter.ref = ws.dimensions
    ws.row_dimensions[1].height = 32

    nrows = ws.max_row
    for i, h in enumerate(headers, start=1):
        letter = get_column_letter(i)
        fmt = None
        if h in pct_cols:
            fmt = '0.0'
        elif h in int_cols:
            fmt = '#,##0'
        elif h in coord_cols:
            fmt = '0.000000'
        if fmt:
            for r in range(2, nrows + 1):
                ws.cell(row=r, column=i).number_format = fmt
        # ancho
        sample = df[h].astype(str).head(300)
        width = max(len(h) * 0.9, sample.str.len().max() if len(sample) else 10)
        ws.column_dimensions[letter].width = float(min(max(width + 2, 9), 42))

    # Fuente Arial en todo el cuerpo
    for row in ws.iter_rows(min_row=2, max_row=nrows, max_col=len(headers)):
        for c in row:
            c.font = Font(name=FONT, size=10)


def build_diccionario(vote_cols):
    filas = [
        ('IDENTIFICACION', '', ''),
        ('Departamento', 'Codigo de departamento de la Corte Electoral (MO, CA, ...)', 'Texto'),
        ('DepartamentoNombre', 'Nombre del departamento', 'Texto'),
        ('CRV', 'Comision Receptora de Votos = numero de circuito. Junto a Departamento es la clave unica.', 'Entero'),
        ('CircuitoFicto', 'VERDADERO si es un circuito ficto creado para escrutar votos observados (CRV >= 9000 o serie terminada en ZZ). No tiene local fisico ni habilitados.', 'Logico'),
        ('SeriesEscrutinio', 'Series de credencial habilitadas en la CRV, segun el archivo de totales', 'Texto'),
        ('Localidad', 'Localidad del circuito segun el plan circuital', 'Texto'),
        ('NombreLocal', 'Nombre del local de votacion (parte previa al guion en el campo original)', 'Texto'),
        ('DireccionLocal', 'Direccion del local de votacion (parte posterior al guion)', 'Texto'),
        ('Local', 'Campo original del plan circuital: nombre + direccion', 'Texto'),
        ('LocalID', 'Identificador del local de votacion. Une la hoja Circuitos con la hoja Locales.', 'Texto'),
        ('CantidadCircuitos', 'Solo hoja Locales: cuantos circuitos funcionaron en ese local', 'Entero'),
        ('Circuitos', 'Solo hoja Locales: lista de numeros de circuito del local', 'Texto'),
        ('TipoCircuito', 'U = urbano, R = rural', 'Texto'),
        ('Accesibilidad', 'S = circuito accesible, N = no accesible', 'Texto'),
        ('', '', ''),
        ('GEORREFERENCIACION', '', ''),
        ('Latitud', 'Latitud en grados decimales, WGS84 (EPSG:4326)', 'Decimal'),
        ('Longitud', 'Longitud en grados decimales, WGS84 (EPSG:4326)', 'Decimal'),
        ('TieneCoordenadas', 'VERDADERO si el local pudo georreferenciarse', 'Logico'),
        ('Precision', 'Calidad de la coordenada: ALTA (esquina o numero de puerta), MEDIA (centro de calle o manzana), BAJA (centro de la localidad), SIN DATO', 'Texto'),
        ('TipoCoincidencia', 'Tipo de resultado devuelto por el geocodificador (ESQUINA, CALLEyPORTAL, CALLE, LOCALIDAD, POI, MANZANAySOLAR)', 'Texto'),
        ('DireccionEncontrada', 'Direccion normalizada que el geocodificador termino usando', 'Texto'),
        ('', '', ''),
        ('TOTALES DEL ESCRUTINIO', '', ''),
        ('TotalHabilitados', 'Personas habilitadas para votar en la CRV', 'Entero'),
        ('TotalVotosEmitidos', 'Votos emitidos en la CRV (incluye observados recibidos de otros circuitos)', 'Entero'),
        ('TotalVotosNoObservados', 'Votos no observados emitidos en la CRV', 'Entero'),
        ('TotalVotosObservados', 'Votos observados emitidos en la CRV (votantes inscriptos en otro circuito)', 'Entero'),
        ('TotalAnulados', 'Sobres cuyas hojas fueron anuladas en su totalidad', 'Entero'),
        ('TotalEnBlanco', 'Sobres en blanco total (sin hojas a la eleccion nacional ni a los plebiscitos)', 'Entero'),
        ('TotalSoloSi', 'Sobres que solo contenian hojas del SI de los plebiscitos', 'Entero'),
        ('SiArt11', 'Votos por el SI a la reforma del Art. 11 (papeleta amarilla, allanamientos nocturnos)', 'Entero'),
        ('SiArt67', 'Votos por el SI a la reforma del Art. 67 (papeleta blanca, seguridad social)', 'Entero'),
        ('', '', ''),
        ('VOTOS POR LEMA', '', ''),
    ]
    for c in vote_cols:
        nombre = c.replace('Votos_', '').replace('_', ' ')
        filas.append((c, f'Votos al lema {nombre} en la eleccion nacional. Suma los registros HOJA_EN (voto a una hoja) y VOTO_LEMA (sobre con dos o mas hojas del mismo lema).', 'Entero'))
    filas += [
        ('TotalVotosLemas', 'Suma de los votos a todos los lemas. Es el total de votos validos a la eleccion nacional.', 'Entero'),
        ('LemaGanador', 'Lema mas votado en el circuito o local', 'Texto'),
        ('VotosGanador', 'Votos del lema ganador', 'Entero'),
        ('MargenGanadorPct', 'Diferencia en puntos porcentuales entre el primero y el segundo lema, sobre TotalVotosLemas', 'Decimal'),
        ('', '', ''),
        ('INDICADORES CALCULADOS (en %)', '', ''),
        ('PctParticipacion', 'TotalVotosEmitidos / TotalHabilitados. Mide la actividad de la mesa. PUEDE SUPERAR 100% en circuitos rurales chicos que reciben muchos votos observados.', 'Decimal'),
        ('PctParticipacionPropios', 'TotalVotosNoObservados / TotalHabilitados. Participacion de los propios habilitados del circuito; siempre menor o igual a 100%. Es la medida recomendada para comparar circuitos.', 'Decimal'),
        ('PctEnBlanco', 'TotalEnBlanco / TotalVotosEmitidos', 'Decimal'),
        ('PctAnulados', 'TotalAnulados / TotalVotosEmitidos', 'Decimal'),
        ('PctObservados', 'TotalVotosObservados / TotalVotosEmitidos', 'Decimal'),
        ('PctSiArt11', 'SiArt11 / TotalVotosNoObservados', 'Decimal'),
        ('PctSiArt67', 'SiArt67 / TotalVotosNoObservados', 'Decimal'),
    ]
    for c in vote_cols:
        nombre = c.replace('Votos_', '').replace('_', ' ')
        filas.append(('Pct_' + c.replace('Votos_', ''), f'Porcentaje del lema {nombre} sobre TotalVotosLemas', 'Decimal'))
    return pd.DataFrame(filas, columns=['Variable', 'Descripcion', 'Tipo'])


def main():
    circ = pd.read_csv(os.path.join(OUT, 'circuitos_2024.csv'))
    loc = pd.read_csv(os.path.join(OUT, 'locales_2024.csv'))
    vote_cols = open(os.path.join(OUT, 'vote_cols.txt')).read().split('\n')
    vote_cols = [c for c in vote_cols if c]

    pct_cols = set([c for c in circ.columns if c.startswith('Pct')])
    int_cols = set([c for c in circ.columns if c.startswith('Votos_')] +
                   ['TotalHabilitados', 'TotalVotosEmitidos', 'TotalVotosNoObservados',
                    'TotalVotosObservados', 'TotalAnulados', 'TotalEnBlanco', 'TotalSoloSi',
                    'SiArt11', 'SiArt67', 'TotalVotosLemas', 'VotosGanador'])
    coord_cols = {'Latitud', 'Longitud'}

    wb = Workbook()

    # ---------------------------------------------------------- Resumen
    ws = wb.active
    ws.title = 'Resumen'
    tot_hab = int(circ['TotalHabilitados'].sum())
    tot_emi = int(circ['TotalVotosEmitidos'].sum())
    tot_lem = int(circ['TotalVotosLemas'].sum())
    tot_nobs = int(circ['TotalVotosNoObservados'].sum())

    bloques = [
        ['Eleccion Nacional Uruguay 2024 - dataset georreferenciado', None, None],
        [None, None, None],
        ['Fuentes', None, None],
        ['Plan circuital 2024 (Corte Electoral)', 'locales de votacion por circuito', None],
        ['Totales generales por CRV y plebiscitos (Corte Electoral)', 'habilitados, emitidos, blancos, anulados, plebiscitos', None],
        ['Desglose de votos (Corte Electoral)', 'votos por hoja de votacion y lema', None],
        ['Coordenadas', 'geocodificador oficial IDE Uruguay (direcciones.ide.uy)', None],
        [None, None, None],
        ['Cobertura', 'Valor', None],
        ['Circuitos escrutados (filas hoja Circuitos)', len(circ), None],
        ['  de los cuales circuitos fictos de votos observados', int(circ['CircuitoFicto'].sum()), None],
        ['  con coordenadas', int(circ['TieneCoordenadas'].sum()), None],
        ['Locales de votacion unicos (filas hoja Locales)', len(loc), None],
        ['  con coordenadas', int(loc['TieneCoordenadas'].sum()), None],
        [None, None, None],
        ['Totales nacionales', 'Votos', '% s/ validos', '% s/ emitidos'],
        ['Habilitados', tot_hab, None, None],
        ['Votos emitidos', tot_emi, None, None],
        ['Votos validos a lemas', tot_lem, None, round(100 * tot_lem / tot_emi, 2)],
    ]
    orden_lemas = circ[vote_cols].sum().sort_values(ascending=False)
    for c, v in orden_lemas.items():
        bloques.append(['  ' + c.replace('Votos_', '').replace('_', ' '), int(v),
                        round(100 * v / tot_lem, 2), round(100 * v / tot_emi, 2)])
    bloques += [
        ['En blanco', int(circ['TotalEnBlanco'].sum()), None, round(100 * circ['TotalEnBlanco'].sum() / tot_emi, 2)],
        ['Anulados', int(circ['TotalAnulados'].sum()), None, round(100 * circ['TotalAnulados'].sum() / tot_emi, 2)],
        [None, None, None, None],
        ['Nota: la prensa suele citar el % sobre votos emitidos; el % sobre validos excluye blancos y anulados.', None, None, None],
        [None, None, None, None],
        ['Plebiscitos (SI sobre votos no observados)', 'Votos SI', '% SI', None],
        ['Art. 11 - allanamientos nocturnos (papeleta amarilla)', int(circ['SiArt11'].sum()), round(100 * circ['SiArt11'].sum() / tot_nobs, 2), None],
        ['Art. 67 - seguridad social (papeleta blanca)', int(circ['SiArt67'].sum()), round(100 * circ['SiArt67'].sum() / tot_nobs, 2), None],
    ]
    for row in bloques:
        ws.append(row)
    ws['A1'].font = Font(name=FONT, bold=True, size=14, color='1F3864')
    for r in range(1, ws.max_row + 1):
        for c in range(1, 5):
            cell = ws.cell(row=r, column=c)
            if cell.font.size != 14:
                cell.font = Font(name=FONT, size=10)
            if c == 2 and isinstance(cell.value, int):
                cell.number_format = '#,##0'
            if c in (3, 4) and isinstance(cell.value, float):
                cell.number_format = '0.00'
    for label_row in (3, 9, 16, len(bloques) - 2):
        for c in range(1, 5):
            cc = ws.cell(row=label_row, column=c)
            cc.font = Font(name=FONT, bold=True, size=10)
            cc.fill = SUB_FILL
    ws.column_dimensions['A'].width = 58
    ws.column_dimensions['B'].width = 16
    ws.column_dimensions['C'].width = 14
    ws.column_dimensions['D'].width = 14

    # -------------------------------------------------------- Circuitos
    ws = wb.create_sheet('Circuitos')
    write_sheet(ws, circ, pct_cols=pct_cols, int_cols=int_cols, coord_cols=coord_cols)

    # ---------------------------------------------------------- Locales
    ws = wb.create_sheet('Locales')
    write_sheet(ws, loc, pct_cols=pct_cols, int_cols=int_cols, coord_cols=coord_cols)

    # ------------------------------------------------------ Diccionario
    ws = wb.create_sheet('Diccionario')
    dic = build_diccionario(vote_cols)
    write_sheet(ws, dic)
    ws.column_dimensions['A'].width = 28
    ws.column_dimensions['B'].width = 95
    ws.column_dimensions['C'].width = 12
    for r in range(2, ws.max_row + 1):
        a = ws.cell(row=r, column=1)
        if a.value and not ws.cell(row=r, column=3).value:
            for c in range(1, 4):
                ws.cell(row=r, column=c).font = Font(name=FONT, bold=True, size=10)
                ws.cell(row=r, column=c).fill = SUB_FILL
        ws.cell(row=r, column=2).alignment = Alignment(wrap_text=True, vertical='top')

    # ------------------------------------------------------ Para revisar
    rev = loc[loc['Precision'].isin(['BAJA (centro de localidad)', 'SIN DATO (no encontrado)'])]
    rev = rev[['Departamento', 'DepartamentoNombre', 'Localidad', 'NombreLocal', 'DireccionLocal',
               'CantidadCircuitos', 'TotalHabilitados', 'Latitud', 'Longitud', 'Precision']]
    rev = rev.sort_values(['Departamento', 'Localidad', 'NombreLocal'])
    ws = wb.create_sheet('Geo para revisar')
    write_sheet(ws, rev, int_cols=int_cols, coord_cols=coord_cols)

    # ------------------------------------------------- Control geografico
    # Salida de qa_geo.py: locales cuya coordenada conviene mirar a mano.
    qa_path = os.path.join(OUT, 'qa_2024.csv')
    if os.path.exists(qa_path):
        qa = pd.read_csv(qa_path)
        ws = wb.create_sheet('Control geografico')
        write_sheet(ws, qa, int_cols=int_cols, coord_cols=coord_cols)

    wb.save(XLSX)
    print('Guardado:', XLSX)
    print('Hojas:', wb.sheetnames)
    print('Circuitos:', circ.shape, '| Locales:', loc.shape, '| Revisar:', rev.shape)


if __name__ == '__main__':
    main()
