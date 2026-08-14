# ¿Qué explica la geografía del voto a Cabildo Abierto?

Tres análisis encadenados sobre el mismo dataset georreferenciado. El primero
prueba la hipótesis obvia —el discurso de mano dura debería rendir donde hay más
delito— y no la encuentra. El segundo mira el nivel individual para descartar que
el resultado sea un artefacto de agregación. El tercero prueba la hipótesis
alternativa: que el voto siguiera a la institución de la que salió el partido.

## 1 · Criminalidad por seccional policial

```bash
python3 01_join_espacial.py   # locales -> seccional policial + delitos por ventana
python3 02_analisis_ca.py     # correlaciones a nivel seccional y local
python3 build_viz.py          # informe HTML
```

Requiere, fuera del repo:

- `otros-delitos.csv` y `homicidios_dolosos_consumados.xlsx` del Ministerio del Interior
- la capa `SeccionalesPoliciales.shp` (280 polígonos, EPSG:32721)

Decisiones metodológicas: ventana de 12 meses antes de cada elección, habilitados
como denominador de la tasa, bloque de coalición PN+PC+CA con CA también por
separado, y correlaciones ponderadas por habilitados (sin ponderar, seccionales de
42 votantes pesan igual que Montevideo y el resultado se invierte).

**Resultado:** en niveles la correlación es negativa (−0,40 con el bloque de la
coalición) por composición socioeconómica; comparando cambio contra cambio, que
descuenta esa composición, se desvanece (r ≈ −0,01). La hipótesis no se sostiene.

## 2 · Latinobarómetro 2024, nivel individual

```bash
python3 20_latinobarometro.py
```

Requiere el Excel de Latinobarómetro 2024 (`Latinobarometro_2024_ExcelText_esp`),
que no se versiona por tamaño. Uruguay, n = 1.200, trabajo de campo agosto–octubre
de 2024.

**Resultado:** la cadena teórica se corta en el último eslabón. Ser víctima sube el
punitivismo (+0,46 en la escala 1–10, p = 0,04) y el punitivismo va con el voto de
derecha (6,10 vs 4,76), pero el paso directo de víctima a voto de derecha es
**negativo**: 29% contra 46%. La victimización se concentra donde vota la
izquierda. Lo que sí acompaña al voto de derecha es *priorizar* el delito como
problema del país (+15 pp), que es una posición política, no una experiencia.

## 3 · Presencia militar

```bash
python3 10_sitios_militares.py       # capa de predios militares (Overpass/OSM)
python3 11_analisis_militar.py       # distancias y primeras regresiones
python3 12_placebo_instituciones.py  # comisaría, hospital, bomberos, juzgado
python3 13_robustez.py               # placebo temporal 2014, 2024, por fuerza
python3 14_cobertura.py              # completar OSM con el despliegue oficial
python3 15_datos_viz.py && python3 16_build_viz.py
python3 17_verificacion.py             # cluster, especificaciones y placebo espacial
```

`10_` consulta Overpass en vivo y deja `osm_militar.json`; los demás leen de
`data/`. `unidades_ejercito.csv` transcribe el despliegue territorial publicado
por el Ejército Nacional (80 unidades, 32 localidades) y sirve para auditar la
cobertura de OSM.

**Resultado:** la distancia al predio militar más cercano predice el voto a CA en
2019 con efecto fijo departamental, urbanidad y distancia a la capital
departamental como controles (coef. −2,15 sobre una media de 11,3%). Sobrevive a
cuatro placebos institucionales, no existe en 2014 cuando CA no estaba en la
boleta, persiste proporcionalmente en 2024, es específico del Ejército frente a
Armada y Fuerza Aérea, y aparece en 15 de 19 departamentos.

### Verificación (`17_verificacion.py`)

Los locales de una misma ciudad no son independientes. Agrupando los errores
estándar por localidad (414 grupos) el EE pasa de 0,086 a **0,391** —casi cinco
veces— y el coeficiente sigue a más de cinco EE de cero. Agrupando por
departamento (19 grupos), 0,487.

| Especificación | Coef. | EE agrupado | p |
|---|---|---|---|
| Base, log de la distancia | −2,15 | 0,391 | < 0,0001 |
| Efecto fijo de **localidad** en vez de departamento | −1,24 | 0,535 | 0,021 |
| Sin Montevideo | −2,14 | 0,452 | < 0,0001 |
| Sin Cerro Largo | −1,79 | 0,276 | < 0,0001 |
| Sin ponderar | −1,63 | 0,398 | < 0,0001 |
| Solo locales de 300+ habilitados | −2,21 | 0,395 | < 0,0001 |
| Capa completada con centroides de localidad | −1,68 | 0,105 | < 0,0001 |

Como salto discreto: estar a menos de 2 km de un cuartel vale **+2,53 pp** de CA
(EE 0,76, p = 0,0009).

**Placebo espacial.** Sorteando 63 locales de votación al azar como si fueran
cuarteles y repitiendo 300 veces, la distribución nula queda centrada en −0,04
(σ = 0,43) y ningún sorteo alcanza el coeficiente real: está a 4,9 σ, p empírico
= 0,003. El gradiente no lo produce la geometría del país.

Informe: `docs/cabildo_abierto_cuarteles.html`.

## Advertencia común a los tres

Son asociaciones ecológicas: la unidad de análisis es el área, no la persona. El
análisis 3 dice que los locales próximos a un cuartel votaron más a CA, no que los
militares hayan votado a CA. Lo que sí descarta es que se trate de centralidad
urbana, de "zona conservadora" o de un departamento puntual.
