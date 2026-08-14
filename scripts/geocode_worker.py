import csv
import json
import os
import re
import time
import threading
import unicodedata
import argparse
from concurrent.futures import ThreadPoolExecutor, wait, FIRST_COMPLETED

import requests

BASE = 'https://direcciones.ide.uy'
UNIQUE_CSV = os.environ.get('GEO_INPUT', '/root/georef/unique_locations.csv')
RESULTS_JSONL = os.environ.get('GEO_OUTPUT', '/root/georef/geocode_results.jsonl')

TYPE_PRIORITY = {'ESQUINA': 0, 'CALLEyPORTAL': 1, 'CALLE': 2, 'LOCALIDAD': 3}
REQUEST_TIMEOUT = 32
RETRIES = 0
PER_RECORD_BUDGET = 105  # el servicio a veces tarda 30 s por consulta

write_lock = threading.Lock()
thread_local = threading.local()


def get_session():
    if not hasattr(thread_local, 'session'):
        s = requests.Session()
        s.headers.update({'User-Agent': 'georef-padron-2024/1.0 (uso personal, contacto emiliano.gon.fcs@gmail.com)'})
        thread_local.session = s
    return thread_local.session


def norm(s):
    if s is None:
        return ''
    s = str(s).upper()
    s = unicodedata.normalize('NFKD', s)
    s = ''.join(c for c in s if not unicodedata.combining(c))
    s = re.sub(r'\s+', ' ', s).strip()
    return s


# --------------------------------------------------------------- cache
# Muchos locales terminan consultando lo mismo (sobre todo el fallback
# "localidad, departamento", que se repite para todos los locales de un pueblo).
# El servicio tarda entre 5 y 20 s por consulta, asi que cachear en disco ahorra
# horas. El cache sobrevive entre tandas.
CACHE_PATH = os.environ.get('GEO_CACHE', '/root/georef/out/geo_cache.jsonl')
_cache = {}
_cache_lock = threading.Lock()
_cache_fh = None


def cache_key(path, params):
    return path + '?' + '&'.join(f'{k}={params[k]}' for k in sorted(params))


def cache_load():
    global _cache_fh
    try:
        with open(CACHE_PATH, encoding='utf-8') as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue
                try:
                    d = json.loads(line)
                    _cache[d['k']] = d['v']
                except Exception:
                    pass
    except FileNotFoundError:
        pass
    os.makedirs(os.path.dirname(CACHE_PATH), exist_ok=True)
    _cache_fh = open(CACHE_PATH, 'a', encoding='utf-8')
    print(f'cache: {len(_cache)} consultas guardadas', flush=True)


def cache_put(k, v):
    with _cache_lock:
        _cache[k] = v
        if _cache_fh:
            _cache_fh.write(json.dumps({'k': k, 'v': v}, ensure_ascii=False) + '\n')
            _cache_fh.flush()


# Marca de "la consulta no se pudo hacer" (timeout, error de red, 5xx).
# Hay que distinguirla de "la consulta se hizo y no hay resultado": si se
# confunden, una sobrecarga del servicio se registra como "este local no existe"
# y el local queda mal para siempre.
FALLO_TRANSITORIO = object()

_fallos = threading.local()


def marcar_fallo():
    _fallos.hubo = True


def hubo_fallo():
    return getattr(_fallos, 'hubo', False)


def reset_fallo():
    _fallos.hubo = False


def api_get(path, params, record_deadline):
    k = cache_key(path, params)
    if k in _cache:
        return _cache[k]

    session = get_session()
    for attempt in range(RETRIES + 1):
        if time.time() > record_deadline:
            marcar_fallo()
            return FALLO_TRANSITORIO
        try:
            r = session.get(BASE + path, params=params, timeout=REQUEST_TIMEOUT)
            if r.status_code == 200:
                v = r.json()
                cache_put(k, v)
                return v
            time.sleep(0.5 * (attempt + 1))
        except requests.RequestException:
            time.sleep(0.5 * (attempt + 1))
    marcar_fallo()
    return FALLO_TRANSITORIO


def candidates(q, record_deadline, limit=5):
    res = api_get('/api/v1/geocode/candidates', {'q': q, 'limit': limit}, record_deadline)
    if isinstance(res, list):
        return res
    return []  # FALLO_TRANSITORIO ya quedo marcado en el thread


def find(record_deadline, type_, idcalle=None, idcalleEsq=None, portal=None, localidad=None, departamento=None, letra=None):
    params = {'type': type_}
    if idcalle is not None:
        params['idcalle'] = idcalle
    if idcalleEsq is not None:
        params['idcalleEsq'] = idcalleEsq
    if portal is not None:
        params['portal'] = portal
    if localidad is not None:
        params['localidad'] = localidad
    if departamento is not None:
        params['departamento'] = departamento
    if letra:
        params['letra'] = letra
    res = api_get('/api/v1/geocode/find', params, record_deadline)
    if isinstance(res, list) and res:
        return res[0]
    return None


def resolve_candidate(cand, record_deadline):
    lat, lng = cand.get('lat'), cand.get('lng')
    if lat and lng and (lat != 0.0 or lng != 0.0):
        return lat, lng, 'candidates_direct'

    t = cand.get('type')
    idcalle = cand.get('idCalle')
    localidad = cand.get('localidad')
    departamento = cand.get('departamento')

    if t == 'CALLEyPORTAL':
        portal = cand.get('portalNumber')
        letra = cand.get('letra')
        if portal:
            r = find(record_deadline, 'CALLEyPORTAL', idcalle=idcalle, portal=portal, localidad=localidad, departamento=departamento, letra=letra)
            if r and r.get('lat'):
                return r['lat'], r['lng'], 'find_portal'
        r = find(record_deadline, 'CALLE', idcalle=idcalle, localidad=localidad, departamento=departamento)
        if r and r.get('lat'):
            return r['lat'], r['lng'], 'find_calle_centroid'
    elif t == 'CALLE':
        r = find(record_deadline, 'CALLE', idcalle=idcalle, localidad=localidad, departamento=departamento)
        if r and r.get('lat'):
            return r['lat'], r['lng'], 'find_calle_centroid'
    elif t == 'ESQUINA':
        idcalleEsq = cand.get('idCalleEsq')
        r = find(record_deadline, 'ESQUINA', idcalle=idcalle, idcalleEsq=idcalleEsq, localidad=localidad, departamento=departamento)
        if r and r.get('lat'):
            return r['lat'], r['lng'], 'find_esquina'
    elif t == 'LOCALIDAD':
        r = find(record_deadline, 'LOCALIDAD', localidad=localidad, departamento=departamento)
        if r and r.get('lat'):
            return r['lat'], r['lng'], 'find_localidad'

    return None, None, None


# ---------------------------------------------------- coordenadas espurias
# Puntos a los que el servicio manda muchas direcciones sin relacion entre si,
# devolviendolos ademas con precision alta. Detectados con qa_coord_repetida.py
# (el peor concentra 74 calles distintas de Montevideo). Si un resultado cae en
# uno de estos puntos se descarta y se sigue con el intento siguiente: es
# preferible terminar en el centro de la localidad, que es honesto, que en una
# coordenada falsamente precisa.
COORDS_ESPURIAS = [
    (-34.89109, -56.292697),
    (-31.531015, -55.136559),
    (-34.880403, -56.135528),
    (-34.912886, -54.942819),
    (-31.4764, -55.836179),
    (-31.72889, -55.962453),
    (-34.870951, -56.212936),
    (-34.909346, -56.180492),
    (-34.884258, -56.177114),
    (-34.740298, -55.732153),
    (-34.891195, -56.293013),
    (-34.792804, -54.914196),
]


def es_espuria(lat, lng, tol=2e-4):
    return any(abs(lat - a) < tol and abs(lng - b) < tol for a, b in COORDS_ESPURIAS)

def pick_best(cands, dept_full):
    dept_n = norm(dept_full)

    def score(c):
        dept_match = 0 if norm(c.get('departamento')) == dept_n else 1
        type_p = TYPE_PRIORITY.get(c.get('type'), 9)
        rank = -(c.get('ranking') or 0)
        return (dept_match, type_p, rank)

    return sorted(cands, key=score)


def geocode_one(row):
    """Geocodifica un local.

    IMPORTANTE: se descartan las coincidencias de OTRO departamento. Muchos
    toponimos se repiten en el pais ("CERRO PELADO", "LAS CANAS", "CATALAN
    GRANDE"), y aceptar el mejor candidato sin filtrar por departamento mandaba
    escuelas de Artigas a Canelones. Si ningun candidato cae en el departamento
    declarado, se prefiere quedarse con el centro de la localidad correcta antes
    que con una direccion exacta en el departamento equivocado.
    """
    t0 = time.time()
    reset_fallo()
    record_deadline = t0 + PER_RECORD_BUDGET
    direccion = row['direccion_clean'].strip()
    nombre = row['nombre'].strip()
    localidad = row['Localidad'].strip()
    dept_full = row['DepartamentoFull'].strip()

    attempts = []
    if direccion:
        attempts.append(f"{direccion}, {localidad}, {dept_full}")
        attempts.append(f"{direccion}, {localidad}")
    if nombre:
        attempts.append(f"{nombre}, {localidad}, {dept_full}")
    attempts.append(f"{localidad}, {dept_full}")
    # Ultimo recurso: el departamento solo. Da una coordenada muy imprecisa pero
    # al menos correcta en cuanto a departamento, y queda marcada como tal.
    attempts.append(dept_full)

    for qi, q in enumerate(attempts):
        if time.time() > record_deadline:
            break
        cands = candidates(q, record_deadline)
        if not cands:
            continue
        # Filtro duro por departamento
        cands = [c for c in cands if norm(c.get('departamento')) == norm(dept_full)]
        if not cands:
            continue
        ordered = pick_best(cands, dept_full)
        for cand in ordered[:3]:
            if time.time() > record_deadline:
                break
            lat, lng, method = resolve_candidate(cand, record_deadline)
            if lat and lng and es_espuria(lat, lng):
                continue  # coordenada por defecto del servicio, no sirve
            if lat and lng:
                dept_match = norm(cand.get('departamento')) == norm(dept_full)
                loc_match = norm(cand.get('localidad')) == norm(localidad)
                return {
                    'loc_id': row['loc_id'],
                    'lat': lat,
                    'lng': lng,
                    'tipo_match': cand.get('type'),
                    'metodo': method,
                    'query_usada': q,
                    'query_index': qi,
                    'direccion_matched': cand.get('address'),
                    'ranking': cand.get('ranking'),
                    'departamento_ok': dept_match,
                    'localidad_ok': loc_match,
                    'status': 'ok',
                }
    return {
        'loc_id': row['loc_id'],
        'lat': None,
        'lng': None,
        'tipo_match': None,
        'metodo': None,
        'query_usada': attempts[0] if attempts else '',
        'query_index': None,
        'direccion_matched': None,
        'ranking': None,
        'departamento_ok': False,
        'localidad_ok': False,
        # 'error' = el servicio no contesto (timeout / sobrecarga). Se reintenta
        # sin limite. 'not_found' = contesto y no hay nada; ese si se da por
        # cerrado despues de MAX_RETRIES.
        'status': 'error' if hubo_fallo() else 'not_found',
    }


MAX_RETRIES = 3


def load_done_ids():
    """A loc_id is considered done if it has an 'ok' result, or has been
    attempted MAX_RETRIES times without success (transient server throttling
    can cause spurious not_found, so we retry a few times before giving up)."""
    attempts = {}
    ok_ids = set()
    try:
        with open(RESULTS_JSONL, 'r', encoding='utf-8') as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue
                try:
                    d = json.loads(line)
                except Exception:
                    continue
                lid = d.get('loc_id')
                if not lid:
                    continue
                if d.get('status') != 'error':
                    attempts[lid] = attempts.get(lid, 0) + 1
                if d.get('status') == 'ok':
                    ok_ids.add(lid)
    except FileNotFoundError:
        pass
    done = set(ok_ids)
    for lid, n in attempts.items():
        if lid not in ok_ids and n >= MAX_RETRIES:
            done.add(lid)
    return done


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--max-seconds', type=float, default=500)
    ap.add_argument('--workers', type=int, default=8)
    args = ap.parse_args()

    cache_load()

    with open(UNIQUE_CSV, encoding='utf-8') as f:
        rows = list(csv.DictReader(f))

    done_ids = load_done_ids()
    todo = [r for r in rows if r['loc_id'] not in done_ids]
    print(f"Total: {len(rows)}  Ya procesados: {len(done_ids)}  Pendientes: {len(todo)}", flush=True)

    if not todo:
        print("COMPLETO: no quedan pendientes.", flush=True)
        return

    start = time.time()
    deadline = start + args.max_seconds
    processed = 0
    out = open(RESULTS_JSONL, 'a', encoding='utf-8')
    it = iter(todo)

    with ThreadPoolExecutor(max_workers=args.workers) as ex:
        futures = {}

        def submit_more():
            while len(futures) < args.workers:
                row = next(it, None)
                if row is None:
                    break
                futures[ex.submit(geocode_one, row)] = row

        submit_more()
        while futures:
            done_set, _ = wait(list(futures.keys()), timeout=35, return_when=FIRST_COMPLETED)
            if not done_set:
                done_set = {f for f in futures if f.done()}
            for fut in done_set:
                row = futures.pop(fut)
                try:
                    res = fut.result()
                except Exception as e:
                    res = {'loc_id': row['loc_id'], 'lat': None, 'lng': None, 'status': 'error', 'error': str(e)[:200]}
                with write_lock:
                    out.write(json.dumps(res, ensure_ascii=False) + '\n')
                    out.flush()
                processed += 1
                if processed % 50 == 0:
                    print(f"  {processed} procesados en esta corrida ({time.time()-start:.0f}s)", flush=True)
            if time.time() < deadline:
                submit_more()
            elif not done_set:
                break

    out.close()
    elapsed = time.time() - start
    remaining = len(todo) - processed
    print(f"Procesados en esta corrida: {processed} en {elapsed:.0f}s", flush=True)
    print(f"Restantes tras esta corrida: {remaining}", flush=True)
    if remaining <= 0:
        print("COMPLETO: no quedan pendientes.", flush=True)


if __name__ == '__main__':
    main()
