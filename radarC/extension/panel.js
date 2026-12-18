const $=id=>document.getElementById(id);
let informe;
function mostrar(r){
 if(!r){location.reload();return}
 const rows=r.tarjetas;
 const cuenta=f=>rows.filter(f).length;
 informe={version:'LAB04',estado:r.estado,consulta:new Date(r.consulta).toISOString(),ultima_lectura:new Date(r.lectura).toISOString(),estructura:r.diag,completas:cuenta(o=>o.minimo>0&&o.tope>0&&o.vence),historico:!!r.historico,marcas:r.marcas,tarjetas:rows.length,
 tiendas:cuenta(o=>o.tienda),con_codigo:cuenta(o=>o.codigo),fijos:cuenta(o=>o.fijo),porcentaje:cuenta(o=>!o.fijo),
 con_minimo_y_tope:cuenta(o=>o.minimo>0&&o.tope>0),con_vencimiento:cuenta(o=>o.vence),con_anio_explicito:cuenta(o=>/\d{4}/.test(o.vence)),
 enlace_directo:cuenta(o=>o.enlace.startsWith('https://')),enlace_con_parametros:cuenta(o=>o.enlace==='con_parametros'),
 sin_enlace_visible:cuenta(o=>!o.enlace),bajas_explicitas:cuenta(o=>o.estado==='baja explícita'),nuevas:r.nuevas,cambios_de_estado:r.cambios,ausentes_sin_confirmar:r.ausentes};
 $('titulo').textContent=r.estado+' · '+rows.length+' tarjetas';
 $('info').textContent=(r.historico?'Datos anteriores. ':'')+new Date(r.lectura).toLocaleString('es-MX')+' · '+informe.completas+' con mínimo, tope y fecha · '+informe.con_codigo+' con código · '+informe.enlace_directo+' enlaces directos · '+r.ausentes+' ausentes sin confirmar.';
 $('resumen').disabled=false;$('cards').replaceChildren();
 for(const o of rows){
 const card=document.createElement('article');
 for(const [tag,txt] of [['b',(o.fijo?'$'+o.valor:o.valor+'%')+' OFF · '+(o.tienda||o.codigo||o.tipo)],['div','Mínimo '+(o.minimo?'$'+o.minimo:'pendiente')+' · Tope '+(o.tope?'$'+o.tope:'pendiente')],['div','Vence '+(o.vence||'por confirmar')+(o.codigo?' · '+o.codigo:'')],['small',o.estado+' · '+(o.enlace.startsWith('https:')?'Enlace detectado':o.enlace?'Parámetros omitidos':'Destino sin confirmar')]]){
 const child=document.createElement(tag);child.textContent=txt;card.append(child)}
 $('cards').append(card)}
}
chrome.storage.local.get('radar').then(({radar})=>{if(radar?.version===4)mostrar(radar)});
chrome.storage.onChanged.addListener(x=>{if(x.radar)mostrar(x.radar.newValue)});
$('borrar').onclick=()=>chrome.storage.local.remove('radar');
$('resumen').onclick=()=>{
 const a=document.createElement('a');a.href=URL.createObjectURL(new Blob([JSON.stringify(informe,null,2)],{type:'text/plain'}));
 a.download='GANGUIA_CUPONES_LAB04_RESUMEN.txt';a.click();setTimeout(()=>URL.revokeObjectURL(a.href),10000)};
