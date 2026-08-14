"""
Construye el dataset integrado de la Eleccion Nacional 2024 (Uruguay).

Fuentes:
  1. padron_2024_georeferenciado.xlsx  -> plan circuital + coordenadas (generado antes)
  2. totales-generales-por-comision-receptora-de-votos-y-plebiscitos-constitucionales.xlsx
  3. desglose-de-votos.xlsx            -> votos por hoja de votacion y por lema

Salidas (en /root/georef/out/):
  - circuitos_2024.csv        una fila por Departamento + CRV
  - locales_2024.csv          una fila por local de votacion (agregado)
  - desglose_hojas_2024.csv   detalle por hoja de votacion (con depto/circuito/coords)
"""

import os
import re
import unicodedata

import numpy as np
import pandas as pd

BASE = '/root/georef'
OUT = os.path.join(BASE, 'out')
os.makedirs(OUT, exist_ok=True)

F_GEO = os.path.join(BASE, 'padron_2024_georeferenciado.xlsx')
F_TOT = os.path.join(BASE, 'totales-generales-por-comision-receptora-de-votos-y-plebiscitos-constitucionales.xlsx')
F_DES = os.path.join(BASE, 'desglose-de-votos.xlsx')

DEPT_MAP = {
    'MO': 'Montevideo', 'CA': 'Canelones', 'MA': 'Maldonado', 'RO': 'Rocha',
    'TT': 'Treinta y Tres', 'CL': 'Cerro Largo', 'RV': 'Rivera', 'AR': 'Artigas',
    'SA': 'Salto', 'PA': 'Paysandú', 'RN': 'Río Negro', 'SO': 'Soriano',
    'CO': 'Colonia', 'SJ': 'San José', 'FS': 'Flores', 'FD': 'Florida',
    'DU': 'Durazno', 'LA': 'Lavalleja', 'TA': 'Tacuarembó',
}

# Nombre corto y orden de despliegue de cada lema
LEMA_SHORT = {
    'Partido Frente Amplio': 'Frente Amplio',
    'Partido Nacional': 'Partido Nacional',
    'Partido Colorado': 'Partido Colorado',
    'Partido Identidad Soberana': 'Identidad Soberana',
    'Partido Cabildo Abierto': 'Cabildo Abierto',
    'Partido Independiente': 'Partido Independiente',
    'Partido Constitucional Ambientalista': 'Const. Ambientalista',
    'Partido Asamblea Popular': 'Asamblea Popular',
    'Partido Ecologista Radical Intransigente': 'Ecologista Radical',
    'Partido Por Los Cambios Necesarios (PCN)': 'Cambios Necesarios',
    'Partido Avanzar Republicano': 'Avanzar Republicano',
}


def slug(s):
    """Nombre de columna seguro: sin tildes, sin espacios."""
    s = unicodedata.normalize('NFKD', str(s))
    s = ''.join(c for c in s if not unicodedata.combining(c))
    s = re.sub(r'[^0-9A-Za-z]+', '_', s).strip('_')
    return s


def pct(num, den):
    """Porcentaje protegido contra division por cero."""
    num = pd.to_numeric(num, errors='coerce')
    den = pd.to_numeric(den, errors='coerce')
    out = np.where((den > 0) & den.notna(), 100.0 * num / den.replace(0, np.nan), np.nan)
    return np.round(out.astype(float), 2)


# ---------------------------------------------------------------- 1. geo
def load_geo():
    geo = pd.read_excel(F_GEO, sheet_name='Padron')
    geo.columns = [c.strip() for c in geo.columns]

    # El plan circuital tiene una fila por Departamento+Circuito+Serie.
    # Colapsamos a una fila por Departamento+Circuito: el local, las coords y
    # la accesibilidad son identicos dentro del circuito; las series se juntan.
    agg = {
        'Serie': lambda s: ' '.join(sorted(set(s.astype(str)))),
        'Localidad': 'first',
        'Local': 'first',
        'Accesibilidad': 'first',
        'TipoCircuito': 'first',
        'Latitud': 'first',
        'Longitud': 'first',
        'TipoCoincidencia': 'first',
        'Precision': 'first',
        'DireccionEncontrada': 'first',
        'EstadoGeocodificacion': 'first',
    }
    g = geo.groupby(['Departamento', 'NroCircuito'], as_index=False).agg(agg)
    g = g.rename(columns={'Serie': 'Series', 'NroCircuito': 'CRV'})

    # Separar el campo "Local" en nombre del local y direccion
    def split_local(t):
        t = str(t).strip()
        if '-' in t:
            i = t.rfind('-')
            return t[:i].strip(' -'), t[i + 1:].strip(' -')
        return t, ''

    parts = g['Local'].map(split_local)
    g['NombreLocal'] = [p[0] for p in parts]
    g['DireccionLocal'] = [p[1] for p in parts]

    # id estable del local de votacion (para agregar despues)
    g['LocalID'] = (g['Departamento'].astype(str) + '|' +
                    g['Localidad'].astype(str) + '|' +
                    g['Local'].astype(str))
    return g


# ------------------------------------------------------------- 2. totales
def load_totales():
    t = pd.read_excel(F_TOT, sheet_name='Datos')
    t.columns = [c.strip() for c in t.columns]
    t = t.rename(columns={'Serie': 'SeriesEscrutinio'})
    # Circuitos fictos: numeracion >= 9000 o serie terminada en ZZ
    t['CircuitoFicto'] = (t['CRV'] >= 9000) | t['SeriesEscrutinio'].astype(str).str.strip().str.endswith('ZZ')
    return t


# ------------------------------------------------------------ 3. desglose
def load_desglose():
    d = pd.read_excel(F_DES, sheet_name='Datos')
    d.columns = [c.strip() for c in d.columns]
    d['Lema'] = d['Lema'].astype(str).str.strip()
    d['Descripcion1'] = d['Descripcion1'].astype(str).str.strip()
    d = d.rename(columns={'Series': 'SeriesDesglose', 'Descripcion1': 'Hoja'})
    return d


def votos_por_lema(d):
    """Tabla ancha: una columna de votos por lema, a nivel Departamento+CRV.

    Suma HOJA_EN (voto a una hoja) + VOTO_LEMA (sobre con 2+ hojas del mismo lema),
    que es como se compone el total de votos al lema en el escrutinio."""
    g = d.groupby(['Departamento', 'CRV', 'Lema'], as_index=False)['CantidadVotos'].sum()
    w = g.pivot_table(index=['Departamento', 'CRV'], columns='Lema',
                      values='CantidadVotos', fill_value=0).reset_index()
    w.columns.name = None

    ren = {}
    for lema in LEMA_SHORT:
        if lema in w.columns:
            ren[lema] = 'Votos_' + slug(LEMA_SHORT[lema])
    w = w.rename(columns=ren)
    vote_cols = [c for c in w.columns if c.startswith('Votos_')]
    return w, vote_cols


def add_derived(df, vote_cols):
    """Agrega ganador, margen y porcentajes. Opera in-place sobre una copia."""
    df = df.copy()

    df['TotalVotosLemas'] = df[vote_cols].sum(axis=1)

    V = df[vote_cols]
    # Ganador = lema con mas votos. Si el circuito no tiene votos, queda NA.
    idx = V.values.argmax(axis=1)
    top = V.values.max(axis=1)
    df['LemaGanador'] = [vote_cols[i].replace('Votos_', '').replace('_', ' ') for i in idx]
    df.loc[df['TotalVotosLemas'] == 0, 'LemaGanador'] = None

    # Margen sobre el segundo
    srt = np.sort(V.values, axis=1)
    second = srt[:, -2] if V.shape[1] >= 2 else np.zeros(len(df))
    with np.errstate(divide='ignore', invalid='ignore'):
        df['MargenGanadorPct'] = np.round(
            np.where(df['TotalVotosLemas'] > 0,
                     100.0 * (top - second) / df['TotalVotosLemas'].replace(0, np.nan), np.nan), 2)
    df['VotosGanador'] = top

    # Porcentaje de cada lema sobre el total de votos a lemas
    for c in vote_cols:
        df['Pct_' + c.replace('Votos_', '')] = pct(df[c], df['TotalVotosLemas'])

    # Participacion y calidad del voto.
    # Dos medidas, porque un circuito puede recibir votos observados de gente
    # inscripta en otro lado (frecuente en circuitos rurales chicos):
    #   PctParticipacion        = actividad total en la mesa; puede pasar de 100%
    #   PctParticipacionPropios = votos de los propios habilitados; acotado a 100%
    df['PctParticipacion'] = pct(df['TotalVotosEmitidos'], df['TotalHabilitados'])
    df['PctParticipacionPropios'] = pct(df['TotalVotosNoObservados'], df['TotalHabilitados'])
    df['PctEnBlanco'] = pct(df['TotalEnBlanco'], df['TotalVotosEmitidos'])
    df['PctAnulados'] = pct(df['TotalAnulados'], df['TotalVotosEmitidos'])
    df['PctObservados'] = pct(df['TotalVotosObservados'], df['TotalVotosEmitidos'])

    # Plebiscitos: el SI se mide sobre el total de votos emitidos no observados
    base_pleb = df['TotalVotosNoObservados']
    df['PctSiArt11'] = pct(df['SiArt11'], base_pleb)
    df['PctSiArt67'] = pct(df['SiArt67'], base_pleb)

    return df


def main():
    print('Cargando fuentes...')
    geo = load_geo()
    tot = load_totales()
    des = load_desglose()
    print(f'  geo (circuitos con coords): {len(geo)}')
    print(f'  totales (CRV escrutadas):   {len(tot)}')
    print(f'  desglose (filas hoja):      {len(des)}')

    wide, vote_cols = votos_por_lema(des)
    print(f'  lemas detectados: {len(vote_cols)}')

    # --------------------------------------------------- nivel CIRCUITO
    # Base = totales (universo oficial del escrutinio), le pegamos geo y votos.
    circ = tot.merge(geo, on=['Departamento', 'CRV'], how='left') \
              .merge(wide, on=['Departamento', 'CRV'], how='left')
    for c in vote_cols:
        circ[c] = circ[c].fillna(0).astype(int)

    circ = add_derived(circ, vote_cols)
    circ['DepartamentoNombre'] = circ['Departamento'].map(DEPT_MAP)
    circ['TieneCoordenadas'] = circ['Latitud'].notna()

    orden = (['Departamento', 'DepartamentoNombre', 'CRV', 'CircuitoFicto',
              'SeriesEscrutinio', 'Localidad', 'NombreLocal', 'DireccionLocal', 'Local',
              'TipoCircuito', 'Accesibilidad',
              'Latitud', 'Longitud', 'TieneCoordenadas', 'Precision', 'TipoCoincidencia',
              'DireccionEncontrada',
              'TotalHabilitados', 'TotalVotosEmitidos', 'TotalVotosNoObservados',
              'TotalVotosObservados', 'TotalAnulados', 'TotalEnBlanco', 'TotalSoloSi',
              'SiArt11', 'SiArt67',
              'PctParticipacion', 'PctParticipacionPropios', 'PctEnBlanco', 'PctAnulados', 'PctObservados',
              'PctSiArt11', 'PctSiArt67',
              'TotalVotosLemas', 'LemaGanador', 'VotosGanador', 'MargenGanadorPct']
             + vote_cols
             + ['Pct_' + c.replace('Votos_', '') for c in vote_cols]
             + ['LocalID'])
    circ = circ[[c for c in orden if c in circ.columns]]
    circ = circ.sort_values(['Departamento', 'CRV']).reset_index(drop=True)

    # ------------------------------------------------------ nivel LOCAL
    reales = circ[circ['LocalID'].notna()].copy()
    sum_cols = (['TotalHabilitados', 'TotalVotosEmitidos', 'TotalVotosNoObservados',
                 'TotalVotosObservados', 'TotalAnulados', 'TotalEnBlanco', 'TotalSoloSi',
                 'SiArt11', 'SiArt67'] + vote_cols)

    first_cols = ['Departamento', 'DepartamentoNombre', 'Localidad', 'NombreLocal',
                  'DireccionLocal', 'Local', 'Latitud', 'Longitud', 'Precision',
                  'TipoCoincidencia', 'DireccionEncontrada', 'TipoCircuito', 'Accesibilidad']

    agg = {c: 'sum' for c in sum_cols}
    agg.update({c: 'first' for c in first_cols})
    loc = reales.groupby('LocalID', as_index=False).agg(agg)
    loc['CantidadCircuitos'] = reales.groupby('LocalID')['CRV'].nunique().values
    loc['Circuitos'] = reales.groupby('LocalID')['CRV'].apply(
        lambda s: ', '.join(str(x) for x in sorted(s))).values

    loc = add_derived(loc, vote_cols)
    loc['TieneCoordenadas'] = loc['Latitud'].notna()

    orden_loc = (['Departamento', 'DepartamentoNombre', 'Localidad', 'NombreLocal',
                  'DireccionLocal', 'Local', 'CantidadCircuitos', 'Circuitos',
                  'TipoCircuito', 'Accesibilidad',
                  'Latitud', 'Longitud', 'TieneCoordenadas', 'Precision', 'TipoCoincidencia',
                  'DireccionEncontrada',
                  'TotalHabilitados', 'TotalVotosEmitidos', 'TotalVotosNoObservados',
                  'TotalVotosObservados', 'TotalAnulados', 'TotalEnBlanco', 'TotalSoloSi',
                  'SiArt11', 'SiArt67',
                  'PctParticipacion', 'PctParticipacionPropios', 'PctEnBlanco', 'PctAnulados', 'PctObservados',
                  'PctSiArt11', 'PctSiArt67',
                  'TotalVotosLemas', 'LemaGanador', 'VotosGanador', 'MargenGanadorPct']
                 + vote_cols
                 + ['Pct_' + c.replace('Votos_', '') for c in vote_cols]
                 + ['LocalID'])
    loc = loc[[c for c in orden_loc if c in loc.columns]]
    loc = loc.sort_values(['Departamento', 'Localidad', 'NombreLocal']).reset_index(drop=True)

    # ------------------------------------------------ detalle por hoja
    # Se deja liviano a proposito: se une a circuitos_2024 por Departamento+CRV,
    # asi no se repiten nombre de local ni coordenadas en 354 mil filas.
    hojas = des.copy()
    hojas['LemaCorto'] = hojas['Lema'].map(LEMA_SHORT).fillna(hojas['Lema'])
    hojas = hojas[['Departamento', 'CRV', 'SeriesDesglose',
                   'TipoRegistro', 'LemaCorto', 'Hoja', 'CantidadVotos']]

    circ.to_csv(os.path.join(OUT, 'circuitos_2024.csv'), index=False)
    loc.to_csv(os.path.join(OUT, 'locales_2024.csv'), index=False)
    hojas.to_csv(os.path.join(OUT, 'desglose_hojas_2024.csv'), index=False)

    with open(os.path.join(OUT, 'vote_cols.txt'), 'w') as f:
        f.write('\n'.join(vote_cols))

    print()
    print(f'circuitos_2024.csv       {circ.shape}')
    print(f'locales_2024.csv         {loc.shape}')
    print(f'desglose_hojas_2024.csv  {hojas.shape}')
    print()
    print('--- control de totales ---')
    print(f'Habilitados      : {circ["TotalHabilitados"].sum():,}')
    print(f'Votos emitidos   : {circ["TotalVotosEmitidos"].sum():,}')
    print(f'Votos a lemas    : {circ["TotalVotosLemas"].sum():,}')
    print(f'  (desglose orig): {des["CantidadVotos"].sum():,}')
    print(f'Si Art 11        : {circ["SiArt11"].sum():,}')
    print(f'Si Art 67        : {circ["SiArt67"].sum():,}')
    print()
    print('Votos por lema (nacional):')
    for c in vote_cols:
        print(f'  {c.replace("Votos_","").replace("_"," "):24s} {circ[c].sum():>10,}')
    print()
    print('Circuitos sin coordenadas:', int((~circ['TieneCoordenadas']).sum()),
          '(de los cuales fictos:', int(circ.loc[~circ['TieneCoordenadas'], 'CircuitoFicto'].sum()), ')')
    print('Locales:', len(loc), '| con coords:', int(loc['TieneCoordenadas'].sum()))


if __name__ == '__main__':
    main()
