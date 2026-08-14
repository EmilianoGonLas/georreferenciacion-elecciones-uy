"""
Verificacion del hallazgo principal. Tres pruebas que pueden tumbarlo:

  A. Errores estandar agrupados (cluster) por localidad y por departamento.
     Los locales de una misma ciudad no son observaciones independientes: si el
     efecto no sobrevive al cluster, la significacion era ficticia.
  B. Especificaciones alternativas: distancia lineal, efecto fijo de LOCALIDAD
     en vez de departamento, dummy de <2 km, y exclusiones.
  C. Placebo espacial. En vez de los 63 predios militares reales, se sortean 63
     locales de votacion como si fueran cuarteles, se recalcula la distancia y
     el coeficiente, 300 veces. Si el coeficiente real no se distingue de esa
     distribucion nula, el hallazgo es un artefacto de la geometria del pais.
"""

import numpy as np
import pandas as pd
from scipy import stats

MIN_HAB = 100
RNG = np.random.default_rng(20191027)


def hav(lat1, lon1, lat2, lon2):
    R = 6371.0088
    p1, p2 = np.radians(lat1), np.radians(lat2)
    dp = p2 - p1
    dl = np.radians(np.asarray(lon2) - np.asarray(lon1))
    a = np.sin(dp / 2) ** 2 + np.cos(p1) * np.cos(p2) * np.sin(dl / 2) ** 2
    return 2 * R * np.arcsin(np.sqrt(a))


def wls(X, y, w, cluster=None):
    """MCP ponderados. Devuelve beta, ee clasico y ee agrupado si se pide."""
    sw = np.sqrt(w)
    Xw, yw = X * sw[:, None], y * sw
    XtX_inv = np.linalg.pinv(Xw.T @ Xw)
    beta = XtX_inv @ (Xw.T @ yw)
    u = yw - Xw @ beta
    gl = len(y) - X.shape[1]
    se_cl = np.sqrt(np.diag((u @ u) / gl * XtX_inv))
    if cluster is None:
        return beta, se_cl, None
    meat = np.zeros((X.shape[1], X.shape[1]))
    for g in np.unique(cluster):
        m = cluster == g
        s = Xw[m].T @ u[m]
        meat += np.outer(s, s)
    G = len(np.unique(cluster))
    ajuste = (G / (G - 1)) * ((len(y) - 1) / gl)
    V = ajuste * XtX_inv @ meat @ XtX_inv
    return beta, se_cl, np.sqrt(np.diag(V))


def diseno(d, cols, fe='Depto'):
    niveles = sorted(d[fe].unique())[1:]
    X = [np.ones(len(d))]
    for n in niveles:
        X.append((d[fe] == n).astype(float).values)
    for c in cols:
        X.append(d[c].values)
    return np.column_stack(X), len(niveles) + 1


def reporte(nombre, d, cols, y='Pct_Cabildo_Abierto', fe='Depto', clus=None):
    X, off = diseno(d, cols, fe)
    beta, se, sec = wls(X, d[y].values, d['TotalHabilitados'].values,
                        d[clus].values if clus else None)
    i = off
    t = beta[i] / se[i]
    p = 2 * (1 - stats.norm.cdf(abs(t)))
    txt = f'   {nombre:44} coef {beta[i]:+7.3f}  ee {se[i]:5.3f}  p {p:7.4f}'
    if sec is not None:
        tc = beta[i] / sec[i]
        pc = 2 * (1 - stats.norm.cdf(abs(tc)))
        txt += f'   | cluster: ee {sec[i]:5.3f}  p {pc:7.4f}'
    print(txt)
    return beta[i]


def main():
    loc = pd.read_csv('/root/georef/out/locales_todos.csv').rename(
        columns={'Latitud': 'lat', 'Longitud': 'lng', 'DepartamentoNombre': 'Depto'})
    loc = loc.dropna(subset=['lat', 'lng'])
    sit = pd.read_csv('/root/georef/militar/sitios_militares.csv')

    d = loc[(loc['Eleccion'] == 2019) & (loc['TotalHabilitados'] >= MIN_HAB)].copy()
    print(f'n = {len(d):,}   filas duplicadas por LocalKeyAnio: '
          f'{d.duplicated("LocalKeyAnio").sum()}')

    lat, lng, hb = d['lat'].values, d['lng'].values, d['TotalHabilitados'].values
    d['dist_mil'] = [hav(a, b, sit['lat'].values, sit['lng'].values).min()
                     for a, b in zip(lat, lng)]
    d['log_mil'] = np.log1p(d['dist_mil'])
    d['urbanidad'] = np.log([hb[hav(a, b, lat, lng) <= 5].sum() for a, b in zip(lat, lng)])
    d['loc_norm'] = (d['Depto'].astype(str) + '|' +
                     d['Localidad'].astype(str).str.upper().str.strip())
    cap = (d.groupby(['Depto', 'loc_norm'])['TotalHabilitados'].sum().reset_index()
           .sort_values('TotalHabilitados', ascending=False).drop_duplicates('Depto'))
    cxy = d.groupby(['Depto', 'loc_norm'])[['lat', 'lng']].mean().reset_index()
    cap = cap.merge(cxy, on=['Depto', 'loc_norm'])
    cm = {r['Depto']: (r['lat'], r['lng']) for _, r in cap.iterrows()}
    d['log_cap'] = np.log1p([hav(a, b, *cm[x]) for a, b, x in
                             zip(lat, lng, d['Depto'])])
    d['cerca2'] = (d['dist_mil'] < 2).astype(float)

    ctrl = ['urbanidad', 'log_cap']
    print(f'localidades distintas: {d["loc_norm"].nunique()}   '
          f'departamentos: {d["Depto"].nunique()}')

    print('\n' + '=' * 96)
    print('A. ERRORES ESTANDAR AGRUPADOS')
    print('=' * 96)
    b0 = reporte('base (ee clasico | cluster por localidad)', d,
                 ['log_mil'] + ctrl, clus='loc_norm')
    reporte('base (ee clasico | cluster por departamento)', d,
            ['log_mil'] + ctrl, clus='Depto')

    print('\n' + '=' * 96)
    print('B. ESPECIFICACIONES ALTERNATIVAS')
    print('=' * 96)
    reporte('distancia lineal en km, no log', d, ['dist_mil'] + ctrl, clus='loc_norm')
    reporte('dummy: a menos de 2 km', d, ['cerca2'] + ctrl, clus='loc_norm')
    reporte('efecto fijo de LOCALIDAD (mucho mas exigente)', d,
            ['log_mil'] + ['urbanidad'], fe='loc_norm', clus='loc_norm')
    reporte('sin Montevideo', d[d['Depto'] != 'Montevideo'],
            ['log_mil'] + ctrl, clus='loc_norm')
    reporte('sin Cerro Largo', d[d['Depto'] != 'Cerro Largo'],
            ['log_mil'] + ctrl, clus='loc_norm')
    reporte('sin ponderar por habilitados', d.assign(TotalHabilitados=1.0),
            ['log_mil'] + ctrl, clus='loc_norm')
    reporte('umbral de 300 habilitados', d[d['TotalHabilitados'] >= 300],
            ['log_mil'] + ctrl, clus='loc_norm')

    print('\n' + '=' * 96)
    print('C. PLACEBO ESPACIAL: 63 puntos sorteados entre los locales, 300 veces')
    print('=' * 96)
    puntos = np.column_stack([lat, lng])
    nulos = []
    for k in range(300):
        idx = RNG.choice(len(puntos), size=len(sit), replace=False)
        px, py = puntos[idx, 0], puntos[idx, 1]
        dm = np.log1p([hav(a, b, px, py).min() for a, b in zip(lat, lng)])
        dd = d.assign(log_falso=dm)
        X, off = diseno(dd, ['log_falso'] + ctrl)
        beta, _, _ = wls(X, dd['Pct_Cabildo_Abierto'].values,
                         dd['TotalHabilitados'].values)
        nulos.append(beta[off])
        if (k + 1) % 100 == 0:
            print(f'   ... {k+1} repeticiones')
    nulos = np.array(nulos)
    print(f'\n   coeficiente real           {b0:+.3f}')
    print(f'   distribucion nula          media {nulos.mean():+.3f}  '
          f'de {nulos.std():.3f}  min {nulos.min():+.3f}  max {nulos.max():+.3f}')
    print(f'   percentiles nulos          p1 {np.percentile(nulos,1):+.3f}   '
          f'p5 {np.percentile(nulos,5):+.3f}   p50 {np.percentile(nulos,50):+.3f}')
    peor = (nulos <= b0).sum()
    print(f'\n   sorteos con coeficiente igual o mas negativo que el real: '
          f'{peor} de {len(nulos)}   ->  p empirico = {(peor+1)/(len(nulos)+1):.4f}')
    print(f'   el real esta a {(b0 - nulos.mean())/nulos.std():.1f} desvios '
          f'de la media nula')
    pd.DataFrame({'coef_nulo': nulos}).to_csv(
        '/root/georef/militar/placebo_espacial.csv', index=False)


if __name__ == '__main__':
    main()
