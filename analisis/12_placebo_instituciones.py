"""
El test decisivo.

En 02 la distancia al predio militar predice el voto a CA 2019 con controles de
departamento, urbanidad y centralidad. Pero un cuartel no es lo unico que hay
cerca del centro de un pueblo: tambien hay comisaria, hospital, cuartelillo de
bomberos y juzgado. Si la "distancia al cuartel" no es mas que un termometro de
lo lejos que se esta de la infraestructura publica, entonces la distancia a la
comisaria deberia dar el mismo resultado.

Se corre la misma especificacion cambiando el cuartel por cada institucion, y
despues las dos juntas.
"""

import json
import os
import numpy as np
import pandas as pd
from scipy import stats

BASE = '/root/georef'
OUT = os.path.join(BASE, 'militar')
MIN_HAB = 100


def hav(lat1, lon1, lat2, lon2):
    R = 6371.0088
    p1, p2 = np.radians(lat1), np.radians(lat2)
    dp = p2 - p1
    dl = np.radians(np.asarray(lon2) - np.asarray(lon1))
    a = np.sin(dp / 2) ** 2 + np.cos(p1) * np.cos(p2) * np.sin(dl / 2) ** 2
    return 2 * R * np.arcsin(np.sqrt(a))


def puntos(js, amenity):
    out = []
    for e in js['elements']:
        t = e.get('tags', {})
        if t.get('amenity') != amenity:
            continue
        lat = e.get('lat') or (e.get('center') or {}).get('lat')
        lon = e.get('lon') or (e.get('center') or {}).get('lon')
        if lat is not None:
            out.append((lat, lon))
    return np.array(out)


def dmin(loc, pts):
    return np.array([hav(a, b, pts[:, 0], pts[:, 1]).min()
                     for a, b in zip(loc['lat'], loc['lng'])])


def mco(d, w, y, cols, etiqueta, deptos):
    X = [np.ones(len(d))]
    nom = ['const']
    for dp in deptos[1:]:
        X.append((d['Depto'] == dp).astype(float).values)
        nom.append(f'D_{dp}')
    for c in cols:
        X.append(d[c].values)
        nom.append(c)
    X = np.column_stack(X)
    sw = np.sqrt(w.values)
    Xw, yw = X * sw[:, None], d[y].values * sw
    beta, *_ = np.linalg.lstsq(Xw, yw, rcond=None)
    res = yw - Xw @ beta
    gl = len(d) - X.shape[1]
    cov = (res ** 2).sum() / gl * np.linalg.pinv(Xw.T @ Xw)
    se = np.sqrt(np.diag(cov))
    r2 = 1 - (res ** 2).sum() / ((yw - yw.mean()) ** 2).sum()
    print(f'\n   {etiqueta}   (R2={r2:.3f})')
    for c in cols:
        i = nom.index(c)
        t = beta[i] / se[i]
        p = 2 * (1 - stats.t.cdf(abs(t), gl))
        sig = '***' if p < .001 else '**' if p < .01 else '*' if p < .05 else ''
        print(f'      {c:16} coef {beta[i]:+7.3f}  ee {se[i]:5.3f}  p {p:6.4f} {sig}')
    return beta, se, nom


def main():
    d = pd.read_csv(os.path.join(OUT, 'locales_distancia_militar.csv'))
    d = d[d['TotalHabilitados'] >= MIN_HAB].copy()
    js = json.load(open(os.path.join(OUT, 'osm_placebo.json')))

    d['log_mil'] = np.log1p(d['dist_mil'])
    for am, nom in [('police', 'pol'), ('hospital', 'hosp'),
                    ('fire_station', 'bomb'), ('courthouse', 'juzg')]:
        p = puntos(js, am)
        d[f'dist_{nom}'] = dmin(d, p)
        d[f'log_{nom}'] = np.log1p(d[f'dist_{nom}'])
        print(f'{am:14} {len(p):4} puntos   mediana {d[f"dist_{nom}"].median():5.1f} km'
              f'   corr con dist. militar {np.corrcoef(d["log_mil"], d[f"log_{nom}"])[0,1]:+.3f}')

    d['log_cap'] = np.log1p(d['dist_cap'])
    w = d['TotalHabilitados']
    deptos = sorted(d['Depto'].unique())
    ctrl = ['urbanidad', 'log_cap']

    print('\n' + '=' * 78)
    print('1. UNA INSTITUCION POR VEZ  (CA 2019, con efecto fijo dptal. + controles)')
    print('=' * 78)
    for c, lbl in [('log_mil', 'cuartel'), ('log_pol', 'comisaria'),
                   ('log_hosp', 'hospital'), ('log_bomb', 'bomberos'),
                   ('log_juzg', 'juzgado')]:
        mco(d, w, 'Pct_Cabildo_Abierto', [c] + ctrl, f'distancia a {lbl}', deptos)

    print('\n' + '=' * 78)
    print('2. TODAS JUNTAS: ¿sobrevive el cuartel cuando compite con las demas?')
    print('=' * 78)
    mco(d, w, 'Pct_Cabildo_Abierto',
        ['log_mil', 'log_pol', 'log_hosp', 'log_bomb', 'log_juzg'] + ctrl,
        'CA 2019', deptos)

    print('\n' + '=' * 78)
    print('3. LOS MISMOS REGRESORES, OTROS LEMAS  (si el cuartel pesa solo en CA,')
    print('   el coeficiente deberia ser chico en los demas)')
    print('=' * 78)
    for y, lbl in [('Pct_Partido_Nacional', 'Partido Nacional'),
                   ('Pct_Partido_Colorado', 'Partido Colorado'),
                   ('Pct_Frente_Amplio', 'Frente Amplio')]:
        mco(d, w, y, ['log_mil', 'log_pol', 'log_hosp', 'log_bomb', 'log_juzg'] + ctrl,
            lbl, deptos)

    print('\n' + '=' * 78)
    print('4. CONTRIBUCION DE CADA DEPARTAMENTO AL COEFICIENTE DEL CUARTEL')
    print('=' * 78)
    print('   (regresion separada por departamento; si el resultado nacional')
    print('    depende de uno o dos, no es un patron del pais)')
    print(f'   {"departamento":16} {"n":>5} {"coef cuartel":>13} {"p":>8}')
    filas = []
    for dp in deptos:
        s = d[d['Depto'] == dp]
        if len(s) < 40:
            continue
        ws = s['TotalHabilitados']
        X = np.column_stack([np.ones(len(s)), s['log_mil'], s['urbanidad'],
                             s['log_cap']])
        sw = np.sqrt(ws.values)
        Xw, yw = X * sw[:, None], s['Pct_Cabildo_Abierto'].values * sw
        beta, *_ = np.linalg.lstsq(Xw, yw, rcond=None)
        res = yw - Xw @ beta
        gl = len(s) - 4
        se = np.sqrt(np.diag((res ** 2).sum() / gl * np.linalg.pinv(Xw.T @ Xw)))
        t = beta[1] / se[1]
        p = 2 * (1 - stats.t.cdf(abs(t), gl))
        sig = '***' if p < .001 else '**' if p < .01 else '*' if p < .05 else ''
        print(f'   {dp[:14]:16} {len(s):5} {beta[1]:+13.3f} {p:8.4f} {sig}')
        filas.append({'depto': dp, 'n': len(s), 'coef': beta[1], 'p': p})
    f = pd.DataFrame(filas)
    print(f'\n   departamentos con coeficiente negativo (mas cerca = mas CA): '
          f'{(f["coef"] < 0).sum()} de {len(f)}')
    print(f'   negativos y significativos al 5%: '
          f'{((f["coef"] < 0) & (f["p"] < .05)).sum()}')
    f.to_csv(os.path.join(OUT, 'coef_por_depto.csv'), index=False)

    d.to_csv(os.path.join(OUT, 'locales_distancias_todas.csv'), index=False)


if __name__ == '__main__':
    main()
