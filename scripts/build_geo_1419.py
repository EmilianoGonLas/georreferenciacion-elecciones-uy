"""
Arma la tabla de locales georreferenciados de 2014/2019, combinando:
  - los 950 que heredaron coordenada de un local de 2024 (mismo edificio)
  - los 1.774 geocodificados en esta etapa
"""

import json
import os
import sys

import pandas as pd

sys.path.insert(0, '/root/georef')
from parse_locales import DEPT_NOMBRE

BASE = '/root/georef'
OUT = os.path.join(BASE, 'out')

PRECISION = {
    'ESQUINA': 'ALTA (esquina)',
    'CALLEyPORTAL': 'ALTA (número de puerta)',
    'POI': 'ALTA (punto de interés)',
    'MANZANAySOLAR': 'MEDIA (manzana/solar)',
    'CALLE': 'MEDIA (centro de calle)',
    'LOCALIDAD': 'BAJA (centro de localidad)',
    'DEPARTAMENTO': 'MUY BAJA (centro del departamento)',
}


def main():
    u = pd.read_csv(os.path.join(OUT, 'locales_1419_unicos.csv'))

    best = {}
    with open(os.path.join(OUT, 'geocode_results_1419.jsonl'), encoding='utf-8') as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            d = json.loads(line)
            if d.get('status') == 'ok':
                best[d['loc_id']] = d

    lat, lng, prec, tipo, dirm, origen = [], [], [], [], [], []
    for _, r in u.iterrows():
        if pd.notna(r.get('origen_coord')):
            # heredado de un local de 2024 ya georreferenciado
            lat.append(r['Latitud']); lng.append(r['Longitud'])
            prec.append(r['Precision']); tipo.append(r['TipoCoincidencia'])
            dirm.append(r['DireccionEncontrada']); origen.append(r['origen_coord'])
        else:
            d = best.get(r['loc_id'])
            if d:
                lat.append(d['lat']); lng.append(d['lng'])
                prec.append(PRECISION.get(d['tipo_match'], 'MEDIA'))
                tipo.append(d['tipo_match']); dirm.append(d['direccion_matched'])
                origen.append('geocodificado')
            else:
                lat.append(None); lng.append(None)
                prec.append('SIN DATO (no encontrado)')
                tipo.append(None); dirm.append(None); origen.append(None)

    g = u[['loc_id', 'Departamento', 'Localidad', 'Local', 'nombre',
           'direccion_clean']].copy()
    g = g.rename(columns={'loc_id': 'LocalID', 'Local': 'LocalRaw',
                          'nombre': 'NombreLocal', 'direccion_clean': 'DireccionLocal'})
    g['DepartamentoNombre'] = g['Departamento'].map(DEPT_NOMBRE)
    g['Latitud'] = lat
    g['Longitud'] = lng
    g['Precision'] = prec
    g['TipoCoincidencia'] = tipo
    g['DireccionEncontrada'] = dirm
    g['OrigenCoordenada'] = origen
    g['TieneCoordenadas'] = g['Latitud'].notna()

    g.to_csv(os.path.join(OUT, 'locales_1419_geo.csv'), index=False)

    print(f'locales 2014/2019      : {len(g)}')
    print(f'  con coordenadas      : {g["TieneCoordenadas"].sum()} '
          f'({100*g["TieneCoordenadas"].mean():.1f}%)')
    print(f'  sin coordenadas      : {(~g["TieneCoordenadas"]).sum()}')
    print('\norigen de la coordenada:')
    print(g['OrigenCoordenada'].value_counts(dropna=False).to_string())
    print('\nprecision:')
    print(g['Precision'].value_counts().to_string())


if __name__ == '__main__':
    main()
