# =============================================================================
# validar_ubicaciones.R
# -----------------------------------------------------------------------------
# Mide qué tan confiable es la ubicación de cada local de votación comparando
# el punto que quedó en los CSV del visor con fuentes independientes, y agrega
# a esos CSV las columnas Confianza y ConfianzaDetalle.
#
# Fuentes (cada una ubica el local por su cuenta):
#   ANEP     punto oficial del centro educativo (data/qa_centros_anep.csv)
#   PADRON   la dirección del plan circuital en el padrón de direcciones de las
#            intendencias, por número de puerta o esquina (se geocodifican
#            todas las direcciones, también las de locales que no se movieron)
#   IDE      el geocodificador de IDE Uruguay, solo con precisión ALTA y sin
#            punto compartido (data/coordenadas_ide.csv)
#   OVERTURE un lugar de Overture Maps (tema places: Meta, Microsoft,
#            Foursquare...) con el mismo nombre, sin ambigüedad
#            (data/lugares_overture_uy.csv.gz, scripts/bajar_lugares_overture.py)
# ANEP y OVERTURE no usan la dirección del plan; PADRON e IDE sí: son
# geocodificadores distintos, pero pueden compartir datos de las intendencias,
# así que su acuerdo dice que la dirección se leyó bien, no que la dirección
# del plan sea la del local.
#
# Confianza de cada local (por elección):
#   "Confirmada"  otra fuente, distinta de la que dio el punto, está a menos
#                 de 300 m (o es una corrección manual).
#   "Una fuente"  punto preciso, pero ninguna otra fuente lo ubica, o la más
#                 cercana está entre 300 m y 1 km.
#   "En duda"     punto preciso, pero ANEP, el padrón o IDE (las que haya,
#                 salvo la que dio el punto) están a más de 1 km y ninguna
#                 fuente lo confirma: hay que mirarlo. Overture solo confirma:
#                 un lugar con el mismo nombre lejos puede ser otra sede.
#   "Aproximada"  centro de localidad o de calle (BAJA o MEDIA), o sin punto.
#
# Escribe (con --write):
#   R/data/locales_todos.csv y R/data/circuitos_todos.csv: columnas
#     Confianza y ConfianzaDetalle (al final; el resto queda igual byte a byte)
#   data/validacion_ubicaciones.csv: una fila por local y elección, con la
#     distancia a cada fuente
#   data/validacion_resumen.csv: acuerdo entre cada par de fuentes y locales y
#     habilitados por nivel de confianza
#
# Va después de scripts/regeocodificar_padron.R --write. Desde la raíz:
#   Rscript scripts/validar_ubicaciones.R            # resumen, no escribe
#   Rscript scripts/validar_ubicaciones.R --write
# Paquetes: dplyr, readr, purrr, stringi, stringdist (y lo que pide regeocodificar_padron.R)
# =============================================================================

suppressPackageStartupMessages({ library(dplyr); library(readr); library(purrr) })
RAIZ <- Sys.getenv("REPO_GEOREF", ".")
source(file.path(RAIZ, "scripts", "regeocodificar_padron.R"), encoding = "UTF-8")

ARCH_V <- list(
  lugares    = file.path(RAIZ, "data", "lugares_overture_uy.csv.gz"),
  validacion = file.path(RAIZ, "data", "validacion_ubicaciones.csv"),
  resumen    = file.path(RAIZ, "data", "validacion_resumen.csv"))
CONFIRMA_M <- 300    # otra fuente a menos de esto confirma el punto
DUDA_M     <- 1000   # todas las otras fuentes a más de esto: en duda
RADIO_LUGAR_M <- 20000  # lugares de Overture a esta distancia de alguna fuente del local
CLAVE <- c("Departamento", "Localidad", "NombreLocal", "DireccionLocal")

# Palabras que no distinguen un local de otro al comparar con Overture
GENERICAS <- c(PALABRAS_VACIAS_ANEP, "CLUB", "SOCIAL", "DEPORTIVO", "DEPORTIVA", "CENTRO", "COMUNAL",
               "COMUNITARIO", "JUNTA", "MUNICIPIO", "MUNICIPAL", "POLICLINICA", "IGLESIA", "CAPILLA",
               "PARROQUIA", "COLEGIO", "SEDE", "CULTURAL", "COMISION", "FOMENTO", "VECINAL", "BARRIO",
               "COOPERATIVA", "ASOCIACION", "SOCIEDAD", "CASA", "PLAZA", "PARQUE", "URUGUAY", "NACIONAL",
               "INTENDENCIA", "OFICINA", "SALA", "AUDITORIO", "TEATRO", "BIBLIOTECA", "COMPLEJO",
               "VIVIENDAS", "MEVIR", "CAIF", "UNIVERSIDAD", "FACULTAD", "HOSPITAL", "SANATORIO",
               "SINDICATO", "ESTADIO", "CANCHA", "COMUNIDAD", "CRISTIANA", "EVANGELICA", "CATOLICA",
               "HOGAR", "JARDIN", "INFANTES", "ESCUELA", "LICEO", "UTU", "TECNICA", "INSTITUTO",
               "SUPERIOR", "PUBLICA", "PRIVADO", "PRIVADA", "SALON", "MULTIUSO", "EDIFICIO", "ANEXO")

familia_fuente <- function(tipo) {
  t <- sub("^OTRA_ELECCION_", "", coalesce(tipo, ""))
  case_when(startsWith(t, "ANEP") ~ "ANEP", startsWith(t, "PADRON") ~ "PADRON",
            t == "MANUAL" ~ "MANUAL", TRUE ~ "IDE")
}

# ---- Overture: emparejar por nombre, sin ambigüedad ----
leer_lugares <- function() {
  if (!file.exists(ARCH_V$lugares)) {
    message("No está ", ARCH_V$lugares, " (scripts/bajar_lugares_overture.py): se valida sin Overture.")
    return(NULL)
  }
  l <- read_csv(ARCH_V$lugares, show_col_types = FALSE, col_types = "ccdddc") |>
    filter(!is.na(nombre), confianza >= 0.5)
  tl <- tipo_local_anep(l$nombre)
  l$tipo <- tl$tipo_anep; l$num <- tl$num_anep
  l$pal <- lapply(palabras_anep(expandir_abrev(norm_anep(l$nombre))), function(v) setdiff(v, GENERICAS))
  l
}

# Para cada local (fila de u: CLAVE, puntos de las fuentes) busca en Overture
# un lugar con su nombre a menos de RADIO_LUGAR_M de alguna de sus fuentes.
# Escuelas: mismo tipo y número. Liceos/UTU con número: mismo número. El resto:
# palabras propias del nombre (no genéricas ni de la localidad), en los dos
# sentidos. Si hay dos lugares igual de buenos a más de 300 m entre sí (la
# Escuela 204 de Canelones y la de Montevideo), se usa el más cercano al punto
# del local solo si está a menos de 5 km y los otros a más de 10 km de él (son
# de otro pueblo); si no, ninguno.
emparejar_lugares <- function(u, l) {
  vacio <- tibble(lat_ov = NA_real_, lon_ov = NA_real_, nombre_ov = NA_character_)
  if (is.null(l)) return(vacio[rep(1, nrow(u)), ])
  idx <- split(seq_len(nrow(l)), paste(l$tipo, l$num))
  pal_idx <- list2env(split(rep(seq_len(nrow(l)), lengths(l$pal)), unlist(l$pal)), parent = emptyenv())
  tl <- tipo_local_anep(u$NombreLocal)
  map_dfr(seq_len(nrow(u)), function(i) {
    r <- u[i, ]
    lats <- c(r$Latitud, r$lat_anep, r$lat_padron, r$lat_ide); lons <- c(r$Longitud, r$lon_anep, r$lon_padron, r$lon_ide)
    ok <- !is.na(lats); if (!any(ok)) return(vacio)
    lats <- lats[ok]; lons <- lons[ok]
    t <- tl$tipo_anep[i]; n <- tl$num_anep[i]
    pal_loc <- palabras_anep(expandir_abrev(norm_anep(r$Localidad)))[[1]]
    radio <- RADIO_LUGAR_M
    if (!is.na(t) && !is.na(n)) {
      k <- idx[[paste(t, n)]]
      sc <- rep(1, length(k))
      if (t != "ESC") radio <- 5000   # "Liceo N° 2" hay en cada ciudad; las escuelas son únicas por departamento
    } else {
      p <- setdiff(palabras_anep(expandir_abrev(norm_anep(paste(r$NombreLocal))))[[1]], c(GENERICAS, pal_loc))
      p <- p[nchar(p) >= 4]
      if (!length(p)) return(vacio)
      k <- unique(unlist(mget(p, envir = pal_idx, ifnotfound = list(NULL))))
      if (!length(k)) return(vacio)
      if (!is.na(t)) k <- k[l$tipo[k] %in% t]   # un liceo con un liceo, no con un club del mismo nombre
      sc <- vapply(k, function(j) {
        a <- coincidencia(p, l$pal[[j]]); b <- coincidencia(setdiff(l$pal[[j]], pal_loc), p)
        if (is.na(a) || a < 0.6 || (!is.na(b) && b < 0.5)) 0 else a + coalesce(b, 0)
      }, numeric(1))
      k <- k[sc > 0]; sc <- sc[sc > 0]
    }
    if (!length(k)) return(vacio)
    cerca <- vapply(k, function(j) min(dist_m(l$lon[j], l$lat[j], lons, lats)) <= radio, logical(1))
    k <- k[cerca]; sc <- sc[cerca]
    if (!length(k)) return(vacio)
    mejor <- k[sc == max(sc)]
    j <- mejor[1]
    if (length(mejor) > 1 && max(dist_m(l$lon[mejor], l$lat[mejor], l$lon[j], l$lat[j])) > CONFIRMA_M) {
      dl <- dist_m(l$lon[mejor], l$lat[mejor], lons[1], lats[1])
      j <- mejor[which.min(dl)]
      otros <- setdiff(mejor, j)
      if (min(dl) > 5000 || any(dist_m(l$lon[otros], l$lat[otros], l$lon[j], l$lat[j]) <= 10000 &
                                 dist_m(l$lon[otros], l$lat[otros], l$lon[j], l$lat[j]) > CONFIRMA_M)) return(vacio)
    }
    tibble(lat_ov = l$lat[j], lon_ov = l$lon[j], nombre_ov = l$nombre[j])
  })
}

validar <- function() {
  ll <- leer_locales()
  loc <- ll$loc

  # IDE: solo ALTA y sin punto compartido (mismo criterio que regeocodificar_padron.R)
  comp <- loc |> filter(!is.na(Latitud_IDE)) |>
    mutate(p5 = paste(Eleccion, round(Latitud_IDE, 5), round(Longitud_IDE, 5))) |>
    group_by(p5) |> summarise(n_dir = n_distinct(paste(NombreLocal, DireccionLocal)), .groups = "drop")
  loc <- loc |> mutate(p5 = paste(Eleccion, round(Latitud_IDE, 5), round(Longitud_IDE, 5))) |>
    left_join(comp, by = "p5") |>
    mutate(ide_ok = !is.na(Latitud_IDE) & startsWith(coalesce(Precision_IDE, ""), "ALTA") & coalesce(n_dir, 0L) < 3,
           lat_ide = ifelse(ide_ok, Latitud_IDE, NA_real_), lon_ide = ifelse(ide_ok, Longitud_IDE, NA_real_))

  # PADRON: todas las direcciones, por número de puerta o esquina
  u <- loc |> group_by(across(all_of(CLAVE))) |>
    summarise(lat_ancla = first(Latitud_IDE), lon_ancla = first(Longitud_IDE), prec_ancla = first(Precision_IDE),
              .groups = "drop") |>
    mutate(texto = ifelse(!is.na(DireccionLocal) & trimws(DireccionLocal) != "", DireccionLocal,
                          map_chr(NombreLocal, direccion_en_nombre)))
  if (file.exists(ARCH$manual)) {
    man <- read_csv(ARCH$manual, show_col_types = FALSE, col_types = cols(.default = "c")) |>
      filter(!is.na(direccion_alternativa), trimws(direccion_alternativa) != "")
    i <- match(paste(man$Departamento, man$NombreLocal, coalesce(man$DireccionLocal, "")),
               paste(u$Departamento, u$NombreLocal, coalesce(u$DireccionLocal, "")))
    u$texto[i[!is.na(i)]] <- man$direccion_alternativa[!is.na(i)]
  }
  g <- geocodificar_padron(u |> transmute(Departamento, Localidad, texto,
                                          lat_ide = lat_ancla, lon_ide = lon_ancla, precision_ide = prec_ancla))
  u <- bind_cols(u, g |> select(lat_nueva, lon_nueva, metodo_geo)) |>
    mutate(padron_ok = grepl("^(número de puerta|esquina)", metodo_geo),
           lat_padron = ifelse(padron_ok, lat_nueva, NA_real_), lon_padron = ifelse(padron_ok, lon_nueva, NA_real_))

  # ANEP
  qa <- read_csv(ARCH$qa_anep, show_col_types = FALSE, col_types = cols(.default = "c")) |>
    filter(usar_anep == "TRUE") |>
    transmute(across(all_of(CLAVE)), lat_anep = as.numeric(lat_anep), lon_anep = as.numeric(lon_anep))
  u <- u |> left_join(qa, by = CLAVE)

  # Overture, con el punto final de la elección más reciente como referencia extra
  ult <- loc |> arrange(desc(Eleccion)) |> distinct(across(all_of(CLAVE)), .keep_all = TRUE) |>
    select(all_of(CLAVE), Latitud, Longitud, lat_ide, lon_ide)
  u2 <- u |> left_join(ult, by = CLAVE)
  message("Emparejando con lugares de Overture...")
  u <- bind_cols(u2, emparejar_lugares(u2, leer_lugares()))

  # Distancias desde el punto final de cada elección
  v <- loc |> left_join(u |> select(all_of(CLAVE), lat_padron, lon_padron, metodo_geo, lat_anep, lon_anep,
                                    lat_ov, lon_ov, nombre_ov), by = CLAVE) |>
    mutate(fuente = familia_fuente(TipoCoincidencia),
           preciso = !is.na(Latitud) & startsWith(coalesce(Precision, ""), "ALTA"),
           d_anep = ifelse(fuente != "ANEP", dist_m(lon_anep, lat_anep, Longitud, Latitud), NA_real_),
           d_padron = ifelse(fuente != "PADRON", dist_m(lon_padron, lat_padron, Longitud, Latitud), NA_real_),
           d_ide = ifelse(fuente != "IDE", dist_m(lon_ide, lat_ide, Longitud, Latitud), NA_real_),
           d_overture = dist_m(lon_ov, lat_ov, Longitud, Latitud))
  dmin <- do.call(pmin, c(v[c("d_anep", "d_padron", "d_ide")], na.rm = TRUE))
  n_conf <- rowSums(sapply(v[c("d_anep", "d_padron", "d_ide", "d_overture")], function(x) !is.na(x) & x <= CONFIRMA_M))
  v <- v |> mutate(
    d_min = dmin, n_confirman = n_conf,
    Confianza = case_when(!preciso ~ "Aproximada",
                          fuente == "MANUAL" | n_confirman >= 1 ~ "Confirmada",
                          is.na(d_min) | d_min <= DUDA_M ~ "Una fuente",
                          TRUE ~ "En duda"),
    ConfianzaDetalle = detalle(fuente, Precision, d_anep, d_padron, d_ide, d_overture, preciso))
  list(v = v, u = u, ide_txt = ll$ide_txt)
}

# Texto para la ventana del punto en el visor
detalle <- function(fuente, precision, d_anep, d_padron, d_ide, d_overture, preciso) {
  nom <- c(ANEP = "ANEP", PADRON = "padrón de direcciones", IDE = "IDE", MANUAL = "corrección manual")
  origen <- ifelse(!preciso, paste0("Punto aproximado (", precision, ")"),
                   paste0("Punto de ", nom[fuente]))
  fmt <- function(d, n) ifelse(is.na(d), NA_character_,
                               paste0(n, " a ", ifelse(d < 1000, paste0(round(d), " m"),
                                                       paste0(sub(".", ",", sprintf("%.1f", d / 1000), fixed = TRUE), " km"))))
  otras <- cbind(fmt(d_anep, "ANEP"), fmt(d_padron, "padrón"), fmt(d_ide, "IDE"), fmt(d_overture, "Overture"))
  txt <- apply(otras, 1, function(x) paste(x[!is.na(x)], collapse = ", "))
  ifelse(nzchar(txt), paste0(origen, "; otras fuentes: ", txt), paste0(origen, "; ninguna otra fuente lo ubica"))
}

resumen <- function(v, u) {
  # Acuerdo entre pares de fuentes independientes, por local (sin repetir elecciones)
  pts <- u   # una fila por local; IDE de la elección más reciente
  par <- function(a, b) {
    la <- pts[[paste0("lat_", a)]]; oa <- pts[[paste0("lon_", a)]]
    lb <- pts[[paste0("lat_", b)]]; ob <- pts[[paste0("lon_", b)]]
    d <- dist_m(oa, la, ob, lb); d <- d[!is.na(d)]
    tibble(tabla = "acuerdo entre fuentes", grupo = paste(a, "vs", b), n = length(d),
           mediana_m = round(median(d)), p90_m = round(quantile(d, .9, names = FALSE)),
           pct_menos_300m = round(100 * mean(d <= CONFIRMA_M), 1), pct_mas_1km = round(100 * mean(d > DUDA_M), 1))
  }
  pares <- list(c("anep", "padron"), c("anep", "ide"), c("anep", "ov"), c("padron", "ide"), c("padron", "ov"), c("ide", "ov"))
  acuerdo <- map_dfr(pares, ~ par(.x[1], .x[2])) |> mutate(grupo = sub("ov", "overture", grupo))
  niveles <- v |> mutate(zona = ifelse(Departamento == "MO", "Montevideo", "Interior")) |>
    group_by(Eleccion, zona, Confianza) |>
    summarise(locales = n(), habilitados = sum(TotalHabilitados), .groups = "drop_last") |>
    mutate(pct_locales = round(100 * locales / sum(locales), 1),
           pct_habilitados = round(100 * habilitados / sum(habilitados), 1)) |> ungroup() |>
    transmute(tabla = "confianza", grupo = paste(Eleccion, zona, Confianza), n = locales, habilitados,
              pct_locales, pct_habilitados)
  bind_rows(acuerdo, niveles)
}

escribir_validacion <- function(v, res) {
  out <- v |> transmute(Eleccion, LocalKeyAnio, Departamento, Localidad, NombreLocal, DireccionLocal, TotalHabilitados,
                        Precision, fuente, Latitud, Longitud,
                        across(c(d_anep, d_padron, d_ide, d_overture, d_min), round),
                        overture_nombre = nombre_ov, n_confirman, Confianza) |>
    arrange(Eleccion, Departamento, Localidad, NombreLocal)
  write_csv(out, ARCH_V$validacion, na = "")
  write_csv(res, ARCH_V$resumen, na = "")
  conf <- v |> transmute(Eleccion = as.character(Eleccion), LocalKeyAnio, Confianza, ConfianzaDetalle)
  for (f in c(ARCH$locales, ARCH$circuitos)) {
    x <- leer_texto(f)
    k <- match(paste(x$txt$Eleccion, x$txt$LocalKeyAnio), paste(conf$Eleccion, conf$LocalKeyAnio))
    con <- !is.na(x$txt$LocalKeyAnio)
    stopifnot(!anyNA(k[con]))
    x$txt$Confianza <- ifelse(con, conf$Confianza[k], NA_character_)
    x$txt$ConfianzaDetalle <- ifelse(con, conf$ConfianzaDetalle[k], NA_character_)
    x$entre_comillas[c("Confianza", "ConfianzaDetalle")] <- TRUE
    escribir_texto(x, f)
    saveRDS(read_csv(f, show_col_types = FALSE, guess_max = 1e5), sub("\\.csv$", ".rds", f), compress = "xz")
  }
}

if (sys.nframe() == 0) {
  args <- commandArgs(trailingOnly = TRUE)
  r <- validar()
  res <- resumen(r$v, r$u)
  print(as.data.frame(res), right = FALSE)
  if ("--write" %in% args) {
    escribir_validacion(r$v, res)
    message("Escrito: ", ARCH$locales, ", ", ARCH$circuitos, " (columnas Confianza y ConfianzaDetalle), ",
            ARCH_V$validacion, ", ", ARCH_V$resumen)
  } else message("(no se escribió nada; correr con --write para aplicar)")
}
