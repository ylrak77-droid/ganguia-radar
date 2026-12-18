(()=>{
'use strict';
const permitida=()=>/^\/cupones\/?$/.test(location.pathname);
if(!permitida())return;
const clean=x=>(x||'').replace(/\s+/g,' ').trim();
const texto=n=>clean(n.innerText).replace(/[\u200b-\u200f\ufeff]/g,'').replace(/(\d),\s+(?=\d{3}\b)/g,'$1,');
const visible=e=>e.getClientRects().length&&getComputedStyle(e).visibility!=='hidden';
const importe=s=>Number(s.replace(/,/g,''));
const patron=/(?:\$\s*([\d,.]+)|([\d.]+)\s*%)\s*(?:off|de descuento)\b/gi;
function descuentos(t){
 const todos=[...t.matchAll(patron)];
 const off=todos.filter(x=>/off$/i.test(x[0]));
 return off.length?off:todos;
}
function destino(n){
 for(const a of n.querySelectorAll('a[href]')){
  if(!visible(a)||! /buscar|productos|participantes/i.test(a.innerText+' '+(a.getAttribute('aria-label')||'')))continue;
  try{
   const u=new URL(a.href);
   if(u.protocol!=='https:'||!['www.mercadolibre.com.mx','listado.mercadolibre.com.mx','mercadolibre.com.mx'].includes(u.hostname)||u.port||u.username||u.password)continue;
   if(!/^\/(?:ofertas\/|cupones\/|_Container_|[\w-]+_Container_)/i.test(u.pathname)&&u.hostname!=='listado.mercadolibre.com.mx')continue;
   if(u.pathname==='/'||/login|redirect|token|sesion|account|callback|verification/i.test(u.pathname))continue;
   if(u.search)return 'con_parametros';
   return u.origin+u.pathname;
  }catch{}
 }
 return '';
}
function parse(n,diag){
 const t=texto(n).replace(/(compra\s*m[ií]nima|tope de|vence)\s*:?\s*\1/gi,'$1'), ofertas=descuentos(t);
 if(!ofertas.length)return null;
 if(ofertas.length>1)diag.descuentos_repetidos++;
 const claves=new Set(ofertas.map(v=>(v[1]?'$':'%')+importe(v[1]||v[2])));
 const partes=t.replace(patron,'|').split(/en productos de\s*/i).slice(1);
 if(partes.length>1)diag.tiendas_repetidas++;
 const nombres=partes.map(x=>clean(x.split(/\||compra\s*m[ií]nima|\btope\b|\bvence\b|válido hasta|\bbuscar\b|c[oó]digo\s*:/i)[0])).filter(Boolean);
 const tienda=nombres[0]||'';
 if(claves.size!==1||tienda.length>85||nombres.some(x=>x.toLowerCase()!==tienda.toLowerCase())){
  diag.conflictos++;return null;
 }
 const m=ofertas[0], fijo=!!m[1], valor=importe(m[1]||m[2]);
 if(!Number.isFinite(valor)||valor<=0||(!fijo&&valor>100))return null;
 const codigo=t.match(/(?:c[oó]digo(?: de cup[oó]n)?\s*[:：]\s*|cup[oó]n\s*:\s*)([A-Z0-9_-]{4,36})\b/i)?.[1]||t.match(/\b([A-Z0-9_-]{4,36})\s+Copiar c[oó]digo\b/)?.[1]||'';
 function monto(re){
  const precios=new Set([...t.matchAll(re)].map(m=>importe(m[1])));
  return precios.size===1?[...precios][0]:0;
 }
 const min=monto(/compra\s*m[ií]nima(?:\s*de)?\s*:?\s*(?:MXN\s*)?\$?\s*([\d,]+(?:\.\d+)?)/gi);
 const cap=monto(/tope(?:\s*de descuento)?(?:\s*de)?\s*:?\s*(?:MXN\s*)?\$?\s*([\d,]+(?:\.\d+)?)/gi);
 const fin=clean(t.match(/(?:vence|v[aá]lido hasta)\s*:?\s*((?:el )?(?:hoy|mañana|lunes|martes|mi[eé]rcoles|jueves|viernes|s[aá]bado|domingo|\d{1,2} de (?:enero|febrero|marzo|abril|mayo|junio|julio|agosto|septiembre|octubre|noviembre|diciembre)(?: de \d{4})?|\d{1,2}\/\d{1,2}\/\d{4}))/i)?.[1]);
 const link=destino(n);
 const estado=/agotad[oa]|vencid[oa]|sin cupos|no disponible|finalizad[oa]/i.test(t)?'baja explícita':'observado';
 const tipo=tienda?'tienda':codigo?'con código':'sin clasificar';
 return {tipo,tienda,codigo:codigo.toUpperCase(),fijo,valor,minimo:Number.isFinite(min)?min:0,tope:Number.isFinite(cap)?cap:0,vence:fin,estado,enlace:link};
}
function scan(){
 const area=document.querySelector('main')||document.body;
 const prefix=clean(area.innerText).slice(0,450);
 if(/para continuar, ingresa a tu cuenta|ingresa tu e.mail|verifica tu identidad|soy nuevo ya tengo cuenta/i.test(prefix))return {estado:'acceso restringido',tarjetas:[],marcas:0};
 const diag={buscar:0,botones:0,anclas:0,contenedores:0,duplicadas:0,descuentos_repetidos:0,tiendas_repetidas:0,conflictos:0,estructuras:[]};
 const counts=new WeakMap(),anchors=new Set(),elegidos=new Set();
 const walker=document.createTreeWalker(area,NodeFilter.SHOW_TEXT);
 let x,marcas=0;
 while((x=walker.nextNode())){
  if(!/\boff\b|de descuento|compra\s*m[ií]nima|buscar|copiar c[oó]digo/i.test(x.nodeValue))continue;
  const n=x.parentElement;
  if(!n||!visible(n)||n.closest('script,style,header,nav'))continue;
  marcas++;
  if(/\bbuscar\b/i.test(x.nodeValue))anchors.add(n.closest('a,button,[role=button]')||n);
 }
 for(const n of area.querySelectorAll('button[aria-label],a[aria-label],[role=button][aria-label]')){
  if(/^buscar\b/i.test(n.getAttribute('aria-label'))&&visible(n)&&!n.closest('header,nav'))anchors.add(n);
 }
 for(const a of anchors){
  diag.buscar++;
  if(a.matches('button,[role=button]'))diag.botones++;
  if(a.matches('a[href]'))diag.anclas++;
  for(let p=a;p&&p!==area;p=p.parentElement)counts.set(p,(counts.get(p)||0)+1);
 }
 const cache=new WeakMap();
 function plain(n){
  if(!cache.has(n))cache.set(n,texto(n));
  return cache.get(n);
 }
 function signature(t){
  return [descuentos(t).length,(t.match(/compra\s*m[ií]nima/gi)||[]).length,(t.match(/tope/gi)||[]).length,/vence|válido hasta/i.test(t)?1:0,/buscar/i.test(t)?1:0];
 }
 for(const a of anchors){
  const levels=[];
  for(let n=a;n&&n!==area&&counts.get(n)===1;n=n.parentElement){
   const t=plain(n);if(t.length>2000)break;
   const sig=signature(t);
   if(diag.estructuras.length<3)levels.push(sig);
   if(sig[0]&&/en productos de|compra\s*m[ií]nima|tope|c[oó]digo/i.test(t)){

    if(sig[1]&&sig[2]&&sig[3]){elegidos.add(n);break}
    if(n.matches('article,li,[data-coupon-id]')){elegidos.add(n);break}
   }
  }
  if(diag.estructuras.length<3)diag.estructuras.push(levels);
 }
 diag.contenedores=elegidos.size;
 const w=document.createTreeWalker(area,NodeFilter.SHOW_TEXT);
 while((x=w.nextNode())){
  if(!/\boff\b|de descuento|copiar c[oó]digo/i.test(x.nodeValue))continue;
  let n=x.parentElement;
  if(!n||!visible(n)||n.closest('script,style,header,nav'))continue;
  let candidate=null;
  for(;n&&n!==area;n=n.parentElement){
   if(elegidos.has(n)){candidate=null;break}
   if(counts.get(n)>1)break;
   const t=plain(n);
   if(t.length>2000||descuentos(t).length>1)break;
   if(descuentos(t).length===1&&/compra\s*m[ií]nima|tope de|en productos de|copiar c[oó]digo|c[oó]digo\s*:/i.test(t))candidate=n;
   if(n.matches('article,li,[data-coupon-id]')&&candidate)break;
  }
  if(candidate)elegidos.add(candidate);
 }
 const tarjetas=[],seen=new Set();
 for(const n of elegidos){
  let p=n.parentElement;
  while(p&&!elegidos.has(p))p=p.parentElement;
  if(p)continue;
  const o=parse(n,diag);if(!o)continue;
  const key=JSON.stringify(o);
  if(seen.has(key)){diag.duplicadas++;continue}
  seen.add(key);tarjetas.push(o);
 }
 return {estado:tarjetas.length?'lectura local':'sin evidencia suficiente',marcas,tarjetas,diag};

}
let timer,ultimo='',busy=false;
async function actualizar(){
 if(!permitida()||busy||document.hidden)return;
 busy=true;
 try{
  const r=scan(),firma=JSON.stringify(r),ahora=Date.now();
  if(ultimo===firma)return;
  const previo=(await chrome.storage.local.get('radar')).radar;
  const prev=previo?.version===4?previo:null;r.version=4;
  const anteriores=prev?.tarjetas||[];
  const identity=o=>JSON.stringify([o.tienda,o.codigo,o.fijo,o.valor,o.minimo,o.tope,o.vence]);
  const old=new Map(anteriores.map(o=>[identity(o),o]));
  if(!r.tarjetas.length&&anteriores.length){
    r.tarjetas=anteriores;r.historico=true;
  }
  const observadas=new Set(r.tarjetas.map(identity));
  r.ausentes=anteriores.filter(o=>!observadas.has(identity(o))).length;
  r.nuevas=r.tarjetas.filter(o=>!old.has(identity(o))).length;
  r.cambios=r.tarjetas.filter(o=>old.has(identity(o))&&old.get(identity(o)).estado!==o.estado).length;
  r.consulta=ahora;r.lectura=r.historico?prev.lectura:ahora;
  await chrome.storage.local.set({radar:r});ultimo=firma;
 }catch(e){console.warn('Ganguía LAB: no se completó la lectura local.')}finally{busy=false}
}
function programar(){clearTimeout(timer);timer=setTimeout(actualizar,650)}
new MutationObserver(programar).observe(document.body,{childList:true,subtree:true,characterData:true,attributes:true,attributeFilter:['href','hidden','aria-disabled']});
document.addEventListener('visibilitychange',programar);
window.addEventListener('pageshow',programar);
programar();
})();

