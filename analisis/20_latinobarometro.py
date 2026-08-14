"""
Latinobarometro 2024: percepcion de inseguridad vs victimizacion, y su relacion
con el voto en Uruguay.

Complementa el analisis ecologico. Aquel mostro que a nivel territorial el delito
no predice el voto a la derecha; este mira el nivel individual, que es donde el
mecanismo teorico ("me robaron, entonces voto mano dura") tendria que operar.
Si tampoco aparece ahi, el resultado ecologico no es un artefacto de agregacion.

Variables usadas (Uruguay, n≈1.200):
  P50ST.A  victima de un delito en los ultimos 12 meses   -> victimizacion
  P51ST    frecuencia con que se preocupa de ser victima  -> miedo
  P49ST.A  la delincuencia aumento o disminuyo            -> percepcion
  P5STGBS  problema mas importante del pais               -> saliencia
  P39STGBS.A partido que votaria el domingo               -> voto
  FAMPART  familia del partido                            -> bloque ideologico
"""

import os
import re
import sys

import numpy as np
import pandas as pd
from scipy import stats

XLSX = '/tmp/lb2024/Latinobarometro_2024_ExcelText_esp_v20250817.xlsx'
OUT = '/root/georef/crimen/out'
os.makedirs(OUT, exist_ok=True)

COLS = {
    'IDENPA: País': 'pais',
    'REG: Región/ Provincia': 'region',
    'P50ST.A: Usted o su familia han sido víctimas de un delito en los últimos doce meses': 'victima',
    'P51ST: Frecuencia con la que se preocupa de que pueda llegar a ser víctima de un delito con violencia': 'miedo',
    'P49ST.A: La delincuencia ha aumentado o ha disminuido': 'percepcion',
    'P5STGBS: Problema más importante en el país': 'problema',
    'P39STGBS.A: Partido que votaría si este domingo hubiera elecciones.': 'voto',
    'P38STGBS: Hay algún partido político hacia el cual se siente más cercano': 'cercania',
    'FAMPART: Familia Partido Político': 'familia',
    'S1: Sexo': 'sexo',
    'S2: Edad': 'edad',
    'P16ST: Autoubicación en escala Izquierda-Derecha': 'ideologia',
    'P9NOIJ: Se justifica o no se justifica: Juzgar por un delito a un joven menor de 15 años como un adulto': 'mano_dura',
    'TAMCIUD: Tamaño de hábitat': 'habitat',
    'DIAREAL: Día de realización': 'dia',
    'MESREAL: Mes de realización': 'mes',
    'WT: Ponderación': 'wt',
}

# Bloques en Uruguay. Los valores vienen prefijados por pais y con sigla
# ("UY: PARTIDO NACIONAL (PN)"), asi que se buscan por subcadena, no por igualdad.
DERECHA = r'PARTIDO NACIONAL|PARTIDO COLORADO|CABILDO ABIERTO'
IZQUIERDA = r'FRENTE AMPLIO'


def limpiar(s):
    return str(s).strip().upper()


def cargar():
    d = pd.read_excel(XLSX, sheet_name='Data')
    disp = {c: n for c, n in COLS.items() if c in d.columns}
    faltan = set(COLS) - set(disp)
    if faltan:
        print('AVISO, columnas no encontradas:')
        for f in faltan:
            print('   ', f[:80])
    d = d[list(disp)].rename(columns=disp)
    return d


def main():
    d = cargar()
    print(f'\nencuesta completa: {len(d):,} casos, {d["pais"].nunique()} paises')

    uy = d[d['pais'].map(limpiar).str.contains('URUGUAY', na=False)].copy()
    print(f'Uruguay: {len(uy):,} casos')

    for c in ['victima', 'miedo', 'percepcion', 'problema', 'voto', 'familia']:
        if c in uy.columns:
            uy[c] = uy[c].map(limpiar)

    print('\n' + '=' * 78)
    print('1. VICTIMIZACION vs PERCEPCION  (la brecha que interesa)')
    print('=' * 78)
    for c, lbl in [('victima', 'Victima de un delito en 12 meses'),
                   ('miedo', 'Se preocupa de ser victima'),
                   ('percepcion', 'La delincuencia aumento/disminuyo')]:
        if c not in uy.columns:
            continue
        v = uy[c].value_counts(dropna=False)
        print(f'\n{lbl}:')
        for k, n in v.head(8).items():
            print(f'   {str(k)[:48]:50} {n:>5}  {100*n/len(uy):5.1f}%')

    print('\n' + '=' * 78)
    print('2. PROBLEMA MAS IMPORTANTE DEL PAIS')
    print('=' * 78)
    p = uy['problema'].value_counts()
    for k, n in p.head(10).items():
        print(f'   {str(k)[:52]:54} {n:>5}  {100*n/len(uy):5.1f}%')

    # comparacion regional de la saliencia del delito
    d['_prob'] = d['problema'].map(limpiar)
    es_delito = d['_prob'].str.contains('DELINCUENCIA|SEGURIDAD PUBLICA|VIOLENCIA', na=False)
    reg = (d.assign(delito=es_delito).groupby(d['pais'].map(limpiar))['delito']
             .mean().mul(100).sort_values(ascending=False))
    print('\n--- % que menciona delincuencia/seguridad como principal problema, por pais ---')
    for k, v in reg.items():
        marca = '  <<<' if 'URUGUAY' in k else ''
        print(f'   {k[:26]:28} {v:5.1f}%{marca}')

    print('\n' + '=' * 78)
    print('3. ¿PREDICE EL VOTO?  (nivel individual, Uruguay)')
    print('=' * 78)
    print('\nvoto declarado:')
    for k, n in uy['voto'].value_counts().head(8).items():
        print(f'   {str(k)[:44]:46} {n:>5}  {100*n/len(uy):5.1f}%')

    uy['bloque'] = np.where(uy['voto'].str.contains(DERECHA, na=False, regex=True), 'derecha',
                     np.where(uy['voto'].str.contains(IZQUIERDA, na=False, regex=True),
                              'izquierda', 'otro/ninguno'))
    uy['es_derecha'] = (uy['bloque'] == 'derecha').astype(int)
    uy['es_victima'] = uy['victima'].str.contains('^SI|^SÍ', na=False).astype(int)
    uy['mucho_miedo'] = uy['miedo'].str.contains('TODO EL TIEMPO|ALGUNAS VECES', na=False).astype(int)
    uy['cree_aumento'] = uy['percepcion'].str.contains('AUMENT', na=False).astype(int)
    uy['delito_es_problema'] = uy['problema'].str.contains(
        'DELINCUENCIA|SEGURIDAD PUBLICA|VIOLENCIA', na=False).astype(int)

    # solo quienes declaran un voto de alguno de los dos bloques
    part = uy[uy['bloque'].isin(['derecha', 'izquierda'])].copy()
    print(f'\ncasos con voto a derecha o izquierda: {len(part)}')

    print(f'\n{"predictor":30} {"% derecha si SI":>16} {"% derecha si NO":>16} {"dif":>8} {"p":>8}')
    for c, lbl in [('es_victima', 'Fue victima de delito'),
                   ('mucho_miedo', 'Teme ser victima'),
                   ('cree_aumento', 'Cree que el delito subio'),
                   ('delito_es_problema', 'Delito = principal problema')]:
        a = part.loc[part[c] == 1, 'es_derecha']
        b = part.loc[part[c] == 0, 'es_derecha']
        if len(a) < 15 or len(b) < 15:
            print(f'{lbl:30} (pocos casos: {len(a)}/{len(b)})')
            continue
        tab = pd.crosstab(part[c], part['es_derecha'])
        chi2, p, _, _ = stats.chi2_contingency(tab)
        sig = '***' if p < .001 else '**' if p < .01 else '*' if p < .05 else ''
        print(f'{lbl:30} {100*a.mean():15.1f}% {100*b.mean():15.1f}% '
              f'{100*(a.mean()-b.mean()):7.1f} {p:8.3f} {sig}')

    print('\n' + '=' * 78)
    print('3b. LO MISMO, PERO PARTIDO POR PARTIDO')
    print('=' * 78)
    print('   (leer en columna: entre los votantes de X, que % dice cada cosa)')
    ind = [('es_victima', 'fue victima'), ('mucho_miedo', 'teme'),
           ('cree_aumento', 'cree que subio'), ('delito_es_problema', 'delito = problema #1')]
    partidos = [p for p in uy['voto'].value_counts().index if p.startswith('UY:')][:4]
    print(f'\n{"":24}' + ''.join(f'{p.split(":")[1].strip()[:14]:>16}' for p in partidos))
    for c, lbl in ind:
        fila = f'{lbl:24}'
        for p in partidos:
            sub = uy.loc[uy['voto'] == p, c]
            fila += f'{100*sub.mean():15.1f}%'
        print(fila)
    fila = f'{"n":24}'
    for p in partidos:
        fila += f'{(uy["voto"] == p).sum():16d}'
    print(fila)

    print('\n' + '=' * 78)
    print('4. AUTOUBICACION IZQUIERDA-DERECHA (0=izq, 10=der)')
    print('=' * 78)
    uy['ideo'] = pd.to_numeric(uy['ideologia'], errors='coerce')
    uy.loc[(uy['ideo'] < 0) | (uy['ideo'] > 10), 'ideo'] = np.nan
    val = uy['ideo'].notna()
    print(f'   responden la escala: {val.sum()} de {len(uy)} ({100*val.mean():.0f}%)')
    print(f'   media Uruguay: {uy["ideo"].mean():.2f}')
    for c, lbl in ind:
        a = uy.loc[val & (uy[c] == 1), 'ideo']
        b = uy.loc[val & (uy[c] == 0), 'ideo']
        t, p = stats.ttest_ind(a, b, equal_var=False)
        sig = '***' if p < .001 else '**' if p < .01 else '*' if p < .05 else ''
        print(f'   {lbl:24} SI {a.mean():5.2f}  NO {b.mean():5.2f}  '
              f'dif {a.mean()-b.mean():+5.2f}  p={p:.3f} {sig}')

    print('\n' + '=' * 78)
    print('5. ACTITUD PUNITIVA: juzgar como adulto a un menor de 15')
    print('=' * 78)
    if 'mano_dura' in uy.columns:
        for k, n in uy['mano_dura'].value_counts().head(6).items():
            print(f'   {str(k)[:44]:46} {n:>5}  {100*n/len(uy):5.1f}%')
        # es una escala 1-10 con etiqueta ("10 Siempre se justifica")
        uy['punitivo'] = pd.to_numeric(
            uy['mano_dura'].str.extract(r'^\s*(\d+)')[0], errors='coerce')
        pv = uy['punitivo'].notna()
        print(f'\n   escala 1-10, responden {pv.sum()} de {len(uy)}, '
              f'media {uy["punitivo"].mean():.2f}')
        print(f'\n   punitivismo medio segun experiencia con el delito:')
        for c, lbl in ind:
            a = uy.loc[pv & (uy[c] == 1), 'punitivo']
            b = uy.loc[pv & (uy[c] == 0), 'punitivo']
            _, p = stats.ttest_ind(a, b, equal_var=False)
            sig = '***' if p < .001 else '**' if p < .01 else '*' if p < .05 else ''
            print(f'   {lbl:24} SI {a.mean():5.2f}  NO {b.mean():5.2f}  '
                  f'dif {a.mean()-b.mean():+5.2f}  p={p:.3f} {sig}')
        print(f'\n   punitivismo medio por bloque de voto:')
        for bl in ['derecha', 'izquierda', 'otro/ninguno']:
            s = uy.loc[pv & (uy['bloque'] == bl), 'punitivo']
            print(f'   {bl:24} {s.mean():5.2f}   (n={len(s)})')
        # el punto clave: el punitivismo, ¿viene del delito o de la ideologia?
        sub = uy[val & pv].copy()
        r_ideo = stats.pearsonr(sub['ideo'], sub['punitivo'])
        vv = uy[pv]
        r_vict = stats.pearsonr(vv['es_victima'], vv['punitivo'])
        print(f'\n   corr(punitivismo, ideologia der.) = {r_ideo[0]:+.3f}  p={r_ideo[1]:.4f}')
        print(f'   corr(punitivismo, victimizacion)  = {r_vict[0]:+.3f}  p={r_vict[1]:.4f}')

    if 'mes' in uy.columns:
        print(f'\ntrabajo de campo: meses {sorted(uy["mes"].dropna().unique().tolist())}, '
              f'ano {2024}')

    uy.to_csv(os.path.join(OUT, 'latinobarometro_uy_2024.csv'), index=False)
    reg.rename('pct_delito_principal_problema').to_csv(
        os.path.join(OUT, 'latinobarometro_saliencia_region.csv'))
    print(f'\nguardado en {OUT}/latinobarometro_uy_2024.csv')


if __name__ == '__main__':
    main()
