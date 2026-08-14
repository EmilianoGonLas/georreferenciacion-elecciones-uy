"""
Parser del campo de local de votacion del plan circuital, y normalizacion de
claves para poder cruzar locales entre elecciones distintas.

El formato del campo cambia entre anios:

  2024  columna "Local"      ->  "NOMBRE-DIRECCION"        (guion sin espacios)
  2019  columna "Direccion"  ->  "NOMBRE - DIRECCION"      (guion con espacios)
                              o  "NOMBRE, DIRECCION"       (coma)
                              o  solo "NOMBRE" (parajes rurales)
                              o  invertido: "RUTA 31 KM. 55 - ESCUELA Nº21"

Ademas el nombre del local cambia entre elecciones aunque sea el mismo edificio
(ej: "MINISTERIO DE GANADERIA AGRICULTURA Y PESCA" en 2019 es "DIRECCION GENERAL
FORESTAL M.G.A.P." en 2024, ambos en CERRITO 318 ESQ. COLON). Por eso la clave
de cruce entre anios es la DIRECCION normalizada, no el nombre.
"""

import re
import unicodedata

DEPT_COD = {
    'MONTEVIDEO': 'MO', 'CANELONES': 'CA', 'MALDONADO': 'MA', 'ROCHA': 'RO',
    'TREINTA Y TRES': 'TT', 'CERRO LARGO': 'CL', 'RIVERA': 'RV', 'ARTIGAS': 'AR',
    'SALTO': 'SA', 'PAYSANDÚ': 'PA', 'PAYSANDU': 'PA', 'RÍO NEGRO': 'RN',
    'RIO NEGRO': 'RN', 'SORIANO': 'SO', 'COLONIA': 'CO', 'SAN JOSÉ': 'SJ',
    'SAN JOSE': 'SJ', 'FLORES': 'FS', 'FLORIDA': 'FD', 'DURAZNO': 'DU',
    'LAVALLEJA': 'LA', 'TACUAREMBÓ': 'TA', 'TACUAREMBO': 'TA',
}

DEPT_NOMBRE = {
    'MO': 'Montevideo', 'CA': 'Canelones', 'MA': 'Maldonado', 'RO': 'Rocha',
    'TT': 'Treinta y Tres', 'CL': 'Cerro Largo', 'RV': 'Rivera', 'AR': 'Artigas',
    'SA': 'Salto', 'PA': 'Paysandú', 'RN': 'Río Negro', 'SO': 'Soriano',
    'CO': 'Colonia', 'SJ': 'San José', 'FS': 'Flores', 'FD': 'Florida',
    'DU': 'Durazno', 'LA': 'Lavalleja', 'TA': 'Tacuarembó',
}

# Pistas de que un segmento de texto es una direccion y no el nombre del local
RE_DIRECCION = re.compile(
    r'(\bESQ\b|\bESQUINA\b|\bRUTA\b|\bCAMINO\b|\bCNO\b|\bCALLE\b|\bAV\b|\bAVDA\b'
    r'|\bAVENIDA\b|\bRBLA\b|\bRAMBLA\b|\bBV\b|\bBVAR\b|\bBULEVAR\b|\bPZA\b'
    r'|\bPLAZA\b|\bS/N\b|\bKM\b|\bMANZANA\b|\bSOLAR\b|\bPASAJE\b|\bDIAGONAL\b'
    r'|\bCONTINUACION\b|\d{2,})',
    re.IGNORECASE)

# Nombres de local tipicos: si el segmento arranca asi, es nombre y no direccion
RE_NOMBRE = re.compile(
    r'^\s*(ESCUELA|LICEO|COLEGIO|JARDIN|JARDÍN|CAIF|UTU|CLUB|SALON|SALÓN|CENTRO'
    r'|INSTITUTO|MUNICIPIO|JUNTA|COMISION|COMISIÓN|IGLESIA|PARROQUIA|CAPILLA'
    r'|HOGAR|ASOCIACION|ASOCIACIÓN|SOCIEDAD|BIBLIOTECA|GIMNASIO|POLIDEPORTIVO'
    r'|CUARTEL|DESTACAMENTO|COMISARIA|COMISARÍA|MEVIR|PLAN\s+JUNTOS|SEDE'
    r'|LOCAL|CASA|ATENEO|TEATRO|MUSEO|ANEXO|C\.?E\.?A|CENFORES)\b',
    re.IGNORECASE)


def strip_acentos(s):
    s = unicodedata.normalize('NFKD', str(s))
    return ''.join(c for c in s if not unicodedata.combining(c))


def norm_texto(s):
    """Normalizacion agresiva para comparar cadenas entre anios."""
    s = strip_acentos(s).upper()
    # variantes de "numero"
    s = re.sub(r'\bN\s*[°ºO]\s*', 'N ', s)
    s = s.replace('N°', 'N ').replace('Nº', 'N ')
    # abreviaturas de via mas comunes
    s = re.sub(r'\bAVDA?\b\.?', 'AV', s)
    s = re.sub(r'\bAVENIDA\b', 'AV', s)
    s = re.sub(r'\bCNO\b\.?', 'CAMINO', s)
    s = re.sub(r'\bRBLA\b\.?', 'RAMBLA', s)
    s = re.sub(r'\bBVAR?\b\.?', 'BULEVAR', s)
    s = re.sub(r'\bESQUINA\b', 'ESQ', s)
    s = re.sub(r'\bGRAL\b\.?', 'GENERAL', s)
    s = re.sub(r'\bDR\b\.?', 'DOCTOR', s)
    s = re.sub(r'\bING\b\.?', 'INGENIERO', s)
    s = re.sub(r'\bSTA\b\.?', 'SANTA', s)
    s = re.sub(r'\bSN\b|\bS/N\b', 'SN', s)
    s = re.sub(r'[^0-9A-Z]+', ' ', s)
    return re.sub(r'\s+', ' ', s).strip()


def split_local(texto, formato):
    """Devuelve (nombre, direccion) a partir del campo crudo del plan circuital.

    formato: '2024' (guion pegado) o '1419' (guion con espacios / coma).
    """
    t = re.sub(r'\s+', ' ', str(texto)).strip()
    # algunos registros vienen con un guion o coma sueltos al principio
    t = t.strip(' -,;.')
    if not t:
        return '', ''

    if formato == '2024':
        # El separador es un guion sin espacios; se toma el ultimo.
        i = t.rfind('-')
        if i == -1:
            return t, ''
        return t[:i].strip(' -,'), t[i + 1:].strip(' -,')

    # ---- formato 2014 / 2019 -------------------------------------------------
    # Se parte por " - " o por "," y se elige el corte que deje una direccion
    # plausible a la derecha. Se prueba de derecha a izquierda, porque el nombre
    # del local muchas veces tiene guiones internos ("BPS - HISTORIA LABORAL").
    # El guion puede venir sin espacio de un lado ("ESCUELA Nº 52 CHICO- RUTA 5"),
    # por eso se exige espacio en al menos uno de los dos lados.
    cortes = [m.span() for m in re.finditer(r'\s+-\s*|\s*-\s+|\s*,\s*', t)]
    for ini, fin in reversed(cortes):
        izq, der = t[:ini].strip(' -,'), t[fin:].strip(' -,')
        if not izq or not der:
            continue
        der_es_dir = bool(RE_DIRECCION.search(der)) and not RE_NOMBRE.match(der)
        if der_es_dir:
            return izq, der
    # Caso invertido: la direccion viene primero ("RUTA 31 KM. 55 - ESCUELA Nº21")
    for ini, fin in cortes:
        izq, der = t[:ini].strip(' -,'), t[fin:].strip(' -,')
        if not izq or not der:
            continue
        if RE_NOMBRE.match(der) and RE_DIRECCION.search(izq) and not RE_NOMBRE.match(izq):
            return der, izq
    # Sin separador utilizable: si todo el texto parece direccion, va como
    # direccion; si no, es solo nombre (tipico de parajes rurales).
    if RE_DIRECCION.search(t) and not RE_NOMBRE.match(t):
        return '', t
    return t, ''


def clave_direccion(cod_dept, localidad, direccion):
    """Clave de cruce entre anios. None si no hay direccion utilizable."""
    d = norm_texto(direccion)
    if not d or len(d) < 4:
        return None
    return f"{cod_dept}|{norm_texto(localidad)}|{d}"


def clave_nombre(cod_dept, localidad, nombre):
    n = norm_texto(nombre)
    if not n or len(n) < 3:
        return None
    return f"{cod_dept}|{norm_texto(localidad)}|{n}"
