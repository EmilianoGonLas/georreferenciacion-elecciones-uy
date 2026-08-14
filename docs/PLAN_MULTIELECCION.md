# Plan de trabajo — georreferenciar 2014 y 2019 y unificar las tres elecciones

Objetivo: tener las elecciones nacionales de **2014, 2019 y 2024** en un mismo
dataset georreferenciado y en la misma app, de modo que se puedan comparar entre
sí sobre el mapa.

---

## Fase 0 — Diagnóstico de las fuentes (HECHO)

Lo primero fue mirar qué trae cada carpeta y si los archivos son lo que dicen ser.
Aparecieron cinco cosas que condicionan todo el resto del plan.

### 0.1 El plan circuital de 2014 y el de 2019 son el mismo archivo

No es un problema de la descarga: es un problema de la fuente.

| Archivo | Bytes | MD5 |
|---|---|---|
| `2014/plan-circuital 2014.xlsx` | 378.929 | `37cd2df9…18b7` |
| `2019/plan-circuital 2019.xlsx` | 378.929 | `37cd2df9…18b7` |
| Descargado del dataset **oficial 2014** de la Corte Electoral | 378.929 | `37cd2df9…18b7` |
| Descargado del dataset **oficial 2019** de la Corte Electoral | 378.929 | `37cd2df9…18b7` |
| `2024/plan-circuital 2024.xlsx` | 402.234 | `59af055b…82bb` (distinto, correcto) |

La Corte Electoral publica **el mismo archivo** en sus datasets de 2014 y de 2019.
Se verificó también contra los CRC internos de los ZIP, sin extraer, para
descartar que fuera un error de descompresión.

**¿A qué año corresponde?** A 2019. Cruzando cada plan contra los totales por CRV
de su año:

| | Circuitos escrutados | Sin local en el plan | Locales del plan que no votaron |
|---|---|---|---|
| 2019 | 7.127 | **0** | **0** |
| 2014 | 6.948 | 5 | 184 |

Calce perfecto con 2019; con 2014 sobran 184 circuitos (los creados entre 2014 y
2019) y faltan 5.

**Decisión:** se usa ese plan también para 2014, documentado como aproximación.
Cubre 6.943 de 6.948 circuitos escrutados en 2014 (**99,93%**). El riesgo residual
es que algún local se haya mudado entre 2014 y 2019 conservando el número de
circuito; no es cuantificable sin el archivo verdadero, y los locales de votación
(escuelas, liceos, clubes) son bastante estables. Queda marcado en el dataset con
`FuentePlanCircuital = "plan 2019 (aproximación)"` para que sea explícito en
cualquier análisis.

### 0.2 Los plebiscitos de 2014 y 2019 no están publicados por circuito

Los archivos de totales de esos años sólo traen `TotalSoloSi`, que **no** es el
voto al SÍ: son los sobres que contenían *únicamente* la hoja del SÍ, sin ninguna
hoja a la elección nacional. Se revisó el catálogo completo de datos abiertos de
la Corte Electoral (14 datasets) y no existe un recurso con el resultado del
plebiscito 2014 (baja de la edad de imputabilidad) ni del de 2019 (Vivir sin
Miedo) desagregado por circuito.

**Decisión:** el mapa de plebiscitos queda sólo para 2024, que sí trae `SiArt11` y
`SiArt67` por circuito. Para 2014 y 2019 se conserva `TotalSoloSi` como indicador
secundario, documentado como lo que es.

### 0.3 Los esquemas cambian entre años

| Concepto | 2014 / 2019 | 2024 |
|---|---|---|
| Departamento en el plan circuital | nombre completo (`MONTEVIDEO`) | código (`MO`) |
| Campo del local | `Direccion`: `NOMBRE - DIRECCIÓN` o `NOMBRE, DIRECCIÓN` | `Local`: `NOMBRE-DIRECCIÓN` |
| Accesibilidad del circuito | no existe | `Accesibilidad` (S/N) |
| Votos no observados | `TotalVotosNOObservados` | `TotalVotosNoObservados` |
| Plebiscitos por circuito | no | `SiArt11`, `SiArt67` |
| Columnas del balotaje | `Total_Habilitados`, `Total_<Candidatos>` | `TotalHabilitados`, `Total<Candidatos>` |

### 0.4 Los lemas cambian de año en año, y de nombre

| | 2014 | 2019 | 2024 |
|---|---|---|---|
| Lemas que se presentaron | 7 | 11 | 11 |

La unión de los tres años son **15 lemas**. Además el mismo partido aparece
escrito distinto: `Frente Amplio` en 2014 y `Partido Frente Amplio` en 2019 y 2024.
Hace falta una tabla de normalización de lemas.

### 0.5 El número de circuito NO es comparable entre elecciones

7.127 circuitos en 2019 contra 7.225 en 2024: los circuitos se redibujan. El
circuito 150 de Canelones en 2014 no es necesariamente el mismo territorio que el
150 de 2024.

**Consecuencia de diseño, y es la decisión más importante del plan:** la comparación
entre elecciones se hace a nivel de **local de votación**, no de circuito. Para eso
hay que construir una tabla maestra de locales con un identificador estable que
sobreviva a los cambios de nombre y de formato entre años.

---

## Fase 1 — Parser y claves de cruce (HECHO)

`parse_locales.py` separa nombre y dirección para los dos formatos, y arma las
claves de cruce entre años.

El parseo no es trivial: el nombre del local suele tener guiones internos
(`BPS - HISTORIA LABORAL - SARANDÍ 338 ESQ. ALZAIBAR`), a veces la dirección viene
primero (`GOBERNADOR DE VIANA Nº349 - ESCUELA Nº99`), y a veces lo que parece
dirección es un salón (`LICEO N° 1 … - SALÓN 1`) o una localidad
(`ESCUELA Nº 45, JOSÉ E. RODÓ`). El parser corta por el separador que deje a la
derecha algo que *parezca* dirección (número, `ESQ`, `RUTA`, `KM`, `S/N`, tipo de
vía) y que no arranque con una palabra típica de nombre de local.

La clave de cruce entre años es la **dirección normalizada**, no el nombre: el
mismo edificio cambia de nombre entre elecciones. Ejemplo real: `CERRITO 318 ESQ.
COLÓN` es `MINISTERIO DE GANADERÍA AGRICULTURA Y PESCA` en 2019 y `DIRECCIÓN
GENERAL FORESTAL M.G.A.P.` en 2024.

---

## Fase 2 — Herencia de coordenadas desde 2024 (HECHO)

Antes de geocodificar nada, se reutiliza lo ya hecho. De los **2.724 locales
únicos** de 2014/2019:

| | Locales |
|---|---|
| Heredan coordenada de 2024 por dirección | 393 |
| Heredan coordenada de 2024 por nombre | 557 |
| **Total heredado** | **950 (34,9%)** |
| **A geocodificar** | **1.774** |

Se probó una regla más laxa (departamento + dirección, ignorando la localidad,
sólo cuando la dirección es única en ambos años) y aportaba apenas 6 locales más:
no compensa el riesgo de colisión entre localidades homónimas, así que se descartó.

El 65% que no cruza son, en su mayoría, locales que efectivamente cambiaron entre
2019 y 2024 — el padrón de locales rota bastante.

---

## Fase 3 — Geocodificación del residual (EN CURSO)

Mismo geocodificador oficial de IDE Uruguay y mismo worker resumible de la etapa
anterior, apuntando a `out/pendientes_1419.csv`. Son 1.774 locales a ~5 s cada uno:
**unas 2,5 horas**, en tandas que se pueden cortar y retomar.

---

## Fase 4 — Control de calidad geográfico (HECHO para 2024)

Se aplicó primero sobre 2024, que ya estaba entregado, y **encontró errores
graves que había que corregir**.

### Lo que apareció

El geocodificador aceptaba el mejor candidato aunque cayera en otro departamento.
Como en Uruguay muchos topónimos se repiten, eso mandaba escuelas a cientos de
kilómetros de donde están:

| Local | Departamento | Estaba en | Error |
|---|---|---|---|
| ESCUELA N° 86, Las Piedras | Artigas | Las Piedras, Canelones | 490 km |
| ESCUELA 44, Catalán Grande | Artigas | Canelones | 486 km |
| CENTRO CAC, Pueblo Lavalleja | Salto | Lavalleja | 462 km |
| ESCUELA Nº 60, Cap. Manuel Artigas | San José | — | 437 km |
| ESCUELA Nº 118, Playa Pascual | San José | Maldonado | 100 km |
| COMUNAL CERRO PELADO | Maldonado | Treinta y Tres | 307 km |

### Lo que se hizo

1. **Se corrigió la causa**: el worker ahora descarta todo candidato que no sea
   del departamento declarado. Si no hay ninguno, prefiere el centro de la
   localidad correcta antes que una dirección exacta en el departamento
   equivocado.
2. **Se rehicieron los afectados**: 65 locales en una primera ronda y 37 en una
   segunda. De 55 corregidos, **37 se movieron más de 5 km**.
3. **Los 5 irreductibles** —donde el servicio sólo ofrece una coincidencia difusa
   en otro departamento, como "MANANTIALES, Flores" que resuelve a Manantiales de
   Maldonado— se llevaron al centro de su departamento y quedaron marcados con
   precisión `MUY BAJA (centro del departamento)`.

### Resultado

| Control | Antes | Después |
|---|---|---|
| Departamento equivocado (según el geocodificador) | 39 | **0** |
| Cae en territorio de otro departamento | 45 | 7 |
| Lejos del resto de su localidad | 21 | 15 |
| Coordenada compartida con otra localidad | 22 | 13 |
| Punto aislado | 111 | 82 |
| **Total marcado** | **161 (6,5%)** | **117 (4,7%)** |

Los 7 que siguen marcados por departamento se revisaron uno por uno y son
**legítimos**: pueblos que están sobre el límite departamental (Cerro Chato, que
se reparte entre tres departamentos; Florencio Sánchez, pegado a Cardona en
Soriano; Pueblo Centenario, en el norte de Durazno). El resto son mayormente
"punto aislado", que en zonas rurales es esperable y no indica error.

El detalle completo quedó en la hoja **Control geografico** del Excel, con la
distancia a su departamento, a su localidad y a su vecino más cercano, ordenado
por severidad.

### El mismo control se aplicará a 2014/2019

Con la ventaja de que esos años ya se geocodifican con el filtro por
departamento activo desde el principio.

## Fase 4bis — Detalle del método de control

Detectar locales mal georreferenciados por distancia, trabajando **por departamento**
para que los outliers salten. Cuatro controles, de más a menos grueso:

1. **Fuera del país.** Punto fuera del bounding box de Uruguay.
2. **Departamento equivocado.** Distancia al centro robusto (mediana) del
   departamento muy por encima de lo esperable para ese departamento. Se compara
   contra el propio departamento y no contra un umbral fijo, porque Canelones y
   Tacuarembó tienen escalas muy distintas.
3. **Localidad equivocada.** Dentro de cada localidad con 2 o más locales,
   distancia a la mediana de la localidad. Es el control más fino: si en una
   localidad hay diez escuelas juntas y una cae a 40 km, esa está mal.
4. **Punto aislado.** Distancia al vecino más cercano del mismo departamento muy
   alta. Detecta el caso de un único local mal ubicado en una zona sin otros.

Los puntos con precisión `LOCALIDAD` (centro de la localidad) se evalúan aparte:
por construcción caen en el centro del pueblo, no es un error.

Salida: hoja `Control geografico` con los casos ordenados por severidad, para
revisar a mano. Se usa `geonames.gml` de IDE Uruguay (ya descargado) como
referencia externa de coordenadas de localidades cuando sirva.

---

## Fase 5 — Datasets por año con esquema común (PENDIENTE)

Un solo cargador que normaliza los tres años a un esquema único: códigos de
departamento, nombres de columnas, nombres de lemas, y agrega la columna
`Eleccion` (2014 / 2019 / 2024) e `Instancia` (primera vuelta / balotaje).

Salidas previstas:

- `locales_maestro.csv` — un local físico por fila, con `LocalMaestroID` estable
  entre años, coordenadas y en qué elecciones aparece.
- `circuitos_todos.csv` — una fila por (elección, departamento, CRV).
- `locales_todos.csv` — una fila por (elección, local), con votos por lema en
  ancho. Es lo que consume la app.
- `votos_largo.csv` — (elección, instancia, departamento, CRV, lema, votos):
  formato largo, cómodo para análisis en R.
- `balotaje_todos.csv` — las tres segundas vueltas, con los candidatos normalizados.

---

## Fase 6 — App con las tres elecciones (PENDIENTE)

Cambios sobre la app actual:

- Selector de **elección** (2014 / 2019 / 2024) y de **instancia** (primera vuelta
  o balotaje).
- Lista de lemas dinámica según el año elegido: en 2014 no existían Cabildo
  Abierto ni Identidad Soberana.
- **Modo comparación**: elegir dos elecciones y pintar el *swing* — cuántos puntos
  porcentuales ganó o perdió un lema en cada local entre una y otra. Sólo para los
  locales presentes en ambas. Este es el modo que justifica todo el trabajo de
  compatibilización.
- El mapa de plebiscitos queda condicionado a 2024.

---

## Fase 7 — Verificación (PENDIENTE)

- Los totales de cada año deben reproducir el escrutinio oficial, como se hizo con
  2024 (que dio exacto en los 11 lemas y los 2 plebiscitos).
- Cotejar los tres balotajes contra los resultados publicados.
- Correr la app y recorrer todos los modos y años sin errores.

---

## Estado

| Fase | Estado |
|---|---|
| 0 · Diagnóstico | ✅ |
| 1 · Parser y claves | ✅ |
| 2 · Herencia de coordenadas (950 locales) | ✅ |
| 3 · Geocodificación de 1.774 locales | ✅ 1.750 resueltos (99%) |
| 4 · Control de calidad geográfico — 2024 | ✅ **corrigió 55 locales mal ubicados** |
| 4 · Control de calidad geográfico — 2014/2019 | ✅ 108 marcados (4%), 0 errores de departamento |
| 5 · Datasets unificados | ✅ |
| 6 · App multi-elección | ⏳ siguiente paso |
| 7 · Verificación | ✅ parcial (totales y balotajes cuadran) |

## Resultado de las fases 3 a 5

### Geocodificación 2014/2019

| | Locales |
|---|---|
| Total únicos | 2.724 |
| Heredaron coordenada de 2024 (misma dirección) | 393 |
| Heredaron coordenada de 2024 (mismo nombre) | 557 |
| Geocodificados en esta etapa | 1.750 |
| **Con coordenada** | **2.700 (99,1%)** |
| Sin coordenada | 24 |

Precisión: 1.002 alta (esquina, número de puerta o punto de interés), 625 media
(centro de calle), 1.071 baja (centro de localidad), 2 muy baja, 24 sin dato.
La proporción de "centro de localidad" es más alta que en 2024 porque el plan
circuital de 2014/2019 identifica muchos locales rurales sólo por el paraje, sin
dirección: 942 de los 1.774 pendientes no tenían dirección parseable.

**Un tropiezo que vale documentar:** en un tramo intermedio subí la concurrencia a
6-7 consultas simultáneas y el servicio empezó a devolver timeouts. El worker los
registraba como "no encontrado", así que 185 locales quedaron marcados como
inexistentes cuando en realidad la consulta nunca llegó a hacerse. Se detectó
porque la tasa de fallo subía de 1/30 a 30/30 a medida que avanzaba. Se corrigió
distinguiendo `error` (el servicio no contestó, se reintenta sin límite) de
`not_found` (contestó y no hay nada), se descartaron los 185 resultados
contaminados y se bajó la concurrencia. Sin esa distinción, una sobrecarga propia
queda grabada como un dato faltante real.

### Tabla maestra de locales

El número de circuito no sirve para comparar entre elecciones, así que se
construyó un identificador de local físico estable. Agrupar por dirección o por
nombre a secas no funciona:

- **Sólo dirección** sobre-fusiona las calles sin numeración: en `AMÉRICO CAORSI
  S/N` de Tacuarembó conviven el liceo, el jardín y dos salones comunales.
- **Sólo nombre** sobre-fusiona las cadenas: la Iglesia de Jesucristo de los
  Santos de los Últimos Días tiene 25 capillas en Montevideo, todas con el mismo
  nombre y distinta dirección. Agrupando por nombre quedaban las 25 como un solo
  local.

La regla final usa la dirección como clave principal, pero descarta las
direcciones que alojan más de dos nombres distintos (17 casos) y los nombres que
aparecen en más de dos direcciones distintas (29 casos). El grupo más grande pasó
de 25 locales a 5.

| | Locales maestro |
|---|---|
| Total de locales físicos | 4.217 |
| Presentes en las 3 elecciones | **887** |
| Presentes en 2 | 1.762 |
| Presentes en 1 sola | 1.568 |

Esos 887 son la base para el mapa de swing entre elecciones.

### Archivos generados

| Archivo | Filas | Qué es |
|---|---|---|
| `circuitos_todos.csv` | 21.618 | una fila por (elección, departamento, CRV) |
| `locales_todos.csv` | 7.842 | una fila por (elección, local) — lo que consume la app |
| `locales_maestro.csv` | 4.217 | el local físico, con id estable entre años |
| `votos_largo.csv` | 165.814 | (elección, depto, CRV, lema, votos) |
| `balotaje_todos.csv` | 43.202 | las tres segundas vueltas |

### Verificación

Votos por lema y elección, contra el escrutinio de la Corte Electoral:

| Lema | 2014 | 2019 | 2024 |
|---|---|---|---|
| Frente Amplio | 1.134.187 | 949.376 | 1.071.826 |
| Partido Nacional | 732.601 | 696.452 | 655.426 |
| Partido Colorado | 305.699 | 300.177 | 392.592 |
| Cabildo Abierto | — | 268.736 | 60.549 |
| Identidad Soberana | — | — | 65.796 |

Balotajes: 2014 Vázquez 1.241.568 vs Lacalle Pou 955.741; 2019 Lacalle Pou
1.189.313 vs Martínez 1.152.271 (**diferencia de 37.042, exactamente la cifra
oficial**); 2024 Orsi 1.212.833 vs Delgado 1.119.537.

### Cómo retomar si se corta la sesión

Todo es resumible. La geocodificación escribe en `out/geocode_results_1419.jsonl`
y relee ese archivo al arrancar, así que basta con volver a lanzar:

```bash
bash run_geo_todo.sh
```

Además hay un caché de consultas en `out/geo_cache.jsonl`: lo ya preguntado al
servicio no se vuelve a preguntar, ni siquiera entre corridas distintas.
