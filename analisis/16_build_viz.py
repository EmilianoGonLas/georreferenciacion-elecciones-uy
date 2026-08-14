"""Informe visual: cuarteles y voto a Cabildo Abierto."""
import json
import os

BASE = '/root/georef/militar'
d = json.load(open(os.path.join(BASE, 'viz_militar.json')))
V = json.load(open(os.path.join(BASE, 'viz_verificacion.json')))

CSS = """
:root,.viz-root{color-scheme:light;
  --surface-1:#fcfcfb; --surface-2:#f4f3f0; --line:#e2e1dc;
  --text-primary:#0b0b0b; --text-secondary:#52514e; --text-muted:#7a7975;
  --series-1:#2a78d6; --series-2:#eb6834;
  --s100:#cde2fb; --s200:#9ec5f4; --s300:#6da7ec; --s450:#2a78d6; --s600:#184f95; --s700:#0d366b;
}
@media (prefers-color-scheme:dark){:root:where(:not([data-theme="light"])),
:root:where(:not([data-theme="light"])) .viz-root{color-scheme:dark;
  --surface-1:#1a1a19; --surface-2:#232322; --line:#3a3a37;
  --text-primary:#fff; --text-secondary:#c3c2b7; --text-muted:#96958c;
  --series-1:#3987e5; --series-2:#d95926;
  --s100:#0d366b; --s200:#184f95; --s300:#256abf; --s450:#3987e5; --s600:#86b6ef; --s700:#cde2fb;}}
*{box-sizing:border-box}
body{margin:0;background:var(--surface-1);color:var(--text-primary);
 font:15px/1.55 system-ui,-apple-system,'Segoe UI',sans-serif}
.viz-root{max-width:1120px;margin:0 auto;padding:28px 20px 60px;
 background:var(--surface-1);color:var(--text-primary)}
h1{font-size:25px;margin:0 0 4px;letter-spacing:-.01em}
.sub{color:var(--text-secondary);font-size:14px;margin:0 0 26px}
h2{font-size:17px;margin:40px 0 3px}
.note{color:var(--text-secondary);font-size:13px;margin:0 0 16px;max-width:78ch}
.tiles{display:flex;gap:12px;flex-wrap:wrap;margin:22px 0 6px}
.tile{flex:1;min-width:165px;background:var(--surface-2);border:1px solid var(--line);
 border-radius:9px;padding:13px 15px}
.tile .l{font-size:11px;text-transform:uppercase;letter-spacing:.5px;color:var(--text-muted)}
.tile .v{font-size:26px;font-weight:640;margin-top:3px;letter-spacing:-.02em}
.tile .c{font-size:12px;color:var(--text-secondary);margin-top:2px}
svg{display:block;width:100%;height:auto;overflow:visible}
.grid{stroke:var(--line);stroke-width:1}
.ax{fill:var(--text-muted);font-size:11px}
.axt{fill:var(--text-secondary);font-size:11.5px;font-weight:600}
.lbl{fill:var(--text-primary);font-size:11.5px}
.val{fill:var(--text-secondary);font-size:11px}
.tip{position:fixed;pointer-events:none;background:var(--surface-2);border:1px solid var(--line);
 border-radius:7px;padding:7px 10px;font-size:12px;opacity:0;transition:opacity .1s;
 box-shadow:0 3px 14px rgba(0,0,0,.16);z-index:10;max-width:260px}
.tip b{display:block;margin-bottom:2px}
.lg{display:flex;gap:14px;align-items:center;flex-wrap:wrap;margin:8px 0 2px;
 font-size:12px;color:var(--text-secondary)}
.sw{width:11px;height:11px;border-radius:2px;display:inline-block;margin-right:5px;vertical-align:-1px}
table{border-collapse:collapse;width:100%;font-size:13px;margin-top:12px}
th,td{text-align:right;padding:5px 9px;border-bottom:1px solid var(--line)}
th:first-child,td:first-child{text-align:left}
th{color:var(--text-muted);font-weight:600;font-size:11px;text-transform:uppercase;letter-spacing:.4px}
details{margin-top:16px}summary{cursor:pointer;color:var(--text-secondary);font-size:13px}
.key{background:var(--surface-2);border-left:3px solid var(--series-2);padding:12px 15px;
 border-radius:0 7px 7px 0;margin:16px 0;font-size:14px}
.pt{fill:var(--series-1);opacity:.3}
@media (prefers-color-scheme:dark){:root:where(:not([data-theme="light"])) .pt{opacity:.52}}
.warn{background:var(--surface-2);border-left:3px solid var(--text-muted);padding:12px 15px;
 border-radius:0 7px 7px 0;margin:16px 0;font-size:13.5px;color:var(--text-secondary)}
"""


def esc(s):
    return (str(s).replace('&', '&amp;').replace('<', '&lt;').replace('>', '&gt;'))


# ---------------------------------------------------------------- graficos
def barras_h(items, get_v, get_l, ancho=760, alto_fila=26, dom=None, fmt='{:+.2f}',
             titulo=''):
    """barras horizontales divergentes centradas en cero"""
    n = len(items)
    H = n * alto_fila + 40
    ml, mr = 230, 70
    W = ancho
    vs = [get_v(i) for i in items]
    lim = dom or max(abs(min(vs)), abs(max(vs))) * 1.15
    x0 = ml + (W - ml - mr) * (0 - (-lim)) / (2 * lim)

    def sx(v):
        return ml + (W - ml - mr) * (v - (-lim)) / (2 * lim)

    p = [f'<svg viewBox="0 0 {W} {H}" role="img" aria-label="{esc(titulo)}">']
    p.append(f'<line class="grid" x1="{x0:.1f}" y1="18" x2="{x0:.1f}" y2="{H-22}"/>')
    for k, it in enumerate(items):
        y = 22 + k * alto_fila
        v = get_v(it)
        col = 'var(--series-2)' if v < 0 else 'var(--series-1)'
        xa, xb = (sx(v), x0) if v < 0 else (x0, sx(v))
        p.append(f'<rect x="{xa:.1f}" y="{y:.1f}" width="{max(xb-xa,1):.1f}" '
                 f'height="{alto_fila-9}" fill="{col}" rx="2"/>')
        p.append(f'<text class="lbl" x="{ml-9}" y="{y+alto_fila-13:.1f}" '
                 f'text-anchor="end">{esc(get_l(it))}</text>')
        tx = (xa - 6) if v < 0 else (xb + 6)
        an = 'end' if v < 0 else 'start'
        p.append(f'<text class="val" x="{tx:.1f}" y="{y+alto_fila-13:.1f}" '
                 f'text-anchor="{an}">{fmt.format(v)}</text>')
    p.append(f'<text class="ax" x="{x0:.1f}" y="{H-6}" text-anchor="middle">0</text>')
    p.append('</svg>')
    return ''.join(p)


def barras_v(items, get_v, get_l, get_sub=None, W=760, H=250, fmt='{:+.2f}',
             titulo=''):
    n = len(items)
    mb, mt, ml, mr = 52, 16, 40, 12
    vs = [get_v(i) for i in items]
    lo, hi = min(min(vs), 0), max(max(vs), 0)
    rango = (hi - lo) or 1
    lo -= rango * .12
    hi += rango * .12

    def sy(v):
        return mt + (H - mt - mb) * (hi - v) / (hi - lo)

    bw = (W - ml - mr) / n * .62
    p = [f'<svg viewBox="0 0 {W} {H}" role="img" aria-label="{esc(titulo)}">']
    y0 = sy(0)
    for k in range(5):
        v = lo + (hi - lo) * k / 4
        p.append(f'<line class="grid" x1="{ml}" y1="{sy(v):.1f}" x2="{W-mr}" '
                 f'y2="{sy(v):.1f}" opacity=".5"/>')
        p.append(f'<text class="ax" x="{ml-6}" y="{sy(v)+3:.1f}" '
                 f'text-anchor="end">{v:+.1f}</text>')
    p.append(f'<line class="grid" x1="{ml}" y1="{y0:.1f}" x2="{W-mr}" y2="{y0:.1f}" '
             f'stroke-width="1.4"/>')
    for k, it in enumerate(items):
        cx = ml + (W - ml - mr) * (k + .5) / n
        v = get_v(it)
        col = 'var(--series-2)' if v < 0 else 'var(--series-1)'
        ya, yb = (y0, sy(v)) if v > 0 else (sy(v), y0)
        p.append(f'<rect x="{cx-bw/2:.1f}" y="{min(ya,yb):.1f}" width="{bw:.1f}" '
                 f'height="{abs(yb-ya):.1f}" fill="{col}" rx="2"/>')
        ty = (min(ya, yb) - 5) if v > 0 else (max(ya, yb) + 13)
        p.append(f'<text class="val" x="{cx:.1f}" y="{ty:.1f}" '
                 f'text-anchor="middle">{fmt.format(v)}</text>')
        p.append(f'<text class="axt" x="{cx:.1f}" y="{H-mb+18:.1f}" '
                 f'text-anchor="middle">{esc(get_l(it))}</text>')
        if get_sub:
            p.append(f'<text class="ax" x="{cx:.1f}" y="{H-mb+33:.1f}" '
                     f'text-anchor="middle">{esc(get_sub(it))}</text>')
    p.append('</svg>')
    return ''.join(p)


def histograma(cuentas, bordes, real, W=760, H=250):
    ml, mr, mt, mb = 44, 14, 16, 44
    n = len(cuentas)
    lo, hi = bordes[0], bordes[-1]
    mx = max(cuentas) * 1.12

    def sx(v):
        return ml + (W - ml - mr) * (v - lo) / (hi - lo)

    def sy(v):
        return mt + (H - mt - mb) * (1 - v / mx)

    p = [f'<svg viewBox="0 0 {W} {H}" role="img" aria-label="placebo espacial">']
    for k in range(4):
        v = mx * k / 3
        p.append(f'<line class="grid" x1="{ml}" y1="{sy(v):.1f}" x2="{W-mr}" '
                 f'y2="{sy(v):.1f}" opacity=".5"/>')
        p.append(f'<text class="ax" x="{ml-6}" y="{sy(v)+3:.1f}" '
                 f'text-anchor="end">{int(v)}</text>')
    for i, c in enumerate(cuentas):
        xa, xb = sx(bordes[i]), sx(bordes[i + 1])
        p.append(f'<rect x="{xa:.1f}" y="{sy(c):.1f}" width="{max(xb-xa-1,1):.1f}" '
                 f'height="{sy(0)-sy(c):.1f}" fill="var(--s300)" rx="1"/>')
    xr = sx(real)
    p.append(f'<line x1="{xr:.1f}" y1="{mt-4}" x2="{xr:.1f}" y2="{sy(0):.1f}" '
             f'stroke="var(--series-2)" stroke-width="2.5"/>')
    p.append(f'<text x="{xr+7:.1f}" y="{mt+10:.1f}" fill="var(--series-2)" '
             f'font-size="12" font-weight="600">coeficiente real {real:+.2f}</text>')
    for v in (-2, -1, 0, 1):
        p.append(f'<text class="ax" x="{sx(v):.1f}" y="{H-mb+18:.1f}" '
                 f'text-anchor="middle">{v:+d}</text>')
    p.append(f'<text class="axt" x="{(ml+W-mr)/2:.1f}" y="{H-mb+35:.1f}" '
             f'text-anchor="middle">coeficiente obtenido con cuarteles ficticios</text>')
    p.append('</svg>')
    return ''.join(p)


def scatter(pts, W=760, H=380):
    ml, mr, mt, mb = 46, 14, 16, 42
    xs = [p['x'] for p in pts]
    ys = [p['y'] for p in pts]
    xhi = 60
    ylo, yhi = -14, 20

    def sx(v):
        import math
        return ml + (W - ml - mr) * math.log1p(v) / math.log1p(xhi)

    def sy(v):
        return mt + (H - mt - mb) * (yhi - v) / (yhi - ylo)

    p = [f'<svg viewBox="0 0 {W} {H}" role="img" aria-label="dispersion">']
    for v in (-10, -5, 0, 5, 10, 15, 20):
        p.append(f'<line class="grid" x1="{ml}" y1="{sy(v):.1f}" x2="{W-mr}" '
                 f'y2="{sy(v):.1f}" opacity="{".9" if v==0 else ".45"}"/>')
        p.append(f'<text class="ax" x="{ml-6}" y="{sy(v)+3:.1f}" '
                 f'text-anchor="end">{v:+d}</text>')
    for v in (0, 1, 2, 5, 10, 20, 40, 60):
        p.append(f'<text class="ax" x="{sx(v):.1f}" y="{H-mb+16:.1f}" '
                 f'text-anchor="middle">{v}</text>')
    p.append(f'<text class="axt" x="{(ml+W-mr)/2:.1f}" y="{H-mb+33:.1f}" '
             f'text-anchor="middle">km al predio militar mas cercano (escala log)</text>')
    for q in pts:
        r = max(1.6, min(6.5, (q['h'] / 900) ** .55))
        p.append(f'<circle cx="{sx(q["x"]):.1f}" cy="{sy(max(min(q["y"],yhi),ylo)):.1f}" '
                 f'r="{r:.1f}" class="pt" '
                 f'data-n="{esc(q["n"])}" data-l="{esc(q["l"])}" data-d="{esc(q["d"])}" '
                 f'data-c="{q["c"]}" data-x="{q["x"]}" data-y="{q["y"]}"/>')
    p.append('</svg>')
    return ''.join(p)


# ---------------------------------------------------------------- armado
m = d['meta']
tr = d['tramos']
inst = d['instituciones']
lem = d['lemas']
tmp = d['temporal']
fz = d['fuerzas']
dep = d['deptos']
lb = d['lb']

neg = sum(1 for x in dep if x['coef'] < 0)
negsig = sum(1 for x in dep if x['coef'] < 0 and x['p'] < .05)
cerca = tr[0]['ca_dm']
lejos = tr[-1]['ca_dm']

filas_dep = ''.join(
    f'<tr><td>{esc(x["depto"])}</td><td>{x["n"]}</td><td>{x["coef"]:+.2f}</td>'
    f'<td>{x["p"]:.3f}</td></tr>' for x in dep)

filas_tr = ''.join(
    f'<tr><td>{esc(x["tramo"])} km</td><td>{x["n"]:,}</td><td>{x["hab"]:,}</td>'
    f'<td>{x["ca"]:.1f}%</td><td>{x["ca_dm"]:+.2f}</td><td>{x["pn"]:.1f}%</td>'
    f'<td>{x["fa"]:.1f}%</td></tr>'.replace(',', '.') for x in tr)

HTML = f"""<!DOCTYPE html>
<html lang="es"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Cuarteles y voto a Cabildo Abierto</title>
<style>{CSS}</style></head><body><div class="viz-root">

<h1>El voto a Cabildo Abierto se ordena alrededor de los cuarteles</h1>
<p class="sub">{m['n_locales']:,} locales de votacion · elecciones nacionales 2014, 2019 y 2024 ·
{m['n_sitios']} predios militares</p>

<p class="note">El analisis anterior busco el voto a Cabildo Abierto donde habia mas
delito y no lo encontro. Esta es la hipotesis alternativa: que el voto de 2019 no
siguiera al delito sino a la institucion de la que salio el partido. Se mide la
distancia de cada local de votacion al predio militar mas cercano y se compara con
el porcentaje que obtuvo cada lema en ese local.</p>

<div class="tiles">
  <div class="tile"><div class="l">CA 2019</div><div class="v">{m['ca19']:.1f}%</div>
    <div class="c">promedio de los locales analizados</div></div>
  <div class="tile"><div class="l">A menos de 1 km</div>
    <div class="v">{cerca:+.1f} pp</div>
    <div class="c">sobre la media de su departamento</div></div>
  <div class="tile"><div class="l">A mas de 25 km</div>
    <div class="v">{lejos:+.1f} pp</div>
    <div class="c">sobre la media de su departamento</div></div>
  <div class="tile"><div class="l">Departamentos</div>
    <div class="v">{neg} de {len(dep)}</div>
    <div class="c">con el mismo signo; {negsig} significativos</div></div>
</div>

<h2>1. Cuanto mas cerca del cuartel, mas Cabildo Abierto</h2>
<p class="note">Cada barra es un tramo de distancia. El valor es la diferencia en
puntos porcentuales respecto del promedio del propio departamento, de modo que no
compara Cerro Largo con Montevideo sino cada local con su entorno. Ponderado por
habilitados.</p>
{barras_v(tr, lambda x: x['ca_dm'], lambda x: x['tramo'] + ' km',
          lambda x: f"{x['n']:,} loc.".replace(',', '.'),
          titulo='CA por tramo de distancia')}

<div class="key">La brecha entre el primer tramo y el ultimo es de
{cerca-lejos:.1f} puntos sobre una media nacional de {m['ca19']:.1f}%: cerca de un
tercio del tamano del partido.</div>

<h2>2. Local por local</h2>
<p class="note">Cada circulo es un local de votacion; el tamano es la cantidad de
habilitados. El eje vertical vuelve a ser la desviacion respecto del promedio
departamental. Pasar el mouse muestra el local.</p>
{scatter(d['scatter'])}

<h2>3. ¿Es el cuartel, o es simplemente estar cerca del centro?</h2>
<p class="note">Los cuarteles estan en las capitales departamentales, y ahi tambien
estan la comisaria, el hospital, los bomberos y el juzgado. Si la distancia al
cuartel no midiera mas que lejania del centro poblado, cualquiera de esas otras
instituciones deberia dar lo mismo. Se corre la misma regresion —efecto fijo de
departamento, urbanidad y distancia a la capital departamental— cambiando solo el
tipo de institucion.</p>
{barras_h(inst, lambda x: x['coef'], lambda x: x['inst'],
          fmt='{:+.2f}', titulo='coeficiente por institucion')}
<p class="note">Coeficiente sobre el logaritmo de la distancia: cuanto mas negativo,
mas sube el voto a CA al acercarse. El cuartel esta un orden de magnitud por encima
de las demas; hospital y comisaria van incluso en sentido contrario. Con las cinco
distancias juntas en la misma regresion, el cuartel conserva
{[i for i in inst if i['inst']=='Cuartel'][0]['coef']:+.2f} y ninguna otra pasa de
±0,9.</p>

<h2>4. ¿Es de Cabildo Abierto, o de la derecha en general?</h2>
<p class="note">La misma especificacion, cambiando el lema. A la derecha de cada
barra, el coeficiente expresado como porcentaje del tamano del propio lema, que es
la forma de comparar un partido de 11% con uno de 39%.</p>
{barras_h(lem, lambda x: x['coef'], lambda x: x['lema'], fmt='{:+.2f}',
          titulo='coeficiente por lema')}
<table><tr><th>Lema</th><th>% del lema</th><th>Coef.</th><th>EE</th><th>p</th>
<th>Rel. al nivel</th></tr>
{''.join(f'<tr><td>{esc(x["lema"])}</td><td>{x["media"]:.1f}%</td>'
         f'<td>{x["coef"]:+.2f}</td><td>{x["se"]:.2f}</td>'
         f'<td>{x["p"]:.3f}</td><td>{x["rel"]:+.0f}%</td></tr>' for x in lem)}
</table>
<p class="note">Cerca de un cuartel sube Cabildo Abierto y bajan el Partido Nacional
y el Partido Colorado; el Frente Amplio casi no se mueve. Es decir: donde hay
cuartel, CA no le saco votos a la izquierda sino a los partidos tradicionales de su
propio bloque.</p>

<h2>5. La prueba mas dura: 2014, cuando Cabildo Abierto no existia</h2>
<p class="note">Si la cercania al cuartel midiera "zona conservadora" y no algo
propio de CA, la derecha tradicional de 2014 ya deberia mostrar el mismo gradiente.
No lo muestra.</p>
{barras_h(tmp, lambda x: x['coef'], lambda x: x['k'], fmt='{:+.2f}',
          titulo='placebo temporal')}
<table><tr><th></th><th>% del lema</th><th>Coef.</th><th>EE</th><th>p</th></tr>
{''.join(f'<tr><td>{esc(x["k"])}</td><td>{x["media"]:.1f}%</td>'
         f'<td>{x["coef"]:+.2f}</td><td>{x["se"]:.2f}</td><td>{x["p"]:.3f}</td></tr>'
         for x in tmp)}
</table>
<p class="note">En 2024 CA cae de {m['ca19']:.1f}% a {m['ca24']:.1f}% y el
coeficiente cae en la misma proporcion: el gradiente sobrevive intacto en terminos
relativos. El partido perdio votos en todas partes por igual y conservo su forma
territorial.</p>

<h2>6. Ejercito, no las otras fuerzas</h2>
<p class="note">Cabildo Abierto nace de un comandante en jefe del Ejercito. Separando
los predios por fuerza, el efecto esta casi todo del lado del Ejercito, y cuando
compiten en la misma regresion la Armada y la Fuerza Aerea se desvanecen.</p>
{barras_h(fz, lambda x: x['coef'], lambda x: x['k'], fmt='{:+.2f}',
          titulo='por fuerza')}

<h2>7. No es un solo departamento</h2>
<p class="note">Regresion separada dentro de cada departamento. Si el resultado
nacional dependiera de Cerro Largo o de Montevideo, seria un artefacto.</p>
<table><tr><th>Departamento</th><th>Locales</th><th>Coef. cuartel</th><th>p</th></tr>
{filas_dep}</table>
<p class="note">{neg} de {len(dep)} departamentos tienen el mismo signo y {negsig}
alcanzan significacion al 5%.</p>

<h2>8. Lo que podria tumbar el resultado</h2>
<p class="note">Dos amenazas serias. La primera es estadistica: los locales de una
misma ciudad no son observaciones independientes, y si no se corrige, el error
estandar sale demasiado chico y cualquier cosa parece significativa. La segunda es
geometrica: en un pais con la poblacion concentrada en pocas ciudades, la distancia
a <em>cualquier</em> conjunto de 63 puntos urbanos podria producir un gradiente.</p>

<table><tr><th>Error estandar del coeficiente {V['coef']:+.2f}</th><th>EE</th><th>p</th></tr>
{''.join(f'<tr><td>{esc(x["k"])}</td><td>{x["ee"]:.3f}</td>'
         f'<td>{"&lt; 0,0001" if x["p"] < 1e-4 else format(x["p"], ".4f")}</td></tr>'
         for x in V['cluster'])}
</table>
<p class="note">Agrupar por localidad multiplica el error estandar por 4,5 —el
riesgo era real— y aun asi el coeficiente queda a mas de cinco errores estandar de
cero. Los errores estandar de las tablas anteriores son los clasicos; los de esta
seccion son los agrupados, que son los que hay que mirar.</p>

<p class="note" style="margin-top:20px"><b>Especificaciones alternativas</b>, todas
con error estandar agrupado por localidad:</p>
<table><tr><th>Especificación</th><th>Coef.</th><th>EE agrup.</th><th>p</th></tr>
{''.join(f'<tr><td>{esc(x["k"])}</td><td>{x["coef"]:+.2f}</td>'
         f'<td>{x["ee"]:.3f}</td>'
         f'<td>{"&lt; 0,0001" if x["p"]<1e-4 else format(x["p"], ".4f")}</td></tr>'
         for x in V['alt'])}
</table>
<p class="note">La mas exigente es la segunda: con efecto fijo de <em>localidad</em>
el modelo solo usa la variacion entre locales de un mismo pueblo o barrio, y el
coeficiente baja pero no desaparece. Expresado como salto discreto, estar a menos
de 2 km de un cuartel vale {V['dummy2km']['coef']:+.2f} pp de Cabildo Abierto
(ee {V['dummy2km']['ee']:.2f}, p = {V['dummy2km']['p']:.4f}).</p>

<h3 style="font-size:15px;margin:26px 0 3px">Placebo espacial</h3>
<p class="note">Se sortean {m['n_sitios']} locales de votacion al azar y se los trata
como si fueran cuarteles; se recalcula la distancia y el coeficiente.
{V['placebo']['n']} veces. Esto responde exactamente a la objecion geometrica: si el
resultado viniera de la forma del pais y no de los cuarteles, los puntos falsos
darian lo mismo.</p>
{histograma(V['placebo']['hist'], V['placebo']['bordes'], V['coef'])}
<div class="key">Ninguno de los {V['placebo']['n']} sorteos llego al coeficiente
real. La distribucion nula esta centrada en {V['placebo']['media']:+.2f} con desvio
{V['placebo']['de']:.2f}; el coeficiente real esta a
{abs(V['placebo']['sd']):.1f} desvios (p empirico = {V['placebo']['p_emp']:.4f}). El
cuartel mas negativo entre los falsos llega a {V['placebo']['min']:+.2f}, muy lejos
de {V['coef']:+.2f}.</div>

<h2>9. El nivel individual: Latinobarometro 2024</h2>
<p class="note">El mecanismo de "me robaron, entonces voto mano dura" tendria que
verse en las personas, no solo en el territorio. La encuesta de Latinobarometro
2024 en Uruguay (n={lb['n']:,}) permite mirarlo directo.</p>
<div class="tiles">
  <div class="tile"><div class="l">Victima en 12 meses</div>
    <div class="v">{lb['victima']:.0f}%</div><div class="c">de los encuestados</div></div>
  <div class="tile"><div class="l">Cree que el delito subio</div>
    <div class="v">{lb['cree_aumento']:.0f}%</div><div class="c">percepcion</div></div>
  <div class="tile"><div class="l">Delito = problema #1</div>
    <div class="v">{lb['saliencia']:.0f}%</div><div class="c">del pais</div></div>
</div>
<p class="note" style="margin-top:18px">La cadena teorica tiene tres eslabones y el
ultimo se rompe:</p>
<table><tr><th>Eslabon</th><th>Si</th><th>No</th><th>Diferencia</th></tr>
<tr><td>Ser victima sube el punitivismo (escala 1-10)</td>
  <td>{lb['punit_vict_si']:.2f}</td><td>{lb['punit_vict_no']:.2f}</td>
  <td>{lb['punit_vict_si']-lb['punit_vict_no']:+.2f}</td></tr>
<tr><td>Votar a la derecha va con mas punitivismo</td>
  <td>{lb['punit_der']:.2f}</td><td>{lb['punit_izq']:.2f}</td>
  <td>{lb['punit_der']-lb['punit_izq']:+.2f}</td></tr>
<tr><td>Ser victima lleva a votar a la derecha (% derecha)</td>
  <td>{lb['der_si_victima']:.0f}%</td><td>{lb['der_no_victima']:.0f}%</td>
  <td>{lb['der_si_victima']-lb['der_no_victima']:+.0f} pp</td></tr>
<tr><td>Poner el delito como problema #1, si (% derecha)</td>
  <td>{lb['der_si_saliencia']:.0f}%</td><td>{lb['der_no_saliencia']:.0f}%</td>
  <td>{lb['der_si_saliencia']-lb['der_no_saliencia']:+.0f} pp</td></tr>
</table>
<p class="note">Haber sido victima empuja el punitivismo, y el punitivismo va con el
voto de derecha. Pero el paso directo de victima a voto de derecha es
<em>negativo</em>: las victimas votan menos a la derecha, porque la victimizacion se
concentra en Montevideo y en los sectores de menores ingresos, que son de voto de
izquierda. Lo que si va con la derecha es <em>priorizar</em> el delito como problema
del pais, que es una posicion politica antes que una experiencia. El trabajo de
campo es de agosto a octubre de 2024, con la coalicion de derecha en el gobierno,
asi que "creer que el delito aumento" era ademas una posicion opositora.</p>

<div class="key">Los dos analisis apuntan al mismo lado. El delito, ni como tasa
territorial ni como experiencia personal, explica el voto a Cabildo Abierto. La
geografia militar si.</div>

<h2>10. Como leerlo, y como no</h2>
<div class="warn">
<p style="margin:0 0 8px"><b>Es una asociacion ecologica.</b> Mide areas, no
personas. Dice que los locales proximos a un cuartel votaron mas a CA, no que los
militares y sus familias hayan votado a CA. Podrian ser sus vecinos, o algo mas del
barrio que no esta en el modelo.</p>
<p style="margin:0 0 8px"><b>Lo que si descarta.</b> Que sea centralidad urbana
—cuatro instituciones publicas usadas como placebo no reproducen el patron—, que sea
"zona de derecha" —en 2014 el gradiente no existe— y que sea un departamento
puntual.</p>
<p style="margin:0"><b>La capa de predios es de OpenStreetMap</b> y no esta completa:
cubre 21 de las 32 localidades del despliegue territorial oficial del Ejercito.
Agregando el centroide de las localidades faltantes el coeficiente de CA pasa de
-2,15 a -1,68 y sigue siendo el mas grande y el unico especifico. La falta de
cobertura atenua el efecto, no lo fabrica.</p>
</div>

<details><summary>Detalle por tramo de distancia</summary>
<table><tr><th>Tramo</th><th>Locales</th><th>Habilitados</th><th>CA</th>
<th>CA vs dpto.</th><th>PN</th><th>FA</th></tr>{filas_tr}</table>
</details>

<p class="note" style="margin-top:34px">Fuentes: Corte Electoral (planes circuitales y
escrutinio 2014, 2019 y 2024), IDE Uruguay (geocodificacion de los locales),
OpenStreetMap (predios militares y placebos), Ejercito Nacional (despliegue
territorial), Latinobarometro 2024.</p>

</div>
<div class="tip" id="tip"></div>
<script>
const tip=document.getElementById('tip');
document.querySelectorAll('circle[data-n]').forEach(c=>{{
  c.addEventListener('mousemove',e=>{{
    tip.innerHTML='<b>'+c.dataset.n+'</b>'+c.dataset.l+' · '+c.dataset.d+
      '<br>'+(+c.dataset.x).toFixed(1)+' km del cuartel<br>CA '+c.dataset.c+
      '% ('+(c.dataset.y>0?'+':'')+(+c.dataset.y).toFixed(1)+' pp vs dpto.)';
    tip.style.opacity=1;
    tip.style.left=Math.min(e.clientX+14,innerWidth-270)+'px';
    tip.style.top=(e.clientY+16)+'px';
  }});
  c.addEventListener('mouseleave',()=>tip.style.opacity=0);
}});
</script>
</body></html>"""

out = os.path.join(BASE, 'cabildo_abierto_cuarteles.html')
open(out, 'w', encoding='utf-8').write(HTML)
print('escrito', out, len(HTML), 'bytes')
