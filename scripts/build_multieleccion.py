"""
Unifica las elecciones nacionales 2014, 2019 y 2024 en un esquema comun.

Resuelve las tres incompatibilidades que tienen las fuentes entre si:

  1. Los nombres de columna y el formato del departamento cambian por anio.
  2. Los lemas cambian de nombre y de conjunto (7 / 11 / 11, union de 15).
  3. El numero de circuito NO es comparable entre elecciones -los circuitos se
     redibujan-, asi que la comparacion entre anios se hace a nivel de LOCAL DE
     VOTACION, con un identificador maestro estable construido a partir de la
     direccion normalizada.

Salidas en out/:
  locales_maestro.csv    un local fisico por fila, con id estable entre anios
  circuitos_todos.csv    una fila por (eleccion, departamento, CRV)
  locales_todos.csv      una fila por (eleccion, local) -- lo que consume la app
  votos_largo.csv        (eleccion, departamento, CRV, lema, votos)
  balotaje_todos.csv     las tres segundas vueltas
"""

import hashlib
import json
import os
import re
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, '/root/georef')
import lemas as LM
from parse_locales import (DEPT_COD, DEPT_NOMBRE, split_local,
                           clave_direccion, clave_nombre, norm_texto)

BASE = '/root/georef'
RAW = os.path.join(BASE, 'raw')
OUT = os.path.join(BASE, 'out')

# Que archivo usa cada anio y en que formato viene
FUENTES = {
    2014: dict(
        plan=os.path.join(RAW, '2014/plan-circuital-2014-OFICIAL.xlsx'),
        plan_fmt='1419',
        totales=os.path.join(RAW, '2014/totales-generales-por-comision-receptora-de-votos.xlsx'),
        desglose=os.path.join(RAW, '2014/desglose-de-votos.xlsx'),
        balotaje=os.path.join(RAW, '2014/balotaje-2014.xlsx'),
        geo=os.path.join(OUT, 'locales_1419_geo.csv'),
        # El plan circuital de 2014 no existe como archivo propio: la Corte
        # Electoral publica el de 2019 en los dos datasets. Ver PLAN_MULTIELECCION.md
        nota_plan='plan 2019 (aproximación)',
    ),
    2019: dict(
        plan=os.path.join(RAW, '2019/plan-circuital 2019.xlsx'),
        plan_fmt='1419',
        totales=os.path.join(RAW, '2019/totales-generales-por-comision-receptora-de-votos.xlsx'),
        desglose=os.path.join(RAW, '2019/desglose-de-votos.xlsx'),
        balotaje=os.path.join(RAW, '2019/modelo-ta_00-balotaje-2019.xlsx'),
        geo=os.path.join(OUT, 'locales_1419_geo.csv'),
        nota_plan='plan oficial 2019',
    ),
    2024: dict(
        plan=os.path.join(RAW, '2024/plan-circuital 2024.xlsx'),
        plan_fmt='2024',
        totales=os.path.join(RAW, '2024/totales-generales-por-comision-receptora-de-votos-y-plebiscitos-constitucionales.xlsx'),
        desglose=os.path.join(RAW, '2024/desglose-de-votos.xlsx'),
        balotaje=os.path.join(RAW, '2024/balotaje-2024.xlsx'),
        geo=os.path.join(OUT, 'locales_2024.csv'),
        nota_plan='plan oficial 2024',
    ),
}

# Nombres de columna equivalentes entre anios
ALIAS_TOTALES = {
    'TotalVotosNOObservados': 'TotalVotosNoObservados',
}
ALIAS_BALOTAJE = {
    'Total_Habilitados': 'TotalHabilitados',
    'Total_Votos_Emitidos': 'TotalVotosEmitidos',
    'Total_Votos_NO_Observados': 'TotalVotosNoObservados',
    'Total_Votos_Observados': 'TotalVotosObservados',
    'Total_Anulados': 'TotalAnulados',
    'Total_EN_Blanco': 'TotalEnBlanco',
}


def h12(*p):
    return hashlib.md5('|'.join(str(x) for x in p).encode('utf-8')).hexdigest()[:12]


def pct(num, den):
    num = pd.to_numeric(num, errors='coerce')
    den = pd.to_numeric(den, errors='coerce')
    out = np.where((den > 0) & den.notna(), 100.0 * num / den.replace(0, np.nan), np.nan)
    return np.round(out.astype(float), 2)


# ------------------------------------------------------------------ plan
def cargar_plan(anio):
    cfg = FUENTES[anio]
    pc = pd.read_excel(cfg['plan'], sheet_name='Datos')
    pc.columns = [c.strip() for c in pc.columns]

    if cfg['plan_fmt'] == '2024':
        pc = pc.rename(columns={'Local': 'LocalRaw'})
        pc['cod'] = pc['Departamento'].astype(str).str.strip()
    else:
        pc = pc.rename(columns={'Direccion': 'LocalRaw'})
        pc['cod'] = pc['Departamento'].astype(str).str.strip().map(DEPT_COD)

    assert pc['cod'].notna().all(), pc.loc[pc['cod'].isna(), 'Departamento'].unique()

    partes = pc['LocalRaw'].map(lambda t: split_local(t, cfg['plan_fmt']))
    pc['NombreLocal'] = [p[0] for p in partes]
    pc['DireccionLocal'] = [p[1] for p in partes]

    agg = {'Serie': lambda s: ' '.join(sorted(set(s.astype(str)))),
           'Localidad': 'first', 'LocalRaw': 'first',
           'NombreLocal': 'first', 'DireccionLocal': 'first',
           'TipoCircuito': 'first'}
    if 'Accesibilidad' in pc.columns:
        agg['Accesibilidad'] = 'first'

    g = (pc.groupby(['cod', 'NroCircuito'], as_index=False).agg(agg)
           .rename(columns={'cod': 'Departamento', 'NroCircuito': 'CRV',
                            'Serie': 'SeriesPlan'}))
    if 'Accesibilidad' not in g.columns:
        g['Accesibilidad'] = None

    g['LocalKeyAnio'] = [h12(d, l, r) for d, l, r in
                         zip(g['Departamento'], g['Localidad'], g['LocalRaw'])]
    g['k_dir'] = [clave_direccion(d, l, x) for d, l, x in
                  zip(g['Departamento'], g['Localidad'], g['DireccionLocal'])]
    g['k_nom'] = [clave_nombre(d, l, x) for d, l, x in
                  zip(g['Departamento'], g['Localidad'], g['NombreLocal'])]
    g['Eleccion'] = anio
    g['FuentePlanCircuital'] = cfg['nota_plan']
    return g


# --------------------------------------------------------------- totales
def cargar_totales(anio):
    t = pd.read_excel(FUENTES[anio]['totales'], sheet_name='Datos')
    t.columns = [c.strip() for c in t.columns]
    t = t.rename(columns=ALIAS_TOTALES).rename(columns={'Serie': 'SeriesEscrutinio'})
    for c in ['SiArt11', 'SiArt67']:
        if c not in t.columns:
            t[c] = np.nan
    t['CircuitoFicto'] = ((t['CRV'] >= 9000) |
                          t['SeriesEscrutinio'].astype(str).str.strip().str.endswith('ZZ'))
    t['Eleccion'] = anio
    return t


# -------------------------------------------------------------- desglose
def cargar_votos(anio):
    d = pd.read_excel(FUENTES[anio]['desglose'], sheet_name='Datos')
    d.columns = [c.strip() for c in d.columns]
    d['Lema'] = d['Lema'].astype(str).str.strip().map(LM.canonico)
    g = (d.groupby(['Departamento', 'CRV', 'Lema'], as_index=False)['CantidadVotos']
           .sum().rename(columns={'CantidadVotos': 'Votos'}))
    g['Eleccion'] = anio
    return g


# -------------------------------------------------------------- balotaje
def cargar_balotaje(anio):
    b = pd.read_excel(FUENTES[anio]['balotaje'], sheet_name='Datos')
    b.columns = [c.strip() for c in b.columns]
    b = b.rename(columns=ALIAS_BALOTAJE).rename(columns={'Serie': 'SeriesEscrutinio'})
    filas = []
    for col, (candidato, lema) in LM.BALOTAJE[anio].items():
        if col not in b.columns:
            continue
        sub = b[['Departamento', 'CRV', 'TotalHabilitados', 'TotalVotosEmitidos',
                 'TotalVotosNoObservados', 'TotalVotosObservados',
                 'TotalAnulados', 'TotalEnBlanco', col]].copy()
        sub = sub.rename(columns={col: 'Votos'})
        sub['Candidatura'] = candidato
        sub['Lema'] = lema
        filas.append(sub)
    out = pd.concat(filas, ignore_index=True)
    out['Eleccion'] = anio
    return out


# ------------------------------------------------- locales maestro
def construir_maestro(planes):
    """Agrupa los locales de los tres anios en locales fisicos unicos.

    Dos entradas son el mismo local si comparten la direccion normalizada
    (criterio principal: el nombre del edificio cambia entre elecciones pero la
    direccion no) o, cuando no hay direccion, el nombre normalizado dentro de la
    misma localidad.
    """
    todos = pd.concat(planes, ignore_index=True)
    # Una fila por (eleccion, local): 2014 y 2019 comparten el mismo plan
    # circuital, asi que sus locales tienen la misma LocalKeyAnio. Hay que
    # conservar las dos filas para no perder en que elecciones aparece.
    u = todos.drop_duplicates(['Eleccion', 'LocalKeyAnio'])[
        ['Eleccion', 'Departamento', 'Localidad', 'LocalRaw', 'NombreLocal',
         'DireccionLocal', 'LocalKeyAnio', 'k_dir', 'k_nom']].copy()

    # ---- que claves son confiables para fusionar --------------------------
    # Ninguna de las dos sirve sola:
    #   * la direccion sobre-fusiona cuando es una calle sin numero ("AMERICO
    #     CAORSI S/N"), donde conviven el liceo, el jardin y dos salones;
    #   * el nombre sobre-fusiona las cadenas: la Iglesia de Jesucristo de los
    #     Santos de los Ultimos Dias tiene 25 capillas en Montevideo, todas con
    #     el mismo nombre y distinta direccion.
    # Se usa cada clave solo cuando discrimina de verdad.
    uni = u.drop_duplicates('LocalKeyAnio').copy()

    def es_direccion_fuerte(k):
        """Una direccion sirve si tiene numero de puerta o esquina."""
        if not isinstance(k, str) or not k:
            return False
        cuerpo = k.split('|')[-1]
        return bool(re.search(r'\d', cuerpo)) or ' ESQ' in cuerpo

    uni['_dir_ok'] = uni['k_dir'].map(es_direccion_fuerte)

    # una direccion que aloja mas de 2 nombres distintos no identifica edificio
    nombres_por_dir = (uni[uni['_dir_ok']].groupby('k_dir')['k_nom'].nunique())
    dirs_ambiguas = set(nombres_por_dir[nombres_por_dir > 2].index)
    uni.loc[uni['k_dir'].isin(dirs_ambiguas), '_dir_ok'] = False

    # un nombre que aparece en mas de 2 direcciones distintas es una cadena
    dirs_por_nombre = (uni[uni['_dir_ok']].groupby('k_nom')['k_dir'].nunique())
    nombres_ambiguos = set(dirs_por_nombre[dirs_por_nombre > 2].index)
    uni['_nom_ok'] = uni['k_nom'].map(
        lambda k: isinstance(k, str) and bool(k) and k not in nombres_ambiguos)

    print(f'  direcciones descartadas por ambiguas: {len(dirs_ambiguas)}')
    print(f'  nombres descartados por ser cadena  : {len(nombres_ambiguos)}')

    # union-find sobre las claves confiables
    padre = {}

    def find(x):
        padre.setdefault(x, x)
        while padre[x] != x:
            padre[x] = padre[padre[x]]
            x = padre[x]
        return x

    def union(a, b):
        ra, rb = find(a), find(b)
        if ra != rb:
            padre[ra] = rb

    for _, r in uni.iterrows():
        nodo = 'L:' + r['LocalKeyAnio']
        find(nodo)
        # La direccion manda: el nombre del edificio cambia entre elecciones.
        # El nombre solo se usa para enlazar cuando la direccion no discrimina.
        if r['_dir_ok']:
            union(nodo, 'D:' + r['k_dir'])
            if r['_nom_ok']:
                union(nodo, 'N:' + r['k_nom'])
        elif r['_nom_ok']:
            union(nodo, 'N:' + r['k_nom'])

    u['_raiz'] = ['L:' + k for k in u['LocalKeyAnio']]
    u['_raiz'] = u['_raiz'].map(find)
    u['LocalMaestroID'] = [h12(x) for x in u['_raiz']]

    # Datos de referencia del local maestro: se toma la version mas reciente
    ref = (u.sort_values('Eleccion', ascending=False)
             .drop_duplicates('LocalMaestroID')
             [['LocalMaestroID', 'Departamento', 'Localidad', 'NombreLocal',
               'DireccionLocal']])
    ref['DepartamentoNombre'] = ref['Departamento'].map(DEPT_NOMBRE)

    presencia = (u.groupby('LocalMaestroID')['Eleccion']
                   .apply(lambda s: ', '.join(str(x) for x in sorted(set(s))))
                   .rename('EleccionesPresente'))
    nelec = (u.groupby('LocalMaestroID')['Eleccion'].nunique()
               .rename('CantidadElecciones'))
    ref = ref.join(presencia, on='LocalMaestroID').join(nelec, on='LocalMaestroID')

    mapa = (u.drop_duplicates('LocalKeyAnio')
              .set_index('LocalKeyAnio')['LocalMaestroID'].to_dict())
    return ref.reset_index(drop=True), mapa


def main():
    print('cargando planes circuitales...')
    planes = {a: cargar_plan(a) for a in FUENTES}
    for a, p in planes.items():
        print(f'  {a}: {len(p)} circuitos, {p["LocalKeyAnio"].nunique()} locales')

    maestro, mapa = construir_maestro(list(planes.values()))
    print(f'\nlocales maestro (fisicos, unicos entre anios): {len(maestro)}')
    print(maestro['CantidadElecciones'].value_counts().sort_index().rename(
        'locales por cantidad de elecciones en que aparecen').to_string())

    maestro.to_csv(os.path.join(OUT, 'locales_maestro.csv'), index=False)
    with open(os.path.join(OUT, 'mapa_local_maestro.json'), 'w') as f:
        json.dump(mapa, f)
    print(f'\nguardado locales_maestro.csv y mapa_local_maestro.json')

    # Formato largo de votos: sirve para analisis y para armar el ancho despues
    print('\ncargando desgloses de votos...')
    votos = pd.concat([cargar_votos(a) for a in FUENTES], ignore_index=True)
    votos.to_csv(os.path.join(OUT, 'votos_largo.csv'), index=False)
    print(f'  votos_largo.csv: {votos.shape}')
    print(votos.groupby('Eleccion')['Votos'].sum().to_string())

    print('\ncargando balotajes...')
    balo = pd.concat([cargar_balotaje(a) for a in FUENTES], ignore_index=True)
    balo.to_csv(os.path.join(OUT, 'balotaje_todos.csv'), index=False)
    print(f'  balotaje_todos.csv: {balo.shape}')
    print(balo.groupby(['Eleccion', 'Candidatura'])['Votos'].sum().to_string())

    # ---------------------------------------------------- nivel circuito
    print('\narmando circuitos_todos...')
    vote_cols = [LM.col_votos(l) for l in LM.TODOS]
    circ_anios = []
    for a in FUENTES:
        tot = cargar_totales(a)
        plan = planes[a][['Departamento', 'CRV', 'Localidad', 'LocalRaw',
                          'NombreLocal', 'DireccionLocal', 'TipoCircuito',
                          'Accesibilidad', 'LocalKeyAnio', 'FuentePlanCircuital']]
        w = (votos[votos['Eleccion'] == a]
             .pivot_table(index=['Departamento', 'CRV'], columns='Lema',
                          values='Votos', fill_value=0).reset_index())
        w.columns.name = None
        w = w.rename(columns={l: LM.col_votos(l) for l in LM.TODOS})

        c = tot.merge(plan, on=['Departamento', 'CRV'], how='left') \
               .merge(w, on=['Departamento', 'CRV'], how='left')
        for vc in vote_cols:
            if vc not in c.columns:
                c[vc] = 0
            c[vc] = c[vc].fillna(0).astype(int)

        c['LocalMaestroID'] = c['LocalKeyAnio'].map(mapa)
        c['DepartamentoNombre'] = c['Departamento'].map(DEPT_NOMBRE)
        circ_anios.append(c)

    circ = pd.concat(circ_anios, ignore_index=True)
    circ = agregar_derivadas(circ, vote_cols)

    # coordenadas: 2024 tiene su tabla, 2014/2019 comparten la suya
    geo24 = pd.read_csv(FUENTES[2024]['geo'])
    geo24['_k'] = [h12(d, l, r) for d, l, r in
                   zip(geo24['Departamento'], geo24['Localidad'], geo24['Local'])]
    geo1419 = pd.read_csv(FUENTES[2019]['geo'])
    geo1419['_k'] = geo1419['LocalID']

    cols_geo = ['Latitud', 'Longitud', 'Precision', 'TipoCoincidencia']
    coord = pd.concat([geo24[['_k'] + cols_geo], geo1419[['_k'] + cols_geo]],
                      ignore_index=True).drop_duplicates('_k').set_index('_k')
    for cg in cols_geo:
        circ[cg] = circ['LocalKeyAnio'].map(coord[cg])
    circ['TieneCoordenadas'] = circ['Latitud'].notna()

    orden = (['Eleccion', 'Departamento', 'DepartamentoNombre', 'CRV', 'CircuitoFicto',
              'SeriesEscrutinio', 'Localidad', 'NombreLocal', 'DireccionLocal', 'LocalRaw',
              'TipoCircuito', 'Accesibilidad', 'FuentePlanCircuital',
              'LocalKeyAnio', 'LocalMaestroID',
              'Latitud', 'Longitud', 'TieneCoordenadas', 'Precision', 'TipoCoincidencia',
              'TotalHabilitados', 'TotalVotosEmitidos', 'TotalVotosNoObservados',
              'TotalVotosObservados', 'TotalAnulados', 'TotalEnBlanco', 'TotalSoloSi',
              'SiArt11', 'SiArt67',
              'PctParticipacion', 'PctParticipacionPropios', 'PctEnBlanco', 'PctAnulados',
              'PctObservados', 'PctSiArt11', 'PctSiArt67',
              'TotalVotosLemas', 'LemaGanador', 'VotosGanador', 'MargenGanadorPct']
             + vote_cols + ['Pct_' + c.replace('Votos_', '') for c in vote_cols])
    circ = circ[[c for c in orden if c in circ.columns]]
    circ = circ.sort_values(['Eleccion', 'Departamento', 'CRV']).reset_index(drop=True)
    circ.to_csv(os.path.join(OUT, 'circuitos_todos.csv'), index=False)
    print(f'  circuitos_todos.csv: {circ.shape}')

    # ------------------------------------------------------- nivel local
    print('\narmando locales_todos...')
    suma = (['TotalHabilitados', 'TotalVotosEmitidos', 'TotalVotosNoObservados',
             'TotalVotosObservados', 'TotalAnulados', 'TotalEnBlanco', 'TotalSoloSi',
             'SiArt11', 'SiArt67'] + vote_cols)
    primero = ['Departamento', 'DepartamentoNombre', 'Localidad', 'NombreLocal',
               'DireccionLocal', 'LocalRaw', 'TipoCircuito', 'Accesibilidad',
               'Latitud', 'Longitud', 'Precision', 'TipoCoincidencia',
               'LocalMaestroID', 'FuentePlanCircuital']
    reales = circ[circ['LocalKeyAnio'].notna()].copy()
    agg = {c: 'sum' for c in suma}
    agg.update({c: 'first' for c in primero})
    loc = reales.groupby(['Eleccion', 'LocalKeyAnio'], as_index=False).agg(agg)
    loc['CantidadCircuitos'] = (reales.groupby(['Eleccion', 'LocalKeyAnio'])['CRV']
                                .nunique().values)
    loc = agregar_derivadas(loc, vote_cols)
    loc['TieneCoordenadas'] = loc['Latitud'].notna()
    loc.to_csv(os.path.join(OUT, 'locales_todos.csv'), index=False)
    print(f'  locales_todos.csv: {loc.shape}')
    print(loc.groupby('Eleccion').size().rename('locales por eleccion').to_string())

    print('\n--- control: votos por lema y eleccion ---')
    tot_lema = circ.groupby('Eleccion')[vote_cols].sum()
    tot_lema = tot_lema.loc[:, (tot_lema != 0).any()]
    print(tot_lema.T.to_string())


def agregar_derivadas(df, vote_cols):
    df = df.copy()
    df['TotalVotosLemas'] = df[vote_cols].sum(axis=1)
    V = df[vote_cols]
    idx = V.values.argmax(axis=1)
    top = V.values.max(axis=1)
    df['LemaGanador'] = [vote_cols[i].replace('Votos_', '').replace('_', ' ') for i in idx]
    df.loc[df['TotalVotosLemas'] == 0, 'LemaGanador'] = None
    srt = np.sort(V.values, axis=1)
    segundo = srt[:, -2] if V.shape[1] >= 2 else np.zeros(len(df))
    with np.errstate(divide='ignore', invalid='ignore'):
        df['MargenGanadorPct'] = np.round(np.where(
            df['TotalVotosLemas'] > 0,
            100.0 * (top - segundo) / df['TotalVotosLemas'].replace(0, np.nan), np.nan), 2)
    df['VotosGanador'] = top
    for c in vote_cols:
        df['Pct_' + c.replace('Votos_', '')] = pct(df[c], df['TotalVotosLemas'])
    df['PctParticipacion'] = pct(df['TotalVotosEmitidos'], df['TotalHabilitados'])
    df['PctParticipacionPropios'] = pct(df['TotalVotosNoObservados'], df['TotalHabilitados'])
    df['PctEnBlanco'] = pct(df['TotalEnBlanco'], df['TotalVotosEmitidos'])
    df['PctAnulados'] = pct(df['TotalAnulados'], df['TotalVotosEmitidos'])
    df['PctObservados'] = pct(df['TotalVotosObservados'], df['TotalVotosEmitidos'])
    df['PctSiArt11'] = pct(df['SiArt11'], df['TotalVotosNoObservados'])
    df['PctSiArt67'] = pct(df['SiArt67'], df['TotalVotosNoObservados'])
    return df


if __name__ == '__main__':
    main()
