// ---------- Estado y utilidades de la ruta ----------
let routeGeojson = null;
let routeBounds = null;      // [west, south, east, north]
let routeLatLon = [];        // [[lat,lon], ...]
let routeCumKm = [];         // km acumulados en cada punto de routeLatLon
let totalRouteKm = 0;
let aidStations = [];

// números en formato español: 102,1 km, 11,8 km/h
const num = (v, dec = 1) => (v == null || v === '' || isNaN(v)) ? '—'
  : Number(v).toLocaleString('es-ES', { minimumFractionDigits: dec, maximumFractionDigits: dec });
const miles = v => String(Math.round(Number(v))).replace(/\B(?=(\d{3})+(?!\d))/g, '.');
const numKm = v => (v == null || v === '' || isNaN(v)) ? '—'
  : Number(v).toLocaleString('es-ES', { minimumFractionDigits: 0, maximumFractionDigits: 1 });
const entero = v => (v == null || v === '' || isNaN(v)) ? '—' : String(Math.round(v));

// Datos pedidos desde el <head> (index.html) para no esperar a la librería
// del mapa. Si no están (o fallaron), se piden aquí.
// Todo lo propio de la carrera viene de carrera.json (nombre, fecha, hora de
// salida, límite, km mínimos para meta, corredor y bici): el código vale para
// cualquier carrera. Estos son los valores si falta algo.
// quien pide menos movimiento en el sistema no ve animaciones de cámara
const QUIETO = window.matchMedia && matchMedia('(prefers-reduced-motion: reduce)').matches;

let relojSondeo = null, ritmoActual = 0;
const ARCHIVADA = !!document.querySelector('meta[name="archivo"]');
function ritmoSondeo(ms) {
  if (ARCHIVADA || ms === ritmoActual) return;
  clearInterval(relojSondeo);
  relojSondeo = setInterval(pollLive, ms);
  ritmoActual = ms;
}

let CARRERA = {
  nombre: '', lugar: '', fecha: '', modalidad: '', hora_salida: '08:30', limite_h: null,
  zona_horaria: 'Europe/Madrid', km_minimos_meta: null, corredor: { nombre: '', dorsal: '' }, bici: null,
};
const esc = t => String(t ?? '').replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
const kmMinimosMeta = () => CARRERA.km_minimos_meta || 0.8 * (totalRouteKm || 100);
function diaCarrera() {
  if (!CARRERA.fecha) return '';
  const d = new Date(CARRERA.fecha + 'T12:00:00');
  return isNaN(d) ? '' : d.toLocaleDateString('es-ES', { weekday: 'long', day: '2-digit', month: '2-digit', ...(d.getFullYear() === new Date().getFullYear() ? {} : { year: 'numeric' }) }).replace(',', '');
}
// lo que falta para la salida, con la hora de la carrera y no la de quien mira
function msHastaSalida() {
  const t = Date.parse(CARRERA.fecha + 'T' + CARRERA.hora_salida + ':00Z');
  return isNaN(t) ? 0 : t + t - Date.parse(new Date(t).toLocaleString('sv-SE', { timeZone: CARRERA.zona_horaria }).replace(' ', 'T') + 'Z') - Date.now();
}
function pintarCarrera() {
  const c = CARRERA, corredor = c.corredor || {};
  const sl = document.getElementById('stat-limite');
  if (sl && (!sl.textContent || /^[\d.,]+ h$/.test(sl.textContent))) { sl.textContent = c.limite_h ? String(c.limite_h).replace('.', ',') + ' h' : ''; sl.parentElement.hidden = !c.limite_h; }
  // el nombre de la carrera como titular y el del sitio (del dominio) en la barra
  const tcd = document.getElementById('titulo-cd');
  if (tcd && c.nombre) tcd.textContent = c.nombre;
  const hostSitio = location.hostname.replace(/^www\./, '').split('.')[0], mcd = document.getElementById('marca-sitio');
  if (mcd && hostSitio && !/^[\d.]+$/.test(location.hostname) && location.hostname !== 'localhost') mcd.textContent = hostSitio;
  // ?v= cambia al subir otra foto desde el panel: así nadie ve la vieja
  document.querySelectorAll('img[src^="rider.png"]').forEach(i => {
    i.src = 'rider.png?v=' + (Number(c.avatar_v) || 5);
    i.alt = 'Foto de ' + (corredor.nombre || 'corredor');
  });
  const nombre = document.getElementById('ficha-nombre');
  if (nombre && corredor.nombre) nombre.textContent = corredor.nombre;
  const sub = document.getElementById('ficha-sub');
  if (sub) sub.textContent = [corredor.club, corredor.categoria].filter(Boolean).join(' · ');
  const dorsal = document.getElementById('ficha-dorsal');
  if (dorsal && corredor.dorsal) { document.getElementById('ficha-dorsal-n').textContent = corredor.dorsal; dorsal.hidden = false; }
  // la carrera, en una línea: solo lo que tiene dato
  const datos = document.getElementById('ficha-carrera');
  if (datos) {
    const fecha = c.fecha ? new Date(c.fecha + 'T12:00').toLocaleDateString('es-ES', { day: 'numeric', month: 'long', ...(c.fecha.startsWith(new Date().getFullYear()) ? {} : { year: 'numeric' }) }) : '';
    datos.textContent = [c.modalidad, c.distancia_km ? num(c.distancia_km, c.distancia_km % 1 ? 1 : 0) + ' km' : '', c.desnivel_m ? '+' + miles(c.desnivel_m) + ' m' : '',
      [fecha, c.hora_salida ? 'salida a las ' + c.hora_salida : ''].filter(Boolean).join(', '), c.limite_h ? 'límite ' + String(c.limite_h).replace('.', ',') + ' h' : ''].filter(Boolean).join(' · ');
  }
  const bici = document.getElementById('ficha-bici');
  if (bici && c.bici && c.bici.modelo) {
    document.getElementById('ficha-bici-modelo').textContent = c.bici.modelo;
    const dl = document.getElementById('ficha-specs');
    dl.textContent = '';
    Object.entries(c.bici.piezas || {}).forEach(([k, v]) => {
      const fila = document.createElement('div'), dt = document.createElement('dt'), dd = document.createElement('dd');
      dt.textContent = k; dd.textContent = v; fila.append(dt, dd); dl.append(fila);
    });
    bici.hidden = false;
  }
  const pie = document.getElementById('pie-carrera');
  if (pie) pie.textContent = [c.nombre, c.lugar && !String(c.nombre || '').toLowerCase().includes(String(c.lugar).toLowerCase()) ? c.lugar : ''].filter(Boolean).join(' · ');
}

function precargado(nombre, respaldo) {
  const p = window.__datos && window.__datos[nombre];
  if (p) {
    delete window.__datos[nombre];
    // ⚠️ esa petición no tiene tiempo límite: si al abrir la web la conexión
    // se quedaba colgada, el primer poll no acababa nunca y, con el cerrojo
    // puesto, ya no se pedía nada más (web congelada y sin aviso)
    // los 10 s cuentan desde que se abrió la página, que es cuando se pidió
    const tope = new Promise(r => setTimeout(() => r(null), Math.max(2000, 10000 - performance.now())));
    return Promise.race([p, tope]).then(v => v || respaldo());
  }
  return respaldo();
}

function haversineKm(a, b) {
  const R = 6371;
  const toRad = x => x * Math.PI / 180;
  const dLat = toRad(b[0] - a[0]);
  const dLon = toRad(b[1] - a[1]);
  const h = Math.sin(dLat / 2) ** 2 + Math.cos(toRad(a[0])) * Math.cos(toRad(b[0])) * Math.sin(dLon / 2) ** 2;
  return 2 * R * Math.asin(Math.sqrt(h));
}

// ⚠️ La ruta es CIRCULAR: salida y meta son el mismo sitio, y hay tramos que
// se repiten. Quedarse con el punto más cercano a secas hacía que al llegar a
// meta el recorrido se leyera como "km 0" (el trazado de ida pasa por ahí),
// así que no se detectaba la llegada. Solución: entre todos los candidatos
// igual de cerca (±50 m), se elige el que esté más pegado a lo que ya llevaba
// recorrido. Con eso el progreso avanza siempre hacia delante.
let ultimoKmConocido = 0;
let anclaDelGps = false;   // ultimoKmConocido viene del ciclocomputador, no de la ruta
let largoLinea = 0;
let factorKm = 1;

function projectOntoRoute(lat, lon) {
  if (routeLatLon.length < 2) return { distKm: Infinity, alongKm: 0 };
  const candidatos = [];
  let mejorDist = Infinity;
  for (let i = 0; i < routeLatLon.length - 1; i++) {
    const a = routeLatLon[i], b = routeLatLon[i + 1];
    const segKm = haversineKm(a, b) || 1e-9;
    const abx = b[1] - a[1], aby = b[0] - a[0];
    const apx = lon - a[1], apy = lat - a[0];
    const t = Math.max(0, Math.min(1, (apx * abx + apy * aby) / (abx * abx + aby * aby || 1e-12)));
    const projLat = a[0] + t * aby, projLon = a[1] + t * abx;
    const distKm = haversineKm([lat, lon], [projLat, projLon]);
    if (distKm < mejorDist) mejorDist = distKm;
    candidatos.push({ distKm, alongKm: routeCumKm[i] + t * segKm });
  }
  // ultimoKmConocido va en km oficiales; aquí se compara en km de la línea
  const ancla = ultimoKmConocido / (factorKm || 1);
  const cerca = candidatos.filter(c => c.distKm <= mejorDist + 0.05);
  // ida y vuelta: en la vuelta el tramo de la ida está igual de cerca (y ganaba por ir antes). Como
  // en la app: de lo que no va hacia atrás, la PRIMERA pasada (menor km, así tampoco salta a una
  // pasada posterior por el mismo sitio); si no hay nada por delante, el más cercano al último km
  // ⚠️ con el ancla del GPS (quien abre la web a mitad de carrera) NO: esa distancia suele pasarse algo, el paso de verdad quedaba
  // «por detrás» y ganaba el siguiente (en dos vueltas de 5 km, del km 3 al 8). Ahí vale el más cercano al ancla
  const adelante = anclaDelGps ? [] : cerca.filter(c => c.alongKm >= ancla - 0.02);
  if (adelante.length) return adelante.reduce((a, b) => (b.alongKm < a.alongKm ? b : a));
  let best = cerca[0];
  for (const c of cerca) {
    if (Math.abs(c.alongKm - ancla) < Math.abs(best.alongKm - ancla)) best = c;
  }
  return best;
}

// Dado un km sobre la ruta, interpola su posición [lat, lon].
function pointAtKm(km) {
  if (!routeLatLon.length) return null;
  let i = 0;
  while (i < routeCumKm.length - 1 && routeCumKm[i + 1] < km) i++;
  const a = routeLatLon[i], b = routeLatLon[Math.min(i + 1, routeLatLon.length - 1)];
  const segKm = routeCumKm[Math.min(i + 1, routeCumKm.length - 1)] - routeCumKm[i] || 1e-9;
  const t = Math.max(0, Math.min(1, (km - routeCumKm[i]) / segKm));
  return [a[0] + t * (b[0] - a[0]), a[1] + t * (b[1] - a[1])];
}

// ⚠️ Por qué los popups no se abrían (dos trampas encadenadas):
//  1. MapLibre v4 se niega a abrir el popup de un marcador «tapado» por el
//     relieve, y da por tapado casi todo lo que va pegado al suelo. Por eso
//     moverRelieve le quita esa comprobación, que además frenaba la gráfica.
//  2. El clic también llega al mapa y, con closeOnClick (por defecto), cierra
//     el popup en el mismo gesto -> closeOnClick:false.
const marcadoresConPopup = [];

function nuevoPopup(offset) {
  return new maplibregl.Popup({ offset, closeOnClick: false });
}

function pulsarAbrePopup(marcador, elemento, nombre) {
  // MapLibre los llama a todos «Map marker»: a un lector de pantalla hay que decirle qué es cada uno
  elemento.setAttribute('role', 'button'); elemento.setAttribute('aria-label', nombre);
  elemento.style.cursor = 'pointer';
  // Se abre en un setTimeout(0) a propósito: así corre DESPUÉS de todos los
  // manejadores del clic (el propio de MapLibre incluido) y el estado final es
  // siempre "abierto", sin depender de si MapLibre lo abrió, lo cerró o las
  // dos cosas.
  // Hay que usar togglePopup() y no popup.addTo(mapa): el popup de un marcador
  // no tiene coordenadas propias, se las pone el marcador al abrirlo. Con
  // addTo() directo, isOpen() decía "true" pero no se pintaba nada.
  // isOpen() no sirve de guarda: los popups nacen con _map puesto (isOpen
  // true) pero sin coordenadas, así que "están abiertos" sin pintarse nada.
  // Lo que vale es mirar si su nodo está de verdad en la página; si no lo
  // está, se limpia el estado fantasma y se abre con togglePopup(), que es
  // quien le pasa las coordenadas del marcador.
  const abrir = () => setTimeout(() => {
    const popup = marcador.getPopup();
    if (!popup) return;
    // cerrar los demás SIEMPRE y primero: si se comprueba antes si este ya
    // está abierto, se salía por ahí y el anterior se quedaba abierto
    marcadoresConPopup.forEach(m => {
      if (m === marcador) return;
      const p = m.getPopup();
      if (p) p.remove();
    });
    const visible = popup._container && popup._container.parentNode;
    if (!visible) marcador.togglePopup();
  }, 0);
  marcadoresConPopup.push(marcador);
  elemento.addEventListener('click', abrir);
  elemento.addEventListener('touchend', abrir, { passive: true });
  return marcador;
}

// Chincheta de color macizo: probada la versión oscura y sobre el satélite se
// leía mucho peor, así que el color manda y el número va calado en negro.
function aidPinSVG(color, label) {
  const size = /^\d+$/.test(label) ? 10 : 9;
  return `
    <svg width="26" height="34" viewBox="0 0 26 34" xmlns="http://www.w3.org/2000/svg">
      <path d="M13 0C5.8 0 0 5.8 0 13c0 9.5 13 21 13 21s13-11.5 13-21C26 5.8 20.2 0 13 0z"
            fill="${color}" stroke="#0b1210" stroke-width="1.5"/>
      <circle cx="13" cy="13" r="8.5" fill="#0b1210"/>
      <text x="13" y="${13 + size / 2 - 1}" text-anchor="middle" font-size="${size}" font-weight="700" fill="${color}">${label}</text>
    </svg>`;
}

// Mezcla un color con el gris del panel: sirve para pintar lo que aún no se ha
// recorrido "apagado" pero sin perder de qué color es esa rampa.
function colorApagado(hex) {
  const n = parseInt(hex.slice(1), 16);
  // solo un 15 % del color: con más, lo que falta parecía ya recorrido
  const mezcla = (c, gris) => Math.round(c * 0.22 + gris * 0.78);
  const r = mezcla((n >> 16) & 255, 0x2b);
  const g = mezcla((n >> 8) & 255, 0x32);
  const b = mezcla(n & 255, 0x2e);
  return 'rgb(' + r + ',' + g + ',' + b + ')';
}

function traveledIndex(alongKm) {
  let idx = 0;
  while (idx < routeCumKm.length - 1 && routeCumKm[idx + 1] <= alongKm) idx++;
  return idx;
}

// ---------- Mapa 3D (MapLibre + satélite + terreno) ----------
let map3d = null;
let mapReady = false;
let riderMarkerEl = null;
let riderMarkerPos = null;
let tamanoCorredorActual = 0;
const map3dDiv = document.getElementById('map3d');
const btnRecenter = document.getElementById('btn-recenter');
if (btnRecenter) {
  btnRecenter.innerHTML = '<svg aria-hidden="true" width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round">' +
    '<circle cx="12" cy="12" r="7.2"/><path d="M12 1.8v3M12 19.2v3M1.8 12h3M19.2 12h3"/><circle class="punto" cx="12" cy="12" r="3.6" stroke="none"/></svg><span class="t">Seguir</span>';
}
const geoHint = document.getElementById('geo-hint');

// Compartir: en el móvil abre el menú de compartir (WhatsApp, etc.); en el PC
// copia el enlace. La vista previa sale de las etiquetas og: del <head>.
const botonCompartir = document.getElementById('compartir');
if (botonCompartir) {
  botonCompartir.addEventListener('click', async () => {
    const datos = { title: document.title, text: ARCHIVADA ? 'Mira mi carrera' : 'Sígueme en directo', url: location.href.split('#')[0] };
    if (navigator.share) { try { await navigator.share(datos); return; } catch (e) { if (e.name === 'AbortError') return; } }
    try {
      await navigator.clipboard.writeText(datos.url);
      const t = botonCompartir.querySelector('.t');
      botonCompartir.classList.add('hecho'); t.textContent = 'Enlace copiado';
      setTimeout(() => { botonCompartir.classList.remove('hecho'); t.textContent = 'Compartir'; }, 1800);
    } catch (e) { prompt('Copia este enlace:', datos.url); }
  });
}

const botonFicha = document.getElementById('ver-ficha');
if (botonFicha) {
  botonFicha.addEventListener('click', () => {
    const ficha = document.getElementById('ficha');
    ficha.hidden = !ficha.hidden;
    botonFicha.setAttribute('aria-expanded', ficha.hidden ? 'false' : 'true');
    // OJO: cambiar textContent del botón borraba la foto que lleva dentro.
    // Solo se toca el <span> del texto.
    document.getElementById('ver-ficha-txt').textContent = ficha.hidden ? 'Mi ficha' : 'Cerrar';
    if (!ficha.hidden) { ficha.scrollIntoView({ behavior: QUIETO ? 'auto' : 'smooth', block: 'nearest' }); misCarreras(); }
  });
}

// Mi ficha: lo que suman mis carreras y la lista, para saltar de una a otra. Se pide al abrirla, una vez.
let carrerasPedidas = false;
async function misCarreras() {
  if (carrerasPedidas) return;
  carrerasPedidas = true;
  let l;
  try { const r = await fetch('/api/carreras'); if (!r.ok) throw 0; l = (await r.json()).carreras || []; }
  catch (e) { carrerasPedidas = false; return; }      // sin cobertura: se queda lo de esta carrera, y al abrirla otra vez se prueba de nuevo
  if (!l.length) return;
  const suma = k => l.reduce((a, c) => a + (Number(c[k]) || 0), 0), total = document.getElementById('ficha-total'), lista = document.getElementById('ficha-lista');
  [['Carreras', l.length], ['Kilómetros', miles(Math.round(suma('distancia_km')))], ['Subida', '+' + miles(Math.round(suma('desnivel_m'))) + ' m'], ['Tiempo', Math.round(suma('tiempo_s') / 3600) + ' h']].forEach(([k, v]) => {
    const fila = document.createElement('div'), dt = document.createElement('dt'), dd = document.createElement('dd');
    dt.textContent = k; dd.textContent = v; fila.append(dt, dd); total.append(fila);
  });
  l.slice(0, 6).forEach(c => {
    const aqui = location.pathname.split('/').includes(c.slug), li = document.createElement('li'), a = document.createElement(aqui ? 'span' : 'a');
    if (aqui) a.setAttribute('aria-current', 'page'); else a.href = '/' + c.slug + '/';
    const pon = (cl, t) => { const s = document.createElement('span'); s.className = cl; s.textContent = t; a.append(s); };
    pon('mini', ''); a.firstChild.append(window.trazaSvg(c.traza)); pon('nombre', c.nombre || c.slug);
    pon('cuando', [c.fecha ? new Date(c.fecha + 'T12:00').toLocaleDateString('es-ES', { day: 'numeric', month: 'short', year: 'numeric' }) : '', c.modalidad].filter(Boolean).join(' · '));
    pon('cifras', [c.distancia_km ? num(c.distancia_km) + ' km' : '', c.desnivel_m ? '+' + miles(c.desnivel_m) + ' m' : ''].filter(Boolean).join(' · '));
    pon('tiempo', c.tiempo_s ? fmtHM(c.tiempo_s) : '');
    li.append(a); lista.append(li);
  });
  total.hidden = document.getElementById('ficha-otras').hidden = false;
}

// mientras llegan el mapa y las fotos: el recorrido dibujado con lo que ya se tiene (una rueda no dice nada), justo donde irá
let croquis = null;
const HUECO_MAPA = () => ({ top: 56, bottom: innerWidth < 900 ? 112 : 132, left: 0, right: 0 });      // lo que tapan los botones y el perfil
function pintarCroquis() {
  const tapa = document.getElementById('cargando');
  if (!tapa || tapa.classList.contains('fuera') || routeLatLon.length < 2) return;
  if (!croquis) {
    croquis = window.croquisMapa(tapa, routeLatLon.map(p => [p[1], p[0]]), { margen: 30, arriba: HUECO_MAPA().top, abajo: HUECO_MAPA().bottom });
    const nuevo = t => document.createElementNS('http://www.w3.org/2000/svg', t), hecho = nuevo('path'), c = nuevo('circle');
    hecho.setAttribute('class', 'hecho'); c.setAttribute('r', 9); c.setAttribute('hidden', ''); croquis.svg.append(hecho, c);
    croquis.alCambiar = pintarCroquis;
    tapa.classList.add('con-croquis');
  }
  if (riderMarkerPos) {
    const [x, y] = croquis.punto([riderMarkerPos[1], riderMarkerPos[0]]), c = croquis.svg.lastChild;
    c.setAttribute('cx', x.toFixed(1)); c.setAttribute('cy', y.toFixed(1)); c.removeAttribute('hidden');
  }
  // lo recorrido, ya en azul como en el mapa: con el punto solo no se sabía por dónde había salido
  const hechos = currentKm > 0 ? routeLatLon.slice(0, traveledIndex(currentKm / (factorKm || 1)) + 1) : [];
  croquis.svg.querySelector('.hecho').setAttribute('d', hechos.length > 1 ? 'M' + hechos.map(p => croquis.punto([p[1], p[0]]).map(v => v.toFixed(1))).join('L') : '');
}

const tapado = () => { const t = document.getElementById('cargando'); return !!t && !t.classList.contains('fuera'); };
function quitarPantallaDeCarga() {
  if (!tapado()) return;
  document.getElementById('cargando').classList.add('fuera');      // se queda oculta: el aviso de mapa roto la reutiliza
  entrarEn3D();
  // tras un minuto funcionando, una pérdida de WebGL dentro de horas vuelve a tener sus reintentos
  setTimeout(() => { if (mapReady) intentosDeMapa = 0; }, 60000);
}

// El mapa sale plano, igual que el dibujo que había, y se inclina a la vez que crece el relieve. Si va alguien en directo, la
// cámara se va con él desde ahí.
function entrarEn3D() {
  if (!mapReady) return;
  if (map3d.getTerrain() || map3d.areTilesLoaded()) relieveVivo();
  if (!chinchetasPuestas) return;
  if (enDirecto) autoSeguirDirecto();
  if (!vista3d || tocoElMapa || volando || map3d.getPitch() > 1) return;
  if (siguiendo) { if (!map3d.isMoving()) map3d.jumpTo({ pitch: 50, bearing: -20 }); return; }
  rutaEntera(1500);
}

// Posición del sol (aproximada, sin ecuación del tiempo): sirve para que las sombras del relieve vayan con la hora real.
function posicionSol(lat, lon, fecha) {
  const rad = Math.PI / 180;
  const dia = (fecha - Date.UTC(fecha.getUTCFullYear(), 0, 0)) / 864e5;
  const decl = -23.44 * rad * Math.cos(2 * Math.PI / 365 * (dia + 10));
  const hSolar = fecha.getUTCHours() + fecha.getUTCMinutes() / 60 + lon / 15;
  const h = (hSolar - 12) * 15 * rad, la = lat * rad;
  const alt = Math.asin(Math.sin(la) * Math.sin(decl) + Math.cos(la) * Math.cos(decl) * Math.cos(h));
  const az = Math.atan2(Math.sin(h), Math.cos(h) * Math.sin(la) - Math.tan(decl) * Math.cos(la)) + Math.PI;
  return { az: ((az / rad) % 360 + 360) % 360, alt: alt / rad };
}

function ponerSombras() {
  if (repitiendo || !map3d || !map3d.getSource('terrain')) return;
  const c = routeBounds ? [(routeBounds[1] + routeBounds[3]) / 2, (routeBounds[0] + routeBounds[2]) / 2] : [map3d.getCenter().lat, map3d.getCenter().lng];
  const sol = posicionSol(c[0], c[1], new Date());
  const fuerza = sol.alt > 0 ? Math.min(0.55, 0.15 + sol.alt / 120) : 0.1;      // de noche, casi sin sombras
  const paint = { 'hillshade-illumination-direction': Math.round(sol.az), 'hillshade-exaggeration': fuerza };
  if (map3d.getLayer('sombras')) {
    for (const k in paint) map3d.setPaintProperty('sombras', k, paint[k]);
    map3d.setLayoutProperty('sombras', 'visibility', 'visible');
  } else {
    map3d.addLayer({ id: 'sombras', type: 'hillshade', source: 'terrain',
      paint: Object.assign({ 'hillshade-illumination-anchor': 'map', 'hillshade-shadow-color': 'rgba(0,0,0,0.9)',
        'hillshade-highlight-color': 'rgba(255,255,255,0.3)', 'hillshade-accent-color': 'rgba(0,0,0,0.25)' }, paint) },
      map3d.getLayer('route-line') ? 'route-line' : undefined);
  }
}

// El relieve se monta casi plano y debajo de la tapa: montarlo a la vista daba un parón de medio segundo justo al empezar a inclinarse.
function montarRelieve() {
  if (repitiendo || map3d.getTerrain()) return false;
  window.moverRelieve(map3d, 'terrain', 0, 0.01, 0); ponerSombras();
  return true;
}
// (en la repetición solo si ya estaba puesto: dándole antes de que el mapa acabara de cargar entraba a mitad; lo pone ella al acabar)
// En 2D se queda casi plano en vez de quitarse: con los montes levantados y vistos desde arriba, el trazado salía torcido.
let turnoRelieve = 0;
function relieveVivo(ms = 1600) {
  const m = map3d, t = m.getTerrain(), mio = ++turnoRelieve;
  if (repitiendo && (rep.plano || !t)) return;
  window.moverRelieve(m, 'terrain', t ? t.exaggeration : 0.01, vista3d ? 1.4 : 0.01, ms, null, () => m === map3d && mio === turnoRelieve);
  ponerSombras();
}
setInterval(() => { if (mapReady && map3d.getLayer('sombras')) ponerSombras(); }, 10 * 60 * 1000);       // el sol se mueve

function buildMap3D() {
  map3d = new maplibregl.Map({
    transformRequest: window.alturasLimpias,
    container: 'map3d',
    // Satélite (Esri World Imagery, gratis, sin API key) drapeado sobre el
    // terreno real (AWS terrain-rgb) -> esto se ve como 3D real, no un mapa
    // de calles inclinado.
    style: {
      version: 8,
      sources: {
        satellite: {
          type: 'raster',
          tiles: ['https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}'],
          tileSize: 256,
          attribution: 'Imágenes © Esri, Maxar, Earthstar Geographics y la comunidad de usuarios GIS'
        },
        terrain: {
          type: 'raster-dem',
          tiles: ['https://s3.amazonaws.com/elevation-tiles-prod/terrarium/{z}/{x}/{y}.png'],
          tileSize: 256,
          encoding: 'terrarium',
          maxzoom: 14
        }
      },
      layers: [{ id: 'satellite', type: 'raster', source: 'satellite' }],
      sky: { 'sky-color': '#0f1b2a', 'horizon-color': '#28455c', 'fog-color': '#0c0f0e', 'sky-horizon-blend': 0.8, 'horizon-fog-blend': 0.6 }
    },
    // el terreno NO va en el estilo inicial: se enciende cuando ya se ve el
    // mapa (abajo, en 'idle'). Pedir a la vez satélite + modelo de elevación
    // era lo que hacía la primera carga tan lenta.
    pitch: 50,
    bearing: -20,
    maxPitch: 62,
    // El satélite de Esri se queda sin fotos a partir de cierto acercamiento y
    // salía el cartel de "mapa no disponible". Con este tope nunca se pasa de
    // donde hay imagen.
    maxZoom: 17.5,
    center: [-3.7, 40.4],          // la península; enseguida encuadra la ruta
    zoom: 11,
    // con un dedo (o la rueda) se desliza la página y con dos (o Ctrl y la rueda) se mueve el mapa: si no, es imposible
    // bajar a ver lo demás sin arrastrarlo
    cooperativeGestures: true,
    // los avisos de MapLibre vienen en inglés ("Use two fingers…")
    locale: {
      'CooperativeGesturesHandler.WindowsHelpText': 'Usa Ctrl + rueda para hacer zoom',
      'CooperativeGesturesHandler.MacHelpText': 'Usa ⌘ + rueda para hacer zoom',
      'CooperativeGesturesHandler.MobileHelpText': 'Mueve el mapa con dos dedos',
      'NavigationControl.ZoomIn': 'Acercar',
      'NavigationControl.ZoomOut': 'Alejar',
      'NavigationControl.ResetBearing': 'Volver al norte',
      'Map.Title': 'Mapa'
    },
    fadeDuration: 0,
    maxTileCacheSize: 60,
    refreshExpiredTiles: false,
    // la atribución de Esri se quita del mapa (tapaba el perfil) y se pone
    // como texto en el pie de página, que cumple igual
    attributionControl: false
  });
  // con ratón, + y −: la rueda baja la página. En el móvil se acerca con dos dedos
  if (window.matchMedia('(pointer: fine)').matches) map3d.addControl(new maplibregl.NavigationControl({ showCompass: false }), 'top-right');

  map3d.on('error', e => console.error('map3d error:', e && e.error));

  // ⚠️ Safari (WebKit): si el mapa termina de pintarse fuera de la pantalla, al bajar hasta él sale en negro
  // (solo los marcadores) hasta que algo lo repinta. Se repinta al entrar en pantalla y al volver a la pestaña.
  if ('IntersectionObserver' in window) {
    new IntersectionObserver(es => { if (es.some(e => e.isIntersecting)) map3d.triggerRepaint(); }).observe(map3d.getContainer());
  }
  document.addEventListener('visibilitychange', () => { if (!document.hidden) map3d.triggerRepaint(); });

  // el mapa plano ya está pintado: se monta el relieve, si no lo estaba ya, y fuera la tapa. Como mucho se espera segundo y medio.
  const este = map3d;
  let avisado = false;
  const listo = () => {
    if (este !== map3d || avisado) return;
    avisado = true;
    if (!tapado()) { if (!map3d.getTerrain()) relieveVivo(); return; }
    if (map3d.getTerrain() || !montarRelieve()) { quitarPantallaDeCarga(); return; }
    map3d.once('idle', quitarPantallaDeCarga);
    setTimeout(quitarPantallaDeCarga, 1500);
  };
  map3d.once('idle', listo);

  // Red de seguridad: si el mapa no llega nunca a estar del todo quieto
  // (teselas que tardan, cobertura mala), 'idle' no salta y la pantalla de
  // carga se quedaba puesta tapando el mapa. A los 8 s se quita igual.
  setTimeout(quitarPantallaDeCarga, 8000);
  // ⚠️ Antes se quitaba 1,5 s después de 'load' y se veía el mapa pintándose:
  // primero el color plano, luego las teselas a trozos (parecía que la pantalla
  // se ponía verde y de golpe azul). Ahora se espera a que las teselas estén
  // DE VERDAD cargadas, comprobándolo cada cuarto de segundo.
  map3d.on('load', () => {
    const esperar = setInterval(() => {
      if (map3d.areTilesLoaded()) {
        clearInterval(esperar);
        listo();
      }
    }, 250);
    setTimeout(() => clearInterval(esperar), 8000);
  });

  // con el estilo basta: 'load' espera a todas las fotos, y con mala cobertura el recorrido tardaba 10 s más en salir (y a los 20 s
  // se tiraba el mapa a medio cargar)
  map3d.once('style.load', () => {
    map3d.addSource('route', { type: 'geojson', data: { type: 'Feature', geometry: { type: 'LineString', coordinates: [] } } });
    map3d.addLayer({
      id: 'route-line', type: 'line', source: 'route',
      layout: { 'line-join': 'round', 'line-cap': 'round' },
      paint: { 'line-color': '#d9f24a', 'line-width': 5, 'line-opacity': 0.95 }
    });

    // lo recorrido, hasta debajo de la foto: la ruta entera otra vez, y el degradado dice hasta dónde se ve (drawTraveledLine)
    map3d.addSource('traveled', { type: 'geojson', lineMetrics: true, data: { type: 'Feature', geometry: { type: 'LineString', coordinates: [] } } });
    map3d.addLayer({
      id: 'traveled-line', type: 'line', source: 'traveled',
      layout: { 'line-join': 'round', 'line-cap': 'round' },
      paint: { 'line-width': 6, 'line-gradient': degradado(0) }
    });

    mapReady = true;
    ajustarTamanoCorredor();
    onMapReady();
  });

  // la foto del corredor crece al acercar y encoge al alejar: a zoom de toda
  // la ruta tapaba media provincia
  map3d.on('zoom', ajustarTamanoCorredor);
  // arrastrar el mapa = quiere mirar otra cosa: se deja de seguir
  map3d.on('dragstart', () => marcarSiguiendo(false));
  // con las flechas del teclado, igual: la cámara volvía al corredor en cada paso y no había forma de mirar otra cosa
  map3d.getCanvas().addEventListener('keydown', e => { if (/^Arrow/.test(e.key)) { tocoElMapa = true; marcarSiguiendo(false); } });
}

let chinchetasPuestas = false;

// ⚠️ Visto en pruebas: a veces el mapa se queda a medias (el estilo nunca
// termina de montarse) y, como la pantalla de carga se quita a los 8 s, el
// resultado es un recuadro negro sin chinchetas y sin ningún aviso. También
// puede pasar en el móvil si el navegador se lleva por delante el contexto
// gráfico al cambiar de app. Este vigilante lo detecta y rehace el mapa.
let intentosDeMapa = 0, temporizadorRevisar = null;
let lienzoActual = null;
let revisarActual = null;
const alPerderContexto = () => rehacerMapa('contexto gráfico perdido');

function montarMapa() {
  try {
    buildMap3D();
  } catch (e) {
    console.warn('mapa:', e && e.message);
    avisoMapaRoto();      // sin gráficos 3D se quedaba «Cargando el mapa…» para siempre
    return;
  }
  // si el contexto gráfico se pierde (cambiar de app, memoria baja), rehacer.
  // ⚠️ map3d.remove() también lo pierde (y el aviso llega un instante
  // después): sin desengancharlo antes, cada rehacer contaba como DOS fallos
  // y a la segunda salía "no se pudo cargar el mapa".
  lienzoActual = map3d.getCanvas();
  if (lienzoActual) lienzoActual.addEventListener('webglcontextlost', alPerderContexto);
  // ⚠️ Con la pestaña en segundo plano el navegador congela el dibujado y el
  // mapa NO se monta hasta que se mira: eso no es un fallo y no hay que
  // rehacer nada. Se comprueba solo con la página a la vista.
  // ⚠️ Solo cuenta si el mapa NO llegó a arrancar ('load'). Antes también
  // miraba isStyleLoaded(), que da falso mientras quedan teselas por bajar:
  // con cobertura lenta (medido a 400 kbit/s) destruía a los 12 s un mapa que
  // ya funcionaba, y lo volvía a descargar dos veces.
  const revisar = () => {
    if (document.hidden) return;
    if (!mapReady) rehacerMapa('el mapa no terminó de cargar');
  };
  clearTimeout(temporizadorRevisar);
  temporizadorRevisar = setTimeout(revisar, 20000);
  revisarActual = revisar;
}

// UNA sola escucha: si se ponía dentro de montarMapa, cada mapa rehecho añadía
// otra, y al volver a la pestaña saltaban todas y gastaban los reintentos
document.addEventListener('visibilitychange', () => {
  if (!document.hidden && !mapReady && revisarActual) {
    clearTimeout(temporizadorRevisar);
    temporizadorRevisar = setTimeout(revisarActual, 20000);
  }
});

function avisoMapaRoto() {
  // Si ni rehaciéndolo arranca (móvil sin memoria, WebGL agotado), mejor
  // decirlo claro que dejar un recuadro negro para siempre.
  const tapa = document.getElementById('cargando');
  if (!tapa) return;
  tapa.classList.remove('fuera');
  tapa.innerHTML = '<p style="text-align:center;padding:0 20px;line-height:1.5">' +
    'No se pudo cargar el mapa.<br>El resto de la página funciona igual.</p>' +
    '<button class="btn-recargar">Volver a intentarlo</button>';
  tapa.querySelector('.btn-recargar').addEventListener('click', () => location.reload());
}

function rehacerMapa(motivo) {
  if (intentosDeMapa >= 2) { avisoMapaRoto(); return; }   // no entrar en bucle
  intentosDeMapa++;
  console.warn('Rehaciendo el mapa:', motivo);
  const tapa = document.getElementById('cargando');
  if (tapa) tapa.classList.remove('fuera');
  if (lienzoActual) lienzoActual.removeEventListener('webglcontextlost', alPerderContexto);
  try { map3d.remove(); } catch (e) {}
  mapReady = false;
  chinchetasPuestas = avitPuestos = false;
  marcadoresConPopup.length = 0;
  riderMarkerEl = null;
  fantasmaEl = null;
  tamanoCorredorActual = 0;
  kmPintado = null;
  objetivo = null;      // si no, el siguiente poll no repinta la línea azul
  lineaHasta = -1;
  montarMapa();
}

// La librería del mapa (800 KB) llega aparte (async): las cifras, el perfil y
// los avituallamientos se pintan sin esperarla. Medido en un móvil lento:
// antes los datos salían a los 7-9 s, detrás de la librería.
if (window.__libMapa) window.__libMapa.then(montarMapa, avisoMapaRoto);
else montarMapa();


// Se llama cuando el mapa Y la ruta están listos (llegan async, en cualquier orden).
function onMapReady() {
  if (!mapReady || !routeGeojson) return;

  map3d.getSource('route').setData(routeGeojson);

  // esta función entra varias veces (mapa listo, ruta cargada, avituallamientos
  // cargados). Sin esta guarda se duplicaban las chinchetas.
  if (chinchetasPuestas) {
    if (riderMarkerPos) placeRiderMarker(riderMarkerPos[0], riderMarkerPos[1]);
    return;
  }
  chinchetasPuestas = true;

  map3d.setPadding(HUECO_MAPA());      // el centro es el del trozo que se ve: ni botones ni perfil encima
  map3d.fitBounds(
    [[routeBounds[0], routeBounds[1]], [routeBounds[2], routeBounds[3]]],
    // plano mientras está tapado: sale justo donde estaba el dibujo y luego se inclina (entrarEn3D)
    { padding: 30, pitch: !vista3d || (tapado() && !QUIETO) ? 0 : 50, bearing: !vista3d || (tapado() && !QUIETO) ? 0 : -20, duration: 0 }
  );

  // salida y meta: una bandera si es un recorrido circular, dos si no
  const startPos = routeLatLon[0], endPos = routeLatLon[routeLatLon.length - 1];
  const circular = startPos && endPos && haversineKm(startPos, endPos) < 0.3;
  const bandera = (pos, tipo, km) => {
    const el = document.createElement('div');
    el.className = 'aid-pin';
    el.innerHTML = aidPinSVG('#f3f6f2', tipo === 'Salida' ? 'S' : 'M');
    pulsarAbrePopup(
      new maplibregl.Marker({ element: el, anchor: 'bottom' })
        .setLngLat([pos[1], pos[0]])
        .setPopup(nuevoPopup(30).setHTML(
          '<div class="globo"><span class="globo-tipo">' + tipo + '</span>' +
          '<b>' + esc(CARRERA.lugar || CARRERA.nombre || tipo) + '</b>' +
          '<span class="globo-km">' + km + '</span></div>'))
        .addTo(map3d),
      el, tipo);
  };
  if (startPos) bandera(startPos, circular ? 'Salida y meta' : 'Salida', circular ? 'km 0 · km ' + num(totalRouteKm) : 'km 0');
  if (endPos && !circular) bandera(endPos, 'Meta', 'km ' + num(totalRouteKm));

  chinchetasAvit();

  if (riderMarkerPos) placeRiderMarker(riderMarkerPos[0], riderMarkerPos[1]);
  subirRecorrido();
  drawTraveledLine(currentKm || 0, true);
  // con buena conexión, las alturas a la vez que las fotos; con mala cobertura van después, para no retrasar el mapa
  if (tapado() && navigator.connection && navigator.connection.effectiveType === '4g') montarRelieve();
}

let avitPuestos = false;
function chinchetasAvit() {
  if (!chinchetasPuestas || avitPuestos || !aidStations.length) return;
  avitPuestos = true;
  // avituallamientos como chinchetas numeradas: verde normal, naranja el
  // principal (comida caliente), azul los talleres MTB, igual que la guía
  aidStations.forEach((s, i) => {
    const pos = pointAtKm(s.km / (factorKm || 1));
    if (!pos) return;
    const color = s.principal ? '#e08a3a' : s.taller ? '#5cc2e8' : '#d9f24a';
    const tipo = s.principal ? 'Avituallamiento principal'
      : s.taller ? 'Avituallamiento + asistencia mecánica'
      : 'Avituallamiento';
    const el = document.createElement('div');
    el.className = 'aid-pin';
    el.innerHTML = aidPinSVG(color, s.taller ? 'T' : String(i + 1)); s.el = el;
    pulsarAbrePopup(
      new maplibregl.Marker({ element: el, anchor: 'bottom' })
        .setLngLat([pos[1], pos[0]])
        .setPopup(nuevoPopup(30).setHTML(
          '<div class="globo"><span class="globo-tipo" style="color:' + color + '">' + tipo + '</span>' +
          '<b>' + (i + 1) + '. ' + esc(s.name) + '</b>' +
          '<span class="globo-km">km ' + num(s.km) + ' · faltan ' +
          num(totalRouteKm - s.km) + ' km para meta</span></div>'))
        .addTo(map3d),
      el, tipo + ': ' + s.name + ', km ' + num(s.km));
  });
}

precargado('carrera.json', () => jsonConReintento('carrera.json'))
  .then(c => { if (c) { CARRERA = Object.assign(CARRERA, c); gestionarSW(); } pintarCarrera(); });

// la ruta y el perfil son imprescindibles: si fallan (404/5xx, sin red) se reintentan solos, cada vez más espaciados
function jsonConReintento(url, intento = 0) {
  return fetchConTiempo(url, 30000).then(r => { if (r.status === 404 && url === 'route.geojson') sinRuta(true); if (r.status === 404 && url === 'aid_stations.json') return []; if (!r.ok) throw new Error('HTTP ' + r.status); return r.json(); })
    .catch(() => new Promise(ok => setTimeout(ok, Math.min(30000, 2000 * 2 ** intento))).then(() => jsonConReintento(url, intento + 1)));
}

// carrera puesta pero sin GPX todavía: salía un mapa de otra parte y «— km». Se dice, y al subirla aparece sola
const NO_GUARDADO = 'Esta carrera no tiene el recorrido guardado.';
function sinRuta(si) {
  const caja = document.querySelector('.map-wrap'); let p = document.getElementById('sin-ruta');
  if (!si) { if (p) { p.remove(); caja.classList.remove('sin-ruta'); document.getElementById('stat-gain').parentNode.hidden = false; } return; }
  if (!p) { p = document.createElement('p'); p.id = 'sin-ruta'; p.textContent = resultado ? NO_GUARDADO : 'El recorrido aún no está subido. Cuando lo esté, sale aquí solo.'; caja.append(p); caja.classList.add('sin-ruta'); }
  const pon = (id, v) => { const b = document.getElementById(id); if (!b.dataset.real) { b.textContent = v || '—'; b.parentNode.hidden = !v; } };
  pon('stat-dist', CARRERA.distancia_km && numKm(CARRERA.distancia_km)); pon('stat-gain', CARRERA.desnivel_m && miles(CARRERA.desnivel_m));
}
precargado('route.geojson', () => jsonConReintento('route.geojson'))
  .then(geojson => {
    sinRuta(false); document.getElementById('stat-dist').parentNode.hidden = false;
    routeGeojson = geojson;
    const props = geojson.features[0].properties;
    if (!document.getElementById('stat-dist').dataset.real) document.getElementById('stat-dist').textContent = numKm(props.distance_km);
    if (!document.getElementById('stat-gain').dataset.real) document.getElementById('stat-gain').textContent = miles(props.elevation_gain_m);
    totalRouteKm = props.distance_km;

    const coords = geojson.features[0].geometry.coordinates;
    routeLatLon = coords.map(c => [c[1], c[0]]);
    routeCumKm = [0];
    let west = coords[0][0], east = coords[0][0], south = coords[0][1], north = coords[0][1];
    for (let i = 1; i < routeLatLon.length; i++) {
      routeCumKm.push(routeCumKm[i - 1] + haversineKm(routeLatLon[i - 1], routeLatLon[i]));
    }
    for (const [lon, lat] of coords) {
      if (lon < west) west = lon;
      if (lon > east) east = lon;
      if (lat < south) south = lat;
      if (lat > north) north = lat;
    }
    routeBounds = [west, south, east, north];
    // El trazado simplificado suma algo menos que el GPX entero (102,5 vs
    // 103,36). Para que "km restan" llegue a 0 y la meta se detecte, los km
    // medidos sobre la línea se escalan al total oficial de la cabecera.
    largoLinea = routeCumKm[routeCumKm.length - 1];
    factorKm = largoLinea ? totalRouteKm / largoLinea : 1;

    loadAidStations();
    pintarCroquis();
    onMapReady();
    // la ruta tarda en llegar y el primer poll suele adelantarse: sin esto,
    // los km y el trazado se quedaban en blanco hasta el siguiente (15 s)
    pollLive();
  });

// Se editan a mano en aid_stations.json ([{ "name": "...", "km": 0 }, ...]) —
// no hay forma de sacarlos del GPX, así que se rellenan antes de la carrera.
function loadAidStations() {
  precargado('aid_stations.json', () => jsonConReintento('aid_stations.json'))
    .then(stations => {
      aidStations = stations || [];
      document.querySelector('.leyenda').hidden = !aidStations.some(s => s.principal || s.taller);      // con un solo tipo sobra: van numerados y en la lista
      const hay = { normal: aidStations.some(s => !s.principal && !s.taller), principal: aidStations.some(s => s.principal),
                    taller: aidStations.some(s => s.taller) };
      document.querySelectorAll('.leyenda [data-tipo]').forEach(el => { el.hidden = !hay[el.dataset.tipo]; });
      drawElevationMarkers();
      chinchetasAvit();
      const vacia = document.getElementById('lista-avit-cd');
      if (vacia && !vacia.children.length) pintarListaAvit({}, null, false, false);     // sin carrera en curso (terminada o aún no): la lista con sus km
    });
}

// ---------- Perfil de altimetría ----------
// El rojo es para las SUBIDAS duras. Antes se usaba el valor absoluto y las
// bajadas fuertes salían igual de rojas, que no tiene sentido: ahora las
// bajadas van en azul, más claro cuanto más se despeñan.
function gradColor(g) {
  if (g < 0) {
    // azules apagados a propósito: las bajadas no tienen que competir con las
    // subidas, que son las que hay que sufrir
    const a = -g;
    if (a < 5) return '#2f4f5e';
    if (a < 10) return '#3a6d82';
    return '#4a92ae';
  }
  if (g < 4) return '#4fb350';
  if (g < 7) return '#e0c341';
  if (g < 10) return '#e08a3a';
  return '#e0473a';
}

let lastEleData = null;
let currentKm = 0; // hasta dónde ha avanzado el corredor, para completar el perfil

precargado('elevation.json', () => jsonConReintento('elevation.json'))
  .then(data => {
    lastEleData = data;
    drawElevationChart(data.profile, data.min_ele_m, data.max_ele_m);
  });

// Pendiente del tramo en el que va ahora mismo, sacada del propio perfil.
function pendienteEn(km) {
  if (!lastEleData || !lastEleData.profile || lastEleData.profile.length < 2) return '—';
  const perfil = lastEleData.profile;
  const maxD = perfil[perfil.length - 1].d;
  const i = Math.min(perfil.length - 1, Math.max(1, Math.round(km / maxD * (perfil.length - 1))));
  const g = perfil[i].grad;
  return (g > 0 ? '+' : '') + num(g) + '%';
}

function drawElevationMarkers() {
  if (lastEleData) drawElevationChart(lastEleData.profile, lastEleData.min_ele_m, lastEleData.max_ele_m);
}

// en un perfil de ~380 px, un píxel son ~270 m: repintarlo 5 veces por
// segundo no se veía, solo gastaba
let pixelPerfilPintado = null;
function perfilSiCambia(km) {
  const canvas = document.getElementById('elevation-chart');
  const px = Math.round((km / (totalRouteKm || 1)) * (canvas.clientWidth || 1));
  if (px === pixelPerfilPintado) return;
  pixelPerfilPintado = px;
  drawElevationMarkers();
}

function drawElevationChart(profile, minEle, maxEle) {
  if (!profile || profile.length < 2) return;      // GPX sin altura: no hay perfil que dibujar
  const canvas = document.getElementById('elevation-chart');
  const dpr = window.devicePixelRatio || 1;
  const cssW = canvas.clientWidth || canvas.parentElement.clientWidth;
  const cssH = canvas.clientHeight || 64;
  if (!cssW) return;
  canvas.width = cssW * dpr;
  canvas.height = cssH * dpr;
  // pintado por el procesador: con la gráfica, sus tiras la ocupaban 400 ms de golpe y el mapa se paraba en mitad de la repetición
  const ctx = canvas.getContext('2d', { willReadFrequently: true });
  ctx.scale(dpr, dpr);

  const padL = 4, padR = 4, padT = 18, padB = 2;
  const w = cssW - padL - padR;
  const h = cssH - padT - padB;
  const maxD = profile[profile.length - 1].d;
  const range = Math.max(1, maxEle - minEle);

  const x = d => padL + (d / maxD) * w;
  const y = ele => padT + h - ((ele - minEle) / range) * h;

  ctx.clearRect(0, 0, cssW, cssH);

  // Con 1293 puntos en 66 px de alto salían rayas finísimas de colores que
  // parecían un estampado de rombos. Se agrupan en tiras de ~3 px de ancho,
  // con la pendiente media del tramo: se lee de un vistazo y se ve limpio.
  const porTira = Math.max(1, Math.round(profile.length / (w / 3)));
  const tiras = [];
  for (let i = 1; i < profile.length; i += porTira) {
    const trozo = profile.slice(i, i + porTira);
    if (!trozo.length) break;
    // ⚠️ Antes la tira se dibujaba solo con su primer y último punto: los
    // picos que caían EN MEDIO quedaban por encima del relleno y se veían
    // "enterrados", con la punta gris. Ahora se guarda el trozo entero y el
    // relleno sigue la línea punto por punto.
    tiras.push({
      d0: profile[i - 1].d,
      ele0: profile[i - 1].ele,
      puntos: trozo,
      grad: trozo.reduce((m, p) => Math.abs(p.grad) > Math.abs(m) ? p.grad : m, 0)
    });
  }

  // el perfil entero se pinta apagado y luego se repinta a color sólo hasta
  // currentKm: así se va "rellenando" según avanza, en vez de oscurecerse
  function paintProfile(colorFn) {
    for (const t of tiras) {
      const ultimo = t.puntos[t.puntos.length - 1];
      ctx.beginPath();
      ctx.moveTo(x(t.d0), padT + h);
      ctx.lineTo(x(t.d0), y(t.ele0));
      for (const p of t.puntos) ctx.lineTo(x(p.d), y(p.ele));
      // +0.6 px: sin solape se veían rayitas finas entre tira y tira
      ctx.lineTo(x(ultimo.d) + 0.6, y(ultimo.ele));
      ctx.lineTo(x(ultimo.d) + 0.6, padT + h);
      ctx.closePath();
      ctx.fillStyle = colorFn(t);
      ctx.fill();
    }
  }

  // lo que falta va a color pero atenuado, y lo recorrido a color pleno: así
  // se ven las rampas duras desde el principio y aun así se nota el avance
  const doneX = currentKm > 0 ? x(Math.min(currentKm, maxD)) : 0;
  // SIEMPRE apagado lo que no se ha recorrido, también antes de salir: con la
  // web a cero y el perfil a todo color parecía que ya estaba completado.
  paintProfile(t => colorApagado(gradColor(t.grad)));
  if (doneX > 0) {
    ctx.save();
    ctx.beginPath();
    ctx.rect(padL, padT, doneX - padL, h);
    ctx.clip();
    paintProfile(p => gradColor(p.grad));
    ctx.restore();
  }

  ctx.beginPath();
  ctx.moveTo(x(profile[0].d), y(profile[0].ele));
  for (const p of profile) ctx.lineTo(x(p.d), y(p.ele));
  ctx.strokeStyle = '#eef2ee';
  ctx.globalAlpha = 0.35;
  ctx.lineWidth = 1;
  ctx.stroke();
  ctx.globalAlpha = 1;

  // los avituallamientos van sobre la propia línea de elevación, como en la
  // guía oficial, no colgando del techo del gráfico
  const eleAtKm = km => {
    const i = Math.min(profile.length - 1, Math.max(0, Math.round(km / maxD * (profile.length - 1))));
    return profile[i].ele;
  };
  aidStations.forEach(s => {
    if (s.km > maxD) return;
    const px = x(s.km);
    const py = y(eleAtKm(s.km));
    const color = s.principal ? '#e08a3a' : s.taller ? '#5cc2e8' : '#d9f24a';
    ctx.beginPath();
    ctx.arc(px, py, 3.5, 0, Math.PI * 2);
    ctx.fillStyle = color;
    ctx.fill();
    ctx.strokeStyle = '#0b1210';
    ctx.lineWidth = 1;
    ctx.stroke();
  });

  if (doneX > 0) {
    ctx.beginPath();
    ctx.moveTo(doneX, padT);
    ctx.lineTo(doneX, padT + h);
    ctx.strokeStyle = '#f3f6f2';
    ctx.lineWidth = 2;
    ctx.stroke();
  }

  // la escala, en el hueco de arriba: de qué altura a qué altura, y cuántos km
  ctx.save();
  ctx.font = '700 11px system-ui, sans-serif';
  ctx.fillStyle = '#f4f7e6';
  ctx.shadowColor = 'rgba(0,0,0,0.85)';
  ctx.shadowBlur = 3;
  ctx.textBaseline = 'top';
  ctx.textAlign = 'right';        // a la derecha: a la izquierda, sobre el gráfico, van los botones del mapa
  ctx.fillText('Altura ' + Math.round(minEle) + '–' + Math.round(maxEle) + ' m · ruta ' + numKm(maxD) + ' km', cssW - padR - 4, 2);
  ctx.restore();
}

let anchoPerfil = 0;
window.addEventListener('resize', () => {
  const c = document.getElementById('elevation-chart');
  if (!c || c.clientWidth === anchoPerfil) return;      // solo si cambia el ancho
  anchoPerfil = c.clientWidth;
  drawElevationMarkers();
});

// ⚠️ Cada setData obliga a redibujar el mapa 3D entero. Se hacía 5 veces por
// segundo aunque la línea no cambiara: medido, la página trabajaba el 100 %
// del tiempo (batería y calor en el móvil de quien mira durante horas). La
// línea solo crece al pasar un vértice del trazado (cada ~57 m).
// ⚠️ Lo recorrido no se pinta alargando una línea: con Windows, tocar los datos de una línea ya subida a la gráfica la deja parada unos
// 300 ms cada segundo (medido: con setData y con feature-state; sin tocarlos, ninguno). La ruta se sube una vez y se cambia el degradado.
const AZUL = '#5cc2e8', NADA = 'rgba(92, 194, 232, 0)';
const degradado = p => ['interpolate', ['linear'], ['line-progress'], ...(p > 0 ? [p, AZUL, p + 1e-6, NADA] : [0, NADA, 1, NADA])];
let lineaHasta = -1, ultimaLinea = 0, finLinea = 0, largoMapa = [0];
function subirRecorrido() {
  // la librería mide la línea sobre el mapa plano, que estira hacia el norte: con los km de verdad, en 100 km la punta se pasaba de la foto
  const m = routeLatLon.map(p => maplibregl.MercatorCoordinate.fromLngLat([p[1], p[0]])); largoMapa = [0];
  for (let i = 1; i < m.length; i++) largoMapa.push(largoMapa[i - 1] + Math.hypot(m[i].x - m[i - 1].x, m[i].y - m[i - 1].y));
  map3d.getSource('traveled').setData({ type: 'Feature', geometry: { type: 'LineString', coordinates: routeLatLon.map(p => [p[1], p[0]]) } });
}
function drawTraveledLine(doneKm, ya) {
  if (!mapReady || doneKm === lineaHasta || largoMapa.length < 2) return;
  const ahora = performance.now();
  clearTimeout(finLinea);
  // diez veces por segundo: entre una y otra avanza unos píxeles, que los tapa la foto. El último avance se pinta siempre
  if (!ya && ahora - ultimaLinea < 100) { finLinea = setTimeout(drawTraveledLine, 120, doneKm, true); return; }
  lineaHasta = doneKm; ultimaLinea = ahora;
  const k = doneKm / (factorKm || 1), i = Math.max(0, Math.min(largoMapa.length - 2, traveledIndex(k))), t = Math.max(0, Math.min(1, (k - routeCumKm[i]) / (routeCumKm[i + 1] - routeCumKm[i] || 1e-9)));
  const p = (largoMapa[i] + t * (largoMapa[i + 1] - largoMapa[i])) / (largoMapa[largoMapa.length - 1] || 1);
  map3d.setPaintProperty('traveled-line', 'line-gradient', degradado(Math.min(p, 1 - 2e-6)));
}

// ---------- Corredor: posición extraída del enlace de iGPSPORT vía admin ----------
// (riderMarkerEl / riderMarkerPos se declaran arriba: rehacerMapa las usa)
riderMarkerPos = null;

function placeRiderMarker(lat, lon) {
  riderMarkerPos = [lat, lon];
  pintarCroquis();      // (si ya no está, no hace nada; con el mapa listo pero aún tapado se quedaba parado)
  if (!mapReady) return;
  if (!riderMarkerEl) {
    const el = document.createElement('div');
    el.className = 'map3d-rider';
    // por encima de las chinchetas: si coincide con un avituallamiento, la
    // chincheta le tapaba la cara
    el.style.zIndex = '6';
    // ?v= para que el móvil no siga enseñando la foto cacheada
    const corredor = CARRERA.corredor || {};
    el.innerHTML = '<span><img src="rider.png?v=' + (Number(CARRERA.avatar_v) || 5) + '" alt="' + esc(corredor.nombre || 'Corredor') + '"></span>';
    riderMarkerEl = new maplibregl.Marker({ element: el })
      .setLngLat([lon, lat])
      .setPopup(nuevoPopup(18).setHTML(
        '<div class="globo"><span class="globo-tipo">' + (corredor.dorsal ? 'Dorsal ' + esc(corredor.dorsal) : 'Corredor') + '</span>' +
        '<b>' + esc(corredor.nombre || '') + '</b><span class="globo-km">' + esc((CARRERA.bici || {}).modelo || '') + '</span></div>'))
      .addTo(map3d);
    pulsarAbrePopup(riderMarkerEl, el, corredor.nombre || 'Corredor');
  } else {
    riderMarkerEl.setLngLat([lon, lat]);
  }
}


function ajustarTamanoCorredor() {
  if (!map3d) return;
  const z = map3d.getZoom();               // ~9 toda la ruta, ~16 pegado
  // mínimo 38 px: por debajo de eso la foto se pierde entre las chinchetas de
  // los avituallamientos y con el mapa entero en pantalla no se veía
  const px = Math.round(Math.max(38, Math.min(60, 38 + (z - 9) * 4)) / 4) * 4;
  // solo tocamos el DOM cuando cambia de verdad: escribir en cada fotograma
  // del zoom obligaba a recalcular estilos y se notaba el tirón en el móvil
  if (px === tamanoCorredorActual) return;
  tamanoCorredorActual = px;
  document.documentElement.style.setProperty('--corredor', px + 'px');
}

// Con 🎯 la cámara se queda siguiendo al corredor mientras avanza (antes
// centraba una vez y a los pocos minutos ya estaba fuera de la pantalla).
// Se deja de seguir en cuanto quien mira arrastra el mapa.
let siguiendo = false;
let ultimoSeguimiento = 0;
function marcarSiguiendo(si) {
  siguiendo = si;
  btnRecenter.classList.toggle('activo', si);
  btnRecenter.setAttribute('aria-pressed', si ? 'true' : 'false');
  const t = btnRecenter.querySelector('.t');
  if (t) t.textContent = si ? 'Siguiendo' : 'Seguir';
}

// Al abrir una carrera en directo la cámara ya va con el corredor, salvo que quien mira haya tocado el mapa antes:
// el botón sigue ahí para dejar de seguir (arrastrar el mapa) o volver a seguir.
let tocoElMapa = false, autoSeguido = false, volando = false, enDirecto = false;
map3dDiv.addEventListener('pointerdown', () => { tocoElMapa = true; }, { passive: true });
map3dDiv.addEventListener('wheel', e => { if (e.ctrlKey || e.metaKey) tocoElMapa = true; }, { passive: true });      // la rueda sola baja la página
// La cámara recorre la ruta (de la salida al corredor, en unos 3 s) y acaba con él. Si quien mira toca el mapa, se corta.
function vueloEntrada(kmFin) {
  volando = true;
  const f = factorKm || 1, dur = 3400;
  const ease = t => t < 0.5 ? 4 * t * t * t : 1 - Math.pow(-2 * t + 2, 3) / 2;
  let rumbo = map3d.getBearing();
  const llegar = () => {
    volando = false;
    marcarSiguiendo(true);
    ultimoSeguimiento = performance.now() + 900;
    if (riderMarkerPos) map3d.easeTo({ center: [riderMarkerPos[1], riderMarkerPos[0]], zoom: 14, pitch: vista3d ? 55 : 0, duration: 900 });
  };
  const salida = pointAtKm(0);
  map3d.easeTo({ center: [salida[1], salida[0]], zoom: 13, pitch: vista3d ? 60 : 0, duration: 700 });
  const t0 = performance.now() + 750;
  const paso = ahora => {
    if (tocoElMapa) { volando = false; return; }
    const t = Math.max(0, Math.min(1, (ahora - t0) / dur));
    const km = kmFin * ease(t);
    const p = pointAtKm(km / f), q = pointAtKm(Math.min(kmFin, km + 0.4) / f);
    if (p && q) {
      const rad = Math.PI / 180, dl = (q[1] - p[1]) * rad;
      const y = Math.sin(dl) * Math.cos(q[0] * rad);
      const x = Math.cos(p[0] * rad) * Math.sin(q[0] * rad) - Math.sin(p[0] * rad) * Math.cos(q[0] * rad) * Math.cos(dl);
      const objetivo = (Math.atan2(y, x) / rad + 360) % 360;
      rumbo += (((objetivo - rumbo + 540) % 360) - 180) * 0.06;      // gira suave, sin latigazos
      if (t > 0) map3d.jumpTo({ center: [p[1], p[0]], bearing: rumbo, pitch: vista3d ? 60 : 0, zoom: 13 + t });
    }
    if (t < 1) requestAnimationFrame(paso); else llegar();
  };
  requestAnimationFrame(paso);
}

function autoSeguirDirecto() {
  enDirecto = true;
  if (autoSeguido || tocoElMapa || siguiendo || !mapReady || !riderMarkerPos || tapado()) return;      // el viaje empieza cuando ya se ve
  autoSeguido = true;
  if (!QUIETO && currentKm >= 1.5 && routeLatLon.length > 1 && map3dDiv.offsetParent !== null) { vueloEntrada(currentKm); return; }
  marcarSiguiendo(true);
  ultimoSeguimiento = performance.now() + 900;
  map3d.easeTo({ center: [riderMarkerPos[1], riderMarkerPos[0]], zoom: Math.max(map3d.getZoom(), 13.5), pitch: vista3d ? 50 : 0, bearing: vista3d ? -20 : 0, duration: QUIETO ? 0 : 900 });
}

function seguirCorredor(pos) {
  if (volando || repitiendo || !siguiendo || !mapReady || !pos) return;
  // si está haciendo zoom o girando con los dedos, no pelearse con su gesto
  if (map3d.isZooming() || map3d.isRotating()) return;
  // en el mismo fotograma que la foto: la foto queda quieta en pantalla y el mapa se desliza por debajo, sin los
  // tirones de un easeTo por segundo que se reiniciaba a mitad de camino
  if (performance.now() < ultimoSeguimiento) return;     // el botón 🎯 acaba de lanzar su propio viaje
  // antes: un salto de cámara en CADA fotograma (60/s), y el mapa 3D no daba abasto. Ahora un viaje corto y lineal cada
  // 300 ms: la cámara se mueve seguida y MapLibre hace los fotogramas intermedios él solo.
  const t = performance.now();
  if (t - (seguirCorredor.ultima || 0) < 300) return;
  seguirCorredor.ultima = t;
  map3d.easeTo({ center: [pos[1], pos[0]], duration: 320, easing: x => x });
}

function recenterOnRider() {
  if (!mapReady) return;
  if (repitiendo) { marcarSiguiendo(!siguiendo); if (!siguiendo) rutaEntera(700); return; }      // en la repetición: acompañar o la ruta entera
  if (riderMarkerPos) {
    marcarSiguiendo(true);
    ultimoSeguimiento = performance.now() + 600;
    map3d.easeTo({ center: [riderMarkerPos[1], riderMarkerPos[0]], zoom: Math.max(map3d.getZoom(), 14), duration: QUIETO ? 0 : 600 });
  } else if (routeBounds) {
    // sin corredor en pantalla, el botón devuelve la vista a la ruta entera
    rutaEntera(600);
  }
}
btnRecenter.addEventListener('click', recenterOnRider);

// --- 2D / 3D ---------------------------------------------------------------
// El mapa es siempre el mismo (satélite + relieve); lo único que cambia es la
// inclinación: 0° se ve en plano (mejor para leer el trazado) y 50° en relieve.
const btnVista = document.getElementById('btn-vista');
let vista3d = true;
function pintarBotonVista() {
  btnVista.classList.toggle('en3d', vista3d);
  btnVista.querySelectorAll('button').forEach((b, i) => b.setAttribute('aria-pressed', String(!!i === vista3d)));
}
pintarBotonVista();
btnVista.addEventListener('click', e => {
  const b = e.target.closest('button'), pide3d = b && b === btnVista.lastElementChild;
  if (!b || pide3d === vista3d) return;
  vista3d = pide3d;
  pintarBotonVista();
  if (!mapReady) return;
  if (map3d.getTerrain()) relieveVivo(900);
  // con la ruta entera a la vista se reencuadra: inclinado hace falta alejarse más, y en 2D se quedaba pequeña
  if (!siguiendo && !tocoElMapa) rutaEntera(900);
  else map3d.easeTo({ pitch: vista3d ? 50 : 0, bearing: vista3d ? -20 : 0, duration: QUIETO ? 0 : 900 });
});

function fmtTime(iso) {
  const d = new Date(iso);
  return d.toLocaleTimeString('es-ES', { hour: '2-digit', minute: '2-digit', timeZone: CARRERA.zona_horaria });
}

// Diferencia entre el reloj de quien mira y el del servidor. Sin esto, un
// móvil con la hora mal puesta enseñaba un cronómetro disparatado (o negativo)
// a todo el que abriera la web.
let desfaseReloj = 0;
function ahoraServidor() { return Date.now() - desfaseReloj; }

// ---------- Sin cobertura: por dónde irá y a qué hora llega ----------------
// Con el ritmo medio desde la salida hasta el último dato (paradas incluidas:
// mejor un poco prudente que prometer de más). Sin datos nuevos, una marca
// transparente avanza por la ruta a ese ritmo; al volver la cobertura llegan
// los puntos guardados en el móvil y manda otra vez la posición real.
let fantasmaEl = null;
function previsiones(km, datoIso) {
  if (sinLlegada || !lastStartedAt || !datoIso || !totalRouteKm || km == null || km < 1) return null;
  const t = new Date(datoIso).getTime();
  const v = km / ((t - new Date(lastStartedAt)) / 3600000);       // km/h
  if (!(v > 0.5 && v < 80)) return null;
  const est = Math.min(totalRouteKm, km + v * Math.max(0, ahoraServidor() - t) / 3600000);
  // nunca una hora ya pasada: sin cobertura cerca del final marcaba «Meta ~11:21» a las 11:30
  const hora = k => window.horaPrevista(Math.max(ahoraServidor(), t + (k - km) / v * 3600000), ahoraServidor(), CARRERA.zona_horaria || undefined);
  const prox = aidStations.find(a => a.km > est + 0.1 && a.km < totalRouteKm - 0.2);
  return { est, prox, horaProx: prox && hora(prox.km), horaMeta: hora(totalRouteKm), hora };
}

// ---------- avituallamientos: por cuáles ha pasado (y a qué hora) y a qué hora se le espera en los siguientes ----------
function pintarListaAvit(data, km, haArrancado, enMeta) {
  const ul = document.getElementById('lista-avit-cd');
  if (!ul) return;
  const salida = lastStartedAt ? new Date(lastStartedAt).getTime() / 1000 : NaN;
  const kt = Array.isArray(data.km_t) ? data.km_t : [];
  // hora a la que cruzó un km cualquiera: entre los dos km enteros que el servidor apunta
  const tEn = k => {
    const a = Math.floor(k), b = Math.ceil(k), ta = a === 0 ? salida : kt[a - 1], tb = kt[b - 1];
    if (!Number.isFinite(tb)) return Number.isFinite(ta) && a === b ? ta : NaN;
    return Number.isFinite(ta) && a !== b ? ta + (tb - ta) * (k - a) : tb;
  };
  const pr = haArrancado && !enMeta ? previsiones(km, data.data_at) : null;
  const metaEsAvit = !!totalRouteKm && aidStations.length > 0 && aidStations[aidStations.length - 1].km >= totalRouteKm - 0.2;
  const filas = aidStations.map((a, i) => ({ n: (i + 1) + ' · ' + a.name, km: a.km, meta: metaEsAvit && i === aidStations.length - 1,
    sub: 'km ' + num(a.km) + (a.principal ? ' · principal' : a.taller ? ' · asistencia mecánica' : '') }));
  if (totalRouteKm && !metaEsAvit) filas.push({ n: 'Meta', km: totalRouteKm, sub: 'km ' + num(totalRouteKm), meta: true });
  ul.hidden = !filas.length;
  ul.textContent = '';
  filas.forEach(f => {
    const li = document.createElement('li');
    const izq = document.createElement('span'), sub = document.createElement('small');
    izq.textContent = f.n; sub.textContent = f.sub; izq.append(document.createElement('br'), sub);
    const der = document.createElement('span');
    if (f.meta && enMeta && data.finished_at) {
      der.textContent = 'Llegó ' + fmtTime(data.finished_at); der.className = 'hecho';
    } else if (haArrancado && km != null && km >= f.km - 0.05) {
      const t = tEn(f.km);
      der.textContent = Number.isFinite(t) ? 'Pasó ' + fmtTime(new Date(t * 1000).toISOString()) : 'Pasó'; der.className = 'hecho';
    } else if (pr) {
      der.textContent = '~' + pr.hora(f.km);
    }
    li.append(izq, der); ul.append(li);
  });
}

// ---------- tarjeta de ritmo: ritmo medio, llegada prevista y ritmo de cada km ----------
const mmss = s => { s = Math.round(s); return Math.floor(s / 60) + ':' + String(s % 60).padStart(2, '0'); };
const ritmoTxt = sKm => enBici() ? num(3600 / sKm) + ' km/h' : mmss(sKm) + ' /km';
// Lo que se fía uno de la llegada prevista, medido con carreras de verdad: a pie se va hasta un 20-25 % del tiempo que queda (decía un 10);
// en bici, hasta las tres cuartas partes de la ruta, se llegó SIEMPRE bastante más tarde (paradas, cansancio): un ± ahí engañaba
function notaLlegada(km, total, sKm, bici) {
  if (bici && km < 0.75 * total) return 'Con su media hasta ahora. En bici suele ser más tarde: faltan las paradas y el cansancio.';
  return 'Si mantiene este ritmo · margen aprox. ±' + Math.max(2, Math.ceil(Math.max(0, total - km) * sKm / 60 * 0.2)) + ' min';
}
function pintarRitmo(data, km, haArrancado, enMeta) {
  const caja = document.getElementById('ritmo');
  if (!caja) return;
  // en meta, hasta la llegada: la posición sigue llegando un rato y el ritmo medio empeoraba solo
  const hastaIso = enMeta && data.finished_at ? data.finished_at : data.data_at;
  const t = hastaIso ? new Date(hastaIso).getTime() : NaN;
  const salida = lastStartedAt ? new Date(lastStartedAt).getTime() : NaN;
  if (!haArrancado || !(km >= 1) || !isFinite(t) || !isFinite(salida) || t <= salida) { caja.hidden = true; return; }
  const sKm = (t - salida) / 1000 / km;                       // segundos por km, con las paradas incluidas
  if (!(sKm > 120 && sKm < 3600)) { caja.hidden = true; return; }
  caja.hidden = false;
  ponerTexto('r-ritmo', ritmoTxt(sKm));
  const pr = enMeta ? null : previsiones(km, data.data_at);
  ponerTexto('r-llegada', enMeta ? 'En meta' : pr ? pr.horaMeta : '—');
  let nota = '';
  if (pr && totalRouteKm) {
    nota = notaLlegada(km, totalRouteKm, sKm, enBici());
  }
  ponerTexto('r-nota', nota);
  // ritmo de cada km completo (el servidor apunta a qué hora se cruza cada uno)
  const kt = Array.isArray(data.km_t) ? data.km_t : [];      // con huecos (null) si el seguimiento empezó a mitad
  const parciales = kt.map((v, i) => { const a = i ? kt[i - 1] : salida / 1000; return Number.isFinite(v) && Number.isFinite(a) ? v - a : NaN; })
    .filter(s => s > 60 && s < 7200).slice(-12);
  const cont = document.getElementById('r-barras'), pie = document.getElementById('r-pie');
  if (parciales.length < 2) { cont.hidden = true; pie.hidden = true; return; }
  // a pie, min/km (más alta = más lento); en bici, km/h (más alta = más rápido)
  const bici = enBici(), vals = bici ? parciales.map(s => 3600 / s) : parciales, max = Math.max(...vals), corta = v => bici ? num(v) : mmss(v);
  const firma = parciales.join(',');
  if (cont.dataset.f !== firma) {
    cont.dataset.f = firma;
    cont.textContent = '';
    vals.forEach((s, i) => {
      const col = document.createElement('div'); col.className = 'col' + (i === parciales.length - 1 ? ' ultimo' : '');
      const barra = document.createElement('i'); barra.style.height = Math.max(15, 25 + 70 * (s - 0.5 * max) / (0.5 * max)) + '%';   // proporcional: 4 s de diferencia no parecen un mundo
      const et = document.createElement('em'); et.textContent = corta(s);
      col.title = ritmoTxt(parciales[i]);
      col.append(barra, et); cont.append(col);
    });
  }
  cont.setAttribute('aria-label', 'Ritmo de cada kilómetro: el último ' + ritmoTxt(parciales[parciales.length - 1]) +
    ', el mejor ' + ritmoTxt(Math.min(...parciales)) + ' y el más lento ' + ritmoTxt(Math.max(...parciales)));
  pie.textContent = bici ? 'Velocidad en cada kilómetro (km/h): cuanto más alta la barra, más rápido.' : 'Ritmo de cada kilómetro: cuanto más alta la barra, más lento.';
  cont.hidden = false; pie.hidden = false;
}

function pintarFantasma(km) {
  const p = km != null && mapReady ? pointAtKm(km / (factorKm || 1)) : null;
  if (!p) {
    if (fantasmaEl) { fantasmaEl.remove(); fantasmaEl = null; }
    return;
  }
  if (!fantasmaEl) {
    const el = document.createElement('div');
    el.className = 'map3d-fantasma';
    el.title = 'Posición estimada (sin cobertura)';
    fantasmaEl = new maplibregl.Marker({ element: el }).setLngLat([p[1], p[0]]).addTo(map3d);
    el.setAttribute('role', 'img'); el.setAttribute('aria-label', el.title);
  } else {
    fantasmaEl.setLngLat([p[1], p[0]]);
  }
}

function fmtElapsedSince(iso) {
  const s = Math.floor((ahoraServidor() - new Date(iso).getTime()) / 1000);
  if (s < 0) return '00:00';
  const hh = String(Math.floor(s / 3600)).padStart(2, '0');
  const mm = String(Math.floor((s % 3600) / 60)).padStart(2, '0');
  const ss = String(s % 60).padStart(2, '0');
  return hh === '00' ? mm + ':' + ss : hh + ':' + mm + ':' + ss;
}

let lastStartedAt = null;

// ---------- Movimiento fluido ----------------------------------------------
// Los datos llegan a tirones (el servidor pregunta al ciclocomputador cada pocos
// segundos), así que pintar la posición en crudo daba saltos. Aquí se
// interpola entre el punto anterior y el nuevo: la foto se desliza y el
// trazado y el perfil crecen poco a poco.
// dura casi lo mismo que el intervalo de consulta (10 s): así la foto no
// pega un tirón y se para, sino que va andando todo el rato
// ⚠️ Antes duraba 9,5 s fijos, pero el servidor trae un dato cada 15 s: la
// foto andaba 9,5 s y se quedaba quieta 5,5, a tirones. Ahora la duración es
// el tiempo real entre datos (sacado de data_at del servidor), un poco más
// largo para que nunca llegue a pararse antes del siguiente.
let intervaloDatos = 15000;
let ultimoDataAt = null;
let kmPintado = null;
let posPintada = null;
let animacion = null;
let ultimoRepintadoPesado = 0;
let objetivo = null;        // [km, lat, lon] hacia donde va la animación
// ⚠️ Tras un hueco sin cobertura el punto nuevo llega lejos, y la foto
// tardaba hasta 33 s en arrastrarse hasta él: parecía que la web no se
// enteraba. Tras un hueco se pone al día en 2,5 s.
let ponerseAlDia = false;

// el estado de un vistazo, arriba: en directo, en la salida, sin cobertura, en meta
function pildora(texto, clase) {
  const p = document.getElementById('pill-estado');
  if (!p) return;
  p.hidden = !texto;
  if (p.textContent !== texto) p.textContent = texto;
  p.className = 'pill-estado ' + (clase || '');
}

function ponerTexto(id, texto) {
  const el = document.getElementById(id);
  if (el && el.textContent !== texto) el.textContent = texto;
}

// De lo ya pintado hasta la foto, siempre POR el trazado. Antes era una estela blanca que acababa en la posición del GPS:
// en la repetición la foto iba por un lado y la línea por otro (en una BTT, hasta 3 km) y la estela los unía en recta.
function pintarProgreso(km, pos, visto = km) {      // «visto»: los km que hizo de verdad, si no son los de la ruta
  currentKm = km;
  ponerTexto('m-dist', num(visto));
  ponerTexto('m-left', num(Math.max(0, totalRouteKm - km)));
  const barra = document.getElementById('progreso-barra');
  if (barra && totalRouteKm) barra.style.width = Math.min(100, km / totalRouteKm * 100).toFixed(1) + '%';
  if (pos) placeRiderMarker(pos[0], pos[1]);
  seguirCorredor(pos);
  // el perfil es caro de repintar (miles de puntos): la foto va a 60 fps, esto a 5 veces por segundo, que no se nota
  const ahora = performance.now();
  if (ahora - ultimoRepintadoPesado > 200) {
    ultimoRepintadoPesado = ahora;
    const grad = pendienteEn(km);
    if (document.getElementById('m-grad').textContent !== grad) {
      ponerTexto('m-grad', grad);
      pintarNivel(grad);
    }
    perfilSiCambia(km);
  }
  drawTraveledLine(km);
}

// Si el corredor está sobre el trazado, la foto avanza POR el trazado
// (punto del km que toca) en vez de en línea recta entre dos lecturas del
// GPS: entre dos datos hay ~100 m y en las curvas y zetas se salía del
// camino. Si está lejos de la ruta (se ha desviado), va a su posición real.
function posicionEn(km, p0, p1, e, pegado) {
  if (pegado && routeLatLon.length) return pointAtKm(km / (factorKm || 1));
  if (p0 && p1) return [p0[0] + (p1[0] - p0[0]) * e, p0[1] + (p1[1] - p0[1]) * e];
  return p1 || p0;
}

function moverSuave(km, pos, pegado) {
  // ⚠️ Cada consulta volvía a arrancar la animación hacia el MISMO destino
  // aunque el dato no hubiera cambiado: la foto frenaba al final de cada
  // tramo. Si el destino es el mismo, se deja seguir la que ya va.
  const nuevo = [km, pos ? pos[0] : null, pos ? pos[1] : null];
  if (objetivo && objetivo.every((v, i) => v === nuevo[i])) return;
  objetivo = nuevo;

  const km0 = kmPintado, p0 = posPintada;
  // primera vez: colocar directo, no hay desde dónde moverse
  if (km0 === null) {
    if (animacion) cancelAnimationFrame(animacion);
    animacion = null;
    kmPintado = km; posPintada = posicionEn(km, null, pos, 1, pegado);
    ultimoRepintadoPesado = 0;
    pintarProgreso(km, posPintada);
    return;
  }
  // un salto grande (recarga, simulación acelerada, cambio de enlace) se
  // recorre deprisa en vez de plantarse de golpe
  const salto = Math.abs(km - km0);
  const duracion = QUIETO ? 1 : salto > 8 ? 1500
    : (ponerseAlDia || salto > 0.6) ? 2500
    : intervaloDatos * 1.1;
  ponerseAlDia = false;
  if (animacion) cancelAnimationFrame(animacion);
  const t0 = performance.now();
  let ultimoFotograma = 0;
  const paso = ahora => {
    const t = Math.min(1, (ahora - t0) / duracion);
    // a ritmo de bici la foto avanza unos pocos píxeles por segundo: con 20
    // fotogramas por segundo se ve igual de suave y el móvil recompone la
    // pantalla un tercio de veces (batería durante toda la carrera)
    if (t < 1 && ahora - ultimoFotograma < 33 && duracion > 2000) {
      animacion = requestAnimationFrame(paso);
      return;
    }
    ultimoFotograma = ahora;
    const e = t;   // a ritmo constante: si se acelera y frena, se nota raro
    kmPintado = km0 + (km - km0) * e;
    posPintada = posicionEn(kmPintado, p0, pos, e, pegado);
    pintarProgreso(kmPintado, posPintada);
    animacion = t < 1 ? requestAnimationFrame(paso) : null;
  };
  animacion = requestAnimationFrame(paso);
}

// ---------- Llegada a meta --------------------------------------------------
// La distancia del GPS nunca cuadra al metro con la del GPX (el trazado mide
// 103,4 km y la guía dice 101), así que "ha llegado" no puede depender de un
// número exacto. Se da por terminada si pasa CUALQUIERA de estas:
//   · está a menos de 200 m del punto de meta y ya lleva más de 80 km
//   · le faltan menos de 400 m de trazado
//   · el panel admin marcó "Finalizada"
// Al terminar, el cronómetro se congela con el tiempo del último dato recibido
// (no con la hora actual) y la velocidad "ahora" pasa a 0: si no, el reloj
// seguía corriendo en meta y la velocidad se quedaba clavada en el último valor.
let enMeta = false;
let sinLlegada = false;     // pasó el límite de la carrera y nadie la cerró: ni crono, ni previsiones, ni «directo»
let haArrancado = false;

// Odegaard12 enciende el GPS en la salida sobre las 08:15, pero la carrera sale a
// las 08:30. Hasta que no son las 08:30 Y no se ha separado 40 m de la línea
// de salida, no se enseña ningún dato: el reloj a cero y las casillas fuera.
const METROS_PARA_ARRANCAR = 0.04;

function yaArrancado(data, km) {
  if (!lastStartedAt) return false;
  const yaEsLaHora = ahoraServidor() >= new Date(lastStartedAt).getTime();
  const salida = routeLatLon[0];
  let lejos = (km || 0) > METROS_PARA_ARRANCAR;
  if (salida && data.lat != null && data.lon != null) {
    // con más de 300 m hechos ya salió: en la segunda vuelta, al pasar por la línea, volvía a «En la salida»
    lejos = (km || 0) > 0.3 || haversineKm([data.lat, data.lon], salida) > METROS_PARA_ARRANCAR;
  }
  return yaEsLaHora && lejos;
}

// a pie se habla en minutos por kilómetro; en bici, en km/h
const enBici = () => !!CARRERA.bici || /\b(btt|mtb|bici|ciclis)/i.test(CARRERA.nombre || '');
function ponerVelocidad(id, kmh, texto) {
  const bici = enBici();
  ponerTexto(id, bici ? num(kmh) : kmh > 2 ? mmss(3600 / kmh) : '—');      // por debajo de 2 km/h está parado
  ponerTexto(id + '-txt', (bici ? 'km/h ' : 'min/km ') + texto);
}
function verCasilla(nombre, visible) {
  document.querySelectorAll('[data-tile="' + nombre + '"]').forEach(e => { e.hidden = !visible; });
}

// nivel de burbuja de la pendiente: -15% a la izquierda, +15% a la derecha
function pintarNivel(texto) {
  const marca = document.getElementById('nivel-marca');
  if (!marca) return;
  const n = parseFloat(String(texto).replace('%', '').replace(',', '.'));
  const pct = isNaN(n) ? 50 : Math.max(0, Math.min(100, 50 + (n / 15) * 50));
  marca.style.left = pct + '%';
  const hueco = document.getElementById('m-grad');
  // el color de la rampa, aclarado: las bajadas (azul oscuro) no se leían sobre el fondo
  const aclarar = c => c.replace(/[0-9a-f]{2}/gi, h => Math.round(parseInt(h, 16) + (255 - parseInt(h, 16)) * 0.45).toString(16).padStart(2, '0'));
  if (hueco) hueco.style.color = isNaN(n) ? '' : aclarar(gradColor(n));
}

function esMeta(data, km) {
  // la llegada la apunta el servidor una vez y ya no se desdice
  if (data.finished_at || data.status_label === 'Finalizada') return true;
  if (data.lejos) return false;      // se fue del recorrido (a casa, en coche): por muchos km que sume no ha llegado
  // el km sobre el trazado lo lleva el servidor, y la llegada también: aquí solo si apagó el móvil justo al llegar
  if (data.km_ruta != null) return km >= totalRouteKm - 0.4 && ahoraServidor() - new Date(data.data_at) > 120000;
  if (!totalRouteKm || km == null || km < kmMinimosMeta()) return false;
  if (km >= totalRouteKm - 0.4) return true;
  const meta = routeLatLon[routeLatLon.length - 1];
  if (meta && data.lat != null && data.lon != null) {
    return haversineKm([data.lat, data.lon], meta) < 0.2;
  }
  return false;
}

function fmtFinal(ms) {
  // hacia abajo, como el resultado final: si no, 11h 43m en directo y
  // 11h 42m al cargar resultado.json
  const m = Math.max(0, Math.floor(ms / 60000));
  return (m >= 60 ? Math.floor(m / 60) + 'h ' + String(m % 60).padStart(2, '0') : m) + 'm';
}

function fmtDuracion(ms) {
  const s = Math.max(0, Math.floor(ms / 1000));
  const hh = String(Math.floor(s / 3600)).padStart(2, '0');
  const mm = String(Math.floor((s % 3600) / 60)).padStart(2, '0');
  const ss = String(s % 60).padStart(2, '0');
  return hh === '00' ? mm + ':' + ss : hh + ':' + mm + ':' + ss;
}

// ---------- Conexión de quien mira --------------------------------------
// ⚠️ Con mala cobertura una petición podía quedarse colgada un minuto y, como
// se pregunta cada 5 s, se amontonaban varias a la vez (peor aún la red). Y
// si la Pi o el túnel caían, Cloudflare devuelve una página de error: la web
// fallaba al leerla y se callaba, sin avisar de que no llegaban datos.
let pidiendo = false, pidiendoDesde = 0;
let llegadaFija = null;     // primer «en meta» sin hora del servidor: el tiempo final no sigue creciendo
let fallosSeguidos = 0;

function fetchConTiempo(url, ms = 8000) {
  const control = new AbortController();
  const reloj = setTimeout(() => control.abort(), ms);
  return fetch(url, { signal: control.signal, cache: 'no-store' }).finally(() => clearTimeout(reloj));
}

let desdeCache = 0, yaPintado = false, ultimoLiveOk = 0;
const CLAVE_LIVE = 'sigueme.live';
function guardarLive(txt) {
  ultimoLiveOk = Date.now();
  if (ARCHIVADA) return;                       // «sigueme.live» es del directo: una archivada ni lo pisa ni lo enseña como suyo
  try { localStorage.setItem(CLAVE_LIVE, JSON.stringify({ t: ultimoLiveOk, d: txt })); } catch (e) {}
}
function liveGuardado() {
  if (ARCHIVADA) return { t: 0, d: '{"status_label":"Finalizada"}' };
  try {
    const g = JSON.parse(localStorage.getItem(CLAVE_LIVE));
    if (g && g.d && Date.now() - g.t < 12 * 3600000) return g;      // de más de 12 h ya no vale
  } catch (e) {}
  return null;
}
function haceTxt(t) {
  const m = Math.max(1, Math.round((Date.now() - t) / 60000));
  return m < 60 ? m + ' min' : Math.floor(m / 60) + ' h ' + String(m % 60).padStart(2, '0') + ' min';
}

// «modo sin cobertura» (carrera.json: modo_offline, casilla del panel). Desactivado = lo de siempre: SIN service worker y
// el que hubiera quedado de versiones antiguas se desinstala (tres versiones antiguas acabaron sirviendo código viejo).
function gestionarSW() {
  if (!('serviceWorker' in navigator) || ARCHIVADA) return;
  navigator.serviceWorker.register('/sw.js').catch(() => {});
}

let avisoVisto = false, avisoTimer = 0;
function avisoConexion(mal) {
  let el = document.getElementById('aviso-conexion');
  if (!el) {
    el = document.createElement('div');
    el.id = 'aviso-conexion';
    el.className = 'aviso-conexion';
    el.setAttribute('role', 'status');
    document.body.appendChild(el);
  }
  clearTimeout(avisoTimer);
  if (mal) {
    const t = ultimoLiveOk || (liveGuardado() || {}).t;
    el.textContent = (navigator.onLine === false ? 'Sin conexión' : 'No llegan datos') +
      (t ? ' · último dato hace ' + haceTxt(t) : '') + ' · reintentando…';
    el.classList.remove('ok');
    el.classList.add('visible');
    avisoVisto = true;
  } else if (avisoVisto) {                       // volvió la red: se avisa un momento y se va solo
    el.textContent = 'Conexión recuperada ✓';
    el.classList.add('ok', 'visible');
    avisoVisto = false;
    avisoTimer = setTimeout(() => el.classList.remove('visible'), 3500);
  } else {
    el.classList.remove('visible');
  }
}

function pollLive() {
  // hasta saber si hay resultado guardado no se pinta nada: si no, salía un
  // instante "INICIO 08:30 · SÁBADO 26/09" y luego cambiaba todo
  if (!resultadoConsultado) return;
  if (document.hidden && yaPintado) return;      // nadie la mira: al volver a ella se pide al momento
  // la anterior aún no ha vuelto: no amontonar (pero si lleva 20 s, se da por perdida)
  if (pidiendo && Date.now() - pidiendoDesde < 20000) return;
  pidiendo = true;
  pidiendoDesde = Date.now();
  // tramos de 3 s: quien mira a la vez comparte la misma copia en la caché del borde
  precargado('live.json', () => fetchConTiempo('live.json?_=' + Math.floor(Date.now() / 3000)))
    .then(r => {
      if (!r || !r.ok) throw new Error('HTTP ' + (r ? r.status : 'sin respuesta'));
      // la hora del servidor sale de la cabecera Date de la respuesta, no de
      // "updated": si el servidor llevaba minutos sin escribir (sin señal),
      // el cronómetro de quien miraba se atrasaba esos mismos minutos
      const fecha = Date.parse(r.headers.get('Date'));
      if (!isNaN(fecha)) desfaseReloj = Date.now() - fecha;
      return r.text().then(txt => { const d = JSON.parse(txt); guardarLive(txt); desdeCache = 0; return d; });
    })
    .catch(err => {
      // sin red al abrir la web (un túnel, el avión): se pinta el último estado guardado en este móvil
      const g = yaPintado ? null : liveGuardado();
      if (!g) throw err;
      desdeCache = g.t;
      return JSON.parse(g.d);
    })
    .then(data => {
      yaPintado = true;
      fallosSeguidos = desdeCache ? 2 : 0;
      avisoConexion(!!desdeCache);
      // la carrera que se miraba se puso a cero o ya es otra: la página vieja (su ruta, su corredor) no vale
      if (!desdeCache && lastStartedAt && lastStartedAt.slice(0, 10) !== String(data.started_at || '').slice(0, 10)) { location.reload(); return; }
      lastStartedAt = data.started_at || null;
      document.querySelector('.metricas').classList.remove('esqueleto');

      // sin carrera en marcha y con resultado guardado: se enseña el resultado
      if (resultado && !data.started_at && !data.livetrack_url && !data.en_seguimiento) {
        if (!repitiendo) pintarResultado();
        pildora('Resultado', 'meta');
        ritmoSondeo(60000);
        return;
      }
      // sin nadie corriendo y sin ser el día, con mirar cada medio minuto sobra
      ritmoSondeo(data.started_at || data.lat != null || !CARRERA.fecha || CARRERA.fecha === new Date().toLocaleDateString('sv-SE', { timeZone: CARRERA.zona_horaria }) ? 5000 : 30000);
      verCasilla('speed-total', false);
      document.getElementById('resultado').hidden = true;
      document.getElementById('aviso-resultado').hidden = true;
      ponerTexto('sec-ahora', 'Ahora');

      let doneKm = data.dist_km;
      // ⚠️ Al abrir la web a mitad de carrera, la distancia del ciclocomputador sirve
      // SOLO para desempatar en la salida/meta (la ruta es circular), NUNCA
      // como mínimo: esa distancia incluye lo rodado antes de salir y el
      // error del GPS, y con 2 km de más quien abría la web en el km 100,5
      // ya le veía "En meta". La marca dura hasta la primera proyección de
      // verdad: el primer poll suele llegar antes que la ruta y, si se
      // perdía ahí, en el siguiente la distancia del GPS volvía a ser suelo.
      if (!ultimoKmConocido && data.dist_km) { ultimoKmConocido = data.dist_km; anclaDelGps = true; }
      let proyectado = false;
      let lejosDeRuta = Infinity;
      // antes de la hora no hay km: calentando o llegando en coche salía «En directo» con km inventados, y se quedaban de suelo
      const yaSalio = !!data.finished_at || (!!lastStartedAt && ahoraServidor() >= new Date(lastStartedAt).getTime());
      if (!yaSalio) { doneKm = 0; ultimoKmConocido = 0; anclaDelGps = false; }
      else if (data.km_ruta != null) {
        doneKm = data.km_ruta; proyectado = true;
        if (data.lat != null && data.lon != null && routeLatLon.length) lejosDeRuta = projectOntoRoute(data.lat, data.lon).distKm;
      }
      else if (data.lat != null && data.lon != null && routeLatLon.length) {
        const pr = projectOntoRoute(data.lat, data.lon);
        lejosDeRuta = pr.distKm;
        // a más de 500 m del trazado no está en ningún km de la ruta: se queda en el último bueno
        if (pr.distKm < 0.5) { doneKm = pr.alongKm * factorKm; proyectado = true; }
        else if (ultimoKmConocido) doneKm = ultimoKmConocido;
      }
      if (data.data_at && data.data_at !== ultimoDataAt) {
        if (ultimoDataAt) {
          const dt = new Date(data.data_at) - new Date(ultimoDataAt);
          // un hueco (sin cobertura) no es el ritmo normal de los datos
          if (dt > 45000) ponerseAlDia = true;
          else if (dt > 0) intervaloDatos = Math.min(30000, Math.max(5000, dt));
        }
        ultimoDataAt = data.data_at;
      }
      if (doneKm != null && totalRouteKm) {
        doneKm = Math.min(doneKm, totalRouteKm);
        if (!anclaDelGps && doneKm < ultimoKmConocido - 0.5) doneKm = ultimoKmConocido;
        ultimoKmConocido = doneKm;
        if (proyectado) anclaDelGps = false;
      }

      enMeta = esMeta(data, doneKm);
      sinLlegada = !enMeta && yaSalio && !!data.started_at && data.en_marcha === false;
      haArrancado = enMeta || yaArrancado(data, doneKm);
      // pasada la hora y sin un solo dato: seguía diciendo «Antes de salir · Sale a las 9:30» toda la mañana
      // (también si el móvil no llegó a ponerla en marcha: hasta 6 h después de su hora sigue siendo esa carrera, aunque pase la medianoche)
      const pasan = lastStartedAt ? ahoraServidor() - new Date(lastStartedAt) : CARRERA.fecha ? -msHastaSalida() : 0;
      const mudo = !haArrancado && !data.data_at && data.lat == null && pasan > 300000 && (!!lastStartedAt || pasan < 6 * 3600000);

      // qué se enseña en cada momento: antes de salir, nada; en meta,
      // desaparece lo instantáneo (velocidad ahora, pulso, pendiente) y se
      // quedan fijos los totales
      // ⚠️ Si iGPSPORT se calla (su directo muere, o solo va Traccar), el
      // pulso y la cadencia se quedaban clavados en el último valor durante
      // horas. A los 3 min sin datos nuevos se ocultan; las casillas sin
      // dato tampoco se enseñan (con solo Traccar no hay medias).
      const vivo = iso => !!iso && ahoraServidor() - new Date(iso) < 180000;
      // pulso de iGPSPORT o del reloj (miniapp de Amazfit, hr_at)
      const sensoresVivos = vivo(data.igpsport_at) || vivo(data.hr_at);
      const posicionViva = vivo(data.data_at || data.updated);
      verCasilla('speed', haArrancado && !enMeta);
      verCasilla('grad', haArrancado && !enMeta);
      verCasilla('hr', haArrancado && !enMeta && sensoresVivos && data.hr != null);
      verCasilla('cad', haArrancado && data.cadence_avg != null);
      verCasilla('hr-avg', haArrancado && data.hr_avg != null);
      verCasilla('speed-avg', haArrancado && enBici() && data.speed_kmh_avg != null);     // a pie, el ritmo medio ya va en su tarjeta
      ['dist', 'time'].forEach(n => verCasilla(n, haArrancado));
      verCasilla('left', haArrancado && !enMeta);
      document.querySelector('.metricas').classList.toggle('sin-datos', !haArrancado);

      // velocidad "ahora" de hace más de 3 min no es "ahora"
      ponerVelocidad('m-speed', posicionViva && !enMeta ? data.speed_kmh : null, 'ahora');
      ponerVelocidad('m-speed-avg', data.speed_kmh_avg, 'media');
      ponerTexto('m-hr', enMeta ? '—' : entero(data.hr));
      ponerTexto('m-hr-avg', entero(data.hr_avg));
      ponerTexto('m-cad-avg', entero(data.cadence_avg));

      // último dato NUEVO del ciclocomputador (updated se renueva en cada consulta)
      const ultimoDato = data.data_at || data.updated;
      if (!enMeta) llegadaFija = null;
      const llegada = data.finished_at || llegadaFija || (enMeta ? (llegadaFija = ultimoDato) : ultimoDato);
      if (enMeta && lastStartedAt && llegada) {
        // tiempo final = del pistoletazo a la llegada (o al último dato)
        document.getElementById('m-time').textContent =
          fmtFinal(new Date(llegada) - new Date(lastStartedAt));
      } else if (!haArrancado || sinLlegada) {
        document.getElementById('m-time').textContent = '—';
      } else {
        document.getElementById('m-time').textContent =
          lastStartedAt ? fmtElapsedSince(lastStartedAt) : (data.elapsed || '—');
      }

      if (doneKm != null && totalRouteKm && haArrancado) {
        moverSuave(enMeta ? totalRouteKm : doneKm,
                   data.lat != null && data.lon != null ? [data.lat, data.lon] : null,
                   enMeta || lejosDeRuta < 0.08);
      } else if (!data.started_at && kmPintado !== null && kmPintado !== 0) {
        // se reseteó desde el panel: borrar también lo ya pintado en las
        // pantallas que estuvieran abiertas, o se quedan con el progreso
        if (animacion) cancelAnimationFrame(animacion);
        animacion = null;
        kmPintado = 0; posPintada = null; currentKm = 0; ultimoKmConocido = 0;
        objetivo = null; ultimoDataAt = null; anclaDelGps = false;
        pixelPerfilPintado = null;
        document.getElementById('m-dist').textContent = '—';
        document.getElementById('m-left').textContent = '—';
        document.getElementById('m-grad').textContent = '—';
        drawTraveledLine(0, true);
        drawElevationMarkers();
      }

      // renglón de estado bajo las métricas
      const estado = document.getElementById('estado-carrera');
      if (enMeta) {
        estado.classList.remove('previo');
        ponerTexto('estado-carrera', 'En meta · tiempo final ' +
          document.getElementById('m-time').textContent);
        estado.classList.add('meta');
      } else {
        estado.classList.remove('meta');
        estado.classList.remove('previo');
        const hora = lastStartedAt ? fmtTime(lastStartedAt) : CARRERA.hora_salida;
        if (sinLlegada) {
          ponerTexto('estado-carrera', 'Sin llegada registrada' + (ultimoDato ? ' · última señal ' + (doneKm ? 'en el km ' + num(doneKm) + ', ' : '') + 'a las ' + fmtTime(ultimoDato) : ''));
        } else if (data.lat != null && !haArrancado) {
          // ya está compartiendo y se le ve en el mapa, pero aún no ha salido
          const quien = (CARRERA.corredor || {}).nombre;
          ponerTexto('estado-carrera', 'Sale a las ' + hora + ' · ' + (quien ? quien + ' ya está' : 'ya está') + ' en la salida');
          estado.classList.add('previo');
        } else if (!haArrancado && !mudo && !lastStartedAt && CARRERA.fecha && CARRERA.fecha < new Date().toLocaleDateString('sv-SE', { timeZone: CARRERA.zona_horaria })) {
          ponerTexto('estado-carrera', 'Esta carrera fue el ' + CARRERA.fecha.split('-').reverse().join('/') + ' y no tiene seguimiento guardado');
          estado.classList.add('previo');
        } else if (mudo) {
          ponerTexto('estado-carrera', 'Salida a las ' + hora + ' · aún no ha llegado ninguna señal de su móvil');
          estado.classList.add('previo');
        } else if (!haArrancado) {
          ponerTexto('estado-carrera', 'Sale a las ' + hora + (diaCarrera() ? ' · ' + diaCarrera() : '') + (msHastaSalida() > 0 ? ' · ' + window.faltan(msHastaSalida()).toLowerCase() : '') + '. Esta página se actualiza sola.');
          estado.classList.add('previo');
        } else {
          const pr = previsiones(doneKm, data.data_at);
          ponerTexto('estado-carrera', pr ? (pr.prox ? 'Próximo avituallamiento: ' + pr.prox.name + ' (km ' + num(pr.prox.km) + ') ~' + pr.horaProx + ' · ' : '') +
            'Meta ~' + pr.horaMeta : '');
        }
      }

      pintarRitmo(data, doneKm, haArrancado, enMeta);
      pintarListaAvit(data, doneKm, haArrancado, enMeta);
      { const vacio = document.getElementById('ritmo-vacio'), cr = document.getElementById('ritmo');
        if (vacio && cr) { vacio.hidden = !cr.hidden; vacio.closest('section').hidden = !vacio.hidden && estado.textContent.startsWith('Esta carrera fue'); } }      // ya pasó: no habrá ritmo

      // pie de estado: en meta, sin señal o la hora del último dato
      // solo se escribe si cambia: reescribir lo mismo cada 5 s hacía que un lector de pantalla lo leyera una y otra vez
      let texto = '';
      const hueco = ultimoDato ? (ahoraServidor() - new Date(ultimoDato)) : 0;
      {
        const pr = haArrancado && !enMeta && hueco > 240000 && data.status_label === 'En carrera'
          ? previsiones(doneKm, data.data_at) : null;
        if (enMeta) pildora('En meta', 'meta');
        else if (sinLlegada) pildora('Terminada', 'meta');
        else if (mudo) pildora('Sin señal', 'sin');
        else if (data.status_label !== 'En carrera') {
          // carrera preparada para hoy o más adelante: que se vea que va a haber directo
          const hoy = new Date().toLocaleDateString('sv-SE', { timeZone: CARRERA.zona_horaria });
          pildora(CARRERA.fecha && CARRERA.fecha >= hoy ? 'Antes de salir' : '', 'previo');
        }
        else if (!haArrancado) pildora(data.lat != null ? 'En la salida' : 'Antes de salir', 'previo');
        else if (hueco > 240000) pildora('Sin cobertura', 'sin');
        else { pildora('En directo', 'vivo'); autoSeguirDirecto(); }
        pintarFantasma(pr ? pr.est : null);
        if (sinLlegada) texto = '';
        else if (pr) {
          texto = 'Sin cobertura desde las ' + fmtTime(ultimoDato) + ', en el km ' + num(doneKm) + '. ' +
            'A su ritmo estará ahora hacia el km ' + num(pr.est, 0) + ' (la marca transparente del mapa).';
        } else if (ultimoDato && hueco > 240000 && data.status_label === 'En carrera') {
          texto = 'Sin datos nuevos desde las ' + fmtTime(ultimoDato) +
            ' · parado o sin cobertura';
        } else if (data.lejos && haArrancado && !enMeta) {
          texto = 'Se ha alejado del recorrido: su sitio no se enseña.';
        } else if (ultimoDato && data.lat != null) {
          texto = 'Última actualización: ' + fmtTime(ultimoDato) +
            (data.fuente_posicion === 'movil' ? ' · GPS del móvil' : data.fuente_posicion === 'igpsport' ? ' · iGPSPORT' : '');
        }
        ponerTexto('live-updated', texto);
      }

      if (data.lat != null && data.lon != null) {
        if (!haArrancado) placeRiderMarker(data.lat, data.lon);
        geoHint.textContent = '';
      } else if (!haArrancado) {
        if (riderMarkerEl) {
          riderMarkerEl.remove();
          riderMarkerEl = null;
          riderMarkerPos = null;
        }
        geoHint.textContent = data.status_label === 'En carrera'
          ? 'Buscando la posición del corredor…'
          : '';
      }
    })
    .catch(err => {
      // un fallo suelto (un túnel, un cambio de antena) no se avisa; dos
      // seguidos (~10 s sin datos) sí
      fallosSeguidos++;
      if (fallosSeguidos >= 2) avisoConexion(true);
      if (fallosSeguidos === 8 && ritmoActual === 5000) ritmoSondeo(15000);      // mucho rato sin red: menos batería
      if (!(err instanceof TypeError) && err.name !== 'AbortError' && !/^HTTP/.test(err.message)) {
        console.error('pollLive:', err);   // fallo del código, no de la red
      }
    })
    .finally(() => { pidiendo = false; });
}

// el tiempo transcurrido se refresca cada segundo aunque no llegue poll nuevo;
// en meta NO se toca, que si no el cronómetro seguía corriendo
setInterval(() => {
  if (enMeta || sinLlegada) return;
  if (lastStartedAt) document.getElementById('m-time').textContent = fmtElapsedSince(lastStartedAt);
}, 1000);

// ---------- Resultado de la carrera ----------------------------------------
// resultado.json se genera con el FIT del ciclocomputador (tiempos, paso por cada
// avituallamiento y la traza real recortada a salida-meta).
let resultado = null;
let resultadoConsultado = false;
let repitiendo = false;
let kmsTraza = null;

const horaCarrera = iso => new Date(iso).toLocaleTimeString('es-ES',
  { hour: '2-digit', minute: '2-digit', timeZone: CARRERA.zona_horaria });
const fmtHM = s => fmtFinal(s * 1000);

// Km de la ruta de cada punto de la traza. Repartirla en proporción (como antes) la descolocaba: el track real mide distinto que
// la ruta y se va parando. Buscar el tramo más cercano, tampoco: en recorridos que pasan dos veces por el mismo sitio (el 16K de Tui,
// 28/11) saltaba al otro paso. Se mira la traza ENTERA: de cada punto, sus sitios posibles en la ruta, y gana el camino que menos se
// aparta avanzando lo mismo que avanzó él. Los puntos sin sitio (un atajo, GPS perdido) se reparten entre sus vecinos.
function encajarTraza(tr, ruta, cum) {
  const acc = [0];
  for (let j = 1; j < tr.length; j++) acc.push(acc[j - 1] + haversineKm(tr[j - 1], tr[j]));
  const tot = acc[acc.length - 1] || 1, fin = cum[cum.length - 1], esc = fin / tot, kx = Math.cos(ruta[0][0] * Math.PI / 180) * 111.2, ky = 111.2;
  const xs = ruta.map(p => p[1] * kx), ys = ruta.map(p => p[0] * ky), capas = [];
  tr.forEach((p, j) => {
    const c = []; let mejor = null;      // el mínimo de cada pasada cerca del punto
    const X = p[1] * kx, Y = p[0] * ky;
    for (let i = 0; i < ruta.length - 1; i++) {
      const ax = xs[i], ay = ys[i], bx = xs[i + 1] - ax, by = ys[i + 1] - ay, px = X - ax, py = Y - ay, l2 = bx * bx + by * by;
      let d2 = 9; const m = 0.12 + Math.abs(bx) + Math.abs(by);
      if (px < m && px > -m && py < m && py > -m) { let t = l2 ? (px * bx + py * by) / l2 : 0; t = t < 0 ? 0 : t > 1 ? 1 : t; const u = px - t * bx, v = py - t * by; d2 = u * u + v * v;
        if (d2 < 0.0144) { const d = Math.sqrt(d2); if (!mejor || d < mejor.d) mejor = { d, km: cum[i] + t * (cum[i + 1] - cum[i]) }; if (cum[i + 1] - mejor.km > 0.3) { c.push(mejor); mejor = null; } } }
      if (d2 >= 0.0144 && mejor) { c.push(mejor); mejor = null; }
    }
    if (mejor) c.push(mejor);
    if (!c.length) return;
    const ant = capas[capas.length - 1];
    for (const x of c) {
      x.coste = Infinity;
      if (!ant) x.coste = x.d + x.km * 0.3;
      else for (const y of ant.c) {
        const av = x.km - y.km, coste = y.coste + x.d + Math.abs(av - (acc[j] - ant.acc) * esc) * 0.5 + (av < -0.03 ? 5 - av : 0);
        if (coste < x.coste) { x.coste = coste; x.de = y; }
      }
    }
    capas.push({ j, acc: acc[j], c });
  });
  const kms = acc.map(a => a * esc);
  if (capas.length < tr.length / 2) return kms;      // apenas se parece a la ruta: el reparto de siempre
  const fijos = []; let x = capas[capas.length - 1].c.reduce((a, b) => (b.coste + (fin - b.km) * 0.3 < a.coste + (fin - a.km) * 0.3 ? b : a));
  for (let n = capas.length - 1; n >= 0; n--) { fijos.unshift([capas[n].j, x.km]); x = x.de; }
  if (fijos[0][0] > 0) fijos.unshift([0, 0]);
  
  // acaba en la meta solo si acabó cerca de ella: quien recortó (en la BTT de Barro, 6 km antes) se queda donde paró
  const ult = fijos[fijos.length - 1]; if (fin - ult[1] < 0.5) ult[1] = fin;
  if (ult[0] < tr.length - 1) fijos.push([tr.length - 1, ult[1]]);
  for (let n = 1; n < fijos.length; n++) fijos[n][1] = Math.max(fijos[n][1], fijos[n - 1][1]);
  for (let n = 1; n < fijos.length; n++) {
    const [ja, ka] = fijos[n - 1], [jb, kb] = fijos[n], largo = acc[jb] - acc[ja];
    for (let j = ja; j <= jb; j++) kms[j] = ka + (kb - ka) * (largo > 0 ? (acc[j] - acc[ja]) / largo : (j - ja) / (jb - ja));
  }
  return kms;
}
function calcularKmsTraza() {
  const tr = (resultado || {}).traza || [];
  if (kmsTraza || tr.length < 2 || routeLatLon.length < 2) return;
  kmsTraza = encajarTraza(tr, routeLatLon, routeCumKm).map(k => k * (factorKm || 1));
}

// Ritmo de cada kilómetro, con la hora a la que se pasó por cada uno. Una traza repartida a ritmo fijo (sin las horas del reloj)
// daría todos iguales: eso no es un dato y no se enseña.
function ritmosPorKm(kms, seg) {
  const fin = kms[kms.length - 1], paso = fin <= 45 ? 1 : 5, en = km => {
    const i = kms.findIndex(k => k >= km);
    if (i < 1) return i ? seg[seg.length - 1] : seg[0];
    return seg[i - 1] + (seg[i] - seg[i - 1]) * (km - kms[i - 1]) / ((kms[i] - kms[i - 1]) || 1);
  };
  const r = [];
  for (let d = 0; d < fin - 0.2; d += paso) { const h = Math.min(d + paso, fin); r.push({ de: d, a: h, s: (en(h) - en(d)) / (h - d), paso: en(h) }); }
  const s = r.map(x => x.s);
  return r.length > 2 && Math.max(...s) > Math.min(...s) * 1.02 ? r : [];
}
function pintarKms() {
  const lista = document.getElementById('km-barras'), tr = resultado.traza || [];
  if (!lista || lista.children.length || !kmsTraza || !totalRouteKm) return;
  const r = ritmosPorKm(kmsTraza, tr.map(p => p[2]));
  if (!r.length) return;
  const media = (tr[tr.length - 1][2] - tr[0][2]) / (kmsTraza[kmsTraza.length - 1] - kmsTraza[0]), dif = r.map(x => (media - x.s) / media);
  // la escala la marca lo normal: una parada larga no aplasta a los demás
  const orden = dif.map(Math.abs).sort((a, b) => a - b), tope = orden[Math.floor((orden.length - 1) * 0.9)] || 1, mejor = Math.min(...r.map(x => x.s));
  const salida = new Date(resultado.salida).getTime(), corto = s => enBici() ? num(3600 / s) : mmss(s);
  r.forEach((x, i) => {
    const li = document.createElement('li'), n = document.createElement('span'), b = document.createElement('i'), v = document.createElement('b');
    const hasta = x.a % 1 > 0.01 ? num(x.a) : String(Math.round(x.a));
    li.className = (dif[i] >= 0 ? 'rapido' : 'lento') + (x.s === mejor ? ' mejor' : '');
    li.style.setProperty('--v', Math.max(0.02, Math.min(1, Math.abs(dif[i]) / tope)).toFixed(3));
    n.className = 'km'; n.textContent = hasta; v.textContent = corto(x.s); b.setAttribute('aria-hidden', 'true');
    li.title = 'Del km ' + num(x.de, 0) + ' al ' + hasta + ': ' + ritmoTxt(x.s) + (isFinite(salida) ? ' · pasó a las ' + horaCarrera(new Date(salida + x.paso * 1000).toISOString()) : '');
    li.append(n, b, v); lista.append(li);
  });
  lista.style.setProperty('--n', r.length);
  ponerTexto('km-sub', 'La línea es la media, ' + ritmoTxt(media) + '. En verde, más rápido; en gris, más lento. El mejor, ' + ritmoTxt(mejor) + '.');
  document.getElementById('bloque-km').hidden = false;
}

// cabecera con lo REAL y, entre paréntesis, lo previsto (carrera.json)
function cabeceraReal(r) {
  const pon = (id, real, unidad, previsto) => {
    const b = document.getElementById(id);
    if (!b || real == null) return;
    b.textContent = real;
    b.dataset.real = '1';
    b.parentElement.lastChild.textContent = ' ' + unidad + (previsto && previsto !== real ? ' de ' + previsto : '');   // como «2h 00m de 5 h»
  };
  pon('stat-dist', num(r.distancia_km), 'km', Math.abs(r.distancia_km - CARRERA.distancia_km) >= 0.05 ? numKm(CARRERA.distancia_km) : '');
  pon('stat-gain', r.desnivel_m != null ? miles(r.desnivel_m) : null, 'm D+', CARRERA.desnivel_m ? miles(CARRERA.desnivel_m) : '');
}

function pintarResultado() {
  const r = resultado; if (!r.distancia_km) r.distancia_km = CARRERA.distancia_km;      // sin la medida del reloj, la oficial
  const falta = document.getElementById('sin-ruta'); if (falta) falta.textContent = NO_GUARDADO;
  ['speed', 'hr', 'grad', 'left'].forEach(n => verCasilla(n, false));
  ['dist', 'time'].forEach(n => verCasilla(n, true)); verCasilla('speed-avg', !!r.velocidad_media_mov);
  // pulso y cadencia solo si el FIT los trae (si no, salían casillas con «—»)
  verCasilla('hr-avg', r.pulso_medio != null);
  verCasilla('cad', r.cadencia_media != null);
  const barra = document.getElementById('progreso-barra');
  if (barra) barra.style.width = '100%';
  document.querySelector('.metricas').classList.remove('sin-datos');
  ponerTexto('m-dist', num(r.distancia_km));
  ponerTexto('m-time', fmtHM(r.tiempo_oficial_s));
  ponerVelocidad('m-speed-avg', r.velocidad_media_mov, 'en movimiento');
  if (r.tiempo_oficial_s) {
    ponerVelocidad('m-speed-total', r.distancia_km / (r.tiempo_oficial_s / 3600), 'de media'); verCasilla('speed-total', true);
    // sin paradas, los dos son el mismo: se queda la media
    if (document.getElementById('m-speed-avg').textContent === document.getElementById('m-speed-total').textContent) verCasilla('speed-avg', false);
  }
  cabeceraReal(r);
  ponerTexto('m-hr-avg', entero(r.pulso_medio));
  // corriendo son pasos; el reloj a veces cuenta los de un solo pie
  ponerTexto('m-cad-avg', entero(!enBici() && r.cadencia_media < 110 ? r.cadencia_media * 2 : r.cadencia_media));
  ponerTexto('m-cad-txt', enBici() ? 'rpm de media' : 'pasos/min');
  // el resultado va arriba, antes del mapa: era lo primero que había que ver
  // y quedaba debajo del mapa y la leyenda
  const estado = document.getElementById('estado-carrera');
  estado.classList.remove('previo', 'meta');
  estado.textContent = '';
  ponerTexto('aviso-titulo', 'Terminada en ' + fmtHM(r.tiempo_oficial_s));
  // corto a propósito: en el móvil pequeño partía en dos líneas (el "de 12 h"
  // ya sale en la cabecera)
  ponerTexto('aviso-sub', [r.distancia_km ? num(r.distancia_km) + ' km' : '', r.llegada ? 'llegada a las ' + horaCarrera(r.llegada) : ''].filter(Boolean).join(' · '));
  document.getElementById('aviso-resultado').hidden = false;
  ponerTexto('sec-ahora', 'Resultado');
  ponerTexto('stat-limite', fmtHM(r.tiempo_oficial_s)); document.getElementById('stat-limite').parentElement.hidden = false;
  const etiqueta = document.querySelector('#stat-limite + i');
  if (etiqueta) etiqueta.textContent = CARRERA.limite_h ? 'de ' + String(CARRERA.limite_h).replace('.', ',') + ' h' : 'de tiempo';
  ponerTexto('live-updated',
    'Datos del ' + (enBici() ? 'ciclocomputador' : 'reloj') +
    (r.tiempo_movimiento_s && fmtHM(r.tiempo_movimiento_s) !== fmtHM(r.tiempo_oficial_s) ? ' · ' + fmtHM(r.tiempo_movimiento_s) + ' en movimiento' : ''));
  // mapa y perfil hechos hasta donde acabó, con la foto ahí
  if (totalRouteKm) {
    calcularKmsTraza();
    pintarKms();
    currentKm = kmsTraza ? kmsTraza[kmsTraza.length - 1] : totalRouteKm;
    pixelPerfilPintado = null;
    drawTraveledLine(currentKm, true);
    drawElevationMarkers();
    const fin = pointAtKm(currentKm / (factorKm || 1));
    if (fin) placeRiderMarker(fin[0], fin[1]);
  }
  const lista = document.getElementById('pasos');
  if (!lista.children.length) {
    const salida = new Date(r.salida);
    (r.pasos || []).forEach((p, i) => {
      const li = document.createElement('li');
      const trans = (new Date(p.hora) - salida) / 1000;
      li.innerHTML = '<span class="n">' + (i + 1) + '</span><span class="nombre"></span>' +
        '<span class="km">km ' + num(p.km) + ' · +' + fmtHM(trans) + '</span><span class="hora">' + horaCarrera(p.hora) + '</span>';
      li.children[1].textContent = p.nombre;   // el nombre como texto, no HTML
      lista.appendChild(li);
    });
  }
  // sin parciales (FIT sin pasos) no se enseña un título con nada debajo
  document.getElementById('resultado').hidden = !lista.children.length;
}

// ---------- Repetición ----------
// La carrera entera en un minuto (hasta 90 s las largas): la foto va siempre por el trazado y la cámara la acompaña, girando con la ruta.
// Se puede parar, ir a cualquier punto y acelerar. Con «reducir movimiento», o si el móvil no da para tanto, la ruta entera quieta.
let rep = null, mandos = null;
function rutaEntera(ms) {
  if (!mapReady || !routeBounds) return;
  const b = [[routeBounds[0], routeBounds[1]], [routeBounds[2], routeBounds[3]]], duration = QUIETO ? 0 : ms;
  if (!vista3d) { map3d.fitBounds(b, { padding: 30, pitch: 0, bearing: 0, duration }); return; }
  // fitBounds no cuenta con la inclinación y dejaba la ruta pequeña, en un tercio del mapa: se mide sobre el plano inclinado y se ajusta
  const t = map3d.transform.clone(), e = HUECO_MAPA(), an = t.width - 60, al = t.height - e.top - e.bottom - 60, c = map3d.cameraForBounds(b, { padding: 30, bearing: -20 });
  // con las alturas ya cargadas, cada punto a la suya: entre montes, el trazado sube en pantalla y se salía por arriba
  const rel = map3d.terrain, alto = q => rel && rel.exaggeration ? rel.getElevationForLngLatZoom(q, t.tileZoom) / rel.exaggeration * 1.4 : 0;
  t.zoom = c.zoom; t.center = c.center; t.bearing = -20; t.pitch = 50;
  for (let i = 0; i < 5; i++) {
    t.elevation = alto(t.center);
    const p = routeLatLon.map(q => new maplibregl.LngLat(q[1], q[0])).map(q => t.coordinatePoint(t.locationCoordinate(q), alto(q), t.pixelMatrix3D)), xs = p.map(q => q.x), ys = p.map(q => q.y);
    const x0 = Math.min(...xs), x1 = Math.max(...xs), y0 = Math.min(...ys), y1 = Math.max(...ys);
    t.center = t.pointLocation(new maplibregl.Point((x0 + x1) / 2, (y0 + y1) / 2));
    t.zoom = Math.min(16, t.zoom + Math.log2(Math.min(an / (x1 - x0 || 1), al / (y1 - y0 || 1))));
  }
  map3d.easeTo({ center: t.center, zoom: t.zoom, pitch: 50, bearing: -20, duration });
}
const altitudEn = km => {
  const p = lastEleData && lastEleData.profile; if (!p || p.length < 2) return null;
  return p[Math.min(p.length - 1, Math.max(0, Math.round(km / p[p.length - 1].d * (p.length - 1))))].ele;
};
function repetirCarrera() {
  if (repitiendo) { acabarRepeticion(); return; }
  calcularKmsTraza();
  if (!kmsTraza) return;
  const tr = resultado.traza, boton = document.getElementById('btn-repeticion');
  // tiempo de película: las paradas largas (once minutos en un avituallamiento) pasan deprisa, con el reloj corriendo
  const eje = [0];
  for (let j = 1; j < tr.length; j++) { const dt = Math.max(0, tr[j][2] - tr[j - 1][2]); eje.push(eje[j - 1] + (kmsTraza[j] - kmsTraza[j - 1] < dt * 0.0003 ? dt * 0.15 : dt)); }
  const total = kmsTraza[kmsTraza.length - 1], dura = Math.min(90, Math.max(45, 45 + total * 0.7)), kmS = total / dura;
  // el zoom sale de lo deprisa que va: lo que cabe en pantalla son unos 9 s de película
  const lado = Math.min(map3dDiv.clientWidth, map3dDiv.clientHeight - 160) || 300;
  const zoom = Math.max(10.5, Math.min(15, Math.log2(78271.5 * Math.cos(routeLatLon[0][0] * Math.PI / 180) * lado / (kmS * 9000))));
  rep = { tr, eje, total, real: (resultado.distancia_km || total) / total, dura, zoom, i: 0, antes: 0, espera: QUIETO ? 0 : 1.3, cam: null, lentos: 0, vistos: 0, texto: 0, pasados: -1, plano: !matchMedia('(pointer: fine)').matches };
  repitiendo = true;
  boton.innerHTML = '<span class="ico">■</span><span class="txt"> Parar</span>';
  boton.setAttribute('aria-label', 'Parar la repetición');
  document.querySelector('.map-wrap').classList.add('repitiendo');
  mandos = mandos || window.mandosRepeticion(document.querySelector('.map-wrap')); mandos.alTirar = () => { if (rep) { rep.espera = 0; rep.texto = 0; } };
  mandos.abre();
  pixelPerfilPintado = null; ultimoRepintadoPesado = 0;
  marcadoresConPopup.forEach(m => { const p = m.getPopup(); if (p) p.remove(); });
  marcarSiguiendo(mapReady && !QUIETO);
  // ni sombras: siguen bajando y preparando alturas por el camino, y cada una daba un tirón (ponerSombras las vuelve a encender)
  if (mapReady && map3d.getLayer('sombras')) map3d.setLayoutProperty('sombras', 'visibility', 'none');
  if (QUIETO) rutaEntera(0); else if (rep.plano) soltarRelieve();
  if (innerWidth < 900) document.querySelector('.map-wrap').scrollIntoView({ block: 'center', behavior: QUIETO ? 'auto' : 'smooth' });
  requestAnimationFrame(pasoRepeticion);
}
// En el móvil la repetición va sin relieve, y en un ordenador que no dé, también
function soltarRelieve() {
  rep.plano = true;
  const m = map3d, mio = ++turnoRelieve;
  if (mapReady && m.getTerrain()) window.moverRelieve(m, 'terrain', m.getTerrain().exaggeration, 0, 450, null, () => m === map3d && mio === turnoRelieve);
}
function estadoEn(u) {      // u: de 0 a 1 de la película
  const { tr, eje } = rep, x = u * eje[eje.length - 1];
  if (eje[rep.i] > x) rep.i = 0;
  while (rep.i < tr.length - 2 && eje[rep.i + 1] <= x) rep.i++;
  const i = rep.i, e = eje[i + 1] > eje[i] ? Math.min(1, (x - eje[i]) / (eje[i + 1] - eje[i])) : 1;
  return { t: tr[i][2] + (tr[i + 1][2] - tr[i][2]) * e, km: kmsTraza[i] + (kmsTraza[i + 1] - kmsTraza[i]) * e };
}
function ritmoEn(km) {      // el del medio kilómetro de alrededor
  const { tr } = rep; let a = rep.i, b = rep.i + 1;
  while (a > 0 && km - kmsTraza[a] < 0.25) a--;
  while (b < tr.length - 1 && kmsTraza[b] - km < 0.25) b++;
  const dk = kmsTraza[b] - kmsTraza[a], dt = tr[b][2] - tr[a][2];
  return dk > 0.05 && dt > 0 ? dt / dk : null;
}
function camaraRepeticion(km, dt) {
  const f = factorKm || 1, p = pointAtKm(km / f), lejos = Math.max(0.15, rep.total / rep.dura * 2.5);
  const a = pointAtKm(Math.max(0, km - lejos * 0.3) / f), b = pointAtKm(Math.min(rep.total, km + lejos) / f), kx = Math.cos(p[0] * Math.PI / 180);
  const dx = (b[1] - a[1]) * kx, dy = b[0] - a[0], c = map3d.getCenter();
  if (!rep.cam) rep.cam = { lat: c.lat, lng: c.lng, zoom: map3d.getZoom(), pitch: map3d.getPitch(), rumbo: map3d.getBearing() };
  const m = rep.cam, va = tau => 1 - Math.exp(-dt / tau);
  m.lat += (p[0] - m.lat) * va(0.22); m.lng += (p[1] - m.lng) * va(0.22);
  m.zoom += (rep.zoom - m.zoom) * va(0.55); m.pitch += ((vista3d ? 55 : 0) - m.pitch) * va(0.55);
  const rumbo = !vista3d ? 0 : Math.hypot(dx, dy) > 1e-5 ? Math.atan2(dx, dy) * 180 / Math.PI : m.rumbo;
  m.rumbo += (((rumbo - m.rumbo) % 360 + 540) % 360 - 180) * va(1.4);      // gira despacio: siguiendo cada curva, mareaba
  // la cámara sube y baja con él: la librería la dejaba a la altura de la salida, y en lo alto del monte la foto se iba por arriba
  const r = map3d.terrain;
  if (r) {
    const suelo = r.getElevationForLngLatZoom(new maplibregl.LngLat(p[1], p[0]), map3d.transform.tileZoom);
    m.alto = m.alto == null ? map3d.transform.elevation : m.alto + (suelo - m.alto) * va(0.8);
    map3d._elevationFreeze = true; map3d.transform.elevation = m.alto;
  }
  map3d.jumpTo({ center: [m.lng, m.lat], zoom: m.zoom, pitch: m.pitch, bearing: m.rumbo });
}
function pasoRepeticion(ahora) {
  if (!repitiendo) return;
  const crudo = rep.antes ? (ahora - rep.antes) / 1000 : 0, dt = Math.min(0.1, crudo); rep.antes = ahora;
  // primero baja el relieve, con la cámara quieta: soltarlo ocupa la gráfica un cuarto de segundo, y en pleno vuelo se notaba
  const baja = siguiendo && mapReady && rep.plano && !!map3d.getTerrain();
  if (baja) rep.cam = null;
  else if (rep.espera > 0) rep.espera -= dt;      // y la cámara llega a la salida antes de que eche a andar
  else mandos.avanza(dt, rep.dura);
  const { t, km } = estadoEn(mandos.u), f = factorKm || 1;
  if (km < currentKm - 0.01) ultimoRepintadoPesado = 0;      // hacia atrás: el perfil se recoge ya
  pintarProgreso(km, pointAtKm(km / f), km * rep.real);
  if (siguiendo && mapReady && !baja) {
    camaraRepeticion(km, dt);
    if (crudo && crudo < 1 && ++rep.vistos > 20) rep.lentos += crudo > (rep.plano ? 0.075 : 0.04) ? 1 : -1;
    if (rep.lentos > 25 && !rep.plano) { rep.lentos = 0; soltarRelieve(); }      // no da: primero fuera el relieve
    else if (rep.lentos > 25) { rep.lentos = -1e9; marcarSiguiendo(false); rutaEntera(700); }      // y si ni así, la ruta entera, que no pesa
    rep.lentos = Math.max(rep.lentos, rep.lentos < -1e6 ? -1e9 : 0);
  } else rep.cam = null;
  if (ahora - rep.texto > 150) { rep.texto = ahora; textosRepeticion(t, km); }
  if (mandos.acabada()) { rep.fin = rep.fin || ahora; if (ahora - rep.fin > 900) { acabarRepeticion(); return; } } else rep.fin = 0;
  requestAnimationFrame(pasoRepeticion);
}
function textosRepeticion(t, km) {
  const ms = new Date(resultado.salida).getTime() + t * 1000, hora = isNaN(ms) ? '' : horaCarrera(new Date(ms).toISOString());
  const ritmo = ritmoEn(km), alto = altitudEn(km);
  ponerTexto('m-time', fmtHM(t));
  ponerTexto('aviso-titulo', [hora, 'km ' + num(km * rep.real)].filter(Boolean).join(' · '));
  const ritmoYa = ritmo && ritmo < 1500 ? ritmoTxt(ritmo) : 'parado', kms = num(km * rep.real);
  mandos.textos([[hora || fmtHM(t)], ['km ' + kms], [ritmoYa], [alto == null ? '' : Math.round(alto) + ' m']], [hora, 'kilómetro ' + kms].filter(Boolean).join(', '));
  // las chinchetas que va pasando dan un salto y dicen a qué hora
  const pasos = resultado.pasos || [];
  aidStations.forEach(s => {
    if (!s.el) return;
    const si = km >= s.km, p = pasos.find(x => Math.abs(x.km - s.km) < 0.05);
    if (si !== s.el.classList.contains('pasada')) { s.el.classList.toggle('pasada', si); if (p) s.el.dataset.hora = horaCarrera(p.hora); }
  });
  const n = pasos.filter(p => p.km <= km).length;
  if (n !== rep.pasados) { rep.pasados = n; document.querySelectorAll('#pasos li').forEach((li, k) => { li.classList.toggle('actual', k === n - 1); }); }
}
function acabarRepeticion() {
  const boton = document.getElementById('btn-repeticion');
  repitiendo = false; rep = null;
  boton.innerHTML = '<span class="ico">▶</span><span class="txt"> Repetición</span>';
  boton.setAttribute('aria-label', 'Ver la carrera en 1 minuto');
  document.querySelector('.map-wrap').classList.remove('repitiendo'); mandos.cierra();
  document.querySelectorAll('#pasos li').forEach(li => li.classList.remove('actual'));
  aidStations.forEach(s => s.el && s.el.classList.remove('pasada'));
  marcarSiguiendo(false); rutaEntera(1600);
  if (mapReady) relieveVivo();
  pintarResultado();
}
// mover el mapa a mano suelta la cámara; «Seguir» la vuelve a poner
map3dDiv.addEventListener('mousedown', () => { if (repitiendo) marcarSiguiendo(false); });
map3dDiv.addEventListener('wheel', e => { if (repitiendo && (e.ctrlKey || e.metaKey)) marcarSiguiendo(false); }, { passive: true });
map3dDiv.addEventListener('touchstart', e => { if (repitiendo && e.touches.length > 1) marcarSiguiendo(false); }, { passive: true });
document.getElementById('btn-repeticion').addEventListener('click', repetirCarrera);

// en una carrera archivada el resultado es la página: si falla, se vuelve a pedir (salía «tiempo final —» hasta recargar)
const pedirResultado = () => fetchConTiempo('resultado.json?_=' + Date.now(), 8000).then(r => {
  if (r.ok) return r.json();
  if (ARCHIVADA && r.status !== 404) throw new Error('HTTP ' + r.status);
  return null;
}).catch(e => { if (!ARCHIVADA) throw e; return new Promise(ok => setTimeout(ok, 4000)).then(pedirResultado); });
precargado('resultado.json', pedirResultado)
  .catch(() => ARCHIVADA ? pedirResultado() : null)
  .then(d => { resultado = d; resultadoConsultado = true; pollLive(); });

// ---------- avisos en el móvil (Web Push): salida, avituallamientos y meta, aunque la web esté cerrada ----------
(function campanaAvisos() {
  const btn = document.getElementById('campana'), caja = document.getElementById('campana-ayuda');
  const txt = document.getElementById('campana-txt'), okb = document.getElementById('campana-ok');
  if (!btn || !caja || ARCHIVADA) return;
  const ios = /iP(hone|ad|od)/.test(navigator.userAgent) || (navigator.platform === 'MacIntel' && navigator.maxTouchPoints > 1);
  const instalada = navigator.standalone === true || matchMedia('(display-mode: standalone)').matches;
  const puede = 'serviceWorker' in navigator && 'PushManager' in window && 'Notification' in window;
  const decir = t => { txt.textContent = t; caja.hidden = false; };
  okb.addEventListener('click', () => { caja.hidden = true; btn.focus({ preventScroll: true }); });
  const b64 = s => Uint8Array.from(atob((s + '='.repeat((4 - s.length % 4) % 4)).replace(/-/g, '+').replace(/_/g, '/')), c => c.charCodeAt(0));
  const poner = si => {
    btn.setAttribute('aria-pressed', si ? 'true' : 'false'); btn.classList.toggle('activo', si);
    btn.title = si ? 'Avisos activados: toca para quitarlos' : 'Avisarme de la salida, los avituallamientos y la meta';
  };
  const post = (u, d) => fetch(u, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(d) });
  // la suscripción del navegador es UNA para todas las campanas (esta, la de cada carrera en directo y la del corredor): si esta
  // está puesta lo dice su propia marca, y al quitarla no se anula la suscripción, que dejaría mudas a las otras
  const MARCA = 'avisos.principal';
  const apuntada = si => { try { if (si === undefined) return localStorage.getItem(MARCA); localStorage.setItem(MARCA, si ? '1' : '0'); } catch (e) { /* da igual */ } return null; };
  let clave = null;
  fetch('/api/push/clave').then(r => r.ok ? r.json() : null).then(async d => {
    if (!d || !d.clave) return;                 // avisos sin montar en el servidor: sin campana
    clave = d.clave; btn.hidden = false;
    if (puede) {
      try { const reg = await navigator.serviceWorker.getRegistration('/avisos/'); const hay = !!(reg && await reg.pushManager.getSubscription());
        // quien la activó antes de que hubiera marca y no sigue ninguna carrera en directo: la tenía puesta aquí
        const otras = Object.keys(localStorage).some(k => k.startsWith('sigo.'));
        poner(hay && (apuntada() === '1' || (apuntada() === null && !otras))); } catch (e) { /* sin almacenamiento */ }
    }
  }).catch(() => {});
  btn.addEventListener('click', async () => {
    if (!puede) {
      return decir(ios && !instalada
        ? 'En el iPhone los avisos llegan con la web instalada: toca Compartir → «Añadir a pantalla de inicio», abre Sígueme CC desde el icono y toca otra vez la campana.'
        : 'Este navegador no puede recibir avisos. Prueba con Chrome, Edge, Firefox o Safari al día.');
    }
    // Safari (iPhone) solo deja pedir permiso en el mismo toque: se pide ANTES de cualquier espera
    const activando = btn.getAttribute('aria-pressed') !== 'true';
    const permiso = activando && Notification.permission === 'default' ? Notification.requestPermission() : null;
    try {
      const reg = await navigator.serviceWorker.register('/sw-avisos.js', { scope: '/avisos/' });
      if (!reg.active) {
        const w = reg.installing || reg.waiting;
        if (w) await new Promise(ok => { const mira = () => { if (w.state === 'activated' || w.state === 'redundant') ok(); }; w.addEventListener('statechange', mira); mira(); });
      }
      const actual = await reg.pushManager.getSubscription();
      if (!activando) {
        if (actual) { const r = await post('/api/push/baja', { endpoint: actual.endpoint }); if (!r.ok) throw new Error('baja ' + r.status); }
        apuntada(false); poner(false);
        return decir('Avisos quitados. Puedes volver a activarlos con la campana.');
      }
      if ((permiso ? await permiso : Notification.permission) !== 'granted') {
        return decir('Sin permiso no te podemos avisar. Actívalo en los ajustes del navegador (en el iPhone: Ajustes → Notificaciones → Sígueme CC) y vuelve a tocar la campana.');
      }
      const sub = actual || await reg.pushManager.subscribe({ userVisibleOnly: true, applicationServerKey: b64(clave) });
      const r = await post('/api/push/alta', sub.toJSON());
      if (!r.ok) { if (!actual) await sub.unsubscribe(); throw new Error('alta ' + r.status); }
      apuntada(true); poner(true);
      decir('Listo: te avisaremos de la salida, de cada avituallamiento y de la llegada a meta, aunque tengas la web cerrada.');
    } catch (e) {
      console.warn('[avisos]', e && e.name, e && e.message);
      decir(activando ? 'No se pudieron activar los avisos. Comprueba la conexión y vuelve a intentarlo.' : 'No se pudieron quitar los avisos: siguen activados. Comprueba la conexión y vuelve a intentarlo.');
    }
  });
})();

pollLive();
// la red se queda muda nada más abrir: sin esto tardaba más de medio minuto en decir algo
setTimeout(() => { if (!yaPintado && !document.hidden) avisoConexion(true); }, 12000);
// con resultado (carrera terminada) basta con mirar cada minuto si empieza otra
ritmoSondeo(5000);
// al desbloquear el móvil o volver a la pestaña, datos al momento (antes había
// que esperar al siguiente turno, y en segundo plano el navegador los frena)
document.addEventListener('visibilitychange', () => { if (!document.hidden) pollLive(); });
window.addEventListener('online', pollLive);
window.addEventListener('offline', () => avisoConexion(true));

// las cifras y el estado «laten» una vez cuando cambian: se nota que la web está viva (sin movimiento si el sistema lo pide).
// El crono, que cambia cada segundo, no late.
if (!QUIETO) {
  const vistos = new WeakMap();
  new MutationObserver(muts => {
    for (const m of muts) {
      const el = m.target.nodeType === 3 ? m.target.parentElement : m.target;
      const caja = el && el.closest && el.closest('.metrica, #pill-estado');
      if (!caja || repitiendo || caja.dataset.tile === 'time') continue;
      const t = caja.textContent;
      if (vistos.get(caja) === t) continue;
      if (vistos.has(caja)) { caja.classList.remove('cambia'); void caja.offsetWidth; caja.classList.add('cambia'); }
      vistos.set(caja, t);
    }
  }).observe(document.body, { childList: true, characterData: true, subtree: true });
}
