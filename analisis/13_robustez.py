"""
Robustez del hallazgo: la cercania a un cuartel predice el voto a CA en 2019.

Cuatro pruebas mas exigentes:
  1. Placebo temporal. La misma regresion sobre 2014, cuando CA no existia.
     Si la cercania al cuartel ya predecia el voto a la derecha antes, el
     resultado de 2019 no es de CA sino de la zona.
  2. 2024. CA cae de 11,3% a 2,6%. Si el gradiente sobrevive proporcionalmente,
     lo que queda es el nucleo duro; si desaparece, 2019 fue un voto prestado.
  3. Ejercito vs Armada/Fuerza Aerea. El discurso de CA es de Ejercito.
  4. Tamano del efecto en pesos electorales, no en coeficientes.
"""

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
    print(f'\n   {etiqueta}   (n={len(d):,}, media pond. de {(y.split("_",1)[-1])[:22]} '
          f'= {np.average(d[y], weights=w):.2f}%)')
    for c in cols:
        i = nom.index(c)
        t = beta[i] / se[i]
        p = 2 * (1 - stats.t.cdf(abs(t), gl))
        sig = '***' if p < .001 else '**' if p < .01 else '*' if p < .05 else ''
        print(f'      {c:16} coef {beta[i]:+7.3f}  ee {se[i]:5.3f}  p {p:6.4f} {sig}')
    return beta[nom.index(cols[0])]


def preparar(loc, anio, sit):
    d = loc[loc['Eleccion'] == anio].copy()
    d = d[d['TotalHabilitados'] >= MIN_HAB]
    slat, slng = sit['lat'].values, sit['lng'].values
    d['dist_mil'] = [hav(a, b, slat, slng).min() for a, b in zip(d['lat'], d['lng'])]
    ej = sit[sit['fuerza'] == 'ejercito']
    d['dist_ej'] = [hav(a, b, ej['lat'].values, ej['lng'].values).min()
                    for a, b in zip(d['lat'], d['lng'])]
    otras = sit[sit['fuerza'].isin(['armada', 'aerea'])]
    d['dist_otras'] = [hav(a, b, otras['lat'].values, otras['lng'].values).min()
                       for a, b in zip(d['lat'], d['lng'])]
    d['log_mil'] = np.log1p(d['dist_mil'])
    d['log_ej'] = np.log1p(d['dist_ej'])
    d['log_otras'] = np.log1p(d['dist_otras'])
    lat, lng, hb = d['lat'].values, d['lng'].values, d['TotalHabilitados'].values
    d['urbanidad'] = np.log([hb[hav(a, b, lat, lng) <= 5].sum() for a, b in zip(lat, lng)])
    d['loc_norm'] = d['Localidad'].astype(str).str.upper().str.strip()
    cap = (d.groupby(['Depto', 'loc_norm'])['TotalHabilitados'].sum().reset_index()
           .sort_values('TotalHabilitados', ascending=False).drop_duplicates('Depto'))
    cxy = d.groupby(['Depto', 'loc_norm'])[['lat', 'lng']].mean().reset_index()
    cap = cap.merge(cxy, on=['Depto', 'loc_norm'])
    cmap = {r['Depto']: (r['lat'], r['lng']) for _, r in cap.iterrows()}
    d['log_cap'] = np.log1p([hav(a, b, *cmap[x]) for a, b, x in
                             zip(d['lat'], d['lng'], d['Depto'])])
    d['der'] = d['Pct_Partido_Nacional'] + d['Pct_Partido_Colorado']
    return d


def main():
    loc = pd.read_csv(os.path.join(BASE, 'out/locales_todos.csv')).rename(
        columns={'Latitud': 'lat', 'Longitud': 'lng', 'DepartamentoNombre': 'Depto'})
    loc = loc.dropna(subset=['lat', 'lng'])
    sit = pd.read_csv(os.path.join(OUT, 'sitios_militares.csv'))
    ctrl = ['urbanidad', 'log_cap']

    d = {a: preparar(loc, a, sit) for a in (2014, 2019, 2024)}

    print('=' * 78)
    print('1. PLACEBO TEMPORAL: la misma regresion en 2014, sin CA en la boleta')
    print('=' * 78)
    print('   Si el cuartel captara "zona conservadora" y no a CA, la derecha')
    print('   tradicional de 2014 ya deberia mostrar el mismo gradiente.')
    mco(d[2014], d[2014]['TotalHabilitados'], 'Pct_Partido_Nacional',
        ['log_mil'] + ctrl, '2014, Partido Nacional')
    mco(d[2014], d[2014]['TotalHabilitados'], 'Pct_Partido_Colorado',
        ['log_mil'] + ctrl, '2014, Partido Colorado')
    mco(d[2014], d[2014]['TotalHabilitados'], 'der',
        ['log_mil'] + ctrl, '2014, PN + PC')
    mco(d[2014], d[2014]['TotalHabilitados'], 'Pct_Frente_Amplio',
        ['log_mil'] + ctrl, '2014, Frente Amplio')

    print('\n' + '=' * 78)
    print('2. LA ELECCION SIGUIENTE: CA cae a 2,6% en 2024')
    print('=' * 78)
    b19 = mco(d[2019], d[2019]['TotalHabilitados'], 'Pct_Cabildo_Abierto',
              ['log_mil'] + ctrl, '2019, Cabildo Abierto')
    b24 = mco(d[2024], d[2024]['TotalHabilitados'], 'Pct_Cabildo_Abierto',
              ['log_mil'] + ctrl, '2024, Cabildo Abierto')
    m19 = np.average(d[2019]['Pct_Cabildo_Abierto'],
                     weights=d[2019]['TotalHabilitados'])
    m24 = np.average(d[2024]['Pct_Cabildo_Abierto'],
                     weights=d[2024]['TotalHabilitados'])
    print(f'\n   coeficiente relativo al nivel del partido:')
    print(f'      2019  {b19:+.3f} sobre {m19:.2f}%  ->  {100*b19/m19:+.1f}% del nivel')
    print(f'      2024  {b24:+.3f} sobre {m24:.2f}%  ->  {100*b24/m24:+.1f}% del nivel')
    print('   Si los dos porcentajes se parecen, el gradiente es proporcional:')
    print('   CA perdio votantes en todas partes por igual y conservo su forma.')

    print('\n' + '=' * 78)
    print('3. ¿EJERCITO O CUALQUIER FUERZA?')
    print('=' * 78)
    mco(d[2019], d[2019]['TotalHabilitados'], 'Pct_Cabildo_Abierto',
        ['log_ej'] + ctrl, 'solo predios del Ejercito')
    mco(d[2019], d[2019]['TotalHabilitados'], 'Pct_Cabildo_Abierto',
        ['log_otras'] + ctrl, 'solo Armada y Fuerza Aerea')
    mco(d[2019], d[2019]['TotalHabilitados'], 'Pct_Cabildo_Abierto',
        ['log_ej', 'log_otras'] + ctrl, 'las dos juntas')

    print('\n' + '=' * 78)
    print('4. TAMANO DEL EFECTO EN VOTOS, NO EN COEFICIENTES')
    print('=' * 78)
    x = d[2019]
    w = x['TotalHabilitados']
    for lo, hi, lbl in [(0, 2, 'a menos de 2 km de un cuartel'),
                        (2, 10, 'entre 2 y 10 km'),
                        (10, 1e9, 'a mas de 10 km')]:
        s = x[(x['dist_mil'] >= lo) & (x['dist_mil'] < hi)]
        ws = s['TotalHabilitados']
        # desviacion respecto de la media de su propio departamento
        dev = s.groupby('Depto').apply(
            lambda g: np.average(g['Pct_Cabildo_Abierto'],
                                 weights=g['TotalHabilitados']) -
                      np.average(x[x['Depto'] == g.name]['Pct_Cabildo_Abierto'],
                                 weights=x[x['Depto'] == g.name]['TotalHabilitados']),
            include_groups=False)
        peso = s.groupby('Depto')['TotalHabilitados'].sum()
        prom = np.average(dev.values, weights=peso.loc[dev.index].values)
        print(f'   {lbl:32} locales {len(s):5,}  habilitados {int(ws.sum()):9,}  '
              f'CA {np.average(s["Pct_Cabildo_Abierto"], weights=ws):5.2f}%  '
              f'desv. dptal. {prom:+5.2f} pp')

    print('\n   los 12 locales con mas CA del pais en 2019:')
    top = x.nlargest(12, 'Pct_Cabildo_Abierto')
    print(f'   {"local":30} {"depto":14} {"CA":>6} {"km al cuartel":>14} {"hab":>7}')
    for _, r in top.iterrows():
        print(f'   {str(r["NombreLocal"])[:28]:30} {str(r["Depto"])[:12]:14} '
              f'{r["Pct_Cabildo_Abierto"]:5.1f}% {r["dist_mil"]:14.2f} '
              f'{int(r["TotalHabilitados"]):7,}')
    print(f'\n   mediana de km al cuartel en esos 12: '
          f'{top["dist_mil"].median():.2f} km   (pais: {x["dist_mil"].median():.2f} km)')

    for a in (2014, 2019, 2024):
        d[a].to_csv(os.path.join(OUT, f'distancias_{a}.csv'), index=False)


if __name__ == '__main__':
    main()
