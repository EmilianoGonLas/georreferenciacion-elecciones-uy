# =============================================================================
# preparar_centros_anep.R
# -----------------------------------------------------------------------------
# Arma data/centros_anep_2026.csv, la ubicación oficial de los centros
# educativos públicos de ANEP, a partir de las capas publicadas en el catálogo
# de datos abiertos (licencia CC0, publicadas el 20/11/2026):
#   https://catalogodatos.gub.uy/dataset/anep-centros-y-oferta-educativa-de-dgeip  (inicial y primaria)
#   https://catalogodatos.gub.uy/dataset/anep-centros-y-oferta-educativa-de-dges   (secundaria)
#   https://catalogodatos.gub.uy/dataset/anep-centros-y-oferta-educativa-de-dgetp  (técnico-profesional, UTU)
#   https://catalogodatos.gub.uy/dataset/anep-centros-y-oferta-educativa-de-cfe    (formación en educación)
# Se usan los GeoPackage centros_anep-<subsistema>_2026.gpkg (EPSG:32721). Las
# coordenadas salen de la geometría, pasada a WGS84 (EPSG:4326).
#
# Uso, desde la raíz del repo, con la carpeta donde están los .gpkg:
#   Rscript scripts/preparar_centros_anep.R <carpeta_gpkg>
# Paquetes: sf, dplyr, readr
# =============================================================================
suppressPackageStartupMessages({library(sf); library(dplyr); library(readr)})

args <- commandArgs(trailingOnly = TRUE)
if (length(args) < 1) stop("Uso: Rscript scripts/preparar_centros_anep.R <carpeta con centros_anep-*_2026.gpkg>")
carpeta <- args[1]
salida <- file.path(Sys.getenv("REPO_GEOREF", "."), "data", "centros_anep_2026.csv")

limpiar <- function(x) trimws(gsub("[[:space:]\u00a0]+", " ", x))   # hay relleno con espacios duros (U+00A0)
capas <- lapply(c("dgeip", "dges", "dgetp", "cfe"), function(s) {
  f <- file.path(carpeta, sprintf("centros_anep-%s_2026.gpkg", s))
  if (!file.exists(f)) stop("Falta ", f)
  g <- st_read(f, quiet = TRUE)
  xy <- st_coordinates(st_transform(g, 4326))
  d <- st_drop_geometry(g)
  for (cc in c("cod_centro", "nom_reparticion", "tipo_reparticion", "barrio_paraje"))
    if (!cc %in% names(d)) d[[cc]] <- NA_character_
  d |> transmute(subsistema = toupper(s), ruee = as.character(ruee),
                 cod_centro = limpiar(as.character(cod_centro)), nom_centro = limpiar(nom_centro),
                 nom_reparticion = limpiar(nom_reparticion), tipo_reparticion = limpiar(tipo_reparticion),
                 calle = limpiar(calle), no_puerta = limpiar(no_puerta),
                 depto = limpiar(depto), localidad = limpiar(localidad), barrio_paraje = limpiar(barrio_paraje),
                 lon = round(xy[, 1], 6), lat = round(xy[, 2], 6))
})
centros <- bind_rows(capas) |> arrange(subsistema, depto, ruee)
write_csv(centros, salida, na = "")
message("Escrito ", salida, ": ", nrow(centros), " centros")
print(count(centros, subsistema))
