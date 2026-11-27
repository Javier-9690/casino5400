const form=document.getElementById('tray-form');
const keys=['initial','rejected','ending','aramark','sales'];
function update(){
 const a=keys.map(k=>Number(form.elements[k].value));
 const [initial,rejected,ending,aramark,sales]=a;
 const total=initial+rejected,delivered=total-ending,external=delivered-aramark,gap=external-sales;
 for(const [k,v] of Object.entries({total,delivered,external,gap}))document.getElementById(k).textContent=v.toLocaleString('es-CL');
 const invalid=a.some(v=>!Number.isInteger(v)||v<0||v>100000000)||delivered<0||external<0;
 document.getElementById('tray-warning').textContent=invalid?'Revisa las cantidades: control físico inconsistente.':gap<0?'Diferencia negativa: las ventas superan las entregas sin Aramark. Se conservará para revisión.':'';
 form.querySelector('button[type=submit]').disabled=invalid;
}
form.addEventListener('input',update);update();
const dialog=document.getElementById('tray-delete-dialog');
document.querySelectorAll('.tray-delete').forEach(btn=>btn.addEventListener('click',()=>{const f=document.getElementById('tray-delete-form');f.action='/bandejas/eliminar/'+btn.dataset.id;f.elements.password.value='';dialog.showModal()}));
document.getElementById('tray-cancel').addEventListener('click',()=>dialog.close());
