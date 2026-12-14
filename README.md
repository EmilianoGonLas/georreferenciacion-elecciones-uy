# Georreferenciación de elecciones nacionales · Uruguay 2014 · 2019 · 2024

Dataset **georreferenciado y verificado** de las tres elecciones nacionales
uruguayas **por local de votación** (7.755 puntos, 886 locales presentes en las
tres elecciones), con los scripts que lo construyen y un **visor Shiny** propio.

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
| Identificador de local | — | id maestro de local físico, estable entre elecciones |
| Control de calidad de las coordenadas | — | 4 chequeos, con los errores corregidos |
| Locales mal ubicados por el geocodificador | — | 1.201 direcciones re-ubicadas con los padrones de direcciones de las intendencias (Montevideo: 700 de 705) |
| Verificación contra el escrutinio oficial | — | exacta en las tres elecciones |

| | 2014 | 2019 | 2024 |
|---|---|---|---|
| Circuitos escrutados | 7.037 | 7.229 | 7.352 |
| Locales de votación | 2.615 | 2.706 | 2.521 |
| Con coordenadas | 99,3% | 99,2% | 98,2% |
| Con precisión ALTA (número de puerta o esquina) | 57,3% | 56,1% | 76,4% |
| Lemas | 7 | 11 | 11 |

**886 locales están en las tres elecciones** (mismo id maestro). El id sirve para
reconocer el edificio, no para medir cambios de voto: los circuitos se redibujan
y la asignación de votantes sigue el orden de la credencial, así que lo que se
mueve entre locales puede ser composición del padrón y no cambio de preferencia.
El dataset está pensado para ver la geografía del voto *dentro* de una elección.

## Correr el visor

```r
install.packages(c("shiny","leaflet","dplyr","DT","scales","readr"))
shiny::runApp("R")
```

El visor lee `R/data/*.rds` si están; si no (por ejemplo en un clon recién
bajado), los genera desde los CSV versionados en el primer arranque.

Modos: lema ganador · % de un lema · **balotaje (2ª vuelta)** · plebiscitos 2024 ·
participación y otros indicadores · **comparar dos elecciones** (exploratorio,
con la salvedad de arriba). Filtros por departamento, mínimo de habilitados y precisión de la
coordenada. Tabla y ranking descargables.

![Balotaje 2024 por local — ganador de la segunda vuelta](docs/img/03_balotaje.png)

La app no necesita cambios cuando cambian los datos: la lista de elecciones y de
lemas se deduce de la columna `Eleccion` y de las columnas `Votos_*`.

## Estructura

```
├── R/            visor Shiny (global.R, ui.R, server.R) + data/ que consume
├── scripts/      construcción del dataset, geocodificación, control de calidad
├── data/         salidas del dataset (maestro, largo, balotajes, reportes de QA)
└── docs/         Excel de 2024 y plan de trabajo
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

4. **Re-geocodificación con los padrones de direcciones.** Los locales que IDE
   dejó en el centro de su localidad o de una calle, o en un punto compartido
   con otros locales, se vuelven a ubicar contra los puntos de dirección
   oficiales de las intendencias (ver abajo).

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

## Corrección con los padrones de direcciones (diciembre 2026)

IDE no reconoció muchas direcciones de la Corte y las ubicó en el centro de la
localidad o de una calle. En Montevideo era grave: **todos los locales BAJA
estaban en un mismo punto del centro** (−34,8492; −56,1999), y 47 locales de
2014/2019 marcados "ALTA (número de puerta)" estaban todos en un mismo punto de
Casabó (−34,8911; −56,2927). En esos dos puntos falsos estaba la mitad de los
habilitados de la capital (49% en 2014 y 2019, 52% en 2024).

`scripts/regeocodificar_padron.R` vuelve a ubicar esos locales con los **puntos
de dirección oficiales de las 19 intendencias** (1,05 millones de números de
puerta, publicados en [Overture Maps](https://docs.overturemaps.org/guides/addresses/),
release 2026-11-18.0, tema *addresses*). No usa ningún servicio con clave.
Overture los recibe vía OpenAddresses y los marca con licencia
`LicenseRef-Proprietary`, así que **el padrón de direcciones no se versiona en
este repositorio**: se regenera con `scripts/bajar_direcciones_overture.py` y
`scripts/localidad_direcciones.R` (ver `scripts/README.md`). Lo que sí está son
las coordenadas resultantes de cada local de votación.

- Se corrige un local si IDE lo dejó con precisión BAJA, MUY BAJA, SIN DATO o
  MEDIA, o si comparte el punto con 2 o más locales de otra dirección. Los ALTA
  que no comparten punto no se tocan.
- Se busca la calle (con tolerancia a abreviaturas, iniciales y errores de una
  letra) solo dentro de la zona del local: todo Montevideo, o en el interior la
  localidad censal 2023 del INE con el nombre de la `Localidad` del plan más
  5 km alrededor del punto de IDE. Número de puerta: interpolado entre vecinos de
  la misma vereda. Esquina: el par de direcciones más cercano de las dos calles.
  Si número y esquina coinciden a menos de 250 m, vale el número.
- 12 direcciones de Montevideo que la Corte escribe distinto que el padrón se
  corrigen a mano en `data/regeo_correcciones_manuales.csv`, con nota.

| | 2014 | 2019 | 2024 |
|---|---|---|---|
| Locales re-ubicados | 641 | 647 | 581 |
| Circuitos re-ubicados | 2.410 | 2.425 | 2.262 |
| Locales BAJA o sin coordenada, antes → después | 40,2% → 26,3% | 40,7% → 27,1% | 30,7% → 14,4% |
| Montevideo: locales BAJA, antes → después | 230 → 2 | 230 → 2 | 269 → 0 |

**Precisión.** Con el mismo procedimiento se ubicó una muestra de 600 locales que
IDE sí tenía bien (ALTA y sin punto compartido): la diferencia mediana con IDE es
de 29 m en el interior y 53 m en Montevideo (P90: 243 m y 165 m). Entre los
locales presentes en 2019 y 2024 con al menos uno re-ubicado, el 95,7% queda a
menos de 300 m de su ubicación en la otra elección.

**Qué queda sin corregir.** En el interior se re-ubicaron 501 de las 2.168
direcciones marcadas: 625 no traen dirección en el plan circuital (solo el
nombre del local, por ejemplo "ESCUELA Nº 39") y en el resto la calle no aparece
en el padrón de esa localidad, algo común en escuelas rurales. Esos locales
conservan el punto de IDE. En Montevideo quedan 5 de 705 direcciones.

Las coordenadas originales de IDE están en `data/coordenadas_ide.csv`, y cada
dirección procesada, con el punto viejo y el nuevo, la calle y la esquina
encontradas y el método, en `data/qa_regeocodificacion.csv`. En los CSV del
visor, `TipoCoincidencia` empieza con `PADRON_` en los locales re-ubicados.
El Excel de `docs/` conserva las coordenadas de IDE.

## Advertencias de uso

- **El plan circuital de 2014 no existe como archivo propio.** La Corte Electoral
  publica el mismo archivo en sus datasets de 2014 y de 2019 (mismo MD5);
  corresponde a 2019. Se usa igual para 2014 —cubre 99,93% de sus circuitos
  escrutados— y queda marcado en `FuentePlanCircuital`.
- **Los plebiscitos de 2014 y 2019 no están publicados por circuito.** Sólo 2024
  trae el SÍ desagregado. `TotalSoloSi` de los otros años **no** es el voto al SÍ:
  son los sobres que contenían únicamente esa hoja.
- **Precisión de las coordenadas.** Después de la re-geocodificación, entre 14%
  (2024) y 27% (2014, 2019) de los locales siguen en el centro de su localidad
  (`Precision` = BAJA) o sin coordenada, casi todos en el interior: varios pueden
  compartir punto. Filtrar por `Precision` ALTA/MEDIA para análisis finos.
- **Dos medidas de participación.** `PctParticipacion` supera el 100% en 90
  circuitos rurales que reciben muchos votos observados; para comparar entre
  circuitos usar `PctParticipacionPropios`.
- **Porcentajes sobre votos válidos**, no sobre emitidos: el FA figura con 46,1%
  en 2024 (sobre el total por circuito), no con el 43,9% que suele citar la prensa. Las dos bases están en el
  Excel.

## Verificación

Los totales **por circuito** (`circuitos_todos.csv`) reproducen exactamente el
escrutinio definitivo en las tres elecciones. La tabla **por local**
(`locales_todos.csv`) queda algo por debajo (p. ej. FA 2024: 1.059.379 contra
1.071.826), porque los circuitos fictos (numeración 9000+, votos observados) no
tienen local físico y sus votos no se asignan a ningún local. El balotaje 2019 da 37.042 votos de diferencia, la cifra oficial.

## Fuentes

- Corte Electoral: planes circuitales, totales por CRV, desglose de votos y balotajes.
- IDE Uruguay: servicio de direcciones geográficas.
- Intendencias departamentales: padrones de puntos de dirección, vía Overture Maps
  (tema *addresses*, release 2026-11-18.0).
- INE: cartografía de localidades del Censo 2023 (para asignar cada dirección a su localidad).
