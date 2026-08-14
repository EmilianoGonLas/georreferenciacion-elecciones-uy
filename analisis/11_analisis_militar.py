"""
Hipotesis alternativa para la geografia de Cabildo Abierto en 2019:
no el delito, sino la presencia militar. CA nace de un comandante en jefe
destituido y su voto podria concentrarse donde hay guarniciones, familias
militares y retirados.

Se prueba en cinco cortes, de mas grueso a mas exigente:
  A. cobertura: cuantas localidades con unidad del Ejercito tienen predio en OSM
  B. distancia al predio militar mas cercano vs % CA 2019, a nivel pais
  C. lo mismo dentro de cada departamento (descuenta el nivel departamental)
  D. tramos de distancia, que no impone forma funcional
  E. sobre-desempeno de CA respecto de la derecha previa (2014), que es el
     unico corte que aisla lo que CA agrego y no lo que la zona ya votaba
Placebos con PN, PC y FA: si el efecto es de CA y no de "zona conservadora",
solo CA deberia moverse.
"""

import os
import numpy as np
import pandas as pd
from scipy import stats

BASE = '/root/georef'
LOCALES = os.path.join(BASE, 'out/locales_todos.csv')
SITIOS = os.path.join(BASE, 'militar/sitios_militares.csv')
UNIDADES = os.path.join(BASE, 'militar/unidades_ejercito.csv')
OUT = os.path.join(BASE, 'militar')

MIN_HAB = 100


def hav(lat1, lon1, lat2, lon2):
    R = 6371.0088
    p1, p2 = np.radians(lat1), np.radians(lat2)
    dp = p2 - p1
    dl = np.radians(np.asarray(lon2) - np.asarray(lon1))
    a = np.sin(dp / 2) ** 2 + np.cos(p1) * np.cos(p2) * np.sin(dl / 2) ** 2
    return 2 * R * np.arcsin(np.sqrt(a))


def wcorr(x, y, w):
    """correlacion de Pearson ponderada, con p aproximado por n efectivo"""
    m = np.isfinite(x) & np.isfinite(y) & np.isfinite(w)
    x, y, w = np.asarray(x)[m], np.asarray(y)[m], np.asarray(w)[m]
    if len(x) < 10:
        return np.nan, np.nan, len(x)
    mx = np.average(x, weights=w)
    my = np.average(y, weights=w)
    cov = np.average((x - mx) * (y - my), weights=w)
    r = cov / np.sqrt(np.average((x - mx) ** 2, weights=w) *
                      np.average((y - my) ** 2, weights=w))
    n_ef = w.sum() ** 2 / (w ** 2).sum()
    t = r * np.sqrt(max(n_ef - 2, 1) / max(1 - r ** 2, 1e-12))
    p = 2 * (1 - stats.t.cdf(abs(t), max(n_ef - 2, 1)))
    return r, p, int(n_ef)


def demean(df, col, by, w):
    """resta la media ponderada del grupo: equivale a efecto fijo de grupo"""
    def f(s):
        ww = w.loc[s.index]
        return s - np.average(s, weights=ww)
    return df.groupby(by)[col].transform(f)


def distancias(loc, sitios):
    slat = sitios['lat'].values
    slng = sitios['lng'].values
    d = np.array([hav(a, b, slat, slng).min()
                  for a, b in zip(loc['lat'], loc['lng'])])
    return d


def main():
    loc = pd.read_csv(LOCALES).rename(
        columns={'Latitud': 'lat', 'Longitud': 'lng', 'DepartamentoNombre': 'Depto'})
    loc = loc.dropna(subset=['lat', 'lng'])
    sit = pd.read_csv(SITIOS)
    uni = pd.read_csv(UNIDADES)

    # ------------------------------------------------------------------ A
    print('=' * 78)
    print('A. COBERTURA DE LA CAPA DE SITIOS MILITARES')
    print('=' * 78)
    print(f'   predios en OSM tras limpiar: {len(sit)} '
          f'({(sit["fuerza"] == "ejercito").sum()} identificados como Ejercito)')
    print(f'   unidades en el despliegue oficial del Ejercito: {len(uni)}')
    print(f'   localidades distintas en el despliegue oficial: '
          f'{uni["localidad"].nunique()}')

    # centroide de cada localidad segun los locales de votacion
    loc['loc_norm'] = loc['Localidad'].astype(str).str.upper().str.strip()
    cen = (loc.groupby('loc_norm')[['lat', 'lng']].mean())
    uni['loc_norm'] = uni['localidad'].str.upper().str.strip()
    cubiertas, sin_osm = 0, []
    for l, g in uni.groupby('loc_norm'):
        if l not in cen.index:
            sin_osm.append((l, 'sin locales de votacion con ese nombre'))
            continue
        a, b = cen.loc[l, 'lat'], cen.loc[l, 'lng']
        dmin = hav(a, b, sit['lat'].values, sit['lng'].values).min()
        if dmin <= 12:
            cubiertas += 1
        else:
            sin_osm.append((l, f'predio mas cercano a {dmin:.0f} km'))
    print(f'\n   localidades con unidad oficial y predio OSM a <=12 km: '
          f'{cubiertas} de {uni["loc_norm"].nunique()}')
    if sin_osm:
        print('   sin cubrir:')
        for l, m in sin_osm:
            print(f'      {l[:34]:36} {m}')

    # ---------------------------------------------------------------- setup
    ele = {a: loc[loc['Eleccion'] == a].copy() for a in (2014, 2019, 2024)}
    for a, d in ele.items():
        d['dist_mil'] = distancias(d, sit)
        d['dist_ej'] = distancias(d, sit[sit['fuerza'] == 'ejercito'])
        d['log_dist'] = np.log1p(d['dist_mil'])

    d19 = ele[2019]
    d19 = d19[d19['TotalHabilitados'] >= MIN_HAB].copy()
    w = d19['TotalHabilitados']

    print('\n' + '=' * 78)
    print('B. DISTANCIA AL PREDIO MILITAR MAS CERCANO vs VOTO 2019 (pais)')
    print('=' * 78)
    print(f'   locales con >= {MIN_HAB} habilitados: {len(d19):,}')
    print(f'   distancia mediana al predio militar: {d19["dist_mil"].median():.1f} km')
    print(f'   {"lema":26} {"r pond.":>9} {"p":>8}   (con log de la distancia)')
    for c, lbl in [('Pct_Cabildo_Abierto', 'Cabildo Abierto'),
                   ('Pct_Partido_Nacional', 'Partido Nacional'),
                   ('Pct_Partido_Colorado', 'Partido Colorado'),
                   ('Pct_Frente_Amplio', 'Frente Amplio')]:
        r, p, n = wcorr(d19['log_dist'], d19[c], w)
        sig = '***' if p < .001 else '**' if p < .01 else '*' if p < .05 else ''
        print(f'   {lbl:26} {r:+9.3f} {p:8.4f} {sig}')

    print('\n' + '=' * 78)
    print('C. LO MISMO, DENTRO DE CADA DEPARTAMENTO (efecto fijo departamental)')
    print('=' * 78)
    dx = demean(d19, 'log_dist', 'Depto', w)
    for c, lbl in [('Pct_Cabildo_Abierto', 'Cabildo Abierto'),
                   ('Pct_Partido_Nacional', 'Partido Nacional'),
                   ('Pct_Partido_Colorado', 'Partido Colorado'),
                   ('Pct_Frente_Amplio', 'Frente Amplio')]:
        dy = demean(d19, c, 'Depto', w)
        r, p, n = wcorr(dx, dy, w)
        sig = '***' if p < .001 else '**' if p < .01 else '*' if p < .05 else ''
        print(f'   {lbl:26} {r:+9.3f} {p:8.4f} {sig}')

    print('\n' + '=' * 78)
    print('D. % DE CABILDO ABIERTO POR TRAMO DE DISTANCIA (2019, ponderado)')
    print('=' * 78)
    cortes = [0, 1, 2, 5, 10, 25, 1e9]
    etiq = ['< 1 km', '1 - 2 km', '2 - 5 km', '5 - 10 km', '10 - 25 km', '> 25 km']
    d19['tramo'] = pd.cut(d19['dist_mil'], cortes, labels=etiq, right=False)
    print(f'   {"tramo":12} {"locales":>8} {"habilitados":>13} {"CA":>8} {"PN":>8} '
          f'{"PC":>8} {"FA":>8}')
    for t in etiq:
        s = d19[d19['tramo'] == t]
        if not len(s):
            continue
        ww = s['TotalHabilitados']
        vals = [np.average(s[c], weights=ww) for c in
                ('Pct_Cabildo_Abierto', 'Pct_Partido_Nacional',
                 'Pct_Partido_Colorado', 'Pct_Frente_Amplio')]
        print(f'   {t:12} {len(s):8,} {int(ww.sum()):13,} ' +
              ''.join(f'{v:7.1f}%' for v in vals))
    nac = np.average(d19['Pct_Cabildo_Abierto'], weights=w)
    print(f'\n   promedio de estos locales: CA {nac:.1f}%')

    # ---------------------------------------------------------------- E
    print('\n' + '=' * 78)
    print('E. SOBRE-DESEMPENO DE CA RESPECTO DE LA DERECHA PREVIA (2014 -> 2019)')
    print('=' * 78)
    print('   CA no existia en 2014. Si su voto fuera solo "zona de derecha",')
    print('   se explicaria por el voto PN+PC de 2014 en el mismo local.')
    d14 = ele[2014]
    d14['der14'] = d14['Pct_Partido_Nacional'] + d14['Pct_Partido_Colorado']
    a = d14[['LocalMaestroID', 'der14', 'TotalHabilitados']].dropna(
        subset=['LocalMaestroID'])
    a = a.groupby('LocalMaestroID').agg(
        der14=('der14', 'mean'), hab14=('TotalHabilitados', 'sum')).reset_index()
    b = d19.dropna(subset=['LocalMaestroID']).copy()
    m = b.merge(a, on='LocalMaestroID', how='inner')
    m = m[m['TotalHabilitados'] >= MIN_HAB]
    wm = m['TotalHabilitados']
    print(f'\n   locales presentes en 2014 y 2019: {len(m):,}')

    r0, p0, _ = wcorr(m['der14'], m['Pct_Cabildo_Abierto'], wm)
    print(f'   corr(derecha 2014, CA 2019) = {r0:+.3f}  p={p0:.4f}')

    # residuo de CA tras descontar la derecha previa
    X = np.column_stack([np.ones(len(m)), m['der14'].values])
    W = np.diag(wm.values / wm.values.mean())
    beta = np.linalg.lstsq(X.T @ W @ X, X.T @ W @ m['Pct_Cabildo_Abierto'].values,
                           rcond=None)[0]
    m['ca_extra'] = m['Pct_Cabildo_Abierto'].values - X @ beta
    print(f'   modelo: CA2019 = {beta[0]:.2f} + {beta[1]:.3f} * derecha2014')

    r1, p1, _ = wcorr(m['log_dist'], m['ca_extra'], wm)
    print(f'\n   corr(log distancia militar, CA por encima de lo esperado) '
          f'= {r1:+.3f}  p={p1:.4f}')
    dxm = demean(m, 'log_dist', 'Depto', wm)
    dym = demean(m, 'ca_extra', 'Depto', wm)
    r2, p2, _ = wcorr(dxm, dym, wm)
    print(f'   idem, dentro de cada departamento                        '
          f'= {r2:+.3f}  p={p2:.4f}')

    m['tramo'] = pd.cut(m['dist_mil'], cortes, labels=etiq, right=False)
    print(f'\n   {"tramo":12} {"locales":>8} {"CA obs.":>9} {"CA esper.":>10} '
          f'{"exceso":>8}')
    for t in etiq:
        s = m[m['tramo'] == t]
        if len(s) < 5:
            continue
        ww = s['TotalHabilitados']
        obs = np.average(s['Pct_Cabildo_Abierto'], weights=ww)
        ex = np.average(s['ca_extra'], weights=ww)
        print(f'   {t:12} {len(s):8,} {obs:8.1f}% {obs-ex:9.1f}% {ex:+7.2f}')

    # ---------------------------------------------------------------- F
    print('\n' + '=' * 78)
    print('F. LOCALIDADES CON GUARNICION vs SIN GUARNICION (2019)')
    print('=' * 78)
    con = set(uni['loc_norm'])
    d19['guarnicion'] = d19['loc_norm'].isin(con)
    for g, lbl in [(True, 'con unidad del Ejercito'), (False, 'sin unidad')]:
        s = d19[d19['guarnicion'] == g]
        ww = s['TotalHabilitados']
        print(f'   {lbl:26} locales {len(s):5,}  habilitados {int(ww.sum()):9,}  '
              f'CA {np.average(s["Pct_Cabildo_Abierto"], weights=ww):5.2f}%')
    # dentro de departamento, para no comparar capitales contra parajes
    sub = d19.copy()
    sub['ca_dm'] = demean(sub, 'Pct_Cabildo_Abierto', 'Depto', w)
    for g, lbl in [(True, 'con unidad (desv. dpto.)'), (False, 'sin unidad (desv. dpto.)')]:
        s = sub[sub['guarnicion'] == g]
        ww = s['TotalHabilitados']
        print(f'   {lbl:26} {np.average(s["ca_dm"], weights=ww):+6.2f} pp')

    # ---------------------------------------------------------------- G
    print('\n' + '=' * 78)
    print('G. LOS 20 LOCALES MAS PROXIMOS A UN PREDIO MILITAR')
    print('=' * 78)
    top = d19.nsmallest(20, 'dist_mil')[
        ['NombreLocal', 'Localidad', 'Depto', 'dist_mil',
         'Pct_Cabildo_Abierto', 'TotalHabilitados']]
    print(f'   {"local":32} {"depto":14} {"km":>5} {"CA":>7} {"hab":>7}')
    for _, r in top.iterrows():
        print(f'   {str(r["NombreLocal"])[:30]:32} {str(r["Depto"])[:12]:14} '
              f'{r["dist_mil"]:5.2f} {r["Pct_Cabildo_Abierto"]:6.1f}% '
              f'{int(r["TotalHabilitados"]):7,}')

    # ---------------------------------------------------------------- H
    print('\n' + '=' * 78)
    print('H. ¿ES LA MILICIA O ES LA CENTRALIDAD URBANA?')
    print('=' * 78)
    print('   Los cuarteles estan en las capitales departamentales. Estar cerca de')
    print('   un cuartel es, casi por definicion, estar en el centro poblado. Se')
    print('   agregan dos controles y se mira si la distancia militar sobrevive.')

    # urbanidad: habilitados dentro de 5 km del local
    lat, lng, hab = d19['lat'].values, d19['lng'].values, d19['TotalHabilitados'].values
    dens = np.array([hab[hav(a, b, lat, lng) <= 5].sum() for a, b in zip(lat, lng)])
    d19['urbanidad'] = np.log(dens)

    # distancia a la localidad mas poblada del departamento
    cap = (d19.groupby(['Depto', 'loc_norm'])['TotalHabilitados'].sum()
           .reset_index().sort_values('TotalHabilitados', ascending=False)
           .drop_duplicates('Depto'))
    cxy = d19.groupby(['Depto', 'loc_norm'])[['lat', 'lng']].mean().reset_index()
    cap = cap.merge(cxy, on=['Depto', 'loc_norm'])
    cmap = {r['Depto']: (r['lat'], r['lng']) for _, r in cap.iterrows()}
    d19['dist_cap'] = [hav(a, b, *cmap[dp]) for a, b, dp in
                       zip(d19['lat'], d19['lng'], d19['Depto'])]
    d19['log_cap'] = np.log1p(d19['dist_cap'])
    print(f'\n   corr(dist. militar, dist. a la capital dptal.) = '
          f'{np.corrcoef(d19["log_dist"], d19["log_cap"])[0,1]:+.3f}')
    print(f'   corr(dist. militar, urbanidad)                 = '
          f'{np.corrcoef(d19["log_dist"], d19["urbanidad"])[0,1]:+.3f}')

    def mco(y, cols, etiqueta):
        X = [np.ones(len(d19))]
        nom = ['const']
        for dp in sorted(d19['Depto'].unique())[1:]:
            X.append((d19['Depto'] == dp).astype(float).values)
            nom.append(f'D_{dp}')
        for c in cols:
            X.append(d19[c].values)
            nom.append(c)
        X = np.column_stack(X)
        sw = np.sqrt(w.values)
        Xw, yw = X * sw[:, None], d19[y].values * sw
        beta, *_ = np.linalg.lstsq(Xw, yw, rcond=None)
        res = yw - Xw @ beta
        gl = len(d19) - X.shape[1]
        s2 = (res ** 2).sum() / gl
        cov = s2 * np.linalg.pinv(Xw.T @ Xw)
        se = np.sqrt(np.diag(cov))
        print(f'\n   {etiqueta}')
        for c in cols:
            i = nom.index(c)
            t = beta[i] / se[i]
            p = 2 * (1 - stats.t.cdf(abs(t), gl))
            sig = '***' if p < .001 else '**' if p < .01 else '*' if p < .05 else ''
            print(f'      {c:14} coef {beta[i]:+7.3f}  ee {se[i]:5.3f}  '
                  f'p {p:6.4f} {sig}')

    mco('Pct_Cabildo_Abierto', ['log_dist'],
        'CA 2019 ~ efecto fijo dptal. + distancia militar')
    mco('Pct_Cabildo_Abierto', ['log_dist', 'urbanidad'],
        '+ urbanidad (habilitados en 5 km)')
    mco('Pct_Cabildo_Abierto', ['log_dist', 'urbanidad', 'log_cap'],
        '+ distancia a la capital departamental')
    mco('Pct_Partido_Nacional', ['log_dist', 'urbanidad', 'log_cap'],
        'placebo, Partido Nacional con los mismos controles')
    mco('Pct_Frente_Amplio', ['log_dist', 'urbanidad', 'log_cap'],
        'placebo, Frente Amplio con los mismos controles')

    guardar = d19[['Eleccion', 'LocalKeyAnio', 'LocalMaestroID', 'NombreLocal',
                   'Localidad', 'Depto', 'lat', 'lng', 'dist_mil', 'dist_ej',
                   'guarnicion', 'urbanidad', 'dist_cap', 'TotalHabilitados', 'Pct_Cabildo_Abierto',
                   'Pct_Partido_Nacional', 'Pct_Partido_Colorado',
                   'Pct_Frente_Amplio']]
    guardar.to_csv(os.path.join(OUT, 'locales_distancia_militar.csv'), index=False)
    m[['LocalMaestroID', 'NombreLocal', 'Depto', 'dist_mil', 'der14',
       'Pct_Cabildo_Abierto', 'ca_extra', 'TotalHabilitados']].to_csv(
        os.path.join(OUT, 'ca_exceso_2019.csv'), index=False)
    print(f'\nguardado en {OUT}/')


if __name__ == '__main__':
    main()
