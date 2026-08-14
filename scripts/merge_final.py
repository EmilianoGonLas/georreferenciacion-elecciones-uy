import json
import hashlib
import pandas as pd
from openpyxl import Workbook
from openpyxl.styles import Font, Alignment, PatternFill
from openpyxl.utils import get_column_letter

PADRON = '/root/georef/padron_clean.csv'
RESULTS = '/root/georef/geocode_results.jsonl'
OUT = '/root/georef/padron_2024_georeferenciado.xlsx'

FONT_NAME = 'Arial'

PRECISION_MAP = {
    'ESQUINA': 'ALTA (esquina)',
    'CALLEyPORTAL': 'ALTA (número de puerta)',
    'POI': 'ALTA (punto de interés)',
    'MANZANAySOLAR': 'MEDIA (manzana/solar)',
    'CALLE': 'MEDIA (centro de calle)',
    'LOCALIDAD': 'BAJA (centro de localidad)',
    'DEPARTAMENTO': 'MUY BAJA (centro del departamento)',
}


def mkid(departamento, localidad, local):
    key = f"{departamento}|{localidad}|{local}"
    return hashlib.md5(key.encode('utf-8')).hexdigest()[:12]


def load_best_results():
    best = {}
    for line in open(RESULTS, encoding='utf-8'):
        line = line.strip()
        if not line:
            continue
        d = json.loads(line)
        lid = d['loc_id']
        if d.get('status') == 'ok':
            best[lid] = d
        elif lid not in best:
            best[lid] = d
    return best


def main():
    df = pd.read_csv(PADRON, dtype=str)
    df.columns = [c.strip() for c in df.columns]
    for col in ['NroCircuito', 'Desde', 'Hasta']:
        df[col] = pd.to_numeric(df[col])

    best = load_best_results()

    df['loc_id'] = df.apply(lambda r: mkid(r['Departamento'], r['Localidad'], r['Local']), axis=1)

    lats, lngs, tipos, precisiones, direcc_match, rankings, status_l = [], [], [], [], [], [], []
    for lid in df['loc_id']:
        d = best.get(lid)
        if d and d.get('status') == 'ok':
            lats.append(d.get('lat'))
            lngs.append(d.get('lng'))
            tipos.append(d.get('tipo_match'))
            precisiones.append(PRECISION_MAP.get(d.get('tipo_match'), 'MEDIA'))
            direcc_match.append(d.get('direccion_matched'))
            rankings.append(d.get('ranking'))
            status_l.append('OK')
        else:
            lats.append(None)
            lngs.append(None)
            tipos.append(None)
            precisiones.append('SIN DATO (no encontrado)')
            direcc_match.append(None)
            rankings.append(None)
            status_l.append('NO ENCONTRADO')

    df['Latitud'] = lats
    df['Longitud'] = lngs
    df['TipoCoincidencia'] = tipos
    df['Precision'] = precisiones
    df['DireccionEncontrada'] = direcc_match
    df['RankingCoincidencia'] = rankings
    df['EstadoGeocodificacion'] = status_l

    df_out = df.drop(columns=['loc_id'])

    # Sheet 2: unique locales for review (lower precision or not found), one row per local
    uniq = df[['Departamento', 'Localidad', 'Local', 'Latitud', 'Longitud', 'TipoCoincidencia',
               'Precision', 'DireccionEncontrada', 'EstadoGeocodificacion', 'loc_id']].drop_duplicates(subset=['loc_id'])
    circuit_counts = df.groupby('loc_id').size().rename('CantidadCircuitos')
    uniq = uniq.join(circuit_counts, on='loc_id').drop(columns=['loc_id'])
    revisar = uniq[uniq['Precision'].isin(['BAJA (centro de localidad)', 'MUY BAJA (centro del departamento)', 'SIN DATO (no encontrado)'])].copy()
    revisar = revisar.sort_values(['Departamento', 'Localidad'])

    # Sheet 3: all unique locales (reference / for pasting into GIS tools)
    uniq_sorted = uniq.sort_values(['Departamento', 'Localidad', 'Local'])

    wb = Workbook()

    def style_sheet(ws, headers, rows):
        ws.append(headers)
        for c in range(1, len(headers) + 1):
            cell = ws.cell(row=1, column=c)
            cell.font = Font(name=FONT_NAME, bold=True, color='FFFFFF')
            cell.fill = PatternFill('solid', fgColor='305496')
            cell.alignment = Alignment(horizontal='center', vertical='center', wrap_text=True)
        for row in rows:
            ws.append(row)
        for r in range(2, ws.max_row + 1):
            for c in range(1, len(headers) + 1):
                ws.cell(row=r, column=c).font = Font(name=FONT_NAME)
        for c in range(1, len(headers) + 1):
            col_letter = get_column_letter(c)
            maxlen = max([len(str(headers[c - 1]))] + [len(str(row[c - 1])) for row in rows[:500]])
            ws.column_dimensions[col_letter].width = min(max(maxlen + 2, 10), 45)
        ws.freeze_panes = 'A2'
        ws.auto_filter.ref = ws.dimensions

    ws1 = wb.active
    ws1.title = 'Padron'
    headers1 = list(df_out.columns)
    rows1 = df_out.astype(object).where(pd.notnull(df_out), None).values.tolist()
    style_sheet(ws1, headers1, rows1)

    ws2 = wb.create_sheet('Locales unicos')
    headers2 = list(uniq_sorted.columns)
    rows2 = uniq_sorted.astype(object).where(pd.notnull(uniq_sorted), None).values.tolist()
    style_sheet(ws2, headers2, rows2)

    ws3 = wb.create_sheet('Para revisar')
    headers3 = list(revisar.columns)
    rows3 = revisar.astype(object).where(pd.notnull(revisar), None).values.tolist()
    style_sheet(ws3, headers3, rows3)

    wb.save(OUT)

    print('Filas padron:', len(df_out))
    print('Locales unicos:', len(uniq_sorted))
    print('Para revisar:', len(revisar))
    print('Guardado en', OUT)


if __name__ == '__main__':
    main()
