# =============================================================================
# join_balotaje.R — agrega columnas de balotaje (2ª vuelta) al dataset del visor
#
# Une data/balotaje_todos.csv (nivel circuito CRV, largo: FA vs Partido Nacional)
# a R/data/{circuitos,locales}_todos.csv por (Eleccion, Departamento, CRV) y
# agrega columnas: BalVotos_FA, BalVotos_PN, BalValidos, PctBal_FA, PctBal_PN,
# BalGanador, BalMargen. El balotaje en UY 2014/2019/2024 siempre es FA vs PN.
#
# Uso:  Rscript scripts/join_balotaje.R           # verifica (dry-run, no escribe)
#       Rscript scripts/join_balotaje.R --write    # escribe los CSV y regenera .rds
# =============================================================================
suppressMessages({library(readr); library(dplyr); library(tidyr)})

escribir <- "--write" %in% commandArgs(trailingOnly = TRUE)

bal <- read_csv("data/balotaje_todos.csv", show_col_types = FALSE)
cir <- read_csv("R/data/circuitos_todos.csv", show_col_types = FALSE)
loc <- read_csv("R/data/locales_todos.csv",   show_col_types = FALSE)

# Balotaje a formato ancho por circuito: una fila por (Eleccion, Depto, CRV)
bal_w <- bal |>
  mutate(cand = recode(Lema, "Frente Amplio" = "FA", "Partido Nacional" = "PN")) |>
  filter(cand %in% c("FA", "PN")) |>
  select(Eleccion, Departamento, CRV, cand, Votos) |>
  pivot_wider(names_from = cand, values_from = Votos,
              values_fn = sum, values_fill = 0) |>
  rename(BalVotos_FA = FA, BalVotos_PN = PN)

# --- Circuito: join directo ---------------------------------------------------
cir2 <- cir |>
  left_join(bal_w, by = c("Eleccion", "Departamento", "CRV"))

# --- Local: sumar los circuitos de cada local (Eleccion, LocalKeyAnio) --------
bal_local <- cir |>
  select(Eleccion, Departamento, CRV, LocalKeyAnio) |>
  left_join(bal_w, by = c("Eleccion", "Departamento", "CRV")) |>
  group_by(Eleccion, LocalKeyAnio) |>
  summarise(BalVotos_FA = sum(BalVotos_FA, na.rm = TRUE),
            BalVotos_PN = sum(BalVotos_PN, na.rm = TRUE), .groups = "drop") |>
  # NA si el local no tuvo ningún circuito con balotaje
  mutate(across(c(BalVotos_FA, BalVotos_PN),
                ~ ifelse(BalVotos_FA + BalVotos_PN == 0, NA, .)))

loc2 <- loc |>
  left_join(bal_local, by = c("Eleccion", "LocalKeyAnio"))

# --- Derivar Pct / Ganador / Margen ------------------------------------------
derivar <- function(d) {
  d |>
    mutate(
      BalValidos = BalVotos_FA + BalVotos_PN,
      PctBal_FA  = ifelse(BalValidos > 0, 100 * BalVotos_FA / BalValidos, NA_real_),
      PctBal_PN  = ifelse(BalValidos > 0, 100 * BalVotos_PN / BalValidos, NA_real_),
      BalGanador = case_when(is.na(BalValidos) | BalValidos == 0 ~ NA_character_,
                             BalVotos_FA >= BalVotos_PN ~ "Frente Amplio",
                             TRUE ~ "Partido Nacional"),
      BalMargen  = abs(PctBal_FA - PctBal_PN)
    )
}
cir2 <- derivar(cir2); loc2 <- derivar(loc2)

# --- Verificación -------------------------------------------------------------
cat("=== match de circuitos (balotaje encontrado) ===\n")
cir2 |> group_by(Eleccion) |>
  summarise(circuitos = n(),
            con_balotaje = sum(!is.na(BalValidos)),
            pct = round(100 * con_balotaje / n(), 1), .groups = "drop") |>
  as.data.frame() |> print()

cat("\n=== %FA nacional en balotaje (control vs resultados oficiales) ===\n")
cir2 |> group_by(Eleccion) |>
  summarise(FA = sum(BalVotos_FA, na.rm = TRUE),
            PN = sum(BalVotos_PN, na.rm = TRUE), .groups = "drop") |>
  mutate(PctFA = round(100 * FA / (FA + PN), 2),
         PctPN = round(100 * PN / (FA + PN), 2),
         Ganador = ifelse(FA > PN, "FA", "PN")) |>
  as.data.frame() |> print()

cat("\nEsperado (oficial, aprox): 2014 FA 56,5% | 2019 PN 50,8% (FA 49,2%) | 2024 FA 52,0%\n")

if (escribir) {
  write_excel_csv(cir2, "R/data/circuitos_todos.csv")
  write_excel_csv(loc2, "R/data/locales_todos.csv")
  saveRDS(cir2, "R/data/circuitos_todos.rds", compress = "xz")
  saveRDS(loc2, "R/data/locales_todos.rds",   compress = "xz")
  cat("\n[OK] CSV y .rds actualizados con columnas de balotaje.\n")
} else {
  cat("\n(dry-run: no se escribió nada. Correr con --write para aplicar.)\n")
}
