// Portada: la carrera primero (en directo, la próxima o la última) con sus cifras y su trazado, al lado los accesos
// con lo que hay en cada sección, y debajo más carreras y las últimas rutas. Los textos se pintan siempre con textContent.
'use strict';
const $ = id => document.getElementById(id);
const km = v => String(Math.round(v * 10) / 10).replace('.', ',');
const miles = v => String(Math.round(v)).replace(/\B(?=(\d{3})+(?!\d))/g, '.');
const MESES = ['ene', 'feb', 'mar', 'abr', 'may', 'jun', 'jul', 'ago', 'sep', 'oct', 'nov', 'dic'];
const fecha = iso => { const [a, m, d] = String(iso || '').split('-'); return a && m && d ? Number(d) + ' ' + MESES[Number(m) - 1] + ' ' + a : ''; };
const tiempo = s => { if (!s) return ''; const h = Math.floor(s / 3600), m = Math.floor(s % 3600 / 60); return (h ? h + 'h ' + String(m).padStart(2, '0') : m) + 'm'; };
const ns = 'http://www.w3.org/2000/svg';

function traza(puntos) {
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
}

function cifra(valor, unidad) {
  const d = document.createElement('div'); d.className = 'cifra';
  const b = document.createElement('b'); b.textContent = valor; const s = document.createElement('span'); s.textContent = unidad;
  d.append(b, s); return d;
}

function fila(href, nombre, sub, puntos, c1, c2, i) {
  const a = document.createElement('a'); a.className = 'fila entra'; a.href = href; a.style.setProperty('--i', Math.min(i, 12));
  const n = document.createElement('div'); n.className = 'nombre'; n.textContent = nombre;
  if (sub) { const s = document.createElement('small'); s.textContent = sub; n.append(s); }
  const t = document.createElement('div'); t.className = 'traza'; t.append(traza(puntos)); t.hidden = !(puntos && puntos.length > 1);      // sin recorrido no se deja un hueco gris
  a.append(n, t, ...[c1, c2].map(([v, u]) => cifra(v || '–', u)));      // sin el dato, una raya: la columna no se queda con la unidad sola
  return a;
}

// la fila entera es un enlace: el GPX va debajo, en su propia línea
function conGpx(f, href) {
  const d = document.createElement('div'); d.className = 'item-gpx';
  if (!href) { d.append(f); return d; }
  const a = document.createElement('a'); a.className = 'mini-gpx'; a.href = href; a.textContent = 'Bajar el GPX'; a.setAttribute('download', '');
  d.append(f, a); return d;
}

const cuenta = (n, uno, varios) => n + ' ' + (n === 1 ? uno : varios);

async function json(url) { try { const r = await Promise.race([fetch(url), new Promise((_, no) => setTimeout(no, 15000))]); const d = r.ok ? await r.json() : null; if (d) d.sinRed = r.headers.get('X-Sin-Red'); return d; } catch (e) { return null; } }

// (el enlace de acceso de la cabecera lo pone marca-usuario.js)

(async () => {
  const pub = json('/api/rutas-publicas'), datos = await json('/api/carreras');      // la carrera no espera a las rutas
  const listo = () => document.querySelectorAll('.esperando').forEach(e => e.classList.remove('esperando'));
  const lista = ((datos && datos.carreras) || []).slice().sort((a, b) => String(b.fecha || '').localeCompare(String(a.fecha || '')));
  if (!datos) {                       // sin red o el servidor caído un momento: no es que no haya carreras
    $('hero-titulo').textContent = 'Sin conexión'; $('hero-pill').hidden = true; $('hero-accion-tit').textContent = 'Sígueme CC';
    $('hero-linea').textContent = 'No se han podido cargar las carreras. Se vuelve a intentar solo.';
    listo(); setTimeout(() => location.reload(), 15000);
    return;
  }
  const pill = $('hero-pill'), titulo = $('hero-titulo'), linea = $('hero-linea'), boton = $('hero-boton');
  const dirsTodas = (datos && datos.directos) || [];
  const siguienteDir = dirsTodas.filter(c => c.estado === 'proxima').sort((a, b) => a.salida_ts - b.salida_ts)[0];
  const enVivoDir = dirsTodas.find(c => c.estado === 'en_directo');
  let heroDir = null;
  // con el móvil encendido en la zona de salida ya cuenta como directo, pero correr, aún no corre nadie
  const sinSalir = c => Date.now() < c.salida_ts * 1000;
  let estado = '', nombre = 'Sígueme CC', partes = [], cifras = [], puntos = null, texto = '', href = '/', ultima = null, gpx = '';
  if (datos && datos.en_marcha) {
    const c = (await json('/carrera.json')) || {};
    estado = 'En directo'; nombre = c.nombre || 'Carrera en directo';
    partes = [c.lugar];
    cifras = [[c.distancia_km ? km(c.distancia_km) : '', 'KM'], [c.desnivel_m ? miles(c.desnivel_m) : '', 'D+'], [c.hora_salida || '', 'SALIDA']];
    puntos = (((await json('/route.geojson')) || {}).features || [{}])[0].geometry?.coordinates;
    texto = 'Ver en directo ▶';
    pill.classList.add('vivo');
  } else if (enVivoDir) {                       // una carrera con varios corredores, ahora mismo: lo primero
    heroDir = enVivoDir;
    estado = sinSalir(enVivoDir) ? 'A punto de salir' : 'En directo'; nombre = enVivoDir.nombre;
    partes = [enVivoDir.corredores.map(x => x.nombre).filter(Boolean)].map(window.nombres);
    cifras = [[enVivoDir.distancia_km ? km(enVivoDir.distancia_km) : '', 'KM'], [String(enVivoDir.corredores.length), enVivoDir.corredores.length === 1 ? 'CORREDOR' : 'CORREDORES']];
    puntos = enVivoDir.traza; texto = 'Ver en directo ▶'; href = '/d/' + enVivoDir.id;
    pill.classList.add('vivo');
  } else if (datos.recien) {                    // acaba de terminar y aún no está en «Carreras»: que se pueda llegar a ella
    ultima = datos.recien;
    estado = 'Recién terminada'; nombre = ultima.nombre;
    partes = [fecha(ultima.fecha), ultima.lugar];
    cifras = [[ultima.distancia_km ? km(ultima.distancia_km) : '', 'KM'], [ultima.desnivel_m ? miles(ultima.desnivel_m) : '', 'D+'], [tiempo(ultima.tiempo_s), 'TIEMPO']];
    puntos = ultima.traza; texto = 'Ver la carrera ▶'; href = '/index.html';
  } else if (datos && datos.proxima) {
    const p = datos.proxima;
    estado = 'Próxima carrera'; nombre = p.nombre || 'Próxima carrera';
    partes = [fecha(p.fecha), p.lugar];
    cifras = [[p.distancia_km ? km(p.distancia_km) : '', 'KM'], [p.desnivel_m ? miles(p.desnivel_m) : '', 'D+'], [p.hora_salida || '', 'SALIDA']];
    puntos = p.traza;
    texto = 'Ver la carrera ▶'; href = p.directo ? '/d/' + p.directo : '/index.html?previa'; gpx = '/ruta-carrera.gpx';      // «/» es esta portada hasta el día de la carrera
  } else if (siguienteDir) {                    // la próxima carrera de un invitado, si la del dueño no tiene otra a la vista
    heroDir = siguienteDir;
    estado = 'Próxima carrera'; nombre = siguienteDir.nombre;
    partes = [fecha(siguienteDir.fecha), 'salida ' + siguienteDir.hora_salida];
    cifras = [[siguienteDir.distancia_km ? km(siguienteDir.distancia_km) : '', 'KM'], [siguienteDir.desnivel_m ? miles(siguienteDir.desnivel_m) : '', 'D+'],
      [String(siguienteDir.corredores.length), siguienteDir.corredores.length === 1 ? 'CORREDOR' : 'CORREDORES']];
    puntos = siguienteDir.traza;
    texto = 'Ver la carrera ▶'; href = '/d/' + siguienteDir.id;
  } else if (lista.length) {
    ultima = lista[0];
    estado = 'Última carrera'; nombre = ultima.nombre || ultima.slug;
    partes = [fecha(ultima.fecha), ultima.lugar];
    cifras = [[ultima.distancia_km ? km(ultima.distancia_km) : '', 'KM'], [ultima.desnivel_m ? miles(ultima.desnivel_m) : '', 'D+'], [tiempo(ultima.tiempo_s), 'TIEMPO']];
    puntos = ultima.traza;
    texto = 'Ver el resultado ▶'; href = '/' + ultima.slug + '/'; gpx = '/' + ultima.slug + '/ruta-carrera.gpx';
  } else {
    partes = ['Todavía no hay carreras'];
  }
  // pasada la hora y sin señal de nadie ya no es «próxima», pero tampoco hay directo que ver: se dice
  const porSalir = estado === 'Próxima carrera' ? heroDir || datos.proxima : null, muda = !!porSalir && porSalir.salida_ts && Date.now() - porSalir.salida_ts * 1000 > 300000;
  // arriba, en pequeño: el estado y cuándo/dónde; abajo, junto al mapa, qué puede hacer quien entra
  pill.textContent = [muda ? 'Sin señal todavía' : estado].concat(partes).filter(Boolean).join(' · '); pill.hidden = !pill.textContent;
  titulo.textContent = nombre;
  const copia = datos.sinRed && new Date(datos.sinRed);      // lo pone sw.js: es la última copia guardada, de cuando hubo red
  if (copia) {
    pill.classList.remove('vivo'); if (texto) texto = 'Ver la carrera ▶';
    pill.textContent = 'Sin conexión · guardado ' + (isNaN(copia) || copia < 86400000 ? 'antes' : 'el ' + copia.toLocaleString('es-ES', { day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit' }));
    addEventListener('online', () => location.reload(), { once: true });
    // si lo que falló fue el servidor, el móvil nunca perdió la red y «online» no salta: se prueba cada 20 s
    setInterval(() => { if (!document.hidden) json('/api/carreras').then(d => { if (d && !d.sinRed) location.reload(); }); }, 20000);
  }
  const vivoYa = !copia && (datos.en_marcha || (heroDir && heroDir === enVivoDir));
  document.querySelector('.hero-dos').classList.toggle('vivo', !!vivoYa);
  const aunNo = vivoYa && heroDir && sinSalir(heroDir);
  const varios = vivoYa && heroDir && heroDir.corredores.length > 1;
  $('hero-accion-tit').textContent = aunNo ? 'Sale a las ' + heroDir.hora_salida : vivoYa ? (varios ? 'Están corriendo ahora' : 'Está corriendo ahora') : ultima ? 'Resultado' : estado ? 'Síguelo en directo' : 'Sígueme CC';
  linea.textContent = aunNo ? 'Entra y espera: el mapa se mueve solo.' : varios ? 'Mira dónde va cada uno, su km y a qué hora llega.' : vivoYa ? 'Mira dónde va, su km y a qué hora llega.'
    : ultima ? (tiempo(ultima.tiempo_s) ? 'Terminada en ' + tiempo(ultima.tiempo_s) + '. Mírala entera en un minuto, con el mapa y el perfil.' : 'Terminada. Mira el recorrido, con el mapa y el perfil.')
    : muda ? 'La salida era a las ' + porSalir.hora_salida + '. En cuanto llegue señal, sale aquí.' : estado ? 'El día de la carrera verás aquí su posición, su km y a qué hora llega.' : 'Todavía no hay carreras.';
  // cuenta atrás hasta la salida (hora de la web: la del que mira; vale para saber cuánto falta, no al segundo)
  const prox = estado !== 'Próxima carrera' ? null : heroDir || datos.proxima;
  const salida = prox && prox.fecha && prox.hora_salida ? new Date(prox.salida_ts ? prox.salida_ts * 1000 : prox.fecha + 'T' + prox.hora_salida + ':00') : null;
  if (salida && !isNaN(salida)) {
    const cuenta = $('hero-cuenta'); let recargada = Date.now() >= +salida;
    const pinta = () => {
      const m = Math.floor((salida - Date.now()) / 60000);
      if (m <= 0) { cuenta.hidden = true; if (Date.now() >= +salida && !recargada) { recargada = true; setTimeout(() => location.reload(), 70000); } return; }      // ya sale: a los 70 s (lo que dura la copia) la portada pasa a «En directo»
      cuenta.textContent = window.faltan(salida - Date.now());
      cuenta.hidden = false;
    };
    pinta(); setInterval(pinta, 30000);
  }
  cifras = cifras.filter(c => c[0]);
  if (cifras.length) { $('hero-cifras').append(...cifras.map(c => cifra(...c))); $('hero-cifras').hidden = false; }
  if (puntos && puntos.length > 1) { $('hero-traza').append(traza(puntos)); $('hero-traza').hidden = false; }
  if (texto) { boton.textContent = texto; boton.href = href; boton.hidden = false; }
  if (gpx && puntos && puntos.length > 1) { $('hero-gpx').href = gpx; $('hero-gpx').hidden = false; }

  const resto = lista.filter(c => c !== ultima);
  if (resto.length) {
    $('carreras-sec').hidden = false;
    resto.slice(0, 3).forEach((c, i) => {
      const f = fila('/' + c.slug + '/', c.nombre || c.slug, [fecha(c.fecha), c.lugar].filter(Boolean).join(' · '), c.traza,
        [c.distancia_km ? km(c.distancia_km) : '–', 'KM'], [tiempo(c.tiempo_s) || '–', tiempo(c.tiempo_s) ? 'TIEMPO' : ''], i);
      f.classList.add('carrera'); f.children[2].classList.add('km'); f.children[3].classList.add('t');
      $('carreras').append(conGpx(f, c.traza && c.traza.length > 1 ? '/' + c.slug + '/ruta-carrera.gpx' : ''));
    });
  }
  // carreras en directo de varios corredores (v1.54): en directo, próximas y terminadas
  const dirs = dirsTodas.filter(c => c !== heroDir && c.estado !== 'terminada');      // las terminadas ya están en «Carreras»
  if (dirs.length) {
    $('directos-sec').hidden = false;
    const vivas = copia ? 0 : dirs.filter(c => c.estado === 'en_directo').length, tit = $('directos-sec').querySelector('.sec-tit');
    if (tit) tit.textContent = copia ? 'Carreras' : vivas === dirs.length ? 'En directo ahora' : vivas ? 'En directo y próximas' : estado === 'Próxima carrera' ? (dirs.length === 1 ? 'Otra carrera próxima' : 'Otras carreras próximas') : dirs.length === 1 ? 'Próxima carrera' : 'Próximas carreras';
    dirs.slice(0, 6).forEach((c, i) => {
      const mejor = c.corredores.filter(x => x.tiempo_s).sort((a, b) => a.tiempo_s - b.tiempo_s)[0];
      const f = fila('/d/' + c.id, c.nombre, [vivas && c.estado === 'proxima' ? 'Próxima' : '', fecha(c.fecha) + ' · ' + c.hora_salida, window.nombres(c.corredores.map(x => x.nombre + (x.tiempo_s ? ' ' + tiempo(x.tiempo_s) : '')).filter(Boolean))].filter(Boolean).join(' · '),
        c.traza, [c.distancia_km ? km(c.distancia_km) : '–', 'KM'], mejor ? [tiempo(mejor.tiempo_s), 'MEJOR'] : [String(c.corredores.length), c.corredores.length === 1 ? 'CORREDOR' : 'CORREDORES'], i);
      if (c.estado === 'en_directo' && !copia) {           // la misma pastilla «● En directo» que en la página de la carrera
        const pl = document.createElement('span'); pl.className = 'pill-hero vivo'; pl.textContent = sinSalir(c) ? 'A punto de salir' : 'En directo';
        const n = f.querySelector('.nombre'); n.prepend(pl, document.createElement('br'));
      }
      $('directos').append(f);
    });
    // lo que se corre ahora o está por correr, antes que lo ya corrido
    $('carreras-sec').before($('directos-sec'));
  }
  listo();
  const rutas = ((await pub) || {}).rutas || [];
  if (rutas.length) {
    $('rutas-sec').hidden = false;
    rutas.slice(0, 3).forEach((r, i) => $('rutas').append(conGpx(fila('/r/' + r.id, r.nombre, r.autor ? 'de ' + r.autor : '', r.traza,
      [km(r.distancia_km), 'KM'], [r.desnivel_m ? miles(r.desnivel_m) : '', 'D+'], i), '/api/ruta-publica/reloj.gpx?id=' + encodeURIComponent(r.id))));
  }
})();
// quien la dejó abierta y vuelve horas después veía «Próxima carrera» con la gente ya corriendo
const abierta = Date.now();
document.addEventListener('visibilitychange', () => { if (!document.hidden && navigator.onLine && Date.now() - abierta > 5 * 60000) location.reload(); });
