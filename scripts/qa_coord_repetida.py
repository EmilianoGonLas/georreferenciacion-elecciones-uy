"""
Detecta coordenadas espurias: puntos a los que el geocodificador manda muchas
direcciones que no tienen nada que ver entre si, y ademas las devuelve con
precision alta.

Es un modo de falla distinto a los que miran distancia: el punto puede estar
perfectamente dentro de su departamento y de su localidad -asi que ningun
control de distancia lo marca- pero ser igualmente falso, porque el servicio
devolvio una geometria por defecto en vez de la del portal buscado.

El sintoma es la concentracion: 121 direcciones distintas de Montevideo
(Av. Millan, Av. Belloni, Camino Carlos Lopez, Av. Agraciada...) resolviendo
todas al mismo punto, cada una etiquetada como "ALTA (numero de puerta)".

Criterio: se cuentan los NOMBRES DE CALLE distintos que caen en cada coordenada.
Que varias direcciones compartan punto es normal -un centro de calle lo comparten
todos los portales de esa calle, y un mismo edificio puede alojar varios locales-,
pero que lo compartan calles con nombres diferentes y con precision de portal o
esquina, no.
"""

import os
import re
import sys
import unicodedata

import pandas as pd

sys.path.insert(0, '/root/georef')

BASE = '/root/georef'
OUT = os.path.join(BASE, 'out')

# a partir de cuantas calles distintas en un mismo punto se considera espurio
UMBRAL_CALLES = 3


def calle_de(direccion):
    """Nombre de la via, sin numero de puerta ni la parte del 'esquina'."""
    if not isinstance(direccion, str) or not direccion.strip():
        return None
    d = unicodedata.normalize('NFKD', direccion.upper())
    d = ''.join(c for c in d if not unicodedata.combining(c))
    d = re.split(r'\bESQ\b|\bESQUINA\b|\bY\b(?=\s)', d)[0]
    d = re.sub(r'\bN[°º]?\s*\d+', ' ', d)      # "N° 784"
    d = re.sub(r'\d+', ' ', d)                  # numeros sueltos
    d = re.sub(r'\bS/?N\b', ' ', d)
    d = re.sub(r'[^A-Z ]+', ' ', d)
    d = re.sub(r'\s+', ' ', d).strip()
    return d or None


def analizar(df):
    d = df[df['Latitud'].notna()].copy()
    d['coord'] = (d['Latitud'].round(6).astype(str) + ',' +
                  d['Longitud'].round(6).astype(str))
    d['calle'] = d['DireccionLocal'].map(calle_de)

    fino = d[d['Precision'].astype(str).str.startswith(('ALTA', 'MEDIA'))]
    g = (fino.dropna(subset=['calle'])
             .groupby('coord')['calle'].nunique().rename('calles_distintas'))
    sospechosas = set(g[g >= UMBRAL_CALLES].index)

    d['CoordSospechosa'] = d['coord'].isin(sospechosas)
    d['CallesEnEsePunto'] = d['coord'].map(g)
    return d, g[g >= UMBRAL_CALLES].sort_values(ascending=False)


def main():
    loc = pd.read_csv(os.path.join(OUT, 'locales_todos.csv'))
    d, ranking = analizar(loc)

    afect = d[d['CoordSospechosa']]
    print(f'coordenadas espurias detectadas : {len(ranking)}')
    print(f'filas (local x eleccion) afectadas: {len(afect)} de {len(d)} '
          f'({100*len(afect)/len(d):.1f}%)')
    print()
    print('por eleccion:')
    print(afect.groupby('Eleccion').agg(
        filas=('LocalKeyAnio', 'size'),
        habilitados=('TotalHabilitados', 'sum')).to_string())
    print()
    print('por precision declarada:')
    print(afect['Precision'].value_counts().to_string())
    print()
    print('--- los 10 puntos que concentran mas calles distintas ---')
    top = ranking.head(10)
    for coord, n in top.items():
        ej = d[d['coord'] == coord]
        print(f'  {coord:34} {n:>4} calles | {len(ej):>4} filas | '
              f'{ej["DepartamentoNombre"].iloc[0]} | {ej["Precision"].iloc[0]}')

    cols = ['Eleccion', 'Departamento', 'DepartamentoNombre', 'Localidad',
            'NombreLocal', 'DireccionLocal', 'Latitud', 'Longitud', 'Precision',
            'TotalHabilitados', 'CallesEnEsePunto', 'LocalKeyAnio', 'LocalMaestroID']
    afect[[c for c in cols if c in afect.columns]].sort_values(
        ['CallesEnEsePunto', 'Eleccion'], ascending=[False, True]).to_csv(
        os.path.join(OUT, 'qa_coord_repetida.csv'), index=False)
    print(f'\nguardado en {os.path.join(OUT, "qa_coord_repetida.csv")}')


if __name__ == '__main__':
    main()
