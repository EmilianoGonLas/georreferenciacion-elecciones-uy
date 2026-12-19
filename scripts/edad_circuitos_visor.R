# =============================================================================
# edad_circuitos_visor.R — trae al visor la edad estimada de los habilitados
#
# Lee las salidas del proyecto "Edad por circuito" (edad_circuitos_2019.csv y
# edad_circuitos_2024.csv; método en su METODOLOGIA.md) y deja una tabla chica
# en R/data/edad_circuitos.csv con la estimación recomendada (E2, versión 2):
#   EdadMedia  edad media estimada de los habilitados del circuito
#   Pct18_29   % estimado de habilitados de 18 a 29 años
#   Pct65mas   % estimado de habilitados de 65 años y más
# La clave es (Eleccion, Departamento, CRV). 2014 no tiene estimación.
# El visor (R/global.R) la une a los circuitos y la promedia por habilitados
# para cada local.
#
# Uso: Rscript scripts/edad_circuitos_visor.R   (desde la raíz del repo)
# =============================================================================
BASE <- Sys.getenv("ELECCIONES_BASE", "G:/Mi unidad/Proyectos academicos/Elecciones")
SAL  <- file.path(BASE, "Edad por circuito", "salidas")

leer <- function(anio) {
  e <- readr::read_csv(file.path(SAL, sprintf("edad_circuitos_%d.csv", anio)),
                       show_col_types = FALSE)
  data.frame(Eleccion = anio, Departamento = e$Departamento, CRV = e$CRV,
             EdadMedia = round(e$edad_e2, 2),
             Pct18_29  = round(e$pct_18_29_e2, 2),
             Pct65mas  = round(e$pct_65mas_e2, 2))
}
edad <- rbind(leer(2019), leer(2024))
stopifnot(!anyDuplicated(edad[c("Eleccion", "Departamento", "CRV")]))
readr::write_csv(edad, "R/data/edad_circuitos.csv", na = "")
cat("R/data/edad_circuitos.csv:", nrow(edad), "circuitos\n")
