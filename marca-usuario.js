// Arriba del todo sale el usuario de quien ha entrado (los invitados) o «Mi panel» (el dueño con sesión).
// Se llama sola al cargar y la puede volver a llamar la página tras entrar (window.marcaUsuario). Texto con textContent.
'use strict';
// Al cerrar la sesión se borra de este navegador lo de esa cuenta (identificadores de sus carreras, su nombre, lo último del panel).
// Lo de quien se apuntó sin cuenta con un enlace (.anonimo) se queda: es lo único que tiene para volver a su carrera.
window.limpiarCuenta = function () {
  try {
    for (const k of Object.keys(localStorage)) {
      const m = /^directo\.([0-9a-f]{10})$/.exec(k);
      if (!m || localStorage.getItem(k + '.anonimo')) continue;
      localStorage.removeItem('avisos_subidas.' + localStorage.getItem(k)); localStorage.removeItem(k); localStorage.removeItem(k + '.cuenta');
    }
    localStorage.removeItem('nombre_carrera'); localStorage.removeItem('hoy.ultimo');
  } catch (e) { /* sin almacenamiento */ }
};
// y en el servidor, los avisos de subidas de esas carreras en este móvil: seguían llegando sin sesión y ya no había botón para quitarlos
window.quitarAvisosCuenta = async function () {
  try {
    const idents = Object.keys(localStorage).filter(k => /^directo\.[0-9a-f]{10}$/.test(k) && !localStorage.getItem(k + '.anonimo')).map(k => localStorage.getItem(k)).filter(i => localStorage.getItem('avisos_subidas.' + i));
    if (!idents.length) return;
    const reg = await navigator.serviceWorker.getRegistration('/avisos/'), sub = reg && await reg.pushManager.getSubscription();
    if (sub) await Promise.all(idents.map(ident => fetch('/api/push/mio/baja', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ ident, endpoint: sub.endpoint }) })));
  } catch (e) { /* sin red: la sesión se cierra igual */ }
};
// Leer lo que contesta la web. Si no es nuestro (la página de entrada de una wifi, un aviso del túnel) es un fallo: se daba por
// bueno y decía «Guardado» sin haber guardado nada
window.leer = r => r.json().catch(() => { if (r.ok) throw new Error('No se pudo: la web no contesta bien. Prueba otra vez.'); return {}; });
// La cookie solo la puede quitar el servidor: sin red no se finge que se ha salido (en un móvil prestado, el siguiente entraba)
window.cerrarSesion = async function (url) {
  let r = null;
  try { r = await fetch(url, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: '{}' }); } catch (e) { /* sin red */ }
  if (!r || (!r.ok && r.status !== 403)) throw new Error('Sin conexión: la sesión sigue abierta. Prueba otra vez con red.');
  if (r.ok) await window.leer(r);
  await Promise.race([window.quitarAvisosCuenta(), new Promise(ok => setTimeout(ok, 4000))]);
  window.limpiarCuenta();
};
// Compartir: el menú del móvil; si no hay, se copia; y si tampoco se puede, se enseña para copiarlo a mano
window.compartirEnlace = async function (titulo, url, b, hecho) {
  if (navigator.share) { try { await navigator.share({ title: titulo, url }); return; } catch (e) { if (e.name === 'AbortError') return; } }
  try {
    await navigator.clipboard.writeText(url);
    if (typeof hecho === 'function') return hecho();
    const antes = b.dataset.antes || b.textContent; b.dataset.antes = antes;      // con dos toques seguidos se quedaba en «Enlace copiado»
    b.textContent = hecho || 'Enlace copiado'; setTimeout(() => { b.textContent = antes; delete b.dataset.antes; }, 2500);
  } catch (e) { prompt('Copia este enlace:', url); }
};
// Los nombres de una carrera de varios: con treinta apuntados era un muro de texto
window.nombres = l => l.length > 5 ? l.slice(0, 4).join(', ') + ' y ' + (l.length - 4) + ' más' : l.join(', ');
// Hora a la que se espera a alguien; si es otro día lo dice: en un ultra, «13:59» parecía dentro de un rato y era mañana
// lo que falta para la salida, igual en todas las páginas: desde dos días, los del calendario (del 27 por la noche al 30 son 3)
window.cuantoFalta = ms => {
  const m = Math.floor(ms / 60000), d = Math.floor(m / 1440), h = Math.floor(m % 1440 / 60), mi = m % 60;
  const dia = t => Date.parse(new Date(t).toLocaleDateString('sv-SE', { timeZone: 'Europe/Madrid' })), ya = Date.now();
  return d > 1 ? (dia(ya + ms) - dia(ya)) / 86400000 + ' días' : d ? '1 día' + (h ? ' y ' + h + ' h' : '') : h ? h + ' h' + (mi ? ' ' + mi + ' min' : '') : Math.max(1, mi) + ' min';
};
window.faltan = ms => { const c = window.cuantoFalta(ms); return (/^1 \S+$/.test(c) ? 'Falta ' : 'Faltan ') + c; };
window.horaPrevista = (t, ahora, zona = 'Europe/Madrid') => {
  const con = (ms, o) => new Date(ms).toLocaleString('es-ES', { ...o, timeZone: zona }), dia = { year: 'numeric', month: 'numeric', day: 'numeric' };
  return con(t, { hour: '2-digit', minute: '2-digit' }) + (con(t, dia) === con(ahora, dia) ? '' : ' (' + con(t, { weekday: 'short' }).replace('.', '') + ')');
};
// ¿Este navegador sigue pudiendo recibir avisos? (se quita el permiso en los ajustes y el botón seguía diciendo «activados»)
window.avisosVivos = async function () {
  try {
    if (!('Notification' in window) || Notification.permission !== 'granted') return false;
    const reg = await navigator.serviceWorker.getRegistration('/avisos/');
    return !!(reg && await reg.pushManager.getSubscription());
  } catch (e) { return false; }
};
// Buscar en una lista larga (carreras, rutas): por el principio de las palabras, sin tildes ni mayúsculas y sin contar los botones. Con pocas no sale: estorba.
// «filas» es el selector de lo que se enseña u oculta; «que», cómo se llaman. Lo escrito se guarda si la lista se vuelve a pintar.
const buscado = {}, llano = s => ' ' + s.toLowerCase().normalize('NFD').replace(/[\u0300-\u036f]/g, '').replace(/[^a-z0-9]+/g, ' ');
const textoDe = f => { const w = document.createTreeWalker(f, NodeFilter.SHOW_TEXT); let s = ''; while (w.nextNode()) if (!w.currentNode.parentElement.closest('.hero-botones, .acciones, button, .btn')) s += ' ' + w.currentNode.data; return llano(s); };
window.buscador = function (cont, filas, que, minimo = 6) {
  const F = [...cont.querySelectorAll(filas)];
  if (F.length < minimo) return;
  const caja = document.createElement('div'), l = document.createElement('label'), t = document.createElement('span'), q = document.createElement('input'), n = document.createElement('p');
  caja.className = 'filtro'; t.textContent = 'Buscar ' + que; q.type = 'search'; q.autocomplete = 'off'; q.spellcheck = false; q.enterKeyHint = 'search';
  n.className = 'filtro-n'; n.setAttribute('role', 'status'); l.append(t, q); caja.append(l, n);
  const tit = cont.querySelector(':scope > h2:not(.sec-tit)'); if (tit) tit.after(caja); else cont.prepend(caja);
  const textos = F.map(textoDe), titulos = [...cont.querySelectorAll('.sec-tit')];
  const pinta = () => {
    const p = llano(q.value).split(' ').filter(Boolean); buscado[que] = q.value;
    let hay = 0; F.forEach((f, i) => { const si = p.every(x => textos[i].includes(' ' + x)); f.classList.toggle('filtro-fuera', !si); hay += si; });
    titulos.forEach(x => x.classList.toggle('filtro-fuera', p.length > 0));
    n.textContent = !p.length ? '' : hay ? hay + ' de ' + F.length : 'Nada con «' + q.value.trim() + '»';
  };
  q.value = buscado[que] || ''; q.addEventListener('input', pinta); if (q.value) pinta();
};
document.querySelectorAll('[data-buscar]').forEach(c => window.buscador(c, 'article', c.dataset.buscar));

// Con el teclado o un lector de pantalla: lo primero de cada página es saltarse el menú
(function () {
  const m = document.querySelector('main'); if (!m || window.parent !== window) return;
  const a = document.createElement('a'); a.className = 'salto'; a.href = '#'; a.textContent = 'Saltar al contenido';
  a.addEventListener('click', e => { e.preventDefault(); m.tabIndex = -1; m.focus(); }); document.body.prepend(a);
})();

window.marcaUsuario = function () {
  fetch('/api/invitado/yo', { credentials: 'same-origin' }).then(r => r.ok ? r.json() : {}).then(d => {
    const entrar = document.querySelector('.cuenta a[href="/mis-rutas.html"], .cd-entrar-w a[href="/mis-rutas.html"]');
    if (d && d.dueno) {                     // el dueño: «Mi panel» (sus rutas están dentro del panel)
      if (entrar) {
        const aqui = location.pathname;
        const a = document.createElement('a');
        if (aqui === '/hoy.html' || aqui === '/admin.html') {                  // ya en el panel: lo que toca es poder salir
          a.textContent = 'Cerrar sesión'; a.href = '/';
          a.addEventListener('click', e => { e.preventDefault(); window.cerrarSesion('/api/logout').then(() => location.replace('/'), x => alert(x.message)); });
        } else {
          a.textContent = 'Mi panel'; a.href = '/hoy.html';
          // punto rojo si falta algo para la próxima carrera (lo mismo que cuenta «Hoy»)
          fetch('/api/live', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ action: 'gps_info' }) })
            .then(r => r.ok ? r.json() : null).then(g => {
              const P = g && g.preparacion, L = (g && g.live) || {};
              if (!P || L.started_at || P.archivada) return;
              const falta = !(P.nombre && P.fecha && P.hora_salida) || !P.ruta_km || (P.ruta_km && !P.avisos && !P.sin_altitud) || !P.id_largo || !(L.gps_t || P.app_at || L.igpsport_at) || P.resultado_pendiente;
              if (!falta) return;
              const d = document.createElement('span'); d.title = 'Falta algo por preparar'; d.setAttribute('role', 'img'); d.setAttribute('aria-label', d.title);
              d.style.cssText = 'display:inline-block;width:8px;height:8px;border-radius:50%;background:#ff5a4e;margin-left:6px;vertical-align:2px';
              a.append(d);
            }).catch(() => {});
        }
        entrar.replaceWith(a);
      }
      return;
    }
    if (!d || !d.usuario) return;
    const donde = entrar || document.querySelector('.marca, .marca-cartel');
    if (donde) { donde.textContent = d.usuario; donde.href = '/mis-rutas.html'; donde.title = 'Tu perfil: Mis carreras'; }
  }).catch(() => {});
};
window.marcaUsuario();

// ● EN DIRECTO junto a la cuenta, arriba, en TODAS las páginas mientras la carrera está en marcha (lo dice el servidor: salida
// dada, sin meta y dentro de su límite). Lleva al directo («/» redirige a él).
(function () {
  fetch('/live.json?_=' + Math.floor(Date.now() / 30000), { cache: 'no-store' }).then(r => r.ok ? r.json() : null).then(L => {
    if (!L || !(L.en_marcha || L.directo) || (document.getElementById('map3d') && !document.querySelector('meta[name="archivo"]')) || (L.directo && location.pathname.startsWith('/d/'))) return;      // en el propio directo sobra
    document.querySelectorAll('.cuenta, .cd-nav, .cab .der').forEach(nav => {
      if (nav.querySelector('.en-directo')) return;
      const a = document.createElement('a'); a.className = 'en-directo'; a.href = L.en_marcha ? '/' : L.directo;
      const i = document.createElement('i'); a.append(i, 'En directo'); nav.prepend(a);
    });
  }).catch(() => {});
})();

// «Añádela a tu pantalla de inicio»: en el móvil, en las páginas de seguir una carrera (con mapa), una sola vez.
// Android: botón «Instalar» (el aviso del navegador). iPhone: cómo hacerlo con «Compartir». Se cierra con ×.
(function () {
  let guardado = null; try { guardado = localStorage.getItem('instalar.visto'); } catch (e) { /* da igual */ }
  const enApp = matchMedia('(display-mode: standalone)').matches || navigator.standalone;
  if (guardado || enApp || !matchMedia('(max-width: 899px)').matches || !document.querySelector('#mapa, #map3d')) return;
  const ios = /iPhone|iPad|iPod/.test(navigator.userAgent);
  let aviso = null;
  const cerrar = () => { if (aviso) aviso.remove(); try { localStorage.setItem('instalar.visto', '1'); } catch (e) { /* da igual */ } };
  const poner = (texto, boton) => {
    if (aviso) return;
    aviso = document.createElement('div'); aviso.setAttribute('role', 'status');
    aviso.style.cssText = 'position:fixed;left:12px;right:12px;bottom:calc(12px + var(--alto-menu,0px) + env(safe-area-inset-bottom));z-index:50;display:flex;align-items:center;gap:12px;padding:12px 14px;border-radius:14px;background:#1f2622;color:#eef1ea;font:600 .92rem/1.35 system-ui,sans-serif;box-shadow:0 8px 24px rgba(0,0,0,.45)';
    const t = document.createElement('span'); t.style.flex = '1'; t.textContent = texto; aviso.append(t);
    if (boton) { const b = document.createElement('button'); b.type = 'button'; b.textContent = 'Instalar'; b.style.cssText = 'border:0;border-radius:10px;padding:9px 14px;background:#d9f24a;color:#0e1110;font:800 .9rem system-ui,sans-serif'; b.onclick = boton; aviso.append(b); }
    const x = document.createElement('button'); x.type = 'button'; x.textContent = '×'; x.setAttribute('aria-label', 'Cerrar');
    x.style.cssText = 'border:0;background:none;color:#9aa596;font:400 1.6rem/1 system-ui;padding:0 4px'; x.onclick = cerrar; aviso.append(x);
    document.body.append(aviso);
    setTimeout(cerrar, 10000); // si no lo tocan, se va solo: no tapa el mapa
  };
  if (ios) setTimeout(() => poner('Ponla en tu iPhone: toca Compartir y «Añadir a pantalla de inicio».'), 4000);
  else window.addEventListener('beforeinstallprompt', e => { e.preventDefault(); poner('Ponla en tu móvil para seguir la carrera con un toque.', () => { e.prompt(); cerrar(); }); });
})();

// el recorrido en pequeño, para las listas: puntos [lon, lat]
window.trazaSvg = function (puntos) {
  const ns = 'http://www.w3.org/2000/svg';
  const svg = document.createElementNS(ns, 'svg'); svg.setAttribute('viewBox', '0 0 100 70'); svg.setAttribute('aria-hidden', 'true');
  if (!puntos || puntos.length < 2) return svg;
  const k = Math.cos(puntos[0][1] * Math.PI / 180);
  const xs = puntos.map(p => p[0] * k), ys = puntos.map(p => -p[1]);
  const x0 = Math.min(...xs), y0 = Math.min(...ys), lado = Math.max(Math.max(...xs) - x0, Math.max(...ys) - y0) || 1, esc = 62 / lado;
  const ox = (100 - (Math.max(...xs) - x0) * esc) / 2, oy = (70 - (Math.max(...ys) - y0) * esc) / 2;
  const path = document.createElementNS(ns, 'path');
  path.setAttribute('d', 'M' + puntos.map((p, i) => ((xs[i] - x0) * esc + ox).toFixed(1) + ',' + ((ys[i] - y0) * esc + oy).toFixed(1)).join(' L'));
  path.setAttribute('fill', 'none'); path.setAttribute('stroke', 'currentColor'); path.setAttribute('stroke-width', '3');
  path.setAttribute('stroke-linejoin', 'round'); path.setAttribute('stroke-linecap', 'round'); path.setAttribute('pathLength', '1');
  svg.append(path);
  return svg;
};

// El recorrido dibujado mientras llega el mapa, en el mismo sitio y con el mismo trazo que tendrá en él (Mercator, norte arriba):
// el satélite aparece debajo y la línea no se mueve. «coords» en [lon, lat]; arriba y abajo, lo que tapan los botones y el perfil.
window.croquisMapa = function (caja, coords, o) {
  o = Object.assign({ margen: 40, arriba: 0, abajo: 0, derecha: 0 }, o);
  const mer = la => Math.log(Math.tan(Math.PI / 4 + la * Math.PI / 360)) * 180 / Math.PI, xs = coords.map(p => p[0]), ys = coords.map(p => mer(p[1]));
  const x0 = Math.min(...xs), y1 = Math.max(...ys), W = Math.max(...xs) - x0 || 1e-6, H = y1 - Math.min(...ys) || 1e-6;
  const svg = document.createElementNS('http://www.w3.org/2000/svg', 'svg'); svg.setAttribute('class', 'croquis'); svg.setAttribute('aria-hidden', 'true');
  svg.innerHTML = '<path class="borde"/><path pathLength="1"/>'; caja.prepend(svg);
  let w = 0, h = 0, k = 1;
  const c = { svg, punto: p => [(w - o.derecha) / 2 + (p[0] - x0 - W / 2) * k, (o.arriba + h - o.abajo) / 2 + (y1 - mer(p[1]) - H / 2) * k], alCambiar: null };
  const dibuja = () => {
    w = caja.clientWidth; h = caja.clientHeight; if (!w || !h) return;
    k = Math.max(1e-6, Math.min((w - o.derecha - 2 * o.margen) / W, (h - o.arriba - o.abajo - 2 * o.margen) / H));
    const d = 'M' + coords.map(p => c.punto(p).map(v => v.toFixed(1))).join('L'); svg.querySelectorAll('path').forEach(p => p.setAttribute('d', d));
    if (c.alCambiar) c.alCambiar();
  };
  dibuja(); if (window.ResizeObserver) new ResizeObserver(dibuja).observe(caja);
  return c;
};
window.HUECO_BOTONES = { top: 40, bottom: 40, left: 40, right: 64 };      // el recorrido no pasa por debajo de + y −
// lo mismo, como tapa de un mapa: se va al tener las fotos (o a los 8 s, o en cuanto lo mueven). Sin mapa, se queda de plano fijo.
window.tapaMapa = function (cont, coords) {
  const el = document.createElement('div'); el.className = 'tapa-mapa'; cont.prepend(el); const cr = window.croquisMapa(el, coords, { derecha: 24 }); let gente = [];
  const pintar = () => { cr.svg.querySelectorAll('g').forEach(g => g.remove()); for (const q of gente) {
    const [x, y] = cr.punto(q.pos), nodo = t => document.createElementNS('http://www.w3.org/2000/svg', t), g = nodo('g'), c = nodo('circle'), t = nodo('text');
    g.setAttribute('transform', 'translate(' + x.toFixed(1) + ' ' + y.toFixed(1) + ')'); c.setAttribute('r', 13); c.style.fill = q.color; t.textContent = q.ini; g.append(c, t); cr.svg.append(g); } };
  cr.alCambiar = pintar;
  const txt = document.createElement('span'); txt.textContent = 'Cargando el mapa…'; el.append(txt);
  const fuera = () => { el.classList.add('fuera'); setTimeout(() => el.remove(), 700); };
  return {
    mapa(m) { m.once('idle', fuera); m.once('zoomstart', fuera); m.once('dragstart', fuera); setTimeout(fuera, 8000);
      m.on('load', () => { const t = setInterval(() => { if (!el.isConnected || m.areTilesLoaded()) { clearInterval(t); fuera(); } }, 250); }); },
    gente(l) { gente = l; pintar(); },      // quién va por dónde: con el móvil que no puede con el mapa, quedaba el recorrido sin nadie
    sinMapa() { txt.textContent = gente.length ? 'Sin mapa: el recorrido y por dónde van' : 'Sin mapa: solo el recorrido'; el.classList.add('quieta'); }
  };
};

// Los mandos de la repetición (la de una carrera y la de varios corredores): pausa, barra y velocidad. Quien los usa llama a avanza()
// en cada fotograma: «u» va de 0 (la salida) a 1 (el final).
window.mandosRepeticion = function (caja) {
  const e = document.createElement('div'), $ = id => e.querySelector('#rep-' + id), icono = d => '<svg viewBox="0 0 24 24" width="22" height="22" aria-hidden="true"><path d="' + d + '" fill="currentColor"/></svg>';
  e.className = 'rep-barra'; e.id = 'rep-barra'; e.hidden = true; e.setAttribute('role', 'group'); e.setAttribute('aria-label', 'Repetición');
  e.innerHTML = '<p id="rep-texto"></p><button type="button" id="rep-pausa"></button><input type="range" id="rep-punto" min="0" max="1000" value="0" aria-label="Momento de la carrera"><button type="button" id="rep-vel"></button>';
  const m = { u: 0, vel: 1, parada: false, tirando: false, alTirar: null,
    avanza(dt, dura) { if (!m.parada && !m.tirando) m.u = Math.min(1, m.u + dt * m.vel / dura); return m.u; },
    acabada() { return m.u >= 1 && !m.parada && !m.tirando; },
    abre() { Object.assign(m, { u: 0, vel: 1, parada: false, tirando: false }); $('punto').value = 0; pinta(); e.hidden = false; },
    cierra() { e.hidden = true; },
    // «partes»: la hora primero y luego lo que haga falta, [texto, color]; «voz», lo que lee un lector de pantalla en la barra
    textos(partes, voz) {
      const p = $('texto'); while (p.children.length > partes.length) p.lastChild.remove();
      partes.forEach(([t, c], i) => { let s = p.children[i]; if (!s) { s = document.createElement(i ? 'span' : 'b'); p.append(s); } if (s.textContent !== t) s.textContent = t; s.style.setProperty('--c', c || ''); s.classList.toggle('con-color', !!c); });
      if (!m.tirando) $('punto').value = Math.round(m.u * 1000);
      $('punto').style.setProperty('--hecho', (m.u * 100).toFixed(1) + '%'); $('punto').setAttribute('aria-valuetext', voz);
    } };
  const pinta = () => {
    $('pausa').innerHTML = icono(m.parada ? 'M8 5l11 7-11 7z' : 'M7 5h3.6v14H7zM13.4 5H17v14h-3.6z'); $('pausa').setAttribute('aria-label', m.parada ? 'Seguir con la repetición' : 'Pausa');
    $('vel').textContent = m.vel + '×'; $('vel').setAttribute('aria-label', m.vel + '×, velocidad'); $('vel').title = 'Velocidad de la repetición';
  };
  $('pausa').addEventListener('click', () => { if (m.u >= 1) m.u = 0, m.parada = false; else m.parada = !m.parada; pinta(); });
  $('vel').addEventListener('click', () => { m.vel = m.vel >= 4 ? 1 : m.vel * 2; pinta(); });
  $('punto').addEventListener('input', () => { m.tirando = true; m.u = $('punto').value / 1000; if (m.alTirar) m.alTirar(); });
  // soltarla donde estaba no da «change»: se quedaba parada para siempre
  ['change', 'pointerup', 'pointercancel', 'touchend', 'touchcancel', 'keyup', 'blur'].forEach(t => $('punto').addEventListener(t, () => { m.tirando = false; }));
  pinta(); caja.append(e); return m;
};

// el relieve sube o baja poco a poco, a la vez que se inclina la cámara (de golpe, el mapa pegaba un salto). «vale» a false lo corta.
window.moverRelieve = function (m, fuente, de, a, ms, fin, vale) {
  if (matchMedia('(prefers-reduced-motion: reduce)').matches) ms = 0;
  // ⚠️ setTerrain rehace el relieve entero (texturas y memoria de la gráfica) aunque solo cambie la altura: en cada fotograma iba a
  // 2-3 imágenes por segundo. Se pone una vez y luego solo se le cambia la altura.
  // Y cada marca preguntaba a la gráfica si la tapa un monte (la para en seco): aquí se ven siempre, así que no se pregunta.
  if (window.maplibregl) maplibregl.Marker.prototype._updateOpacity = () => {};
  // En cada vuelo la librería calcula bien la altura de la cámara y luego la pisa con la de antes de salir: en un monte de 700 m se quedaba
  // abajo y la ruta se iba por arriba de la pantalla.
  m.transformCameraUpdate = m.transformCameraUpdate || (() => m.terrain && m.isEasing() ? { elevation: m.transform.elevation } : {});
  const t0 = performance.now(), pon = v => {
    const t = m.terrain;
    if (!v || !t || t.options.source !== fuente) { m.setTerrain(v ? { source: fuente, exaggeration: v } : null); return; }
    if (!m.isEasing()) m.transform.elevation *= v / t.exaggeration;      // con la cámara quieta, sube y baja con el monte
    t.exaggeration = t.options.exaggeration = v; m.painter.terrainFacilitator.dirty = true; m.fire('terrain'); m.triggerRepaint();
  };
  const paso = ahora => {
    if (vale && !vale()) return;
    const t = ms ? Math.max(0, Math.min(1, (ahora - t0) / ms)) : 1;
    pon(t < 1 ? Math.max(.01, de + (a - de) * (1 - Math.pow(1 - t, 3))) : a);
    if (t < 1) requestAnimationFrame(paso); else if (fin) fin();
  };
  if (ms) { pon(Math.max(.01, de)); requestAnimationFrame(paso); } else paso(t0);
};

// Las alturas públicas traen agujas de cientos de metros en los niveles de lejos (z 10 o menos): una salía en medio de la ría y torcía el
// trazado. Lo que sobresale o se hunde de golpe respecto a sus cuatro lados se iguala al más cercano. Va en «transformRequest» del mapa.
window.alturasLimpias = function (url) {
  if (!/terrarium\/(\d|10)\//.test(url)) return;
  if (!window.alturasLimpias.lista) { window.alturasLimpias.lista = true; maplibregl.addProtocol('alturas', bajarAlturas); }
  return { url: url.replace('https', 'alturas') };
};
async function bajarAlturas(pide, corta) {
  const r = await fetch(pide.url.replace('alturas', 'https'), { signal: corta.signal });
  if (!r.ok) throw new Error('alturas: ' + r.status);
  const crudo = await r.blob(), N = 256, lienzo = document.createElement('canvas'); lienzo.width = lienzo.height = N;
  const c = lienzo.getContext('2d', { willReadFrequently: true }), tope = 100 * 2 ** (10 - +pide.url.match(/terrarium\/(\d+)/)[1]);
  c.drawImage(await createImageBitmap(crudo), 0, 0);
  const img = c.getImageData(0, 0, N, N), px = new Uint32Array(img.data.buffer), h = new Float32Array(N * N); let cambios = 0;
  for (let i = 0, k = 0; i < h.length; i++, k += 4) h[i] = img.data[k] * 256 + img.data[k + 1] + img.data[k + 2] / 256;
  const lado = (i, paso) => (i >= paso ? i - paso : i + paso);
  for (let vuelta = 0, antes = -1; vuelta < 4 && cambios !== antes; vuelta++) {      // varias vueltas: a veces hay un pozo pegado a una aguja
    antes = cambios;
    for (let y = 0; y < N; y++) for (let x = 0; x < N; x++) {
      const i = y * N + x, v = y * N, cerca = [v + lado(x, 2), v + (x < N - 2 ? x + 2 : x - 2), lado(y, 2) * N + x, (y < N - 2 ? y + 2 : y - 2) * N + x];
      let alto = cerca[0], bajo = cerca[0];
      for (const j of cerca) { if (h[j] > h[alto]) alto = j; if (h[j] < h[bajo]) bajo = j; }
      const de = h[i] - h[alto] > tope ? alto : h[bajo] - h[i] > tope ? bajo : -1;
      if (de >= 0) { h[i] = h[de]; px[i] = px[de]; cambios++; }
    }
  }
  // (si salen cientos, no son agujas: es un navegador que falsea lo que se lee de un lienzo, y entonces va la pieza tal cual)
  if (cambios && cambios < 200) { c.putImageData(img, 0, 0); return { data: await createImageBitmap(lienzo) }; }
  return { data: await crudo.arrayBuffer() };
}

// «Privacidad» en el pie de todas las páginas (menos dentro del panel)
(function () {
  if (window.parent !== window || location.pathname === '/privacidad' || location.pathname === '/hoy.html') return;
  let pie = document.querySelector('footer');
  if (!pie) { const m = document.querySelector('main'); if (!m) return; pie = document.createElement('footer'); pie.className = 'pie'; m.after(pie); }
  const a = document.createElement('a'); a.href = '/privacidad'; a.textContent = 'Privacidad y cookies'; a.className = 'pie-priv'; pie.append(a);
})();

// la web sin cobertura: el service worker se instala desde aquí porque esta cabecera está en todas las páginas
if ('serviceWorker' in navigator) navigator.serviceWorker.register('/sw.js').catch(() => {});
