# =============================================================================
# deploy_circuitos.R — Publica/actualiza el visor georreferenciado en shinyapps.io
# Cuenta: emilianogonzalez   ·   App: elecciones-uruguay-circuitos
# URL:    https://emilianogonzalez.shinyapps.io/elecciones-uruguay-circuitos/
#
# NO contiene credenciales: usa la cuenta ya registrada en la máquina
# (rsconnect::setAccountInfo, guardada en la config local de rsconnect).
# Si alguna vez se pierde esa config, re-registrar una vez con el token.
#
# La app (R/) lee R/data/locales_todos.rds y R/data/circuitos_todos.rds. Esos
# .rds no se versionan: se generan desde los CSV en el primer arranque de la app
# (ver R/global.R). Deben existir antes de desplegar (corré la app una vez).
#
# Uso:   Rscript deploy_circuitos.R      (desde la raíz de este repo)
# =============================================================================
rsconnect::deployApp(
  appDir       = "R",
  appFiles     = c(                       # solo lo necesario en runtime
    "global.R", "ui.R", "server.R",
    "data/locales_todos.rds",
    "data/circuitos_todos.rds"
  ),
  appName      = "elecciones-uruguay-circuitos",
  account      = "emilianogonzalez",
  forceUpdate  = TRUE,
  launch.browser = FALSE
)
