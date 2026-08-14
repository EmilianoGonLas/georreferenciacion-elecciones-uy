"""
Control cruzado entre elecciones.

Ahora que existe la tabla maestra de locales, se puede hacer una verificacion
que antes no era posible: el mismo local fisico tiene que caer en el mismo punto
en 2014, 2019 y 2024. Si las coordenadas difieren, alguna de las dos esta mal.

Es una senal independiente de los controles internos (distancia al departamento,
a la localidad, aislamiento), porque no depende de supuestos sobre como deberian
distribuirse los puntos: compara el mismo edificio contra si mismo. Las dos
coordenadas vienen ademas de consultas distintas al geocodificador -en 2024 se
consulto con el nombre y la direccion que traia ese plan circuital, y en
2014/2019 con los de aquel-, asi que coincidir es informativo.

Salida: out/qa_cruzado.csv, ordenado por distancia entre elecciones.
"""

import os
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, '/root/georef')
from qa_geo import haversine

BASE = '/root/georef'
OUT = os.path.join(BASE, 'out')

# Umbral: por debajo de esto se considera la misma ubicacion. 300 m cubre el
# caso normal de que un anio resuelva a la esquina y el otro al numero de puerta
# del mismo edificio.
TOL_KM = 0.3


def main():
    loc = pd.read_csv(os.path.join(OUT, 'locales_todos.csv'))
    loc = loc[loc['TieneCoordenadas'] & loc['LocalMaestroID'].notna()].copy()

    g = loc.groupby('LocalMaestroID')
    filas = []
    for mid, sub in g:
        if sub['Eleccion'].nunique() < 2:
            continue
        # una fila por eleccion (si un local aparece 2 veces en el mismo anio,
        # se toma el primero: son el mismo edificio dividido en varios locales)
        s = sub.drop_duplicates('Eleccion')
        la, lo = s['Latitud'].values, s['Longitud'].values
        d = haversine(la[:, None], lo[:, None], la[None, :], lo[None, :])
        dmax = float(np.nanmax(d))
        if dmax <= TOL_KM:
            continue
        i, j = np.unravel_index(np.nanargmax(d), d.shape)
        a, b = s.iloc[i], s.iloc[j]
        filas.append({
            'LocalMaestroID': mid,
            'DepartamentoNombre': a['DepartamentoNombre'],
            'Localidad': a['Localidad'],
            'Elecciones': ', '.join(str(x) for x in sorted(s['Eleccion'])),
            'DistanciaMaxKm': round(dmax, 2),
            'Eleccion_A': a['Eleccion'], 'Nombre_A': a['NombreLocal'],
            'Direccion_A': a['DireccionLocal'],
            'Lat_A': a['Latitud'], 'Lon_A': a['Longitud'], 'Precision_A': a['Precision'],
            'Habilitados_A': a['TotalHabilitados'],
            'Eleccion_B': b['Eleccion'], 'Nombre_B': b['NombreLocal'],
            'Direccion_B': b['DireccionLocal'],
            'Lat_B': b['Latitud'], 'Lon_B': b['Longitud'], 'Precision_B': b['Precision'],
            'Habilitados_B': b['TotalHabilitados'],
        })

    out = pd.DataFrame(filas).sort_values('DistanciaMaxKm', ascending=False)

    comparables = sum(1 for _, s in g if s['Eleccion'].nunique() >= 2)
    print(f'locales comparables entre elecciones : {comparables}')
    print(f'coinciden (< {TOL_KM*1000:.0f} m)               : {comparables - len(out)}'
          f'  ({100*(comparables-len(out))/max(comparables,1):.1f}%)')
    print(f'discrepan                            : {len(out)}')
    if len(out):
        print()
        for lim in [50, 20, 5, 1]:
            print(f'  discrepancia > {lim:3} km : {(out["DistanciaMaxKm"] > lim).sum()}')

    out.to_csv(os.path.join(OUT, 'qa_cruzado.csv'), index=False)
    print(f'\nguardado en {os.path.join(OUT, "qa_cruzado.csv")}')

    if len(out):
        print('\n--- 20 mayores discrepancias ---')
        ver = out.head(20)[['DepartamentoNombre', 'Localidad', 'Nombre_A', 'Nombre_B',
                            'DistanciaMaxKm', 'Precision_A', 'Precision_B']]
        print(ver.to_string(index=False, max_colwidth=26))


if __name__ == '__main__':
    main()
