# Georreferenciación de elecciones nacionales · Uruguay 2014 · 2019 · 2024

Dataset **georreferenciado y verificado** de las tres elecciones nacionales
uruguayas **por local de votación** (7.755 puntos, 886 locales presentes en las
tres elecciones), con los scripts que lo construyen, dos informes de análisis y
un **visor Shiny** propio.

🔗 **Visor en vivo:** https://emilianogonzalez.shinyapps.io/elecciones-uruguay-circuitos/

![Visor georreferenciado — lema ganador por local de votación, 2024](docs/img/01_mapa_nacional.png)

Cada punto es un **local de votación**, coloreado por el lema más votado y
dimensionado por habilitados. Zoom a Montevideo:

![Detalle de Montevideo](docs/img/02_zoom_montevideo.png)

## Qué hay acá que no estaba

| | Antes | Ahora |
|---|---|---|
| Coordenadas | por localidad / sector | **por local de votación**, 7.755 puntos |
| Elecciones | 2014–2024 | 2014, 2019 y 2024 armonizadas en un solo esquema |
| Comparación entre años | por partido y unidad geográfica | **por local físico**, id maestro estable |
| Control de calidad de las coordenadas | — | 4 chequeos, con los errores corregidos |
| Verificación contra el escrutinio oficial | — | exacta en las tres elecciones |

| | 2014 | 2019 | 2024 |
|---|---|---|---|
| Circuitos escrutados | 7.037 | 7.229 | 7.352 |
| Locales de votación | 2.615 | 2.706 | 2.521 |
| Con coordenadas | 99,3% | 99,2% | 98,2% |
| Lemas | 7 | 11 | 11 |

**886 locales están en las tres elecciones.** Ese es el conjunto sobre el que se
puede comparar el mismo lugar en el tiempo: los números de circuito se redibujan
entre elecciones y no sirven para eso.

## Correr el visor

```r
install.packages(c("shiny","leaflet","dplyr","DT","scales","readr"))
shiny::runApp("R")
```

El visor lee `R/data/*.rds` si están; si no (por ejemplo en un clon recién
bajado), los genera desde los CSV versionados en el primer arranque.

Modos: lema ganador · % de un lema · plebiscitos 2024 · participación y otros
indicadores · **comparar dos elecciones** (swing del mismo local). Filtros por
departamento, mínimo de habilitados y precisión de la coordenada. Tabla y ranking
descargables.

La app no necesita cambios cuando cambian los datos: la lista de elecciones y de
lemas se deduce de la columna `Eleccion` y de las columnas `Votos_*`.

## Estructura

```
georreferenciacion/
├── R/            visor Shiny (global.R, ui.R, server.R) + data/ que consume
├── scripts/      construcción del dataset, geocodificación, control de calidad
├── analisis/     cruce con criminalidad por seccional policial
├── data/         salidas analíticas (maestro, largo, balotajes, reportes de QA)
└── docs/         Excel de 2024, plan de trabajo, informe de Cabildo Abierto
```

Los dos CSV que consume la app viven en `R/data/` para que el directorio sea
autocontenido y se pueda desplegar tal cual.

## Cómo se armó

1. **Geocodificación.** El plan circuital trae el local como texto libre
   (`"ESCUELA Nº 6 - LAVALLEJA 675"`), con formato distinto según el año. Se
   parsea nombre y dirección, se deduplica y se geocodifica una vez por local
   contra el servicio oficial de [IDE Uruguay](https://direcciones.ide.uy),
   replicando la coordenada a todos los circuitos de ese local.
2. **Armonización.** 29 grafías de partido a lo largo de los tres años se
   normalizan a 15 lemas canónicos; se unifican códigos de departamento y nombres
   de columna.
3. **Id maestro de local.** Se agrupa por dirección normalizada, descartando las
   direcciones que alojan más de dos nombres distintos y los nombres que aparecen
   en más de dos direcciones. Sin esos guardas, una calle sin numeración fusiona
   cuatro edificios y las 25 capillas homónimas de Montevideo colapsan en una.

## Control de calidad

Tres pasadas que encontraron y corrigieron errores reales:

- **Departamento equivocado.** El geocodificador aceptaba coincidencias de otro
  departamento y muchos topónimos se repiten en el país: una escuela de Artigas
  terminaba en Las Piedras, Canelones, a 490 km. 37 de 55 locales revisados se
  movieron más de 5 km.
- **Coordenadas espurias.** 42 puntos concentraban direcciones sin relación entre
  sí; el peor reunía 74 calles distintas de Montevideo, todas con precisión
  declarada alta. Afectaba 618 filas (8%) en las tres elecciones.
- **Consistencia entre elecciones.** El mismo local, geocodificado dos veces de
  forma independiente, coincide dentro de 300 m en el **99,8%** de los 2.561
  casos comparables. Es la validación más fuerte del conjunto.

Reportes en `data/qa_*.csv` y en la hoja *Control geografico* del Excel.

## Advertencias de uso

- **El plan circuital de 2014 no existe como archivo propio.** La Corte Electoral
  publica el mismo archivo en sus datasets de 2014 y de 2019 (mismo MD5);
  corresponde a 2019. Se usa igual para 2014 —cubre 99,93% de sus circuitos
  escrutados— y queda marcado en `FuentePlanCircuital`.
- **Los plebiscitos de 2014 y 2019 no están publicados por circuito.** Sólo 2024
  trae el SÍ desagregado. `TotalSoloSi` de los otros años **no** es el voto al SÍ:
  son los sobres que contenían únicamente esa hoja.
- **Dos medidas de participación.** `PctParticipacion` supera el 100% en 90
  circuitos rurales que reciben muchos votos observados; para comparar entre
  circuitos usar `PctParticipacionPropios`.
- **Porcentajes sobre votos válidos**, no sobre emitidos: el FA figura con 46,1%
  en 2024, no con el 43,9% que suele citar la prensa. Las dos bases están en el
  Excel.

## Verificación

Los totales reproducen exactamente el escrutinio definitivo en las tres
elecciones. El balotaje 2019 da 37.042 votos de diferencia, la cifra oficial.

## Qué explica la geografía de Cabildo Abierto

`analisis/` encadena tres pruebas sobre la irrupción de CA en 2019 (11,3% en su
primera elección, 2,6% en la siguiente). Detalle en `analisis/README.md`.

**El delito no la explica.** Cruce con las denuncias del Ministerio del Interior
(2,5 M de registros desde 2013) por seccional policial en los 12 meses previos a
cada elección, sobre la capa oficial de 280 seccionales: en niveles la
correlación es negativa (−0,40 con el bloque de la coalición, ponderada por
habilitados) por composición socioeconómica, y comparando cambio contra cambio se
desvanece (r ≈ −0,01). → `docs/cabildo_abierto_2019_delito.html`

**Tampoco a nivel individual.** Latinobarómetro 2024 (Uruguay, n = 1.200): ser
víctima sube el punitivismo y el punitivismo va con el voto de derecha, pero el
paso directo de víctima a voto de derecha es negativo (29% contra 46%).

**La geografía militar sí.** La distancia al predio militar más cercano predice el
voto a CA 2019 (coef. −2,15 sobre una media de 11,3%) con efecto fijo
departamental, urbanidad y distancia a la capital como controles. Sobrevive a
cuatro placebos institucionales, no existe en 2014 cuando CA no estaba en la
boleta, persiste proporcionalmente en 2024, es específico del Ejército y aparece
en 15 de 19 departamentos. Con errores estándar agrupados por localidad el EE pasa
de 0,09 a 0,39 y el coeficiente sigue a más de cinco EE de cero; en un placebo
espacial de 300 sorteos de cuarteles ficticios, ninguno lo alcanza.
→ `docs/cabildo_abierto_cuarteles.html`

Son asociaciones ecológicas: la unidad de análisis es el área, no la persona.

## Fuentes

- Corte Electoral: planes circuitales, totales por CRV, desglose de votos y balotajes.
- IDE Uruguay: servicio de direcciones geográficas.
- Ministerio del Interior: delitos denunciados y capa de seccionales policiales.
- Ejército Nacional: despliegue territorial.
- OpenStreetMap: predios militares y equipamiento público (placebos).
- Latinobarómetro 2024.
