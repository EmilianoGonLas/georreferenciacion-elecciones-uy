"""
Normalizacion de lemas entre las elecciones 2014, 2019 y 2024.

El mismo partido aparece escrito distinto segun el anio ("Frente Amplio" en 2014,
"Partido Frente Amplio" en 2019 y 2024), con espacios de relleno al final, y el
conjunto de lemas cambia: 7 lemas en 2014, 11 en 2019 y 11 en 2024, con una union
de 15. Este modulo lleva todo a un nombre canonico unico.
"""

import re
import unicodedata


def _norm(s):
    s = unicodedata.normalize('NFKD', str(s)).upper()
    s = ''.join(c for c in s if not unicodedata.combining(c))
    s = re.sub(r'[^A-Z0-9]+', ' ', s).strip()
    s = re.sub(r'^PARTIDO ', '', s)
    return re.sub(r'\s+', ' ', s)


# clave normalizada -> (nombre canonico, sigla, orden de despliegue)
_MAPA = {
    'FRENTE AMPLIO':                        ('Frente Amplio', 'FA', 1),
    'NACIONAL':                             ('Partido Nacional', 'PN', 2),
    'COLORADO':                             ('Partido Colorado', 'PC', 3),
    'CABILDO ABIERTO':                      ('Cabildo Abierto', 'CA', 4),
    'IDENTIDAD SOBERANA':                   ('Identidad Soberana', 'IS', 5),
    'INDEPENDIENTE':                        ('Partido Independiente', 'PI', 6),
    'DE LA GENTE':                          ('Partido de la Gente', 'PG', 7),
    'ASAMBLEA POPULAR':                     ('Asamblea Popular', 'AP', 8),
    'ECOLOGISTA RADICAL INTRANSIGENTE':     ('Ecologista Radical', 'PERI', 9),
    'VERDE ANIMALISTA':                     ('Verde Animalista', 'PVA', 10),
    'DIGITAL':                              ('Partido Digital', 'PD', 11),
    'CONSTITUCIONAL AMBIENTALISTA':         ('Const. Ambientalista', 'PCA', 12),
    'POR LOS CAMBIOS NECESARIOS PCN':       ('Cambios Necesarios', 'PCN', 13),
    'AVANZAR REPUBLICANO':                  ('Avanzar Republicano', 'AR', 14),
    'DE LOS TRABAJADORES':                  ('Partido de los Trabajadores', 'PT', 15),
}

# Colores partidarios, consistentes con la app
COLORES = {
    'Frente Amplio':               '#1f4fa3',
    'Partido Nacional':            '#7fb3e8',
    'Partido Colorado':            '#d94f3d',
    'Cabildo Abierto':             '#f2b134',
    'Identidad Soberana':          '#5bb98c',
    'Partido Independiente':       '#8e6bbf',
    'Partido de la Gente':         '#e08214',
    'Asamblea Popular':            '#b03a5b',
    'Ecologista Radical':          '#6b8f3a',
    'Verde Animalista':            '#35978f',
    'Partido Digital':             '#00a3a3',
    'Const. Ambientalista':        '#2f9e8f',
    'Cambios Necesarios':          '#9b7653',
    'Avanzar Republicano':         '#7a7a7a',
    'Partido de los Trabajadores': '#8c1c13',
}


def canonico(lema):
    """Nombre canonico del lema. Devuelve el texto original si no se reconoce."""
    k = _norm(lema)
    if k in _MAPA:
        return _MAPA[k][0]
    return str(lema).strip()


def sigla(lema_canonico):
    for nombre, sig, _ in _MAPA.values():
        if nombre == lema_canonico:
            return sig
    return None


def orden(lema_canonico):
    for nombre, _, o in _MAPA.values():
        if nombre == lema_canonico:
            return o
    return 99


def col_votos(lema_canonico):
    """Nombre de columna seguro para el lema (Votos_Frente_Amplio)."""
    s = unicodedata.normalize('NFKD', lema_canonico)
    s = ''.join(c for c in s if not unicodedata.combining(c))
    s = re.sub(r'[^0-9A-Za-z]+', '_', s).strip('_')
    return 'Votos_' + s


TODOS = [n for n, _, _ in sorted(_MAPA.values(), key=lambda x: x[2])]


# Candidatos de cada balotaje, para normalizar las columnas de esos archivos
BALOTAJE = {
    2014: {'Total_Vazquez_Sendic':        ('Vázquez / Sendic', 'Frente Amplio'),
           'Total_Lacalle Pou_Larrañaga': ('Lacalle Pou / Larrañaga', 'Partido Nacional')},
    2019: {'Total_Martinez_Villar':       ('Martínez / Villar', 'Frente Amplio'),
           'Total_Lacalle Pou_Argimon':   ('Lacalle Pou / Argimón', 'Partido Nacional')},
    2024: {'TotalOrsiCosse':              ('Orsi / Cosse', 'Frente Amplio'),
           'TotalDelgadoRipoll':          ('Delgado / Ripoll', 'Partido Nacional')},
}
