"""
Control de calidad geografico de los locales georreferenciados.

Busca puntos que probablemente esten mal ubicados, sin necesidad de una capa
externa de referencia: se apoya en la consistencia interna del propio conjunto.
La idea es que los locales de un mismo departamento -y sobre todo de una misma
localidad- tienen que caer juntos; el que se va lejos del resto es sospechoso.

Controles, de mas grueso a mas fino:

  F1  fuera del bounding box de Uruguay
  F2  el geocodificador devolvio un departamento distinto al declarado
  F3  el punto cae en territorio de otro departamento: esta mas cerca del
      "tejido" de locales de otro departamento que del propio
  F4  lejos de la mediana de su localidad (solo si la localidad tiene >= 3 locales)
  F5  punto aislado: el vecino mas cercano del mismo departamento esta muy lejos
  F6  coordenada compartida con locales de OTRA localidad (el geocodificador
      cayo en un punto generico)

Sobre F3: no se usa la distancia al centro del departamento, porque los
departamentos son muy desparejos -Canelones concentra casi todo en el area
metropolitana y Tacuarembo esta disperso-, y ese test terminaba marcando como
sospechoso a cualquier local rural. En su lugar se mide la distancia al k-esimo
local mas cercano de cada departamento: si el punto esta claramente mas "adentro"
del tejido de otro departamento que del propio, ahi si hay algo mal. El test se
autocalibra y no necesita los poligonos departamentales.

Cada control suma severidad; la salida sale ordenada por severidad decreciente.

Uso:
    python3 qa_geo.py --entrada out/locales_2024.csv --salida out/qa_2024.csv
"""

import argparse
import hashlib
import json
import os

import numpy as np
import pandas as pd

# Bounding box de Uruguay con un margen chico
URU_LAT = (-35.20, -29.80)
URU_LON = (-58.60, -52.90)

R_TIERRA_KM = 6371.0


def haversine(lat1, lon1, lat2, lon2):
    """Distancia en km. Acepta escalares o arrays."""
    lat1, lon1, lat2, lon2 = map(np.radians, (lat1, lon1, lat2, lon2))
    dlat = lat2 - lat1
    dlon = lon2 - lon1
    a = np.sin(dlat / 2) ** 2 + np.cos(lat1) * np.cos(lat2) * np.sin(dlon / 2) ** 2
    return 2 * R_TIERRA_KM * np.arcsin(np.sqrt(np.clip(a, 0, 1)))


def dist_a_mediana(sub):
    """Distancia de cada punto a la mediana geografica del grupo."""
    mlat = sub['Latitud'].median()
    mlon = sub['Longitud'].median()
    return haversine(sub['Latitud'].values, sub['Longitud'].values, mlat, mlon)


def vecino_mas_cercano(sub):
    """Distancia al punto mas cercano del mismo grupo (NaN si el grupo tiene 1)."""
    n = len(sub)
    if n < 2:
        return np.full(n, np.nan)
    la = sub['Latitud'].values
    lo = sub['Longitud'].values
    # Matriz completa: los grupos son de a lo sumo unos cientos de puntos
    d = haversine(la[:, None], lo[:, None], la[None, :], lo[None, :])
    np.fill_diagonal(d, np.inf)
    return d.min(axis=1)


def umbral_robusto(v, k=4.0, minimo=5.0):
    """Umbral = mediana + k * MAD. Robusto a la presencia de los propios outliers."""
    v = np.asarray(v, dtype=float)
    v = v[np.isfinite(v)]
    if len(v) < 5:
        return np.inf
    med = np.median(v)
    mad = np.median(np.abs(v - med))
    if mad <= 0:
        mad = np.percentile(v, 75) - np.percentile(v, 25)
    if mad <= 0:
        return np.inf
    return max(med + k * 1.4826 * mad, minimo)


def cargar_flags_geocoder(jsonl_path):
    """departamento_ok / localidad_ok tal como los devolvio el geocodificador."""
    if not jsonl_path or not os.path.exists(jsonl_path):
        return {}
    best = {}
    with open(jsonl_path, encoding='utf-8') as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            try:
                d = json.loads(line)
            except Exception:
                continue
            if d.get('status') == 'ok':
                best[d['loc_id']] = d
    return best


def analizar(df, flags=None, id_col='LocalID'):
    d = df[df['Latitud'].notna() & df['Longitud'].notna()].copy().reset_index(drop=True)
    d['_f1_fuera_pais'] = ~(
        d['Latitud'].between(*URU_LAT) & d['Longitud'].between(*URU_LON))

    # F2 -- lo que opino el propio geocodificador.
    # El .jsonl se indexa por loc_id, que es el md5 de "Depto|Localidad|Local";
    # la tabla de locales trae ese mismo texto sin hashear en LocalID.
    if flags:
        claves = [hashlib.md5(str(x).encode('utf-8')).hexdigest()[:12] for x in d[id_col]]
        d['_f2_depto_geocoder'] = [
            (not flags[k].get('departamento_ok', True)) if k in flags else False
            for k in claves]
        d['_localidad_ok_geocoder'] = [
            flags[k].get('localidad_ok', True) if k in flags else True for k in claves]
        hallados = sum(1 for k in claves if k in flags)
        print(f'  (F2: {hallados}/{len(d)} locales cruzados con el .jsonl)')
    else:
        d['_f2_depto_geocoder'] = False
        d['_localidad_ok_geocoder'] = True

    # F3 -- el punto cae en territorio de otro departamento
    K = 5  # se mira el k-esimo vecino para no depender de un unico punto
    deptos = sorted(d['DepartamentoNombre'].dropna().unique())
    coords = {dep: (g['Latitud'].values, g['Longitud'].values)
              for dep, g in d.groupby('DepartamentoNombre')}

    dist_propio = np.full(len(d), np.nan)
    dist_mejor_otro = np.full(len(d), np.nan)
    depto_mejor = np.array([None] * len(d), dtype=object)

    la_all = d['Latitud'].values
    lo_all = d['Longitud'].values
    dep_all = d['DepartamentoNombre'].values

    for dep in deptos:
        dl, dn = coords[dep]
        # distancia de TODOS los puntos al k-esimo local mas cercano de este depto
        dm = haversine(la_all[:, None], lo_all[:, None], dl[None, :], dn[None, :])
        propio = (dep_all == dep)
        # para los del propio depto hay que excluirse a uno mismo
        dm_sorted = np.sort(dm, axis=1)
        k_propio = min(K, dm.shape[1] - 1)
        k_otro = min(K - 1, dm.shape[1] - 1)
        dk_propio = dm_sorted[:, k_propio] if dm.shape[1] > 1 else dm_sorted[:, 0]
        dk_otro = dm_sorted[:, k_otro]

        dist_propio[propio] = dk_propio[propio]
        cand = dk_otro.copy()
        cand[propio] = np.inf
        mejor = np.where(np.isnan(dist_mejor_otro) | (cand < dist_mejor_otro))
        dist_mejor_otro[mejor] = cand[mejor]
        depto_mejor[mejor] = dep

    d['dist_depto_km'] = np.round(dist_propio, 2)
    d['dist_otro_depto_km'] = np.round(dist_mejor_otro, 2)
    d['depto_mas_cercano'] = depto_mejor
    # Se exige que el otro departamento este netamente mas cerca (factor 3) y que
    # la diferencia sea grande en terminos absolutos (>10 km), para no marcar
    # locales legitimos pegados al limite departamental.
    d['_f3_lejos_depto'] = ((dist_propio > 3 * dist_mejor_otro) &
                            (dist_propio - dist_mejor_otro > 10))

    # F4 -- distancia a la mediana de la localidad
    d['dist_localidad_km'] = np.nan
    d['_f4_lejos_localidad'] = False
    for (dep, loc), sub in d.groupby(['DepartamentoNombre', 'Localidad']):
        if len(sub) < 3:
            continue
        dl = dist_a_mediana(sub)
        d.loc[sub.index, 'dist_localidad_km'] = dl
        d.loc[sub.index, '_f4_lejos_localidad'] = dl > umbral_robusto(dl, k=4.0, minimo=8.0)

    # F5 -- aislamiento dentro del departamento
    d['dist_vecino_km'] = np.nan
    d['_f5_aislado'] = False
    for dep, sub in d.groupby('DepartamentoNombre'):
        dv = vecino_mas_cercano(sub)
        d.loc[sub.index, 'dist_vecino_km'] = dv
        d.loc[sub.index, '_f5_aislado'] = dv > umbral_robusto(dv, k=5.0, minimo=15.0)

    # F6 -- misma coordenada exacta en localidades distintas
    key = (d['Latitud'].round(6).astype(str) + ',' + d['Longitud'].round(6).astype(str))
    d['_coord_key'] = key
    nloc = d.groupby('_coord_key')['Localidad'].nunique()
    d['_f6_coord_compartida'] = d['_coord_key'].map(nloc) > 1

    # Los puntos ubicados a proposito en el centro de la localidad no deben
    # penalizarse por estar lejos de la mediana de su localidad.
    es_centroide = d['Precision'].astype(str).str.startswith('BAJA')
    d.loc[es_centroide, '_f4_lejos_localidad'] = False
    d.loc[es_centroide, '_f6_coord_compartida'] = False

    pesos = {
        '_f1_fuera_pais': 100,
        '_f2_depto_geocoder': 40,
        '_f3_lejos_depto': 50,
        '_f4_lejos_localidad': 35,
        '_f5_aislado': 10,
        '_f6_coord_compartida': 8,
    }
    d['severidad'] = sum(d[c].astype(int) * w for c, w in pesos.items())

    etiquetas = {
        '_f1_fuera_pais': 'fuera del pais',
        '_f2_depto_geocoder': 'depto distinto segun geocodificador',
        '_f3_lejos_depto': 'cae en territorio de otro departamento',
        '_f4_lejos_localidad': 'lejos del resto de su localidad',
        '_f5_aislado': 'punto aislado',
        '_f6_coord_compartida': 'coordenada compartida con otra localidad',
    }
    d['motivos'] = [
        '; '.join(lbl for c, lbl in etiquetas.items() if row[c])
        for _, row in d.iterrows()]

    return d


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--entrada', required=True)
    ap.add_argument('--salida', required=True)
    ap.add_argument('--jsonl', default=None)
    ap.add_argument('--id-col', default='LocalID')
    args = ap.parse_args()

    df = pd.read_csv(args.entrada)
    flags = cargar_flags_geocoder(args.jsonl)
    d = analizar(df, flags, id_col=args.id_col)

    sosp = d[d['severidad'] > 0].sort_values('severidad', ascending=False)

    cols = [c for c in ['Departamento', 'DepartamentoNombre', 'Localidad', 'NombreLocal',
                        'DireccionLocal', 'Latitud', 'Longitud', 'Precision',
                        'TotalHabilitados', 'CantidadCircuitos',
                        'dist_depto_km', 'dist_otro_depto_km', 'depto_mas_cercano',
                        'dist_localidad_km', 'dist_vecino_km',
                        'severidad', 'motivos', args.id_col] if c in sosp.columns]
    sosp[cols].round(2).to_csv(args.salida, index=False)

    print(f'analizados      : {len(d)}')
    print(f'sospechosos     : {len(sosp)}  ({100*len(sosp)/max(len(d),1):.1f}%)')
    print()
    for c, lbl in [('_f1_fuera_pais', 'fuera del pais'),
                   ('_f2_depto_geocoder', 'depto distinto (geocodificador)'),
                   ('_f3_lejos_depto', 'territorio de otro departamento'),
                   ('_f4_lejos_localidad', 'lejos de su localidad'),
                   ('_f5_aislado', 'punto aislado'),
                   ('_f6_coord_compartida', 'coordenada compartida')]:
        print(f'  {lbl:34s} {int(d[c].sum()):>5}')
    print()
    print('--- top 15 por severidad ---')
    ver = [c for c in ['DepartamentoNombre', 'Localidad', 'NombreLocal',
                       'depto_mas_cercano', 'dist_localidad_km', 'severidad', 'motivos']
           if c in sosp.columns]
    print(sosp[ver].head(15).to_string(index=False, max_colwidth=38))
    print(f'\nGuardado en {args.salida}')


if __name__ == '__main__':
    main()
