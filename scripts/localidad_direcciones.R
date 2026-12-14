# =============================================================================
# localidad_direcciones.R
# Agrega a cada punto de dirección la localidad censal 2023 (INE) que lo
# contiene y escribe data/direcciones_padron_uy.csv.gz, que usa
# regeocodificar_padron.R. Los puntos fuera de toda localidad (zona rural) o en
# una localidad de otro departamento quedan sin localidad.
#
# Entrada: raw/direcciones_overture_uy.csv (scripts/bajar_direcciones_overture.py)
#          cartografía censal 2023 del INE: loc_23_pg.gpkg (polígonos, CODLOC)
#          y la tabla de nombres de localidades (DPTOLOC_COD, LOC_NOMBRE).
# Uso:  Rscript scripts/localidad_direcciones.R <ruta a loc_23_pg.gpkg> <ruta a localidades.csv>
# Tarda unos 10 minutos (1 millón de puntos).
# =============================================================================
suppressMessages({library(sf); library(dplyr); library(readr)})
args <- commandArgs(trailingOnly = TRUE)
stopifnot(length(args) == 2)
sf_use_s2(FALSE)

DEP_INE <- c("01"="MO","02"="AR","03"="CA","04"="CL","05"="CO","06"="DU","07"="FS","08"="FD","09"="LA",
             "10"="MA","11"="PA","12"="RN","13"="RV","14"="RO","15"="SA","16"="SJ","17"="SO","18"="TA","19"="TT")
d <- read_csv("raw/direcciones_overture_uy.csv", show_col_types = FALSE, col_types = "ccidd")
pol <- st_read(args[1], quiet = TRUE) |> select(CODLOC) |> st_make_valid() |> st_transform(4326)
nombres <- read_csv(args[2], col_types = "cc")
j <- st_as_sf(d, coords = c("lon", "lat"), crs = 4326, remove = FALSE) |>
  st_join(pol, join = st_within, left = TRUE) |> st_drop_geometry() |>
  distinct(dep, street, numero, lon, lat, .keep_all = TRUE)
j <- j |> mutate(dep_pol = unname(DEP_INE[substr(CODLOC, 1, 2)]),
                codloc = ifelse(!is.na(dep_pol) & dep_pol == dep, CODLOC, NA_character_)) |>
  left_join(nombres, by = c("codloc" = "DPTOLOC_COD")) |>
  transmute(dep, codloc, localidad = LOC_NOMBRE, street, numero, lon = round(lon, 6), lat = round(lat, 6))
write_csv(j, gzfile("data/direcciones_padron_uy.csv.gz"), na = "")
cat(nrow(j), "puntos;", round(100 * mean(is.na(j$codloc)), 1), "% fuera de localidades\n")
