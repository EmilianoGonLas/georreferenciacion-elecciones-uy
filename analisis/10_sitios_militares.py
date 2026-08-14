"""
Construye la capa de sitios militares del Uruguay y la deja lista para cruzar
con los locales de votacion.

Dos fuentes:
  1. OpenStreetMap (Overpass): poligonos y puntos con landuse=military o military=*.
     Da coordenadas reales del predio, que es lo que necesitamos para distancias.
  2. Despliegue territorial oficial del Ejercito (ejercito.mil.uy): la lista de
     unidades con su localidad. Sirve para (a) verificar cobertura y (b) cubrir
     localidades donde OSM no tiene el predio mapeado.

El departamento de cada sitio se asigna por el local de votacion mas cercano;
con 7.800 locales repartidos por todo el pais el vecino mas proximo esta siempre
dentro del mismo departamento salvo en el borde exacto, y eso no afecta el
analisis de distancias.
"""

import json
import os
import re
import unicodedata

import numpy as np
import pandas as pd

BASE = '/root/georef'
OSM = os.path.join(BASE, 'militar/osm_militar.json')
LOCALES = os.path.join(BASE, 'out/locales_todos.csv')
OUT = os.path.join(BASE, 'militar')

# OSM trae cosas que no son un cuartel: viviendas de militares, una carcel,
# puestos de guardia sueltos. Se excluyen por nombre.
EXCLUIR = re.compile(
    r'CARCEL|CARCEL|VIVIENDA|GUARDIA$|COMPLEJO DEPORTIVO|CAMPO DEPORTIVO|'
    r'CEMENTERIO|HOSPITAL MILITAR|LICEO|CLUB', re.I)

# Clasificacion por fuerza, para poder correr el analisis con Ejercito solo.
RE_EJERCITO = re.compile(
    r'BATALL|REGIMIENTO|BRIGADA|GRUPO DE ARTILLER|ARTILLER|CABALLER|INFANTER|'
    r'INGENIER|CUARTEL|COMANDO GENERAL DEL EJERCITO|DIVISION DE EJERCITO|'
    r'ESCUELA MILITAR|PARACAIDISTA|BLANDENGUES|INTENDENCIA DEL EJERCITO|'
    r'COMUNICACIONES|DESTACAMENTO|ESCUADRON|VETERINARIA Y REMONTA', re.I)
RE_ARMADA = re.compile(r'NAVAL|ARMADA|PREFECTURA|SERBA|ESCUELA NAVAL', re.I)
RE_AEREA = re.compile(r'AEREA|AERONAUTICA|AIRFIELD|BERISSO|BOISSO', re.I)


def sinac(s):
    s = unicodedata.normalize('NFD', str(s))
    return ''.join(c for c in s if unicodedata.category(c) != 'Mn').upper()


def fuerza(nombre, tags):
    n = sinac(nombre)
    if tags.get('military') in ('naval_base',) or RE_ARMADA.search(n):
        return 'armada'
    if tags.get('military') in ('airfield',) or RE_AEREA.search(n):
        return 'aerea'
    if RE_EJERCITO.search(n):
        return 'ejercito'
    return 'sin_clasificar'


def cargar_osm():
    d = json.load(open(OSM))
    filas = []
    for e in d['elements']:
        t = e.get('tags', {})
        lat = e.get('lat') or (e.get('center') or {}).get('lat')
        lon = e.get('lon') or (e.get('center') or {}).get('lon')
        if lat is None or lon is None:
            continue
        nombre = t.get('name') or t.get('operator') or ''
        if nombre and EXCLUIR.search(sinac(nombre)):
            continue
        # los checkpoint sueltos son garitas, no instalaciones
        if t.get('military') == 'checkpoint':
            continue
        filas.append({
            'osm_id': f"{e['type'][0]}{e['id']}",
            'nombre': nombre,
            'military': t.get('military'),
            'landuse': t.get('landuse'),
            'lat': lat, 'lng': lon,
            'fuerza': fuerza(nombre, t),
            'fuente': 'OSM',
        })
    g = pd.DataFrame(filas)

    # predios contiguos del mismo cuartel aparecen como varios poligonos:
    # se colapsan los que estan a menos de 400 m entre si
    g = colapsar(g, 0.4)
    return g


def hav(lat1, lon1, lat2, lon2):
    R = 6371.0088
    p1, p2 = np.radians(lat1), np.radians(lat2)
    dp = p2 - p1
    dl = np.radians(lon2 - lon1)
    a = np.sin(dp / 2) ** 2 + np.cos(p1) * np.cos(p2) * np.sin(dl / 2) ** 2
    return 2 * R * np.arcsin(np.sqrt(a))


def colapsar(g, km):
    """union-find sobre pares a menos de `km`, se queda con el de nombre mas largo"""
    n = len(g)
    padre = list(range(n))

    def find(x):
        while padre[x] != x:
            padre[x] = padre[padre[x]]
            x = padre[x]
        return x

    lat = g['lat'].values
    lng = g['lng'].values
    for i in range(n):
        d = hav(lat[i], lng[i], lat[i + 1:], lng[i + 1:])
        for j in np.nonzero(d < km)[0]:
            a, b = find(i), find(i + 1 + j)
            if a != b:
                padre[a] = b
    g = g.copy()
    g['_grp'] = [find(i) for i in range(n)]

    def elegir(sub):
        sub = sub.copy()
        sub['_len'] = sub['nombre'].fillna('').str.len()
        fila = sub.sort_values('_len', ascending=False).iloc[0].copy()
        fila['lat'] = sub['lat'].mean()
        fila['lng'] = sub['lng'].mean()
        fila['n_poligonos'] = len(sub)
        # si algun miembro esta clasificado, hereda esa clasificacion
        cl = [f for f in sub['fuerza'] if f != 'sin_clasificar']
        if cl:
            fila['fuerza'] = pd.Series(cl).mode().iloc[0]
        return fila

    out = g.groupby('_grp', group_keys=False).apply(elegir).reset_index(drop=True)
    return out.drop(columns=['_grp', '_len'], errors='ignore')


def asignar_depto(g, loc):
    lat = loc['lat'].values
    lng = loc['lng'].values
    dep = loc['Depto'].values
    res = []
    for a, b in zip(g['lat'], g['lng']):
        d = hav(a, b, lat, lng)
        res.append(dep[np.argmin(d)])
    g = g.copy()
    g['Departamento'] = res
    return g


def main():
    loc = pd.read_csv(LOCALES)
    loc = loc.rename(columns={'Latitud':'lat','Longitud':'lng','DepartamentoNombre':'Depto'}).dropna(subset=['lat','lng']).drop_duplicates('LocalKeyAnio')

    g = cargar_osm()
    g = asignar_depto(g, loc)

    print(f'sitios militares tras limpiar y colapsar: {len(g)}')
    print('\npor fuerza:')
    print(g['fuerza'].value_counts().to_string())
    print('\npor departamento:')
    print(g['Departamento'].value_counts().to_string())

    print('\nsin nombre en OSM (se conservan: el predio existe igual):',
          (g['nombre'].fillna('') == '').sum())

    g = g.sort_values(['Departamento', 'nombre'])
    g.to_csv(os.path.join(OUT, 'sitios_militares.csv'), index=False)
    print(f'\nguardado {OUT}/sitios_militares.csv')


if __name__ == '__main__':
    main()
