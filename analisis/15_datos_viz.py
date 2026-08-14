"""Reune en un JSON todos los numeros que usa el informe visual."""

import json
import os

import numpy as np
import pandas as pd
from scipy import stats

BASE = '/root/georef'
OUT = os.path.join(BASE, 'militar')
MIN_HAB = 100
CTRL = ['urbanidad', 'log_cap']


def hav(lat1, lon1, lat2, lon2):
    R = 6371.0088
    p1, p2 = np.radians(lat1), np.radians(lat2)
    dp = p2 - p1
    dl = np.radians(np.asarray(lon2) - np.asarray(lon1))
    a = np.sin(dp / 2) ** 2 + np.cos(p1) * np.cos(p2) * np.sin(dl / 2) ** 2
    return 2 * R * np.arcsin(np.sqrt(a))


def mco(d, w, y, cols):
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
    out = {}
    for c in cols:
        i = nom.index(c)
        t = beta[i] / se[i]
        out[c] = {'coef': float(beta[i]), 'se': float(se[i]),
                  'p': float(2 * (1 - stats.t.cdf(abs(t), gl)))}
    out['_r2'] = float(1 - (res ** 2).sum() / ((yw - yw.mean()) ** 2).sum())
    return out


def main():
    d19 = pd.read_csv(os.path.join(OUT, 'distancias_2019.csv'))
    d14 = pd.read_csv(os.path.join(OUT, 'distancias_2014.csv'))
    d24 = pd.read_csv(os.path.join(OUT, 'distancias_2024.csv'))
    todas = pd.read_csv(os.path.join(OUT, 'locales_distancias_todas.csv'))
    codep = pd.read_csv(os.path.join(OUT, 'coef_por_depto.csv'))
    sit = pd.read_csv(os.path.join(OUT, 'sitios_militares.csv'))
    uni = pd.read_csv(os.path.join(OUT, 'unidades_ejercito.csv'))

    w19 = d19['TotalHabilitados']
    R = {}
    R['meta'] = {
        'n_locales': int(len(d19)),
        'n_sitios': int(len(sit)),
        'n_sitios_ej': int((sit['fuerza'] == 'ejercito').sum()),
        'n_unidades': int(len(uni)),
        'n_localidades': int(uni['localidad'].nunique()),
        'ca19': float(np.average(d19['Pct_Cabildo_Abierto'], weights=w19)),
        'ca24': float(np.average(d24['Pct_Cabildo_Abierto'],
                                 weights=d24['TotalHabilitados'])),
        'mediana_km': float(d19['dist_mil'].median()),
    }

    # tramos
    cortes = [0, 1, 2, 5, 10, 25, 1e9]
    etiq = ['< 1', '1-2', '2-5', '5-10', '10-25', '> 25']
    d19['tramo'] = pd.cut(d19['dist_mil'], cortes, labels=etiq, right=False)
    d19['ca_dm'] = d19.groupby('Depto')['Pct_Cabildo_Abierto'].transform(
        lambda s: s - np.average(s, weights=w19.loc[s.index]))
    tr = []
    for t in etiq:
        s = d19[d19['tramo'] == t]
        ws = s['TotalHabilitados']
        tr.append({'tramo': t, 'n': int(len(s)), 'hab': int(ws.sum()),
                   'ca': float(np.average(s['Pct_Cabildo_Abierto'], weights=ws)),
                   'ca_dm': float(np.average(s['ca_dm'], weights=ws)),
                   'pn': float(np.average(s['Pct_Partido_Nacional'], weights=ws)),
                   'fa': float(np.average(s['Pct_Frente_Amplio'], weights=ws))})
    R['tramos'] = tr

    # instituciones placebo
    inst = []
    for c, lbl in [('log_mil', 'Cuartel'), ('log_pol', 'Comisaría'),
                   ('log_hosp', 'Hospital'), ('log_bomb', 'Bomberos'),
                   ('log_juzg', 'Juzgado')]:
        m = mco(todas, todas['TotalHabilitados'], 'Pct_Cabildo_Abierto', [c] + CTRL)
        inst.append({'inst': lbl, 'coef': m[c]['coef'], 'se': m[c]['se'],
                     'p': m[c]['p'], 'r2': m['_r2']})
    R['instituciones'] = inst

    # lemas, misma especificacion
    lem = []
    for y, lbl, base in [('Pct_Cabildo_Abierto', 'Cabildo Abierto', 'ca'),
                         ('Pct_Partido_Nacional', 'Partido Nacional', 'pn'),
                         ('Pct_Partido_Colorado', 'Partido Colorado', 'pc'),
                         ('Pct_Frente_Amplio', 'Frente Amplio', 'fa')]:
        m = mco(d19, w19, y, ['log_mil'] + CTRL)
        media = float(np.average(d19[y], weights=w19))
        lem.append({'lema': lbl, 'coef': m['log_mil']['coef'],
                    'se': m['log_mil']['se'], 'p': m['log_mil']['p'],
                    'media': media, 'rel': 100 * m['log_mil']['coef'] / media})
    R['lemas'] = lem

    # placebo temporal 2014 + 2024
    d14['der'] = d14['Pct_Partido_Nacional'] + d14['Pct_Partido_Colorado']
    tmp = []
    m = mco(d14, d14['TotalHabilitados'], 'der', ['log_mil'] + CTRL)
    tmp.append({'k': '2014 · PN+PC (CA no existía)', 'coef': m['log_mil']['coef'],
                'se': m['log_mil']['se'], 'p': m['log_mil']['p'],
                'media': float(np.average(d14['der'], weights=d14['TotalHabilitados']))})
    for dd, lbl in [(d19, '2019 · Cabildo Abierto'), (d24, '2024 · Cabildo Abierto')]:
        m = mco(dd, dd['TotalHabilitados'], 'Pct_Cabildo_Abierto', ['log_mil'] + CTRL)
        tmp.append({'k': lbl, 'coef': m['log_mil']['coef'], 'se': m['log_mil']['se'],
                    'p': m['log_mil']['p'],
                    'media': float(np.average(dd['Pct_Cabildo_Abierto'],
                                              weights=dd['TotalHabilitados']))})
    R['temporal'] = tmp

    # fuerzas
    fz = []
    for c, lbl in [('log_ej', 'Ejército'), ('log_otras', 'Armada y Fuerza Aérea')]:
        m = mco(d19, w19, 'Pct_Cabildo_Abierto', [c] + CTRL)
        fz.append({'k': lbl, 'coef': m[c]['coef'], 'se': m[c]['se'], 'p': m[c]['p']})
    m = mco(d19, w19, 'Pct_Cabildo_Abierto', ['log_ej', 'log_otras'] + CTRL)
    fz.append({'k': 'Ejército (compitiendo)', 'coef': m['log_ej']['coef'],
               'se': m['log_ej']['se'], 'p': m['log_ej']['p']})
    fz.append({'k': 'Armada/FA (compitiendo)', 'coef': m['log_otras']['coef'],
               'se': m['log_otras']['se'], 'p': m['log_otras']['p']})
    R['fuerzas'] = fz

    R['deptos'] = codep.sort_values('coef').to_dict('records')

    # nube de puntos: local a local, desviacion departamental
    sc = d19[['dist_mil', 'ca_dm', 'TotalHabilitados', 'Depto', 'NombreLocal',
              'Localidad', 'Pct_Cabildo_Abierto']].copy()
    sc = sc[sc['dist_mil'] < 60]
    R['scatter'] = [{'x': round(float(r['dist_mil']), 2),
                     'y': round(float(r['ca_dm']), 2),
                     'h': int(r['TotalHabilitados']),
                     'd': str(r['Depto']),
                     'n': str(r['NombreLocal'])[:34],
                     'l': str(r['Localidad'])[:22],
                     'c': round(float(r['Pct_Cabildo_Abierto']), 1)}
                    for _, r in sc.iterrows()]

    # latinobarometro
    lb = pd.read_csv('/root/georef/crimen/out/latinobarometro_uy_2024.csv')
    part = lb[lb['bloque'].isin(['derecha', 'izquierda'])]
    R['lb'] = {
        'n': int(len(lb)),
        'n_part': int(len(part)),
        'victima': float(100 * lb['es_victima'].mean()),
        'cree_aumento': float(100 * lb['cree_aumento'].mean()),
        'saliencia': float(100 * lb['delito_es_problema'].mean()),
        'punit_der': float(lb.loc[lb['bloque'] == 'derecha', 'punitivo'].mean()),
        'punit_izq': float(lb.loc[lb['bloque'] == 'izquierda', 'punitivo'].mean()),
        'punit_vict_si': float(lb.loc[lb['es_victima'] == 1, 'punitivo'].mean()),
        'punit_vict_no': float(lb.loc[lb['es_victima'] == 0, 'punitivo'].mean()),
        'der_si_victima': float(100 * part.loc[part['es_victima'] == 1,
                                               'es_derecha'].mean()),
        'der_no_victima': float(100 * part.loc[part['es_victima'] == 0,
                                               'es_derecha'].mean()),
        'der_si_saliencia': float(100 * part.loc[part['delito_es_problema'] == 1,
                                                 'es_derecha'].mean()),
        'der_no_saliencia': float(100 * part.loc[part['delito_es_problema'] == 0,
                                                 'es_derecha'].mean()),
    }

    json.dump(R, open(os.path.join(OUT, 'viz_militar.json'), 'w'),
              ensure_ascii=False)
    print('escrito viz_militar.json')
    print(json.dumps({k: v for k, v in R.items() if k != 'scatter'},
                     ensure_ascii=False, indent=1)[:3000])


if __name__ == '__main__':
    main()
