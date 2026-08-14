"""Genera el informe visual de Cabildo Abierto 2019 vs criminalidad previa."""
import json, os

BASE = '/root/georef/crimen'
d = json.load(open(os.path.join(BASE, 'out', 'viz_data.json')))

HTML = """<!DOCTYPE html>
<html lang="es"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Cabildo Abierto 2019 y criminalidad previa</title>
<style>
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
h2{font-size:17px;margin:38px 0 3px}
.note{color:var(--text-secondary);font-size:13px;margin:0 0 16px;max-width:76ch}
.tiles{display:flex;gap:12px;flex-wrap:wrap;margin:22px 0 6px}
.tile{flex:1;min-width:170px;background:var(--surface-2);border:1px solid var(--line);
 border-radius:9px;padding:13px 15px}
.tile .l{font-size:11px;text-transform:uppercase;letter-spacing:.5px;color:var(--text-muted)}
.tile .v{font-size:27px;font-weight:640;margin-top:3px;letter-spacing:-.02em}
.tile .c{font-size:12px;color:var(--text-secondary);margin-top:2px}
svg{display:block;width:100%;height:auto;overflow:visible}
.grid{stroke:var(--line);stroke-width:1}
.ax{fill:var(--text-muted);font-size:11px}
.axt{fill:var(--text-secondary);font-size:11.5px;font-weight:600}
.bar{fill:var(--series-1)}
.lbl{fill:var(--text-primary);font-size:11.5px}
.val{fill:var(--text-secondary);font-size:11px}
.tip{position:fixed;pointer-events:none;background:var(--surface-2);border:1px solid var(--line);
 border-radius:7px;padding:7px 10px;font-size:12px;opacity:0;transition:opacity .1s;
 box-shadow:0 3px 14px rgba(0,0,0,.16);z-index:10;max-width:250px}
.tip b{display:block;margin-bottom:2px}
.lg{display:flex;gap:14px;align-items:center;flex-wrap:wrap;margin:8px 0 2px;
 font-size:12px;color:var(--text-secondary)}
.sw{width:11px;height:11px;border-radius:2px;display:inline-block;margin-right:5px;vertical-align:-1px}
table{border-collapse:collapse;width:100%;font-size:13px;margin-top:12px}
th,td{text-align:right;padding:5px 9px;border-bottom:1px solid var(--line)}
th:first-child,td:first-child{text-align:left}
th{color:var(--text-muted);font-weight:600;font-size:11px;text-transform:uppercase;letter-spacing:.4px}
details{margin-top:14px}summary{cursor:pointer;color:var(--text-secondary);font-size:13px}
.key{background:var(--surface-2);border-left:3px solid var(--series-2);padding:12px 15px;
 border-radius:0 7px 7px 0;margin:16px 0;font-size:14px}
</style></head><body><div class="viz-root">

<h1>¿Votó Cabildo Abierto donde había más delito?</h1>
<p class="sub">Elección nacional 2019 · voto por local de votación cruzado con denuncias
en los 12 meses previos, por seccional policial</p>

<div class="tiles">
  <div class="tile"><div class="l">CA nacional 2019</div><div class="v">__NAC__%</div>
    <div class="c">sobre votos válidos</div></div>
  <div class="tile"><div class="l">Máximo departamental</div><div class="v" style="color:var(--series-1)">Rivera 24,5%</div>
    <div class="c">tasa de delito violento: 8,6‰</div></div>
  <div class="tile"><div class="l">Mínimo relevante</div><div class="v" style="color:var(--series-2)">Montevideo 8,4%</div>
    <div class="c">tasa de delito violento: 27,0‰</div></div>
  <div class="tile"><div class="l">Correlación delito–CA</div><div class="v">−0,17</div>
    <div class="c">ponderada por habilitados · n=258</div></div>
</div>

<h2>Dónde votó Cabildo Abierto</h2>
<p class="note">Cada punto es un local de votación (__NLOC__ locales). El color es el
porcentaje de CA sobre votos válidos; el tamaño, la cantidad de habilitados.
El patrón es nítido: la franja norte y este —Rivera, Cerro Largo, Treinta y Tres,
Artigas, Tacuarembó— contra un área metropolitana pálida.</p>
<div class="lg"><span>% de CA:</span>
  <span><i class="sw" style="background:var(--s100)"></i>0–8</span>
  <span><i class="sw" style="background:var(--s200)"></i>8–12</span>
  <span><i class="sw" style="background:var(--s300)"></i>12–16</span>
  <span><i class="sw" style="background:var(--s450)"></i>16–20</span>
  <span><i class="sw" style="background:var(--s600)"></i>20–25</span>
  <span><i class="sw" style="background:var(--s700)"></i>25+</span>
</div>
<svg id="mapa" viewBox="0 0 900 620" role="img"
  aria-label="Mapa de locales de votación coloreados por porcentaje de Cabildo Abierto en 2019"></svg>

<h2>Por departamento: voto a CA y delito violento previo</h2>
<p class="note">Dos escalas distintas, dos gráficos separados, mismo orden de
departamentos. Si la hipótesis de la mano dura funcionara a este nivel, las dos
columnas deberían acompañarse. Se ordenan por voto a CA.</p>
<svg id="deps" viewBox="0 0 900 470" role="img"
  aria-label="Barras de porcentaje de Cabildo Abierto y tasa de delito violento por departamento"></svg>

<h2>Seccional por seccional</h2>
<p class="note">Cada burbuja es una seccional policial, su tamaño es la cantidad
de habilitados. Se muestran las __NSEC__ seccionales con al menos 1.000 habilitados:
por debajo de eso la tasa se vuelve inestable —una seccional de Minas con 13
habilitados marca 1.538‰— aunque excluirlas no cambia la correlación (−0,12 con
todas, −0,13 con el filtro). Si el delito empujara el voto a CA, la nube subiría
hacia la derecha. No lo hace.</p>
<svg id="disp" viewBox="0 0 900 430" role="img"
  aria-label="Dispersión de tasa de delito violento contra porcentaje de Cabildo Abierto por seccional"></svg>

<div class="key"><b>Lectura.</b> Cabildo Abierto rindió mejor donde el delito
registrado es <em>más bajo</em>, no más alto. En niveles la relación aparece
invertida por composición socioeconómica —el delito se concentra en la periferia
urbana pobre, que vota más al Frente Amplio— y al mirar cambio contra cambio la
relación se desvanece (r ≈ −0,01). El voto a CA en 2019 se parece más a un
fenómeno del interior norte y fronterizo que a una respuesta a la exposición
directa al delito.</div>

<details><summary>Ver tabla de datos por departamento</summary>
<table><thead><tr><th>Departamento</th><th>% CA 2019</th>
<th>Delito violento (‰ habilitados)</th><th>Habilitados</th></tr></thead>
<tbody>__TABLA__</tbody></table></details>

<div class="tip" id="tip"></div>
</div>
<script>
const DEP=__DEP__, PTS=__PTS__, SC=__SC__;
const tip=document.getElementById('tip');
const fm=(v,d=1)=>v.toLocaleString('es-UY',{minimumFractionDigits:d,maximumFractionDigits:d});
function show(e,html){tip.innerHTML=html;tip.style.opacity=1;
  let x=e.clientX+14,y=e.clientY+14;
  if(x+250>innerWidth)x=e.clientX-262; if(y+90>innerHeight)y=e.clientY-90;
  tip.style.left=x+'px';tip.style.top=y+'px';}
function hide(){tip.style.opacity=0}
const NS='http://www.w3.org/2000/svg';
const el=(n,a={})=>{const e=document.createElementNS(NS,n);
  for(const k in a)e.setAttribute(k,a[k]);return e};

/* ---------- mapa ---------- */
(function(){
  const s=document.getElementById('mapa'),W=900,H=620,P=18;
  const xs=PTS.map(p=>p.x),ys=PTS.map(p=>p.y);
  const x0=Math.min(...xs),x1=Math.max(...xs),y0=Math.min(...ys),y1=Math.max(...ys);
  const lat=(y0+y1)/2, kx=Math.cos(lat*Math.PI/180);
  const sc=Math.min((W-2*P)/((x1-x0)*kx),(H-2*P)/(y1-y0));
  const ox=(W-(x1-x0)*kx*sc)/2, oy=(H-(y1-y0)*sc)/2;
  const px=p=>ox+(p.x-x0)*kx*sc, py=p=>oy+(y1-p.y)*sc;
  const col=v=>v<8?'var(--s100)':v<12?'var(--s200)':v<16?'var(--s300)':v<20?'var(--s450)':v<25?'var(--s600)':'var(--s700)';
  const hm=Math.max(...PTS.map(p=>p.h));
  [...PTS].sort((a,b)=>a.v-b.v).forEach(p=>{
    const c=el('circle',{cx:px(p).toFixed(1),cy:py(p).toFixed(1),
      r:(2.2+3.9*Math.sqrt(p.h/hm)).toFixed(2),fill:col(p.v),
      stroke:'var(--surface-1)','stroke-width':.5,'fill-opacity':.9});
    c.addEventListener('mousemove',e=>show(e,
      `<b>${p.n}</b>${p.d}<br>Cabildo Abierto: <b>${fm(p.v)}%</b><br>Habilitados: ${p.h.toLocaleString('es-UY')}`));
    c.addEventListener('mouseleave',hide); s.appendChild(c);
  });
})();

/* ---------- barras por departamento ---------- */
(function(){
  const s=document.getElementById('deps'),W=900,H=470;
  const L=118,gap=64,cw=(W-L-gap-30)/2,top=34,bh=18,step=(H-top-26)/DEP.length;
  const mca=Math.max(...DEP.map(d=>d.ca)), mv=Math.max(...DEP.map(d=>d.viol));
  s.appendChild(Object.assign(el('text',{x:L,y:18,class:'axt'}),{textContent:'% voto a Cabildo Abierto 2019'}));
  s.appendChild(Object.assign(el('text',{x:L+cw+gap,y:18,class:'axt'}),{textContent:'Delito violento previo (‰ habilitados)'}));
  DEP.forEach((d,i)=>{
    const y=top+i*step;
    s.appendChild(Object.assign(el('text',{x:L-9,y:y+bh*0.74,class:'lbl','text-anchor':'end'}),
      {textContent:d.DeptoNombre.charAt(0)+d.DeptoNombre.slice(1).toLowerCase()}));
    const w1=Math.max(2,d.ca/mca*cw);
    const r1=el('rect',{x:L,y:y,width:w1.toFixed(1),height:bh,rx:4,class:'bar'});
    r1.addEventListener('mousemove',e=>show(e,`<b>${d.DeptoNombre}</b>CA 2019: <b>${fm(d.ca)}%</b>`));
    r1.addEventListener('mouseleave',hide); s.appendChild(r1);
    s.appendChild(Object.assign(el('text',{x:L+w1+6,y:y+bh*0.74,class:'val'}),{textContent:fm(d.ca)+'%'}));
    const x2=L+cw+gap, w2=Math.max(2,d.viol/mv*cw);
    const r2=el('rect',{x:x2,y:y,width:w2.toFixed(1),height:bh,rx:4,fill:'var(--series-2)'});
    r2.addEventListener('mousemove',e=>show(e,`<b>${d.DeptoNombre}</b>Delito violento: <b>${fm(d.viol)}‰</b>`));
    r2.addEventListener('mouseleave',hide); s.appendChild(r2);
    s.appendChild(Object.assign(el('text',{x:x2+w2+6,y:y+bh*0.74,class:'val'}),{textContent:fm(d.viol)}));
  });
})();

/* ---------- dispersión ---------- */
(function(){
  const s=document.getElementById('disp'),W=900,H=430,L=62,R=22,T=16,B=46;
  const xmax=Math.max(...SC.map(p=>p.x))*1.04, ymax=Math.max(...SC.map(p=>p.y))*1.06;
  const px=v=>L+v/xmax*(W-L-R), py=v=>H-B-v/ymax*(H-T-B);
  for(let i=0;i<=5;i++){const v=ymax*i/5,y=py(v);
    s.appendChild(el('line',{x1:L,x2:W-R,y1:y.toFixed(1),y2:y.toFixed(1),class:'grid'}));
    s.appendChild(Object.assign(el('text',{x:L-8,y:y+4,class:'ax','text-anchor':'end'}),{textContent:fm(v,0)+'%'}));}
  for(let i=0;i<=5;i++){const v=xmax*i/5,x=px(v);
    s.appendChild(Object.assign(el('text',{x:x,y:H-B+17,class:'ax','text-anchor':'middle'}),{textContent:fm(v,0)}));}
  s.appendChild(Object.assign(el('text',{x:(L+W-R)/2,y:H-8,class:'axt','text-anchor':'middle'}),
    {textContent:'Denuncias de delito violento por 1.000 habilitados (12 meses previos)'}));
  s.appendChild(Object.assign(el('text',{x:8,y:T-7,class:'axt'}),{textContent:'% CA'}));
  const hm=Math.max(...SC.map(p=>p.h));
  [...SC].sort((a,b)=>b.h-a.h).forEach(p=>{
    const c=el('circle',{cx:px(p.x).toFixed(1),cy:py(p.y).toFixed(1),
      r:(2.6+9*Math.sqrt(p.h/hm)).toFixed(2),fill:'var(--series-1)','fill-opacity':.42,
      stroke:'var(--surface-1)','stroke-width':2});
    c.addEventListener('mousemove',e=>show(e,
      `<b>${p.d} · Seccional ${p.s}</b>${p.n}<br>CA: <b>${fm(p.y)}%</b><br>Delito violento: ${fm(p.x)}‰<br>Habilitados: ${p.h.toLocaleString('es-UY')}`));
    c.addEventListener('mouseleave',hide); s.appendChild(c);
  });
})();
</script></body></html>"""

filas = ''.join(
    f"<tr><td>{r['DeptoNombre'].title()}</td><td>{r['ca']:.1f}</td>"
    f"<td>{r['viol']:.1f}</td><td>{int(r['hab']):,}</td></tr>".replace(',', '.')
    for r in d['dep'])

html = (HTML.replace('__NAC__', f"{d['nacional']:.1f}".replace('.', ','))
            .replace('__NLOC__', f"{d['n_loc']:,}".replace(',', '.'))
            .replace('__NSEC__', str(d['n_secc']))
            .replace('__DEP__', json.dumps(d['dep'], ensure_ascii=False))
            .replace('__PTS__', json.dumps(d['pts'], ensure_ascii=False))
            .replace('__SC__', json.dumps(d['scatter'], ensure_ascii=False))
            .replace('__TABLA__', filas))

out = os.path.join(BASE, 'out', 'cabildo_abierto_2019_delito.html')
open(out, 'w', encoding='utf-8').write(html)
print('escrito', out, f'{len(html)/1024:.0f} KB')
