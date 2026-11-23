// Intro «Filtrar y entrar»: aparece una sola vez, antes de la bienvenida de idioma y datos.
// La sangre (puntos rojos y blancos) pasa por un glomérulo y sale limpia; al terminar, la página
// se abre en círculo. Con «Reducir movimiento» todo queda quieto y la salida es inmediata.
// Para verla otra vez: borrar la clave KEY de localStorage o abrir con ?intro.
import { t } from './i18n.js';
import { getRecovery } from './store.js';
import { isReducedMotion } from './preferences.js';

const KEY = 'renal-intro-vista';
const LOGO = '<svg viewBox="0 0 40 40" aria-hidden="true"><rect width="40" height="40" rx="10" fill="#146d88"/><path d="M23 7C9 5 4 23 14 31c6 5 13-1 10-7-6-1-6-7-2-10 4-2 5-6 1-7Z" fill="#fff"/><path d="M24 16c5 0 6 7 6 14" fill="none" stroke="#fff" stroke-width="2"/></svg>';

function seen() { try { return localStorage.getItem(KEY) === '1'; } catch { return false; } }
function markSeen() { try { localStorage.setItem(KEY, '1'); } catch { /* sin almacenamiento */ } }

function loops() {
  let s = '';
  for (let i = 0; i < 9; i++) {
    const a = i / 9 * Math.PI * 2, x = 100 + Math.cos(a) * 52, y = 100 + Math.sin(a) * 52;
    s += `<path transform="rotate(${(a * 180 / Math.PI).toFixed(1)} ${x.toFixed(1)} ${y.toFixed(1)})" d="M${(x - 10).toFixed(1)} ${y.toFixed(1)} c0 -16 20 -16 20 0 c0 16 -20 16 -20 0"/>`;
  }
  return s;
}

export function initIntro() {
  const params = new globalThis.URLSearchParams(location.search);
  if (!params.has('intro') && (seen() || params.has('sinbienvenida') || getRecovery() || location.hash === '#presentacion-espera')) return;
  const still = isReducedMotion();
  const intro = document.createElement('section');
  intro.className = 'intro-filtro';
  intro.setAttribute('role', 'dialog');
  intro.setAttribute('aria-modal', 'true');
  intro.setAttribute('aria-label', t('introLabel'));
  intro.innerHTML = `<div class="intro-brand">${LOGO}<span>renal · Proyecto COIL</span></div>
    <button type="button" class="intro-skip">${t('introSkip')}</button>
    <canvas class="intro-canvas" aria-hidden="true"></canvas>
    <div class="intro-center">
      <div class="intro-ring" aria-hidden="true"><svg viewBox="0 0 200 200"><circle cx="100" cy="100" r="92" class="intro-ring-edge"/><g class="intro-loops">${loops()}</g><circle cx="100" cy="100" r="26" class="intro-ring-core"/></svg></div>
      <p class="intro-copy">${t('introCopy')}<small>${t('introNote')}</small></p>
      <button type="button" class="intro-enter"><i aria-hidden="true"></i><span>${t('introEnter')}</span></button>
    </div>`;
  document.body.append(intro);
  document.documentElement.classList.add('intro-abierta');

  // Mientras la intro está abierta, el resto de la página no recibe foco ni clics.
  const behind = [...document.body.children].filter(el => el !== intro && !el.inert);
  behind.forEach(el => { el.inert = true; });
  const enter = intro.querySelector('.intro-enter');
  enter.focus({preventScroll: true});

  const canvas = intro.querySelector('canvas'), ctx = canvas.getContext('2d');
  let raf = 0, speed = 1, filtering = false, closed = false, parts = [];
  const size = () => {
    const dpr = Math.min(globalThis.devicePixelRatio || 1, 2);
    canvas.width = innerWidth * dpr; canvas.height = innerHeight * dpr; ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
  };
  const spawn = any => ({x: any ? Math.random() * innerWidth : -10, y: innerHeight * (.15 + Math.random() * .7), r: 2 + Math.random() * 4, v: .4 + Math.random() * .9, red: Math.random() < .55, clean: false, ph: Math.random() * 6});
  const count = innerWidth < 700 ? 70 : 140;
  parts = Array.from({length: count}, () => spawn(true));
  const draw = () => {
    ctx.clearRect(0, 0, innerWidth, innerHeight);
    const ring = intro.querySelector('.intro-ring').getBoundingClientRect();
    const cx = ring.x + ring.width / 2, cy = ring.y + ring.height / 2;
    for (const p of parts) {
      if (!still) {
        p.x += p.v * speed;
        if (Math.abs(cx - p.x) < 80) p.y += (cy - p.y) * .02 * speed;
        p.y += Math.sin((p.x + p.ph * 50) / 60) * .3;
        if (p.x > cx && filtering) p.clean = true;
        if (p.x > innerWidth + 10) Object.assign(p, spawn(false));
      }
      ctx.beginPath(); ctx.arc(p.x, p.y, p.clean ? p.r * .7 : p.r, 0, 7);
      ctx.fillStyle = p.clean ? 'rgba(120,220,228,.85)' : p.red ? 'rgba(201,74,90,.75)' : 'rgba(255,255,255,.45)';
      ctx.fill();
    }
    if (!still && !closed) raf = requestAnimationFrame(draw);
  };
  size(); draw();
  const onResize = () => { size(); if (still) draw(); };
  globalThis.addEventListener('resize', onResize);

  const close = () => {
    if (closed) return; closed = true; markSeen();
    cancelAnimationFrame(raf); globalThis.removeEventListener('resize', onResize); document.removeEventListener('keydown', onKey);
    behind.forEach(el => { el.inert = false; });
    document.documentElement.classList.remove('intro-abierta');
    intro.remove();
    (document.getElementById('welcome-next') && !document.getElementById('welcome').hidden ? document.getElementById('welcome-next') : document.getElementById('main'))?.focus?.({preventScroll: true});
  };
  const reveal = () => {
    if (still) { close(); return; }
    intro.classList.add('is-leaving');
    setTimeout(close, 1150);
  };
  const onKey = event => { if (event.key === 'Escape') close(); };
  document.addEventListener('keydown', onKey);
  intro.querySelector('.intro-skip').addEventListener('click', close);
  enter.addEventListener('click', () => {
    if (filtering) return; filtering = true;
    if (still) { reveal(); return; }
    let progress = 0;
    const step = () => {
      progress += 2.2; speed = 1 + progress / 12;
      enter.style.setProperty('--p', Math.min(progress, 100) + '%');
      if (progress < 100) requestAnimationFrame(step); else setTimeout(reveal, 450);
    };
    step();
  });
}
