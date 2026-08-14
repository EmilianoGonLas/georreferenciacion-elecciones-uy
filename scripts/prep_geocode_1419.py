"""
Prepara la lista de locales a geocodificar para las elecciones 2014 y 2019.

Las dos comparten el mismo plan circuital (ver PLAN_MULTIELECCION.md), asi que
hay un solo universo de 2.724 locales. Los que coinciden con un local ya
georreferenciado de 2024 heredan la coordenada; el resto queda pendiente.

Salidas:
  out/locales_1419_unicos.csv   universo completo, con coordenada heredada si la hubo
  out/pendientes_1419.csv       solo los que hay que geocodificar (formato del worker)
"""

import hashlib
import os
import sys

import pandas as pd

sys.path.insert(0, '/root/georef')
from parse_locales import (DEPT_COD, DEPT_NOMBRE, split_local,
                           clave_direccion, clave_nombre)

BASE = '/root/georef'
OUT = os.path.join(BASE, 'out')
PC = os.path.join(BASE, 'raw/2014/plan-circuital-2014-OFICIAL.xlsx')


def mkid(*parts):
    return hashlib.md5('|'.join(str(p) for p in parts).encode('utf-8')).hexdigest()[:12]


def main():
    pc = pd.read_excel(PC, sheet_name='Datos')
    pc.columns = [c.strip() for c in pc.columns]
    pc['Departamento'] = pc['Departamento'].astype(str).str.strip()
    pc['cod'] = pc['Departamento'].map(DEPT_COD)
    assert pc['cod'].notna().all(), pc.loc[pc['cod'].isna(), 'Departamento'].unique()

    u = (pc[['cod', 'Localidad', 'Direccion']]
         .drop_duplicates().reset_index(drop=True))
    parts = u['Direccion'].map(lambda t: split_local(t, '1419'))
    u['nombre'] = [p[0] for p in parts]
    u['direccion_clean'] = [p[1] for p in parts]
    u['Departamento'] = u['cod']
    u['DepartamentoFull'] = u['cod'].map(DEPT_NOMBRE)
    u['Local'] = u['Direccion']
    u['direccion_raw'] = u['direccion_clean']
    u['loc_id'] = [mkid(c, l, d) for c, l, d in zip(u['cod'], u['Localidad'], u['Direccion'])]
    u['k_dir'] = [clave_direccion(c, l, d) for c, l, d in zip(u['cod'], u['Localidad'], u['direccion_clean'])]
    u['k_nom'] = [clave_nombre(c, l, n) for c, l, n in zip(u['cod'], u['Localidad'], u['nombre'])]

    # ---- heredar coordenadas de los locales 2024 ya georreferenciados --------
    g = pd.read_csv(os.path.join(OUT, 'locales_2024.csv'))
    g = g[g['TieneCoordenadas']].copy()
    g['k_dir'] = [clave_direccion(c, l, d) for c, l, d in
                  zip(g['Departamento'], g['Localidad'], g['DireccionLocal'].fillna(''))]
    g['k_nom'] = [clave_nombre(c, l, n) for c, l, n in
                  zip(g['Departamento'], g['Localidad'], g['NombreLocal'].fillna(''))]

    cols = ['Latitud', 'Longitud', 'Precision', 'TipoCoincidencia', 'DireccionEncontrada']
    # Se prioriza la coincidencia por direccion: el nombre del local cambia entre
    # elecciones aunque sea el mismo edificio.
    by_dir = g.dropna(subset=['k_dir']).drop_duplicates('k_dir').set_index('k_dir')[cols]
    by_nom = g.dropna(subset=['k_nom']).drop_duplicates('k_nom').set_index('k_nom')[cols]

    her_dir = u['k_dir'].map(by_dir.to_dict('index'))
    her_nom = u['k_nom'].map(by_nom.to_dict('index'))

    origen, heredado = [], []
    for a, b in zip(her_dir, her_nom):
        if isinstance(a, dict):
            origen.append('2024_direccion'); heredado.append(a)
        elif isinstance(b, dict):
            origen.append('2024_nombre'); heredado.append(b)
        else:
            origen.append(None); heredado.append({})
    u['origen_coord'] = origen
    for c in cols:
        u[c] = [h.get(c) for h in heredado]

    u = u[['loc_id', 'Departamento', 'DepartamentoFull', 'Localidad', 'Local',
           'nombre', 'direccion_raw', 'direccion_clean', 'k_dir', 'k_nom',
           'origen_coord'] + cols]
    u.to_csv(os.path.join(OUT, 'locales_1419_unicos.csv'), index=False)

    pend = u[u['origen_coord'].isna()][
        ['loc_id', 'Departamento', 'DepartamentoFull', 'Localidad', 'Local',
         'nombre', 'direccion_raw', 'direccion_clean']]
    pend.to_csv(os.path.join(OUT, 'pendientes_1419.csv'), index=False)

    print(f'locales unicos 2014/2019 : {len(u)}')
    print(f'  heredan coord de 2024  : {u["origen_coord"].notna().sum()} '
          f'({100*u["origen_coord"].notna().mean():.1f}%)')
    print(f'    por direccion        : {(u["origen_coord"]=="2024_direccion").sum()}')
    print(f'    por nombre           : {(u["origen_coord"]=="2024_nombre").sum()}')
    print(f'  A GEOCODIFICAR         : {len(pend)}   (~{len(pend)*5/3600:.1f} h)')
    print(f'  con direccion parseada : {(pend["direccion_clean"]!="").sum()} de {len(pend)}')


if __name__ == '__main__':
    main()
