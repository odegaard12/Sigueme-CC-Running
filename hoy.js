// Mi panel: tres apartados (Hoy · Carrera · Rutas e invitados). En «Hoy» solo sale lo que falta, cada cosa con su botón;
// durante la carrera, el directo; sin cobertura, lo último guardado. Lo raro (foto, FIT, simulador, avisos a mano) sigue
// en el panel completo («Más opciones»). Todo texto que viene de fuera pasa por esc() o textContent.
'use strict';
const $ = id => document.getElementById(id), K = 'hoy.ultimo';
const esc = s => String(s == null ? '' : s).replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
const km = v => String(Math.round(v * 10) / 10).replace('.', ',');
const hms = s => { s = Math.max(0, Math.round(s)); return Math.floor(s / 3600) + ':' + String(Math.floor(s % 3600 / 60)).padStart(2, '0') + ':' + String(s % 60).padStart(2, '0'); };
const hhmm = t => new Date(t).toLocaleTimeString('es-ES', { hour: '2-digit', minute: '2-digit', timeZone: 'Europe/Madrid' });
const hoyIso = () => new Date().toLocaleDateString('sv-SE', { timeZone: 'Europe/Madrid' });      // el día de aquí, no el UTC (de 0 a 2 h era ayer)
const ritmo = (t, k) => { if (!(t > 0 && k >= 0.3)) return '—'; const sp = Math.round(t / k); return Math.floor(sp / 60) + ':' + String(sp % 60).padStart(2, '0'); };
const hace = s => s < 90 ? Math.round(s) + ' s' : s < 5400 ? Math.round(s / 60) + ' min' : Math.round(s / 3600) + ' h';
const fechaEs = iso => { const [a, m, d] = String(iso || '').slice(0, 10).split('-'); return a && m && d ? d + '/' + m + '/' + a : ''; };
// número escrito a mano: «1.200» m de desnivel son mil doscientos; vacío, sin dato
const numero = (v, metros) => {
  v = v.trim(); if (v === '') return null;
  const n = parseFloat((metros ? v.replace(/\.(?=\d{3}$)/, '') : v).replace(',', '.'));
  if (!Number.isFinite(n) || /\d\s*[:h]\s*\d/.test(v)) throw new Error('«' + v + '» no es un número');
  return metros ? Math.round(n) : n;
};
const chip = (t, c) => `<span class="chip ${c || ''}"><i></i>${t}</span>`;
let RUTA = null, ultimo = null, sinRed = false, CFG = null, AVIT = [];

function toast(txt, error) {
  const t = $('toast'); (document.querySelector('dialog[open]') || document.body).append(t);      // con un cuadro abierto quedaba tapado detrás
  t.textContent = txt; t.className = error ? 'err' : ''; t.hidden = false;
  clearTimeout(toast.t); toast.t = setTimeout(() => { t.hidden = true; }, 4500);
}
// sesión caducada: lo último del panel no se queda a la vista, y lo que estaba a medio escribir se guarda para cuando vuelva a entrar
const fuera = () => {
  try {
    localStorage.removeItem(K);
    if (sinGuardar()) sessionStorage.setItem('hoy.borrador', JSON.stringify({ b: BORRADOR, a: avitTocado ? AVIT : null }));
  } catch (e) { /* da igual */ }
  olvidar();
};
async function api(cuerpo) {
  const r = await fetch('/api/live', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(cuerpo),
    signal: AbortSignal.timeout ? AbortSignal.timeout(15000) : undefined }).catch(() => { throw new Error('Sin conexión. Prueba otra vez.'); });
  if (r.status === 403) { fuera(); location.replace('/mis-rutas.html?volver=hoy'); throw new Error('Tu sesión ha caducado'); }
  const d = await window.leer(r);
  if (!r.ok) throw new Error(d.error || 'No se pudo. Prueba otra vez.');
  return d;
}
// botón ocupado mientras contesta el servidor; el error, en el aviso de abajo
async function ocupado(b, fn) {
  if (b) b.disabled = true;
  try { return await fn(); } catch (e) { toast(e.message, true); } finally { if (b) b.disabled = false; }
}

// ---------- apartados ----------
const SECS = ['hoy', 'carrera', 'rutas', 'cuenta'];
function ver() {
  const h = location.hash.slice(1).replace('seguridad', 'cuenta'), s = SECS.includes(h) ? h : 'hoy';   // #seguridad: enlaces de antes de la v2.9
  SECS.forEach(x => { $('sec-' + x).hidden = x !== s; });
  document.querySelectorAll('[data-sec]').forEach(a => { a.classList.toggle('on', a.dataset.sec === s); if (a.dataset.sec === s) a.setAttribute('aria-current', 'page'); else a.removeAttribute('aria-current'); });
  if (s === 'carrera') { if (vistaCarrera !== 'detalle') vistaCarrera = 'lista'; cargarCarrera(); }
  if (s === 'rutas') cargarRutas();
  if (s === 'cuenta') { cargarSeguridad(); cargarInvitados(); }
  if (s === 'hoy' && ultimo) pintarHoy(ultimo);
  window.scrollTo(0, 0);
}
window.addEventListener('hashchange', ver);
// tocar «Mis carreras» lleva siempre a la lista, también con una carrera abierta
document.addEventListener('click', e => {
  if (!e.target.closest('[data-sec="carrera"]')) return;
  if (location.hash === '#carrera') { if (vistaCarrera === 'detalle' && $('c-volver')) { e.preventDefault(); $('c-volver').click(); } } else if (!sinGuardar()) vistaCarrera = 'lista';
});
const abrirFicha = () => { vistaCarrera = 'detalle'; location.hash = 'carrera'; };
// la portada del panel se repinta cada 8 s: solo si cambia algo y no hay un botón trabajando (se perdía el toque o el foco)
let hoyPintado = '';
const ponerHoy = html => {
  const s = $('sec-hoy'); if (html === hoyPintado && s.childElementCount) return;
  const foco = s.contains(document.activeElement) ? document.activeElement.textContent : '';      // con teclado o lector de pantalla, el botón en el que estaba
  hoyPintado = html; s.innerHTML = html;
  if (foco) [...s.querySelectorAll('button')].find(b => b.textContent === foco)?.focus({ preventScroll: true });
};

// ---------- mapa pequeño (la ruta y dónde va) ----------
// «parte»: cuánto lleva hecho, de 0 a 1. Por su km y no por el punto más cercano: en una circular, la salida y la meta son el mismo sitio
function mapa(parte, falso) {
  if (!RUTA || RUTA.length < 2) return '';
  const rad = x => x * Math.PI / 180;
  const lon0 = Math.min(...RUTA.map(p => p[0])), lon1 = Math.max(...RUTA.map(p => p[0])), la0 = Math.min(...RUTA.map(p => p[1])), la1 = Math.max(...RUTA.map(p => p[1]));
  const cs = Math.cos(rad((la0 + la1) / 2)), pad = 12, s = Math.min(480 / ((lon1 - lon0) * cs || 1), 260 / ((la1 - la0) || 1));
  const H = (la1 - la0) * s + 2 * pad, W = (lon1 - lon0) * cs * s + 2 * pad;
  const xy = p => [pad + (p[0] - lon0) * cs * s, pad + (la1 - p[1]) * s].map(v => v.toFixed(1));
  const trazo = (a, b) => 'M' + RUTA.slice(a, b + 1).map(p => xy(p).join(',')).join(' L');
  let i = -1;
  if (parte != null) {
    const ac = [0]; for (let j = 1; j < RUTA.length; j++) ac.push(ac[j - 1] + Math.hypot((RUTA[j][0] - RUTA[j - 1][0]) * cs, RUTA[j][1] - RUTA[j - 1][1]));
    i = ac.findIndex(x => x >= Math.min(1, parte) * ac[ac.length - 1]);
  }
  const f = xy(RUTA[RUTA.length - 1]), q = i >= 0 ? xy(RUTA[i]) : null, rr = 'fill="none" stroke-width="4" stroke-linecap="round" stroke-linejoin="round"';
  return `<div class="mapa"><svg viewBox="0 0 ${W.toFixed(0)} ${H.toFixed(0)}" role="img" aria-label="Recorrido"><path d="${trazo(0, RUTA.length - 1)}" ${rr} stroke="${q ? '#3a443e' : '#d9f24a'}"/>` +
    (q ? `<path d="${trazo(0, i)}" ${rr} stroke="#d9f24a"/>` : '') +
    `<circle cx="${f[0]}" cy="${f[1]}" r="6" fill="#0e1110" stroke="#eef1ea" stroke-width="3"/>` +
    (q ? `<circle cx="${q[0]}" cy="${q[1]}" r="9" fill="${falso ? '#ffd27a' : '#d9f24a'}" stroke="#0e1110" stroke-width="3"/>` : '') + '</svg></div>';
}

// ---------- HOY ----------
let verResultado = false;
// salió hace menos de 6 h y aún no ha llegado señal: sigue siendo la carrera de ahora, aunque haya pasado la medianoche
const esperaSenal = P => { const t = P.salida_ts ? Date.now() / 1000 - P.salida_ts : -1; return t >= 0 && t < 6 * 3600; };
function abrirResultado() { verResultado = true; vistaCarrera = 'detalle'; if (location.hash === '#carrera') cargarCarrera(); else location.hash = 'carrera'; }
let acciones = [];
function pintarHoy(d) {
  if ($('sec-hoy').querySelector('button:disabled')) return;
  const L = d.live || {}, P = d.preparacion || {}, ahora = Date.now();
  const fin = !!L.finished_at;
  // la de ayer (o antes) que nadie dio por terminada: no es «sin señal», es que falta cerrarla
  const sinCerrar = !fin && !P.archivada && !!P.fecha && P.fecha < hoyIso() && !esperaSenal(P) && !P.en_marcha && !(L.started_at && ahora - Date.parse(L.started_at) < 20 * 3600e3);
  const vivo = !!L.started_at && !fin && !sinCerrar;
  // la posición puede venir del móvil/reloj o de iGPSPORT: cuenta la más reciente
  const tIgps = L.livetrack_url && L.igpsport_at ? Date.parse(L.igpsport_at) / 1000 : 0, soloIgps = !!L.livetrack_url && tIgps >= (L.gps_t || 0);
  const tPos = Math.max(L.gps_t || 0, tIgps), haceGps = tPos ? ahora / 1000 - tPos : null;
  const sin = vivo && (haceGps === null || haceGps > 180);
  const rkm = P.ruta_km || P.distancia_km || 0;
  const dia = P.fecha ? new Date(P.fecha + 'T12:00:00').toLocaleDateString('es-ES', { weekday: 'long', day: 'numeric', month: 'long', ...otroAno(P.fecha) }) : '';
  const cab = `<p class="eb">${esc([dia, P.hora_salida].filter(Boolean).join(' · '))}</p><h1>${esc(P.nombre || 'Sin nombre')}</h1>`;
  const red = sinRed ? `<div class="aviso" role="status" style="margin-top:12px"><b>Sin conexión</b>Te enseño lo último guardado (${hhmm(d.guardado || ahora)}). Se actualiza solo al volver la red.</div>` : '';
  const t0 = L.started_at ? Date.parse(L.started_at) : 0, seg = t0 ? ((fin ? Date.parse(L.finished_at) : ahora) - t0) / 1000 : 0;
  const kmHecho = L.gps_dist_km || L.dist_km || 0, parte = tPos && rkm ? kmHecho / rkm : null;
  let h, ch;
  acciones = [];
  if (fin) {
    ch = chip('Terminada'); acciones = [abrirResultado];
    h = cab + red + `<div class="cifras"><div><small>Tiempo</small><b>${hms(seg)}</b></div><div><small>Distancia</small><b>${km(kmHecho)} <small>km</small></b></div><div><small>Ritmo medio</small><b>${P.bici ? (seg > 0 && kmHecho >= 0.3 ? km(kmHecho / seg * 3600) : '—') + ' <small>km/h' : ritmo(seg, kmHecho) + ' <small>/km'}</small></b></div><div><small>Llegada</small><b>${hhmm(L.finished_at)}</b></div></div>
      <div class="dos">${mapa(parte)}<div class="caja"><h2>Resultado</h2><p class="sub" style="margin-bottom:14px">Guárdalo para que quede en «Carreras».</p><button class="btn p" type="button" data-a="0">Guardar el resultado</button></div></div>`;
  } else if (vivo) {
    ch = sin ? chip('Sin señal', 'mal') : '';
    // el ritmo y la llegada, hasta su última posición (como en la web pública): contando hasta ahora, sin señal se iban retrasando solos
    const segPos = tPos ? Math.min(seg, tPos - t0 / 1000) : seg;
    const eta = kmHecho >= 1 && rkm > kmHecho && segPos > 0 ? window.horaPrevista(Math.max(ahora, t0 + segPos / kmHecho * rkm * 1000), ahora) : '—';
    h = cab + red + `<div class="cifras"><div><small>Kilómetros</small><b>${km(kmHecho)} <small>${rkm ? 'de ' + km(rkm) : ''}</small></b></div><div><small>${seg < 0 ? 'Sale a las' : 'Tiempo'}</small><b>${seg < 0 ? hhmm(t0) : hms(seg)}</b></div><div><small>Ritmo</small><b>${P.bici ? (segPos > 0 && kmHecho >= 0.3 ? km(kmHecho / segPos * 3600) : '—') + ' <small>km/h' : ritmo(segPos, kmHecho) + ' <small>/km'}</small></b></div><div><small>Llegada prevista</small><b>${eta}</b></div></div>
      <div class="dos">${mapa(parte, sin)}<div>` +
      (sin ? `<div class="aviso"><b>Sin señal ${haceGps === null ? 'todavía' : 'desde hace ' + hace(haceGps)}</b>${soloIgps ? 'iGPSPORT no manda nada nuevo' + (L.igpsport_aviso ? ' (' + esc(String(L.igpsport_aviso).replace(/^\d+: /, '')) + ')' : '') + '. Mira que la ruta esté empezada y su app abierta, con cobertura.' : 'El móvil guarda los puntos y los manda solo al volver la red.'}</div>`
        : `<div class="ok2"><b>Enviando posición</b>${soloIgps ? 'Con iGPSPORT · última' : 'Última'} hace ${hace(haceGps)}${L.bateria_movil != null ? ' · batería ' + L.bateria_movil + ' %' : ''}</div>`) +
      `<div class="caja"><button class="btn s ancho" type="button" data-a="0">Compartir el directo</button>${sin ? '<button class="btn t ancho" type="button" data-a="1" style="margin-top:10px">Volver a conectar</button>' : ''}</div></div></div>`;
    acciones.push(compartir, () => abrirMovil(soloIgps ? 'igps' : ''));
  } else {
    // sin carrera preparada (la última ya está en «Carreras»): nada que preparar todavía
    if (sinCerrar) {
      $('chip').innerHTML = sinRed ? chip('Sin conexión', 'mal') : chip('Sin cerrar', 'mal');
      ponerHoy(cab + red + `<div class="caja"><h2>Falta cerrarla</h2><p class="sub" style="margin-bottom:14px">${P.resultado_pendiente ? 'Tiene el resultado subido: archívala y quedará en «Carreras».' : 'Ya pasó su día. Sube el fichero del reloj para guardar tu tiempo, o prepara la siguiente.'}</p>
        <div class="botones">${P.resultado_pendiente ? '<button class="btn p" type="button" data-a="0">Archivar</button>' : '<button class="btn p" type="button" data-a="1">Abrirla</button>'}<button class="btn s" type="button" data-a="2">+ Nueva carrera</button></div></div>`);
      acciones = [b => ocupado(b, async () => { if (!confirm('¿Archivar la carrera en «Carreras»?')) return; await api({ action: 'archivar' }); toast('Archivada'); cargar(); }), abrirResultado,
        abrirNueva];
      return;
    }
    if (P.archivada) { pintarSiguiente(red); return; }
    // antes de la carrera: SOLO lo que falta, cada cosa con su botón
    const falta = [], listo = [];
    const conMovil = !!(L.gps_t || P.app_at || L.igpsport_at);
    if (P.nombre && P.fecha && P.hora_salida) listo.push('datos'); else falta.push(['Pon nombre, fecha y hora', 'Sin la hora no se sabe cuándo sale.', 'Ponerlos', abrirFicha]);
    if (P.ruta_km) listo.push('ruta'); else falta.push(['Sube la ruta (GPX)', 'Sin ruta no hay mapa ni perfil.', 'Subir GPX', abrirFicha]);
    if (P.ruta_km) { if (P.avisos) listo.push('avisos'); else if (!P.sin_altitud) falta.push(['Crea los avisos para la pulsera', 'Se hacen solos a partir de la ruta.', 'Crear avisos', b => ocupado(b, async () => { await api({ action: 'generar_avisos' }); toast('Avisos creados'); cargar(); })]); }
    if (!P.id_largo) falta.push(['Renueva el identificador del móvil', 'El que hay es viejo o corto.', 'Renovar', b => ocupado(b, async () => { if (!confirm('¿Identificador nuevo? Tendrás que volver a escanear el código en el móvil.')) return; await api({ action: 'rotar_gps' }); await cargar(); abrirMovil(); })]);
    else if (conMovil) listo.push('móvil'); else falta.push(['Conecta el móvil', 'Aún no ha mandado ninguna posición.', 'Conectar', () => abrirMovil()]);
    if (P.resultado_pendiente) falta.push(['Archiva la carrera', 'Su resultado está subido y falta guardarlo en «Carreras».', 'Archivar', b => ocupado(b, async () => { if (!confirm('¿Archivar la carrera en «Carreras»?')) return; await api({ action: 'archivar' }); toast('Archivada'); cargar(); })]);
    ch = conMovil ? chip('Móvil listo') : chip('Móvil sin conectar', 'mal');
    let cuanto = '';
    if (P.fecha && P.hora_salida) {
      const f = (P.salida_ts ? P.salida_ts * 1000 : new Date(P.fecha + 'T' + P.hora_salida + ':00').getTime()) - ahora;
      if (f > 0) cuanto = 'Sale en ' + window.cuantoFalta(f) + '. ';
    }
    h = cab + `<p class="sub">${cuanto}${falta.length ? 'Te ' + (falta.length === 1 ? 'falta 1 cosa' : 'faltan ' + falta.length + ' cosas') + ' para dejarla lista.' : 'Todo listo.'}</p>` + red +
      (falta.length ? '<div class="caja">' + falta.map(([t, s, b], i) => `<div class="falta"><span class="ico">!</span><div><b>${t}</b><span>${s}</span></div><button class="btn p" type="button" data-a="${i}">${b}</button></div>`).join('') + '</div>' : '') +
      (listo.length ? `<div class="caja listo"><i>✓</i>Listo: ${listo.join(', ')}</div>` : '') +
      `<div class="dos">${mapa(null)}<div class="caja"><h2>Compartir</h2><p class="sub" style="margin-bottom:14px">Mándales este enlace para que te sigan en directo.</p>
        <button class="btn s" type="button" data-a="${falta.length}">Compartir el directo</button><br>
        <button class="enlace" type="button" data-a="${falta.length + 1}">Conectar otro móvil</button></div></div>`;
    acciones = falta.map(x => x[3]).concat([compartir, () => abrirMovil()]);
  }
  $('chip').innerHTML = sinRed ? chip('Sin conexión', 'mal') : ch;
  ponerHoy(h);
}
// sin carrera principal: la siguiente de las compartidas, con lo que le falta, y la última corrida
let listasT = 0, listasVistas = false;
const sigPrimero = (a, b) => (b.estado === 'en_directo') - (a.estado === 'en_directo') || a.salida_ts - b.salida_ts;
async function pedirListas() {
  const pide = u => fetch(u, { credentials: 'same-origin' }).then(r => r.ok ? r.json() : null).catch(() => null);
  const [dir, arch] = await Promise.all([pide('/api/invitado/directos'), pide('/api/carreras')]);
  if (dir) DIRS = dir.directos || []; if (arch) ARCH = arch.carreras || [];
  faltaLista = !dir || !arch; listasVistas = true; listasT = Date.now() - (faltaLista ? 50000 : 0);      // si falló, otra vez en 10 s
  if (ultimo && !$('sec-hoy').hidden) pintarHoy(ultimo);
}
function pintarSiguiente(red) {
  if (Date.now() - listasT > 60000) { listasT = Date.now(); pedirListas(); }
  if (!listasVistas) { ponerHoy('<h1>Hoy</h1><p class="sub">Cargando…</p>' + red); return; }
  const [s, ...resto] = DIRS.filter(d => d.estado !== 'terminada').sort(sigPrimero), u = ARCH[0], f = s ? s.salida_ts * 1000 - Date.now() : 0;
  const enlace = d => '/d/' + encodeURIComponent(d.id), conMovil = s && s.movil && s.movil.hace != null, corre = s && s.ident && !s.retirado;
  $('chip').innerHTML = sinRed ? chip('Sin conexión', 'mal') : corre ? (conMovil ? chip('Móvil listo') : chip('Móvil sin conectar', 'mal')) : '';
  const nueva = '<button class="btn ' + (s ? 's' : 'p') + '" type="button" data-a="0">+ Nueva carrera</button>';
  acciones = [abrirNueva];
  let h;
  if (s) {
    const dia = new Date(s.fecha + 'T12:00:00').toLocaleDateString('es-ES', { weekday: 'long', day: 'numeric', month: 'long', ...otroAno(s.fecha) });
    h = `<p class="eb">${esc(dia + ' · ' + s.hora_salida)}</p><h1>${esc(s.nombre)}</h1><p class="sub">${f > 0 ? 'Sale en ' + window.cuantoFalta(f) + '. ' : s.estado === 'en_directo' ? 'En directo ahora. ' : 'Sin señal todavía. '}${esc(s.corredores.length > 1 ? 'Corréis ' + window.nombres(s.corredores) + '.' : '')}</p>` + red +
      (corre ? conMovil ? '<div class="caja listo"><i>✓</i>Móvil conectado</div>' : '<div class="caja"><div class="falta"><span class="ico">!</span><div><b>Conecta el móvil</b><span>Aún no ha mandado ninguna posición.</span></div><button class="btn p" type="button" data-a="1">Conectar</button></div></div>' : '') +
      `<div class="dos"><div class="caja"><h2>Compartir</h2><p class="sub" style="margin-bottom:14px">Mándales este enlace para que te sigan en directo.</p><div class="botones"><button class="btn s" type="button" data-a="2">Compartir el directo</button><a class="btn t" href="${enlace(s)}">Abrir</a></div></div>
        <div class="caja"><h2>Después</h2>${resto.slice(0, 3).map(d => `<div class="fila"><span class="chip-dia">${esc(diaCorto(d.fecha))}</span><div><b>${esc(d.nombre)}</b></div><a class="btn t" href="${enlace(d)}">Abrir</a></div>`).join('') || '<p class="sub" style="margin-bottom:14px">Nada más por ahora.</p>'}${nueva}</div></div>`;
    acciones.push(() => abrirMovil('', s.ident), b => window.compartirEnlace(s.nombre + ' · sígueme en directo', location.origin + '/d/' + encodeURIComponent(s.id), b, () => toast('Enlace copiado')));
  } else {
    h = `<h1>Hoy</h1><p class="sub">${faltaLista ? 'No se han podido cargar tus carreras. Se vuelve a intentar solo.' : 'No tienes ninguna carrera preparada.'}</p>` + red +
      `<div class="caja"><h2>Preparar la siguiente</h2><p class="sub" style="margin-bottom:14px">Elige la ruta, el día y la hora.</p>${nueva}</div>`;
  }
  if (u) h += `<div class="caja"><h2>La última</h2>${filaTerminada(u)}</div>`;
  ponerHoy(h);
}
$('sec-hoy').addEventListener('click', e => { const b = e.target.closest('[data-a]'); if (b && acciones[+b.dataset.a]) acciones[+b.dataset.a](b); });

async function compartir(b) {
  window.compartirEnlace('Sígueme en directo', location.origin + '/', b, () => toast('Enlace copiado'));
}

// ---------- conectar el móvil (Android: app con QR · iPhone: Traccar con QR) ----------
let tipoMovil = 'android', idMovil = '';      // idMovil: el de una carrera compartida; vacío, el de la principal
function pintarQR() {
  const id = idMovil || (ultimo && ultimo.gps_id);
  const caja = $('m-qr');
  if (!id || typeof qrcode !== 'function') { caja.textContent = 'Sin identificador: recarga la página.'; return; }
  const url = (tipoMovil === 'android' || tipoMovil === 'amazfit') ? location.origin + '/app.html#id=' + encodeURIComponent(id)
    : location.origin + '/api/gps?id=' + encodeURIComponent(id) + '&accuracy=highest&interval=10&distance=0&angle=0&heartbeat=0&buffer=true&stop_detection=false';
  const q = qrcode(0, 'M'); q.addData(url); q.make();
  caja.innerHTML = q.createSvgTag({ cellSize: 4, margin: 2, scalable: true });
  caja.dataset.url = url;
  // un móvil no puede escanear su propia pantalla: en él, un botón que abre lo mismo que el código
  const ua = navigator.userAgent, aqui = $('m-aqui');
  aqui.hidden = !(tipoMovil === 'android' && /Android/i.test(ua)) && !(tipoMovil === 'iphone' && /iPhone|iPad/.test(ua));
  aqui.href = tipoMovil === 'iphone' ? 'org.traccar.client://config?url=' + encodeURIComponent(location.origin + '/api/gps') + url.slice(url.indexOf('?')).replace('?', '&') : url;
}
function estadoMovil(bien, texto) { const e = $('m-estado'); e.className = bien ? 'ok2' : 'aviso'; e.textContent = texto; }
function elegirMovil(t) {
  tipoMovil = t;
  $('m-android').setAttribute('aria-pressed', t === 'android'); $('m-iphone').setAttribute('aria-pressed', t === 'iphone');
  $('m-igps').setAttribute('aria-pressed', t === 'igps'); $('m-amazfit').setAttribute('aria-pressed', t === 'amazfit');
  $('m-txt-android').hidden = t !== 'android'; $('m-txt-iphone').hidden = t !== 'iphone'; $('m-txt-igps').hidden = t !== 'igps'; $('m-txt-amazfit').hidden = t !== 'amazfit';
  const sinQR = t === 'igps'; $('m-cerrar').className = sinQR ? 'btn t' : 'btn p'; $('m-qr').hidden = sinQR; $('m-estado').hidden = sinQR; $('m-copiar').hidden = sinQR;
  estadoMovil(false, 'Esperando la primera posición… Llega en unos segundos cuando empieces en el móvil o el reloj.');
  $('m-aqui').hidden = true;
  if (!sinQR) pintarQR();
  if (t === 'amazfit') { $('m-qr').hidden = true; $('m-copiar').hidden = true; } // Zepp no escanea: se pega el enlace
}
// mientras el cuadro está abierto se mira cada 4 s si llega posición: así sales de casa sabiendo que funciona
let vigilaMovil = 0, esperaIgps = false;      // esperaIgps: hay un enlace recién pegado (un dato del anterior no vale)
function abrirMovil(tipo, ident) {
  esperaIgps = false; idMovil = ident || '';
  $('m-igps').hidden = !!idMovil;                // el enlace de iGPSPORT solo lo sigue la principal
  elegirMovil(tipo || (/iPhone|iPad/.test(navigator.userAgent) ? 'iphone' : 'android')); $('dlg-movil').showModal();
  const antes = (ultimo && ultimo.live && ultimo.live.gps_t) || 0;
  clearInterval(vigilaMovil);
  vigilaMovil = setInterval(async () => {
    if (!$('dlg-movil').open) { clearInterval(vigilaMovil); return; }
    try {
      if (idMovil) {
        const r = await fetch('/api/invitado/situacion', { method: 'POST', credentials: 'same-origin', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ ident: idMovil }) });
        const m = r.ok && (await r.json()).movil;
        if (m && m.hace != null && m.hace < 60) { estadoMovil(true, '✓ Recibido: ya está llegando tu posición.'); listasT = 1; }
        return;
      }
      const d = await api({ action: 'gps_info' }); ultimo = d;
      const L = d.live || {};
      // al pegar un enlace nuevo igpsport_at se vacía: si tiene hora, es de este enlace
      if (tipoMovil === 'igps' ? esperaIgps && L.igpsport_at : L.gps_t > antes) estadoMovil(true, '✓ Recibido: ya está llegando tu posición.');
    } catch (x) { /* sin red: lo intenta otra vez */ }
  }, 4000);
}
$('m-android').onclick = () => elegirMovil('android');
$('m-iphone').onclick = () => elegirMovil('iphone');
$('m-igps').onclick = () => elegirMovil('igps');
$('m-amazfit').onclick = () => elegirMovil('amazfit');
// el ciclocomputador iGPSPORT: se pega su enlace de seguimiento y la web lo consulta cada 15 s (como en el panel antiguo)
$('m-igps-ok').onclick = e => ocupado(e.currentTarget, async () => {
  const url = $('m-igps-url').value.trim(), P = (ultimo && ultimo.preparacion) || {};
  esperaIgps = false; $('m-estado').hidden = false; estadoMovil(false, 'Comprobando el enlace…');
  let r;
  try { r = await api({ action: 'probar_igpsport', url }); } catch (x) { estadoMovil(false, 'No se pudo comprobar. Prueba otra vez.'); throw x; }
  if (r.estado === 'mal') { estadoMovil(false, r.texto); $('m-igps-url').focus(); return; }
  if (P.fecha && P.fecha > hoyIso() && !confirm('Tu carrera no es hoy. Al empezar, la web se pone en directo ya. ¿Empezar de todos modos?')) { estadoMovil(false, 'El enlace vale. Pégalo el día de la carrera.'); return; }
  await api({ livetrack_url: url, hora_salida: P.hora_salida || '' });
  estadoMovil(r.estado === 'recibiendo', (r.estado === 'recibiendo' ? '✓ ' : '') + r.texto); esperaIgps = true; cargar();
});
$('m-cerrar').onclick = () => { $('dlg-movil').close(); cargar(); };
$('m-amazfit-copiar').onclick = () => $('m-copiar').click();
$('m-copiar').onclick = async () => { try { await navigator.clipboard.writeText($('m-qr').dataset.url || ''); toast('Enlace copiado'); } catch (e) { toast('No se pudo copiar', true); } };

// ---------- CARRERA: datos, ruta y avituallamientos, con un solo «Guardar» ----------
let vistaCarrera = 'lista', DIRS = [], ARCH = [], faltaLista = false;
// lo escrito y aún sin guardar: la ficha se vuelve a pintar tras cada acción (subir el GPX, la foto…) y se perdía
let BORRADOR = {}, avitTocado = false;
const sinGuardar = () => avitTocado || Object.keys(BORRADOR).length > 0;
const olvidar = () => { BORRADOR = {}; avitTocado = false; };
// con algo sin guardar, «Guardar» se queda a la vista abajo
const avisarSinGuardar = () => { const p = $('c-pie'); if (p) { p.classList.toggle('pend', sinGuardar()); p.firstElementChild.textContent = sinGuardar() ? 'Cambios sin guardar' : ''; } };
$('sec-carrera').addEventListener('input', e => { if (/^c-/.test(e.target.id) && e.target.type !== 'file') BORRADOR[e.target.id] = e.target.value; avisarSinGuardar(); });
window.addEventListener('beforeunload', e => { if (sinGuardar()) e.preventDefault(); });
const hm = s => { const h = Math.floor(s / 3600), m = Math.floor(s % 3600 / 60); return (h ? h + 'h ' + String(m).padStart(2, '0') : m) + 'm'; };
// el año, solo si no es este: «vie, 22 oct» podía ser el que viene
function otroAno(iso) { return String(iso).slice(0, 4) === String(new Date().getFullYear()) ? {} : { year: 'numeric' }; }
const diaCorto = iso => iso ? new Date(String(iso).slice(0, 10) + 'T12:00:00').toLocaleDateString('es-ES', { weekday: 'short', day: 'numeric', month: 'short', ...otroAno(iso) }) : '';
let turnoCarrera = 0;
async function cargarCarrera() {
  const s = $('sec-carrera'), yo = ++turnoCarrera;      // la contestación vieja no puede pisar a la nueva
  if (!CFG) s.innerHTML = '<p class="sub">Cargando…</p>';
  try {
    const [cfg, dir, arch] = await Promise.all([api({ action: 'config' }),
      fetch('/api/invitado/directos', { credentials: 'same-origin' }).then(r => r.ok ? r.json() : null).catch(() => null),
      fetch('/api/carreras').then(r => r.ok ? r.json() : null).catch(() => null)]);
    if (yo !== turnoCarrera) return;
    faltaLista = !dir || !arch;
    CFG = cfg; DIRS = (dir && dir.directos) || []; ARCH = (arch && arch.carreras) || []; listasT = Date.now(); listasVistas = true;
  } catch (e) {
    if (yo !== turnoCarrera) return;
    if ($('c-guardar')) { toast(e.message, true); return; }      // con la ficha abierta no se borra lo que hay en pantalla
    s.innerHTML = '<div class="aviso"><b>No se pudo cargar</b>' + esc(e.message) + '<br><button class="btn t" type="button" id="c-otra" style="margin-top:10px">Reintentar</button></div>';
    $('c-otra').onclick = () => cargarCarrera(); return;
  }
  if (!avitTocado) AVIT = (CFG.avituallamientos || []).map(a => ({ ...a }));
  if (vistaCarrera === 'detalle') pintarCarrera(); else pintarListaCarreras();
}
// «16,4 km» no se parte en dos renglones, y el punto se queda al final del suyo
const datosDe = l => esc(l.filter(Boolean).join('\u00a0· ').replace(/(\d) km/g, '$1\u00a0km'));
const filaTerminada = a => `<div class="fila"><span class="km">${a.tiempo_s ? hm(a.tiempo_s) : ''}</span><div><b>${esc(a.nombre || a.slug)}</b><br><small>${datosDe([diaCorto(a.fecha), a.distancia_km ? km(a.distancia_km) + ' km' : '', a.desnivel_m ? '+' + miles(a.desnivel_m) + ' m' : '', a.dir ? window.nombres(a.corredores) : ''])}</small>${a.dir ? deMia(a, false) : `<span class="acc-fila"><button class="enlace" type="button" data-corregir="${esc(a.slug)}">Corregir</button></span>`}</div><a class="btn t" href="${a.dir ? '/d/' + encodeURIComponent(a.id) : '/' + encodeURIComponent(a.slug) + '/'}">Ver</a></div>`;
const deMia = (d, invitar) => d.creador || (invitar && d.ident) ? `<span class="acc-fila">${invitar && d.ident && !d.retirado ? `<button class="enlace" type="button" data-movil="${esc(d.ident)}">Conectar el móvil</button>` : ''}${invitar && d.invitacion ? `<button class="enlace" type="button" data-invitar="${esc(d.id)}">Invitar</button>` : ''}${invitar && d.movible ? `<button class="enlace" type="button" data-mover="${esc(d.id)}">Cambiar hora</button>` : ''}${d.creador ? `<button class="enlace" type="button" data-borrar="${esc(d.id)}">Borrar</button>` : ''}</span>` : '';
function pintarListaCarreras() {
  const c = CFG.carrera || {}, P = CFG.preparacion || {};
  const prox = [];
  const pasada = !!c.fecha && c.fecha < hoyIso() && !P.en_marcha && !esperaSenal(P);      // la que sigue corriendo tras la medianoche no está «sin cerrar»
  if (c.nombre && !P.archivada) prox.push([P.en_marcha ? '' : (c.fecha || '9') + (c.hora_salida || ''), `<div class="fila"><span class="chip-dia">${esc(diaCorto(c.fecha) || 'sin fecha')}</span><div><b>${esc(c.nombre)}</b><br><small>${datosDe([P.en_marcha ? 'en directo ahora' : pasada ? 'sin cerrar' : '', c.distancia_km ? km(c.distancia_km) + ' km' : '', c.hora_salida, c.lugar])}</small></div><button class="btn t" type="button" data-abrir="1">Abrir</button></div>`]);
  // el servidor da por terminada la que agota su tiempo: mirar aquí el día quitaba, a medianoche, la que salió a las 23:40 y aún no tiene señal
  DIRS.filter(d => d.estado !== 'terminada').forEach(d => prox.push([d.estado === 'en_directo' ? '' : d.fecha + d.hora_salida, `<div class="fila"><span class="chip-dia">${esc(diaCorto(d.fecha))}</span><div><b>${esc(d.nombre)}</b><br><small>${esc([d.hora_salida, d.estado === 'en_directo' ? (Date.now() < d.salida_ts * 1000 ? 'a punto de salir' : 'en directo ahora') : Date.now() - d.salida_ts * 1000 > 300000 ? 'sin señal todavía' : 'directo con invitados'].filter(Boolean).join(' · '))}</small>${deMia(d, true)}</div><a class="btn t" href="/d/${encodeURIComponent(d.id)}">Abrir</a></div>`]));
  prox.sort((a, b) => a[0].localeCompare(b[0]));      // en directo y la que antes sale, primero
  // las de varios ya terminadas (la que también está archivada sale una sola vez, por su resultado)
  const dirFin = DIRS.filter(d => d.estado === 'terminada' && !(d.ident && ARCH.some(a => a.fecha === d.fecha && a.hora_salida === d.hora_salida)));
  const term = ARCH.concat(dirFin.map(d => ({ ...d, dir: true }))).sort((a, b) => String(b.fecha || '').localeCompare(String(a.fecha || '')));
  $('sec-carrera').innerHTML = `<div class="tit"><h1>Mis carreras</h1><button class="btn p" type="button" id="c-nueva">+ Nueva carrera</button></div>
    ${faltaLista ? '<div class="aviso" role="status"><b>Faltan carreras en esta lista</b>No se han podido cargar todas. <button class="btn t" type="button" id="c-otra">Reintentar</button></div>' : ''}
    <div class="caja" id="c-prox"><h2>Próximas</h2>${prox.length ? prox.map(x => x[1]).join('') : '<p class="sub">Ninguna. Pulsa «Nueva carrera» y elige la ruta, el día y la hora.</p>'}</div>
    <div class="caja" id="c-term"><h2>Terminadas</h2>${term.length ? term.map(filaTerminada).join('') : '<p class="sub">Ninguna todavía.</p>'}</div>`;
  window.buscador($('c-term'), '.fila', 'carrera');
  $('sec-carrera').querySelectorAll('[data-invitar]').forEach(b => { b.onclick = () => { const d = DIRS.find(x => x.id === b.dataset.invitar); window.compartirEnlace(d.nombre + ' · apúntate', location.origin + '/d/' + d.id + '#unirse=' + d.invitacion, b, 'Invitación copiada'); }; });
  // cambiar el día o la hora: los enlaces mandados y los apuntados siguen valiendo
  $('sec-carrera').querySelectorAll('[data-mover]').forEach(b => { b.onclick = () => {
    const d = DIRS.find(x => x.id === b.dataset.mover), fila = b.closest('.acc-fila'), ya = fila.nextElementSibling;
    if (ya) { ya.remove(); return; }
    fila.insertAdjacentHTML('afterend', `<div class="cuando"><input type="date" aria-label="Día" value="${esc(d.fecha)}"><input type="time" aria-label="Hora de salida" value="${esc(d.hora_salida)}"><button class="btn t" type="button">Guardar</button></div>`);
    const [dia, hora, g] = fila.nextElementSibling.children;
    g.onclick = () => ocupado(g, async () => {
      const r = await fetch('/api/invitado/directo', { method: 'POST', credentials: 'same-origin', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ accion: 'mover', id: d.id, fecha: dia.value, hora: hora.value }) });
      if (r.status === 403) { fuera(); location.replace('/mis-rutas.html?volver=hoy'); return; }
      if (!r.ok) throw new Error((await window.leer(r)).error || 'No se pudo cambiar. Prueba otra vez.');
      toast('Cambiada. Los enlaces que mandaste siguen valiendo.'); await cargarCarrera();
    });
  }; });
  $('sec-carrera').querySelectorAll('[data-borrar]').forEach(b => { b.onclick = () => ocupado(b, async () => {
    const d = DIRS.find(x => x.id === b.dataset.borrar);
    if (!confirm('¿Borrar «' + d.nombre + '» del ' + fechaEs(d.fecha) + '? Se borra para todos los apuntados y no se puede deshacer.')) return;
    await api({ action: 'directo_borrar', id: d.id }); toast('Borrada'); await cargarCarrera();
  }); });
  if ($('c-otra')) $('c-otra').onclick = e => ocupado(e.currentTarget, cargarCarrera);
  $('c-nueva').onclick = abrirNueva;
  $('sec-carrera').querySelectorAll('[data-movil]').forEach(b => { b.onclick = () => abrirMovil('', b.dataset.movil); });
  $('sec-carrera').querySelectorAll('[data-abrir]').forEach(b => { b.onclick = () => { vistaCarrera = 'detalle'; pintarCarrera(); window.scrollTo(0, 0); }; });
}
// ---------- nueva carrera: la ruta, el día y la hora en el mismo cuadro ----------
const invitado = async (camino, cuerpo) => {
  const r = await fetch('/api/invitado' + camino, cuerpo ? { method: 'POST', credentials: 'same-origin', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(cuerpo) } : { credentials: 'same-origin' }).catch(() => { throw new Error('Sin conexión. Prueba otra vez.'); });
  if (r.status === 403) { fuera(); location.replace('/mis-rutas.html?volver=hoy'); throw new Error('Tu sesión ha caducado'); }
  const d = await window.leer(r); if (!r.ok) throw new Error(d.error || 'No se pudo. Prueba otra vez.'); return d;
};
async function rutasNueva(elegida) {
  const s = $('nu-ruta'), { rutas } = await invitado('/rutas');
  s.innerHTML = '<option value="">' + (rutas.length ? 'Elige una de tus rutas' : 'Aún no tienes rutas: sube un GPX') + '</option>' + rutas.map(r => `<option value="${esc(r.id)}">${esc(r.nombre + ' · ' + km(r.distancia_km) + ' km')}</option>`).join('');
  s.value = elegida || '';
}
function abrirNueva(b) {
  return ocupado(b instanceof Element ? b : null, async () => {
    await rutasNueva(); const c = (CFG && CFG.carrera) || {};
    $('nu-dia').min = hoyIso(); if (!$('nu-nombre').value) $('nu-nombre').value = (c.corredor || {}).nombre || '';
    $('dlg-nueva').showModal();
  });
}
document.querySelectorAll('[data-cierra]').forEach(b => { b.onclick = () => b.closest('dialog').close(); });
$('nu-subir').onclick = () => $('nu-gpx').click();
$('nu-gpx').onchange = () => {
  const f = $('nu-gpx').files[0]; if (!f) return;
  ocupado($('nu-subir'), async () => {
    if (f.size > 8e6) throw new Error('El GPX tiene que pesar menos de 8 MB');
    const d = await subir('/api/invitado/gpx?nombre=' + encodeURIComponent(f.name.replace(/\.gpx$/i, '')), 'application/gpx+xml', f);
    await rutasNueva(d.ruta.id); rutasViejas(); toast('Ruta lista: ' + km(d.ruta.distancia_km) + ' km');
  });
  $('nu-gpx').value = '';
};
$('nu-form').onsubmit = e => {
  e.preventDefault();
  ocupado($('nu-ok'), async () => {
    await invitado('/directo', { ruta: $('nu-ruta').value, fecha: $('nu-dia').value, hora: $('nu-hora').value, nombre: $('nu-nombre').value.trim() });
    $('dlg-nueva').close(); toast('Carrera creada. Ahora conecta el móvil.'); listasT = 1;
    if (location.hash === '#carrera') { vistaCarrera = 'lista'; cargarCarrera(); } else if (ultimo) pintarHoy(ultimo);
  });
};
// ---------- corregir una terminada ----------
let corrige = '';
function filaCorregir(a) {
  const f = document.createElement('div'); f.className = 'avit-fila'; f.marcas = { principal: a.principal, taller: a.taller };
  const n = document.createElement('input'), k = document.createElement('input'), q = document.createElement('button');
  n.value = a.name || ''; n.maxLength = 40; n.placeholder = 'Nombre'; n.setAttribute('aria-label', 'Nombre del avituallamiento');
  k.value = a.km == null ? '' : String(a.km).replace('.', ','); k.inputMode = 'decimal'; k.placeholder = 'Km'; k.setAttribute('aria-label', 'Kilómetro');
  q.type = 'button'; q.className = 'quitar'; q.textContent = 'Quitar'; q.onclick = () => f.remove();
  f.append(n, k, q); $('co-avit').append(f); return n;
}
document.addEventListener('click', e => {
  const b = e.target.closest('[data-corregir]'); if (!b) return;
  ocupado(b, async () => {
    const baja = async n => { const r = await fetch('/' + encodeURIComponent(b.dataset.corregir) + '/' + n + '.json').catch(() => { throw new Error('Sin conexión. Prueba otra vez.'); }); if (r.status === 404) return null; if (!r.ok) throw new Error('No se pudo abrir. Prueba otra vez.'); return r.json(); };
    const [c, av] = await Promise.all([baja('carrera'), baja('aid_stations')]);
    if (!c) throw new Error('No se pudo abrir. Prueba otra vez.');
    corrige = b.dataset.corregir; $('co-nombre').value = c.nombre || ''; $('co-lugar').value = c.lugar || ''; $('co-desn').value = c.desnivel_m ?? '';
    $('co-avit').textContent = ''; (av || []).forEach(filaCorregir); $('dlg-corregir').showModal();
  });
});
$('co-mas').onclick = () => filaCorregir({}).focus();
$('co-form').onsubmit = e => {
  e.preventDefault();
  ocupado($('co-ok'), async () => {
    const avituallamientos = [...$('co-avit').children].map(f => ({ ...f.marcas, name: f.children[0].value.trim(), km: numero(f.children[1].value) })).filter(a => a.name || a.km !== null);
    const d = await api({ action: 'corregir_archivada', slug: corrige, nombre: $('co-nombre').value.trim(), lugar: $('co-lugar').value.trim(), desnivel_m: numero($('co-desn').value, true), avituallamientos });
    const a = ARCH.find(x => x.slug === corrige); if (a) Object.assign(a, { nombre: d.carrera.nombre, lugar: d.carrera.lugar, desnivel_m: d.carrera.desnivel_m });      // la lista pública tarda un minuto en enterarse
    $('dlg-corregir').close(); toast('Corregida'); if (!$('sec-hoy').hidden) pintarHoy(ultimo); else pintarListaCarreras();
  });
};
const miles = v => String(Math.round(v)).replace(/\B(?=(\d{3})+(?!\d))/g, '.');
function pintarCarrera() {
  const c = CFG.carrera || {}, P = CFG.preparacion || {};
  const L = (ultimo && ultimo.live) || {}, movilOk = !!(L.gps_t || P.app_at || L.igpsport_at);
  const ruta = c.distancia_km ? km(c.distancia_km) + ' km' + (c.desnivel_m ? ' · +' + miles(c.desnivel_m) + ' m' : '') : '';
  $('sec-carrera').innerHTML = `<button class="volver-txt" type="button" id="c-volver">‹ Mis carreras</button><h1>${esc(c.nombre || 'Sin nombre')}</h1><p class="sub">${esc([ruta, c.lugar].filter(Boolean).join(' · '))}</p>
    <div class="caja destacada"><h2>Correr en directo</h2><div class="campos3">
      <div><label for="c-fecha">Día</label><input id="c-fecha" type="date" value="${esc(c.fecha || '')}"></div>
      <div><label for="c-hora">Hora de salida</label><input id="c-hora" type="time" value="${esc(c.hora_salida || '')}"></div>
      <div><label for="c-corredor">Tu nombre en el directo</label><input id="c-corredor" value="${esc((c.corredor || {}).nombre || '')}"></div></div>
      <div class="marcas"><span class="${c.fecha && c.hora_salida ? 'ok' : ''}">${c.fecha && c.hora_salida ? '✓' : '·'} Día y hora</span><span class="${movilOk ? 'ok' : ''}">${movilOk ? '✓' : '·'} Móvil conectado</span><span class="${ruta ? 'ok' : ''}">${ruta ? '✓' : '·'} Ruta</span></div>
      <div class="botones"><button class="btn p" type="button" id="c-movil">${movilOk ? 'Conectar otro móvil' : 'Conectar el móvil'}</button><button class="btn s" type="button" id="c-compartir">Compartir el directo</button></div></div>
    <div class="caja"><h2>Datos</h2><div class="campos" style="grid-template-columns:2fr 1.3fr">
      <div><label for="c-nombre">Nombre</label><input id="c-nombre" value="${esc(c.nombre || '')}"></div>
      <div><label for="c-lugar">Lugar</label><input id="c-lugar" value="${esc(c.lugar || '')}"></div></div></div>
    <div class="caja"><h2>Ruta</h2><div class="fila"><div><b>${ruta || 'Sin ruta'}</b><br><small>${ruta ? 'El mapa, el perfil y los avisos salen de aquí.' : 'Sube el GPX de la organización, Strava, Komoot o Wikiloc.'}</small></div>
      ${ruta ? '<a class="btn t" href="/ruta-carrera.gpx" download>Al reloj</a>' : ''}<button class="btn ${ruta ? 't' : 'p'}" type="button" id="c-gpx">${ruta ? 'Cambiar GPX' : 'Subir GPX'}</button></div></div>
    <div class="caja"><h2>Avituallamientos</h2><div id="c-avit"></div>
      <div class="nuevo" id="c-nuevo" hidden><div><label for="n-nombre">Nombre</label><input id="n-nombre" placeholder="Ej.: Avituallamiento sólido"></div><div><label for="n-km">Km</label><input id="n-km" inputmode="decimal" placeholder="12,5"></div><button class="btn p" type="button" id="n-add">Añadir</button></div>
      <button class="btn s" type="button" id="c-anadir" style="margin-top:12px">+ Añadir avituallamiento</button></div>
    <details class="caja mas-opc" id="c-mas"><summary><h2 style="display:inline">Más</h2> <small>foto, dorsal, datos oficiales, día de la carrera, resultado</small></summary>
      <h3>Corredor</h3>
      <div class="fila"><img class="foto-yo" src="/rider.png?v=${Number(c.avatar_v) || 0}" alt=""><div><b>Tu foto</b><br><small>Sale en el mapa y en la ficha. Se recorta cuadrada.</small></div><button class="btn t" type="button" id="c-foto-b">Cambiar la foto</button></div>
      <div class="campos3" style="margin-top:10px"><div><label for="c-dorsal">Dorsal</label><input id="c-dorsal" value="${esc((c.corredor || {}).dorsal || '')}"></div>
        <div><label for="c-club">Club o equipo</label><input id="c-club" value="${esc((c.corredor || {}).club || '')}"></div>
        <div><label for="c-cat">Categoría</label><input id="c-cat" value="${esc((c.corredor || {}).categoria || '')}"></div></div>
      <h3>Datos oficiales</h3>
      <div class="campos3"><div><label for="c-dist">Distancia (km)</label><input id="c-dist" inputmode="decimal" value="${esc(String(c.distancia_km ?? '').replace('.', ','))}"></div>
        <div><label for="c-desn">Desnivel + (m)</label><input id="c-desn" inputmode="numeric" value="${esc(c.desnivel_m ?? '')}"></div>
        <div><label for="c-lim">Límite (horas)</label><input id="c-lim" inputmode="decimal" value="${esc(String(c.limite_h ?? '').replace('.', ','))}"></div></div>
      <p class="sub" style="margin-top:6px">Se guardan con el botón «Guardar» de abajo.</p>
      <h3>Día de la carrera</h3>
      <div class="botones"><button class="btn t" type="button" id="c-empezar">Empezar a seguir ahora</button>
        <button class="btn t" type="button" id="c-terminar">Dar por terminada</button><button class="btn t" type="button" id="c-cero">Dejar a cero</button></div>
      <p class="sub" style="margin-top:6px">Con la app de Android la carrera empieza y termina sola; esto es por si hace falta a mano.</p>
      <h3>Resultado</h3>
      <div class="botones"><button class="btn t" type="button" id="c-fit-b">Subir el FIT o GPX del reloj</button><button class="btn t" type="button" id="c-archivar">Archivar en «Carreras»</button></div>
      <h3>Móvil y avisos</h3>
      <div class="botones"><button class="btn t" type="button" id="c-rotar">Identificador nuevo</button><button class="btn t" type="button" id="c-avisos">Rehacer los avisos</button></div>
      <input type="file" id="c-foto" accept="image/*" hidden><input type="file" id="c-fit" accept=".fit,.gpx,application/octet-stream" hidden>
    </details>
    <div class="pie" id="c-pie"><span role="status"></span><button class="btn p" type="button" id="c-guardar">Guardar</button></div>`;
  for (const [id, v] of Object.entries(BORRADOR)) if ($(id)) $(id).value = v;
  if (verResultado) { verResultado = false; $('c-mas').open = true; $('c-fit-b').scrollIntoView({ block: 'center' }); }
  pintarAvit();
  $('c-volver').onclick = () => { if (sinGuardar() && !confirm('Hay cambios sin guardar. ¿Salir sin guardarlos?')) return; olvidar(); vistaCarrera = 'lista'; pintarListaCarreras(); window.scrollTo(0, 0); };
  masOpciones();
  $('c-movil').onclick = () => abrirMovil();
  $('c-compartir').onclick = e => compartir(e.currentTarget);
  $('c-gpx').onclick = () => $('gpx').click();
  $('c-anadir').onclick = () => { $('c-nuevo').hidden = false; $('c-anadir').hidden = true; $('n-nombre').focus(); };
  $('n-add').onclick = () => {
    const n = $('n-nombre').value.trim(), k = parseFloat($('n-km').value.replace(',', '.'));
    if (!n || !(k >= 0)) { toast('Pon el nombre y el km', true); return; }
    const meta = parseFloat($('c-dist').value.replace(',', '.')); if (meta && k > meta) { toast('El km ' + km(k) + ' queda más allá de la meta (' + km(meta) + ' km)', true); $('n-km').focus(); return; }
    AVIT.push({ name: n, km: k }); AVIT.sort((a, b) => a.km - b.km);
    $('n-nombre').value = ''; $('n-km').value = ''; $('c-nuevo').hidden = true; $('c-anadir').hidden = false; avitTocado = true;
    pintarAvit(); toast('Añadido: pulsa «Guardar» para que quede');
  };
  $('c-guardar').onclick = e => ocupado(e.currentTarget, async () => {
    // un avituallamiento escrito y sin «Añadir» se perdía en silencio
    if ($('n-nombre').value.trim() || $('n-km').value.trim()) { $('n-add').onclick(); if ($('n-nombre').value.trim() || $('n-km').value.trim()) throw new Error('Al avituallamiento le falta el nombre o el km'); }
    const c2 = { ...(CFG.carrera || {}), nombre: $('c-nombre').value.trim(), lugar: $('c-lugar').value.trim(), fecha: $('c-fecha').value, hora_salida: $('c-hora').value,
      corredor: { ...((CFG.carrera || {}).corredor || {}), nombre: $('c-corredor').value.trim(), dorsal: $('c-dorsal').value.trim(), club: $('c-club').value.trim(), categoria: $('c-cat').value.trim() } };
    const dist = numero($('c-dist').value), desn = numero($('c-desn').value, true), lim = numero($('c-lim').value);
    Object.assign(c2, { distancia_km: dist, desnivel_m: desn, limite_h: lim });
    const previa = CFG.carrera || {};
    if (c2.fecha !== previa.fecha && (CFG.preparacion || {}).resultado_pendiente && !confirm('El resultado de «' + (previa.nombre || 'la carrera anterior') + '» está sin archivar. Si cambias el día, no saldrá en «Carreras».\n\n¿Cambiarlo igualmente?')) return;
    const g = await api({ action: 'guardar_carrera', carrera: c2 });
    await api({ action: 'guardar_avituallamientos', avituallamientos: AVIT });
    olvidar(); toast(g.anterior_cerrada ? 'Guardado. El directo de la carrera anterior se ha cerrado.' : 'Guardado'); await cargarCarrera(); cargar();
  });
}
// ---------- «Más» de una carrera (antes en el panel antiguo) ----------
async function subir(url, tipo, cuerpo) {
  const r = await fetch(url, { method: 'POST', headers: { 'Content-Type': tipo }, body: cuerpo }).catch(() => { throw new Error('Sin conexión. Prueba otra vez.'); });
  if (r.status === 403) { fuera(); location.replace('/mis-rutas.html?volver=hoy'); throw new Error('Tu sesión ha caducado'); }
  const d = await window.leer(r);
  if (!r.ok) throw new Error(d.error || 'No se pudo subir');
  return d;
}
function masOpciones() {
  const pide = (texto, b, cuerpo, hecho) => ocupado(b, async () => { if (!confirm(texto)) return; await api(cuerpo); toast(hecho); await cargarCarrera(); cargar(); });
  const guardado = () => { if (sinGuardar()) toast('Pulsa antes «Guardar»: hay cambios sin guardar', true); return !sinGuardar(); };      // se archivaba con los datos de antes
  $('c-foto-b').onclick = () => $('c-foto').click();
  // la foto se recorta cuadrada y se reduce a 256 px en el navegador: al servidor llega un PNG pequeño, sin los datos de la cámara
  $('c-foto').onchange = () => {
    const f = $('c-foto').files[0]; if (!f) return;
    const img = new Image();
    img.onload = () => {
      const lado = Math.min(img.width, img.height), cv = document.createElement('canvas'); cv.width = cv.height = 256;
      cv.getContext('2d').drawImage(img, (img.width - lado) / 2, (img.height - lado) / 2, lado, lado, 0, 0, 256, 256);
      URL.revokeObjectURL(img.src);
      cv.toBlob(bl => ocupado($('c-foto-b'), async () => { await subir('/api/avatar', 'image/png', bl); toast('Foto cambiada'); await cargarCarrera(); }), 'image/png');
    };
    img.onerror = () => toast('No se pudo abrir esa imagen', true);
    img.src = URL.createObjectURL(f); $('c-foto').value = '';
  };
  $('c-empezar').onclick = e => guardado() && pide('¿Empezar la carrera ahora?\n\nLa web seguirá el GPS de tu móvil y el crono contará desde la hora de salida. Borra los datos de la carrera anterior.', e.currentTarget, { action: 'empezar', hora_salida: $('c-hora').value }, 'Carrera en marcha');
  $('c-terminar').onclick = e => {
    // la hora de verdad, no la de pulsar el botón: con el móvil muerto en el km 18 sumaba dos horas
    const L = (ultimo && ultimo.live) || {}, propuesta = hhmm(L.finished_at || (L.gps_t ? L.gps_t * 1000 : Date.now()));
    const h = prompt('¿A qué hora llegaste a meta?\n\nLa web pasará a «En meta» con esa hora.', propuesta); if (h === null) return;
    if (!/^\d{1,2}:\d{2}$/.test(h.trim())) { toast('Pon la hora así: 12:35', true); return; }
    // si es la propuesta va con sus segundos (la que apuntó el GPS)
    ocupado(e.currentTarget, async () => { await api({ action: 'stop', hora_llegada: L.finished_at && h.trim() === propuesta ? '' : h.trim() }); toast('Carrera terminada'); await cargarCarrera(); cargar(); });
  };
  $('c-cero').onclick = e => pide('¿Dejar TODO a cero?\n\nSe borran la hora de inicio y los datos del directo.', e.currentTarget, { action: 'reset' }, 'Puesta a cero');
  $('c-archivar').onclick = e => guardado() && pide('¿Archivar la carrera en «Carreras»?\n\nHace falta haber subido antes el resultado.', e.currentTarget, { action: 'archivar' }, 'Archivada en «Carreras»');
  $('c-rotar').onclick = e => pide('¿Identificador nuevo?\n\nTendrás que volver a escanear el código en el móvil.', e.currentTarget, { action: 'rotar_gps' }, 'Identificador nuevo: vuelve a conectar el móvil');
  $('c-avisos').onclick = e => guardado() && pide('¿Rehacer los avisos a partir de la ruta?', e.currentTarget, { action: 'generar_avisos' }, 'Avisos rehechos');
  $('c-fit-b').onclick = () => $('c-fit').click();
  $('c-fit').onchange = () => {
    const f = $('c-fit').files[0]; if (!f) return;
    ocupado($('c-fit-b'), async () => {
      const d = await subir('/api/fit', 'application/octet-stream', f);
      toast('Resultado listo: ' + hm(d.resultado.tiempo_oficial_s) + ' · ' + km(d.resultado.distancia_km) + ' km. Ahora puedes archivarla.');
      verResultado = true; await cargarCarrera(); cargar();      // la ficha no sabía que ya hay resultado: cambiar el día no avisaba de que se quedaba sin archivar
    });
    $('c-fit').value = '';
  };
}

function pintarAvit() {
  const c = $('c-avit'); c.textContent = ''; avisarSinGuardar();
  if (!AVIT.length) { const p = document.createElement('p'); p.className = 'sub'; p.textContent = 'Ninguno. Son opcionales.'; c.append(p); return; }
  AVIT.forEach((a, i) => {
    const f = document.createElement('div'); f.className = 'fila';
    const k = document.createElement('span'); k.className = 'km'; k.textContent = 'km ' + km(a.km);
    const n = document.createElement('div'); const b = document.createElement('b'); b.textContent = a.name; n.append(b);
    if (a.principal || a.taller) { const s = document.createElement('small'); s.textContent = a.principal ? ' · principal' : ' · asistencia mecánica'; n.append(s); }
    const q = document.createElement('button'); q.type = 'button'; q.className = 'quitar'; q.textContent = 'Quitar';
    q.onclick = () => { AVIT.splice(i, 1); avitTocado = true; pintarAvit(); toast('Quitado: pulsa «Guardar» para que quede'); };
    f.append(k, n, q); c.append(f);
  });
}
$('gpx').addEventListener('change', async () => {
  const f = $('gpx').files[0]; if (!f) return;
  if (f.size > 20e6) { $('gpx').value = ''; toast('El GPX tiene que pesar menos de 20 MB', true); return; }
  await ocupado($('c-gpx'), async () => {
    const d = await subir('/api/gpx', 'application/gpx+xml', f);
    toast('Ruta lista: ' + km(d.resumen.distancia_km) + ' km' + (d.resumen.desnivel_m ? ' · +' + miles(d.resumen.desnivel_m) + ' m' : ' · sin altitud'));
    if (d.avituallamientos_fuera) alert('Se han quitado ' + d.avituallamientos_fuera + ' avituallamientos que quedaban más allá de la meta de esta ruta.' + (d.avituallamientos ? ' Revisa los demás.' : ''));
    else if (d.avituallamientos) toast('Ruta lista. Revisa los avituallamientos: eran de la ruta anterior');
    if (avitTocado) AVIT = AVIT.filter(a => a.km <= d.resumen.distancia_km);      // los que quitó el servidor no pueden volver al guardar
    delete BORRADOR['c-dist']; delete BORRADOR['c-desn'];        // las cifras buenas son las del GPX nuevo
    RUTA = null; cargarRuta(); await cargarCarrera(); cargar();
  });
  $('gpx').value = '';
});

// ---------- RUTAS E INVITADOS ----------
const rutasViejas = () => $('marco-rutas').removeAttribute('src');      // se subió una desde «Nueva carrera»: que la pestaña la enseñe
function cargarRutas() {
  const f = $('marco-rutas'); if (!f.getAttribute('src')) f.src = '/mis-rutas.html?embebido=1';
}
async function cargarInvitados() {
  try { const d = await api({ action: 'rutas_todas' }); pintarInvitados(d.invitados || []); pintarSuyo(d); } catch (e) { $('inv-lista').textContent = e.message; }
}
window.addEventListener('message', e => { if (e.origin !== location.origin || !e.data) return;
  if (e.data.altoRutas) $('marco-rutas').style.height = Math.max(300, e.data.altoRutas) + 'px';
  if (e.data.carreraCreada) { vistaCarrera = 'lista'; location.hash = 'carrera'; toast('Carrera creada. Ahora conecta el móvil.'); }
});
function pintarInvitados(lista) {
  const c = $('inv-lista'); c.textContent = '';
  if (!lista.length) { const p = document.createElement('p'); p.className = 'sub'; p.textContent = 'Aún no hay invitados.'; c.append(p); return; }
  for (const g of lista) {
    const f = document.createElement('div'); f.className = 'fila';
    const t = document.createElement('div'); const n = document.createElement('b'); n.textContent = g.usuario;
    const s = document.createElement('small'); s.textContent = ' · ' + (g.sin_caducidad ? 'sin caducidad' : (g.activo ? 'hasta el ' : 'caducó el ') + fechaEs(g.caduca)) + ' · ' + g.rutas + (g.rutas === 1 ? ' ruta' : ' rutas');
    t.append(n, s); f.append(t);
    const bot = (txt, fn) => { const b = document.createElement('button'); b.type = 'button'; b.className = 'btn t'; b.textContent = txt; b.onclick = () => ocupado(b, fn); f.append(b); };
    if (!g.sin_caducidad) bot('+30 días', async () => { const d = await api({ action: 'invitado_renovar', usuario: g.usuario, dias: 30 }); pintarInvitados(d.invitados); toast('Vale hasta el ' + fechaEs(d.caduca)); });
    bot('Código nuevo', async () => { if (!confirm('¿Código nuevo para ' + g.usuario + '? El anterior deja de valer.')) return; const d = await api({ action: 'invitado_codigo', usuario: g.usuario }); pintarInvitados(d.invitados); enseñarCodigo(d.usuario, d.codigo, g.sin_caducidad ? '' : g.caduca); });
    const q = document.createElement('button'); q.type = 'button'; q.className = 'quitar'; q.textContent = 'Quitar';
    q.onclick = () => ocupado(q, async () => { if (!confirm('¿Quitar a ' + g.usuario + ' y borrar sus rutas?')) return; const d = await api({ action: 'invitado_borrar', usuario: g.usuario }); pintarInvitados(d.invitados); pintarSuyo(d); toast('Quitado'); });
    f.append(q); c.append(f);
  }
}
// lo que los invitados tienen a la vista de todos: rutas publicadas y carreras en directo, con cómo quitarlo
function pintarSuyo(d) {
  const c = $('inv-suyo'); c.textContent = '';
  const fila = (titulo, sub, href, txt, pregunta, cuerpo) => {
    const f = document.createElement('div'); f.className = 'fila';
    const t = document.createElement('div'), n = document.createElement('a'), s = document.createElement('small');
    n.textContent = titulo; n.href = href; n.style.fontWeight = '700'; s.textContent = ' · ' + sub; t.append(n, s);
    const q = document.createElement('button'); q.type = 'button'; q.className = 'quitar'; q.textContent = txt;
    q.onclick = () => ocupado(q, async () => { if (!confirm(pregunta)) return; pintarSuyo(await api(cuerpo)); toast('Hecho'); });
    f.append(t, q); c.append(f);
  };
  (d.rutas || []).filter(r => r.publica && r.usuario !== 'dueno').forEach(r => fila(r.nombre, 'ruta de ' + r.usuario, '/r/' + encodeURIComponent(r.id), 'Despublicar',
    '¿Quitar «' + r.nombre + '» de la web? ' + r.usuario + ' la sigue teniendo en sus rutas.', { action: 'ruta_moderar', usuario: r.usuario, id: r.id, accion: 'despublicar' }));
  (d.directos || []).filter(r => r.creador !== 'dueno').forEach(r => fila(r.nombre, 'directo del ' + fechaEs(r.fecha) + (r.creador ? ', de ' + r.creador : ''), '/d/' + encodeURIComponent(r.id), 'Borrar',
    '¿Borrar «' + r.nombre + '»? Se borra para todos los apuntados y no se puede deshacer.', { action: 'directo_borrar', id: r.id }));
  $('inv-suyo-caja').hidden = !c.childElementCount;
}
function enseñarCodigo(usuario, codigo, caduca) {
  $('inv-c-usuario').textContent = usuario; $('inv-c-codigo').textContent = codigo; $('inv-codigo').hidden = false;
  $('inv-copiar').onclick = async () => {
    const texto = 'Entra en ' + location.origin + '/mis-rutas.html con el usuario ' + usuario + ' y el código ' + codigo + (caduca ? ' (vale hasta el ' + fechaEs(caduca) + ')' : '') + '.';
    try { await navigator.clipboard.writeText(texto); toast('Copiado: pégalo en un mensaje'); } catch (e) { toast(texto); }
  };
}
$('inv-anadir').onclick = () => { $('inv-nuevo').hidden = false; $('inv-anadir').hidden = true; $('inv-usuario').focus(); };
$('inv-crear').onclick = e => ocupado(e.currentTarget, async () => {
  const usuario = $('inv-usuario').value.trim().toLowerCase(); if (!usuario) { toast('Pon un usuario', true); return; }
  const d = await api({ action: 'invitado_crear', usuario, dias: 30 });
  $('inv-usuario').value = ''; $('inv-nuevo').hidden = true; $('inv-anadir').hidden = false;
  pintarInvitados(d.invitados); const g = d.invitados.find(x => x.usuario === d.usuario); enseñarCodigo(d.usuario, d.codigo, g && g.caduca);
});

// ---------- SEGURIDAD: verificación en dos pasos, últimos accesos y cerrar las demás sesiones ----------
async function cargarSeguridad() { try { pintarSeguridad(await api({ action: 'seguridad' })); } catch (e) { $('seg-estado').textContent = e.message; } }
function pintarSeguridad(d) {
  $('seg-estado').textContent = d.dos_pasos ? 'Activada. Te quedan ' + d.quedan_reserva + (d.quedan_reserva === 1 ? ' código' : ' códigos') + ' de reserva.'
    : 'Desactivada. Con ella, aunque alguien sepa tu clave no puede entrar: hace falta también el código de tu móvil.';
  $('seg-activar').hidden = d.dos_pasos; $('seg-quitar').hidden = !d.dos_pasos;
  $('seg-qr-caja').hidden = true;
  if (!d.reserva) $('seg-reserva-caja').hidden = true;
  const c = $('seg-accesos'); c.textContent = '';
  if (!d.accesos.length) { const p = document.createElement('p'); p.className = 'sub'; p.textContent = 'Aún no hay ninguno apuntado.'; c.append(p); }
  for (const a of d.accesos) {
    const f = document.createElement('div'); f.className = 'fila';
    const t = document.createElement('div'), b = document.createElement('b'), s = document.createElement('small');
    b.textContent = a.ok ? 'Entró' : 'Intento fallido'; if (!a.ok) b.style.color = 'var(--aviso)';
    const f0 = new Date(typeof a.t === 'number' ? a.t * 1000 : a.t);
    s.textContent = ' · ' + f0.toLocaleString('es-ES', { day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit', timeZone: 'Europe/Madrid' }) + ' · ' + [a.nav, a.ip].filter(Boolean).join(' · ');
    t.append(b, s); f.append(t); c.append(f);
  }
}
$('seg-activar').onsubmit = e => { e.preventDefault(); ocupado(e.submitter, async () => {
  const d = await api({ action: 'dos_pasos_preparar', clave: $('seg-clave').value });
  $('seg-clave').value = '';
  const q = qrcode(0, 'M'); q.addData(d.url); q.make();
  $('seg-qr').innerHTML = q.createSvgTag({ cellSize: 4, margin: 2, scalable: true });
  $('seg-secreto').textContent = d.secreto.match(/.{1,4}/g).join(' ');
  $('seg-activar').hidden = true; $('seg-qr-caja').hidden = false; $('seg-codigo').focus();
}); };
$('seg-confirmar').onsubmit = e => { e.preventDefault(); ocupado(e.submitter, async () => {
  const d = await api({ action: 'dos_pasos_activar', codigo: $('seg-codigo').value.trim() });
  $('seg-codigo').value = ''; $('seg-qr').textContent = ''; $('seg-secreto').textContent = '';
  pintarSeguridad(d); $('seg-reserva').textContent = d.reserva.join('\n'); $('seg-reserva-caja').hidden = false; toast('Activada');
}); };
$('seg-copiar').onclick = async () => { try { await navigator.clipboard.writeText($('seg-reserva').textContent); toast('Copiados'); } catch (e) { toast('No se pudo copiar: apúntalos', true); } };
$('seg-quitar').onsubmit = e => { e.preventDefault(); ocupado(e.submitter, async () => {
  const d = await api({ action: 'dos_pasos_quitar', codigo: $('seg-codigo-q').value.trim() });
  $('seg-codigo-q').value = ''; pintarSeguridad(d); toast('Desactivada');
}); };
$('seg-cerrar').onclick = e => ocupado(e.currentTarget, async () => {
  if (!confirm('¿Cerrar todas las sesiones?\n\nEste equipo sigue dentro. En los demás (y los invitados) habrá que volver a entrar.')) return;
  pintarSeguridad(await api({ action: 'cerrar_sesiones' })); toast('Cerradas');
});

// ---------- datos (cada 8 s; sin red, lo último guardado) ----------
let temporizador = 0, turnoCarga = 0;
async function cargar() {
  clearTimeout(temporizador);
  if (document.hidden && ultimo) { temporizador = setTimeout(cargar, 30000); return; }      // nadie la mira: al volver a ella se pide al momento
  const yo = ++turnoCarga;      // «Terminar» o «Guardar» piden otra a la vez: la contestación vieja no puede pisar a la nueva
  try {
    const r = await fetch('/api/live', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ action: 'gps_info' }), signal: AbortSignal.timeout ? AbortSignal.timeout(8000) : undefined });
    if (r.status === 403) { fuera(); location.replace('/mis-rutas.html?volver=hoy'); return; }
    if (!r.ok) throw new Error(r.status);
    const d = await r.json(); if (yo !== turnoCarga) return;
    ultimo = d; ultimo.guardado = Date.now(); sinRed = false;
    try { localStorage.setItem(K, JSON.stringify({ ...ultimo, gps_id: undefined }));       /* el identificador del móvil es secreto: no se deja escrito */ } catch (e) { /* sin almacenamiento: se enseña igual */ }
  } catch (e) {
    if (yo !== turnoCarga) return;
    sinRed = true;
    if (!ultimo) { try { ultimo = JSON.parse(localStorage.getItem(K)); } catch (x) { /* nada guardado */ } }
  }
  const enHoy = !$('sec-hoy').hidden && !$('dlg-movil').open;
  if (ultimo && enHoy) pintarHoy(ultimo);
  else if (!ultimo && enHoy) ponerHoy('<div class="aviso"><b>Sin conexión</b>Aún no hay nada guardado en este móvil. Vuelve a abrir esta página con red.</div>');
  temporizador = setTimeout(cargar, sinRed ? 15000 : 8000);
}
// al volver la red o desbloquear el móvil, lo de ahora sin esperar al turno
addEventListener('online', () => cargar());
document.addEventListener('visibilitychange', () => { if (!document.hidden && !(ultimo && Date.now() - ultimo.guardado < 5000)) cargar(); });
function cargarRuta() { fetch('/route.geojson?_=' + Date.now()).then(r => r.json()).then(g => { RUTA = g.features[0].geometry.coordinates; if (ultimo && !$('sec-hoy').hidden) pintarHoy(ultimo); }).catch(() => {}); }
$('salir').addEventListener('click', () => { if (sinGuardar() && !confirm('Hay cambios sin guardar. ¿Salir?')) return; window.cerrarSesion('/api/logout').then(() => { olvidar(); location.replace('/'); }, e => toast(e.message, true)); });
if ('serviceWorker' in navigator) navigator.serviceWorker.register('/sw.js').catch(() => {});
// lo que estaba a medio escribir cuando caducó la sesión
try {
  const g = JSON.parse(sessionStorage.getItem('hoy.borrador')); sessionStorage.removeItem('hoy.borrador');
  if (g) { BORRADOR = g.b; if (g.a) { AVIT = g.a; avitTocado = true; } vistaCarrera = 'detalle'; location.hash = 'carrera'; toast('Sesión renovada. Lo que habías escrito sigue aquí: pulsa «Guardar».'); }
} catch (e) { /* nada a medias */ }
cargarRuta(); ver(); cargar();
