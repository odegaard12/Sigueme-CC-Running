// Tus rutas para el reloj: el espacio del invitado. Sin librerías; los textos del usuario
// se pintan SIEMPRE con textContent (nunca innerHTML).
'use strict';
const $ = id => document.getElementById(id);
const km = v => String(Math.round(v * 10) / 10).replace('.', ',');
const base = '/api/invitado';
let actual = null;          // la ruta abierta
let aMedias = '';           // de quién era la ruta que estaba abierta al caducar la sesión

function aviso(id, texto, tipo) { const m = $(id); m.textContent = texto || ''; m.className = 'msg' + (tipo ? ' ' + tipo : ''); }
// dentro del panel (pestaña «Rutas»): sin cabecera propia, los enlaces a otras páginas abren la página entera y el alto se avisa al panel
const EMBEBIDO = new URLSearchParams(location.search).has('embebido') && window.parent !== window;
if (EMBEBIDO) {
  document.documentElement.classList.add('embebido');
  document.addEventListener('click', e => {
    const a = e.target.closest('a[href]');
    if (!a || a.getAttribute('href').startsWith('#') || a.target === '_blank' || a.hasAttribute('download')) return;
    e.preventDefault(); window.top.location.href = a.href;
  });
  const avisar = () => window.parent.postMessage({ altoRutas: Math.ceil(document.body.getBoundingClientRect().height) }, location.origin);
  new ResizeObserver(avisar).observe(document.body); window.addEventListener('load', avisar);
}

function ver(vista) {
  const yaEstaba = !$('vista-' + vista).hidden;
  for (const v of ['espera', 'login', 'lista', 'ruta']) $('vista-' + v).hidden = v !== vista;
  if (vista === 'login') { const g = $('btn-guia'); if (g) g.hidden = true; }
  if (!yaEstaba) window.scrollTo(0, 0);      // al guardar no se salta arriba: el «Guardado» quedaba fuera de la vista
}
const MESES = ['ene', 'feb', 'mar', 'abr', 'may', 'jun', 'jul', 'ago', 'sep', 'oct', 'nov', 'dic'];
function fecha(iso) { const [a, m, d] = iso.split('-'); return Number(d) + ' ' + MESES[m - 1] + ' ' + a; }

async function api(ruta, opciones = {}) {
  let res;
  try { res = await fetch(base + ruta, Object.assign({ credentials: 'same-origin', signal: AbortSignal.timeout ? AbortSignal.timeout(60000) : undefined }, opciones)); }
  catch (e) { throw new Error('Sin conexión. Prueba otra vez.'); }
  const datos = await window.leer(res);
  if (res.status === 403 && ruta !== '/login') { if (!$('vista-ruta').hidden) aMedias = acceso.usuario; ver('login'); aviso('msg-login', 'La sesión ha caducado: entra otra vez.', 'err'); throw new Error('sesion'); }
  if (!res.ok) throw Object.assign(new Error((datos && datos.error) || 'No se pudo completar. Prueba otra vez.'), { dosPasos: !!(datos && datos.dos_pasos) });
  return datos;
}
const post = (ruta, cuerpo) => api(ruta, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(cuerpo) });

// ---- entrar / salir
$('ver-codigo').addEventListener('change', e => { $('codigo').type = e.target.checked ? 'text' : 'password'; });
$('form-login').addEventListener('submit', async e => {
  e.preventDefault();
  const b = $('entrar'); b.disabled = true; aviso('msg-login', 'Entrando…');
  try {
    const usuario = $('usuario').value.trim();
    await post('/login', { usuario, codigo: $('codigo').value, codigo2: $('codigo2').value.trim(), recordar: $('recordar').checked });
    $('codigo').value = $('codigo2').value = ''; $('paso2').hidden = true;
    aviso('msg-login', '');
    // la sesión caducó con una ruta abierta: se vuelve a ella con lo escrito, no a la lista. ⚠️ Aquí, y no al caducar, se mira si hay algo sin
    // guardar: mientras se guarda «sucio» está apagado, y si caducaba justo al pulsar «Guardar» se perdía todo
    const quien = aMedias;
    aMedias = '';
    await lista();
    if (quien && acceso.usuario === quien) { ver('ruta'); aviso('msg-ruta', sucio ? 'Sesión renovada. Lo que habías escrito sigue aquí: pulsa «Guardar».' : 'Sesión renovada. Sigue donde estabas.', 'ok'); }
  } catch (err) {
    if (err.dosPasos) {                 // la clave vale y falta el código de la app de verificación
      const primera = $('paso2').hidden; $('paso2').hidden = false;
      aviso('msg-login', err.message, primera ? '' : 'err'); $('codigo2').value = ''; $('codigo2').focus();
      return;
    }
    aviso('msg-login', err.message === 'sesion' ? '' : err.message, 'err'); $('codigo').select(); }
  finally { b.disabled = false; }
});
$('salir').addEventListener('click', async () => {
  try { await window.cerrarSesion(base + '/logout'); location.replace('/mis-rutas.html'); } catch (e) { aviso('msg-salir', e.message, 'err'); }
});
$('borrar-cuenta').addEventListener('click', async () => {
  if (!confirm('¿Borrar tu cuenta y todo lo tuyo? Se borran tus rutas, tus carreras y, en las de otros, tu nombre, tu tiempo y tu foto. No se puede deshacer.')) return;
  try { await post('/borrar_cuenta', { usuario: acceso.usuario }); window.limpiarCuenta(); alert('Tu cuenta y tus datos se han borrado.'); location.replace('/inicio'); }
  catch (e) { if (e.message !== 'sesion') aviso('msg-salir', e.message, 'err'); }
});

// ---- lista de rutas
async function lista() {
  const d = await api('/rutas');
  if (window.marcaUsuario) window.marcaUsuario();
  $('cabecera').textContent = d.dueno ? 'Las rutas del dueño de la web, sin caducidad.' : 'Hola, ' + d.nombre + (d.caduca === '2099-12-31' ? '. Tu acceso no caduca.' : '. Tu acceso vale hasta el ' + fecha(d.caduca) + '.');
  $('salir').hidden = $('borrar-cuenta').hidden = !!d.dueno;
  $('volver').textContent = '‹ Mis rutas';
  if (d.dueno && !EMBEBIDO) {                                                     // el dueño tiene todo en su panel (pestaña «Rutas»)
    const ok = await fetch('/api/sesion', { credentials: 'same-origin' }).then(r => r.json()).catch(() => ({}));
    if (ok.sesion) { location.replace('/hoy.html'); return; }
    if (ok.sesion !== false) throw new Error('Sin conexión. Prueba otra vez.');          // no se sabe: no se toca la sesión
    try { await post('/logout', {}); } catch (e) { /* da igual */ }                     // sesión a medias de antes: se limpia y se recarga limpia
    location.reload(); return;
  }
  acceso = { caduca: d.caduca, dueno: !!d.dueno, nombre: d.dueno ? '' : d.nombre, usuario: d.usuario };
  $('btn-guia').hidden = false;
  const cont = $('lista'); cont.textContent = '';
  $('card-lista').hidden = !d.rutas.length; $('subir-tit').textContent = d.rutas.length ? 'Subir otra ruta' : 'Sube tu primera ruta';
  nRutas = d.rutas.length; plegarPropias();
  for (const r of d.rutas) {
    const fila = document.createElement('div'); fila.className = 'ruta-fila';
    const dato = document.createElement('div'); dato.className = 'dato';
    const nombre = document.createElement('b'); nombre.textContent = r.nombre;
    const info = document.createElement('span'); info.className = 'sub';
    info.textContent = km(r.distancia_km) + ' km' + (r.desnivel_m ? ' · +' + miles(r.desnivel_m) + ' m' : '') + (r.avituallamientos ? ' · ' + r.avituallamientos + ' avit.' : '') + (r.publica ? ' · pública' : '');
    dato.append(nombre, info);
    const abrir = document.createElement('button'); abrir.type = 'button'; abrir.className = 'btn chico principal'; abrir.textContent = 'Abrir';
    abrir.addEventListener('click', () => { abrir.disabled = true; abrirRuta(r.id).finally(() => { abrir.disabled = false; }); });
    fila.append(dato, abrir); cont.append(fila);
  }
  ver('lista');
  cargarDirectos().catch(e => {
    if (e.message === 'sesion') return;
    $('card-directos').hidden = false;
    const p = document.createElement('p'), b = document.createElement('button'); p.className = 'sub'; p.textContent = 'No se han podido cargar tus directos.';
    b.type = 'button'; b.className = 'btn'; b.textContent = 'Volver a intentarlo'; b.addEventListener('click', () => lista().catch(() => {}));
    $('directos').replaceChildren(p, b);
  });
}

// ---- carreras en directo (v1.54): las tuyas y en las que corres; «Tu móvil» se configura de un toque
let pedida = 0;
async function cargarDirectos(abierta) {
  const esta = ++pedida, d = await api('/directos');
  if (esta !== pedida) return;      // con mala red, una respuesta vieja llegaba después y tapaba lo recién hecho
  const cont = $('directos'); cont.textContent = '';
  hayDirectos = d.directos.length > 0; if (typeof plegarPropias === "function") plegarPropias();
  $('card-directos').hidden = false;
  if (!d.directos.length) {
    const p = document.createElement('p'); p.className = 'sub';
    p.textContent = 'Aún no tienes ningún directo. Abre una de tus rutas y ponle día y hora.';
    cont.append(p);
  }
  const el = (tag, cls, txt) => { const e = document.createElement(tag); if (cls) e.className = cls; if (txt) e.textContent = txt; return e; };
  const peso = x => x.estado === 'en_directo' ? 0 : x.estado === 'terminada' ? 2 : 1;
  const cuando = x => x.fecha + x.hora_salida;      // próximas: la que antes sale; terminadas: la última corrida
  d.directos.sort((a, b) => peso(a) - peso(b) || (peso(a) === 2 ? cuando(b).localeCompare(cuando(a)) : cuando(a).localeCompare(cuando(b))));
  for (const c of d.directos) {
    if (c.ident) { try { localStorage.setItem('directo.' + c.id, c.ident); localStorage.setItem('directo.' + c.id + '.cuenta', acceso.usuario); localStorage.removeItem('directo.' + c.id + '.anonimo'); } catch (e) { /* da igual */ } }
    const item = el('div', 'dir-item');
    if (c.id === abierta) item.append(el('p', 'listo-cab', '✓ Tu carrera está lista'));
    const fin = c.estado === 'terminada';          // ya pasó: sin invitar, ni configurar el móvil, ni retirarse
    item.append(el('b', '', c.nombre), el('span', 'sub', (fin ? 'Terminada · ' : c.estado === 'en_directo' ? (Date.now() < c.salida_ts * 1000 ? 'A punto de salir · ' : 'En directo ahora · ') : Date.now() - c.salida_ts * 1000 > 300000 ? 'Sin señal todavía · ' : '') + fecha(c.fecha) + ' · salida ' + c.hora_salida + ' · ' + window.nombres(c.corredores)));
    const ver = el('a', 'btn', fin ? 'Ver la carrera' : 'Ver el directo'); ver.href = '/d/' + c.id;
    let conectado = true;                          // el botón grande es lo que toca: conectar el móvil o, ya conectado, ver el directo
    if (c.ident && !fin && !c.retirado && window.lineaMovil) {
      const lm = el('p');
      conectado = window.lineaMovil(lm, c.movil || {}) === 'ok';
      item.append(lm);
    }
    // a la vista, lo que se usa: conectar o ver, y compartir; plegado, invitar a correr, retirarse o borrar
    const movil = el('div'), msg = el('div', 'msg'), botones = el('div', 'dir-botones'), menos = el('div', 'dir-menos');
    const mas = el('details', 'dir-mas'), mover = el('summary', '', [c.invitacion && !fin && 'invitar', c.movible && 'cambiar la hora', c.ident && !fin && !c.retirado && 'retirarme', 'borrar'].filter(Boolean).join(', ').replace(/, (?=[^,]*$)/, ' o ').replace(/^./, x => x.toUpperCase()));
    mas.append(mover); botones.append(ver); item.append(botones);
    if (!fin) {
      const comp = el('button', 'btn', 'Compartir el directo'); comp.type = 'button';
      comp.addEventListener('click', () => window.compartirEnlace(c.nombre + ' · sígueme en directo', location.origin + '/d/' + c.id, comp, () => { msg.textContent = 'Enlace copiado: mándalo a quien te siga.'; msg.className = 'msg ok'; }));
      botones.append(comp);
    }
    if (c.invitacion && !fin) {
      const inv = el('button', 'btn', 'Invitar a correr'); inv.type = 'button';
      inv.addEventListener('click', async () => {
        const url = location.origin + '/d/' + c.id + '#unirse=' + c.invitacion;
        window.compartirEnlace(c.nombre + ' · apúntate', url, inv, () => { msg.textContent = 'Invitación copiada: mándala por WhatsApp.'; msg.className = 'msg ok'; });
      });
      mas.append(el('p', 'sub', '¿Alguien corre contigo? Mándale la invitación y saldrá en el mismo mapa.'), inv);
    }
    if (c.movible) {                               // cambia la hora de salida: los enlaces y los apuntados siguen valiendo
      const dia = el('input'), hora = el('input'), cam = el('button', 'btn', 'Guardar el cambio'), par = el('div', 'dir-cuando'); dia.type = 'date'; hora.type = 'time'; cam.type = 'button';
      dia.value = c.fecha; hora.value = c.hora_salida; dia.setAttribute('aria-label', 'Día de la carrera'); hora.setAttribute('aria-label', 'Hora de salida');
      cam.addEventListener('click', async () => {
        cam.disabled = true;
        try {
          await post('/directo', { accion: 'mover', id: c.id, fecha: dia.value, hora: hora.value });
          await cargarDirectos(); aviso('msg-directos', 'Cambiada: ' + fecha(dia.value) + ' a las ' + hora.value + '. Los enlaces que mandaste siguen valiendo.', 'ok');
        } catch (err) { cam.disabled = false; msg.textContent = err.message; msg.className = 'msg err'; }
      });
      par.append(dia, hora, cam); mas.append(el('p', 'sub', '¿Cambia el día o la hora? Los enlaces que mandaste siguen valiendo.'), par);
    }
    if (c.puede_volver) {                          // se retiró, quizá sin querer: el botón, a la vista (también si era el último y sale «Terminada»)
      const v = el('button', 'btn principal', 'Volver a la carrera'), vmsg = el('p', 'sub', 'Te retiraste de esta carrera. Si fue sin querer, vuelve a ella.'); v.type = 'button';
      v.addEventListener('click', async () => { v.disabled = true; try { await post('/volver', { ident: c.ident }); await cargarDirectos(); } catch (err) { v.disabled = false; vmsg.textContent = err.message; vmsg.className = 'msg err'; } });
      ver.classList.remove('principal'); botones.prepend(v); item.append(vmsg);
    }
    if (c.ident && !fin && !c.retirado) {
      const conf = el('button', 'btn b-movil', conectado ? 'Mi móvil y mi foto' : 'Conectar mi móvil'); conf.type = 'button';
      const abrir = () => {
        window.pintarMovil(movil, c.ident);
        const fo = el('div'); if (window.fotoCorredor) window.fotoCorredor(fo, c.ident, null);
        fo.querySelectorAll('.boton').forEach(b => { b.className = 'btn'; });      // los mismos botones que el resto de la página
        movil.append(fo);
      };
      conf.addEventListener('click', () => { movil.hidden = !movil.hidden; if (!movil.hidden) abrir(); });
      movil.hidden = c.id !== abierta; if (!movil.hidden) abrir();
      if (conectado) { ver.classList.add('principal'); botones.append(conf); } else { conf.classList.add('principal'); botones.prepend(conf); }
      item.append(movil);
      const ret = el('button', 'enl', 'Retirarme'); ret.type = 'button';
      const rmsg = el('div', 'msg');
      ret.addEventListener('click', async () => {
        if (!confirm('¿Retirarte de «' + c.nombre + '»? Dejarás de salir en el mapa y tu móvil ya no contará. Podrás volver mientras la carrera no termine.')) return;
        ret.disabled = true; rmsg.textContent = 'Un momento…'; rmsg.className = 'msg';
        try {
          await post('/retirarme', { ident: c.ident });
          await cargarDirectos();
        } catch (err) { ret.disabled = false; rmsg.textContent = err.message; rmsg.className = 'msg err'; }
      });
      menos.append(ret); item.append(rmsg);
    }
    if (c.ident && fin && c.foto) {      // terminada: la foto sigue a la vista y se tiene que poder quitar
      const qf = el('button', 'enl', 'Quitar mi foto'), fmsg = el('div', 'msg'); qf.type = 'button';
      qf.addEventListener('click', async () => {
        try {
          const r = await fetch('/api/invitado/foto', { method: 'POST', credentials: 'same-origin', headers: { 'X-Ident': c.ident, 'X-Quitar': '1' } });
          if (!r.ok) throw new Error('No se pudo quitar. Prueba otra vez.');
          qf.remove(); fmsg.textContent = 'Foto quitada.'; fmsg.className = 'msg ok';
        } catch (err) { fmsg.textContent = err instanceof TypeError ? 'Sin conexión. Prueba otra vez.' : err.message; fmsg.className = 'msg err'; }
      });
      menos.append(qf); item.append(fmsg);
    }
    if (c.invitacion) {
      const borrar = el('button', 'enl peligro', 'Borrar esta carrera'); borrar.type = 'button';
      borrar.addEventListener('click', async () => {
        if (!confirm('¿Borrar «' + c.nombre + '» del ' + fecha(c.fecha) + '? Se borra para todos los apuntados.')) return;
        try { await post('/directo', { accion: 'borrar', id: c.id }); await cargarDirectos(); } catch (err) { msg.textContent = err.message; msg.className = 'msg err'; }
      });
      menos.append(borrar);
    } else if (c.ident) {
      const quitar = el('button', 'enl peligro', 'Borrar mis datos de esta carrera'), qmsg = el('div', 'msg'); quitar.type = 'button';
      quitar.addEventListener('click', async () => {
        if (!confirm('¿Borrar tus datos de «' + c.nombre + '»? Se borran tu nombre, tu tiempo, tus posiciones y tu foto. No se puede deshacer.')) return;
        try { await post('/borrarme', { ident: c.ident }); try { localStorage.removeItem('directo.' + c.id); localStorage.removeItem('directo.' + c.id + '.cuenta'); } catch (e) { /* da igual */ } await cargarDirectos(); }
        catch (err) { qmsg.textContent = err.message; qmsg.className = 'msg err'; }
      });
      menos.append(quitar); item.append(qmsg);
    }
    if (!botones.querySelector('.principal') && !fin) ver.classList.add('principal');
    if (menos.children.length) { mas.append(menos); item.append(mas); }
    item.append(msg); cont.append(item);
  }
  if (abierta) $('card-directos').scrollIntoView({ block: 'start' });
  cargarAbiertas().catch(() => {});
}

// «Mis propias rutas» (subir un GPX…) va plegado si quien entra solo viene a correr una carrera: no le sirve y tapaba el paso que importa
let nRutas = 0, nAbiertas = 0;
function plegarPropias() {
  const p = $('propias'); if (!p) return;
  if ($('vista-lista').dataset.pest === 'rutas') { p.open = true; return; }      // en su pestaña siempre abierta: ahí no hay con qué desplegarla
  if (p.dataset.tocado) return;                       // si la abrió o cerró él, se respeta
  p.open = nRutas > 0 || !!acceso.dueno || (!hayDirectos && !nAbiertas);
}
$('propias').querySelector('summary').addEventListener('click', () => { $('propias').dataset.tocado = '1'; });

// carreras de otros a las que apuntarse sin enlace (v1.57)
async function cargarAbiertas() {
  const d = await api('/abiertas');
  const cont = $('abiertas'); cont.textContent = '';
  $('card-abiertas').hidden = !d.abiertas.length;
  nAbiertas = d.abiertas.length; plegarPropias();
  if (!hayDirectos && d.abiertas.length) $('card-directos').hidden = true;      // sin carreras propias y con una abierta: solo esa
  const el = (tag, cls, txt) => { const e = document.createElement(tag); if (cls) e.className = cls; if (txt) e.textContent = txt; return e; };
  let nombreGuardado = ''; try { nombreGuardado = localStorage.getItem('nombre_carrera') || ''; } catch (e) { /* da igual */ }
  for (const c of d.abiertas) {
    const item = el('div', 'dir-item');
    item.append(el('b', '', c.nombre), el('span', 'sub', fecha(c.fecha) + ' · salida ' + c.hora_salida + (c.corredores.length ? ' · ' + window.nombres(c.corredores) : '')));
    const nom = el('input'); nom.type = 'text'; nom.maxLength = 30; nom.placeholder = 'Tu nombre en el mapa'; nom.value = nombreGuardado || acceso.nombre || ''; nom.setAttribute('aria-label', 'Tu nombre en el mapa');
    const ap = el('button', 'btn principal', 'Apuntarme'); ap.type = 'button';
    const msg = el('div', 'msg');
    ap.addEventListener('click', async () => {
      const nombre = nom.value.trim();
      if (!nombre) { msg.textContent = 'Pon tu nombre: es el que verán en el mapa.'; msg.className = 'msg err'; nom.focus(); return; }
      ap.disabled = true;
      try { try { localStorage.setItem('nombre_carrera', nombre); } catch (e) { /* da igual */ } await post('/apuntarme', { id: c.id, nombre }); await cargarDirectos(c.id); }
      catch (err) { msg.textContent = err.message; msg.className = 'msg err'; ap.disabled = false; }
    });
    const ver = el('a', 'btn', 'Ver el directo'); ver.href = '/d/' + c.id;
    item.append(nom, el('p', 'sub', 'Tu nombre y tu posición durante la carrera los ve cualquiera en esta web.'), ap, ver, msg); cont.append(item);
  }
}

$('d-crear').addEventListener('click', async () => {
  const fechaD = $('d-fecha').value, hora = $('d-hora').value, nombre = $('d-nombre').value.trim();
  if (!fechaD) { aviso('msg-directo', 'Pon el día de la carrera.', 'err'); return; }
  if (!hora) { aviso('msg-directo', 'Pon la hora de salida.', 'err'); return; }
  if (!nombre) { aviso('msg-directo', 'Pon tu nombre: es el que verán en el mapa.', 'err'); $('d-nombre').focus(); return; }
  if (sucio) { try { await guardarRuta(); } catch (err) { if (err.message !== 'sesion') aviso('msg-directo', err.message, 'err'); return; } }      // la carrera sale con lo escrito
  // en el directo se ve la ruta entera; quien al publicarla pidió ocultar su principio tiene que saberlo antes
  if (actual.publica && actual.ocultar_m && !confirm('Al publicar esta ruta ocultaste los primeros y últimos ' + actual.ocultar_m + ' m. En el directo se ve entera, también de dónde sale. ¿Crear la carrera?')) return;
  const b = $('d-crear'); b.disabled = true; aviso('msg-directo', 'Creando la carrera…');
  try {
    const d = await post('/directo', { ruta: actual.id, fecha: fechaD, hora, nombre });
    aviso('msg-directo', '');
    if (EMBEBIDO) { await lista(); window.parent.postMessage({ carreraCreada: true }, location.origin); return; }      // en el panel, sus carreras están en la otra pestaña
    await lista();
    document.querySelector('#pest-panel [data-p="carreras"]').click();
    await cargarDirectos(d.id);
  } catch (err) { if (err.message !== 'sesion') aviso('msg-directo', err.message, 'err'); }
  finally { b.disabled = false; }
});

$('subir').addEventListener('click', async () => {
  const f = $('gpx').files[0];
  if (!f) { aviso('msg-lista', 'Elige primero un fichero GPX.', 'err'); return; }
  if (f.size === 0) { aviso('msg-lista', 'El fichero está vacío.', 'err'); return; }
  if (f.size > 8000000) { aviso('msg-lista', 'El GPX pesa demasiado (máximo 8 MB).', 'err'); return; }
  const b = $('subir'); b.disabled = true; aviso('msg-lista', 'Subiendo y preparando la ruta…');
  try {
    const nombre = $('nombre-nueva').value.trim() || f.name.replace(/\.gpx$/i, '');
    const r = await api('/gpx?nombre=' + encodeURIComponent(nombre), { method: 'POST', headers: { 'Content-Type': 'application/gpx+xml' }, body: f });
    $('gpx').value = ''; $('nombre-nueva').value = ''; aviso('msg-lista', '');
    pintarRuta(r.ruta);
  } catch (err) { if (err.message !== 'sesion') aviso('msg-lista', err.message, 'err'); }
  finally { b.disabled = false; }
});

// ---- una ruta
async function abrirRuta(id) {
  try { pintarRuta((await api('/ruta?id=' + id)).ruta); } catch (err) { if (err.message !== 'sesion') { aviso('msg-lista', err.message, 'err'); $('msg-lista').scrollIntoView({ block: 'center' }); } }
}

function filaAvit(a) {
  const f = document.createElement('div'); f.className = 'avit';
  const n = document.createElement('input'); n.type = 'text'; n.maxLength = 40; n.placeholder = 'Nombre'; n.value = a.name || ''; n.setAttribute('aria-label', 'Nombre del avituallamiento');
  const k = document.createElement('input'); k.type = 'number'; k.step = '0.1'; k.min = '0'; k.inputMode = 'decimal'; k.placeholder = 'Km'; k.value = a.km ?? ''; k.setAttribute('aria-label', 'Kilómetro');
  const x = document.createElement('button'); x.type = 'button'; x.textContent = '×'; x.setAttribute('aria-label', 'Quitar este avituallamiento');
  x.addEventListener('click', () => { f.remove(); sucio = true; });
  f.append(n, k, x);
  return f;
}

function perfilSvg(perfil, avits) {
  const svg = $('r-perfil'); svg.textContent = ''; svg.toggleAttribute('hidden', !perfil || perfil.length < 2);
  if (!perfil || perfil.length < 2) return;
  const W = 320, H = 110, p = 8, dMax = perfil[perfil.length - 1][0] || 1;
  const eles = perfil.map(q => q[1]), eMin = Math.min(...eles), eMax = Math.max(...eles), rango = (eMax - eMin) || 1;
  const X = d => p + (W - 2 * p) * d / dMax, Y = e => H - p - (H - 2 * p) * (e - eMin) / rango;
  const ns = 'http://www.w3.org/2000/svg';
  const area = document.createElementNS(ns, 'polygon');
  area.setAttribute('points', [[0, eMin]].concat(perfil, [[dMax, eMin]]).map(q => X(q[0]).toFixed(1) + ',' + Y(q[1]).toFixed(1)).join(' '));
  area.setAttribute('fill', 'rgba(217,242,74,.28)'); area.setAttribute('stroke', '#d9f24a'); area.setAttribute('stroke-width', '1.5');
  svg.append(area);
  for (const a of avits) {
    const l = document.createElementNS(ns, 'line');
    l.setAttribute('x1', X(a.km).toFixed(1)); l.setAttribute('x2', X(a.km).toFixed(1)); l.setAttribute('y1', p); l.setAttribute('y2', H - p);
    l.setAttribute('stroke', '#f4f7e6'); l.setAttribute('stroke-width', '1.5'); l.setAttribute('stroke-dasharray', '3 3');
    svg.append(l);
  }
}

// lo escrito y sin guardar (nombre y avituallamientos): se perdía al volver, al publicar o al crear la carrera
let sucio = false;
$('r-nombre').addEventListener('input', () => { sucio = true; });
$('r-desn').addEventListener('input', () => { sucio = true; });
$('avits').addEventListener('input', () => { sucio = true; });
window.addEventListener('beforeunload', e => { if (sucio && !$('vista-ruta').hidden) e.preventDefault(); });
async function guardarRuta() {
  const filas = [...document.querySelectorAll('#avits .avit')].map(f => { const [n, k] = f.querySelectorAll('input'); return { name: n.value.trim(), km: k.value }; })
    .filter(a => a.name || a.km !== '');
  sucio = false;      // antes de mandar: lo que se escriba mientras se guarda sigue «sin guardar»
  try { actual = (await post('/ruta', { id: actual.id, nombre: $('r-nombre').value, desnivel_m: $('r-desn').value.trim().replace(/\.(?=\d{3}$)/, '').replace(',', '.'), avituallamientos: filas })).ruta; } catch (e) { sucio = true; throw e; }
  $('r-titulo').textContent = actual.nombre; datosRuta(actual);
  return actual;
}
$('bajar').addEventListener('click', async e => {
  if (!sucio) return;
  e.preventDefault();
  try { await guardarRuta(); location.href = $('bajar').href; } catch (err) { if (err.message !== 'sesion') { aviso('msg-ruta', err.message, 'err'); $('msg-ruta').scrollIntoView({ block: 'center' }); } }
});

const datosRuta = r => { $('r-datos').textContent = km(r.distancia_km) + ' km' + (r.desnivel_m || (r.perfil || []).length > 1 ? ' · +' + miles(r.desnivel_m || 0) + ' m de desnivel' : ' · el GPX no trae altitud'); };
function pintarRuta(r) {
  actual = r; sucio = false;
  $('r-titulo').textContent = r.nombre;
  $('r-nombre').value = r.nombre;
  $('r-desn').value = r.desnivel_m || ''; datosRuta(r);
  perfilSvg(r.perfil, r.avituallamientos);
  const av = $('avits'); av.textContent = '';
  for (const a of r.avituallamientos) av.append(filaAvit(a));
  const s = $('subidas'); s.textContent = ''; $('subidas-tit').textContent = r.subidas.length ? r.subidas.length + (r.subidas.length === 1 ? ' subida' : ' subidas') : 'Subidas';
  if (!r.subidas.length) { const li = document.createElement('li'); li.textContent = 'No se han detectado subidas largas (o el GPX no trae altitud).'; s.append(li); }
  for (const q of r.subidas) {
    const li = document.createElement('li');
    li.textContent = 'Sube ' + q.n + ' · km ' + km(q.inicio) + ' a ' + km(q.fin) + ' · +' + q.desnivel_m + ' m · ' + String(q.pendiente).replace('.', ',') + ' %';
    s.append(li);
  }
  $('bajar').href = base + '/reloj.gpx?id=' + r.id;
  if (!$('d-nombre').value) $('d-nombre').value = acceso.nombre || '';
  aviso('msg-directo', '');
  aviso('msg-ruta', '');
  pintarPublicacion(r);
  ver('ruta');
}

// ---- publicar en la web
function pintarPublicacion(r) {
  $('pub-no').hidden = !!r.publica; $('pub-si').hidden = !r.publica;
  $('pub-ocultar').value = String(r.ocultar_m ?? 0); $('pub-autor').value = r.autor || '';
  $('pub-ver').href = '/r/' + r.id;
  aviso('msg-pub', '');
}
async function publicacion(publica) {
  const b = publica ? $('publicar') : $('despublicar'); b.disabled = true; aviso('msg-pub', publica ? 'Publicando…' : 'Quitando…');
  try {
    if (sucio) await guardarRuta();
    const d = await post('/ruta', { id: actual.id, publica, ocultar_m: Number($('pub-ocultar').value || 0), autor: $('pub-autor').value });
    actual = d.ruta; pintarPublicacion(actual);
    aviso('msg-pub', publica ? 'Publicada. Ya sale en «Rutas y relojes».' : 'Ya no es pública.', 'ok');
  } catch (err) { if (err.message !== 'sesion') aviso('msg-pub', err.message, 'err'); }
  finally { b.disabled = false; }
}
$('publicar').addEventListener('click', () => publicacion(true));
$('despublicar').addEventListener('click', () => { if (confirm('¿Dejar de publicar «' + actual.nombre + '»? Desaparece de «Rutas y relojes».')) publicacion(false); });
$('pub-copiar').addEventListener('click', async () => {
  const url = location.origin + '/r/' + actual.id;
  window.compartirEnlace(actual.nombre, url, $('pub-copiar'), () => aviso('msg-pub', 'Enlace copiado.', 'ok'));
});

$('mas-avit').addEventListener('click', () => { const f = filaAvit({}); $('avits').append(f); f.querySelector('input').focus(); });
let hayDirectos = true;
$('volver').addEventListener('click', () => {
  if (sucio && !confirm('Hay cambios sin guardar en esta ruta. ¿Salir sin guardarlos?')) return;
  sucio = false;
  lista().catch(e => { if (e.message !== 'sesion') { aviso('msg-ruta', e.message, 'err'); alert(e.message); } });
});

$('guardar').addEventListener('click', async () => {
  const b = $('guardar'); b.disabled = true; aviso('msg-ruta', 'Guardando…');
  try {
    // lo elegido en «Publicar» y aún sin publicar no se toca: volvía a «300 m» y se publicaba con menos metros ocultos de los elegidos
    const oculta = $('pub-ocultar').value, firma = $('pub-autor').value;
    const r = await guardarRuta();
    if (sucio) { aviso('msg-ruta', 'Guardado. Lo que has escrito después, aún no.', 'ok'); return; }      // repintar lo borraría
    pintarRuta(r);
    $('pub-ocultar').value = oculta; $('pub-autor').value = firma;
    aviso('msg-ruta', 'Guardado. Ya puedes descargar el GPX.', 'ok');
  } catch (err) { if (err.message !== 'sesion') aviso('msg-ruta', err.message, 'err'); }
  finally { b.disabled = false; }
});

$('borrar').addEventListener('click', async () => {
  if (!confirm('¿Borrar «' + actual.nombre + '»? No se puede deshacer.')) return;
  try { await post('/borrar', { id: actual.id }); sucio = false; await lista(); } catch (err) { if (err.message !== 'sesion') aviso('msg-ruta', err.message, 'err'); }
});

// si ya hay sesión (cookie), se entra directo
const entrarAviso = () => { ver('login'); if (new URLSearchParams(location.search).get('volver') !== null) aviso('msg-login', 'Entra con tu usuario y tu clave para abrir tu panel.', 'ok'); };
// Si no se sabe si hay sesión (sin red, servidor caído) se dice y se reintenta: pedía usuario y código a quien ya estaba dentro
let otraVez = 0;
function arrancar() {
  clearTimeout(otraVez); $('espera-boton').hidden = true; $('espera-txt').textContent = 'Cargando tus carreras…';
  const lento = setTimeout(() => ver('espera'), 1500);
  return api('/yo', AbortSignal.timeout ? { signal: AbortSignal.timeout(15000) } : {}).then(d => d.sesion ? lista() : entrarAviso()).catch(e => {
    if (e.message === 'sesion') return;
    ver('espera'); $('espera-txt').textContent = 'No se han podido cargar tus carreras. Se vuelve a intentar solo.'; $('espera-boton').hidden = false;
    otraVez = setTimeout(arrancar, 15000);
  }).finally(() => clearTimeout(lento));
}
$('espera-boton').addEventListener('click', arrancar);
addEventListener('online', () => { if (!$('vista-espera').hidden) arrancar(); });
arrancar();

// (el enlace de arriba a la derecha —«Entrar», el nombre o «Mi panel»— lo pone marca-usuario.js, igual que en el resto de la web)

// ---------- guía de primera vez y botón «? Ayuda» ----------
const miles = v => String(Math.round(v)).replace(/\B(?=(\d{3})+(?!\d))/g, '.');
let acceso = { caduca: '', dueno: false, usuario: '' };
function textoAcceso() {
  if (acceso.dueno) return 'Eres el dueño: tus rutas no caducan. Si publicas una, sale en «Rutas y relojes»; tus carreras en directo salen en la portada.';
  if (acceso.caduca === '2099-12-31') return 'Tu acceso no caduca. Si publicas una ruta, sale en «Rutas y relojes»; tus carreras en directo, en la portada.';
  return 'Tu acceso vale hasta el ' + fecha(acceso.caduca) + '; después se borra todo lo tuyo. Si necesitas más tiempo, pídele al dueño «+30 días». Si publicas una ruta, sale en «Rutas y relojes»; tus carreras en directo, en la portada.';
}
const GUIA = [
  { t: 'Esto es lo tuyo', sel: () => $('pest-panel'), x: 'En «Mis rutas» subes un recorrido y te lo llevas al reloj. En «Mis carreras» lo corres en directo para que te sigan. Te lo enseño en un minuto.' },
  { t: 'Sube tu recorrido', pest: 'rutas', sel: () => $('gpx').closest('.tarjeta'), x: 'Elige el GPX (de Strava, Komoot, Wikiloc o la web de la carrera), ponle nombre y pulsa «Subir ruta». Dentro, los avituallamientos y el GPX para tu reloj.' },
  { t: 'Ponle día y hora', pest: 'rutas', sel: () => $('lista'), x: 'Abre la ruta y baja a «Correrla en directo». Desde ese momento sale en la portada.' },
  { t: 'Conecta tu móvil', pest: 'carreras', sel: () => document.querySelector('#directos .b-movil') || $('card-directos'), x: 'En la carrera, pulsa «Conectar mi móvil» y sigue los pasos hasta que ponga «Móvil conectado». El día de la carrera solo hay que encenderlo.' },
  { t: 'Que te sigan y que corran contigo', pest: 'carreras', sel: () => document.querySelector('#directos .dir-botones') || $('card-directos'), x: 'A quien te sigue, «Compartir el directo». Si alguien corre contigo, abre «Invitar» y mándale la invitación.' },
  { t: 'Tu acceso', sel: null, x: null },
];
let guiaPaso = -1;
const guiaId = id => document.getElementById(id);
function guiaFoco(el) {
  const f = guiaId('guia-foco'); f.classList.toggle('nada', !(el && el.offsetParent !== null));
  if (el && el.offsetParent !== null) {
    const r = el.getBoundingClientRect(), m = 6;
    Object.assign(f.style, { left: (r.left - m) + 'px', top: (r.top - m) + 'px', width: (r.width + 2 * m) + 'px', height: (r.height + 2 * m) + 'px' });
    guiaId('guia-tarjeta').classList.toggle('arriba', r.top + r.height / 2 > window.innerHeight * 0.55);
  } else {
    Object.assign(f.style, { left: '50%', top: '40%', width: '0px', height: '0px' });
  }
}
function guiaElemento(p) { try { return p.sel ? p.sel() : null; } catch (e) { return null; } }
function guiaMostrar(i) {
  guiaPaso = i;
  const p = GUIA[i];
  if (p.pest) { ver('lista'); window.pestInvitado(p.pest); }
  const el = guiaElemento(p);
  const quieto = window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches;
  if (el && el.offsetParent !== null) el.scrollIntoView({ block: 'center', behavior: quieto ? 'auto' : 'smooth' });
  guiaId('guia-paso').textContent = 'Paso ' + (i + 1) + ' de ' + GUIA.length;
  guiaId('guia-titulo').textContent = p.t;
  guiaId('guia-texto').textContent = p.x === null ? textoAcceso() : p.x;
  guiaId('guia-atras').hidden = i === 0;
  guiaId('guia-saltar').hidden = i === GUIA.length - 1;
  guiaId('guia-sig').textContent = i === GUIA.length - 1 ? 'Entendido' : 'Siguiente ›';
  guiaId('guia-foco').hidden = false; guiaId('guia-tarjeta').hidden = false;
  setTimeout(() => guiaFoco(el), quieto ? 0 : 350);
  guiaId('guia-sig').focus({ preventScroll: true });
}
function guiaCerrar() {
  guiaPaso = -1;
  guiaId('guia-foco').hidden = true; guiaId('guia-tarjeta').hidden = true;
  try { localStorage.setItem('guia_mis_rutas', '1'); } catch (e) {}
  window.scrollTo({ top: 0 });
  guiaId('btn-guia').focus({ preventScroll: true });
}
guiaId('btn-guia').addEventListener('click', () => { 
  if (guiaPaso >= 0) return;
  // la guía va por las listas: con una ruta a medio editar se llevaba lo escrito sin avisar
  if (sucio && !$('vista-ruta').hidden) { if (!confirm('Hay cambios sin guardar en esta ruta. ¿Ver la ayuda sin guardarlos?')) return; sucio = false; }
  guiaMostrar(0);
});
guiaId('guia-saltar').addEventListener('click', guiaCerrar);
guiaId('guia-atras').addEventListener('click', () => guiaMostrar(Math.max(0, guiaPaso - 1)));
guiaId('guia-sig').addEventListener('click', () => guiaPaso >= GUIA.length - 1 ? guiaCerrar() : guiaMostrar(guiaPaso + 1));
document.addEventListener('keydown', e => {
  if (guiaPaso < 0) return;
  if (e.key === 'Escape') { guiaCerrar(); return; }
  if (e.key !== 'Tab') return;
  const bs = [...guiaId('guia-tarjeta').querySelectorAll('button')].filter(b => !b.hidden);
  if (!bs.length) return;
  const i = bs.indexOf(document.activeElement);
  e.preventDefault();
  bs[e.shiftKey ? (i <= 0 ? bs.length - 1 : i - 1) : (i === bs.length - 1 ? 0 : i + 1)].focus();
});
const guiaRepintar = () => { if (guiaPaso >= 0) guiaFoco(guiaElemento(GUIA[guiaPaso])); };
window.addEventListener('scroll', guiaRepintar, { passive: true });
window.addEventListener('resize', guiaRepintar);

// panel del invitado con dos pestañas (Mis carreras · Mis rutas), como el del dueño. Dentro del panel del dueño
// (embebido) solo hacen falta las rutas: sus carreras ya están en su pestaña «Mis carreras».
(function () {
  const v = document.getElementById('vista-lista'), nav = document.getElementById('pest-panel');
  if (!v || !nav) return;
  const poner = p => {
    v.dataset.pest = p;
    const h1 = document.querySelector('.topbar h1'); if (h1 && document.getElementById('vista-login').hidden) h1.textContent = p === 'rutas' ? 'Mis rutas' : 'Mis carreras';
    nav.querySelectorAll('button').forEach(b => b.setAttribute('aria-pressed', String(b.dataset.p === p)));
    if (p === 'rutas') { const d = document.getElementById('propias'); if (d) d.open = true; }
    try { localStorage.setItem('pest.invitado', p); } catch (e) { /* da igual */ }
  };
  nav.addEventListener('click', e => { const b = e.target.closest('button[data-p]'); if (b) poner(b.dataset.p); });
  window.pestInvitado = poner;
  let ini = 'carreras'; try { ini = localStorage.getItem('pest.invitado') || 'carreras'; } catch (e) { /* da igual */ }
  poner(document.documentElement.classList.contains('embebido') ? 'rutas' : ini);
})();

// sin sesión, la página es la de entrar: título «Entrar», sin el «Entrar» de la cabecera (confundía) ni la tarjeta repetida
(function () {
  const h1 = document.querySelector('.topbar h1'), v = document.getElementById('vista-login');
  if (!h1 || !v) return;
  const mira = () => {
    const fuera = !v.hidden;
    h1.textContent = fuera ? 'Entrar' : document.getElementById('vista-lista').dataset.pest === 'rutas' ? 'Mis rutas' : 'Mis carreras';
    const cab = document.querySelector('.cuenta a[href="/mis-rutas.html"]');
    if (cab) cab.style.visibility = fuera ? 'hidden' : '';
    const t = v.querySelector('h2'); if (t) t.hidden = fuera;
  };
  new MutationObserver(mira).observe(v, { attributes: true, attributeFilter: ['hidden'] }); mira(); setTimeout(mira, 800);
})();
