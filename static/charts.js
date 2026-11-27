const chartData = JSON.parse(document.getElementById('chart-data').textContent);
const palette = { TOTAL:'#b42318', DESAYUNO:'#f58220', ALMUERZO:'#2563a6', CENA:'#8f1510', 'Entregadas sin Aramark':'#2563a6','Venta sin Aramark':'#16836c','Sin marca':'#b42318','Total bandejas':'#475467','Entregadas':'#2563a6','Término':'#f58220','Aramark + subcontratos':'#8f1510','Rechazadas':'#b54708' };

function fmt(v){ return Number(v || 0).toLocaleString('es-CL'); }

function roundedMax(v){
  if (v <= 10) return 10;
  const mag = Math.pow(10, Math.floor(Math.log10(v)));
  const norm = v / mag;
  if (norm <= 1.2) return 1.2 * mag;
  if (norm <= 1.5) return 1.5 * mag;
  if (norm <= 2) return 2 * mag;
  if (norm <= 3) return 3 * mag;
  if (norm <= 5) return 5 * mag;
  return 10 * mag;
}

function smoothPath(points){
  if (points.length <= 1) return '';
  let d = `M ${points[0].x} ${points[0].y}`;
  for(let i = 0; i < points.length - 1; i++){
    const p0 = points[i - 1] || points[i];
    const p1 = points[i];
    const p2 = points[i + 1];
    const p3 = points[i + 2] || p2;
    const cp1x = p1.x + (p2.x - p0.x) / 6;
    const cp1y = p1.y + (p2.y - p0.y) / 6;
    const cp2x = p2.x - (p3.x - p1.x) / 6;
    const cp2y = p2.y - (p3.y - p1.y) / 6;
    d += ` C ${cp1x} ${cp1y}, ${cp2x} ${cp2y}, ${p2.x} ${p2.y}`;
  }
  return d;
}

chartData.forEach((c, i) => {
  const host = document.getElementById('chart' + (i + 1));
  const legend = document.getElementById('legend' + (i + 1));
  const detail = document.getElementById('detail' + (i + 1));
  if(!c.labels.length){
    host.textContent = 'Sin registros para el período seleccionado.';
    detail.textContent = '';
    return;
  }

  const ns = 'http://www.w3.org/2000/svg';
  const w = Math.max(820, c.labels.length * 100 + 170);
  const h = 430;
  const left = 82, right = w - 55, top = 54, bottom = 345;

  const svg = document.createElementNS(ns, 'svg');
  svg.setAttribute('viewBox', `0 0 ${w} ${h}`);
  svg.style.minWidth = w + 'px';
  svg.setAttribute('role', 'group');
  svg.setAttribute('aria-label', c.title);

  function add(tag, attrs, text, parent = svg){
    const e = document.createElementNS(ns, tag);
    Object.entries(attrs || {}).forEach(([k, v]) => e.setAttribute(k, v));
    if(text !== undefined) e.textContent = text;
    parent.append(e);
    return e;
  }

  const defs = add('defs', {});
  const shadow = add('filter', {id:`shadow${i}`, x:'-20%', y:'-20%', width:'140%', height:'140%'}, undefined, defs);
  add('feDropShadow', {'dx':'0','dy':'2','stdDeviation':'3','flood-color':'#101828','flood-opacity':'0.08'}, undefined, shadow);

  const entries = Object.entries(c.series);
  const maxValue = entries.reduce((m,[,values])=>values.reduce((a,v)=>Math.max(a,v),m),1);
  const minValue = entries.reduce((m,[,values])=>values.reduce((a,v)=>Math.min(a,v),m),0);
  const limit = roundedMax(maxValue);
  const lower = minValue<0 ? -roundedMax(-minValue):0;
  const gridSteps = 5;
  const x = k => c.labels.length === 1 ? (left + right) / 2 : left + (right - left) * k / (c.labels.length - 1);
  const y = v => bottom - (bottom - top) * (v-lower) / (limit-lower);

  add('line', {x1:left, y1:bottom, x2:right, y2:bottom, stroke:'#d0d5dd', 'stroke-width':1.2});
  add('line', {x1:left, y1:top, x2:left, y2:bottom, stroke:'#d0d5dd', 'stroke-width':1.2});

  for(let j = 0; j <= gridSteps; j++){
    const val = lower + (limit-lower) * j / gridSteps;
    const yy = y(val);
    add('line', {x1:left, y1:yy, x2:right, y2:yy, stroke:'#eaecf0', 'stroke-dasharray':'4 5'});
    add('text', {x:left - 10, y:yy + 4, 'text-anchor':'end', 'font-size':11, fill:'#667085'}, fmt(Math.round(val)));
  }

  c.labels.forEach((l, k) => {
    const label = /^\d{4}-\d{2}-\d{2}$/.test(l) ? l.slice(8,10) + '/' + l.slice(5,7) + '/' + l.slice(2,4) : l + ':00';
    add('text', {x:x(k), y:bottom + 24, 'text-anchor':'middle', 'font-size':11, fill:'#667085'}, label);
  });

  if(lower<0)add('line',{x1:left,x2:right,y1:y(0),y2:y(0),stroke:'#98a2b3','stroke-width':1.5});
  const occupied = c.labels.map(() => []);

  entries.forEach(([name, values]) => {
    const color = palette[name] || '#475467';
    const group = add('g', {});
    const labelLayer = add('g', {}, undefined, group);
    const points = values.map((v, k) => ({ x:x(k), y:y(v), v }));

    add('path', {
      d: smoothPath(points),
      fill:'none',
      stroke:color,
      'stroke-width':3.5,
      'stroke-linejoin':'round',
      'stroke-linecap':'round',
      filter:`url(#shadow${i})`
    }, undefined, group);

    values.forEach((v, k) => {
      const msg = `${c.labels[k]} · ${name}: ${fmt(v)} ${c.unit || "accesos"}`;
      const cx = x(k), cy = y(v);
      const point = add('circle', {
        cx, cy, r:5,
        fill:'#fff', stroke:color, 'stroke-width':3,
        tabindex:0, class:'point', 'aria-label':msg
      }, undefined, group);
      add('title', {}, msg, point);

      let ly = cy - 18;
      const used = occupied[k];
      while(used.some(a => Math.abs(a - ly) < 22)) ly -= 24;
      if(ly < top + 8){
        ly = cy + 28;
        while(used.some(a => Math.abs(a - ly) < 22)) ly += 24;
      }
      used.push(ly);

      if(Math.abs(ly - cy) > 12){
        add('line', {x1:cx, y1:cy, x2:cx, y2:ly - 12, stroke:color, 'stroke-width':1, opacity:.45}, undefined, labelLayer);
      }

      const txt = add('text', {
        x:cx, y:ly, 'text-anchor':'middle', 'dominant-baseline':'middle',
        'font-size':12, 'font-weight':700, fill:color, 'pointer-events':'none'
      }, fmt(v), labelLayer);

      const bbox = {x: cx - fmt(v).length * 3.8, y: ly - 7, width: fmt(v).length * 7.6, height: 14};
      const rect = add('rect', {
        x:bbox.x - 7, y:bbox.y - 4, width:bbox.width + 14, height:bbox.height + 8,
        rx:999, ry:999, fill:'#fff', stroke:color, 'stroke-width':1, opacity:'0.96', filter:`url(#shadow${i})`
      }, undefined, labelLayer);
      labelLayer.insertBefore(rect, txt);

      ['focus','mouseenter','click'].forEach(evt => point.addEventListener(evt, () => {
        detail.textContent = msg;
      }));
    });

    const btn = document.createElement('button');
    btn.type = 'button';
    btn.setAttribute('aria-pressed', 'true');
    const sw = document.createElement('span');
    sw.className = 'swatch';
    sw.style.background = color;
    btn.append(sw, document.createTextNode(name));
    legend.append(btn);
    btn.addEventListener('click', () => {
      const visible = btn.getAttribute('aria-pressed') === 'true';
      btn.setAttribute('aria-pressed', String(!visible));
      group.style.display = visible ? 'none' : '';
    });
  });

  host.append(svg);
});
