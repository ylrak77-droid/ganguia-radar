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
function parse(n){
 const t=texto(n), ofertas=descuentos(t);
 if(ofertas.length!==1)return null;
 const m=ofertas[0], fijo=!!m[1], valor=importe(m[1]||m[2]);
 if(!Number.isFinite(valor)||valor<=0||(!fijo&&valor>100))return null;
 const tienda=clean(t.match(/en productos de\s*(.{1,85}?)(?=\s*(?:compra\s*m[ií]nima|tope|vence|buscar|$))/i)?.[1]);
 const codigo=t.match(/(?:c[oó]digo(?: de cup[oó]n)?\s*[:：]\s*|cup[oó]n\s*:\s*)([A-Z0-9_-]{4,36})\b/i)?.[1]||t.match(/\b([A-Z0-9_-]{4,36})\s+Copiar c[oó]digo\b/)?.[1]||'';
 const min=importe(t.match(/compra\s*m[ií]nima(?: de)?\s*:?\s*\$\s*([\d,.]+)/i)?.[1]||'');
 const cap=importe(t.match(/tope(?:\s*de descuento)?(?:\s*de)?\s*:?\s*\$\s*([\d,.]+)/i)?.[1]||'');
 const fin=clean(t.match(/(?:vence|v[aá]lido hasta)\s*:?\s*((?:el )?(?:hoy|mañana|lunes|martes|mi[eé]rcoles|jueves|viernes|s[aá]bado|domingo|\d{1,2} de [a-záéíóú]+(?: de \d{4})?|\d{1,2}\/\d{1,2}\/\d{4}))/i)?.[1]);
 const link=destino(n);
 const estado=/agotad[oa]|vencid[oa]|sin cupos|no disponible|finalizad[oa]/i.test(t)?'baja explícita':'observado';
 const tipo=tienda?'tienda':codigo?'con código':'sin clasificar';
 return {tipo,tienda,codigo:codigo.toUpperCase(),fijo,valor,minimo:Number.isFinite(min)?min:0,tope:Number.isFinite(cap)?cap:0,vence:fin,estado,enlace:link};
}
function scan(){
 const area=document.querySelector('main')||document.body;
 const prefix=clean(area.innerText).slice(0,450);
 if(/para continuar, ingresa a tu cuenta|ingresa tu e.mail|verifica tu identidad|soy nuevo ya tengo cuenta/i.test(prefix))return {estado:'acceso restringido',tarjetas:[],marcas:0};
 const walker=document.createTreeWalker(area,NodeFilter.SHOW_TEXT);
 const nodos=new Set(), cache=new WeakMap();let x,marcas=0;
 while((x=walker.nextNode())){
  if(!/\boff\b|de descuento|compra\s*m[ií]nima|^\s*buscar\s*$|copiar c[oó]digo/i.test(x.nodeValue))continue;
  let n=x.parentElement;
  if(!n||!visible(n)||n.closest('script,style,header,footer,nav,form'))continue;
  marcas++;
  let elegido=null;
  for(let i=0;n&&n!==document.body&&i<13;i++,n=n.parentElement){
    if(!cache.has(n))cache.set(n,texto(n));
    const t=cache.get(n);
    if(t.length>1100)break;
    const count=descuentos(t).length;
    if(count>1)break;
    if((t.match(/compra\s*m[ií]nima/gi)||[]).length>1)break;
    if(count===1&&/compra\s*m[ií]nima|tope de|en productos de|copiar c[oó]digo|c[oó]digo\s*:/i.test(t)){
      elegido=n;
      if(/\bbuscar\b|ver productos|ver participantes|copiar c[oó]digo/i.test(t)&&/vence|v[aá]lido hasta|agotad[oa]/i.test(t))break;
    }
    if(n===area)break;
  }
  if(elegido)nodos.add(elegido);
 }
 const tarjetas=[],seen=new Set();
 for(const n of nodos){
  let parent=n.parentElement;
  while(parent&&!nodos.has(parent))parent=parent.parentElement;
  if(parent)continue;
  const o=parse(n);if(!o)continue;
  const key=JSON.stringify(o);
  if(!seen.has(key)){seen.add(key);tarjetas.push(o)}
 }
 return {estado:tarjetas.length?'lectura local':'sin evidencia suficiente',marcas,tarjetas};
}
let timer,ultimo='',busy=false;
async function actualizar(){
 if(!permitida()||busy||document.hidden)return;
 busy=true;
 try{
  const r=scan(),firma=JSON.stringify(r),ahora=Date.now();
  if(ultimo===firma)return;
  const previo=(await chrome.storage.local.get('radar')).radar;
  const prev=previo?.version===2?previo:null;r.version=2;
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
