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

Desde la raíz del repositorio, al final:

```bash
Rscript scripts/join_balotaje.R --write          # columnas de balotaje
Rscript scripts/regeocodificar_padron.R --write  # re-ubica los locales mal geocodificados
Rscript scripts/validar_ubicaciones.R --write    # columnas Confianza y ConfianzaDetalle
```

`validar_ubicaciones.R` va siempre al final: `regeocodificar_padron.R` reescribe
las coordenadas y deja las columnas de confianza como estaban, así que después
de cada corrida hay que volver a validar. Tarda unos 4 minutos (geocodifica
todas las direcciones contra el padrón) y escribe también
`data/validacion_ubicaciones.csv` y `data/validacion_resumen.csv`. Sin
`--write` solo imprime el resumen. Usa `data/lugares_overture_uy.csv.gz`, que no
se versiona; para generarlo:

```bash
python3 scripts/bajar_lugares_overture.py        # lugares de Overture (pyarrow, pandas; S3 público)
```

`regeocodificar_padron.R` usa `data/direcciones_padron_uy.csv.gz` (puntos de
dirección de las intendencias con su localidad censal). Para regenerarlo:

```bash
python3 scripts/bajar_direcciones_overture.py    # -> raw/direcciones_overture_uy.csv
Rscript scripts/localidad_direcciones.R <loc_23_pg.gpkg> <localidades.csv>   # cartografía INE 2023
```

El archivo no se versiona porque Overture lo publica con licencia propietaria.
Hay una copia privada ya generada fuera del repositorio: si la tenés, copiala
a `data/` y no hace falta regenerarla.

Se puede correr de nuevo (por ejemplo después de agregar una línea a
`data/regeo_correcciones_manuales.csv`): parte siempre de las coordenadas de IDE
guardadas en `data/coordenadas_ide.csv`. Con `--prueba` mide el error contra
una muestra de locales que IDE ubicó bien, sin escribir nada.

Después del padrón ubica los centros educativos públicos en el punto de ANEP
(`scripts/ubicar_centros_anep.R`, lo carga solo) con `data/centros_anep_2026.csv`,
que sí se versiona (CC0). Para regenerarlo, bajar los GeoPackage de
*ANEP - Centros y oferta educativa* (DGEIP, DGES, DGETP y CFE) del catálogo de
datos abiertos a una carpeta y correr:

```bash
Rscript scripts/preparar_centros_anep.R <carpeta_con_los_gpkg>   # -> data/centros_anep_2026.csv (paquete sf)
```

Escribe también `data/qa_centros_anep.csv` (cada local educativo con su centro
de ANEP o el motivo por el que no se ubicó) y `data/revisar_ubicaciones.csv`
(locales para revisar a mano, con enlace al mapa). Para fijar un punto a mano,
completar `lat` y `lon` en `data/regeo_correcciones_manuales.csv`.

Control de calidad:

```bash
python3 qa_geo.py --entrada ../data/locales_todos.csv --salida ../data/qa.csv
python3 qa_cruzado.py            # consistencia de coordenadas entre elecciones
python3 qa_coord_repetida.py     # coordenadas espurias del geocodificador
python3 fix_depto_erroneo.py     # corrige los que caen en otro departamento
```

`geocode_worker.py` se parametriza por variables de entorno:
`GEO_INPUT`, `GEO_OUTPUT`, `GEO_CACHE`.
