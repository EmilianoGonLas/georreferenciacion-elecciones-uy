"""
Baja los lugares (puntos de interés) de Uruguay de Overture Maps (tema places).

Overture reúne lugares de varias fuentes (Meta, Microsoft, Foursquare y
otras), con nombre, categoría y coordenada. Acá se usan solo como fuente
independiente para validar la ubicación de los locales de votación
(scripts/validar_ubicaciones.R): un local cuyo nombre aparece en Overture a
pocos metros del punto que le asignamos queda confirmado. No se usan para
mover ningún punto. Se leen solo los grupos de filas de los parquet cuyo bbox
toca Uruguay (S3 público, sin credenciales).

Salida: data/lugares_overture_uy.csv.gz (nombre, categoria, confianza, lon,
lat, localidad). No se versiona (licencia CDLA-Permissive-2.0 de Overture
places: se puede compartir con el texto de la licencia, pero pesa y se
regenera con este script).

Uso:  python3 scripts/bajar_lugares_overture.py [RELEASE]
      (RELEASE por defecto 2026-11-18.0; las releases viejas Overture las borra)
Requiere: pyarrow, pandas
"""
import os
import sys

import pyarrow as pa
import pyarrow.compute as pc
import pyarrow.fs as pafs
import pyarrow.parquet as pq

RELEASE = sys.argv[1] if len(sys.argv) > 1 else "2026-11-18.0"
BASE = f"overturemaps-us-west-2/release/{RELEASE}/theme=places/type=place/"
X0, X1, Y0, Y1 = -58.5, -53.0, -35.1, -30.0   # Uruguay
SALIDA = os.path.join("data", "lugares_overture_uy.csv.gz")
COLUMNAS = ["names", "basic_category", "confidence", "bbox", "addresses"]


def main():
    s3 = pafs.S3FileSystem(anonymous=True, region="us-west-2")
    archivos = [f.path for f in s3.get_file_info(pafs.FileSelector(BASE)) if f.path.endswith(".parquet")]
    tablas = []
    for f in archivos:
        pf = pq.ParquetFile(f, filesystem=s3)
        md = pf.metadata
        ix = {md.schema.column(i).path: i for i in range(md.num_columns)}
        grupos = []
        for g in range(md.num_row_groups):
            rg = md.row_group(g)
            try:
                st = {n: rg.column(ix[n]).statistics for n in ("bbox.xmin", "bbox.xmax", "bbox.ymin", "bbox.ymax")}
                toca = (st["bbox.xmax"].max >= X0 and st["bbox.xmin"].min <= X1 and
                        st["bbox.ymax"].max >= Y0 and st["bbox.ymin"].min <= Y1)
            except (KeyError, AttributeError):
                toca = True   # sin estadísticas: se lee el grupo y se filtra después
            if toca:
                grupos.append(g)
        if not grupos:
            continue
        t = pf.read_row_groups(grupos, columns=COLUMNAS)
        b = t.column("bbox")
        x, y = pc.struct_field(b, "xmin"), pc.struct_field(b, "ymin")
        dentro = pc.and_(pc.and_(pc.greater_equal(x, X0), pc.less_equal(x, X1)),
                         pc.and_(pc.greater_equal(y, Y0), pc.less_equal(y, Y1)))
        t = t.filter(dentro)
        if not t.num_rows:
            continue
        dir0 = pc.list_element(t.column("addresses"), 0)
        t = pa.table({
            "nombre": pc.struct_field(t.column("names"), "primary"),
            "categoria": t.column("basic_category"),
            "confianza": t.column("confidence"),
            "lon": pc.struct_field(t.column("bbox"), "xmin"),
            "lat": pc.struct_field(t.column("bbox"), "ymin"),
            "localidad": pc.struct_field(dir0, "locality"),
            "pais": pc.struct_field(dir0, "country"),
        })
        tablas.append(t.filter(pc.equal(t.column("pais"), "UY")))
        print(f"{os.path.basename(f)}: {tablas[-1].num_rows} lugares de Uruguay", flush=True)
    df = pa.concat_tables(tablas).drop(["pais"]).to_pandas()
    df = df[df["nombre"].notna()].sort_values(["lat", "lon", "nombre"])
    df["lon"] = df["lon"].round(6)
    df["lat"] = df["lat"].round(6)
    df["confianza"] = df["confianza"].round(3)
    os.makedirs("data", exist_ok=True)
    df.to_csv(SALIDA, index=False, compression="gzip")
    print(f"{len(df)} lugares -> {SALIDA}")


if __name__ == "__main__":
    main()
