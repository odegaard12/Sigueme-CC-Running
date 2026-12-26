// Service worker de la web en directo. Con la cobertura cortada (un túnel, el monte, el avión) la página se abre
// igual: el esqueleto, la ruta, el perfil y las teselas del mapa que ya se vieron salen de la caché, y app.js pinta el
// último estado guardado en el móvil. /live.json y lo privado de /api/ no se tocan nunca; de lo público de /api/ solo se guarda la última copia.
const V = 'sigueme-v4';
const DATOS = V + '-datos', TESELAS = V + '-teselas';
const MAX_TESELAS = 700;          // unas decenas de MB como mucho
const SIN_RED = '<!doctype html><html lang="es"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">' +
  '<title>Sin conexión</title><body style="margin:0;background:#0c0f0e;color:#f4f7e6;font:18px system-ui;padding:32px">' +
  '<h1 style="font:400 3rem/1 Impact,sans-serif;color:#d9f24a;text-transform:uppercase">Sin conexión</h1>' +
  '<p>No hay cobertura y esta página aún no estaba guardada en tu móvil. Vuelve a intentarlo cuando tengas red.</p></body></html>';

self.addEventListener('install', () => self.skipWaiting());
self.addEventListener('activate', e => e.waitUntil(
  caches.keys().then(ks => Promise.all(ks.filter(k => !k.startsWith(V)).map(k => caches.delete(k)))).then(() => self.clients.claim())));

const guardar = (c, k, resp) => c.put(k, resp).catch(err => console.log('no se guardó', k.url || k, err.message));
const conTope = (p, ms) => Promise.race([p, new Promise((_, no) => setTimeout(() => no(new Error('tiempo')), ms))]);
const sinConsulta = u => new Request(u.origin + u.pathname);       // los .json llevan ?_=hora: una sola copia por fichero

// las páginas (el directo /d/<id>, rutas…): red primero (5 s si hay copia; sin ella, lo que tarde); si no, la última guardada. «/» sin red lleva al último directo visto
async function pagina(r, u) {
  const c = await caches.open(DATOS), clave = new Request(u.origin + (u.pathname === '/index.html' && !u.search.startsWith('?previa') ? '/' : u.pathname));
  const vuelta = async () => {
    const g = await c.match(clave);
    if (g) return g;
    const l = u.pathname === '/' && await c.match('/__ultimo');
    if (l) return Response.redirect(u.origin + await l.text(), 302);
    return u.pathname === '/' ? c.match(u.origin + '/inicio') : null;
  };
  // se guarda aunque llegue tarde: con cobertura mala de verdad, a los 5 s se decía «Sin conexión» a quien nunca había entrado
  const red = fetch(r).then(resp => {
    if (resp.status === 404 || resp.status === 410) c.delete(clave);      // borrada de verdad: fuera la copia
    if (resp.ok && resp.type === 'basic' && !resp.redirected) {
      guardar(c, clave, resp.clone());
      if (u.pathname.startsWith('/d/')) guardar(c, new Request('/__ultimo'), new Response(u.pathname));
    }
    return resp;
  });
  red.catch(() => {});
  try {
    const resp = await (await vuelta() ? conTope(red, 5000) : red);
    if (resp.status >= 500) return (await vuelta()) || resp;       // el túnel o la Pi caídos contestan rápido con un 5xx: mejor la última copia
    return resp;
  } catch (err) {
    return (await vuelta()) || new Response(SIN_RED, { status: 503, headers: { 'Content-Type': 'text/html; charset=utf-8' } });
  }
}

// lo público que cambia (el directo, las carreras, las rutas): red primero (6 s si hay copia); sin red, el último, marcado con X-Sin-Red para que la página avise
async function estado(r, u) {
  const c = await caches.open(DATOS), clave = new Request(u.origin + u.pathname + u.search);
  const copia = async () => {
    const g = await c.match(clave);
    if (!g) return null;
    const h = new Headers(g.headers); h.set('X-Sin-Red', g.headers.get('Date') || '1');
    return new Response(g.body, { status: 200, headers: h });
  };
  const red = fetch(r).then(resp => {
    if (resp.ok) guardar(c, clave, resp.clone());
    else if (resp.status === 404 || resp.status === 410) c.delete(clave);
    return resp;
  });
  red.catch(() => {});
  try {
    const resp = await (await c.match(clave) ? conTope(red, 6000) : red);
    return resp.status >= 500 ? (await copia()) || resp : resp;
  } catch (err) {
    const g = await copia();
    if (g) return g;
    throw err;
  }
}

// datos de la carrera (ruta, perfil, avituallamientos…): red primero (4 s) y, si no, la copia
async function datos(r, u) {
  const c = await caches.open(DATOS), clave = sinConsulta(u);
  // la respuesta se guarda aunque llegue tarde: si no, con red lenta la copia era siempre la de la carrera ANTERIOR (su trazado
  // con la posición de la nueva). Con copia se esperan 8 s; sin ella, lo que tarde
  const red = fetch(r).then(resp => { if (resp.ok && resp.type === 'basic') guardar(c, clave, resp.clone()); return resp; });
  const g = await c.match(clave);
  if (!g) return red;
  try {
    const resp = await conTope(red, 8000);
    return resp.ok || resp.status === 404 ? resp : g;      // un 5xx no debe tapar la copia guardada
  } catch (err) { red.catch(() => {}); return g; }
}

// ficheros con versión (app.js?v=115), la librería del mapa, las fuentes y las imágenes: de la caché y se renuevan detrás
async function viejoYNuevo(r) {
  const c = await caches.open(DATOS), g = await c.match(r);
  const red = fetch(r).then(async resp => {
    if (!resp.ok || resp.type !== 'basic') return resp;
    const copia = resp.clone();
    if (!g && new URL(r.url).search) await c.delete(r, { ignoreSearch: true });      // la versión nueva sustituye a las viejas: se acumulaban todas
    guardar(c, r, copia); return resp;
  });
  if (g) { red.catch(() => {}); return g; }
  // sin red, una página guardada que pide una versión que ya no está: vale la que haya
  return red.catch(async err => { const otra = await c.match(r, { ignoreSearch: true }); if (otra) return otra; throw err; });
}

// teselas del mapa (Esri, relieve de AWS): las ya vistas salen sin red
let puestas = 0;
async function tesela(r) {
  const c = await caches.open(TESELAS), g = await c.match(r);
  if (g) return g;
  const resp = await fetch(r);
  // solo respuestas legibles: una opaca (sin CORS) cuenta como ~7 MB de cuota y 700 llenaban el espacio de
  // la web, rompiendo la copia sin cobertura. Los dos servidores de teselas mandan CORS, y el mapa las pide así.
  if (resp.ok) {
    guardar(c, r, resp.clone());
    if (++puestas % 40 === 0) c.keys().then(ks => ks.slice(0, Math.max(0, ks.length - MAX_TESELAS)).forEach(k => c.delete(k)));
  }
  return resp;
}

self.addEventListener('fetch', e => {
  const r = e.request;
  if (r.method !== 'GET') return;
  const u = new URL(r.url), p = u.pathname;
  if (u.origin !== location.origin) {
    if (/^(server\.arcgisonline\.com|s3\.amazonaws\.com)$/.test(u.hostname)) e.respondWith(tesela(r));
    return;
  }
  if (['/api/directo', '/api/carreras', '/api/rutas-publicas', '/api/ruta-publica'].includes(p)) { e.respondWith(estado(r, u)); return; }
  if (p.startsWith('/api/') || p === '/live.json' || p.startsWith('/admin') || p === '/sw.js') return;
  if (r.mode === 'navigate') {
    if (!/\.(gpx|png|jpg|svg|json|geojson)$/.test(p)) e.respondWith(pagina(r, u));      // cualquier página de la web (no /api/ ni /admin, que salen antes)
    return;
  }
  if (/\.(json|geojson)$/.test(p)) e.respondWith(datos(r, u));
  else if (u.search.startsWith('?v=') || p.startsWith('/lib/') || p.startsWith('/fonts/') || /\.(png|jpg|jpeg|svg|woff2)$/.test(p)) e.respondWith(viejoYNuevo(r));
});
