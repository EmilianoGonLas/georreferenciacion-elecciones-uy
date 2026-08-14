"""
Corrige los locales que quedaron georreferenciados en un departamento que no es
el suyo, y para los que el geocodificador no ofrece ninguna alternativa dentro
del departamento correcto.

Criterio: es preferible un punto impreciso pero en el departamento correcto
(el centro del departamento) antes que una direccion exacta a 400 km. Estos
casos quedan marcados con precision "MUY BAJA (centro del departamento)" para
que se puedan excluir de cualquier analisis fino.

Se detectan por el propio flag del geocodificador (departamento_ok = False),
que es la senal inequivoca: el servicio devolvio una coincidencia difusa en
otro departamento (por ejemplo "MANANTIALES, Flores" -> Manantiales, Maldonado).
"""

import hashlib
import json
import os

import pandas as pd

BASE = '/root/georef'
OUT = os.path.join(BASE, 'out')
RESULTS = os.path.join(BASE, 'geocode_results.jsonl')
LOCALES = os.path.join(OUT, 'locales_2024.csv')


def main():
    loc = pd.read_csv(LOCALES)
    ok = loc[loc['TieneCoordenadas']].copy()

    best = {}
    for line in open(RESULTS, encoding='utf-8'):
        line = line.strip()
        if not line:
            continue
        d = json.loads(line)
        if d.get('status') == 'ok':
            best[d['loc_id']] = d

    ok['_k'] = [hashlib.md5(str(x).encode()).hexdigest()[:12] for x in ok['LocalID']]
    ok['_dep_ok'] = [best[k].get('departamento_ok', True) if k in best else True
                     for k in ok['_k']]

    # Centro de cada departamento calculado solo con los locales bien ubicados
    centros = (ok[ok['_dep_ok']]
               .groupby('Departamento')[['Latitud', 'Longitud']].median())

    malos = ok[~ok['_dep_ok']]
    print(f'locales en departamento equivocado: {len(malos)}')
    if not len(malos):
        return

    nuevas = []
    for _, r in malos.iterrows():
        c = centros.loc[r['Departamento']]
        print(f"  {r['DepartamentoNombre']:14} {str(r['Localidad'])[:22]:24} "
              f"{str(r['NombreLocal'])[:28]:30} "
              f"({r['Latitud']:.3f},{r['Longitud']:.3f}) -> ({c['Latitud']:.3f},{c['Longitud']:.3f})")
        nuevas.append({
            'loc_id': r['_k'],
            'lat': float(c['Latitud']),
            'lng': float(c['Longitud']),
            'tipo_match': 'DEPARTAMENTO',
            'metodo': 'centro_departamento_por_correccion',
            'query_usada': f"{r['Localidad']}, {r['DepartamentoNombre']}",
            'query_index': 99,
            'direccion_matched': f"centro de {r['DepartamentoNombre']}",
            'ranking': None,
            'departamento_ok': True,
            'localidad_ok': False,
            'status': 'ok',
        })

    with open(RESULTS, 'a', encoding='utf-8') as f:
        for n in nuevas:
            f.write(json.dumps(n, ensure_ascii=False) + '\n')
    print(f'\n{len(nuevas)} correcciones agregadas a {RESULTS}')


if __name__ == '__main__':
    main()
