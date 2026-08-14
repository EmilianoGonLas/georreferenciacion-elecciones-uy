import pandas as pd
import re
import hashlib

DEPT_MAP = {
    'MO': 'MONTEVIDEO', 'CA': 'CANELONES', 'MA': 'MALDONADO', 'RO': 'ROCHA',
    'TT': 'TREINTA Y TRES', 'CL': 'CERRO LARGO', 'RV': 'RIVERA', 'AR': 'ARTIGAS',
    'SA': 'SALTO', 'PA': 'PAYSANDU', 'RN': 'RIO NEGRO', 'SO': 'SORIANO',
    'CO': 'COLONIA', 'SJ': 'SAN JOSE', 'FS': 'FLORES', 'FD': 'FLORIDA',
    'DU': 'DURAZNO', 'LA': 'LAVALLEJA', 'TA': 'TACUAREMBO',
}

def parse_local(local_text):
    t = str(local_text).strip()
    if '-' in t:
        idx = t.rfind('-')
        nombre = t[:idx].strip(' -')
        direccion = t[idx+1:].strip(' -')
    else:
        nombre = t
        direccion = ''
    return nombre, direccion

def clean_dir(direccion):
    d = direccion
    d = re.sub(r'\bN[ºo°]\.?\s*', '', d)  # remove "Nº" "N°" "No." noise inside direccion
    d = re.sub(r'\s+', ' ', d).strip()
    return d

def main():
    df = pd.read_csv('/root/georef/padron_clean.csv', dtype=str)
    df.columns = [c.strip() for c in df.columns]
    df['DepartamentoFull'] = df['Departamento'].map(DEPT_MAP)

    uniq = df[['Departamento', 'DepartamentoFull', 'Localidad', 'Local']].drop_duplicates().reset_index(drop=True)
    nombres, direcciones, dirs_clean = [], [], []
    for loc in uniq['Local']:
        n, d = parse_local(loc)
        nombres.append(n)
        direcciones.append(d)
        dirs_clean.append(clean_dir(d))
    uniq['nombre'] = nombres
    uniq['direccion_raw'] = direcciones
    uniq['direccion_clean'] = dirs_clean

    def mkid(row):
        key = f"{row['Departamento']}|{row['Localidad']}|{row['Local']}"
        return hashlib.md5(key.encode('utf-8')).hexdigest()[:12]
    uniq['loc_id'] = uniq.apply(mkid, axis=1)

    uniq = uniq[['loc_id', 'Departamento', 'DepartamentoFull', 'Localidad', 'Local', 'nombre', 'direccion_raw', 'direccion_clean']]
    uniq.to_csv('/root/georef/unique_locations.csv', index=False)
    print('Total unique locations:', len(uniq))
    print('Total rows original:', len(df))

if __name__ == '__main__':
    main()
