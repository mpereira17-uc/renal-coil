import { EVENTOS, emit } from './events.js';
// Navegación entre secciones mediante direcciones con #.
const routes = ['descubrir','infografias','aprende','seguimiento','alimentacion','habitos','senales','proyecto'];
let previousRoute = '';
export function currentRoute() {
  const [route,chapter] = location.hash.slice(1).split('/');
  return {route:routes.includes(route)?route:'descubrir',chapter:chapter||'causas'};
}
function applyRoute(initial = false) {
  const routeInfo = currentRoute();
  document.querySelectorAll('[data-view]').forEach(view=>{view.hidden=view.dataset.view!==routeInfo.route;});
  document.querySelectorAll('[data-route]').forEach(link=>{if(link.dataset.route===routeInfo.route)link.setAttribute('aria-current','page');else link.removeAttribute('aria-current');});
  document.getElementById('main-nav').classList.remove('open');
  document.getElementById('mobile-menu').setAttribute('aria-expanded','false');
  if (!initial && previousRoute!==routeInfo.route) {window.scrollTo({top:0,behavior:'instant'});document.getElementById('main').focus({preventScroll:true});}
  previousRoute = routeInfo.route;
  emit(EVENTOS.ROUTE, routeInfo);
}
export function initRouter() {
  // La entrada visual se aplica con CSS. La navegación responde de inmediato.
  // Cambio de sección con View Transitions cuando el navegador lo permite y hay movimiento activado.
  window.addEventListener('hashchange',()=>{
    const root=document.documentElement,next=currentRoute().route;
    if(!document.startViewTransition||!root.classList.contains('motion-ready')||next===previousRoute){applyRoute();return;}
    root.classList.add('vt-route');
    // Si se cambia de sección muy rápido, la transición anterior se salta: no es un error, solo se ignora.
    const vt=document.startViewTransition(()=>applyRoute());
    vt.ready.catch(()=>{}); vt.updateCallbackDone.catch(()=>{});
    vt.finished.catch(()=>{}).finally(()=>root.classList.remove('vt-route'));
  });
  // Un enlace a la dirección en la que ya se está (p. ej. «¿Cuándo consultar al médico?» estando en Señales) no
  // produce hashchange y parecía no hacer nada. Sin subdirección se sube al inicio de la sección; con subdirección
  // (#aprende/capitulo, #seguimiento/citas…) se vuelve a avisar la ruta para que su módulo haga el salto.
  document.addEventListener('click',event=>{
    if(event.defaultPrevented||event.button!==0||event.metaKey||event.ctrlKey||event.shiftKey||event.altKey)return;
    const link=event.target.closest('a[href^="#"]');
    if(!link||link.getAttribute('href')!==location.hash)return;
    event.preventDefault();
    document.getElementById('main-nav').classList.remove('open');
    document.getElementById('mobile-menu').setAttribute('aria-expanded','false');
    const info=currentRoute();
    if(location.hash.includes('/'))emit(EVENTOS.ROUTE,info);
    else{window.scrollTo({top:0,behavior:'instant'});document.getElementById('main').focus({preventScroll:true});}
  });
  document.getElementById('mobile-menu').addEventListener('click',()=>{const open=document.getElementById('main-nav').classList.toggle('open');document.getElementById('mobile-menu').setAttribute('aria-expanded',String(open));});
  document.getElementById('main-nav').addEventListener('keydown',event=>{if(event.key==='Escape'){document.getElementById('main-nav').classList.remove('open');document.getElementById('mobile-menu').setAttribute('aria-expanded','false');document.getElementById('mobile-menu').focus();}});
  applyRoute(true);
}
