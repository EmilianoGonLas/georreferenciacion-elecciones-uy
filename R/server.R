# =============================================================================
#  server.R - logica del visor multi-eleccion
# =============================================================================

function(input, output, session) {

  # La lista de lemas cambia con la eleccion: en 2014 no existian Cabildo
  # Abierto ni Identidad Soberana.
  observeEvent(input$eleccion, {
    lemas <- lemas_por_eleccion[[as.character(input$eleccion)]]
    sel <- if (!is.null(input$lema) && input$lema %in% lemas) input$lema else lemas[1]
    updateSelectInput(session, "lema",
                      choices = setNames(lemas, etiqueta_lema(lemas)), selected = sel)
  }, ignoreInit = FALSE)

  # "Todos" y un departamento concreto son excluyentes: si quedaban los dos, el
  # filtro se ignoraba en silencio porque "Todos" ganaba.
  observeEvent(input$depto, {
    sel <- input$depto
    if (!length(sel)) {
      updateSelectizeInput(session, "depto", selected = "Todos")
    } else if ("Todos" %in% sel && length(sel) > 1) {
      updateSelectizeInput(session, "depto", selected = setdiff(sel, "Todos"))
    }
  }, ignoreNULL = FALSE)

  # Para comparar, solo tienen sentido los lemas presentes en las dos elecciones
  lemas_comunes <- reactive({
    a <- lemas_por_eleccion[[as.character(input$anio_a)]]
    b <- lemas_por_eleccion[[as.character(input$anio_b)]]
    intersect(a, b)
  })
  observe({
    lem <- lemas_comunes()
    if (!length(lem)) return()
    sel <- if (!is.null(input$lema_swing) && input$lema_swing %in% lem)
      input$lema_swing else lem[1]
    updateSelectInput(session, "lema_swing",
                      choices = setNames(lem, etiqueta_lema(lem)), selected = sel)
  })

  lemas_activos <- reactive({
    lemas_por_eleccion[[as.character(input$eleccion)]]
  })

  # --- Datos ------------------------------------------------------------------
  base_datos <- reactive({
    d <- if (input$nivel == "local") locales else circuitos
    d[d$Eleccion == input$eleccion, ]
  })

  aplicar_filtros <- function(d) {
    if (!is.null(input$depto) && !("Todos" %in% input$depto) && length(input$depto)) {
      d <- d[d$DepartamentoNombre %in% input$depto, ]
    }
    if (input$min_hab > 0) {
      d <- d[!is.na(d$TotalHabilitados) & d$TotalHabilitados >= input$min_hab, ]
    }
    if (identical(input$filtro_ubic, "precisas")) {
      d <- d[confianza_de(d) %in% c("Confirmada", "Una fuente", "En duda"), ]
    } else if (identical(input$filtro_ubic, "confirmadas")) {
      d <- d[confianza_de(d) %in% "Confirmada", ]
    }
    d
  }

  datos <- reactive(aplicar_filtros(base_datos()))

  datos_mapa <- reactive({
    d <- datos()
    d[!is.na(d$Latitud) & !is.na(d$Longitud), ]
  })

  # --- Comparacion entre elecciones -------------------------------------------
  datos_swing <- reactive({
    req(input$lema_swing, input$anio_a, input$anio_b)
    a <- as.numeric(input$anio_a); b <- as.numeric(input$anio_b)
    pcol <- paste0("Pct_", sub("^Votos_", "", input$lema_swing))

    la <- locales[locales$Eleccion == a & !is.na(locales$LocalMaestroID), ]
    lb <- locales[locales$Eleccion == b & !is.na(locales$LocalMaestroID), ]

    # si un local maestro aparece varias veces en un anio, se toma el mas grande
    la <- la[order(-la$TotalHabilitados), ]; la <- la[!duplicated(la$LocalMaestroID), ]
    lb <- lb[order(-lb$TotalHabilitados), ]; lb <- lb[!duplicated(lb$LocalMaestroID), ]

    m <- merge(
      data.frame(LocalMaestroID = la$LocalMaestroID, pct_a = la[[pcol]],
                 hab_a = la$TotalHabilitados),
      data.frame(LocalMaestroID = lb$LocalMaestroID, pct_b = lb[[pcol]],
                 hab_b = lb$TotalHabilitados,
                 NombreLocal = lb$NombreLocal, Localidad = lb$Localidad,
                 DepartamentoNombre = lb$DepartamentoNombre,
                 Latitud = lb$Latitud, Longitud = lb$Longitud,
                 Precision = lb$Precision, Confianza = confianza_de(lb),
                 TotalHabilitados = lb$TotalHabilitados,
                 TotalVotosEmitidos = lb$TotalVotosEmitidos),
      by = "LocalMaestroID")

    m$swing <- m$pct_b - m$pct_a
    m$anio_a <- a; m$anio_b <- b
    m <- aplicar_filtros(m)
    m[!is.na(m$Latitud) & !is.na(m$swing), ]
  })

  # --- Variable activa --------------------------------------------------------
  variable_activa <- reactive({
    switch(input$modo,
           "ganador"    = NULL,
           "lema"       = paste0("Pct_", sub("^Votos_", "", input$lema)),
           "balotaje"   = "PctBal_FA",
           "plebiscito" = input$pleb,
           "edad"       = input$edad_var,
           "indicador"  = input$indicador,
           "swing"      = "swing")
  })

  etiqueta_activa <- reactive({
    switch(input$modo,
           "ganador"    = "Lema ganador",
           "lema"       = paste0("% ", etiqueta_lema(input$lema)),
           "balotaje"   = "% Frente Amplio (balotaje)",
           "plebiscito" = names(PLEBISCITOS)[PLEBISCITOS == input$pleb],
           "edad"       = paste0(names(EDAD_VARS)[EDAD_VARS == input$edad_var],
                                 " (estimado)"),
           "indicador"  = names(INDICADORES)[INDICADORES == input$indicador],
           "swing"      = paste0("Cambio ", etiqueta_lema(input$lema_swing),
                                 " ", input$anio_a, "→", input$anio_b, " (pp)"))
  })

  # Cuánto del mapa está confirmado por dos fuentes, en duda o aproximado
  # (ver scripts/validar_ubicaciones.R). Los aproximados se apilan en el centro
  # de su localidad.
  output$aviso_precision <- renderUI({
    d <- datos_mapa()
    if (!nrow(d)) return(NULL)
    cf <- factor(confianza_de(d), levels = NIVELES_CONFIANZA)
    pct <- 100 * prop.table(table(cf))
    txt <- c(Confirmada = " confirmados por dos fuentes", `Una fuente` = " con una sola fuente",
             `En duda` = " en duda", Aproximada = " aproximados (centro de localidad o de calle)")
    partes <- paste0(fmt_pct(pct[pct > 0]), txt[names(pct)[pct > 0]])
    p(paste0("Ubicación de los puntos: ", paste(partes, collapse = ", "), "."),
      class = "nota", style = "margin-top:-6px")
  })

  # --- KPIs -------------------------------------------------------------------
  output$kpis <- renderUI({
    if (input$modo == "swing") {
      d <- datos_swing()
      if (!nrow(d)) return(div(class = "kpi", "Sin locales comparables"))
      med <- stats::median(d$swing, na.rm = TRUE)
      return(tagList(
        div(class = "kpi", div(class = "l", "Locales comparables"),
            div(class = "v", fmt_n(nrow(d)))),
        div(class = "kpi", div(class = "l", "Cambio mediano"),
            div(class = "v", fmt_delta(med))),
        div(class = "kpi", div(class = "l", "Suben / bajan"),
            div(class = "v", paste0(sum(d$swing > 0, na.rm = TRUE), " / ",
                                    sum(d$swing < 0, na.rm = TRUE))))
      ))
    }
    if (input$modo == "balotaje") {
      d  <- datos()
      fa <- sum(d$BalVotos_FA, na.rm = TRUE); pn <- sum(d$BalVotos_PN, na.rm = TRUE)
      tot <- fa + pn
      gan <- if (tot == 0) "s/d" else if (fa >= pn) "Frente Amplio" else "Partido Nacional"
      return(tagList(
        div(class = "kpi", div(class = "l", ifelse(input$nivel == "local", "Locales", "Circuitos")),
            div(class = "v", fmt_n(nrow(d)))),
        div(class = "kpi", div(class = "l", "Frente Amplio (balotaje)"),
            div(class = "v", style = paste0("color:", color_lema("Frente Amplio")),
                fmt_pct(ifelse(tot > 0, 100 * fa / tot, NA)))),
        div(class = "kpi", div(class = "l", "Partido Nacional (balotaje)"),
            div(class = "v", style = paste0("color:", color_lema("Partido Nacional")),
                fmt_pct(ifelse(tot > 0, 100 * pn / tot, NA)))),
        div(class = "kpi", div(class = "l", "Ganador balotaje"),
            div(class = "v", style = paste0("color:", color_lema(gan)), gan))
      ))
    }
    d <- datos()
    lem <- lemas_activos()
    hab <- sum(d$TotalHabilitados, na.rm = TRUE)
    emi <- sum(d$TotalVotosEmitidos, na.rm = TRUE)
    val <- sum(d$TotalVotosLemas, na.rm = TRUE)
    tot <- colSums(d[lem], na.rm = TRUE)
    gan <- if (val > 0) etiqueta_lema(names(which.max(tot))) else "s/d"
    gpct <- if (val > 0) 100 * max(tot) / val else NA

    tagList(
      div(class = "kpi", div(class = "l", ifelse(input$nivel == "local", "Locales", "Circuitos")),
          div(class = "v", fmt_n(nrow(d)))),
      div(class = "kpi", div(class = "l", "Habilitados"), div(class = "v", fmt_n(hab))),
      div(class = "kpi", div(class = "l", "Participación"),
          div(class = "v", fmt_pct(ifelse(hab > 0, 100 * emi / hab, NA)))),
      div(class = "kpi", div(class = "l", "Más votado"),
          div(class = "v", style = paste0("color:", color_lema(gan)), gan),
          div(class = "l", fmt_pct(gpct), " de los votos a lemas")),
      if (input$modo == "edad") {
        var <- input$edad_var
        ok <- !is.na(d[[var]]) & !is.na(d$TotalHabilitados)
        val_sel <- if (any(ok)) stats::weighted.mean(d[[var]][ok], d$TotalHabilitados[ok]) else NA
        pais <- promedio_nacional[[as.character(input$eleccion)]][[var]]
        div(class = "kpi", div(class = "l", names(EDAD_VARS)[EDAD_VARS == var], " (selección)"),
            div(class = "v", fmt_valor(val_sel, var)),
            div(class = "l", "país: ", fmt_valor(pais, var)))
      }
    )
  })

  # --- Mapa -------------------------------------------------------------------
  output$mapa <- renderLeaflet({
    leaflet(options = leafletOptions(preferCanvas = TRUE)) |>
      # Carto Positron exige API key desde 2026 (los tiles devuelven un cartel
      # "API KEY REQUIRED"); Esri y OSM siguen siendo sin clave.
      addProviderTiles("Esri.WorldGrayCanvas", group = "Claro") |>
      addProviderTiles("OpenStreetMap.Mapnik", group = "Calles") |>
      addProviderTiles("Esri.WorldImagery", group = "Satelital") |>
      addLayersControl(baseGroups = c("Claro", "Calles", "Satelital"),
                       options = layersControlOptions(collapsed = TRUE)) |>
      setView(lng = -56.0, lat = -32.8, zoom = 7)
  })

  # Zoom del mapa, reducido a "sin despliegue" (0) o el zoom en sí cuando ya
  # alcanza para separar los circuitos de un local. reactiveVal solo avisa si
  # el valor cambia: acercarse de 7 a 10 no redibuja nada.
  zoom_despliegue <- reactiveVal(0)
  marcadores <- reactiveVal(NULL)   # lo que está dibujado, para armar el popup al clic
  observeEvent(input$mapa_zoom, {
    z <- input$mapa_zoom
    zoom_despliegue(if (is.null(z) || z < ZOOM_DESPLIEGUE) 0 else z)
  })

  observe({
    proxy <- leafletProxy("mapa") |> clearMarkers() |> clearControls() |> clearPopups()

    # ---- modo comparacion
    if (input$modo == "swing") {
      d <- datos_swing()
      if (!nrow(d)) return(proxy)
      d <- d[order(-d$TotalVotosEmitidos), ]
      lim <- limites_simetricos(d$swing, 0)
      pal <- colorNumeric(RAMPA_DIVERGENTE, domain = lim, na.color = "#cccccc")
      cols <- pal(pmin(pmax(d$swing, lim[1]), lim[2]))
      return(proxy |>
        addLegend("bottomright", pal = pal, values = lim,
                  title = etiqueta_activa(), opacity = .9,
                  labFormat = labelFormat(suffix = " pp")) |>
        addCircleMarkers(
          lng = d$Longitud, lat = d$Latitud,
          radius = radio_por_votos(d$TotalVotosEmitidos),
          color = "#333333", weight = .5, opacity = .6,
          fillColor = cols, fillOpacity = .85,
          label = paste0(d$NombreLocal, " - ", fmt_delta(d$swing)),
          popup = popup_swing(d, etiqueta_lema(input$lema_swing)),
          popupOptions = popupOptions(maxWidth = 340)))
    }

    d <- datos_mapa()
    if (!nrow(d)) return(proxy)
    # los locales grandes se dibujan primero para que no tapen a los chicos
    d <- d[order(-d$TotalVotosEmitidos), ]

    radios <- radio_por_votos(d$TotalVotosEmitidos)
    var <- variable_activa()
    lem <- lemas_activos()

    if (input$modo == "ganador") {
      cols <- color_lema(d$LemaGanador)
      presentes <- intersect(etiqueta_lema(lem), unique(d$LemaGanador))
      proxy <- proxy |>
        addLegend("bottomright", colors = color_lema(presentes), labels = presentes,
                  title = paste0("Lema ganador ", input$eleccion), opacity = .9)
    } else if (input$modo == "balotaje") {
      cols <- color_lema(d$BalGanador)
      presentes <- intersect(c("Frente Amplio", "Partido Nacional"),
                             unique(d$BalGanador[!is.na(d$BalGanador)]))
      proxy <- proxy |>
        addLegend("bottomright", colors = color_lema(presentes), labels = presentes,
                  title = paste0("Ganador balotaje ", input$eleccion), opacity = .9)
    } else {
      v <- d[[var]]
      if (all(is.na(v))) {
        cols <- rep("#9e9e9e", nrow(d))
        proxy <- proxy |>
          addLegend("bottomright", colors = "#9e9e9e",
                    labels = paste0("Sin datos para ", input$eleccion),
                    title = etiqueta_activa(), opacity = .9)
      } else if (isTRUE(input$relativo) && input$modo == "edad") {
        centro <- promedio_nacional[[as.character(input$eleccion)]][[var]]
        if (is.null(centro) || is.na(centro)) centro <- stats::median(v, na.rm = TRUE)
        esc_c <- escala_centrada(v, centro)
        cols <- esc_c$pal(v)
        proxy <- proxy |>
          addLegend("bottomright", colors = esc_c$pal(esc_c$cortes),
                    labels = paste0(fmt_valor(esc_c$cortes, var),
                                    c("", "", " (país)", "", "")),
                    title = etiqueta_activa(), opacity = .9)
      } else if (isTRUE(input$relativo)) {
        centro <- promedio_nacional[[as.character(input$eleccion)]][[var]]
        if (is.null(centro)) centro <- stats::median(v, na.rm = TRUE)
        lim <- limites_simetricos(v, centro)
        pal <- colorNumeric(RAMPA_DIVERGENTE, domain = lim, na.color = "#cccccc")
        cols <- pal(pmin(pmax(v, lim[1]), lim[2]))
        proxy <- proxy |>
          addLegend("bottomright", pal = pal, values = lim,
                    title = htmltools::HTML(paste0(
                      etiqueta_activa(),
                      "<br/><span style='font-weight:400;font-size:10px;color:#555'>",
                      "pais ", input$eleccion, " = ", fmt_valor(centro, var), "</span>")),
                    labFormat = labelFormat(suffix = sufijo_var(var)), opacity = .9)
      } else {
        lim <- limites_robustos(v)
        rampa <- if (input$modo == "lema") {
          rampa_lema(etiqueta_lema(input$lema))
        } else if (input$modo == "plebiscito") {
          c("#f7f7f7", "#762a83")
        } else if (input$modo == "edad") {
          RAMPA_EDAD[[var]]
        } else c("#f7f7f7", "#1f4fa3")
        pal <- colorNumeric(rampa, domain = lim, na.color = "#cccccc")
        cols <- pal(pmin(pmax(v, lim[1]), lim[2]))
        proxy <- proxy |>
          addLegend("bottomright", pal = pal, values = lim, title = etiqueta_activa(),
                    labFormat = labelFormat(suffix = sufijo_var(var)), opacity = .9)
      }
    }

    etiquetas <- paste0(
      if (input$nivel == "local") d$NombreLocal else paste0("Circuito ", d$CRV),
      " - ",
      if (input$modo == "ganador") ifelse(is.na(d$LemaGanador), "s/d", d$LemaGanador)
      else if (input$modo == "balotaje")
        paste0(ifelse(is.na(d$BalGanador), "s/d", d$BalGanador), " ", fmt_pct(d$PctBal_FA))
      else fmt_valor(d[[var]], var))

    # El popup se arma recién al hacer clic (ver mapa_marker_click): con miles
    # de circuitos, mandarlos todos juntos eran ~25 MB por redibujo.
    es_circ <- input$nivel == "circuito"
    marcadores(list(d = d, var = var, lem = lem, modo = input$modo,
                    eleccion = input$eleccion, titulo = etiqueta_activa(),
                    es_circ = es_circ))

    if (es_circ) {
      z <- zoom_despliegue()
      d <- desplegar_circuitos(d, z, radios)
      if (z > 0) {
        # el centro del local, para ver de dónde sale cada anillo
        centros <- unique(datos_mapa()[, c("LocalKeyAnio", "Latitud", "Longitud")])
        proxy <- proxy |>
          addCircleMarkers(lng = centros$Longitud, lat = centros$Latitud, radius = 2,
                           stroke = FALSE, fillColor = "#333333", fillOpacity = .7)
      }
    }

    proxy |>
      addCircleMarkers(
        lng = d$Longitud, lat = d$Latitud,
        radius = radios, color = "#333333", weight = .5, opacity = .6,
        fillColor = cols, fillOpacity = .85,
        label = etiquetas,
        layerId = as.character(seq_len(nrow(d))))
  })

  observeEvent(input$mapa_marker_click, {
    ev <- input$mapa_marker_click
    m <- marcadores()
    i <- suppressWarnings(as.integer(ev$id))
    if (is.null(m) || is.null(ev$id) || is.na(i) || i > nrow(m$d)) return()
    fila <- m$d[i, , drop = FALSE]
    circ_e <- circuitos[circuitos$Eleccion == m$eleccion, ]
    extra <- tabla_circuitos_local(
      circ_e, fila$LocalKeyAnio,
      var = if (!is.null(m$var) && m$var %in% names(circ_e)) m$var else NULL,
      titulo_var = m$titulo,
      crv_sel = if (m$es_circ) fila$CRV else NULL)
    html <- if (m$modo == "balotaje")
              paste0(if (m$es_circ) paste0("<b>Circuito ", fila$CRV, "</b>") else "",
                     popup_balotaje(fila), extra)
            else popup_html(fila, m$lem, extra)
    leafletProxy("mapa") |> clearPopups() |>
      addPopups(lng = ev$lng, lat = ev$lat, popup = html,
                options = popupOptions(maxWidth = 360, maxHeight = 420))
  })

  # --- Tabla ------------------------------------------------------------------
  output$tabla <- renderDT({
    if (input$modo == "swing") {
      d <- datos_swing()
      cols <- c("DepartamentoNombre", "Localidad", "NombreLocal",
                "pct_a", "pct_b", "swing", "TotalHabilitados")
      d <- d[intersect(cols, names(d))]
      names(d)[names(d) == "pct_a"] <- paste0("% ", input$anio_a)
      names(d)[names(d) == "pct_b"] <- paste0("% ", input$anio_b)
      names(d)[names(d) == "swing"] <- "Cambio (pp)"
      return(datatable(d, rownames = FALSE, filter = "top",
                       extensions = "Buttons",
                       options = list(pageLength = 15, scrollX = TRUE, dom = "Bfrtip",
                                      buttons = c("copy", "csv"), language = DT_ES)) |>
               formatRound(grep("^%|Cambio", names(d), value = TRUE), 1))
    }

    if (input$modo == "balotaje") {
      d <- datos()
      cols_id <- if (input$nivel == "local") {
        c("DepartamentoNombre", "Localidad", "NombreLocal", "CantidadCircuitos")
      } else {
        c("DepartamentoNombre", "CRV", "Localidad", "NombreLocal")
      }
      cols <- intersect(c(cols_id, "BalGanador", "PctBal_FA", "PctBal_PN",
                          "BalMargen", "BalValidos"), names(d))
      return(datatable(d[cols], rownames = FALSE, filter = "top", extensions = "Buttons",
                       options = list(pageLength = 15, scrollX = TRUE, dom = "Bfrtip",
                                      buttons = c("copy", "csv"), language = DT_ES)) |>
               formatRound(grep("^PctBal|^BalMargen", cols, value = TRUE), 1))
    }

    d <- datos()
    lem <- lemas_activos()
    cols_id <- if (input$nivel == "local") {
      c("DepartamentoNombre", "Localidad", "NombreLocal", "CantidadCircuitos")
    } else {
      c("DepartamentoNombre", "CRV", "Localidad", "NombreLocal")
    }
    cols <- c(cols_id, "TotalHabilitados", "TotalVotosEmitidos",
              "PctParticipacionPropios", "LemaGanador", "MargenGanadorPct",
              paste0("Pct_", sub("^Votos_", "", head(lem, 3))), "Confianza")
    if (input$eleccion == ELECCION_CON_PLEBISCITO) cols <- c(cols, "PctSiArt11", "PctSiArt67")
    if (input$eleccion %in% ELECCIONES_CON_EDAD) cols <- c(cols, EDAD_COLS)
    cols <- intersect(cols, names(d))

    datatable(d[cols], rownames = FALSE, filter = "top", extensions = "Buttons",
              options = list(pageLength = 15, scrollX = TRUE, dom = "Bfrtip",
                             buttons = c("copy", "csv"), language = DT_ES)) |>
      formatRound(grep("^Pct|Margen|^Edad", cols, value = TRUE), 1)
  })

  # --- Ranking ----------------------------------------------------------------
  ranking <- function(desc = TRUE) {
    if (input$modo == "swing") {
      d <- datos_swing()
      d <- d[!is.na(d$TotalHabilitados) & d$TotalHabilitados >= 100, ]
      if (!nrow(d)) return(data.frame())
      d <- d[order(d$swing, decreasing = desc), ]
      d <- head(d, 15)
      out <- data.frame(Unidad = d$NombreLocal, Localidad = d$Localidad,
                        Depto = d$DepartamentoNombre, Valor = round(d$swing, 1),
                        check.names = FALSE)
      names(out)[4] <- "Cambio (pp)"
      return(out)
    }
    d <- datos()
    d <- d[!is.na(d$TotalHabilitados) & d$TotalHabilitados >= 100, ]
    var <- variable_activa()
    if (is.null(var)) var <- "MargenGanadorPct"
    d <- d[!is.na(d[[var]]), ]
    if (!nrow(d)) return(data.frame())
    d <- d[order(d[[var]], decreasing = desc), ]
    d <- head(d, 15)
    out <- data.frame(
      Unidad = if (input$nivel == "local") d$NombreLocal else paste0("Circ. ", d$CRV),
      Localidad = d$Localidad, Depto = d$DepartamentoNombre,
      Valor = round(d[[var]], 1), check.names = FALSE)
    names(out)[4] <- if (input$modo == "ganador") "Margen del ganador (pp)" else etiqueta_activa()
    out
  }

  tabla_ranking <- function(desc) {
    d <- ranking(desc)
    if (!nrow(d)) {
      return(datatable(data.frame(` ` = "Sin datos para esta seleccion", check.names = FALSE),
                       rownames = FALSE, options = list(dom = "t")))
    }
    datatable(d, rownames = FALSE,
              options = list(dom = "t", pageLength = 15, ordering = FALSE,
                             columnDefs = list(list(className = "dt-right", targets = 3)),
                             language = DT_ES)) |>
      formatRound(4, 1)
  }
  output$top    <- renderDT(tabla_ranking(TRUE))
  output$bottom <- renderDT(tabla_ranking(FALSE))

  # --- Evolucion nacional ------------------------------------------------------
  output$evolucion <- renderDT({
    filas <- lapply(ELECCIONES, function(a) {
      d <- circuitos[circuitos$Eleccion == a, ]   # incluye circuitos fictos: suma el oficial
      val <- sum(d$TotalVotosLemas, na.rm = TRUE)
      s <- colSums(d[vote_cols], na.rm = TRUE)
      p <- ifelse(s > 0, round(100 * s / val, 1), NA)
      c(Eleccion = a, p)
    })
    m <- as.data.frame(do.call(rbind, filas))
    names(m) <- c("Elección", etiqueta_lema(vote_cols))
    m <- m[, c(TRUE, colSums(!is.na(m[-1])) > 0)]
    datatable(m, rownames = FALSE,
              options = list(dom = "t", scrollX = TRUE, ordering = FALSE,
                             language = DT_ES)) |>
      formatRound(2:ncol(m), 1)
  })

  # --- Descarga ----------------------------------------------------------------
  output$dl <- downloadHandler(
    filename = function() {
      if (input$modo == "swing")
        paste0("swing_", input$anio_a, "_", input$anio_b, "_", Sys.Date(), ".csv")
      else paste0("elecciones", input$eleccion, "_", input$nivel, "_", Sys.Date(), ".csv")
    },
    content = function(file) {
      readr::write_excel_csv(
        if (input$modo == "swing") datos_swing() else datos(), file)
    }
  )
}
