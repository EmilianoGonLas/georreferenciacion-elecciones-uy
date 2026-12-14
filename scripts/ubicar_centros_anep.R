# =============================================================================
# ubicar_centros_anep.R
# -----------------------------------------------------------------------------
# Funciones para ubicar los locales de votación que son centros educativos
# públicos (escuelas, jardines, liceos, UTU, institutos de formación docente)
# en el punto oficial de ANEP (data/centros_anep_2026.csv, ver
# scripts/preparar_centros_anep.R). La lee scripts/regeocodificar_padron.R.
#
# Por qué. La mayoría de los locales son escuelas y liceos. Su dirección en el
# plan circuital es muchas veces vaga en el interior ("S/N", "casi vía férrea",
# "Ruta 5 km 29"), y la geocodificación por dirección los deja en el centro de
# una calle o de la localidad. ANEP publica dónde está cada centro.
#
# Cómo se lee el nombre del local. Se parte en tramos por " - ", ", " y
# paréntesis ("ESCUELA N° 227, RUTA 8 KM 25"). El tramo con la palabra clave
# (ESCUELA, JARDÍN, LICEO, UTU, ESCUELA TÉCNICA, IFD, CERP...) da el tipo, el
# número y las palabras del nombre; los otros tramos se usan como dirección si
# el local no trae una. Las escuelas compartidas ("ESCUELA N° 227 - N° 130",
# "ESC. 78 Y 88", "N° 87/91") dan varios números. "EX UTU", "EX ESCUELA" no
# cuentan. Los locales de colegios privados, inspecciones, la Universidad,
# etc. no se tocan.
#
# Cómo se empareja (por combinación única de Departamento, Localidad,
# NombreLocal y DireccionLocal):
#   - Escuelas y jardines (DGEIP): por departamento y número. La numeración es
#     única en cada departamento ("ESCUELA N° 204" de Canelones = CANELONES -
#     204). Se prueba cada número del nombre, en orden. Se acepta aunque el
#     punto que ya tenía el local esté lejos: los puntos "ALTA" de IDE y del
#     padrón fallan seguido en el interior (escuelas de Durazno a 70 km). Si
#     ANEP la ubica en otra localidad y a más de 15 km, se lista para revisar.
#   - Liceos (DGES), UTU (DGETP) e institutos de formación docente (CFE): entre
#     los centros del departamento que están en la misma localidad (según ANEP)
#     o a menos de 8 km del punto que ya tenía el local, se elige por puntaje:
#       + número igual ("LICEO N° 2"; si los dos tienen número y difieren, se
#         descarta),
#       + palabras del nombre que no son el tipo ni la localidad: si no hay
#         número igual, el 60% de ellas (las de 5 letras o más) tiene que estar
#         en el nombre de ANEP. Así "LICEO SALESIANO" o "ESCUELA AGRARIA LAS
#         CAMELIAS" no se confunden con el liceo público o la UTU del pueblo,
#       + calle de la dirección igual a la de ANEP,
#       + misma localidad, cercanía al punto que ya tenía, sede central.
#     Se acepta si el mejor le saca 1 punto al segundo, sin contar candidatos
#     a menos de 150 m del mejor (sede y anexo en el mismo predio). Si no, el
#     local queda como estaba y se lista para revisar.
# =============================================================================

DEP_ANEP <- c(ARTIGAS = "AR", CANELONES = "CA", `CERRO LARGO` = "CL", COLONIA = "CO", DURAZNO = "DU",
              FLORES = "FS", FLORIDA = "FD", LAVALLEJA = "LA", MALDONADO = "MA", MONTEVIDEO = "MO",
              PAYSANDU = "PA", `RIO NEGRO` = "RN", RIVERA = "RV", ROCHA = "RO", SALTO = "SA",
              `SAN JOSE` = "SJ", SORIANO = "SO", TACUAREMBO = "TA", `TREINTA Y TRES` = "TT")
SUBSISTEMA_TIPO <- c(ESC = "DGEIP", LIC = "DGES", UTU = "DGETP", CFE = "CFE")
RADIO_ANEP_M <- 8000   # liceos/UTU/CFE: candidatos a esta distancia del punto que ya tenía el local
LEJOS_ANEP_M <- 15000  # escuelas: más lejos que esto y en otra localidad, se lista para revisar
MISMO_PREDIO_M <- 150  # candidatos a menos de esto del mejor no lo vuelven ambiguo
UMBRAL_NOMBRE <- 0.6   # parte de las palabras del nombre que tiene que estar en ANEP
# Especialidades de UTU: un local que no las nombra no va a esos centros si hay otro
ESPECIALIDAD_UTU <- c("AGRARIA", "LECHERIA", "VITIVINICULTURA", "HOTELERIA", "BELLEZA", "MARITIMA",
                      "GRAFICAS", "CONSTRUCCION", "INFORMATICA", "COMERCIO", "ADMINISTRACION", "PREVENCIONISTA")

# Palabras clave de cada tipo (sobre el texto normalizado). El orden importa:
# CFE y UTU antes que LICEO y ESCUELA ("ESCUELA TÉCNICA" es UTU).
CLAVE_ANEP <- c(
  CFE = paste0("\\b(?:IFD|I F D|CERP|IPA|INET|IFES|INSTITUTO DE FORMACION DOCENTE|FORMACION DOCENTE|",
               "INSTITUTOS? NORMAL(?:ES)?|INSTITUTO DE PROFESORES)\\b"),
  UTU = paste0("\\b(?:UTU|U T U|CETP|ESC(?:UELA)? TEC(?:NICA)?|ESC(?:UELA)? AGRARIA|INSTITUTO TECNOLOGICO|",
               "ESCUELA SUPERIOR|POLO EDUCATIVO|POLO TECNOLOGICO|ESC(?:UELA)? DEL HOGAR|ESCUELA INDUSTRIAL|",
               "ESC(?:UELA)? (?:DE )?INDUSTRIAS|ESC(?:UELA)? (?:DE )?ARTES? Y ARTESANIAS|",
               "ESC(?:UELA)? DE CONSTRUCCION|ESC(?:UELA)? DE HOTELERIA|ESC(?:UELA)? DE ADM(?:INISTRACION)?)\\b"),
  LIC = "\\bLICEOS?\\b",
  ESC = "\\b(?:ESCUELAS?|ESC|JARDIN(?:ES)?|INFANTES)\\b")
PRIVADO_ANEP <- "\\b(?:COLEGIO|INSPECCION|INSP|INSPECTORIA|UNIVERSITARIA|UNIVERSIDAD|FACULTAD|UTEC)\\b"
# Palabras que pueden ir entre la palabra clave y el número ("ESCUELA RURAL 45")
RELLENO_NUM <- paste0("(?:RURAL|ESPECIAL|PUBLICA|HABILITADA|URBANA|PRACTICA|GRANJA|DE|TIEMPO|COMPLETO|T|C|TC|",
                      "APLICACION|INFANTES|ASIST|MIXTA|EXPERIMENTAL|AGRARIA|TECNICA|DPTAL|DEPARTAMENTAL)")

# Mayúsculas, sin tildes, "N°"/"Nº"/"NRO." -> " N ", solo letras, números y espacios
norm_anep <- function(x) {
  x <- ifelse(is.na(x), "", x)
  x <- gsub("N\\s*[°º]\\.?|\\bNRO\\b\\.?|\\bNUM\\b\\.?|\\bNO\\.?\\s*(?=[0-9])", " N ", toupper(x), perl = TRUE)
  x <- toupper(stringi::stri_trans_general(x, "Latin-ASCII"))
  x <- gsub("[^A-Z0-9 ]", " ", x)
  trimws(gsub(" +", " ", x))
}
PALABRAS_VACIAS_ANEP <- c("N", "DE", "DEL", "LA", "LAS", "LOS", "EL", "Y", "E", "EN", "A", "AL", "P", "C",
                          "LICEO", "ESCUELA", "ESC", "TECNICA", "TEC", "UTU", "U", "T", "AGRARIA", "JARDIN",
                          "INFANTES", "INFANTE", "PUBLICO", "PUBLICA", "DPTAL", "DEPARTAMENTAL", "LOCAL", "NUEVO",
                          "GIMNASIO", "ENTRADA", "POR", "SEDE", "CENTRAL", "ANEXO", "PRIMARIA", "SECUNDARIA", "DEPTAL",
                          "CICLO", "BASICO", "BACHILLERATO", "TURNO", "SALON", "SALONES", "PUERTA", "PORTON",
                          "IFD", "CERP", "INSTITUTO", "FORMACION", "DOCENTE", "DR", "MTRO", "MTRA", "MAESTRO",
                          "MAESTRA", "PROF", "GRAL", "S", "SN", "ESQ", "ESQUINA", "CASI", "ENTRE", "KM", "RUTA",
                          "CALLE", "AV", "AVDA", "AVENIDA", "BV", "BULEVAR", "CNO", "CAMINO", "OFICIAL", "PB",
                          "PLANTA", "BAJA", "ALTA", "IZQ", "IZQUIERDA", "DER", "DERECHA", "PRINCIPAL",
                          "PINCIPAL", "FONDO", "RINCON", "COMEDOR", "PATIO", "PISO", "AULA", "AULAS", "HALL",
                          "ACCESO", "LADO", "FRENTE", "INGRESO", "PLANTA", "NIVEL", "BLOCK", "ALA", "RURAL",
                          "HABILITADA", "PRACTICA", "URBANA", "TIEMPO", "COMPLETO", "ESPECIAL", "PRIMERO",
                          "SEGUNDO", "TERCERO", "1ERO", "2DO", "3ERO", "4TO", "5TO", "6TO", "1ER", "2DA")
palabras_anep <- function(x) {
  t <- strsplit(norm_anep(x), " ", fixed = TRUE)
  lapply(t, function(v) unique(v[nchar(v) >= 3 & !v %in% PALABRAS_VACIAS_ANEP & !grepl("[0-9]", v)]))
}
# Proporción de las palabras de a que aparecen en b: iguales, con las mismas 5
# primeras letras, o (en palabras de 5 letras o más) con una letra de diferencia
# ("LARGUERO" / "LARGHERO", "DAVIT" / "DAVYT"). Si a tiene palabras de 5 letras
# o más, se cuentan solo esas.
coincidencia <- function(a, b) {
  if (!length(a)) return(NA_real_)
  if (any(nchar(a) >= 5)) a <- a[nchar(a) >= 5]
  if (!length(b)) return(0)
  mean(vapply(a, function(w) any(w == b | (nchar(w) >= 5 & nchar(b) >= 5 &
                                             (substr(b, 1, 5) == substr(w, 1, 5) |
                                              stringdist::stringdist(w, b, method = "osa") <= 1))), logical(1)))
}
# Abreviaturas frecuentes en el plan circuital
ABREV_ANEP <- c("\\bR BCO\\b" = "RIO BRANCO", "\\bCOL\\b" = "COLONIA", "\\bGDE\\b" = "GRANDE",
                "\\bSTA\\b" = "SANTA", "\\bSTO\\b" = "SANTO", "\\bCUCH\\b" = "CUCHILLA",
                "\\bPTA\\b" = "PUNTA", "\\bBAL\\b" = "BALNEARIO", "\\bIAVA\\b" = "VAZQUEZ ACEVEDO")
expandir_abrev <- function(x) {
  for (k in names(ABREV_ANEP)) x <- gsub(k, ABREV_ANEP[[k]], x, perl = TRUE)
  x
}

# Tramos del nombre: " - ", ", " (no "12,500"), paréntesis, ";". Antes, las
# listas de números de escuela ("227 - N° 130", "87/91", "183 / N° 229") se
# pasan a "Y" para que no se corten.
tramos_nombre <- function(x) {
  x <- toupper(ifelse(is.na(x), "", x))
  x <- gsub("(\\d)\\s*/\\s*(?=(N\\s*[°º.]*\\s*)?\\d)", "\\1 Y ", x, perl = TRUE)
  x <- gsub("\\s*[-/–]\\s*(?=(N\\s*[°º]|NRO\\b)\\s*\\.?\\s*\\d)", " Y ", x, perl = TRUE)
  strsplit(x, "\\s+[-–]\\s*|\\s*[-–]\\s+|,(?!\\d)|\\(|\\)|;", perl = TRUE)
}

# Tipo de centro, números y tramos del nombre del local de votación
tipo_local_anep <- function(nombre) {
  tr <- lapply(tramos_nombre(nombre), function(s) {
    s <- norm_anep(s)
    s <- gsub("\\bEX (?:UTU|ESCUELA|ESC|LICEO|JARDIN|COLEGIO)\\b(?: TECNICA| AGRARIA)?(?: N)?(?: [0-9]{1,3}\\b)?", " ", s, perl = TRUE)
    s <- trimws(gsub(" +", " ", s))
    s[nzchar(s)]
  })
  todo <- vapply(tr, paste, character(1), collapse = " ")
  tipo <- rep(NA_character_, length(todo))
  for (t in names(CLAVE_ANEP)) {
    if (t == "LIC") tipo[is.na(tipo) & grepl(PRIVADO_ANEP, todo, perl = TRUE)] <- "PRIV"
    i <- is.na(tipo) & grepl(CLAVE_ANEP[[t]], todo, perl = TRUE)
    tipo[i] <- t
  }
  tipo[tipo %in% "PRIV"] <- NA_character_
  seg <- resto <- rep("", length(todo)); nums <- rep(NA_character_, length(todo))
  for (i in which(!is.na(tipo))) {
    k <- grep(CLAVE_ANEP[[tipo[i]]], tr[[i]], perl = TRUE)[1]
    seg[i] <- tr[[i]][k]; resto[i] <- paste(tr[[i]][-k], collapse = ", ")
    s <- seg[i]
    m <- stringi::stri_match_first_regex(s, paste0(CLAVE_ANEP[[tipo[i]]], "(?: ", RELLENO_NUM, "){0,3} (?:N )?([0-9]{1,3})\\b((?: (?:Y N|Y|N) [0-9]{1,3}\\b)*)"))
    n <- if (!is.na(m[1, 2])) c(m[1, 2], stringi::stri_extract_all_regex(m[1, 3], "[0-9]+")[[1]]) else {
      pos <- stringi::stri_locate_first_regex(s, CLAVE_ANEP[[tipo[i]]])[1, 2]
      stringi::stri_match_first_regex(substring(s, pos + 1), "\\bN ([0-9]{1,3})\\b")[1, 2]
    }
    n <- c(n, stringi::stri_match_all_regex(s, "\\bY N ([0-9]{1,3})\\b")[[1]][, 2])
    n <- unique(as.character(as.integer(n[!is.na(n)])))
    if (length(n)) nums[i] <- paste(n, collapse = " ")
  }
  data.frame(tipo_anep = tipo, num_anep = suppressWarnings(as.integer(sub(" .*", "", nums))),
             nums_anep = nums, tramo_tipo = seg, tramo_resto = resto, stringsAsFactors = FALSE)
}

leer_centros_anep <- function(f) {
  a <- readr::read_csv(f, show_col_types = FALSE, col_types = readr::cols(.default = "c", lon = "d", lat = "d"))
  # Centros educativos asociados (funcionan dentro de una escuela) y oficinas: fuera
  a <- a[!grepl("^C\\.E\\.[AC]\\.|^DIVISION ", a$nom_centro), ]
  a$dep <- unname(DEP_ANEP[norm_anep(a$depto)])
  a$num <- ifelse(a$subsistema == "DGEIP",
                  suppressWarnings(as.integer(sub(".*[-–] *", "", a$cod_centro))), NA_integer_)
  m <- stringi::stri_match_first_regex(norm_anep(a$nom_centro), "\\bN ([0-9]{1,3})\\b")
  a$num <- ifelse(is.na(a$num), suppressWarnings(as.integer(m[, 2])), a$num)
  a$loc_n <- norm_anep(a$localidad)
  a$barrio_n <- norm_anep(a$barrio_paraje)
  a$nom_n <- norm_anep(a$nom_centro)
  a$especialidad <- lapply(strsplit(a$nom_n, " ", fixed = TRUE), intersect, ESPECIALIDAD_UTU)
  a$palabras <- palabras_anep(paste(a$nom_centro, a$nom_reparticion, a$barrio_paraje, a$localidad))
  a$calle_p <- palabras_anep(a$calle)
  a
}

dist_anep_m <- function(lon1, lat1, lon2, lat2) {
  kx <- 111320 * cos(-33 * pi / 180); ky <- 110574
  sqrt(((lon1 - lon2) * kx)^2 + ((lat1 - lat2) * ky)^2)
}
# Misma localidad: la de ANEP, su barrio o paraje, o el nombre del centro
# ("EL DORADO - 18 DE MAYO") coinciden con la Localidad del plan circuital.
# Con dos palabras o más, alcanza con que estén todas ("DELTA EL TIGRE" /
# "DELTA DEL TIGRE Y VILLAS", "COLONIA ARTIGAS" / "COLONIA JOSE ARTIGAS").
misma_localidad_anep <- function(a, loc_voto) {
  v <- expandir_abrev(norm_anep(loc_voto))
  pv <- palabras_anep(v)[[1]]
  igual <- function(x) {
    si <- x == v | (nchar(v) >= 4 & nchar(x) >= 4 & (startsWith(x, v) | startsWith(v, x)))
    if (length(pv) >= 2) si <- si | vapply(strsplit(x, " ", fixed = TRUE), function(t) all(pv %in% t), logical(1))
    si
  }
  igual(a$loc_n) | igual(a$barrio_n) | (nchar(v) >= 4 & grepl(paste0("\\b", v, "\\b"), a$nom_n))
}
# Coincidencia de la dirección con la calle de ANEP: la mejor de sus calles
# ("B. BRUM Y PILAR CABRERA", "ACUÑA DE FIGUEROA C/ 3 DE FEBRERO")
coincidencia_dir <- function(dir_n, calle_p) {
  partes <- strsplit(dir_n, "\\b(?:ESQ|ESQUINA|CASI|ENTRE|Y|C)\\b", perl = TRUE)[[1]]
  partes <- Filter(length, palabras_anep(partes))
  if (!length(partes)) return(NA_real_)
  max(vapply(partes, coincidencia, numeric(1), b = calle_p))
}

# Empareja cada local (fila de `u`: Departamento, Localidad, NombreLocal,
# DireccionLocal, lat_ref, lon_ref, prec_ref) con un centro de ANEP.
emparejar_anep <- function(u, anep) {
  tl <- tipo_local_anep(u$NombreLocal)
  # En algunos planes (Salto, Paysandú 2014/2019) el nombre del centro está en
  # la dirección ("BO. H. QUIROGA - ESCUELA Nº92"). Se usa si el nombre no es
  # un centro y la dirección no lo nombra como referencia ("PEGADO A LA ESCUELA").
  td <- tipo_local_anep(u$DireccionLocal)
  ref_cerca <- grepl("\\b(FRENTE|JUNTO|CASI|LADO|DETRAS|ESQ|ESQUINA|PEGADO|ENFRENTE)\\b(?: [A-Z]+){0,3} (ESCUELA|ESCUELAS|LICEO|UTU)\\b",
                     norm_anep(u$DireccionLocal), perl = TRUE)
  en_dir <- is.na(tl$tipo_anep) & !is.na(td$tipo_anep) & !ref_cerca
  tl[en_dir, ] <- td[en_dir, ]
  tl$tramo_resto[en_dir] <- ifelse(is.na(u$NombreLocal[en_dir]), "", u$NombreLocal[en_dir])
  u$DireccionLocal_m <- ifelse(en_dir, NA_character_, u$DireccionLocal)
  u <- cbind(u, tl)
  res <- vector("list", nrow(u))
  fila <- function(a = NULL, j = NA, puntaje = NA_real_, n = 0L, motivo) {
    if (is.null(a)) return(data.frame(ruee = NA_character_, subsistema = NA_character_, nom_centro = NA_character_,
                                      localidad_anep = NA_character_, lat_anep = NA_real_, lon_anep = NA_real_,
                                      puntaje = NA_real_, n_candidatos = n, motivo = motivo))
    data.frame(ruee = a$ruee[j], subsistema = a$subsistema[j], nom_centro = a$nom_centro[j],
               localidad_anep = a$localidad[j], lat_anep = a$lat[j], lon_anep = a$lon[j],
               puntaje = puntaje, n_candidatos = n, motivo = motivo)
  }
  # Primero las escuelas: sus puntos de ANEP dan el "ancla" de cada Localidad
  # del plan (mediana de sus escuelas), que sirve para buscar liceos y UTU
  # cuando el punto que ya tenía el local está lejos o no existe (Rivera
  # "CENTRO" con un punto de IDE a 80 km).
  ancla <- NULL
  for (i in c(which(u$tipo_anep %in% "ESC"), which(!u$tipo_anep %in% "ESC"))) {
    if (is.null(ancla) && !u$tipo_anep[i] %in% "ESC") {
      ie <- which(u$tipo_anep %in% "ESC")
      ancla <- data.frame(Departamento = character(0), Localidad = character(0), lat_anep = numeric(0), lon_anep = numeric(0))
      if (length(ie)) {
        e <- cbind(u[ie, c("Departamento", "Localidad")], do.call(rbind, res[ie])[, c("lat_anep", "lon_anep")])
        e <- e[!is.na(e$lat_anep), ]
        if (nrow(e)) ancla <- aggregate(cbind(lat_anep, lon_anep) ~ Departamento + Localidad, e, stats::median)
      }
    }
    r <- u[i, ]
    if (is.na(r$tipo_anep)) { res[[i]] <- fila(motivo = "no es un centro público de ANEP"); next }
    a <- anep[anep$subsistema == SUBSISTEMA_TIPO[[r$tipo_anep]] & !is.na(anep$dep) & anep$dep == r$Departamento, ]
    hay_ref <- !is.na(r$lat_ref)
    d <- if (hay_ref) dist_anep_m(a$lon, a$lat, r$lon_ref, r$lat_ref) else rep(NA_real_, nrow(a))
    misma_loc <- misma_localidad_anep(a, r$Localidad)
    if (r$tipo_anep == "ESC") {
      if (is.na(r$nums_anep)) { res[[i]] <- fila(motivo = "escuela sin número en el nombre"); next }
      k <- integer(0)
      for (nn in as.integer(strsplit(r$nums_anep, " ")[[1]])) {
        k <- which(a$num == nn)
        if (length(k) > 1) {   # número repetido (centros sin código): el de la misma localidad o el más cercano
          k2 <- k[misma_loc[k]]
          k <- if (length(k2) == 1) k2 else if (hay_ref) k[which.min(d[k])] else k
        }
        if (length(k) == 1) break
      }
      if (length(k) != 1) { res[[i]] <- fila(n = length(k), motivo = if (!length(k)) "número de escuela no está en ANEP" else "número repetido en ANEP"); next }
      lejos <- hay_ref && !is.na(d[k]) && d[k] > LEJOS_ANEP_M && !misma_loc[k]
      res[[i]] <- fila(a, k, 3, 1L, if (lejos) "número de escuela (ANEP en otra localidad y lejos)" else "número de escuela")
      next
    }
    an <- ancla[ancla$Departamento == r$Departamento & ancla$Localidad == r$Localidad, ]
    d_an <- if (nrow(an)) dist_anep_m(a$lon, a$lat, an$lon_anep[1], an$lat_anep[1]) else rep(NA_real_, nrow(a))
    k <- which(misma_loc | (!is.na(d) & d <= RADIO_ANEP_M) | (!is.na(d_an) & d_an <= RADIO_ANEP_M))
    if (!length(k)) { res[[i]] <- fila(motivo = "ningún centro de ANEP en la localidad o a menos de 8 km"); next }
    pal_loc <- palabras_anep(expandir_abrev(norm_anep(r$Localidad)))[[1]]
    pal_nom <- setdiff(palabras_anep(expandir_abrev(r$tramo_tipo))[[1]], pal_loc)
    # ¿el tramo trae una dirección? ("LICEO LOCAL. CLAUZOLLES 794")
    con_dir <- grepl("[0-9]|\\b(S N|ESQ|ESQUINA|CASI|ENTRE)\\b", r$tramo_tipo)
    dir_txt <- if (!is.na(r$DireccionLocal_m) && nzchar(trimws(r$DireccionLocal_m))) r$DireccionLocal_m else r$tramo_resto
    dir_n <- norm_anep(dir_txt)
    esp_local <- intersect(strsplit(r$tramo_tipo, " ", fixed = TRUE)[[1]], ESPECIALIDAD_UTU)
    generico <- !length(pal_nom) && is.na(r$num_anep)
    pts <- vapply(k, function(j) {
      # nombre genérico ("UTU", "LICEO"): solo centros de la localidad, a menos de 1 km
      # del punto que tenía o a menos de 3 km del ancla de sus escuelas
      if (generico && !misma_loc[j] && !(!is.na(d[j]) && d[j] < 1000) && !(!is.na(d_an[j]) && d_an[j] < 3000) &&
          !(length(pal_loc) && all(pal_loc %in% a$palabras[[j]]))) return(-Inf)
      p <- 0; num_igual <- FALSE
      if (!is.na(r$num_anep) && !is.na(a$num[j])) {
        if (r$num_anep != a$num[j]) return(-Inf)
        p <- p + 3; num_igual <- TRUE
      }
      if (is.na(r$num_anep) && (is.na(a$num[j]) || a$num[j] == 1)) p <- p + 0.5
      # las palabras del nombre pueden ser la calle de ANEP si el tramo trae dirección o el centro está a menos de 1 km
      cerca <- !is.na(d[j]) && d[j] < 1000
      cn <- coincidencia(pal_nom, if (con_dir || cerca) c(a$palabras[[j]], a$calle_p[[j]]) else a$palabras[[j]])
      if (!is.na(cn)) {
        if (!num_igual && cn < UMBRAL_NOMBRE) return(-Inf)
        p <- p + 2 * cn
      }
      cd <- coincidencia_dir(dir_n, a$calle_p[[j]])
      if (!is.na(cd)) p <- p + 1.5 * cd
      if (length(pal_loc) && all(pal_loc %in% a$palabras[[j]])) p <- p + 1
      if (length(setdiff(a$especialidad[[j]], esp_local))) p <- p - 1.5
      if (identical(a$tipo_reparticion[j], "SEDE CENTRAL")) p <- p + 0.3
      if (misma_loc[j]) p <- p + 1.5
      if (!is.na(d[j])) p <- p + if (d[j] < 300) 1 else if (d[j] < 1000) 0.5 else 0
      p
    }, numeric(1))
    ok <- is.finite(pts)
    if (!any(ok)) { res[[i]] <- fila(n = length(k), motivo = "ningún centro de ANEP compatible con el nombre"); next }
    k <- k[ok]; pts <- pts[ok]
    o <- order(-pts); j <- k[o[1]]
    # no compiten con el mejor: los del mismo predio ni las otras sedes del mismo centro
    otros <- o[-1][dist_anep_m(a$lon[k[o[-1]]], a$lat[k[o[-1]]], a$lon[j], a$lat[j]) > MISMO_PREDIO_M &
                   a$nom_centro[k[o[-1]]] != a$nom_centro[j]]
    segundo <- if (length(otros)) pts[otros[1]] else -Inf
    if (pts[o[1]] - segundo < 1) {
      res[[i]] <- fila(n = length(k), motivo = paste0("ambiguo entre ", paste(unique(a$nom_centro[k[c(o[1], head(otros, 2))]]), collapse = " / ")))
      next
    }
    res[[i]] <- fila(a, j, round(pts[o[1]], 2), length(k), "nombre, número y dirección")
  }
  u$DireccionLocal_m <- NULL
  cbind(u, do.call(rbind, res))
}
