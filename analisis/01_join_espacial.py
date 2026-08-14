"""
Cruce espacial entre locales de votacion y seccionales policiales, y agregacion
de delitos en la ventana de 12 meses previa a cada eleccion.

Decisiones (acordadas con el usuario):
  - Ventana de delitos: exactamente los 12 meses anteriores al dia de la eleccion.
  - Denominador de la tasa: habilitados a votar de los circuitos de esa seccional.
  - Unidad espacial: el local de votacion es un punto; se asigna a la seccional
    que lo contiene (point-in-polygon).

Salidas en crimen/out/:
  locales_seccional.csv    cada local con su seccional asignada
  delitos_seccional.csv    delitos por seccional y ventana electoral
  seccional_panel.csv      panel seccional x eleccion con voto y delito
"""

import os
import re
import sys
import unicodedata

import geopandas as gpd
import numpy as np
import pandas as pd

BASE = '/root/georef'
OUT = os.path.join(BASE, 'crimen', 'out')
os.makedirs(OUT, exist_ok=True)

SHP = '/mnt/user-data/uploads/Descargas/seccionales_shp/seccionalespoliciales-shp/SeccionalesPoliciales.shp'
DELITOS = '/tmp/otros.csv'          # identico al de Descargas (mismo tamanio exacto)
HOMICIDIOS = '/mnt/user-data/uploads/Descargas/homicidios_dolosos_consumados.xlsx'

CRS_METRICO = 32721      # SIRGAS 2000 / UTM 21S, para areas y distancias
CRS_GEO = 4326

# Dia de cada eleccion nacional (primera vuelta)
ELECCIONES = {2014: '2014-10-26', 2019: '2019-10-27', 2024: '2024-10-27'}

# El shapefile trae TACUEREMBO mal escrito
FIX_DEPTO_SHP = {'TACUEREMBO': 'TACUAREMBO'}

COD_A_NOMBRE = {
    'MO': 'MONTEVIDEO', 'CA': 'CANELONES', 'MA': 'MALDONADO', 'RO': 'ROCHA',
    'TT': 'TREINTA Y TRES', 'CL': 'CERRO LARGO', 'RV': 'RIVERA', 'AR': 'ARTIGAS',
    'SA': 'SALTO', 'PA': 'PAYSANDU', 'RN': 'RIO NEGRO', 'SO': 'SORIANO',
    'CO': 'COLONIA', 'SJ': 'SAN JOSE', 'FS': 'FLORES', 'FD': 'FLORIDA',
    'DU': 'DURAZNO', 'LA': 'LAVALLEJA', 'TA': 'TACUAREMBO',
}


def norm(s):
    s = unicodedata.normalize('NFKD', str(s)).upper()
    s = ''.join(c for c in s if not unicodedata.combining(c))
    return re.sub(r'\s+', ' ', s).strip()


# --------------------------------------------------------------- seccionales
def cargar_seccionales():
    g = gpd.read_file(SHP)
    g['DEPARTAMEN'] = g['DEPARTAMEN'].map(norm).replace(FIX_DEPTO_SHP)
    g['SECCION'] = pd.to_numeric(g['SECCION'], errors='coerce').astype('Int64')
    g['sec_id'] = g['DEPARTAMEN'] + '|' + g['SECCION'].astype(str)
    g = g.to_crs(CRS_METRICO)
    g['area_km2'] = (g.geometry.area / 1e6).round(2)
    return g[['sec_id', 'DEPARTAMEN', 'SECCION', 'NOMBRE_1', 'CODIGOSECC',
              'area_km2', 'geometry']]


# ------------------------------------------------------------------ locales
def cargar_locales():
    l = pd.read_csv(os.path.join(BASE, 'out', 'locales_todos.csv'))
    l = l[l['TieneCoordenadas']].copy()
    l['DeptoNombre'] = l['Departamento'].map(COD_A_NOMBRE)
    g = gpd.GeoDataFrame(
        l, geometry=gpd.points_from_xy(l['Longitud'], l['Latitud']),
        crs=CRS_GEO).to_crs(CRS_METRICO)
    return g


def asignar_seccional(locales, secc):
    j = gpd.sjoin(locales, secc[['sec_id', 'DEPARTAMEN', 'SECCION', 'NOMBRE_1',
                                 'geometry']],
                  how='left', predicate='within')
    j = j.drop(columns='index_right')

    sin = j['sec_id'].isna()
    print(f'  locales sin seccional por contencion: {int(sin.sum())} de {len(j)}')
    if sin.any():
        # Los que caen fuera de todo poligono (costa, espejos de agua: la capa
        # oficial no cubre esas zonas) se asignan a la seccional mas cercana
        # DENTRO de su propio departamento, para no cruzar limites.
        secc_idx = secc.set_index('sec_id')
        for i in j.index[sin]:
            dep = j.at[i, 'DeptoNombre']
            cand = secc[secc['DEPARTAMEN'] == dep]
            if not len(cand):
                continue
            d = cand.geometry.distance(j.at[i, 'geometry'])
            k = d.idxmin()
            j.at[i, 'sec_id'] = cand.at[k, 'sec_id']
            j.at[i, 'DEPARTAMEN'] = cand.at[k, 'DEPARTAMEN']
            j.at[i, 'SECCION'] = cand.at[k, 'SECCION']
            j.at[i, 'NOMBRE_1'] = cand.at[k, 'NOMBRE_1']
            j.at[i, 'dist_a_seccional_m'] = round(float(d.min()), 1)
        print(f'  reasignados a la seccional mas cercana del mismo depto: '
              f'{int(sin.sum())}')

    # control: la seccional asignada tiene que ser del mismo departamento
    mal = j['DEPARTAMEN'].notna() & (j['DEPARTAMEN'] != j['DeptoNombre'])
    print(f'  ALERTA seccional de otro departamento: {int(mal.sum())}')
    return j


# ------------------------------------------------------------------ delitos
def cargar_delitos():
    d = pd.read_csv(DELITOS, sep=';', encoding='utf-8-sig', low_memory=False,
                    usecols=['DELITO', 'TENTATIVA', 'FECHA', 'DEPTO', 'JURISDICCION'])
    d['FECHA'] = pd.to_datetime(d['FECHA'], format='%d.%m.%Y', errors='coerce')
    d['DEPTO'] = d['DEPTO'].map(norm)
    d['sec_num'] = d['JURISDICCION'].astype(str).str.extract(r'SECCIONAL\s+(\d+)')[0]
    d['sec_id'] = d['DEPTO'] + '|' + d['sec_num']
    d.loc[d['sec_num'].isna(), 'sec_id'] = np.nan
    return d


def cargar_homicidios():
    h = pd.read_excel(HOMICIDIOS)
    h.columns = [c.strip().upper() for c in h.columns]
    col_fecha = 'FECHA'
    col_dep = 'DEPARTAMENTO' if 'DEPARTAMENTO' in h.columns else 'DEPTO'
    h[col_fecha] = pd.to_datetime(h[col_fecha], format='%d.%m.%Y', errors='coerce')
    if h[col_fecha].isna().all():
        h[col_fecha] = pd.to_datetime(h[col_fecha], errors='coerce')
    h['DEPTO'] = h[col_dep].map(norm)
    h['sec_num'] = h['JURISDICCION'].astype(str).str.extract(r'SECCIONAL\s+(\d+)')[0]
    h['sec_id'] = h['DEPTO'] + '|' + h['sec_num']
    h.loc[h['sec_num'].isna(), 'sec_id'] = np.nan
    h['DELITO'] = 'HOMICIDIO'
    h = h.rename(columns={col_fecha: 'FECHA'})
    return h[['DELITO', 'FECHA', 'DEPTO', 'sec_id']]


def agregar_por_ventana(d, h):
    """Delitos por seccional en los 12 meses previos a cada eleccion."""
    partes = []
    for anio, dia in ELECCIONES.items():
        fin = pd.Timestamp(dia)
        ini = fin - pd.DateOffset(years=1) + pd.Timedelta(days=1)
        for df in (d, h):
            v = df[(df['FECHA'] >= ini) & (df['FECHA'] <= fin) & df['sec_id'].notna()]
            g = (v.groupby(['sec_id', 'DELITO']).size()
                   .rename('eventos').reset_index())
            g['Eleccion'] = anio
            g['ventana_ini'] = ini.date()
            g['ventana_fin'] = fin.date()
            partes.append(g)
        print(f'  {anio}: ventana {ini.date()} a {fin.date()}')
    return pd.concat(partes, ignore_index=True)


def main():
    print('cargando seccionales...')
    secc = cargar_seccionales()
    print(f'  {len(secc)} seccionales, CRS {secc.crs}')

    print('\ncargando locales de votacion...')
    loc = cargar_locales()
    print(f'  {len(loc)} locales-eleccion con coordenadas')

    print('\nasignando seccional a cada local...')
    j = asignar_seccional(loc, secc)
    cols = ['Eleccion', 'Departamento', 'DeptoNombre', 'Localidad', 'NombreLocal',
            'LocalKeyAnio', 'LocalMaestroID', 'Latitud', 'Longitud', 'Precision',
            'sec_id', 'SECCION', 'NOMBRE_1', 'TotalHabilitados', 'TotalVotosEmitidos',
            'TotalVotosLemas']
    vote_cols = [c for c in j.columns if c.startswith('Votos_')]
    salida = pd.DataFrame(j[[c for c in cols if c in j.columns] + vote_cols])
    salida.to_csv(os.path.join(OUT, 'locales_seccional.csv'), index=False)
    print(f'  guardado locales_seccional.csv {salida.shape}')
    print(f'  seccionales con al menos un local: {salida["sec_id"].nunique()} de {len(secc)}')

    print('\ncargando delitos...')
    d = cargar_delitos()
    print(f'  {len(d):,} denuncias, {d["FECHA"].min().date()} a {d["FECHA"].max().date()}')
    h = cargar_homicidios()
    print(f'  {len(h):,} homicidios, {h["FECHA"].min().date()} a {h["FECHA"].max().date()}')

    print('\nagregando por ventana electoral...')
    agg = agregar_por_ventana(d, h)
    agg.to_csv(os.path.join(OUT, 'delitos_seccional.csv'), index=False)
    print(f'  guardado delitos_seccional.csv {agg.shape}')
    print(agg.groupby(['Eleccion', 'DELITO'])['eventos'].sum().unstack().to_string())

    # control del cruce de claves
    sec_delito = set(agg['sec_id'])
    sec_geo = set(secc['sec_id'])
    print(f'\nclaves de seccional:')
    print(f'  en delitos pero no en la capa: {len(sec_delito - sec_geo)} '
          f'{sorted(sec_delito - sec_geo)[:6]}')
    print(f'  en la capa pero sin delitos  : {len(sec_geo - sec_delito)}')


if __name__ == '__main__':
    main()
