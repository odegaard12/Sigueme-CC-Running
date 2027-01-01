// Una carrera en directo con varios corredores (/d/<id>): el mapa con cada uno, su km y su tiempo, cada 10 s.
// Con la invitación (#unirse=…) se apunta uno desde su móvil; su identificador se queda en ESTE navegador
// (localStorage) para volver a configurar el móvil. Los textos, siempre con textContent.
'use strict';
const $ = id => document.getElementById(id);
const ID = location.pathname.split('/').filter(Boolean).pop();
const km = v => String(Math.round(v * 10) / 10).replace('.', ',');
const miles = v => String(Math.round(v)).replace(/\B(?=(\d{3})+(?!\d))/g, '.');
const MESES = ['ene', 'feb', 'mar', 'abr', 'may', 'jun', 'jul', 'ago', 'sep', 'oct', 'nov', 'dic'];
const fecha = iso => { const [a, m, d] = String(iso || '').split('-'); return a && m && d ? Number(d) + ' ' + MESES[Number(m) - 1] + ' ' + a : ''; };
const tiempo = s => { const h = Math.floor(s / 3600), m = Math.floor(s % 3600 / 60), x = Math.floor(s % 60); return (h ? h + 'h ' + String(m).padStart(2, '0') : m) + 'm ' + String(x).padStart(2, '0') + 's'; };
const SITUACION = { sin_empezar: 'Aún sin salir', en_la_salida: 'En la salida', corriendo: 'Corriendo', en_meta: 'En meta', retirado: 'Retirado' };
const ESTADO = { proxima: 'Próxima', en_directo: 'En directo', terminada: 'Terminada' };
const clave = 'directo.' + ID;
const token = new URLSearchParams(location.hash.slice(1)).get('unirse');
let enlazado = new URLSearchParams(location.hash.slice(1)).get('c');      // «Compartir el directo de Ana»: se abre ya con Ana elegida
let mapa = null, marcas = {}, datos = null, elegido = null;
let deCopia = false;        // lo que se enseña es la copia guardada: no se sabe si los corredores tienen señal
let puedoVolver = false, borrado = false;      // me retiré (y aún se puede volver) · borré mis datos
// la hora es la de la carrera (no la del que mira, que puede estar en Canarias o en Portugal) y el «ahora», el del servidor:
// con el reloj del móvil adelantado, todos salían «sin señal»
let desfase = 0;
const TIT_MOVIL = $('tit-movil').textContent;
const ahora = () => Date.now() + desfase;
const hora = ms => new Date(ms).toLocaleTimeString('es-ES', { hour: '2-digit', minute: '2-digit', timeZone: 'Europe/Madrid' });

const acabada = () => !!(datos && datos.estado === 'terminada');
// con la carrera acabada, quien siguió «corriendo» (no se le detectó la llegada) sale «Sin llegada», no «Corriendo»
const etiqueta = g => acabada() && (g.situacion === 'corriendo' || g.situacion === 'en_la_salida') ? 'Sin llegada'
  : acabada() && g.situacion === 'sin_empezar' ? 'No salió' : (SITUACION[g.situacion] || '');
function guardado() { try { return localStorage.getItem(clave); } catch (e) { return null; } }
// ritmo medio desde la salida real, en min/km (hace falta 300 m para que valga algo)
// en carrera: «sin señal desde las 12:03» si lleva más de 3 min sin mandar posición; «batería baja» por debajo del 20 %
function alerta(g) {
  if (acabada() || (g.situacion !== 'corriendo' && g.situacion !== 'en_la_salida')) return '';
  const a = [];
  if (!deCopia && g.visto && ahora() / 1000 - g.visto > 180) a.push('sin señal desde las ' + window.horaPrevista(g.visto * 1000, ahora()));
  if (g.lejos) a.push('lejos del recorrido: su sitio no se enseña');
  if (g.bateria != null && g.bateria < 20) a.push('batería baja (' + g.bateria + '\u00a0%)');
  return a.join(' · ');
}
// llegada prevista: su ritmo medio desde la salida real aplicado a los km que le faltan (desde el km 1, para que valga algo)
// el tiempo hasta su ÚLTIMO punto (si no, sin señal el ritmo empeoraría solo mientras el reloj sigue corriendo)
// «última posición hace 2 min»: tranquiliza a quien sigue (sabe que llega señal)
function visto(g) { if (deCopia || acabada() || g.situacion !== 'corriendo' || !g.visto) return ''; const s = ahora() / 1000 - g.visto; return 'última posición hace ' + (s < 90 ? Math.max(1, Math.round(s)) + ' s' : Math.round(s / 60) + ' min'); }
function hastaUltimo(g) { return g.visto && g.salida && g.visto > g.salida ? g.visto - g.salida : g.tiempo_s; }
function prevista(g) {
  const t = hastaUltimo(g);
  if (acabada() || g.situacion !== 'corriendo' || !(g.km >= 1) || !(t > 0) || !(datos && datos.distancia_km > g.km)) return '';
  const eta = (g.salida || ahora() / 1000 - g.tiempo_s) + t / g.km * datos.distancia_km;
  return 'llega hacia las ' + window.horaPrevista(Math.max(ahora(), eta * 1000), ahora());      // nunca una hora ya pasada (sin señal cerca del final)
}
function ritmo(g) { const t = g.situacion === 'en_meta' ? g.tiempo_s : hastaUltimo(g); if (!(t > 0 && g.km >= 0.3)) return ''; const sp = Math.round(t / g.km); return Math.floor(sp / 60) + ':' + String(sp % 60).padStart(2, '0') + '\u00a0min/km'; }
// un color por corredor (por orden de apuntarse), para distinguirlos en el mapa, en la tira y en la lista; el trazado es lima
const PALETA = ['#ff7a59', '#4cc9f0', '#c77dff', '#ffd166', '#06d6a0', '#ff6fb5'];
const color = g => PALETA[(g.n || 0) % PALETA.length];
// puesto de cada uno: por tiempo los que han llegado y, detrás, por km los que corren (la lista ya viene en ese orden)
function puestos(d) { const m = {}; let p = 0; if (d.corredores.length > 1) for (const g of d.corredores) if (g.situacion === 'en_meta' || g.situacion === 'corriendo') m[g.cid] = ++p; return m; }
function distanciaAlPrimero(g, d, pu) {
  if (g.situacion !== 'corriendo' || !(pu[g.cid] > 1)) return '';
  const l = d.corredores.find(x => pu[x.cid] === 1); if (!l) return '';
  const dif = (l.situacion === 'en_meta' ? d.distancia_km : l.km) - g.km;
  return dif >= 0.1 ? 'a\u00a0' + km(dif) + '\u00a0km del primero' : 'junto al primero';
}
function iniciales(n) { return n.split(/\s+/).filter(Boolean).slice(0, 2).map(x => [...x][0]).join('').toUpperCase() || '·'; }

function pintar(d) {
  datos = d;
  if (enlazado) { if (d.corredores.some(g => g.cid === enlazado)) elegido = enlazado; else enlazado = null; }
  // la lista se rehace en cada refresco: quien va con teclado no puede perder el sitio cada 10 s
  const conFoco = document.activeElement && document.activeElement.dataset.cid ? [document.activeElement.parentElement.id, document.activeElement.dataset.cid] : null;
  const pu = puestos(d);
  // terminada: ya no hay móvil que configurar ni de qué retirarse; borrar lo suyo, sí. Y si se retiró sin querer el último que
  // corría, la carrera sale «terminada» pero tiene que poder volver
  const fin = d.estado === 'terminada';
  $('movil').hidden = fin; $('retirarme').hidden = borrado || (fin && !puedoVolver); $('tit-movil').textContent = fin ? 'Tus datos' : TIT_MOVIL;
  if (d.estado === 'terminada') $('sec-unirse').hidden = true;      // una carrera terminada ya no admite a nadie
  // terminada: ya no hay directo que compartir ni salidas/llegadas que avisar
  const suyo = aCompartir();
  $('compartir').textContent = suyo ? (d.estado === 'terminada' ? 'Compartir la de ' : 'Compartir el de ') + suyo.nombre : d.estado === 'terminada' ? 'Compartir' : 'Compartir el directo';
  const av = document.getElementById('btn-avisos'); if (av) av.hidden = d.estado === 'terminada';
  if ($('invitar')) $('invitar').hidden = $('invitar-nota').hidden = fin;      // ya no admite a nadie
  $('repetir').hidden = !fin || !paraRepetir().length;
  const e = $('estado'); e.textContent = d.estado === 'en_directo' && ahora() < d.salida_ts * 1000 ? 'A punto de salir' : d.estado === 'proxima' && ahora() - d.salida_ts * 1000 > 300000 ? 'Sin señal todavía' : (ESTADO[d.estado] || '') + (d.estado === 'proxima' && d.salida_ts * 1000 > ahora() ? ' · ' + window.faltan(d.salida_ts * 1000 - ahora()).toLowerCase() : ''); e.hidden = false; e.classList.toggle('vivo', d.estado === 'en_directo');
  $('linea').textContent = [fecha(d.fecha) + ' · salida ' + d.hora_salida, d.distancia_km ? km(d.distancia_km) + '\u00a0km' : '',
    d.desnivel_m ? '+' + miles(d.desnivel_m) + '\u00a0m' : ''].filter(Boolean).join(' · ');
  $('sec-clas').hidden = d.estado === 'proxima';      // antes de salir no hay clasificación: quién corre ya sale arriba
  const lista = $('gente'); lista.textContent = '';
  d.corredores.forEach((g, i) => {
    const f = document.createElement('div'); f.className = 'fila simple'; f.dataset.cid = g.cid;
    const n = document.createElement('div'); n.className = 'nombre'; const q = document.createElement('span'); q.textContent = (pu[g.cid] ? pu[g.cid] + 'º · ' : '') + g.nombre; n.append(q);
    f.style.setProperty('--c', color(g));
    const s = document.createElement('small'); s.textContent = [etiqueta(g), g.situacion === 'retirado' ? '' : ritmo(g), distanciaAlPrimero(g, d, pu), prevista(g), alerta(g)].filter(Boolean).join(' · '); if (alerta(g)) s.classList.add('alerta'); n.append(s);
    const c1 = document.createElement('div'); c1.className = 'cifra'; const b1 = document.createElement('b'); b1.textContent = (g.km || 0).toFixed(1).replace('.', ','); const u1 = document.createElement('span'); u1.textContent = 'KM'; c1.append(b1, u1);
    const c2 = document.createElement('div'); c2.className = 'cifra'; const b2 = document.createElement('b'); b2.textContent = g.tiempo_s != null ? tiempo(g.tiempo_s) : '–'; const u2 = document.createElement('span'); u2.textContent = g.situacion !== 'corriendo' || acabada() ? 'TIEMPO' : 'EN CARRERA'; c2.append(b2, u2);
    f.append(n, c1, c2); lista.append(f);
    f.tabIndex = 0; f.setAttribute('role', 'button'); f.setAttribute('aria-pressed', String(elegido === g.cid));
    f.classList.toggle('sel', elegido === g.cid);
    const elige = () => elegir(g.cid);
    f.addEventListener('click', elige);
    f.addEventListener('keydown', e => { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); elige(); } });
  });
  // la tira de caras de arriba: la foto de cada uno (o su inicial), su nombre y su tiempo; al tocar, el mapa va a él
  const tira = $('tira'), corrida = tira.scrollLeft; tira.textContent = '';      // rehacerla la devolvía al principio cada 10 s
  $('tarjeta-corr').hidden = !d.corredores.length;
  $('tira-tit').textContent = d.corredores.length > 1 ? 'Corredores' : 'Corredor';       // ficha de corredor (uno) o de corredores (varios)
  tira.classList.toggle('solo', d.corredores.length === 1);
  d.corredores.forEach(g => {
    const b = document.createElement('button'); b.type = 'button';
    b.dataset.cid = g.cid; b.className = 'cara' + (elegido === g.cid ? ' sel' : '') + (g.situacion === 'retirado' ? ' retirado' : '');
    b.setAttribute('aria-pressed', String(elegido === g.cid)); b.setAttribute('aria-label', g.nombre);
    const av = document.createElement('span'); av.className = 'av';
    if (g.foto) { const im = document.createElement('img'); im.alt = ''; im.src = '/d/' + ID + '/foto/' + g.cid + '.png?v=' + g.foto; av.append(im); } else av.textContent = iniciales(g.nombre);
    const n = document.createElement('b'); n.textContent = g.nombre;
    const s = document.createElement('small');
    if (alerta(g)) s.classList.add('alerta');
    s.textContent = alerta(g) && d.corredores.length > 1 ? alerta(g) : d.corredores.length === 1 ? [etiqueta(g), g.km ? km(g.km) + ' km' : '', g.tiempo_s != null ? tiempo(g.tiempo_s) : '', ritmo(g), prevista(g), alerta(g) || visto(g)].filter(Boolean).join(' · ')
      : g.situacion === 'retirado' ? 'Retirado' : g.situacion === 'corriendo' && !acabada() ? km(g.km || 0) + ' km'      // corriendo, el tiempo es el mismo para todos
      : (g.tiempo_s != null ? tiempo(g.tiempo_s) : etiqueta(g));
    b.style.setProperty('--c', color(g));
    b.append(av, n, s);
    if (pu[g.cid]) { const pb = document.createElement('span'); pb.className = 'pos'; pb.textContent = pu[g.cid] + 'º'; b.append(pb); }
    b.addEventListener('click', () => elegir(g.cid)); tira.append(b);
  });
  tira.scrollLeft = corrida;
  if (conFoco) { const f = [...$(conFoco[0]).children].find(x => x.dataset.cid === conFoco[1]); if (f) f.focus({ preventScroll: true }); }
  $('aviso-posicion').hidden = d.corredores.some(g => g.lat != null);
  if (mapa && estiloListo) { ponerRuta(d); pintarMarcas(); }
  if (elegido) verParciales();
}

// ---------- Repetición (carrera terminada) ----------
// Todos a la vez por el recorrido, con lo que tardó cada uno en cada kilómetro: lo mismo que ya se ve en «ritmo por km», ningún dato más.
// Quien se retiró no sale: al retirarse se le dijo que dejaba de verse en el mapa.
let rep = null, mandos = null;
const paraRepetir = () => datos && datos.ruta && datos.ruta.length > 1 ? datos.corredores.filter(g => g.situacion !== 'retirado' && g.salida && g.tiempo_s > 60 && g.km >= 1) : [];
function rutaEntera(ms) {
  const lons = datos.ruta.map(p => p[0]), lats = datos.ruta.map(p => p[1]);
  mapa.fitBounds([[Math.min(...lons), Math.min(...lats)], [Math.max(...lons), Math.max(...lats)]], { padding: { top: 60, left: 40, right: 64, bottom: 110 }, duration: QUIETO ? 0 : ms });
}
// [segundo, km] de cada kilómetro, desde su salida hasta su último dato
function tablaDe(g, parciales) {
  const fin = g.salida + g.tiempo_s, kmFin = g.situacion === 'en_meta' ? datos.distancia_km : g.km, t = [[g.salida, 0]];
  let s = g.salida; (parciales || []).forEach((p, i) => { s += p; if (s < fin && i + 1 < kmFin) t.push([s, i + 1]); });
  t.push([fin, kmFin]); return t;
}
function kmA(t, s) {
  if (s <= t[0][0]) return 0;
  for (let i = 1; i < t.length; i++) if (s <= t[i][0]) return t[i - 1][1] + (t[i][1] - t[i - 1][1]) * (s - t[i - 1][0]) / (t[i][0] - t[i - 1][0] || 1);
  return t[t.length - 1][1];
}
async function repetir() {
  const b = $('repetir');
  if (rep) return acabarRepeticion();
  if (!mapa || !estiloListo) { b.textContent = 'El mapa aún no ha cargado'; setTimeout(() => { b.textContent = '▶ Repetición'; }, 2500); return; }
  const gs = paraRepetir(); b.disabled = true;
  try {
    const ps = await Promise.all(gs.map(g => fetch('/api/directo/parciales?id=' + encodeURIComponent(ID) + '&cid=' + encodeURIComponent(g.cid)).then(r => { if (!r.ok) throw new Error(r.status); return r.json(); })));
    const quien = gs.map((g, i) => ({ g, t: tablaDe(g, ps[i].parciales) })), llegan = quien.filter(q => q.g.situacion === 'en_meta');
    const t0 = Math.min(...gs.map(g => g.salida)), t1 = Math.max(...(llegan.length ? llegan : quien).map(q => q.t[q.t.length - 1][0]));
    const dura = Math.min(90, Math.max(45, 45 + datos.distancia_km * 0.7)), caja = $('mapa'), lado = Math.min(caja.clientWidth, caja.clientHeight - 110) || 300;
    const zoom = Math.max(10.5, Math.min(15, Math.log2(78271.5 * Math.cos(rad(datos.ruta[0][1])) * lado / (datos.distancia_km / dura * 9000))));      // en pantalla, unos 9 s de película
    rep = { quien, t0, t1, dura, zoom, antes: 0, texto: 0, fin: 0, cam: null };
  } catch (e) { b.textContent = 'No se pudo cargar'; setTimeout(() => { b.textContent = '▶ Repetición'; }, 2500); return; }
  finally { b.disabled = false; }
  mandos = mandos || window.mandosRepeticion($('mapa')); mandos.alTirar = () => { if (rep) rep.texto = 0; };
  Object.values(marcas).forEach(m => { if (m._anim) { cancelAnimationFrame(m._anim); m._anim = 0; } if (m.getPopup().isOpen()) m.togglePopup(); });
  rep.quien.forEach(({ g }) => { if (!marcas[g.cid]) marcar(Object.assign({}, g, { lat: datos.ruta[0][1], lon: datos.ruta[0][0] }), {}); marcas[g.cid].getElement().classList.remove('meta'); });
  b.textContent = '■ Parar'; $('mapa').classList.add('repitiendo'); mandos.abre();
  // uno solo, o el elegido: la cámara va con él. Varios: el recorrido entero, que es donde se ve la carrera
  siguiendo = QUIETO ? null : rep.quien.length === 1 ? rep.quien[0].g.cid : rep.quien.some(q => q.g.cid === elegido) ? elegido : null;
  if (!siguiendo) rutaEntera(900);
  $('mapa').scrollIntoView({ block: 'center', behavior: QUIETO ? 'auto' : 'smooth' });
  requestAnimationFrame(pasoRepeticion);
}
function pasoRepeticion(ya) {
  if (!rep) return;
  const dt = rep.antes ? Math.min(0.1, (ya - rep.antes) / 1000) : 0; rep.antes = ya;
  const s = rep.t0 + (rep.t1 - rep.t0) * mandos.avanza(dt, rep.dura);
  rep.quien.forEach((q, i) => { q.km = kmA(q.t, s); const m = marcas[q.g.cid]; if (m) { m.setLngLat(posEnKm(q.km)); m._km = q.km - i * 1e-6; } });      // juntos en la salida o en la meta, el primero delante
  const m = siguiendo && marcas[siguiendo];
  if (m) {
    const c = mapa.getCenter(), p = m.getLngLat(), v = rep.cam || (rep.cam = { lng: c.lng, lat: c.lat, zoom: mapa.getZoom() }), k = 1 - Math.exp(-dt / 0.25);
    v.lng += (p.lng - v.lng) * k; v.lat += (p.lat - v.lat) * k; v.zoom += (rep.zoom - v.zoom) * (1 - Math.exp(-dt / 0.55)); mapa.jumpTo({ center: [v.lng, v.lat], zoom: v.zoom });
  } else rep.cam = null;
  desolapar();
  if (ya - rep.texto > 150) { rep.texto = ya; textosRepeticion(s); }
  if (mandos.acabada()) { rep.fin = rep.fin || ya; if (ya - rep.fin > 1500) return acabarRepeticion(); } else rep.fin = 0;
  requestAnimationFrame(pasoRepeticion);
}
function textosRepeticion(s) {
  const fin = q => q.g.situacion === 'en_meta' && s >= q.t[q.t.length - 1][0], orden = rep.quien.slice().sort((a, b) => fin(b) - fin(a) || (fin(a) ? a.g.tiempo_s - b.g.tiempo_s : b.km - a.km)), solo = orden.length === 1;
  const linea = (q, i) => (solo ? '' : i + 1 + 'º ' + q.g.nombre + ' ') + (fin(q) ? tiempo(q.g.tiempo_s) : i && orden[0].km - q.km >= 0.1 ? 'a\u00a0' + km(orden[0].km - q.km) + '\u00a0km' : km(q.km) + '\u00a0km');
  // los tres primeros y, si no está entre ellos, el que se sigue
  const ver = orden.map((q, i) => [q, i]).filter(([q, i]) => i < 3 || q.g.cid === elegido);
  const reloj = hora(s * 1000); mandos.textos([[reloj]].concat(ver.map(([q, i]) => [linea(q, i), solo ? '' : color(q.g)])), [reloj].concat(ver.map(([q, i]) => linea(q, i))).join(', '));
}
function acabarRepeticion() {
  rep = null; siguiendo = null; mandos.cierra(); $('mapa').classList.remove('repitiendo'); $('repetir').textContent = '▶ Repetición';
  pintarMarcas(); rutaEntera(1200);
}
$('repetir').addEventListener('click', repetir);

// con varios corredores y uno elegido, el enlace que se manda es el suyo: quien lo abre ya lo va siguiendo
const aCompartir = () => datos && datos.corredores.length > 1 ? datos.corredores.find(g => g.cid === elegido) : null;

// al elegir a un corredor el mapa va a él y ya no lo suelta: si se acerca al borde, se vuelve a centrar. Mover el mapa a mano lo suelta
let siguiendo = null;
function seguir() {
  const g = siguiendo && datos.corredores.find(x => x.cid === siguiendo);
  if (!g || g.lat == null || g.lejos || mapa.isMoving()) return;
  const pos = sitio(g).pos, p = mapa.project(pos), c = mapa.getContainer(), x = p.x / c.clientWidth, y = p.y / c.clientHeight;
  if (x < 0.2 || x > 0.8 || y < 0.2 || y > 0.8) mapa.easeTo({ center: pos, duration: QUIETO ? 0 : 1500 });
}
function elegir(cid) { siguiendo = enlazado = null; elegido = elegido === cid ? null : cid; pintar(datos); if (elegido) verEnMapa(cid); else verParciales(); if (rep && !elegido) rutaEntera(900); }

// las barras del ritmo de cada km del corredor elegido (se piden al servidor solo al elegirlo y al refrescar)
async function verParciales() {
  const caja = $('parciales'), g = elegido && datos && datos.corredores.find(x => x.cid === elegido);
  if (!g) { caja.hidden = true; return; }
  try {
    const r = await fetch('/api/directo/parciales?id=' + encodeURIComponent(ID) + '&cid=' + encodeURIComponent(g.cid));
    if (!r.ok) return;                                       // un fallo del servidor no es «aún no lleva un kilómetro»
    const p = (await r.json()).parciales;
    if (elegido !== g.cid) return;
    caja.hidden = false;
    const barras = $('barras-km'); barras.textContent = '';
    if (!p || !p.length) { $('parc-tit').textContent = g.nombre + (acabada() || g.situacion === 'en_meta' || g.situacion === 'retirado' ? ': no hay ritmo por km guardado.' : ': su ritmo por km sale en cuanto lleve el primer kilómetro.'); barras.hidden = true; $('parc-pie').hidden = true; return; }
    const mm = s => Math.floor(s / 60) + ':' + String(s % 60).padStart(2, '0');
    const max = Math.max(...p), min = Math.min(...p);
    $('parc-tit').textContent = g.nombre + ' · ritmo por km (más rápido ' + mm(min) + ', más lento ' + mm(max) + ' min/km)';
    barras.hidden = false; $('parc-pie').hidden = false;
    barras.setAttribute('aria-label', 'Ritmo de cada kilómetro de ' + g.nombre + ': ' + p.map((s, i) => 'km ' + (i + 1) + ' ' + mm(s)).join(', '));
    p.forEach((s, i) => { const b = document.createElement('i'); b.style.height = (25 + 75 * (s - min) / Math.max(1, max - min)) + '%'; b.title = 'km ' + (i + 1) + ' · ' + mm(s) + ' min/km'; barras.append(b); });
  } catch (e) { /* sin red: se reintenta en el próximo refresco */ }
}

function verEnMapa(cid) {
  const m = marcas[cid];
  if (!mapa || !m) { $('aviso-posicion').hidden = false; return; }       // aún sin posición: no hay dónde ir
  siguiendo = cid;
  if (rep) { rep.cam = null; if (QUIETO) siguiendo = null; document.getElementById('mapa').scrollIntoView({ block: 'center', behavior: QUIETO ? 'auto' : 'smooth' }); return; }      // la repetición ya lleva la cámara
  mapa.flyTo({ center: m.getLngLat(), zoom: Math.max(mapa.getZoom(), 14.5) });
  Object.keys(marcas).forEach(k => { if (k !== cid && marcas[k].getPopup().isOpen()) marcas[k].togglePopup(); });   // solo el del elegido
  const p = m.getPopup(); if (p && !p.isOpen()) m.togglePopup();
  document.getElementById('mapa').scrollIntoView({ block: 'center', behavior: QUIETO ? 'auto' : 'smooth' });
}

const ABANICO = [[0, 0], [28, 0], [-28, 0], [0, -28], [0, 28], [28, -28], [-28, -28], [28, 28], [-28, 28]];
const DISPERSION = { 2: [[-19, 0], [19, 0]], 3: [[-20, 9], [20, 9], [0, -18]] };
// Fichas que se pisarían: se reparten a lo largo del camino, sin adelantarse nunca unas a otras. Separadas hacia los lados,
// el segundo parecía ir primero. Entran los km de cada uno y salen los km donde pintarlo; con muchos juntos, más apretadas.
function enFila(kms, hueco, total) {
  const filas = [], ancho = c => Math.min((c.ids.length - 1) * hueco * Math.min(1, 6 / c.ids.length), total);
  const sitia = c => { const m = c.ids.reduce((s, i) => s + kms[i], 0) / c.ids.length; c.ini = Math.max(0, Math.min(total - ancho(c), m - ancho(c) / 2)); return c; };
  kms.map((_, i) => i).sort((a, b) => kms[a] - kms[b]).forEach(i => {
    let c = sitia({ ids: [i] });
    while (filas.length && filas[filas.length - 1].ini + ancho(filas[filas.length - 1]) + hueco > c.ini) c = sitia({ ids: filas.pop().ids.concat(c.ids) });
    filas.push(c);
  });
  const sal = [];
  filas.forEach(c => c.ids.forEach((i, n) => { sal[i] = c.ids.length < 2 ? kms[i] : c.ini + ancho(c) * n / (c.ids.length - 1); }));
  return sal;
}
function desolapar() {
  if (!mapa || !datos) return;
  const gs = datos.corredores.filter(g => marcas[g.cid]), pant = {}, sep = {};
  gs.forEach(g => { pant[g.cid] = mapa.project(marcas[g.cid].getLngLat()); sep[g.cid] = [0, 0]; });
  // los que van por el camino, en fila
  const corren = gs.filter(g => marcas[g.cid]._km != null), kms = corren.map(g => marcas[g.cid]._km), total = datos.distancia_km;
  if (corren.length > 1 && total) {
    const k = Math.max(0.05, Math.min(total - 0.05, kms[0])), a = mapa.project(posEnKm(k - 0.05)), b = mapa.project(posEnKm(k + 0.05)), pxKm = Math.hypot(b.x - a.x, b.y - a.y) / 0.1;
    if (pxKm > 0) enFila(kms, 28 / pxKm, total).forEach((q, i) => {
      if (q === kms[i]) return;
      const cid = corren[i].cid, s = mapa.project(posEnKm(q)); sep[cid] = [s.x - pant[cid].x, s.y - pant[cid].y]; pant[cid] = s;
    });
  }
  // los demás (en la salida, en meta o fuera de la ruta) no tienen orden que guardar: en abanico
  const otros = gs.filter(g => marcas[g.cid]._km == null), hechos = new Set();
  otros.forEach(g => {
    if (hechos.has(g.cid)) return;
    const grupo = otros.filter(h => !hechos.has(h.cid) && Math.hypot(pant[h.cid].x - pant[g.cid].x, pant[h.cid].y - pant[g.cid].y) < 34);
    grupo.forEach(h => hechos.add(h.cid));
    if (grupo.length > 1) grupo.forEach((h, i) => { const fig = DISPERSION[grupo.length] || ABANICO; sep[h.cid] = fig[i % fig.length]; });
  });
  gs.forEach(g => marcas[g.cid].setOffset(sep[g.cid]));
}
// deslizar una marca hasta su sitio nuevo: entre dos datos (cada 10 s) la marca saltaba; ahora va suave
const QUIETO = matchMedia('(prefers-reduced-motion: reduce)').matches;
function deslizar(m, destino) {
  const o = m.getLngLat(), d = { lng: destino[0], lat: destino[1] };
  if (QUIETO || (Math.abs(o.lng - d.lng) < 1e-7 && Math.abs(o.lat - d.lat) < 1e-7)) { m.setLngLat(destino); return; }
  if (m._anim) cancelAnimationFrame(m._anim);
  const t0 = performance.now(), T = 1500;
  const paso = t => {
    const e = Math.min(1, (t - t0) / T), k = e < .5 ? 2 * e * e : 1 - Math.pow(-2 * e + 2, 2) / 2;
    m.setLngLat([o.lng + (d.lng - o.lng) * k, o.lat + (d.lat - o.lat) * k]);
    if (e < 1) m._anim = requestAnimationFrame(paso); else { m._anim = 0; desolapar(); }
  };
  m._anim = requestAnimationFrame(paso);
}
// la marca de cada corredor va POR EL TRAZADO: con su km (lo calcula el servidor sobre la ruta) se busca el punto de la
// ruta y se avanza por ella desde el km anterior. Antes iba a la posición GPS en bruto y, entre dato y dato, en línea
// recta: cortaba las curvas y parecía que no seguía el camino. Si se aparta de la ruta (>120 m), va a su posición real.
let cumRuta = null;
function rad(x) { return x * Math.PI / 180; }
function distKm(a, b) { const dl = rad(b[1] - a[1]), dn = rad(b[0] - a[0]), q = Math.sin(dl / 2) ** 2 + Math.cos(rad(a[1])) * Math.cos(rad(b[1])) * Math.sin(dn / 2) ** 2; return 12742 * Math.asin(Math.sqrt(q)); }
function posEnKm(k) {
  const r = datos && datos.ruta; if (!r || r.length < 2) return null;
  if (!cumRuta || cumRuta.length !== r.length) { cumRuta = [0]; for (let i = 1; i < r.length; i++) cumRuta.push(cumRuta[i - 1] + distKm(r[i - 1], r[i])); }
  const tot = cumRuta[cumRuta.length - 1], obj = Math.max(0, Math.min(tot, k / (datos.distancia_km || tot) * tot));
  let lo = 0, hi = cumRuta.length - 1;
  while (hi - lo > 1) { const m = (lo + hi) >> 1; if (cumRuta[m] < obj) lo = m; else hi = m; }
  const e = cumRuta[hi] > cumRuta[lo] ? (obj - cumRuta[lo]) / (cumRuta[hi] - cumRuta[lo]) : 0;
  return [r[lo][0] + (r[hi][0] - r[lo][0]) * e, r[lo][1] + (r[hi][1] - r[lo][1]) * e];
}
// dónde va la marca: en el trazado si corre y está cerca de él; si no, su posición real
function sitio(g) {
  const real = [g.lon, g.lat];
  if (g.situacion !== 'corriendo' || !(g.km > 0)) return { pos: real, km: null };
  const p = posEnKm(g.km);
  return p && distKm(p, real) < 0.12 ? { pos: p, km: g.km } : { pos: real, km: null };
}
function deslizarRuta(m, k0, k1) {
  if (QUIETO || !(k1 > k0) || k1 - k0 > 3) { m.setLngLat(posEnKm(k1)); m._km = k1; return; }
  if (m._anim) cancelAnimationFrame(m._anim);
  const t0 = performance.now(), T = 1500;
  const paso = t => {
    const e = Math.min(1, (t - t0) / T), k = k0 + (k1 - k0) * (e < .5 ? 2 * e * e : 1 - Math.pow(-2 * e + 2, 2) / 2);
    m.setLngLat(posEnKm(k)); m._km = k;
    if (e < 1) m._anim = requestAnimationFrame(paso); else { m._anim = 0; desolapar(); }
  };
  m._anim = requestAnimationFrame(paso);
}
function pintarMarcas() {
  if (rep) return;      // en la repetición las mueve ella; al acabar se vuelven a poner donde estaban
  const pu = puestos(datos);
  // quien borró sus datos ya no viene en la lista: fuera también del mapa de quien lo tenía abierto
  for (const cid of Object.keys(marcas)) if (!datos.corredores.some(g => g.cid === cid)) { marcas[cid].remove(); delete marcas[cid]; }
  for (const g of datos.corredores) {
    if (g.lat == null) { if (marcas[g.cid]) { marcas[g.cid].remove(); delete marcas[g.cid]; } continue; }
    marcar(g, pu);
  }
  desolapar();
  if (enlazado && acabada()) enlazado = null;                      // acabada, interesa el recorrido entero
  if (enlazado && marcas[enlazado]) {                              // recién abierto desde su enlace: el mapa empieza en él
    siguiendo = enlazado; enlazado = null;
    mapa.jumpTo({ center: marcas[siguiendo].getLngLat(), zoom: Math.max(mapa.getZoom(), 14.5) }); marcas[siguiendo].togglePopup();
  }
  seguir();
}
// la ficha de un corredor en el mapa: se crea o va hasta su sitio nuevo
function marcar(g, pu) {
  if (!marcas[g.cid]) {
    const el = document.createElement('div'); el.className = 'corredor-dir' + (g.situacion === 'en_meta' ? ' meta' : ''); el.textContent = iniciales(g.nombre); el.title = g.nombre; el.style.setProperty('--c', color(g));
    const s0 = sitio(g);
    marcas[g.cid] = new maplibregl.Marker({ element: el }).setLngLat(s0.pos).setPopup(new maplibregl.Popup({ offset: 16, closeButton: false }).setText(g.nombre)).addTo(mapa);
    el.setAttribute('role', 'button'); el.setAttribute('aria-label', g.nombre);
    marcas[g.cid]._km = s0.km;
  } else {
    const s1 = sitio(g), m = marcas[g.cid];
    if (s1.km != null && m._km != null) deslizarRuta(m, m._km, s1.km);    // por el camino
    else { deslizar(m, s1.pos); m._km = s1.km; }                           // fuera de la ruta o sin km: a su sitio real
  }
  marcas[g.cid].getPopup().setText((pu[g.cid] ? pu[g.cid] + 'º · ' : '') + g.nombre);
  marcas[g.cid].getElement().style.zIndex = elegido === g.cid ? '20' : String(pu[g.cid] ? 10 - Math.min(pu[g.cid], 9) : 1);
  marcas[g.cid].getElement().classList.toggle('elegido', elegido === g.cid);
  const e2 = marcas[g.cid].getElement(); e2.classList.toggle('meta', g.situacion === 'en_meta');
  if (!g.foto && e2.classList.contains('con-foto')) { e2.classList.remove('con-foto'); e2.style.backgroundImage = ''; e2.textContent = iniciales(g.nombre); }      // la quitó: fuera también de quien ya miraba
  if (g.foto) { e2.classList.add('con-foto'); e2.style.backgroundImage = 'url(/d/' + ID + '/foto/' + g.cid + '.png?v=' + g.foto + ')'; e2.textContent = ''; }
}

// la línea del recorrido; si con mala cobertura no llegó a ponerse al cargar, se pone en la siguiente actualización
function ponerRuta(d) {
  if (!mapa || !estiloListo || mapa.getSource('ruta')) return;
  mapa.addSource('ruta', { type: 'geojson', data: { type: 'Feature', geometry: { type: 'LineString', coordinates: d.ruta } } });
  mapa.addLayer({ id: 'borde', type: 'line', source: 'ruta', paint: { 'line-color': '#0c0f0e', 'line-width': 8 }, layout: { 'line-cap': 'round', 'line-join': 'round' } });
  mapa.addLayer({ id: 'linea', type: 'line', source: 'ruta', paint: { 'line-color': '#d9f24a', 'line-width': 4 }, layout: { 'line-cap': 'round', 'line-join': 'round' } });
}

function arrancarMapa(d) {
  const lons = d.ruta.map(p => p[0]), lats = d.ruta.map(p => p[1]);
  mapa = new maplibregl.Map({ container: 'mapa', transformRequest: window.alturasLimpias, attributionControl: { compact: true }, cooperativeGestures: true, maxPitch: 62,
    locale: { 'CooperativeGesturesHandler.WindowsHelpText': 'Usa Ctrl + rueda para hacer zoom', 'CooperativeGesturesHandler.MacHelpText': 'Usa ⌘ + rueda para hacer zoom',
      'CooperativeGesturesHandler.MobileHelpText': 'Mueve el mapa con dos dedos', 'NavigationControl.ZoomIn': 'Acercar', 'NavigationControl.ZoomOut': 'Alejar', 'Map.Title': 'Mapa' },
    style: { version: 8, sources: { sat: { type: 'raster', tileSize: 256, maxzoom: 18, attribution: 'Esri, Maxar, Earthstar Geographics',
      tiles: ['https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}'] } },
      layers: [{ id: 'sat', type: 'raster', source: 'sat' }] },
    bounds: [[Math.min(...lons), Math.min(...lats)], [Math.max(...lons), Math.max(...lats)]], fitBoundsOptions: { padding: window.HUECO_BOTONES } });
  mapa.addControl(new maplibregl.NavigationControl({ showCompass: false }), 'top-right');
  // 3D: el mismo satélite sobre el relieve real (AWS Terrain Tiles); 2D lo deja plano otra vez
  const ctrl = document.createElement('div'); ctrl.className = 'mapa-ctrl';
  ctrl.innerHTML = '<div class="mapa-vista" role="group" aria-label="Vista del mapa"><button type="button" aria-pressed="true">2D</button><button type="button" aria-pressed="false">3D</button></div>';
  const b3 = ctrl.firstChild;
  let en3d = false, turnoRelieve = 0;
  const mover = (a, ms) => { const mio = ++turnoRelieve, t = mapa.getTerrain(); window.moverRelieve(mapa, 'terreno', t ? t.exaggeration : 0, a, ms, desolapar, () => mio === turnoRelieve && !!mapa); };
  b3.addEventListener('click', e => {
    const b = e.target.closest('button'), pide = b && b === b3.lastChild;
    if (!b || pide === en3d) return;
    en3d = pide;
    if (en3d) {
      if (!mapa.getSource('terreno')) mapa.addSource('terreno', { type: 'raster-dem', tiles: ['https://s3.amazonaws.com/elevation-tiles-prod/terrarium/{z}/{x}/{y}.png'], tileSize: 256, encoding: 'terrarium', maxzoom: 14 });
      mover(1.4, 1100); mapa.easeTo({ pitch: 55, bearing: -20, duration: QUIETO ? 0 : 1100 });
    } else { mover(0, 800); mapa.easeTo({ pitch: 0, bearing: 0, duration: QUIETO ? 0 : 800 }); }
    b3.classList.toggle('en3d', en3d); [...b3.children].forEach((x, i) => x.setAttribute('aria-pressed', String(!!i === en3d)));
  });
  $('mapa').append(ctrl); $('mapa').classList.add('con-vista');
  // ⚠️ 'style.load' y no 'load' ni isStyleLoaded(): esos esperan a las fotos del satélite, y con mala cobertura el mapa
  // se quedaba sin el recorrido (en una carrera terminada, para siempre: ya no se refresca)
  mapa.on('style.load', () => { estiloListo = true; ponerRuta(datos); pintarMarcas(); });
  mapa.on('dragstart', () => { siguiendo = enlazado = null; });
  mapa.getCanvas().addEventListener('keydown', e => { if (/^Arrow/.test(e.key)) siguiendo = enlazado = null; });      // con las flechas, igual que arrastrando
  mapa.on('zoomend', desolapar); mapa.on('rotateend', desolapar); mapa.on('pitchend', desolapar);
  // Safari: si el mapa termina de pintarse fuera de la pantalla, al bajar hasta él sale en negro (lo del 1/11)
  if ('IntersectionObserver' in window) new IntersectionObserver(es => { if (es.some(x => x.isIntersecting)) mapa.triggerRepaint(); }).observe($('mapa'));
}

// sin cobertura: lo que se ve es lo último guardado en este móvil, y se dice con la hora
function avisoRed(fecha) {
  let a = $('aviso-red');
  if (!fecha) { if (a) a.hidden = true; return; }
  if (!a) { a = document.createElement('div'); a.id = 'aviso-red'; a.setAttribute('role', 'status');
    a.style.cssText = 'background:#d9f24a;color:#0c0f0e;font:600 14px system-ui;padding:10px 14px;border-radius:12px;margin:8px 0';
    $('linea').before(a); }
  a.hidden = false;
  a.textContent = !datos ? 'Sin cobertura. Se carga solo al volver la red.'
    : 'Sin cobertura · esto es lo último guardado' + (fecha === '1' ? '' : ' (' + hora(typeof fecha === 'number' ? fecha : Date.parse(fecha)) + ')') + '. Se actualiza solo al volver la red.';
}
if ('serviceWorker' in navigator) navigator.serviceWorker.register('/sw.js').catch(() => {});

let turno = 0, estiloListo = false, pidiendoMapa = false, ultimoBueno = 0, tapa = null;
function mapaListo(d) {
  if (mapa || !(d.ruta.length > 1)) return;
  // un móvil sin gráficos 3D no puede con el mapa: sin él se sigue igual (antes salía «Sin cobertura» en cada refresco)
  const arranca = () => { if (mapa) return; try { arrancarMapa(datos); tapa.mapa(mapa); } catch (e) { mapa = null; pidiendoMapa = true; tapa.sinMapa(); } };
  if (!tapa) tapa = window.tapaMapa($('mapa'), d.ruta);
  tapa.gente(d.corredores.filter(g => g.lat != null && !g.lejos).reverse().map(g => ({ pos: sitio(g).pos, color: color(g), ini: iniciales(g.nombre) })));      // el primero, encima
  if (pidiendoMapa) return;
  if (window.maplibregl) return arranca();
  pidiendoMapa = true;
  const s = document.createElement('script'); s.src = '/lib/maplibre-gl-4.7.1.js';
  s.onload = () => { pidiendoMapa = false; arranca(); };
  s.onerror = () => { pidiendoMapa = false; s.remove(); };      // se vuelve a pedir en el próximo refresco
  document.head.append(s);
}
let pidiendo = null;
async function cargar() {
  clearTimeout(turno);
  if (document.hidden && datos) { turno = setTimeout(cargar, 30000); return; }      // nadie la mira: al volver a ella se pide al momento
  if (pidiendo) { pidiendo.abort(); pidiendo = null; }
  // con tope: al pasar de wifi a datos la petición se quedaba colgada y no había más actualizaciones
  const yo = pidiendo = new AbortController(), tope = setTimeout(() => yo.abort(), 12000);
  try {
    const r = await fetch('/api/directo?id=' + encodeURIComponent(ID), { cache: 'no-store', signal: yo.signal });
    if (r.status === 404) {
      $('linea').textContent = 'Esta carrera ya no existe.';
      const av = $('btn-avisos'); if (av) av.hidden = true;
      $('estado').hidden = $('tarjeta-corr').hidden = $('sec-clas').hidden = $('compartir').hidden = $('mapa').hidden = $('sec-unirse').hidden = $('sec-movil').hidden = $('sec-aviso').hidden = true;
      $('no-existe').hidden = false; const gpx = $('gpx-pie'); if (gpx) gpx.hidden = true;
      turno = setTimeout(cargar, 60000); return;
    }
    if (!r.ok) throw new Error('HTTP ' + r.status);          // un corte de un momento del servidor: se reintenta
    const d = await r.json(), sinRed = r.headers.get('X-Sin-Red'), delServidor = Date.parse(r.headers.get('Date') || '');
    if (!sinRed) { ultimoBueno = Date.now(); if (delServidor && Math.abs(delServidor - Date.now()) > 30000) desfase = delServidor - Date.now(); else desfase = 0; }
    if (yo !== pidiendo) return;                             // ya hay otra en marcha, más nueva
    if ($('compartir').hidden) { location.reload(); return; }      // había dicho que no existía y ha vuelto
    deCopia = !!sinRed;
    avisoRed(sinRed);
    pintar(d); mapaListo(d);
    clearTimeout(turno); turno = setTimeout(cargar, sinRed ? 15000 : d.estado === 'en_directo' ? 10000 : 30000);
  } catch (e) {
    if (yo !== pidiendo) return;
    avisoRed(ultimoBueno || '1'); clearTimeout(turno); turno = setTimeout(cargar, 15000);
  } finally {
    clearTimeout(tope); if (yo === pidiendo) { pidiendo = null; document.querySelectorAll('.esperando').forEach(e => e.classList.remove('esperando')); }
  }
}
// al volver la red o desbloquear el móvil, lo último ya, sin esperar al turno
addEventListener('online', () => cargar());
document.addEventListener('visibilitychange', () => { if (!document.hidden && Date.now() - ultimoBueno > 5000) cargar(); });

function enseñarMovil(ident) {
  $('sec-movil').hidden = false; window.pintarMovil($('movil'), ident);
  if (window.fotoCorredor) window.fotoCorredor($('foto-mia'), ident, () => cargar());
  let retirado = false;
  const pintaRet = () => { $('retirarme').textContent = retirado ? 'Volver a la carrera' : 'Retirarme de la carrera'; };
  // si ya se había retirado (al recargar la página salía «Retirarme» otra vez)
  fetch('/api/invitado/situacion', { method: 'POST', credentials: 'same-origin', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ ident }) })
    .then(r => { if (r.status === 403) { olvidar(); $('sec-movil').hidden = true; if (token) alta(); return null; } return r.ok ? r.json() : null; })      // la carrera se rehízo o se borraron sus datos
    .then(d => { if (d && d.puede_volver) { retirado = puedoVolver = true; pintaRet(); $('retirarme').hidden = false; $('r-msg').textContent = 'Te retiraste de esta carrera. Si fue sin querer, pulsa «Volver a la carrera».'; } }).catch(() => {});
  $('retirarme').onclick = async () => {
    if (!retirado && !confirm('¿Retirarte de esta carrera? Dejarás de salir en el mapa y tu móvil ya no contará. Podrás volver mientras la carrera no termine.')) return;
    $('retirarme').disabled = true;
    try {
      const r = await fetch(retirado ? '/api/invitado/volver' : '/api/invitado/retirarme', { method: 'POST', credentials: 'same-origin', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ ident }) });
      const d = await window.leer(r);
      if (!r.ok) throw new Error(d.error || 'No se pudo. Prueba otra vez.');
      retirado = puedoVolver = !retirado;
      pintaRet();
      $('r-msg').textContent = retirado ? 'Te has retirado. Si fue sin querer, pulsa «Volver a la carrera».' : 'Vuelves a estar en la carrera.';
      cargar();
    } catch (e) { $('r-msg').textContent = falloDe(e); }
    $('retirarme').disabled = false;
  };
  $('borrarme').onclick = async () => {
    if (!confirm('¿Borrar tus datos de esta carrera? Se borran tu nombre, tu tiempo, tus posiciones y tu foto. No se puede deshacer.')) return;
    $('borrarme').disabled = true;
    try {
      const r = await fetch('/api/invitado/borrarme', { method: 'POST', credentials: 'same-origin', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ ident }) });
      await window.leer(r); if (!r.ok) throw new Error('No se pudo. Prueba otra vez.');
      borrado = true; olvidar(); $('movil').textContent = $('foto-mia').textContent = ''; $('retirarme').hidden = $('borrarme').hidden = true;
      $('r-msg').textContent = 'Tus datos de esta carrera se han borrado.'; cargar();
    } catch (e) { $('r-msg').textContent = falloDe(e); }
    $('borrarme').disabled = false;
  };
}
const falloDe = e => e instanceof TypeError ? 'Sin conexión. Prueba otra vez.' : e.message;      // «Failed to fetch» no le dice nada a nadie
function olvidar() { try { [clave, clave + '.cuenta', clave + '.anonimo'].forEach(k => localStorage.removeItem(k)); } catch (e) { /* da igual */ } }

// quien creó la carrera (con la sesión iniciada) también invita desde aquí
fetch('/api/invitado/yo', { credentials: 'same-origin' }).then(r => r.ok ? r.json() : {}).then(y => {
  if (!y || !y.sesion) return null;
  return fetch('/api/invitado/directos', { credentials: 'same-origin' }).then(r => r.ok ? r.json() : null);
}).then(d => {
  const c = d && (d.directos || []).find(x => x.id === ID && x.invitacion); if (!c) return;
  const b = document.createElement('button'); b.type = 'button'; b.className = 'boton'; b.id = 'invitar'; b.textContent = 'Invitar a correr';
  b.addEventListener('click', async () => {
    window.compartirEnlace(document.title + ' · apúntate', location.origin + '/d/' + ID + '#unirse=' + c.invitacion, b, 'Invitación copiada');
  });
  $('compartir').after(b);
  const p = document.createElement('p'); p.className = 'autor'; p.id = 'invitar-nota'; b.hidden = p.hidden = acabada(); p.textContent = '«Compartir»: para que te sigan. «Invitar»: para que corra contigo y salga en el mapa.';
  $('compartir').parentNode.after(p);
}).catch(() => {});

// la campana: avisos en el móvil de quien sigue la carrera (salidas, llegadas a meta y retiradas)
(async () => {
  let k = null; try { k = await fetch('/api/push/clave').then(r => r.ok ? r.json() : null); } catch (e) { /* sin red */ }
  if (!k || !k.clave) return;                                    // avisos sin montar en el servidor: sin botón
  const puede = 'serviceWorker' in navigator && 'PushManager' in window && 'Notification' in window;
  const ios = /iP(hone|ad|od)/.test(navigator.userAgent) || (navigator.platform === 'MacIntel' && navigator.maxTouchPoints > 1);
  const instalada = navigator.standalone === true || matchMedia('(display-mode: standalone)').matches;
  const b = document.createElement('button'); b.type = 'button'; b.className = 'boton claro'; b.id = 'btn-avisos'; b.hidden = acabada();
  const nota = document.createElement('p'); nota.className = 'autor'; nota.hidden = true;
  const marca = 'sigo.' + ID; let activo = false; try { activo = localStorage.getItem(marca) === '1'; } catch (e) { /* da igual */ }
  const pinta = () => { b.textContent = activo ? 'Avisos activados · quitar' : 'Avisarme de salidas y llegadas'; };
  const di = t => { nota.hidden = false; nota.textContent = t; };
  const b64 = s => Uint8Array.from(atob((s + '='.repeat((4 - s.length % 4) % 4)).replace(/-/g, '+').replace(/_/g, '/')), c => c.charCodeAt(0));
  const post = (u, d) => fetch(u, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(d) });
  pinta(); if (activo && window.avisosVivos) window.avisosVivos().then(si => { if (!si) { activo = false; pinta(); } });
  $('compartir').after(b); $('compartir').parentNode.after(nota);
  b.addEventListener('click', async () => {
    if (!puede || (ios && !instalada)) return di(ios ? 'En el iPhone los avisos llegan con la web instalada: Compartir → «Añadir a pantalla de inicio», ábrela desde su icono y vuelve a pulsar aquí.' : 'Este navegador no puede recibir avisos.');
    const permiso = !activo && Notification.permission === 'default' ? Notification.requestPermission() : null;   // en el mismo toque (Safari)
    b.disabled = true;
    try {
      const reg = await navigator.serviceWorker.register('/sw-avisos.js', { scope: '/avisos/' });
      if (!reg.active) { const w = reg.installing || reg.waiting; if (w) await new Promise(ok => { const m = () => { if (w.state === 'activated' || w.state === 'redundant') ok(); }; w.addEventListener('statechange', m); m(); }); }
      const actual = await reg.pushManager.getSubscription();
      if (activo) {
        if (actual) { const r = await post('/api/push/directo/baja', { id: ID, endpoint: actual.endpoint }); if (!r.ok) throw new Error('baja ' + r.status); }
        activo = false; try { localStorage.removeItem(marca); } catch (e) { /* da igual */ }
        pinta(); return di('Ya no te avisaremos de esta carrera.');
      }
      if ((permiso ? await permiso : Notification.permission) !== 'granted') return di('Sin permiso no te podemos avisar: actívalo en los ajustes del navegador y vuelve a pulsar.');
      const sub = actual || await reg.pushManager.subscribe({ userVisibleOnly: true, applicationServerKey: b64(k.clave) });
      const r = await post('/api/push/directo', { id: ID, sub: sub.toJSON() });
      if (!r.ok) throw new Error('alta ' + r.status);
      activo = true; try { localStorage.setItem(marca, '1'); } catch (e) { /* da igual */ }
      pinta(); di('Listo: te avisaremos en este móvil cuando cada corredor salga, llegue a meta o se retire.');
    } catch (e) { di(activo ? 'No se pudieron quitar los avisos: siguen activados. Prueba otra vez.' : 'No se pudieron activar los avisos. Prueba otra vez.'); }
    finally { b.disabled = false; }
  });
})();

// el GPX de la ruta, para llevarla al reloj
{ const pie = document.querySelector('.pie small'); if (pie) { const g = document.createElement('a'), s = document.createElement('span'); s.id = 'gpx-pie'; g.href = '/d/' + ID + '/ruta.gpx'; g.setAttribute('download', ''); g.textContent = 'Bajar el GPX de la ruta'; s.append(' · ', g); pie.append(s); } }   // abajo: a quien sigue no le hace falta arriba

$('compartir').addEventListener('click', async () => {
  const g = aCompartir();
  window.compartirEnlace(g ? g.nombre + ' · ' + document.title : document.title, location.origin + '/d/' + ID + (g ? '#c=' + g.cid : ''), $('compartir'));
});

if (guardado()) {
  // apuntado con cuenta: los ajustes solo salen con la sesión iniciada; apuntado con el enlace (sin cuenta): salen siempre en su móvil
  let anonimo = false; try { anonimo = !!localStorage.getItem(clave + '.anonimo'); } catch (e) { /* da igual */ }
  if (anonimo) enseñarMovil(guardado());
  else fetch('/api/invitado/yo', { credentials: 'same-origin' }).then(r => r.ok ? r.json() : null).then(y => {
    if (!y) return;                                     // el servidor no contestó bien: no se borra nada
    let de = ''; try { de = localStorage.getItem(clave + '.cuenta') || ''; } catch (e) { /* da igual */ }
    if (y.sesion && (!de || de === '1' || de === (y.dueno ? 'dueno' : y.usuario))) enseñarMovil(guardado());      // (sin nombre: apuntado antes de la 2.7)
    else { olvidar(); if (token) alta(); }                 // sin sesión, o entró otra cuenta en este navegador
  }).catch(() => {});
}
else if (token) alta();

function alta() {
  $('sec-unirse').hidden = false;
  $('u-boton').addEventListener('click', async () => {
    const nombre = $('u-nombre').value.trim();
    if (!nombre) { $('u-msg').textContent = 'Pon tu nombre: es el que verán en el mapa.'; $('u-nombre').focus(); return; }
    const b = $('u-boton'); b.disabled = true; $('u-msg').textContent = 'Apuntándote…';
    try {
      const r = await fetch('/api/invitado/unirse', { method: 'POST', credentials: 'same-origin', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ id: ID, token, nombre }) });
      const d = await window.leer(r);
      if (!r.ok) throw new Error(d.error || 'No se pudo apuntar. Prueba otra vez.');
      // las dos marcas a la vez: si la segunda dependía de otra petición y fallaba, en la siguiente visita se perdía su identificador
      try { localStorage.setItem(clave, d.ident); localStorage.setItem(clave + '.anonimo', '1'); } catch (e) { /* sin almacenamiento: se enseña igual */ }
      fetch('/api/invitado/yo', { credentials: 'same-origin' }).then(r => r.ok ? r.json() : {}).then(y => { if (y.sesion) { try { localStorage.setItem(clave + '.cuenta', y.dueno ? 'dueno' : y.usuario); localStorage.removeItem(clave + '.anonimo'); } catch (e) { /* da igual */ } } }).catch(() => {});
      history.replaceState(null, '', location.pathname);
      $('sec-unirse').hidden = true; enseñarMovil(d.ident);
    } catch (err) { $('u-msg').textContent = falloDe(err); b.disabled = false; }
  });
}
cargar();
