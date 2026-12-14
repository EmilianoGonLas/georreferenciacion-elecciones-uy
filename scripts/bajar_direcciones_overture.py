"""
Baja los puntos de dirección de Uruguay de Overture Maps (tema addresses).

Overture redistribuye los padrones de direcciones de las 19 intendencias
(fuentes "uy/<depto>/regionwide"): 1,05 millones de puntos con calle, número
de puerta y coordenada. Se leen solo los grupos de filas de los parquet cuyo
bbox toca Uruguay (S3 público, sin credenciales).

Salida: raw/direcciones_overture_uy.csv (dep, street, numero, lon, lat).
Después: Rscript scripts/localidad_direcciones.R (agrega la localidad censal y
escribe data/direcciones_padron_uy.csv.gz).

Uso:  python3 scripts/bajar_direcciones_overture.py [RELEASE]
      (RELEASE por defecto 2026-11-18.0; las releases viejas Overture las borra)
Requiere: pyarrow, pandas
"""
import collections
import os
import sys

import pandas as pd
import pyarrow as pa
import pyarrow.compute as pc
import pyarrow.fs as pafs
import pyarrow.parquet as pq

RELEASE = sys.argv[1] if len(sys.argv) > 1 else "2026-11-18.0"
BASE = f"overturemaps-us-west-2/release/{RELEASE}/theme=addresses/type=address/"
X0, X1, Y0, Y1 = -58.5, -53.0, -35.1, -30.0   # Uruguay
SALIDA = os.path.join("raw", "direcciones_overture_uy.csv")


def main():
    s3 = pafs.S3FileSystem(anonymous=True, region="us-west-2")
    archivos = [f.path for f in s3.get_file_info(pafs.FileSelector(BASE)) if f.path.endswith(".parquet")]
    grupos = collections.defaultdict(list)
    for f in archivos:
        md = pq.ParquetFile(f, filesystem=s3).metadata
        ix = {md.schema.column(i).path: i for i in range(md.num_columns)}
        for rg in range(md.num_row_groups):
            r = md.row_group(rg)
            try:
                xmin, xmax = r.column(ix["bbox.xmin"]).statistics.min, r.column(ix["bbox.xmax"]).statistics.max
                ymin, ymax = r.column(ix["bbox.ymin"]).statistics.min, r.column(ix["bbox.ymax"]).statistics.max
            except Exception:
                continue
            if xmax >= X0 and xmin <= X1 and ymax >= Y0 and ymin <= Y1:
                grupos[f].append(rg)
    print(sum(len(v) for v in grupos.values()), "grupos de filas tocan Uruguay")

    tablas = []
    for f, rgs in grupos.items():
        t = pq.ParquetFile(f, filesystem=s3).read_row_groups(rgs, columns=["country", "street", "number", "sources", "bbox"])
        tablas.append(t.filter(pc.equal(t.column("country"), "UY")))
    t = pa.concat_tables(tablas)
    fuente = pc.struct_field(pc.list_element(t.column("sources"), 0), "dataset")
    b = t.column("bbox")
    d = pd.DataFrame({
        "dataset": fuente.to_pandas(),
        "street": t.column("street").to_pandas(),
        "number": t.column("number").to_pandas(),
        "lon": pc.struct_field(b, "xmin").to_pandas(),
        "lat": pc.struct_field(b, "ymin").to_pandas(),
    })
    d["dep"] = d["dataset"].str.split("/").str[1].str.upper()   # uy/mo/regionwide -> MO
    d["numero"] = pd.to_numeric(d["number"].astype(str).str.extract(r"^\s*(\d+)")[0], errors="coerce").astype("Int64")
    d = d.dropna(subset=["street"])
    print(d["dataset"].value_counts().to_string())
    os.makedirs("raw", exist_ok=True)
    d[["dep", "street", "numero", "lon", "lat"]].to_csv(SALIDA, index=False, float_format="%.6f")
    print(len(d), "puntos ->", SALIDA)


if __name__ == "__main__":
    main()
