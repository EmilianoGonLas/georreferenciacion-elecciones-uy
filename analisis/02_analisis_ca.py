"""
Analisis: donde fue fuerte Cabildo Abierto en su aparicion (2019) y que relacion
tiene con la criminalidad previa a la eleccion.

Construye el panel seccional x eleccion y corre las correlaciones a los dos
niveles acordados (seccional y local de votacion), reportando ambas.
"""

import os
import sys

import numpy as np
import pandas as pd
from scipy import stats

BASE = '/root/georef'
OUT = os.path.join(BASE, 'crimen', 'out')

DELITOS_VIOLENTOS = ['RAPIÑA', 'HOMICIDIO', 'LESIONES']
TODOS_DELITOS = ['RAPIÑA', 'HOMICIDIO', 'LESIONES', 'HURTO', 'VIOLENCIA DOMÉSTICA']

# Bloque de la coalicion segun el anio (acordado: PN+PC+CA, y CA aparte)
COALICION = {
    2014: ['Votos_Partido_Nacional', 'Votos_Partido_Colorado', 'Votos_Partido_Independiente'],
    2019: ['Votos_Partido_Nacional', 'Votos_Partido_Colorado', 'Votos_Cabildo_Abierto',
           'Votos_Partido_Independiente', 'Votos_Partido_de_la_Gente'],
    2024: ['Votos_Partido_Nacional', 'Votos_Partido_Colorado', 'Votos_Cabildo_Abierto',
           'Votos_Partido_Independiente'],
}


def construir_panel():
    loc = pd.read_csv(os.path.join(OUT, 'locales_seccional.csv'))
    loc = loc[loc['sec_id'].notna()].copy()

    vote_cols = [c for c in loc.columns if c.startswith('Votos_')]
    suma = ['TotalHabilitados', 'TotalVotosEmitidos', 'TotalVotosLemas'] + vote_cols

    sec = (loc.groupby(['Eleccion', 'sec_id'], as_index=False)[suma].sum())
    ref = (loc.sort_values('TotalHabilitados', ascending=False)
              .drop_duplicates(['Eleccion', 'sec_id'])
              [['Eleccion', 'sec_id', 'DeptoNombre', 'SECCION', 'NOMBRE_1']])
    sec = sec.merge(ref, on=['Eleccion', 'sec_id'], how='left')
    sec['n_locales'] = (loc.groupby(['Eleccion', 'sec_id']).size()
                        .reset_index(drop=True).values)

    # delitos de la ventana previa
    d = pd.read_csv(os.path.join(OUT, 'delitos_seccional.csv'))
    w = d.pivot_table(index=['Eleccion', 'sec_id'], columns='DELITO',
                      values='eventos', fill_value=0).reset_index()
    w.columns.name = None
    sec = sec.merge(w, on=['Eleccion', 'sec_id'], how='left')
    for c in TODOS_DELITOS:
        if c not in sec.columns:
            sec[c] = 0
        sec[c] = sec[c].fillna(0)

    sec['Violentos'] = sec[DELITOS_VIOLENTOS].sum(axis=1)
    sec['TotalDelitos'] = sec[TODOS_DELITOS].sum(axis=1)

    # tasas por 1.000 habilitados (denominador acordado)
    for c in TODOS_DELITOS + ['Violentos', 'TotalDelitos']:
        sec['tasa_' + c.replace(' ', '_')] = np.where(
            sec['TotalHabilitados'] > 0,
            1000 * sec[c] / sec['TotalHabilitados'], np.nan)

    # porcentajes de voto
    for c in vote_cols:
        sec['pct_' + c.replace('Votos_', '')] = np.where(
            sec['TotalVotosLemas'] > 0, 100 * sec[c] / sec['TotalVotosLemas'], np.nan)

    sec['pct_Coalicion'] = np.nan
    for anio, cols in COALICION.items():
        m = sec['Eleccion'] == anio
        presentes = [c for c in cols if c in sec.columns]
        sec.loc[m, 'pct_Coalicion'] = np.where(
            sec.loc[m, 'TotalVotosLemas'] > 0,
            100 * sec.loc[m, presentes].sum(axis=1) / sec.loc[m, 'TotalVotosLemas'],
            np.nan)
    return sec, loc, vote_cols


def r(x, y):
    m = np.isfinite(x) & np.isfinite(y)
    if m.sum() < 10:
        return np.nan, np.nan, int(m.sum())
    rr, p = stats.pearsonr(x[m], y[m])
    return rr, p, int(m.sum())


def main():
    sec, loc, vote_cols = construir_panel()
    sec.to_csv(os.path.join(OUT, 'seccional_panel.csv'), index=False)
    print(f'panel seccional x eleccion: {sec.shape}\n')

    s19 = sec[sec['Eleccion'] == 2019].copy()
    print('=' * 78)
    print('1. DONDE FUE FUERTE CABILDO ABIERTO EN 2019')
    print('=' * 78)
    nac = (100 * s19['Votos_Cabildo_Abierto'].sum() / s19['TotalVotosLemas'].sum())
    print(f'promedio nacional CA 2019 (sobre validos): {nac:.2f}%\n')

    print('--- 15 seccionales con mas % de CA ---')
    top = s19.nlargest(15, 'pct_Cabildo_Abierto')
    print(top[['DeptoNombre', 'SECCION', 'NOMBRE_1', 'TotalHabilitados',
               'pct_Cabildo_Abierto', 'tasa_Violentos']].round(2).to_string(index=False))

    print('\n--- % de CA por departamento ---')
    dep = (s19.groupby('DeptoNombre')
              .apply(lambda g: pd.Series({
                  'pct_CA': 100 * g['Votos_Cabildo_Abierto'].sum() / g['TotalVotosLemas'].sum(),
                  'habilitados': g['TotalHabilitados'].sum(),
                  'tasa_violentos': 1000 * g['Violentos'].sum() / g['TotalHabilitados'].sum(),
              }), include_groups=False)
              .sort_values('pct_CA', ascending=False).round(2))
    print(dep.to_string())

    print('\n' + '=' * 78)
    print('2. CA 2019 vs CRIMINALIDAD PREVIA  (nivel seccional, n=%d)' % len(s19))
    print('=' * 78)
    print(f"{'variable de delito':28} {'r':>8} {'p':>10} {'n':>6}")
    for c in ['tasa_RAPIÑA', 'tasa_HOMICIDIO', 'tasa_HURTO', 'tasa_LESIONES',
              'tasa_VIOLENCIA_DOMÉSTICA', 'tasa_Violentos', 'tasa_TotalDelitos']:
        rr, p, n = r(s19[c].values, s19['pct_Cabildo_Abierto'].values)
        sig = '***' if p < .001 else '**' if p < .01 else '*' if p < .05 else ''
        print(f'{c:28} {rr:8.3f} {p:10.4f} {n:6d} {sig}')

    print('\n--- lo mismo para el bloque de la coalicion y para el FA ---')
    for v in ['pct_Coalicion', 'pct_Frente_Amplio', 'pct_Partido_Nacional']:
        rr, p, n = r(s19['tasa_Violentos'].values, s19[v].values)
        sig = '***' if p < .001 else '**' if p < .01 else '*' if p < .05 else ''
        print(f'  tasa_Violentos vs {v:24} r={rr:6.3f} p={p:.4f} {sig}')

    print('\n' + '=' * 78)
    print('3. CAMBIO vs CAMBIO  (la especificacion creible)')
    print('=' * 78)
    piv = sec.pivot_table(index='sec_id',
                          columns='Eleccion',
                          values=['pct_Coalicion', 'pct_Cabildo_Abierto',
                                  'pct_Frente_Amplio', 'tasa_Violentos',
                                  'tasa_RAPIÑA', 'TotalHabilitados'])
    d = pd.DataFrame(index=piv.index)
    d['d_coalicion_1419'] = piv[('pct_Coalicion', 2019)] - piv[('pct_Coalicion', 2014)]
    d['d_coalicion_1924'] = piv[('pct_Coalicion', 2024)] - piv[('pct_Coalicion', 2019)]
    d['d_ca_1924'] = piv[('pct_Cabildo_Abierto', 2024)] - piv[('pct_Cabildo_Abierto', 2019)]
    d['ca_2019'] = piv[('pct_Cabildo_Abierto', 2019)]
    d['d_viol_1419'] = piv[('tasa_Violentos', 2019)] - piv[('tasa_Violentos', 2014)]
    d['d_viol_1924'] = piv[('tasa_Violentos', 2024)] - piv[('tasa_Violentos', 2019)]
    d['d_rap_1419'] = piv[('tasa_RAPIÑA', 2019)] - piv[('tasa_RAPIÑA', 2014)]
    d['hab_2019'] = piv[('TotalHabilitados', 2019)]
    d.to_csv(os.path.join(OUT, 'seccional_cambios.csv'))

    pares = [
        ('d_viol_1419', 'd_coalicion_1419', 'Δ delito violento 14→19  vs  Δ coalición 14→19'),
        ('d_rap_1419', 'd_coalicion_1419', 'Δ rapiñas 14→19          vs  Δ coalición 14→19'),
        ('d_viol_1419', 'ca_2019', 'Δ delito violento 14→19  vs  % CA 2019'),
        ('d_rap_1419', 'ca_2019', 'Δ rapiñas 14→19          vs  % CA 2019'),
        ('d_viol_1924', 'd_coalicion_1924', 'Δ delito violento 19→24  vs  Δ coalición 19→24'),
        ('d_viol_1924', 'd_ca_1924', 'Δ delito violento 19→24  vs  Δ CA 19→24'),
    ]
    print(f"{'relacion':52} {'r':>8} {'p':>10} {'n':>6}")
    for a, b, lbl in pares:
        rr, p, n = r(d[a].values, d[b].values)
        sig = '***' if p < .001 else '**' if p < .01 else '*' if p < .05 else ''
        print(f'{lbl:52} {rr:8.3f} {p:10.4f} {n:6d} {sig}')

    print('\n' + '=' * 78)
    print('4. MISMO ANALISIS A NIVEL DE LOCAL DE VOTACION')
    print('=' * 78)
    l19 = loc[loc['Eleccion'] == 2019].copy()
    dsec = sec[sec['Eleccion'] == 2019][['sec_id', 'tasa_Violentos', 'tasa_RAPIÑA']]
    l19 = l19.merge(dsec, on='sec_id', how='left')
    l19['pct_CA'] = np.where(l19['TotalVotosLemas'] > 0,
                             100 * l19['Votos_Cabildo_Abierto'] / l19['TotalVotosLemas'], np.nan)
    for c in ['tasa_Violentos', 'tasa_RAPIÑA']:
        rr, p, n = r(l19[c].values, l19['pct_CA'].values)
        sig = '***' if p < .001 else '**' if p < .01 else '*' if p < .05 else ''
        print(f'  {c:18} vs %CA 2019   r={rr:6.3f} p={p:.4f} n={n} {sig}')
    print('  (el delito es constante dentro de cada seccional: este n esta inflado,')
    print('   la inferencia valida es la del nivel seccional de arriba)')


if __name__ == '__main__':
    main()
