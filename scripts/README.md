# Construcción del dataset

Orden de ejecución desde cero:

```bash
python3 unify.py                 # locales unicos del plan circuital 2024
python3 geocode_worker.py        # geocodifica (resumible, cachea las consultas)
python3 merge_final.py           # pega coordenadas al padron 2024
python3 prep_geocode_1419.py     # locales de 2014/2019, hereda coords de 2024
python3 geocode_worker.py        # geocodifica el residual
python3 build_geo_1419.py        # arma la tabla de coordenadas 2014/2019
python3 build_dataset.py         # dataset 2024
python3 build_multieleccion.py   # unifica las tres elecciones
```

Control de calidad:

```bash
python3 qa_geo.py --entrada ../data/locales_todos.csv --salida ../data/qa.csv
python3 qa_cruzado.py            # consistencia de coordenadas entre elecciones
python3 qa_coord_repetida.py     # coordenadas espurias del geocodificador
python3 fix_depto_erroneo.py     # corrige los que caen en otro departamento
```

`geocode_worker.py` se parametriza por variables de entorno:
`GEO_INPUT`, `GEO_OUTPUT`, `GEO_CACHE`.
