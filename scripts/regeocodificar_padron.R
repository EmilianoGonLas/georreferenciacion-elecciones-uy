# =============================================================================
# regeocodificar_padron.R
# -----------------------------------------------------------------------------
# Vuelve a ubicar los locales de votación que el geocodificador de IDE dejó mal
# ubicados, en las tres elecciones (2014, 2019 y 2024), usando los puntos de
# dirección oficiales de las intendencias (números de puerta).
#
# Qué se corrige. Un local se vuelve a geocodificar si su coordenada de IDE:
#   - tiene precisión BAJA (centro de localidad), MUY BAJA o SIN DATO, o no tiene;
#   - tiene precisión MEDIA (centro de calle);
#   - o comparte exactamente el mismo punto con otros 2 o más locales de
#     dirección distinta en la misma elección (por ejemplo, en Montevideo 47
#     locales "ALTA (número de puerta)" de 2014/2019 están todos en
#     -34.89109, -56.2927, y 230 locales BAJA en el centro de la ciudad).
# Los locales ALTA que no comparten punto no se tocan.
#
# Fuente de las direcciones: data/direcciones_padron_uy.csv.gz, 1,05 millones
# de puntos de dirección de los 19 departamentos (los padrones de direcciones
# de las intendencias, publicados en Overture Maps, release 2026-11-18.0, tema
# addresses, fuentes "uy/<depto>/regionwide"). No se versiona: Overture lo
# marca con licencia "LicenseRef-Proprietary". Cada punto trae la localidad
# censal 2023 (INE) que lo contiene. Se arma con scripts/bajar_direcciones_overture.py
# y scripts/localidad_direcciones.R.
#
# Cómo se geocodifica cada dirección ("CALLE NÚMERO ESQ. CALLE"):
#   1. Se buscan las calles solo entre los puntos de su zona: todo el
#      departamento en Montevideo; en el interior, la localidad censal cuyo
#      nombre coincide con la Localidad del plan circuital, más un radio de
#      5 km alrededor del punto original de IDE (que en BAJA es el centro de la
#      localidad). Así una "18 DE JULIO" no se confunde con la de otra ciudad.
#   2. Se normaliza el nombre (mayúsculas, sin tildes, AV. -> AVENIDA, etc.) y
#      se busca la calle oficial más parecida, palabra por palabra (las
#      iniciales coinciden con el nombre completo; se tolera una letra de error
#      en palabras de 5 letras o más).
#   3. Número de puerta: interpolación entre los números vecinos de la misma
#      vereda. Esquina: punto medio del par de direcciones más cercano entre
#      las dos calles (a menos de 400 m).
#   4. Si número y esquina están a menos de 250 m, vale el número (verificado).
#      Si están más lejos, vale la esquina. Si hay uno solo, ese. Si no hay
#      ninguno, el punto medio de la calle, solo si mide menos de 2,5 km.
#   5. Si el local no trae dirección, se prueba con el tramo de su nombre
#      después de " - " o ", ". Cuando no hay "ESQ." pero sí " Y " se prueba
#      también como esquina ("SANTA ISABEL Y SANTA LUCÍA").
#   6. Algunas direcciones se corrigen a mano en data/regeo_correcciones_manuales.csv.
#
# Precisión nueva: "ALTA (número de puerta)", "ALTA (esquina)" o
# "MEDIA (centro de calle)", con TipoCoincidencia "PADRON_PUERTA_VERIFICADA",
# "PADRON_PUERTA", "PADRON_ESQUINA", "PADRON_ESQUINA_REVISAR" o
# "PADRON_CENTRO_CALLE". El esquema de los CSV del visor no cambia.
#
# Después del padrón, tres pasos más (en este orden; cada uno pisa al anterior):
#   a. Centros educativos públicos (escuelas, jardines, liceos, UTU, IFD/CERP):
#      se ubican en el punto oficial de ANEP (data/centros_anep_2026.csv, CC0,
#      ver scripts/preparar_centros_anep.R y scripts/ubicar_centros_anep.R),
#      tenga el local la precisión que tenga. Precisión "ALTA (centro educativo
#      ANEP)", TipoCoincidencia "ANEP_DGEIP", "ANEP_DGES", "ANEP_DGETP" o "ANEP_CFE".
#   b. Mismo local en otra elección: si un local (LocalMaestroID) quedó
#      aproximado en una elección y tiene un punto ALTA en otra, se usa ese.
#      Precisión "ALTA (mismo local en 2024)", TipoCoincidencia
#      "OTRA_ELECCION_<fuente>".
#   c. Coordenadas a mano: columnas lat y lon de
#      data/regeo_correcciones_manuales.csv (por Departamento, NombreLocal y
#      DireccionLocal, en todas las elecciones). Precisión "ALTA (corrección
#      manual)", TipoCoincidencia "MANUAL".
#
# Las coordenadas originales de IDE se guardan en data/coordenadas_ide.csv
# (Eleccion, LocalKeyAnio, Latitud, Longitud, Precision, TipoCoincidencia). Si
# ese archivo ya existe, se parte de él: el script se puede correr de nuevo
# (por ejemplo, después de agregar una corrección manual) y da lo mismo.
#
# Escribe (con --write):
#   R/data/locales_todos.csv y R/data/circuitos_todos.csv, y sus .rds
#   data/coordenadas_ide.csv (solo la primera vez)
#   data/qa_regeocodificacion.csv (una fila por dirección: punto de IDE y
#     nuevo, calle y esquina oficiales encontradas, método, si se usó)
#   data/qa_centros_anep.csv (una fila por local educativo: centro de ANEP
#     elegido o motivo por el que no se ubicó, distancia al punto anterior)
#   data/revisar_ubicaciones.csv (lista para revisar a mano, con prioridad,
#     motivo y enlace al mapa; las correcciones van a
#     data/regeo_correcciones_manuales.csv)
#
# Va al final de la construcción, después de join_balotaje.R. Desde la raíz:
#   Rscript scripts/regeocodificar_padron.R            # resumen, no escribe
#   Rscript scripts/regeocodificar_padron.R --write    # corrige y escribe
#   Rscript scripts/regeocodificar_padron.R --prueba   # error contra los ALTA de IDE, no escribe
# Paquetes: dplyr, readr, purrr, stringi, stringdist
# =============================================================================

suppressPackageStartupMessages({
  library(dplyr); library(readr); library(purrr); library(stringdist)
})

RAIZ <- Sys.getenv("REPO_GEOREF", ".")
ARCH <- list(
  locales     = file.path(RAIZ, "R", "data", "locales_todos.csv"),
  circuitos   = file.path(RAIZ, "R", "data", "circuitos_todos.csv"),
  direcciones = file.path(RAIZ, "data", "direcciones_padron_uy.csv.gz"),
  manual      = file.path(RAIZ, "data", "regeo_correcciones_manuales.csv"),
  qa          = file.path(RAIZ, "data", "qa_regeocodificacion.csv"),
  ide         = file.path(RAIZ, "data", "coordenadas_ide.csv"),
  anep        = file.path(RAIZ, "data", "centros_anep_2026.csv"),
  qa_anep     = file.path(RAIZ, "data", "qa_centros_anep.csv"),
  revisar     = file.path(RAIZ, "data", "revisar_ubicaciones.csv")
)
RADIO_ANCLA_M <- 5000   # radio alrededor del punto original de IDE (interior)
source(file.path(RAIZ, "scripts", "ubicar_centros_anep.R"), encoding = "UTF-8")

# ---- Normalización de nombres de calles ---------------------------------------
ABREV <- c(AV = "AVENIDA", AVDA = "AVENIDA", AVENIDA = "AVENIDA", BV = "BULEVAR", BVAR = "BULEVAR",
           BLVR = "BULEVAR", BLV = "BULEVAR",
           CNO = "CAMINO", GRAL = "GENERAL", DR = "DOCTOR", DRA = "DOCTORA", ING = "INGENIERO",
           CNEL = "CORONEL", PSJE = "PASAJE", PJE = "PASAJE", HNO = "HERMANO", CONT = "CONTINUACION",
           STA = "SANTA", STO = "SANTO", PTE = "PRESIDENTE", MTRO = "MAESTRO", MTRA = "MAESTRA",
           PROF = "PROFESOR", PBRO = "PRESBITERO", TTE = "TENIENTE", CAP = "CAPITAN", SGTO = "SARGENTO",
           ARQ = "ARQUITECTO", ESC = "ESCRIBANO", CDTE = "COMANDANTE", MCAL = "MARISCAL",
           BRIG = "BRIGADIER", GDOR = "GOBERNADOR", CONTR = "CONTRAALMIRANTE", ALTE = "ALMIRANTE",
           CRIO = "COMISARIO", PDTE = "PRESIDENTE", SR = "SENOR", SRA = "SENORA", NTRA = "NUESTRA",
           FCO = "FRANCISCO")
TITULOS <- c("AVENIDA", "BULEVAR", "CAMINO", "PASAJE", "RAMBLA", "CALLE", "GENERAL", "DOCTOR", "DOCTORA",
             "INGENIERO", "CORONEL", "PRESIDENTE", "MAESTRO", "MAESTRA", "PROFESOR", "TENIENTE",
             "CAPITAN", "ARQUITECTO", "ESCRIBANO", "COMANDANTE", "MARISCAL", "BRIGADIER", "HERMANO",
             "CONTINUACION", "SARGENTO", "ALMIRANTE", "PRESBITERO", "GOBERNADOR")
VACIAS <- c("DE", "DEL", "LA", "LAS", "LOS", "EL", "Y", "E")

sin_tildes <- function(x) toupper(stringi::stri_trans_general(x, "Latin-ASCII"))
normalizar <- function(x) {
  x <- sin_tildes(x)
  x <- gsub("[^A-Z0-9 ]", " ", gsub("\\.", " ", x))
  tk <- strsplit(trimws(gsub("\\s+", " ", x)), " ")
  map_chr(tk, function(t) paste(ifelse(t %in% names(ABREV), ABREV[t], t), collapse = " "))
}
norm_lugar <- function(x) trimws(gsub("\\s+", " ", gsub("[^A-Z0-9 ]", " ", sin_tildes(x))))
tokens <- function(x, sin_titulos = FALSE) {
  t <- strsplit(x, " ")[[1]]
  t <- t[!t %in% VACIAS & t != ""]
  if (sin_titulos) { t2 <- t[!t %in% TITULOS]; if (length(t2)) t <- t2 }
  t
}
# Parecido entre el nombre buscado (q) y un nombre oficial (cand): cada palabra
# de q se empareja con a lo sumo una de cand. 1 si es igual o es una inicial
# ("LUIS A." ~ "LUIS ALBERTO"), 0,85 si difiere en una letra (5+ letras).
# Puntaje = 0,6 x proporción de q emparejada + 0,4 x proporción de cand emparejada.
parecido <- function(q, cand, sin_titulos) {
  tq <- tokens(q, sin_titulos); tc <- tokens(cand, sin_titulos)
  if (!length(tq) || !length(tc)) return(0)
  coincide <- function(a, b) {
    if (a == b) return(1)
    if (nchar(a) == 1 && startsWith(b, a) && !b %in% TITULOS) return(1)
    if (nchar(b) == 1 && startsWith(a, b) && !a %in% TITULOS) return(1)
    if (nchar(a) >= 5 && nchar(b) >= 5 && stringdist(a, b, method = "osa") <= 1) return(0.85)
    0
  }
  usado <- rep(FALSE, length(tc)); m_q <- numeric(length(tq)); m_c <- numeric(length(tc))
  for (i in seq_along(tq)) {
    v <- map_dbl(seq_along(tc), ~ if (usado[.x]) 0 else coincide(tq[i], tc[.x]))
    if (max(v) > 0) { j <- which.max(v); usado[j] <- TRUE; m_q[i] <- v[j]; m_c[j] <- v[j] }
  }
  p <- 0.6 * mean(m_q) + 0.4 * mean(m_c)
  # todas las palabras buscadas están, tal cual, en un nombre oficial algo más
  # largo ("RUTA 8" -> "RUTA 8 BRIGADIER GENERAL JUAN A LAVALLEJA")
  if (all(m_q == 1) && (length(tq) >= 2 || length(tc) <= 2)) p <- max(p, 0.86)
  p
}
# Índice de las calles de una zona: nombres, palabras y puntos por calle.
preparar_zona <- function(zona) {
  if (is.null(zona) || !nrow(zona)) return(NULL)
  calles <- sort(unique(zona$calle))
  tok <- strsplit(calles, " ")
  tok_df <- tibble(t = unlist(tok), i = rep(seq_along(calles), lengths(tok)))
  list(calles = calles, tok_df = tok_df, tok_u = unique(tok_df$t),
       por_calle = split(as.data.frame(zona[, c("numero", "lon", "lat")]), zona$calle))
}
# Hasta 3 candidatos: el mejor y los que quedan a menos de 0,15 de él (la
# geocodificación elige entre ellos el que forma la esquina).
buscar_calle <- function(q, ix) {
  vacio <- tibble(calle = character(), puntaje = numeric())
  if (is.na(q) || q == "" || is.null(ix)) return(vacio)
  if (q %in% ix$calles) return(tibble(calle = q, puntaje = 1))
  tq <- tokens(q, TRUE)
  if (!length(tq)) return(vacio)
  largos <- tq[nchar(tq) >= 5]
  parecidas <- if (length(largos)) ix$tok_u[nchar(ix$tok_u) >= 4 &
    map_lgl(ix$tok_u, ~ any(stringdist(largos, .x, method = "osa") <= 1))] else character()
  pre <- ix$calles[unique(ix$tok_df$i[ix$tok_df$t %in% c(tq, parecidas)])]
  if (!length(pre)) return(vacio)
  p <- pmax(map_dbl(pre, ~ parecido(q, .x, FALSE)), map_dbl(pre, ~ parecido(q, .x, TRUE)) - 0.05)
  tipo_q <- intersect(strsplit(q, " ")[[1]], c("AVENIDA", "BULEVAR", "CAMINO", "PASAJE", "RAMBLA", "RUTA"))
  p <- p + 0.01 * map_lgl(strsplit(pre, " "), ~ length(tipo_q) > 0 && any(tipo_q %in% .x))
  o <- order(-p); o <- o[p[o] >= max(p) - 0.15]; o <- o[seq_len(min(3, length(o)))]
  # Entre 0,7 y 0,8 la calle solo se acepta si forma la esquina buscada (ver geocodificar_en_zona)
  tibble(calle = pre[o], puntaje = pmin(1, p[o])) |> filter(puntaje >= 0.7)
}

# ---- Leer la dirección del plan circuital ------------------------------------------
limpiar_dir <- function(d) {
  d <- toupper(trimws(d))
  d <- gsub("\\bN\\s*[º°]\\s*\\.?\\s*(?=\\d)", " ", d, perl = TRUE)     # "Nº 720", "N°2034"
  d <- gsub("\\b(NRO|NUM|NO)\\.?\\s*(?=\\d)", " ", d, perl = TRUE)      # "NRO. 45", "NO. 13"
  d <- gsub("\\s*\\b(ENTRE|FRENTE|PARALELO|PARALELA)\\b.*$", "", d)      # "X 123 ENTRE A Y B"
  d <- gsub("\\([^)]*\\)", " ", d)                                      # "(PUERTA LATERAL)"
  d <- gsub("\\(.*$", "", d)
  trimws(gsub("\\s+", " ", d))
}
sin_km <- function(x) trimws(sub("\\s+KM\\.?\\s*[0-9.,]+.*$", "", x))   # "RUTA 8 KM 13.200" -> "RUTA 8"
# Calles cuyo nombre es un número ("RUTA 60", "CALLE 53", "PASAJE 4"): ese
# número no es un número de puerta.
SOLO_TIPO <- c("RUTA", "CALLE", "PASAJE", "SENDA", "CAMINO", "AVENIDA", "BULEVAR", "PEATONAL", "MANZANA")
leer_principal <- function(p) {
  numero <- NA_real_
  if (grepl("\\bS/?N\\b", p)) {
    calle <- trimws(sub("\\bS/?N\\b.*$", "", p))
  } else if (grepl("\\s\\d+\\s*(BIS|B|A)?$", p) && !grepl("\\bKM\\.?\\s*[0-9.,]+$", p)) {
    numero <- as.numeric(sub("^.*\\s(\\d+)\\s*(BIS|B|A)?$", "\\1", p))
    calle <- trimws(sub("\\s\\d+\\s*(BIS|B|A)?$", "", p))
    if (calle == "" || normalizar(calle) %in% SOLO_TIPO) { calle <- p; numero <- NA_real_ }
  } else calle <- p
  list(calle = sin_km(calle), numero = numero)
}
# Devuelve una o más lecturas posibles: calle, número, esquina.
partir_direccion <- function(d) {
  vacio <- tibble(calle_txt = character(), numero = numeric(), esquina_txt = character())
  if (is.na(d) || trimws(d) == "") return(vacio)
  d <- limpiar_dir(d)
  partes <- strsplit(d, "\\s+(ESQ(UINA)?\\.?|CASI)\\s*:?\\s+|\\s+ESQ\\.")[[1]]
  partes <- trimws(partes[partes != ""])
  if (!length(partes)) return(vacio)
  pr <- leer_principal(partes[1])
  esq <- if (length(partes) > 1) partes[2] else NA_character_
  if (!is.na(esq)) {
    esq <- trimws(sub("\\s*[-,].*$", "", esq))
    esq <- trimws(sub("\\s+Y\\s+.*$", "", esq))      # "ESQ. A Y B": basta la primera
    esq <- sin_km(esq)
  }
  out <- tibble(calle_txt = pr$calle, numero = pr$numero, esquina_txt = esq)
  # Sin "ESQ." pero con " Y ": puede ser una esquina ("SANTA ISABEL Y SANTA LUCÍA")
  # o parte del nombre ("JOSÉ BATLLE Y ORDÓÑEZ"): se prueban las dos.
  # Se prueba cortar en cada " Y " ("TREINTA Y TRES Y SARANDÍ").
  if (is.na(esq) && grepl("\\s+Y\\s+", partes[1])) {
    yy <- strsplit(partes[1], "\\s+Y\\s+")[[1]]
    for (j in seq_len(length(yy) - 1)) {
      a <- leer_principal(paste(yy[1:j], collapse = " Y "))
      b <- leer_principal(paste(yy[(j + 1):length(yy)], collapse = " Y "))
      out <- bind_rows(out, tibble(calle_txt = a$calle, numero = coalesce(a$numero, b$numero), esquina_txt = b$calle))
    }
  }
  out |> filter(calle_txt != "", !grepl("^\\d+$", calle_txt))
}
# Si no hay dirección, el último tramo del nombre puede serlo
# ("LICEO N° 1, SANTA ISABEL Y SANTA LUCÍA", "CENTRO CULTURAL - J. SUÁREZ Y A. URTUBEY").
direccion_en_nombre <- function(nombre) {
  if (is.na(nombre)) return(NA_character_)
  p <- strsplit(nombre, "\\s+-\\s*|\\s*,\\s+")[[1]]
  if (length(p) < 2) return(NA_character_)
  ult <- trimws(p[length(p)])
  if (grepl("^(ESCUELA|LICEO|COLEGIO|UTU|CLUB|JARDIN|JARDÍN|SALON|SALÓN|CAIF|CENTRO)\\b", ult)) return(NA_character_)
  ult
}

# ---- Geometría simple (metros) ----------------------------------------------------
KX <- 111320 * cos(-33 * pi / 180); KY <- 110574
dist_m <- function(lon1, lat1, lon2, lat2) sqrt(((lon1 - lon2) * KX)^2 + ((lat1 - lat2) * KY)^2)
punto_numero <- function(pts, n) {
  if (is.na(n) || is.null(pts) || !nrow(pts)) return(NULL)
  v <- pts[!is.na(pts$numero) & pts$numero %% 2 == n %% 2, ]
  if (!nrow(v)) v <- pts[!is.na(pts$numero), ]
  ex <- v[v$numero == n, ]
  if (nrow(ex)) return(list(lon = mean(ex$lon), lat = mean(ex$lat)))
  lo <- v[v$numero < n, ]; lo <- lo[which.max(lo$numero), ]
  hi <- v[v$numero > n, ]; hi <- hi[which.min(hi$numero), ]
  if (nrow(lo) && nrow(hi) && hi$numero - lo$numero <= 200 &&
      dist_m(lo$lon, lo$lat, hi$lon, hi$lat) <= 1000) {
    w <- (n - lo$numero) / (hi$numero - lo$numero)
    return(list(lon = lo$lon + w * (hi$lon - lo$lon), lat = lo$lat + w * (hi$lat - lo$lat)))
  }
  c <- rbind(lo, hi); c <- c[which.min(abs(c$numero - n)), ]
  if (nrow(c) && abs(c$numero - n) <= 60) return(list(lon = c$lon, lat = c$lat))
  NULL
}
punto_esquina <- function(a, b) {
  if (is.null(a) || is.null(b) || !nrow(a) || !nrow(b)) return(NULL)
  if (nrow(b) > nrow(a)) { t <- a; a <- b; b <- t }
  best <- list(d = Inf)
  for (i in seq_len(nrow(b))) {
    d <- sqrt(((a$lon - b$lon[i]) * KX)^2 + ((a$lat - b$lat[i]) * KY)^2)
    j <- which.min(d)
    if (d[j] < best$d) best <- list(d = d[j], lon = (a$lon[j] + b$lon[i]) / 2, lat = (a$lat[j] + b$lat[i]) / 2)
  }
  if (best$d > 400) return(NULL)
  best
}

# Geocodifica una dirección dentro de un conjunto de puntos (su zona).
geocodificar_en_zona <- function(lecturas, ix) {
  nada <- tibble(lon_nueva = NA_real_, lat_nueva = NA_real_, metodo_geo = "no encontrado",
                 dist_numero_esquina_m = NA_real_, calle_oficial = NA_character_,
                 puntaje_calle = NA_real_, esquina_oficial = NA_character_, puntaje_esquina = NA_real_)
  if (!nrow(lecturas) || is.null(ix)) return(nada)
  por_calle <- ix$por_calle
  opciones <- list(); mejor_calle <- NULL
  for (k in seq_len(nrow(lecturas))) {
    ca <- buscar_calle(normalizar(lecturas$calle_txt[k]), ix)
    cb <- if (is.na(lecturas$esquina_txt[k])) tibble(calle = character(), puntaje = numeric()) else
      buscar_calle(normalizar(lecturas$esquina_txt[k]), ix)
    n <- lecturas$numero[k]
    if (is.null(mejor_calle) && nrow(ca)) mejor_calle <- ca$calle[1]
    for (x in seq_len(nrow(ca))) {
      a <- por_calle[[ca$calle[x]]]
      pn <- punto_numero(a, n)
      ys <- if (nrow(cb)) seq_len(nrow(cb)) else NA
      for (y in ys) {
        if (!is.na(y) && cb$calle[y] == ca$calle[x]) next
        pe <- if (!is.na(y)) punto_esquina(a, por_calle[[cb$calle[y]]]) else NULL
        # una calle de parecido dudoso (0,7-0,8) solo vale si la esquina existe
        debil <- ca$puntaje[x] < 0.8 || (!is.na(y) && cb$puntaje[y] < 0.8)
        if (debil && is.null(pe)) next
        if (debil) pn <- NULL
        d_ne <- if (!is.null(pn) && !is.null(pe)) dist_m(pn$lon, pn$lat, pe$lon, pe$lat) else NA_real_
        if (!is.null(pn) && !is.null(pe) && d_ne <= 250) {
          pt <- c(pn$lon, pn$lat); met <- "número de puerta, verificado con la esquina"; cal <- 4
        } else if (!is.null(pe) && (is.null(pn) || d_ne <= 1500)) {
          pt <- c(pe$lon, pe$lat); cal <- 3
          met <- if (is.null(pn)) "esquina" else "esquina (el número queda a más de 250 m)"
        } else if (!is.null(pn)) {
          pt <- c(pn$lon, pn$lat); met <- "número de puerta (sin esquina para verificar)"; cal <- 2
        } else if (x == 1 && ca$puntaje[x] >= 0.9 && nrow(a) > 0 &&
                   dist_m(min(a$lon), min(a$lat), max(a$lon), max(a$lat)) <= 2500) {
          pt <- c(median(a$lon), median(a$lat)); met <- "punto medio de la calle (calle de menos de 2,5 km)"; cal <- 1
        } else next
        opciones[[length(opciones) + 1]] <- tibble(
          lon_nueva = pt[1], lat_nueva = pt[2], metodo_geo = met, dist_numero_esquina_m = round(d_ne),
          calle_oficial = ca$calle[x], puntaje_calle = ca$puntaje[x],
          esquina_oficial = if (is.na(y)) NA_character_ else cb$calle[y],
          puntaje_esquina = if (is.na(y)) NA_real_ else cb$puntaje[y],
          orden = cal * 10 + ca$puntaje[x] + if (is.na(y)) 0 else cb$puntaje[y])
      }
    }
  }
  if (!length(opciones)) { nada$calle_oficial <- mejor_calle %||% NA_character_; return(nada) }
  bind_rows(opciones) |> slice_max(orden, n = 1, with_ties = FALSE) |> select(-orden)
}
`%||%` <- function(a, b) if (is.null(a)) b else a


# ---- Programa principal ------------------------------------------------------------
# Los CSV del visor se leen y se escriben como texto, columna por columna,
# para que las filas que no cambian queden idénticas byte a byte (mismo
# formato que write_excel_csv: BOM, texto entre comillas, NA sin comillas).
leer_texto <- function(f) {
  tipado <- read_csv(f, show_col_types = FALSE, guess_max = 1e5)
  txt <- read_csv(f, col_types = cols(.default = "c"), na = "NA", show_col_types = FALSE)
  list(tipado = tipado, txt = txt, entre_comillas = map_lgl(tipado, is.character))
}
escribir_texto <- function(x, f) {
  cols <- imap(x$txt, function(v, nm) {
    out <- if (x$entre_comillas[[nm]]) paste0('"', gsub('"', '""', v, fixed = TRUE), '"') else v
    ifelse(is.na(v), "NA", out)
  })
  lineas <- do.call(paste, c(cols, sep = ","))
  cab <- paste0('"', names(x$txt), '"', collapse = ",")
  con <- file(f, open = "wb")
  writeBin(charToRaw("\ufeff"), con)
  writeBin(charToRaw(paste0(paste(c(cab, lineas), collapse = "\n"), "\n")), con)
  close(con)
}
COLS_GEO <- c("Latitud", "Longitud", "Precision", "TipoCoincidencia")

leer_locales <- function() {
  l <- leer_texto(ARCH$locales)
  # Coordenadas originales de IDE (como texto): se guardan la primera vez y
  # después se parte de ellas.
  ide_txt <- if (file.exists(ARCH$ide)) read_csv(ARCH$ide, col_types = cols(.default = "c"), na = "") else
    l$txt |> select(Eleccion, LocalKeyAnio, all_of(COLS_GEO))
  ide <- ide_txt |> transmute(Eleccion = as.numeric(Eleccion), LocalKeyAnio,
                              Latitud_IDE = as.numeric(Latitud), Longitud_IDE = as.numeric(Longitud),
                              Precision_IDE = Precision, TipoCoincidencia_IDE = TipoCoincidencia)
  loc <- l$tipado |> left_join(ide, by = c("Eleccion", "LocalKeyAnio"))
  stopifnot(nrow(loc) == nrow(l$tipado))
  list(loc = loc, ide_txt = ide_txt)
}

# Geocodifica con el padrón de direcciones cada fila de `dirs_u` (columnas
# Departamento, Localidad, texto, lat_ide, lon_ide, precision_ide). Devuelve
# una fila por dirección: lat_nueva, lon_nueva, metodo_geo, calle y esquina
# oficiales, zona. La usa también scripts/validar_ubicaciones.R.
geocodificar_padron <- function(dirs_u) {
  if (!file.exists(ARCH$direcciones))
    stop("Falta ", ARCH$direcciones, ". No se versiona (licencia de la fuente): generarlo con ",
         "scripts/bajar_direcciones_overture.py y scripts/localidad_direcciones.R (ver scripts/README.md).")
  message("Leyendo puntos de dirección...")
  pts <- read_csv(ARCH$direcciones, show_col_types = FALSE, col_types = "ccccidd") |> filter(!is.na(street))
  nom_calle <- tibble(street = unique(pts$street)) |> mutate(calle = normalizar(street))
  pts <- pts |> left_join(nom_calle, by = "street") |> mutate(loc_norm = norm_lugar(localidad))
  por_dep <- split(pts, pts$dep)
  rm(pts)
  cache <- new.env()
  indice <- function(clave, f) {
    if (is.null(cache[[clave]])) assign(clave, list(ix = f()), envir = cache)
    cache[[clave]]$ix
  }

  message("Geocodificando ", nrow(dirs_u), " direcciones...")
  res <- vector("list", nrow(dirs_u))
  for (i in seq_len(nrow(dirs_u))) {
    r <- dirs_u[i, ]
    lect <- partir_direccion(r$texto)
    dp <- por_dep[[r$Departamento]]
    ix <- NULL; ix_listo <- NULL; g1 <- NULL; tipo_zona <- "sin puntos de dirección"
    if (!is.null(dp) && nrow(lect)) {
      if (r$Departamento == "MO") {
        ix <- indice("MO", function() preparar_zona(dp)); tipo_zona <- "departamento"
      } else {
        en_loc <- !is.na(dp$loc_norm) & dp$loc_norm == norm_lugar(r$Localidad)
        hay_ancla <- !is.na(r$lat_ide) && !startsWith(coalesce(r$precision_ide, ""), "MUY BAJA")
        cerca <- if (hay_ancla) dist_m(dp$lon, dp$lat, r$lon_ide, r$lat_ide) <= RADIO_ANCLA_M else rep(FALSE, nrow(dp))
        tipo_zona <- case_when(any(en_loc) & any(cerca) ~ "localidad + 5 km", any(en_loc) ~ "localidad",
                               any(cerca) ~ "5 km del punto de IDE", TRUE ~ "sin zona")
        # Primero dentro de la localidad; si ahí no aparece por número ni
        # esquina, en la localidad más 5 km alrededor del punto de IDE.
        if (any(en_loc)) {
          ix_loc <- indice(paste(r$Departamento, norm_lugar(r$Localidad)), function() preparar_zona(dp[en_loc, ]))
          g1 <- geocodificar_en_zona(lect, ix_loc)
          if (grepl("^(número de puerta|esquina)", g1$metodo_geo)) ix_listo <- g1
        }
        if (is.null(ix_listo) && any(en_loc | cerca)) {
          clave <- paste(r$Departamento, norm_lugar(r$Localidad),
                         if (hay_ancla) paste(round(r$lat_ide, 3), round(r$lon_ide, 3)) else "")
          ix <- indice(clave, function() preparar_zona(dp[en_loc | cerca, ]))
          if (any(en_loc) && !is.na(g1$lat_nueva)) {
            g2 <- geocodificar_en_zona(lect, ix)
            ix_listo <- if (grepl("^(número de puerta|esquina)", g2$metodo_geo)) g2 else g1
          }
        }
      }
    } else if (!nrow(lect)) tipo_zona <- "sin dirección legible"
    g <- if (!is.null(ix_listo)) ix_listo else geocodificar_en_zona(lect, ix)
    res[[i]] <- g |> mutate(zona = tipo_zona)
    if (i %% 250 == 0) message("  ", i)
  }
  bind_rows(res)
}

regeocodificar <- function(prueba = FALSE) {
  ll <- leer_locales()
  loc <- ll$loc |> mutate(prec = coalesce(Precision_IDE, "SIN DATO"))

  # Puntos que comparten 3+ locales de dirección distinta en la misma elección
  comp <- loc |> filter(!is.na(Latitud_IDE)) |>
    mutate(p5 = paste(Eleccion, round(Latitud_IDE, 5), round(Longitud_IDE, 5))) |>
    group_by(p5) |> summarise(n_dir = n_distinct(paste(NombreLocal, DireccionLocal)), .groups = "drop")
  loc <- loc |> mutate(p5 = paste(Eleccion, round(Latitud_IDE, 5), round(Longitud_IDE, 5))) |>
    left_join(comp, by = "p5") |>
    mutate(punto_compartido = coalesce(n_dir, 0L) >= 3,
           a_corregir = is.na(Latitud_IDE) | !startsWith(prec, "ALTA") | punto_compartido)

  sel <- if (prueba) loc |> filter(startsWith(prec, "ALTA"), !punto_compartido) else loc |> filter(a_corregir)
  dirs_u <- sel |>
    group_by(Departamento, Localidad, NombreLocal, DireccionLocal) |>
    summarise(LocalRaw = first(LocalRaw), elecciones = paste(sort(unique(Eleccion)), collapse = ", "),
              filas = n(), circuitos = sum(CantidadCircuitos), habilitados = sum(TotalHabilitados),
              lat_ide = first(Latitud_IDE), lon_ide = first(Longitud_IDE), precision_ide = first(Precision_IDE),
              punto_compartido = any(punto_compartido), .groups = "drop")
  if (prueba) { set.seed(1); dirs_u <- dirs_u |> slice_sample(n = min(600, nrow(dirs_u))) }

  # Texto a geocodificar: la dirección, o el último tramo del nombre; correcciones a mano
  dirs_u <- dirs_u |> mutate(
    texto = ifelse(!is.na(DireccionLocal) & trimws(DireccionLocal) != "", DireccionLocal,
                   map_chr(NombreLocal, direccion_en_nombre)),
    nota_manual = NA_character_)
  if (file.exists(ARCH$manual) && !prueba) {
    man <- read_csv(ARCH$manual, show_col_types = FALSE, col_types = cols(.default = "c")) |>
      filter(!is.na(direccion_alternativa), trimws(direccion_alternativa) != "")
    k_d <- paste(dirs_u$Departamento, dirs_u$NombreLocal, coalesce(dirs_u$DireccionLocal, ""))
    k_m <- paste(man$Departamento, man$NombreLocal, coalesce(man$DireccionLocal, ""))
    i <- match(k_m, k_d); ok <- !is.na(i)
    dirs_u$texto[i[ok]] <- man$direccion_alternativa[ok]
    dirs_u$nota_manual[i[ok]] <- man$nota[ok]
    if (any(!ok)) message("  ", sum(!ok), " correcciones manuales no coinciden con ningún local a corregir")
  }

  res <- geocodificar_padron(dirs_u)
  dirs_u <- bind_cols(dirs_u, res) |>
    mutate(metodo_geo = ifelse(is.na(nota_manual), metodo_geo,
                               paste0(metodo_geo, " [dirección corregida a mano: ", nota_manual, "]")),
           distancia_al_ide_m = round(dist_m(lon_nueva, lat_nueva, lon_ide, lat_ide)))
  if (prueba) return(dirs_u)

  # Cuándo se usa el punto nuevo: siempre que se encontró, salvo los "centro de
  # calle" de IDE que no comparten punto, donde solo si el nuevo es por número
  # de puerta o esquina (más preciso que un centro de calle).
  alta_calidad <- grepl("^(número de puerta|esquina)", dirs_u$metodo_geo)
  dirs_u <- dirs_u |> mutate(
    usar_nueva = !is.na(lat_nueva) &
      (is.na(lat_ide) | punto_compartido | !startsWith(coalesce(precision_ide, ""), "MEDIA") | alta_calidad),
    Precision_nueva = case_when(
      grepl("^número de puerta", metodo_geo) ~ "ALTA (número de puerta)",
      grepl("^esquina", metodo_geo) ~ "ALTA (esquina)",
      TRUE ~ "MEDIA (centro de calle)"),
    Tipo_nuevo = case_when(
      grepl("^número de puerta, verificado", metodo_geo) ~ "PADRON_PUERTA_VERIFICADA",
      grepl("^número de puerta", metodo_geo) ~ "PADRON_PUERTA",
      grepl("^esquina \\(", metodo_geo) ~ "PADRON_ESQUINA_REVISAR",
      grepl("^esquina", metodo_geo) ~ "PADRON_ESQUINA",
      TRUE ~ "PADRON_CENTRO_CALLE"))

  nuevos <- dirs_u |> filter(usar_nueva) |>
    select(Departamento, Localidad, NombreLocal, DireccionLocal, lat_nueva, lon_nueva, Precision_nueva, Tipo_nuevo)
  loc <- loc |> left_join(nuevos, by = c("Departamento", "Localidad", "NombreLocal", "DireccionLocal")) |>
    mutate(usa = a_corregir & !is.na(lat_nueva),
           Latitud = ifelse(usa, lat_nueva, Latitud_IDE), Longitud = ifelse(usa, lon_nueva, Longitud_IDE),
           Precision = ifelse(usa, Precision_nueva, Precision_IDE),
           TipoCoincidencia = ifelse(usa, Tipo_nuevo, TipoCoincidencia_IDE),
           TieneCoordenadas = !is.na(Latitud))

  # ---- Centros educativos: punto oficial de ANEP ----
  # Pisa al padrón y a IDE en todas las precisiones (ver scripts/ubicar_centros_anep.R).
  qa_anep <- NULL
  if (file.exists(ARCH$anep)) {
    message("Emparejando con los centros educativos de ANEP...")
    anep <- leer_centros_anep(ARCH$anep)
    ref <- loc |> mutate(prec_ref = coalesce(Precision, "SIN DATO"),
                         fiable = !is.na(Latitud) & !startsWith(prec_ref, "MUY BAJA")) |>
      arrange(desc(fiable), desc(startsWith(prec_ref, "ALTA"))) |>
      group_by(Departamento, Localidad, NombreLocal, DireccionLocal) |>
      summarise(lat_ref = ifelse(first(fiable), first(Latitud), NA_real_),
                lon_ref = ifelse(first(fiable), first(Longitud), NA_real_), prec_ref = first(prec_ref),
                elecciones = paste(sort(unique(Eleccion)), collapse = ", "),
                habilitados = sum(TotalHabilitados), .groups = "drop") |>
      as.data.frame()
    m <- emparejar_anep(ref, anep) |>
      mutate(usar_anep = !is.na(lat_anep),
             distancia_m = round(dist_anep_m(lon_anep, lat_anep, lon_ref, lat_ref)))
    loc <- loc |>
      left_join(m |> filter(usar_anep) |> select(Departamento, Localidad, NombreLocal, DireccionLocal,
                                                 lat_anep, lon_anep, subsistema),
                by = c("Departamento", "Localidad", "NombreLocal", "DireccionLocal")) |>
      mutate(con_anep = !is.na(lat_anep), usa = usa | con_anep,
             Latitud = ifelse(con_anep, lat_anep, Latitud), Longitud = ifelse(con_anep, lon_anep, Longitud),
             Precision = ifelse(con_anep, "ALTA (centro educativo ANEP)", Precision),
             TipoCoincidencia = ifelse(con_anep, paste0("ANEP_", subsistema), TipoCoincidencia)) |>
      select(-lat_anep, -lon_anep, -subsistema)
    qa_anep <- m |> filter(!is.na(tipo_anep)) |>
      select(Departamento, Localidad, NombreLocal, DireccionLocal, elecciones, habilitados, tipo_anep, nums_anep,
             ruee, subsistema, nom_centro, localidad_anep, puntaje, n_candidatos, motivo, usar_anep,
             prec_ref, lat_ref, lon_ref, lat_anep, lon_anep, distancia_m) |>
      arrange(Departamento, Localidad, NombreLocal)
  } else message("No está ", ARCH$anep, ": se omite la ubicación por centros de ANEP.")

  # ---- Mismo local en otra elección ----
  # Si un local (LocalMaestroID) quedó aproximado (BAJA, MEDIA o sin punto) en
  # una elección y tiene un punto preciso en otra, se usa ese. Los puntos ALTA
  # no se tocan: si difieren entre elecciones van a la lista para revisar.
  loc <- unificar_elecciones(loc)

  # ---- Correcciones manuales con coordenadas (pisan todo) ----
  if (file.exists(ARCH$manual)) {
    mc <- read_csv(ARCH$manual, show_col_types = FALSE, col_types = cols(.default = "c"))
    if (all(c("lat", "lon") %in% names(mc))) {
      mc <- mc |> filter(!is.na(lat), !is.na(lon)) |>
        transmute(Departamento, NombreLocal, DireccionLocal, lat_man = as.numeric(lat), lon_man = as.numeric(lon))
      loc <- loc |> left_join(mc, by = c("Departamento", "NombreLocal", "DireccionLocal")) |>
        mutate(con_man = !is.na(lat_man), usa = usa | con_man,
               Latitud = ifelse(con_man, lat_man, Latitud), Longitud = ifelse(con_man, lon_man, Longitud),
               Precision = ifelse(con_man, "ALTA (corrección manual)", Precision),
               TipoCoincidencia = ifelse(con_man, "MANUAL", TipoCoincidencia)) |>
        select(-lat_man, -lon_man)
    }
  }
  loc <- loc |> mutate(TieneCoordenadas = !is.na(Latitud))
  qa <- dirs_u |> select(Departamento, Localidad, NombreLocal, DireccionLocal, texto_geocodificado = texto,
                         elecciones, circuitos, habilitados, precision_ide, punto_compartido, lat_ide, lon_ide,
                         zona, calle_oficial, puntaje_calle, esquina_oficial, puntaje_esquina,
                         metodo_geo, dist_numero_esquina_m, lat_nueva, lon_nueva, distancia_al_ide_m, usar_nueva) |>
    arrange(Departamento, Localidad, NombreLocal)
  list(qa = qa, qa_anep = qa_anep, revisar = lista_revisar(loc, qa_anep), locales = loc, ide_txt = ll$ide_txt)
}

# Orden de confianza de las fuentes, de mejor a peor
RANGO_FUENTE <- c("MANUAL", "ANEP_DGEIP", "ANEP_DGES", "ANEP_DGETP", "ANEP_CFE", "PADRON_PUERTA_VERIFICADA",
                  "PADRON_PUERTA", "PADRON_ESQUINA")

unificar_elecciones <- function(loc) {
  preciso <- function(l) !is.na(l$Latitud) & grepl("^ALTA", coalesce(l$Precision, ""))
  donantes <- loc |> filter(!is.na(LocalMaestroID), preciso(loc)) |>
    mutate(rango = coalesce(match(TipoCoincidencia, RANGO_FUENTE), length(RANGO_FUENTE) + 1L)) |>
    arrange(LocalMaestroID, rango, desc(Eleccion)) |>
    distinct(LocalMaestroID, .keep_all = TRUE) |>
    transmute(LocalMaestroID, lat_d = Latitud, lon_d = Longitud, tipo_d = TipoCoincidencia, elec_d = Eleccion)
  loc <- loc |> left_join(donantes, by = "LocalMaestroID") |>
    mutate(cerca = is.na(Latitud) | !startsWith(coalesce(Precision, ""), "BAJA") |
             dist_m(lon_d, lat_d, Longitud, Latitud) <= 15000,   # BAJA es el centro de la localidad: el local está cerca
           con_otra = !(!is.na(Latitud) & grepl("^ALTA", coalesce(Precision, ""))) & !is.na(lat_d) &
             elec_d != Eleccion & cerca,
           usa = usa | con_otra,
           Latitud = ifelse(con_otra, lat_d, Latitud), Longitud = ifelse(con_otra, lon_d, Longitud),
           Precision = ifelse(con_otra, paste0("ALTA (mismo local en ", elec_d, ")"), Precision),
           TipoCoincidencia = ifelse(con_otra, paste0("OTRA_ELECCION_", tipo_d), TipoCoincidencia))
  message("Mismo local en otra elección: ", sum(loc$con_otra), " locales toman el punto de otra elección.")
  loc |> select(-lat_d, -lon_d, -tipo_d, -elec_d, -cerca, -con_otra)
}

# Lista para revisar a mano (una fila por local y motivo), con enlace al mapa.
# prioridad 1: dos fuentes precisas no coinciden o el local no tiene punto;
# prioridad 2: ubicación aproximada (centro de localidad o de calle).
lista_revisar <- function(loc, qa_anep) {
  clave <- c("Departamento", "Localidad", "NombreLocal", "DireccionLocal")
  base <- loc |> group_by(across(all_of(clave))) |>
    summarise(elecciones = paste(sort(unique(Eleccion)), collapse = ", "), habilitados = sum(TotalHabilitados),
              Precision = paste(unique(Precision), collapse = " / "),
              Latitud = first(Latitud), Longitud = first(Longitud), .groups = "drop")
  r <- list()
  if (!is.null(qa_anep)) {
    r$otra_loc <- qa_anep |> filter(usar_anep, grepl("otra localidad", motivo)) |>
      transmute(across(all_of(clave)), prioridad = 1L,
                motivo_revision = paste0("escuela: ANEP la ubica en ", localidad_anep, ", a ",
                                         round(distancia_m / 1000), " km del punto que tenía (", prec_ref, ")"))
    r$lejos <- qa_anep |> filter(usar_anep, !grepl("otra localidad", motivo), distancia_m > 1000,
                                 startsWith(prec_ref, "ALTA")) |>
      transmute(across(all_of(clave)), prioridad = 1L,
                motivo_revision = paste0("ANEP (", nom_centro, ") está a ", round(distancia_m / 1000, 1),
                                         " km del punto por dirección (", prec_ref, ")"))
  }
  aprox <- base |> filter(is.na(Latitud) | !grepl("^ALTA", Precision))
  if (!is.null(qa_anep)) aprox <- aprox |>
    left_join(qa_anep |> filter(!usar_anep) |> select(all_of(clave), motivo_anep = motivo), by = clave)
  else aprox$motivo_anep <- NA_character_
  r$aprox <- aprox |>
    transmute(across(all_of(clave)), prioridad = ifelse(is.na(Latitud), 1L, 2L),
              motivo_revision = paste0(ifelse(is.na(Latitud), "sin coordenadas", paste0("ubicación aproximada: ", Precision)),
                                       ifelse(is.na(motivo_anep), "", paste0(" (centro educativo sin punto de ANEP: ", motivo_anep, ")"))))
  r$elecciones <- loc |> filter(!is.na(LocalMaestroID), !is.na(Latitud)) |>
    group_by(LocalMaestroID) |>
    filter(n_distinct(Eleccion) > 1,
           max(dist_m(Longitud, Latitud, first(Longitud), first(Latitud))) > 300) |>
    ungroup() |> distinct(across(all_of(clave))) |>
    mutate(prioridad = 1L, motivo_revision = "el mismo local está en puntos distintos según la elección (más de 300 m)")
  bind_rows(r) |> left_join(base, by = clave) |>
    mutate(mapa = ifelse(is.na(Latitud), NA_character_,
                         sprintf("https://www.openstreetmap.org/?mlat=%.6f&mlon=%.6f#map=18/%.6f/%.6f",
                                 Latitud, Longitud, Latitud, Longitud))) |>
    select(prioridad, Departamento, Localidad, NombreLocal, DireccionLocal, motivo_revision, elecciones, habilitados,
           Precision, Latitud, Longitud, mapa) |>
    arrange(prioridad, Departamento, Localidad, NombreLocal, motivo_revision)
}

escribir <- function(r) {
  # Texto nuevo de las columnas de ubicación: el punto nuevo donde se usa; si
  # no, el de IDE tal como estaba escrito.
  ide <- r$ide_txt |> mutate(Eleccion = as.character(Eleccion))
  nuevo <- r$locales |> transmute(
    Eleccion = as.character(Eleccion), LocalKeyAnio, usa,
    Latitud_n = as.character(round(Latitud, 6)), Longitud_n = as.character(round(Longitud, 6)),
    Precision_n = Precision, Tipo_n = TipoCoincidencia) |>
    left_join(ide, by = c("Eleccion", "LocalKeyAnio")) |>
    transmute(Eleccion, LocalKeyAnio,
              Latitud = ifelse(usa, Latitud_n, Latitud), Longitud = ifelse(usa, Longitud_n, Longitud),
              Precision = ifelse(usa, Precision_n, Precision),
              TipoCoincidencia = ifelse(usa, Tipo_n, TipoCoincidencia),
              TieneCoordenadas = ifelse(is.na(Latitud), "FALSE", "TRUE"))
  for (f in c(ARCH$locales, ARCH$circuitos)) {
    x <- leer_texto(f)
    orden <- names(x$txt)
    # los circuitos fictos (CRV 9000+) no tienen local: quedan como están
    k <- match(paste(x$txt$Eleccion, x$txt$LocalKeyAnio), paste(nuevo$Eleccion, nuevo$LocalKeyAnio))
    con <- !is.na(x$txt$LocalKeyAnio)
    stopifnot(!anyNA(k[con]))
    for (cc in c(COLS_GEO, "TieneCoordenadas")) x$txt[[cc]][con] <- nuevo[[cc]][k[con]]
    escribir_texto(x, f)
    tip <- read_csv(f, show_col_types = FALSE, guess_max = 1e5)
    saveRDS(tip, sub("\\.csv$", ".rds", f), compress = "xz")
  }
  if (!file.exists(ARCH$ide)) write_csv(r$ide_txt, ARCH$ide, na = "")
  write_csv(r$qa, ARCH$qa, na = "")
  if (!is.null(r$qa_anep)) write_csv(r$qa_anep, ARCH$qa_anep, na = "")
  write_csv(r$revisar, ARCH$revisar, na = "")
}

if (sys.nframe() == 0) {
  args <- commandArgs(trailingOnly = TRUE)
  if ("--prueba" %in% args) {
    p <- regeocodificar(prueba = TRUE)
    message("Prueba contra locales ALTA de IDE que no comparten punto (muestra de ", nrow(p), "):")
    print(p |> mutate(encontrado = !is.na(lat_nueva)) |> group_by(Montevideo = Departamento == "MO") |>
            summarise(n = n(), encontrados = sum(encontrado),
                      mediana_m = median(distancia_al_ide_m, na.rm = TRUE),
                      p75_m = quantile(distancia_al_ide_m, .75, na.rm = TRUE),
                      p90_m = quantile(distancia_al_ide_m, .9, na.rm = TRUE),
                      mas_de_500m = sum(distancia_al_ide_m > 500, na.rm = TRUE)))
  } else {
    r <- regeocodificar()
    print(count(r$qa, usar_nueva, metodo = sub(" \\[.*", "", metodo_geo), wt = circuitos, name = "filas_circuito"))
    print(r$locales |> group_by(Eleccion, Montevideo = Departamento == "MO") |>
            summarise(locales = n(), corregidos = sum(usa), bajas_antes = sum(!startsWith(prec, "ALTA") | is.na(Latitud_IDE)),
                      bajas_despues = sum(!startsWith(coalesce(Precision, "SIN"), "ALTA")),
                      con_anep = sum(TipoCoincidencia %in% paste0("ANEP_", c("DGEIP", "DGES", "DGETP", "CFE"))),
                      .groups = "drop"))
    if (!is.null(r$qa_anep)) print(as.data.frame(count(r$qa_anep, tipo_anep, usar_anep, wt = habilitados, name = "habilitados")))
    print(as.data.frame(count(r$revisar, prioridad, motivo = sub(":.*| \\(.*| a [0-9].*", "", motivo_revision),
                              name = "locales_a_revisar")))
    if ("--write" %in% args) {
      escribir(r)
      message("Escrito: ", ARCH$locales, ", ", ARCH$circuitos, " (y .rds), ", ARCH$qa, ", ",
              ARCH$qa_anep, ", ", ARCH$revisar)
    } else message("(no se escribió nada; correr con --write para aplicar)")
  }
}
