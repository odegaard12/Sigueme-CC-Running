// La web de verdad, sin servidor: las respuestas salen de ficheros con datos inventados, el reloj es el de la carrera
// inventada y no se guarda ni se manda nada. Se carga antes que ningún otro script (lo pone demo/generar.py).
'use strict';
{
  const BASE = window.DEMO_BASE = document.currentScript.src.replace(/demo\.js.*$/, ''), RAIZ = new URL(BASE).pathname;
  window.DEMO_RUTA = '/' + location.pathname.slice(RAIZ.length);
  const { T0, DURA, PASO } = window.DEMO_RELOJ;
  const PANEL = /\/(hoy|mis-rutas)(\.html)?$/.test(location.pathname);
  const NO = 'Esto es una demostración: aquí no se guarda nada.';

  // ---- el reloj: la carrera va por el mismo minuto al cambiar de página y, al acabar la grabación, vuelve a empezar
  const Real = Date;
  let ini = Real.now();
  try { ini = Number(sessionStorage.getItem('demo.ini')) || ini; } catch (e) { /* sin almacenamiento */ }
  if (Real.now() - ini > DURA) ini = Real.now();
  try { sessionStorage.setItem('demo.ini', ini); } catch (e) { /* sin almacenamiento */ }
  const va = () => Math.min(DURA, Real.now() - ini);
  window.Date = class extends Real {
    constructor(...a) { if (a.length) super(...a); else super(T0 + va()); }
    static now() { return T0 + va(); }
  };

  // ---- direcciones: «/rutas» es <carpeta de la demo>/rutas/
  const sitio = u => {
    if (u.startsWith('lib/')) return BASE + u;
    if (!u.startsWith('/') || u.startsWith('//') || u.startsWith(RAIZ)) return u;
    if (/^\/mis-rutas\.html(?!\?embebido)/.test(u)) u = '/hoy.html';           // «Entrar» lleva al panel
    const gpx = /^\/api\/.*reloj\.gpx\?id=([0-9a-f]+)/.exec(u);
    if (gpx) return BASE + 'gpx/' + gpx[1] + '.gpx';
    const [, camino, resto] = /^\/([^?#]*)(.*)$/.exec(u);
    return BASE + camino + (camino && !camino.endsWith('/') && !/\.\w+$/.test(camino) ? '/' : '') + resto;
  };
  for (const [C, p] of [[HTMLScriptElement, 'src'], [HTMLImageElement, 'src'], [HTMLIFrameElement, 'src']]) {
    const d = Object.getOwnPropertyDescriptor(C.prototype, p);
    Object.defineProperty(C.prototype, p, { ...d, set(v) { d.set.call(this, sitio(String(v))); } });
  }
  const enlace = e => {
    const a = e.target.closest && e.target.closest('a[href]'); if (!a) return;
    const h = a.getAttribute('href');
    if (/^(?!https?:|mailto:)[a-z][\w.+-]*:/i.test(h)) { e.preventDefault(); e.stopPropagation(); if (e.type === 'click') cartel(NO); return; }
    if (h.startsWith('/')) a.setAttribute('href', sitio(h));
  };
  for (const t of ['pointerdown', 'focusin', 'click']) document.addEventListener(t, enlace, true);

  // ---- respuestas
  const pide = window.fetch.bind(window), guardado = {};
  const fichero = n => guardado[n] ||= pide(BASE + 'datos/' + n + '.json').then(r => r.json());
  const J = (d, s = 200) => new Response(JSON.stringify(d), { status: s, headers: { 'content-type': 'application/json' } });
  const ahora = lista => lista[Math.min(lista.length - 1, Math.floor(va() / PASO))];
  window.fetch = async (u, o = {}) => {
    const url = new URL(typeof u === 'string' ? u : u.url, location.href);
    if (url.origin !== location.origin) return pide(u, o);
    const p = '/' + (url.pathname.startsWith(RAIZ) ? url.pathname.slice(RAIZ.length) : url.pathname.slice(1));
    if ((o.method || 'GET') !== 'GET') {
      let accion = ''; try { accion = JSON.parse(o.body).action; } catch (e) { /* no es una orden */ }
      const panel = p === '/api/live' && (await fichero('panel'))[accion];
      if (panel && accion === 'gps_info') return J({ ...panel, live: ahora(await fichero('movil')) });
      if (panel) return J(panel);
      if (p === '/api/logout') return J({ ok: true });
      if (p === '/api/invitado/situacion') return J({ movil: { app: true, hace: 8, bateria: 94 } });      // se pregunta cada poco: con el cartel, salía sin parar
      cartel(NO); return J({ error: NO }, 400);
    }
    if (p === '/live.json') return J(ahora(await fichero('directo')));
    const id = url.searchParams.get('id'), vivo = p.startsWith('/api/directo') && id === (await fichero('publico')).vivo;
    if (vivo && p === '/api/directo') { const g = await fichero('grupo'); return J({ ...g.fijo, corredores: ahora(g.pasos) }); }
    if (vivo) { const l = (await fichero('parciales'))[url.searchParams.get('cid')] || []; return J(l.filter(x => x[0] <= va()).pop()?.[1] ?? { parciales: [] }); }
    if (p.startsWith('/api/')) {
      const d = (await fichero(PANEL ? 'dueno' : 'publico')).api[p + url.search.replace(/[?&]_=\d+/, '')];
      return d === undefined ? J({ error: NO }, 404) : J(d);
    }
    if (p.endsWith('/live.json')) return J({ status_label: 'Finalizada' });      // una carrera archivada no tiene directo
    return pide(BASE + p.slice(1), o);
  };

  // ---- ni service worker, ni avisos, ni ubicación
  if ('serviceWorker' in navigator) navigator.serviceWorker.register = () => Promise.reject(new Error(NO));
  try { delete window.PushManager; delete window.Notification; } catch (e) { /* el navegador no deja */ }
  if (navigator.geolocation) for (const f of ['getCurrentPosition', 'watchPosition']) navigator.geolocation[f] = (ok, mal) => { mal && mal({ code: 1, message: NO }); return 0; };

  let quita = 0;
  function cartel(txt) {
    let c = document.getElementById('demo-cartel');
    if (!c) { c = document.createElement('div'); c.id = 'demo-cartel'; c.setAttribute('role', 'status'); document.body.append(c); }
    c.textContent = txt; c.hidden = false; clearTimeout(quita); quita = setTimeout(() => { c.hidden = true; }, 3500);
  }
  document.addEventListener('DOMContentLoaded', () => {
    if (window.parent !== window) return;
    setTimeout(() => location.reload(), DURA - va() + 2000);      // se acabó la grabación: otra vez desde el principio
    const f = document.createElement('a'); f.id = 'demo-franja'; f.href = new URL('..', BASE).href;
    f.textContent = 'Demostración con datos inventados'; document.body.prepend(f);
  });
}
