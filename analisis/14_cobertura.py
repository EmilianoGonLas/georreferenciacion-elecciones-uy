"""
La capa de OSM no tiene todos los cuarteles. Melo, por ejemplo, aloja la
Brigada de Caballeria Nº 2 y el Regimiento Nº 8, y no hay ningun predio militar
mapeado ahi: para los locales de Melo, "el cuartel mas cercano" termina siendo
el de Rio Branco, a 75 km. Eso mete ruido y, si el ruido no fuera aleatorio,
podria estar fabricando el resultado.

Este script completa la capa: para cada localidad del despliegue oficial sin
predio OSM cercano, agrega un punto en el centroide de sus locales de votacion,
marcado con precision baja. Despues vuelve a correr la regresion principal con
la capa completa y con la capa OSM sola, y compara.
"""

import os
import re
import unicodedata

import numpy as np
import pandas as pd
from scipy import stats

BASE = '/root/georef'
OUT = os.path.join(BASE, 'militar')
MIN_HAB = 100
TOL_KM = 12


def sinac(s):
    s = unicodedata.normalize('NFD', str(s)).upper()
    s = ''.join(c for c in s if unicodedata.category(c) != 'Mn')
    return re.sub(r'\s+', ' ', s).strip()


def hav(lat1, lon1, lat2, lon2):
    R = 6371.0088
    p1, p2 = np.radians(lat1), np.radians(lat2)
    dp = p2 - p1
    dl = np.radians(np.asarray(lon2) - np.asarray(lon1))
    a = np.sin(dp / 2) ** 2 + np.cos(p1) * np.cos(p2) * np.sin(dl / 2) ** 2
    return 2 * R * np.arcsin(np.sqrt(a))


def mco(d, w, y, cols, etiqueta):
    deptos = sorted(d['Depto'].unique())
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
    se = np.sqrt(np.diag((res ** 2).sum() / gl * np.linalg.pinv(Xw.T @ Xw)))
    r2 = 1 - (res ** 2).sum() / ((yw - yw.mean()) ** 2).sum()
    print(f'\n   {etiqueta}   (R2={r2:.3f})')
    for c in cols:
        i = nom.index(c)
        t = beta[i] / se[i]
        p = 2 * (1 - stats.t.cdf(abs(t), gl))
        sig = '***' if p < .001 else '**' if p < .01 else '*' if p < .05 else ''
        print(f'      {c:16} coef {beta[i]:+7.3f}  ee {se[i]:5.3f}  p {p:6.4f} {sig}')


def main():
    loc = pd.read_csv(os.path.join(BASE, 'out/locales_todos.csv')).rename(
        columns={'Latitud': 'lat', 'Longitud': 'lng', 'DepartamentoNombre': 'Depto'})
    loc = loc.dropna(subset=['lat', 'lng']).copy()
    loc['ln'] = loc['Localidad'].map(sinac)
    loc['dn'] = loc['Depto'].map(sinac)
    sit = pd.read_csv(os.path.join(OUT, 'sitios_militares.csv'))
    uni = pd.read_csv(os.path.join(OUT, 'unidades_ejercito.csv'))
    uni['ln'] = uni['localidad'].map(sinac)
    uni['dn'] = uni['departamento'].map(sinac)

    # centroide de localidad dentro de su departamento; si el nombre exacto no
    # aparece, se busca por prefijo (COLONIA DEL SACRAMENTO -> COLONIA)
    cen = loc.groupby(['dn', 'ln'])[['lat', 'lng']].mean()

    def centroide(dn, ln):
        if (dn, ln) in cen.index:
            return cen.loc[(dn, ln)]
        sub = cen.loc[dn] if dn in cen.index.get_level_values(0) else None
        if sub is None:
            return None
        cand = [x for x in sub.index if x.startswith(ln.split()[0]) or ln.startswith(x)]
        if len(cand) == 1:
            return sub.loc[cand[0]]
        return None

    print('=' * 78)
    print('COBERTURA POR LOCALIDAD DEL DESPLIEGUE OFICIAL')
    print('=' * 78)
    nuevos, resumen = [], []
    for (dn, ln), g in uni.groupby(['dn', 'ln']):
        c = centroide(dn, ln)
        if c is None:
            resumen.append((ln, dn, len(g), 'sin localidad equivalente', np.nan))
            continue
        dmin = hav(c['lat'], c['lng'], sit['lat'].values, sit['lng'].values).min()
        if dmin <= TOL_KM:
            resumen.append((ln, dn, len(g), 'OSM', dmin))
        else:
            resumen.append((ln, dn, len(g), 'AGREGADA (centroide)', dmin))
            nuevos.append({'osm_id': f'CEN_{ln[:12]}', 'nombre': f'[centroide] {ln}',
                           'military': None, 'landuse': None,
                           'lat': c['lat'], 'lng': c['lng'], 'fuerza': 'ejercito',
                           'fuente': 'centroide de localidad', 'n_poligonos': 0,
                           'Departamento': dn})
    print(f'   {"localidad":26} {"depto":14} {"unid.":>6}  estado')
    for ln, dn, n, est, dk in sorted(resumen, key=lambda r: r[3]):
        km = f' ({dk:.0f} km)' if np.isfinite(dk) and est != 'OSM' else ''
        print(f'   {ln[:24]:26} {dn[:12]:14} {n:6}  {est}{km}')
    print(f'\n   con predio OSM: {sum(1 for r in resumen if r[3]=="OSM")}'
          f' / {len(resumen)} localidades')
    print(f'   centroides agregados: {len(nuevos)}')

    plena = pd.concat([sit, pd.DataFrame(nuevos)], ignore_index=True)
    plena.to_csv(os.path.join(OUT, 'sitios_militares_plena.csv'), index=False)

    # ------------------------------------------------------- comparar capas
    d = loc[(loc['Eleccion'] == 2019) & (loc['TotalHabilitados'] >= MIN_HAB)].copy()
    lat, lng, hb = d['lat'].values, d['lng'].values, d['TotalHabilitados'].values
    d['urbanidad'] = np.log([hb[hav(a, b, lat, lng) <= 5].sum() for a, b in zip(lat, lng)])
    cap = (d.groupby(['Depto', 'ln'])['TotalHabilitados'].sum().reset_index()
           .sort_values('TotalHabilitados', ascending=False).drop_duplicates('Depto'))
    cxy = d.groupby(['Depto', 'ln'])[['lat', 'lng']].mean().reset_index()
    cap = cap.merge(cxy, on=['Depto', 'ln'])
    cm = {r['Depto']: (r['lat'], r['lng']) for _, r in cap.iterrows()}
    d['log_cap'] = np.log1p([hav(a, b, *cm[x]) for a, b, x in
                             zip(d['lat'], d['lng'], d['Depto'])])

    for capa, nombre in [(sit, 'OSM sola (63 predios)'),
                         (plena, f'OSM + centroides ({len(plena)} puntos)')]:
        dd = np.array([hav(a, b, capa['lat'].values, capa['lng'].values).min()
                       for a, b in zip(d['lat'], d['lng'])])
        d['log_mil'] = np.log1p(dd)
        d['dist_mil'] = dd
        print('\n' + '=' * 78)
        print(f'CAPA: {nombre}   (mediana {np.median(dd):.1f} km)')
        print('=' * 78)
        mco(d, d['TotalHabilitados'], 'Pct_Cabildo_Abierto',
            ['log_mil', 'urbanidad', 'log_cap'], 'CA 2019')
        mco(d, d['TotalHabilitados'], 'Pct_Partido_Nacional',
            ['log_mil', 'urbanidad', 'log_cap'], 'PN 2019 (placebo)')
        mco(d, d['TotalHabilitados'], 'Pct_Frente_Amplio',
            ['log_mil', 'urbanidad', 'log_cap'], 'FA 2019 (placebo)')


if __name__ == '__main__':
    main()
