# =============================================================================
#  ui.R - interfaz del visor multi-eleccion
# =============================================================================

fluidPage(
  title = "Elecciones nacionales de Uruguay - visor georreferenciado",

  tags$head(tags$style(HTML("
    body { font-family: system-ui, -apple-system, 'Segoe UI', sans-serif; }
    .titulo { background:#1f3864; color:#fff; padding:14px 16px 12px 16px;
              margin:0 -15px 12px -15px; }
    .titulo h3 { margin:0 0 2px 0; font-weight:600; font-size:18px; }
    .titulo span { font-size:12px; opacity:.8; }
    .panel-lateral { background:#f5f7fa; border:1px solid #e1e6ed; border-radius:6px;
                     padding:12px; font-size:13px; }
    .kpi { background:#fff; border:1px solid #e1e6ed; border-radius:6px;
           padding:8px 10px; margin-bottom:8px; }
    .kpi .v { font-size:19px; font-weight:600; color:#1f3864; }
    .kpi .l { font-size:11px; color:#666; text-transform:uppercase; letter-spacing:.4px; }
    .nota { font-size:11px; color:#777; line-height:1.4; }
    .leaflet-container { border-radius:6px; }
    .anio .radio-inline { font-weight:600; font-size:14px; }
  "))),

  div(class = "titulo",
      h3("Elecciones Nacionales de Uruguay - 2014 / 2019 / 2024"),
      span("Resultados por circuito y por local de votación, georreferenciados | Fuente: Corte Electoral + IDE Uruguay")),

  sidebarLayout(
    sidebarPanel(
      width = 3, class = "panel-lateral",

      div(class = "anio",
          radioButtons("eleccion", "Elección",
                       choices = ELECCIONES, selected = max(ELECCIONES),
                       inline = TRUE)),

      radioButtons("nivel", "Unidad de análisis",
                   choices = c("Local de votación" = "local", "Circuito" = "circuito"),
                   selected = "local", inline = TRUE),
      conditionalPanel("input.nivel == 'circuito'",
                       p(class = "nota", style = "margin-top:-6px",
                         "Los circuitos de un mismo local comparten ubicación. ",
                         "Acercate al barrio y se abren en un anillo alrededor del local ",
                         "(en orden de número, desde arriba y en sentido horario). ",
                         "Al pinchar un punto ves todos los circuitos de ese local.")),

      radioButtons("modo", "Que pintar en el mapa",
                   choices = c("Lema ganador"     = "ganador",
                               "% de un lema"     = "lema",
                               "Balotaje (2a vuelta)" = "balotaje",
                               "Plebiscitos 2024" = "plebiscito",
                               "Edad de los habilitados" = "edad",
                               "Otro indicador"   = "indicador",
                               "Comparar dos elecciones" = "swing"),
                   selected = "ganador"),

      conditionalPanel("input.modo == 'lema'",
                       selectInput("lema", "Lema", choices = NULL)),
      conditionalPanel("input.modo == 'plebiscito'",
                       selectInput("pleb", "Plebiscito", choices = PLEBISCITOS),
                       p(class = "nota",
                         "Solo 2024 tiene el resultado del plebiscito publicado por circuito.")),
      conditionalPanel("input.modo == 'edad'",
                       selectInput("edad_var", "Variable", choices = EDAD_VARS),
                       p(class = "nota",
                         "Estimación de la edad de los habilitados de cada circuito, ",
                         "a partir del rango de credenciales del plan circuital y la ",
                         "estructura de edades del barrio o localidad (Censo 2023). ",
                         "En el local, promedio de sus circuitos ponderado por habilitados. ",
                         "Solo 2019 y 2024. Describe a los votantes del circuito, ",
                         "no al barrio donde está el local.")),
      conditionalPanel("input.modo == 'indicador'",
                       selectInput("indicador", "Indicador", choices = INDICADORES)),

      conditionalPanel(
        "input.modo == 'swing'",
        fluidRow(
          column(6, selectInput("anio_a", "Desde", choices = ELECCIONES,
                                selected = min(ELECCIONES))),
          column(6, selectInput("anio_b", "Hasta", choices = ELECCIONES,
                                selected = max(ELECCIONES)))
        ),
        selectInput("lema_swing", "Lema a comparar", choices = NULL),
        p(class = "nota",
          "Compara el mismo local fisico entre dos elecciones. Solo aparecen los ",
          "locales presentes en las dos, identificados por direccion normalizada. ",
          "Precaucion: los circuitos se redibujan y la asignacion de votantes sigue ",
          "el orden de la credencial, asi que un cambio en un local puede reflejar ",
          "un cambio de composicion del padron y no un cambio de voto.")
      ),

      conditionalPanel(
        "input.modo != 'ganador' && input.modo != 'swing'",
        checkboxInput("relativo", "Escala relativa al promedio nacional", FALSE),
        p(class = "nota", style = "margin-top:-6px",
          "Activada, pinta la desviacion respecto del valor del pais: ",
          "verde por encima, naranja por debajo.")
      ),

      hr(),

      selectizeInput("depto", "Departamento", choices = c("Todos", DEPARTAMENTOS),
                     selected = "Todos", multiple = TRUE,
                     options = list(plugins = list("remove_button"))),

      sliderInput("min_hab", "Mínimo de habilitados", min = 0, max = 1000,
                  value = 0, step = 50),

      selectInput("filtro_ubic", "Ubicación de los locales",
                  choices = c("Todas" = "todas",
                              "Sin las aproximadas" = "precisas",
                              "Solo las confirmadas por dos fuentes" = "confirmadas"),
                  selected = "todas"),
      uiOutput("aviso_precision"),

      hr(),
      uiOutput("kpis"),

      p(class = "nota",
        "Los circuitos fictos (numeracion 9000+) escrutan votos observados: ",
        "no tienen local fisico, por eso no aparecen en el mapa. Sus votos estan en la ",
        "unidad Circuito, pero no en la de Local: ahi los totales quedan algo por ",
        "debajo del escrutinio oficial."),

      downloadButton("dl", "Descargar seleccion (CSV)", class = "btn-sm btn-block")
    ),

    mainPanel(
      width = 9,
      tabsetPanel(
        id = "tabs",
        tabPanel("Mapa", br(), leafletOutput("mapa", height = 640)),
        tabPanel("Tabla", br(), DTOutput("tabla")),
        tabPanel("Ranking", br(),
                 fluidRow(
                   column(6, h5("Mayor apoyo"), DTOutput("top")),
                   column(6, h5("Menor apoyo"), DTOutput("bottom"))
                 ),
                 p(class = "nota",
                   "El ranking usa la variable seleccionada en el mapa. Se excluyen ",
                   "unidades con menos de 100 habilitados para que los circuitos muy ",
                   "chicos no dominen los extremos.")),
        tabPanel("Evolución", br(),
                 h5("Resultado nacional por eleccion"),
                 DTOutput("evolucion"),
                 p(class = "nota",
                   "Porcentajes sobre los votos a lemas (excluye blancos y anulados), por eso ",
                   "difieren de los que cita la prensa. Sale de la tabla por circuito, que ",
                   "reproduce el escrutinio oficial. Mirar la evolución nacional es una ",
                   "lectura descriptiva: no sirve para atribuir cambios a un lugar, porque ",
                   "los circuitos se redibujan y el padrón cambia de composición."))
      )
    )
  )
)
