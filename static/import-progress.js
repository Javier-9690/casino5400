(()=>{
const $=id=>document.getElementById(id), form=$('import-form'), button=$('import-btn'), bar=$('progress-bar'), panel=$('import-progress');
const fmt=n=>Number(n||0).toLocaleString('es-CL');
let active=false;
function show(stage,percent){ $('progress-stage').textContent=stage; if(percent==null){bar.removeAttribute('value');$('progress-percent').textContent='En proceso';}else{bar.value=percent;$('progress-percent').textContent=percent+' %';} }
function finish(message,success=false){active=false;button.disabled=false;panel.classList.toggle('failed',!success);show(message,success?100:null);if(!success){bar.value=0;$('progress-percent').textContent='Error';} $('progress-dashboard').hidden=!success;}
async function poll(job, failures=0){
 try{
 const response=await fetch('/importar/progreso/'+encodeURIComponent(job),{cache:'no-store'});
 if(response.status===404||response.redirected){finish('No se pudo recuperar el avance. Revisa los registros antes de repetir la carga.');return;}
 if(!response.ok)throw Error('HTTP');const d=await response.json();
 show(d.stage,d.percent);$('progress-count').textContent=d.total==null?`${fmt(d.processed)} filas revisadas`:`${fmt(d.processed)} de ${fmt(d.total)} filas revisadas · ${fmt(Math.max(0,d.total-d.processed))} pendientes (según Excel)`;
 for(const k of ['added','duplicate','invalid'])$('count-'+k).textContent=fmt(d[k]);
 if(d.status==='done'){finish(d.stage,true);for(const msg of d.errors||[]){const li=document.createElement('li');li.textContent=msg;$('progress-errors').append(li);}return;}
 if(d.status==='error'){finish(d.stage);return;}
 setTimeout(()=>poll(job),700);
 }catch(e){if(failures>=8){finish('Se perdió la conexión con el seguimiento. Revisa los registros antes de reintentar.');return;}show('Reconectando con el servidor…',null);setTimeout(()=>poll(job,failures+1),1500);}
}
form.addEventListener('submit',e=>{e.preventDefault();if(active)return;active=true;button.disabled=true;panel.hidden=false;panel.classList.remove('failed');$('progress-dashboard').hidden=true;$('progress-errors').replaceChildren();$('progress-count').textContent='';for(const k of ['added','duplicate','invalid'])$('count-'+k).textContent='0';show('Subiendo archivo al servidor',0);const xhr=new XMLHttpRequest();xhr.open('POST',form.action);xhr.upload.onprogress=e=>{if(e.lengthComputable)show('Subiendo archivo al servidor',Math.round(e.loaded/e.total*100));};xhr.upload.onload=()=>show('Archivo enviado. Preparando procesamiento…',null);xhr.onload=()=>{try{const d=JSON.parse(xhr.responseText);if(xhr.status!==202)throw Error(d.error||'No se pudo iniciar la importación');poll(d.job);}catch(e){finish(xhr.status===413?'El archivo supera el límite permitido de 25 MB.':e.message);}};xhr.onerror=()=>finish('Error de conexión. Revisa los registros antes de reintentar.');xhr.send(new FormData(form));});
window.addEventListener('beforeunload',e=>{if(active){e.preventDefault();e.returnValue='';}});
})();
