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
// La cookie solo la puede quitar el servidor: sin red no se finge que se ha salido (en un móvil prestado, el siguiente entraba)
window.cerrarSesion = async function (url) {
  let r = null;
  try { r = await fetch(url, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: '{}' }); } catch (e) { /* sin red */ }
  if (!r || (!r.ok && r.status !== 403)) throw new Error('Sin conexión: la sesión sigue abierta. Prueba otra vez con red.');
  window.limpiarCuenta();
};
// Compartir: el menú del móvil; si no hay, se copia; y si tampoco se puede, se enseña para copiarlo a mano
window.compartirEnlace = async function (titulo, url, b, hecho) {
  if (navigator.share) { try { await navigator.share({ title: titulo, url }); return; } catch (e) { if (e.name === 'AbortError') return; } }
  try {
    await navigator.clipboard.writeText(url);
    if (typeof hecho === 'function') return hecho();
    const antes = b.textContent; b.textContent = hecho || 'Enlace copiado'; setTimeout(() => { b.textContent = antes; }, 2500);
  } catch (e) { prompt('Copia este enlace:', url); }
};
// ¿Este navegador sigue pudiendo recibir avisos? (se quita el permiso en los ajustes y el botón seguía diciendo «activados»)
window.avisosVivos = async function () {
  try {
    if (!('Notification' in window) || Notification.permission !== 'granted') return false;
    const reg = await navigator.serviceWorker.getRegistration('/avisos/');
    return !!(reg && await reg.pushManager.getSubscription());
  } catch (e) { return false; }
};
window.marcaUsuario = function () {
  fetch('/api/invitado/yo', { credentials: 'same-origin' }).then(r => r.ok ? r.json() : {}).then(d => {
    const entrar = document.querySelector('.barra nav a[href="/mis-rutas.html"], .barra-cartel nav a[href="/mis-rutas.html"], .cd-entrar-w a[href="/mis-rutas.html"]');
    if (d && d.dueno) {                     // el dueño: «Mi panel» (sus rutas están dentro del panel)
      if (entrar) {
        const nav = entrar.parentElement, aqui = location.pathname;
        nav.textContent = '';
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
              const falta = !(P.nombre && P.fecha && P.hora_salida) || !P.ruta_km || (P.ruta_km && !P.avisos) || !P.id_largo || !(L.gps_t || P.app_at) || P.resultado_pendiente;
              if (!falta) return;
              const d = document.createElement('span'); d.title = 'Falta algo por preparar';
              d.style.cssText = 'display:inline-block;width:8px;height:8px;border-radius:50%;background:#ff5a4e;margin-left:6px;vertical-align:2px';
              a.append(d);
            }).catch(() => {});
        }
        nav.append(a);
      }
      return;
    }
    if (!d || !d.usuario) return;
    const donde = entrar || document.querySelector('.marca, .marca-cartel');
    if (donde) { donde.textContent = d.usuario; donde.href = '/mis-rutas.html'; donde.title = 'Tu perfil: Mis carreras'; }
  }).catch(() => {});
};
window.marcaUsuario();

// ● EN DIRECTO en el menú de arriba de TODAS las páginas mientras la carrera está en marcha (lo dice el servidor: salida
// dada, sin meta y dentro de su límite). Lleva al directo («/» redirige a él).
(function () {
  if (!document.getElementById('estilo-en-directo')) {
    const st = document.createElement('style'); st.id = 'estilo-en-directo';
    st.textContent = '.en-directo{display:inline-flex!important;align-items:center;gap:7px;flex:none!important;color:#d9f24a!important;font-weight:800!important;text-decoration:none;white-space:nowrap}' +
      '.en-directo i{width:8px;height:8px;border-radius:50%;background:#ff5a4e;box-shadow:0 0 0 3px rgba(255,90,78,.25);animation:latido-dir 1.4s ease-in-out infinite}' +
      '@keyframes latido-dir{50%{opacity:.25}}@media (prefers-reduced-motion:reduce){.en-directo i{animation:none}}';
    document.head.append(st);
  }
  fetch('/live.json?_=' + Math.floor(Date.now() / 30000), { cache: 'no-store' }).then(r => r.ok ? r.json() : null).then(L => {
    if (!L || !L.en_marcha) return;
    document.querySelectorAll('.pestanas-sitio, .cab nav').forEach(nav => {
      if (nav.querySelector('.en-directo')) return;
      const a = document.createElement('a'); a.className = 'en-directo'; a.href = '/';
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
    aviso.style.cssText = 'position:fixed;left:12px;right:12px;bottom:calc(12px + env(safe-area-inset-bottom));z-index:50;display:flex;align-items:center;gap:12px;padding:12px 14px;border-radius:14px;background:#1f2622;color:#eef1ea;font:600 .92rem/1.35 system-ui,sans-serif;box-shadow:0 8px 24px rgba(0,0,0,.45)';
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

// «Privacidad» en el pie de todas las páginas (menos dentro del panel)
(function () {
  if (window.parent !== window || location.pathname === '/privacidad' || location.pathname === '/hoy.html') return;
  let pie = document.querySelector('footer');
  if (!pie) { const m = document.querySelector('main'); if (!m) return; pie = document.createElement('footer'); pie.className = 'pie'; m.after(pie); }
  const a = document.createElement('a'); a.href = '/privacidad'; a.textContent = 'Privacidad y cookies'; a.className = 'pie-priv'; pie.append(a);
})();

// la web sin cobertura: el service worker se instala desde aquí porque esta cabecera está en todas las páginas
if ('serviceWorker' in navigator) navigator.serviceWorker.register('/sw.js').catch(() => {});
