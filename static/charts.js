const chartData = JSON.parse(document.getElementById('chart-data').textContent);
const palette={TOTAL:'#b42318',DESAYUNO:'#f58220',ALMUERZO:'#2563a6',CENA:'#8f1510'};
chartData.forEach((c,i)=>{
 const host=document.getElementById('chart'+(i+1)), legend=document.getElementById('legend'+(i+1)), detail=document.getElementById('detail'+(i+1));
 if(!c.labels.length){host.textContent='Sin registros para el período seleccionado.';detail.textContent='';return;}
 const ns='http://www.w3.org/2000/svg', w=Math.max(760,c.labels.length*100+140),h=390,left=78,right=w-65,top=65,bottom=325;
 const svg=document.createElementNS(ns,'svg');svg.setAttribute('viewBox',`0 0 ${w} ${h}`);svg.style.minWidth=w+'px';svg.setAttribute('role','group');svg.setAttribute('aria-label',c.title);
 function add(tag,attrs,text,parent=svg){const e=document.createElementNS(ns,tag);Object.entries(attrs).forEach(([k,v])=>e.setAttribute(k,v));if(text!==undefined)e.textContent=text;parent.append(e);return e;}
 const entries=Object.entries(c.series), occupied=c.labels.map(()=>[]), max=Math.max(1,...entries.map(([,v])=>v.reduce((a,b)=>Math.max(a,b),0)));const step=Math.max(1,Math.ceil(max/5));const limit=step*5;
 const x=k=>c.labels.length===1?(left+right)/2:left+(right-left)*k/(c.labels.length-1),y=v=>bottom-(bottom-top)*v/limit;
 const fmt=v=>v.toLocaleString('es-CL');
 for(let j=0;j<=5;j++){const val=j*step;add('line',{x1:left,y1:y(val),x2:right,y2:y(val),stroke:'#e4e7ec'});add('text',{x:left-10,y:y(val)+4,'text-anchor':'end','font-size':11,fill:'#667085'},fmt(val));}
 c.labels.forEach((l,k)=>{const label=/^\d{4}-\d{2}-\d{2}$/.test(l)?l.slice(8,10)+'/'+l.slice(5,7)+'/'+l.slice(2,4):l+':00';add('text',{x:x(k),y:bottom+23,'text-anchor':'middle','font-size':11,fill:'#667085'},label);});
 entries.forEach(([name,values])=>{const color=palette[name]||'#475467',group=add('g',{});add('polyline',{points:values.map((v,k)=>`${x(k)},${y(v)}`).join(' '),fill:'none',stroke:color,'stroke-width':3,'stroke-linejoin':'round','stroke-linecap':'round'},undefined,group);
 values.forEach((v,k)=>{const msg=`${c.labels[k]} · ${name}: ${fmt(v)} accesos`;const point=add('circle',{cx:x(k),cy:y(v),r:4,fill:color,stroke:'white','stroke-width':1.5,tabindex:0,class:'point','aria-label':msg},undefined,group);add('title',{},msg,point);
 let ly=y(v)-12; const used=occupied[k];
 while(used.some(a=>Math.abs(a-ly)<17)) ly-=18;
 if(ly<15){ly=y(v)+19;while(used.some(a=>Math.abs(a-ly)<17))ly+=18;}
 used.push(ly);
 if(Math.abs(ly-y(v))>17)add('line',{x1:x(k),y1:y(v),x2:x(k),y2:ly+3,stroke:color,'stroke-width':0.8,opacity:0.55},undefined,group);
 add('text',{x:x(k),y:ly,'text-anchor':'middle','font-size':13,'font-weight':700,fill:color,stroke:'#fff','stroke-width':3,'paint-order':'stroke','stroke-linejoin':'round','pointer-events':'none'},fmt(v),group);['focus','mouseenter','click'].forEach(evt=>point.addEventListener(evt,()=>{detail.textContent=msg;}));});
 const btn=document.createElement('button');btn.type='button';btn.setAttribute('aria-pressed','true');const sw=document.createElement('span');sw.className='swatch';sw.style.background=color;btn.append(sw,document.createTextNode(name));legend.append(btn);btn.addEventListener('click',()=>{const visible=btn.getAttribute('aria-pressed')==='true';btn.setAttribute('aria-pressed',String(!visible));group.style.display=visible?'none':'';});
 });host.append(svg);
});
