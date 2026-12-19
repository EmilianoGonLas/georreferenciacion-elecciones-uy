# =============================================================================
#  Elecciones Nacionales de Uruguay 2014 / 2019 / 2024 | Visor georreferenciado
#  global.R : carga de datos y objetos compartidos entre ui y server
# =============================================================================

library(shiny)
library(leaflet)
library(dplyr)
library(DT)
library(scales)

# --- Datos -------------------------------------------------------------------
# Los CSV (salida analítica) se generan con los scripts de python de scripts/ y
# se versionan. Para el runtime se prefiere el .rds comprimido: en el free tier
# de shinyapps readRDS levanta en una fracción del tiempo y de la memoria que
# read_csv de 14 MB. El .rds NO se versiona (es un derivado); si no está —p. ej.
# en un clon recién bajado— se cae al CSV, así la app corre igual.
leer_datos <- function(nombre) {
  rds <- sprintf("data/%s.rds", nombre)
  csv <- sprintf("data/%s.csv", nombre)
  # El .rds se descarta si el CSV es más nuevo: antes quedaba un caché viejo
  # sirviendo datos desactualizados sin avisar. En shinyapps solo viaja el .rds.
  if (file.exists(rds) && (!file.exists(csv) || file.mtime(rds) >= file.mtime(csv)))
    return(readRDS(rds))
  d <- readr::read_csv(csv, show_col_types = FALSE)
  try(saveRDS(d, rds, compress = "xz"), silent = TRUE)   # cachea para los próximos arranques
  d
}
locales   <- leer_datos("locales_todos")
circuitos <- leer_datos("circuitos_todos")

ELECCIONES <- sort(unique(locales$Eleccion))

# El SI de los plebiscitos por circuito solo esta publicado para 2024; en los
# otros anios el dataset trae 0 (no "sin dato"), lo que pintaba el mapa entero
# como 0% en vez de avisar que no hay informacion.
ELECCION_CON_PLEBISCITO <- 2024
anular_plebiscito <- function(d) {
  cols <- intersect(c("SiArt11", "SiArt67", "PctSiArt11", "PctSiArt67"), names(d))
  d[d$Eleccion != ELECCION_CON_PLEBISCITO, cols] <- NA
  d
}
locales   <- anular_plebiscito(locales)
circuitos <- anular_plebiscito(circuitos)

# --- Edad de los habilitados -------------------------------------------------
# Estimación por circuito del proyecto "Edad por circuito" (estimador E2; ver
# scripts/edad_circuitos_visor.R). Solo hay 2019 y 2024. Al local se le asigna
# el promedio de sus circuitos ponderado por habilitados.
EDAD_COLS <- c("EdadMedia", "Pct18_29", "Pct65mas")
edad_circ <- leer_datos("edad_circuitos")
circuitos <- dplyr::left_join(circuitos, edad_circ,
                              by = c("Eleccion", "Departamento", "CRV"))
edad_local <- circuitos |>
  dplyr::filter(!is.na(EdadMedia), !is.na(LocalKeyAnio), !is.na(TotalHabilitados),
                TotalHabilitados > 0) |>
  dplyr::group_by(Eleccion, LocalKeyAnio) |>
  dplyr::summarise(dplyr::across(dplyr::all_of(EDAD_COLS),
                                 ~ stats::weighted.mean(.x, TotalHabilitados, na.rm = TRUE)),
                   .groups = "drop")
locales <- dplyr::left_join(locales, edad_local, by = c("Eleccion", "LocalKeyAnio"))
rm(edad_circ, edad_local)
ELECCIONES_CON_EDAD <- sort(unique(circuitos$Eleccion[!is.na(circuitos$EdadMedia)]))

# --- Lemas -------------------------------------------------------------------
# La lista se deduce de las columnas Votos_*, y ademas se calcula que lemas se
# presentaron en cada eleccion: en 2014 no existian Cabildo Abierto ni Identidad
# Soberana, asi que el selector tiene que cambiar segun el anio.
vote_cols <- grep("^Votos_", names(locales), value = TRUE)

lemas_por_eleccion <- lapply(ELECCIONES, function(a) {
  s <- colSums(locales[locales$Eleccion == a, vote_cols], na.rm = TRUE)
  names(sort(s[s > 0], decreasing = TRUE))
})
names(lemas_por_eleccion) <- as.character(ELECCIONES)

etiqueta_lema <- function(x) gsub("_", " ", sub("^Votos_", "", x))

COLORES_LEMA <- c(
  "Frente Amplio"               = "#1f4fa3",
  "Partido Nacional"            = "#7fb3e8",
  "Partido Colorado"            = "#d94f3d",
  "Cabildo Abierto"             = "#f2b134",
  "Identidad Soberana"          = "#5bb98c",
  "Partido Independiente"       = "#8e6bbf",
  "Partido de la Gente"         = "#e08214",
  "Asamblea Popular"            = "#b03a5b",
  "Ecologista Radical"          = "#6b8f3a",
  "Verde Animalista"            = "#35978f",
  "Partido Digital"             = "#00a3a3",
  "Const Ambientalista"         = "#2f9e8f",
  "Cambios Necesarios"          = "#9b7653",
  "Avanzar Republicano"         = "#7a7a7a",
  "Partido de los Trabajadores" = "#8c1c13"
)
color_lema <- function(x) unname(ifelse(is.na(x) | !(x %in% names(COLORES_LEMA)),
                                        "#9e9e9e", COLORES_LEMA[x]))

DEPARTAMENTOS <- sort(unique(locales$DepartamentoNombre[!is.na(locales$DepartamentoNombre)]))

INDICADORES <- c(
  "Participacion (votos propios / habilitados)" = "PctParticipacionPropios",
  "Participacion (emitidos / habilitados)"      = "PctParticipacion",
  "Voto en blanco (%)"                          = "PctEnBlanco",
  "Voto anulado (%)"                            = "PctAnulados",
  "Voto observado (%)"                          = "PctObservados",
  "Margen del ganador (puntos)"                 = "MargenGanadorPct"
)

# Los plebiscitos por circuito solo estan publicados para 2024
PLEBISCITOS <- c(
  "SI al Art. 11 - allanamientos nocturnos" = "PctSiArt11",
  "SI al Art. 67 - seguridad social"        = "PctSiArt67"
)

EDAD_VARS <- c(
  "% de 18 a 29 años"  = "Pct18_29",
  "Edad media"         = "EdadMedia",
  "% de 65 años y más" = "Pct65mas"
)

# --- Utilidades --------------------------------------------------------------

fmt_n <- function(x) {
  ifelse(is.na(x), "s/d",
         format(round(as.numeric(x)), big.mark = ".", decimal.mark = ",",
                scientific = FALSE, trim = TRUE))
}
fmt_pct <- function(x) {
  ifelse(is.na(x), "s/d",
         paste0(format(round(as.numeric(x), 1), nsmall = 1, decimal.mark = ",",
                       trim = TRUE), "%"))
}
fmt_anios <- function(x) {
  ifelse(is.na(x), "s/d",
         paste0(format(round(as.numeric(x), 1), nsmall = 1, decimal.mark = ",",
                       trim = TRUE), " años"))
}
# La edad media va en años; el resto de las variables del mapa son porcentajes
fmt_valor   <- function(x, var) if (identical(var, "EdadMedia")) fmt_anios(x) else fmt_pct(x)
sufijo_var  <- function(var) if (identical(var, "EdadMedia")) " años" else "%"

fmt_delta <- function(x) {
  ifelse(is.na(x), "s/d",
         paste0(ifelse(x > 0, "+", ""),
                format(round(as.numeric(x), 1), nsmall = 1, decimal.mark = ",",
                       trim = TRUE), " pp"))
}

radio_por_votos <- function(v) {
  v <- ifelse(is.na(v) | v < 0, 0, v)
  mx <- suppressWarnings(max(v, na.rm = TRUE))
  if (!is.finite(mx) || mx <= 0) return(rep(5, length(v)))
  scales::rescale(sqrt(v), to = c(3, 13), from = c(0, sqrt(mx)))
}

#' Modo circuito: los circuitos de un mismo local comparten la coordenada y
#' quedan encimados. Desde ZOOM_DESPLIEGUE se reparten en un anillo alrededor
#' del local, en orden de número de circuito (sentido horario desde el norte).
#' El radio del anillo se fija en píxeles y se pasa a metros según el zoom, así
#' el anillo se ve del mismo tamaño en pantalla a cualquier acercamiento.
ZOOM_DESPLIEGUE <- 13
desplegar_circuitos <- function(d, zoom, radios) {
  if (is.null(zoom) || zoom < ZOOM_DESPLIEGUE || !nrow(d)) return(d)
  clave <- ifelse(is.na(d$LocalKeyAnio), paste(d$Latitud, d$Longitud), d$LocalKeyAnio)
  idx <- seq_len(nrow(d))
  o <- order(clave, as.numeric(d$CRV))
  pos <- integer(nrow(d))
  pos[o] <- ave(o, clave[o], FUN = seq_along)
  n  <- ave(idx, clave, FUN = length)
  rm <- ave(radios, clave, FUN = max)
  r_px <- ifelse(n > 1, pmax(2 * rm + 4, n * (2 * rm + 3) / (2 * pi)), 0)
  cos_lat <- cos(d$Latitud * pi / 180)
  r_m <- r_px * 156543.03 * cos_lat / 2^zoom
  th <- 2 * pi * (pos - 1) / n
  d$Latitud  <- d$Latitud  + r_m * cos(th) / 111320
  d$Longitud <- d$Longitud + r_m * sin(th) / (111320 * cos_lat)
  d
}

#' Tabla chica con todos los circuitos del local, para el popup (de un local o
#' de cualquiera de sus circuitos). `circ` son los circuitos de la elección sin
#' filtrar; `var` la variable del mapa (NULL en "lema ganador"); `crv_sel`
#' marca en negrita el circuito clickeado. Devuelve "" si el local tiene uno solo.
tabla_circuitos_local <- function(circ, claves, var, titulo_var, crv_sel = NULL) {
  out <- rep("", length(claves))
  ok <- !is.na(claves)
  if (!any(ok)) return(out)
  circ <- circ[!is.na(circ$LocalKeyAnio) & circ$LocalKeyAnio %in% claves[ok], ]
  if (!nrow(circ)) return(out)
  circ <- circ[order(circ$LocalKeyAnio, as.numeric(circ$CRV)), ]
  if (is.null(var)) {
    celda <- paste0("<span style='display:inline-block;width:9px;height:9px;border-radius:2px;background:",
                    color_lema(circ$LemaGanador), "'></span> ",
                    ifelse(is.na(circ$LemaGanador), "s/d", esc(circ$LemaGanador)))
  } else {
    v <- circ[[var]]
    mx <- suppressWarnings(max(abs(v), na.rm = TRUE))
    w <- if (is.finite(mx) && mx > 0) round(50 * pmax(v, 0) / mx) else rep(0, length(v))
    w[is.na(w)] <- 0
    celda <- paste0("<span style='display:inline-block;width:", w,
                    "px;height:8px;background:#5b6b7f;border-radius:1px;margin-right:4px'></span>",
                    fmt_valor(v, var))
  }
  grupos <- split(seq_len(nrow(circ)), circ$LocalKeyAnio)
  for (i in which(ok)) {
    g <- grupos[[as.character(claves[i])]]
    if (length(g) < 2) next
    negrita <- if (!is.null(crv_sel)) as.character(circ$CRV[g]) == as.character(crv_sel[i]) else rep(FALSE, length(g))
    est <- ifelse(negrita, "font-weight:700;background:#eef3fa", "")
    out[i] <- paste0(
      "<hr style='margin:6px 0;border:0;border-top:1px solid #ddd'/>",
      "<span style='font-size:11px;color:#444'><b>Circuitos de este local</b> &middot; ",
      esc(titulo_var), "</span>",
      "<table style='border-collapse:collapse;font-size:11px;margin-top:3px'>",
      "<tr style='color:#888'><td style='padding:0 8px 0 0'>Circ.</td>",
      "<td style='padding:0 8px 0 0;text-align:right'>Habil.</td><td></td></tr>",
      paste0("<tr style='", est, "'><td style='padding:1px 8px 1px 2px'>", circ$CRV[g], "</td>",
             "<td style='padding:1px 8px 1px 0;text-align:right'>", fmt_n(circ$TotalHabilitados[g]), "</td>",
             "<td style='padding:1px 2px 1px 0;white-space:nowrap'>", celda[g], "</td></tr>",
             collapse = ""),
      "</table>")
  }
  out
}

#' Limites robustos: los circuitos chicos producen porcentajes extremos que
#' aplastan la escala de color. Se recortan los percentiles 2 y 98.
limites_robustos <- function(v, p = 0.02) {
  v <- v[is.finite(v)]
  if (!length(v)) return(NULL)
  lim <- unname(stats::quantile(v, c(p, 1 - p), na.rm = TRUE))
  if (diff(lim) <= 0) lim <- range(v)
  if (diff(lim) <= 0) lim <- lim + c(-1, 1)
  round(lim, 1)
}

limites_simetricos <- function(v, centro, p = 0.02) {
  lim <- limites_robustos(v, p)
  if (is.null(lim)) return(NULL)
  d <- max(abs(lim - centro))
  round(c(centro - d, centro + d), 1)
}

rampa_lema <- function(lema_nombre) {
  fin <- unname(ifelse(lema_nombre %in% names(COLORES_LEMA),
                       COLORES_LEMA[lema_nombre], "#1f4fa3"))
  c("#f7f7f7", fin)
}

# Edad: verde para jóvenes, marrón para mayores (edad media y 65+)
RAMPA_EDAD <- list(Pct18_29  = c("#f7fcf5", "#238b45"),
                   EdadMedia = c("#fff5eb", "#8c2d04"),
                   Pct65mas  = c("#fff5eb", "#8c2d04"))

RAMPA_DIVERGENTE <- c("#b35806", "#e08214", "#fdb863", "#f7f7f7",
                      "#80cdc1", "#35978f", "#01665e")

#' Escala divergente centrada en `centro` pero con los extremos reales de los
#' datos. La simétrica (limites_simetricos) sirve cuando la distribución es
#' pareja; con la edad, muy asimétrica, mostraba porcentajes negativos.
#' Devuelve la función de color y los cortes para la leyenda.
escala_centrada <- function(v, centro) {
  lim <- limites_robustos(v)
  lim <- c(min(lim[1], centro - 0.1), max(lim[2], centro + 0.1))
  f_lo <- colorNumeric(RAMPA_DIVERGENTE[1:4], domain = c(lim[1], centro))
  f_hi <- colorNumeric(RAMPA_DIVERGENTE[4:7], domain = c(centro, lim[2]))
  pal <- function(x) {
    x <- pmin(pmax(x, lim[1]), lim[2])
    out <- rep("#cccccc", length(x))
    ok <- !is.na(x)
    out[ok & x <  centro] <- f_lo(x[ok & x <  centro])
    out[ok & x >= centro] <- f_hi(x[ok & x >= centro])
    out
  }
  cortes <- c(lim[1], (lim[1] + centro) / 2, centro, (centro + lim[2]) / 2, lim[2])
  list(pal = pal, cortes = cortes)
}

# Valor nacional de cada variable, por eleccion: centro de la escala relativa
promedio_nacional <- local({
  out <- list()
  for (a in ELECCIONES) {
    d <- locales[locales$Eleccion == a, ]
    n <- list()
    tot_val  <- sum(d$TotalVotosLemas, na.rm = TRUE)
    tot_emi  <- sum(d$TotalVotosEmitidos, na.rm = TRUE)
    tot_hab  <- sum(d$TotalHabilitados, na.rm = TRUE)
    tot_nobs <- sum(d$TotalVotosNoObservados, na.rm = TRUE)
    for (vc in vote_cols) {
      n[[paste0("Pct_", sub("^Votos_", "", vc))]] <-
        100 * sum(d[[vc]], na.rm = TRUE) / tot_val
    }
    n[["PctSiArt11"]] <- 100 * sum(d$SiArt11, na.rm = TRUE) / tot_nobs
    n[["PctSiArt67"]] <- 100 * sum(d$SiArt67, na.rm = TRUE) / tot_nobs
    n[["PctParticipacion"]] <- 100 * tot_emi / tot_hab
    n[["PctParticipacionPropios"]] <-
      100 * sum(d$TotalVotosNoObservados, na.rm = TRUE) / tot_hab
    n[["PctEnBlanco"]] <- 100 * sum(d$TotalEnBlanco, na.rm = TRUE) / tot_emi
    n[["PctAnulados"]] <- 100 * sum(d$TotalAnulados, na.rm = TRUE) / tot_emi
    n[["PctObservados"]] <- 100 * sum(d$TotalVotosObservados, na.rm = TRUE) / tot_emi
    n[["MargenGanadorPct"]] <- stats::median(d$MargenGanadorPct, na.rm = TRUE)
    # edad: promedio del pais ponderado por habilitados (desde los circuitos)
    dc <- circuitos[circuitos$Eleccion == a & !is.na(circuitos$EdadMedia), ]
    for (ec in EDAD_COLS) {
      n[[ec]] <- if (nrow(dc)) stats::weighted.mean(dc[[ec]], dc$TotalHabilitados,
                                                    na.rm = TRUE) else NA
    }
    out[[as.character(a)]] <- lapply(n, function(x) round(x, 1))
  }
  out
})

DT_ES <- list(
  processing = "Procesando...", lengthMenu = "Mostrar _MENU_ registros",
  zeroRecords = "No se encontraron resultados",
  emptyTable = "Ningun dato disponible en esta tabla",
  info = "Mostrando _START_ a _END_ de _TOTAL_ registros",
  infoEmpty = "Mostrando 0 a 0 de 0 registros",
  infoFiltered = "(filtrado de un total de _MAX_ registros)",
  search = "Buscar:", loadingRecords = "Cargando...",
  paginate = list(first = "Primero", last = "Ultimo",
                  `next` = "Siguiente", previous = "Anterior")
)

#' Confianza de la ubicación de cada local (columna que agrega
#' scripts/validar_ubicaciones.R). Si los datos no la traen, se deduce de la
#' precisión: ALTA o MEDIA cuenta como "Una fuente".
confianza_de <- function(d) {
  if ("Confianza" %in% names(d)) return(d$Confianza)
  ifelse(grepl("^ALTA|^MEDIA", d$Precision), "Una fuente", "Aproximada")
}
NIVELES_CONFIANZA <- c("Confirmada", "Una fuente", "En duda", "Aproximada")

#' Línea de la ventana del punto con la confianza de la ubicación
linea_ubicacion <- function(d) {
  det <- if ("ConfianzaDetalle" %in% names(d)) d$ConfianzaDetalle else paste0("Precisión: ", d$Precision)
  paste0("<span style='font-size:10px;color:#888'>Ubicación: <b>", esc(confianza_de(d)), "</b>. ",
         esc(ifelse(is.na(det), "", det)), "</span>")
}

#' Popup con el detalle de un local
esc <- htmltools::htmlEscape

popup_html <- function(d, lemas, extra = "") {
  es_circuito <- !"CantidadCircuitos" %in% names(d)
  pct_cols <- paste0("Pct_", sub("^Votos_", "", lemas))
  etiquetas <- etiqueta_lema(lemas)

  filas <- vapply(seq_len(nrow(d)), function(i) {
    v <- unlist(d[i, lemas])
    p <- unlist(d[i, pct_cols])
    keep <- which(v > 0)
    if (!length(keep)) return("<i>sin votos registrados</i>")
    ord <- keep[order(-v[keep])]
    paste0(
      "<table style='border-collapse:collapse;font-size:11px;margin-top:4px'>",
      paste0(
        "<tr><td style='padding:1px 6px 1px 0'>",
        "<span style='display:inline-block;width:9px;height:9px;background:",
        color_lema(etiquetas[ord]), ";border-radius:2px'></span></td>",
        "<td style='padding:1px 8px 1px 0'>", etiquetas[ord], "</td>",
        "<td style='padding:1px 8px 1px 0;text-align:right'>", fmt_n(v[ord]), "</td>",
        "<td style='padding:1px 0;text-align:right;color:#666'>", fmt_pct(p[ord]), "</td>",
        "</tr>", collapse = ""),
      "</table>")
  }, character(1))

  pleb <- if (all(d$Eleccion == ELECCION_CON_PLEBISCITO)) {
    paste0("<hr style='margin:6px 0;border:0;border-top:1px solid #ddd'/>",
           "<span style='font-size:11px'>SI Art. 11: <b>", fmt_pct(d$PctSiArt11),
           "</b> &middot; SI Art. 67: <b>", fmt_pct(d$PctSiArt67), "</b></span><br/>")
  } else ""

  edad <- ifelse(is.na(d$EdadMedia), "",
    paste0("<hr style='margin:6px 0;border:0;border-top:1px solid #ddd'/>",
           "<span style='font-size:11px'>Edad media estimada: <b>", fmt_anios(d$EdadMedia),
           "</b> &middot; 18-29: <b>", fmt_pct(d$Pct18_29),
           "</b> &middot; 65+: <b>", fmt_pct(d$Pct65mas), "</b></span><br/>"))

  paste0(
    "<div style='font-family:system-ui,sans-serif;font-size:12px;min-width:250px'>",
    if (es_circuito) paste0("<b>Circuito ", d$CRV, "</b> &middot; ") else "",
    "<b>", esc(d$NombreLocal), "</b> <span style='color:#888'>(", d$Eleccion, ")</span><br/>",
    "<span style='color:#666'>", esc(d$Localidad), ", ", esc(d$DepartamentoNombre), "</span>",
    if (es_circuito) "" else paste0("<br/><span style='color:#666'>Circuitos: ", d$CantidadCircuitos, "</span>"),
    "<hr style='margin:6px 0;border:0;border-top:1px solid #ddd'/>",
    "Habilitados: <b>", fmt_n(d$TotalHabilitados), "</b> &middot; ",
    "Emitidos: <b>", fmt_n(d$TotalVotosEmitidos), "</b><br/>",
    "Participacion (propios): <b>", fmt_pct(d$PctParticipacionPropios), "</b><br/>",
    "En blanco: ", fmt_pct(d$PctEnBlanco), " &middot; Anulados: ", fmt_pct(d$PctAnulados),
    edad, extra,
    "<hr style='margin:6px 0;border:0;border-top:1px solid #ddd'/>",
    filas, pleb,
    linea_ubicacion(d), "</div>")
}

#' Popup del modo comparacion entre dos elecciones
popup_swing <- function(d, lema_lbl) {
  paste0(
    "<div style='font-family:system-ui,sans-serif;font-size:12px;min-width:230px'>",
    "<b>", esc(d$NombreLocal), "</b><br/>",
    "<span style='color:#666'>", esc(d$Localidad), ", ", esc(d$DepartamentoNombre), "</span>",
    "<hr style='margin:6px 0;border:0;border-top:1px solid #ddd'/>",
    lema_lbl, "<br/>",
    d$anio_a, ": <b>", fmt_pct(d$pct_a), "</b> &rarr; ",
    d$anio_b, ": <b>", fmt_pct(d$pct_b), "</b><br/>",
    "Cambio: <b>", fmt_delta(d$swing), "</b><br/>",
    "<span style='font-size:11px;color:#666'>Habilitados ", d$anio_b, ": ",
    fmt_n(d$hab_b), "</span></div>")
}

#' Popup del modo balotaje (2a vuelta): Frente Amplio vs Partido Nacional
popup_balotaje <- function(d) {
  fila <- function(lema, votos, pct) paste0(
    "<tr><td style='padding:1px 8px 1px 0'><span style='display:inline-block;",
    "width:9px;height:9px;background:", color_lema(lema), ";border-radius:2px'></span></td>",
    "<td style='padding:1px 8px 1px 0'>", lema, "</td>",
    "<td style='padding:1px 8px 1px 0;text-align:right'>", fmt_n(votos), "</td>",
    "<td style='padding:1px 0;text-align:right;color:#666'>", fmt_pct(pct), "</td></tr>")
  paste0(
    "<div style='font-family:system-ui,sans-serif;font-size:12px;min-width:240px'>",
    "<b>", esc(d$NombreLocal), "</b> <span style='color:#888'>(balotaje ", d$Eleccion, ")</span><br/>",
    "<span style='color:#666'>", esc(d$Localidad), ", ", esc(d$DepartamentoNombre), "</span>",
    "<hr style='margin:6px 0;border:0;border-top:1px solid #ddd'/>",
    "<table style='border-collapse:collapse;font-size:12px'>",
    fila("Frente Amplio",    d$BalVotos_FA, d$PctBal_FA),
    fila("Partido Nacional", d$BalVotos_PN, d$PctBal_PN),
    "</table>",
    "<hr style='margin:6px 0;border:0;border-top:1px solid #ddd'/>",
    "Ganador: <b style='color:", color_lema(d$BalGanador), "'>",
    ifelse(is.na(d$BalGanador), "s/d", d$BalGanador), "</b>",
    " &middot; margen <b>", fmt_pct(d$BalMargen), "</b><br/>",
    linea_ubicacion(d), "</div>")
}
