"""Lo común de las pruebas: una carpeta limpia con la web del repo y un GPX
inventado (nunca una ruta real: el repo es público)."""
import atexit, base64, math, os, pathlib, shutil, socket, sys, tempfile

RAIZ = pathlib.Path(__file__).resolve().parents[1]
WEB = ('server.py', 'index.html', 'app.js', 'sw.js', 'admin.html', 'robots.txt', 'rider.png',
       'favicon.png', 'app.html', 'app-enlace.js', 'og.jpg', 'manifest.webmanifest', 'icon-192.png', 'mis-rutas.html', 'rutas.html', 'rutas.js', 'mis-rutas.js', 'inicio.html', 'pulseras.html', 'inicio.js', 'ruta.html', 'ruta.js', 'cartel.css', 'directo.css', 'mapa.css', 'menu.css', 'cartel-panel.css', 'relojes.js', 'directo.html', 'directo.js', 'directo-movil.js', 'privacidad.html', 'avisos-movil.js', 'marca-usuario.js', 'foto-corredor.js')


# unas claves de avisos inventadas pero con la forma de las de verdad (un punto de la curva y 16 bytes)
CLAVES_PUSH = {'p256dh': base64.urlsafe_b64encode(b'\x04' + b'\x01' * 64).decode().rstrip('='), 'auth': base64.urlsafe_b64encode(b'\x02' * 16).decode().rstrip('=')}


def carpeta(prefijo, datos=('carrera.json',)):
    """Carpeta temporal con la web, lib/, herramientas/ y los datos de ejemplo pedidos."""
    w = pathlib.Path(tempfile.mkdtemp(prefix='sigueme-' + prefijo + '-'))
    # se borra al acabar la prueba: dentro quedan claves de prueba (.app_secret, suscripciones)
    atexit.register(shutil.rmtree, w, True)
    for f in WEB + tuple(datos):
        if (RAIZ / f).exists():
            shutil.copy(RAIZ / f, w / f)
    shutil.copytree(RAIZ / 'lib', w / 'lib')
    shutil.copytree(RAIZ / 'herramientas', w / 'herramientas')
    if (RAIZ / 'fonts').exists():
        shutil.copytree(RAIZ / 'fonts', w / 'fonts')
    return w


def gpx_inventado(km=100, lat0=40.6, lon0=-4.2):
    """Bucle de ~km kilómetros por el centro de la península, con subidas y
    bajadas: lo bastante largo y movido para que el plan tenga avisos."""
    n = int(km / 0.05)
    r = km / (2 * math.pi) / 111.2
    pts = []
    for i in range(n + 1):
        a = 2 * math.pi * i / n
        ele = 700 + 250 * math.sin(a * 5) + 80 * math.sin(a * 17)
        pts.append(f'<trkpt lat="{lat0 + r * math.sin(a):.6f}" lon="{lon0 + r * (1 - math.cos(a)) / math.cos(math.radians(lat0)):.6f}">'
                   f'<ele>{ele:.1f}</ele></trkpt>')
    return ('<?xml version="1.0"?><gpx xmlns="http://www.topografix.com/GPX/1/1"><trk><trkseg>'
            + ''.join(pts) + '</trkseg></trk></gpx>').encode()


def terminar(malos):
    """Fin de una prueba con navegador, sin cerrarlo: con el PC cargado, cerrarlo tardaba minutos y tapaba el resultado."""
    print('\n' + ('TODO BIEN' if not malos else f'FALLOS: {len(malos)}\n- ' + '\n- '.join(malos))); sys.stdout.flush()
    atexit._run_exitfuncs()                 # para el servidor y borra la carpeta de la prueba
    os._exit(1 if malos else 0)


def puerto_libre():
    s = socket.socket()
    s.bind(('127.0.0.1', 0))
    p = s.getsockname()[1]
    s.close()
    return p


# lo que se sale de la pantalla o de su hueco (contra screen.width: innerWidth crece con lo que se sale)
MIDE = r"""() => { const W = screen.width, m = new Set();
  const nombre = e => e.tagName.toLowerCase() + (e.id ? '#' + e.id : '.' + String(e.className).split(' ')[0]) + ' «' + (e.innerText || '').slice(0, 26).replace(/\s+/g, ' ') + '»';
  const fuera = 'svg,canvas,.maplibregl-map,.leaflet-container,[hidden],.tira';
  for (const e of document.querySelectorAll('body *')) {
    const r = e.getBoundingClientRect(), c = getComputedStyle(e);
    if (!r.width || !r.height || c.visibility === 'hidden' || c.opacity === '0' || e.closest(fuera)) continue;
    let rueda = false; for (let p = e; p && p !== document.body; p = p.parentElement) if (/auto|scroll/.test(getComputedStyle(p).overflowX)) rueda = true;
    if (rueda) continue;
    if (r.right > W + 1 || r.left < -1) m.add('se sale ' + nombre(e) + ' hasta ' + Math.round(r.right));
    if (c.display === 'inline') continue;
    for (const t of e.childNodes) {
      if (t.nodeType !== 3 || !t.data.trim()) continue;
      const g = document.createRange(); g.selectNodeContents(t); const q = g.getBoundingClientRect();
      if (q.right > r.right + 2 && c.textOverflow !== 'ellipsis') m.add('texto fuera de su hueco ' + nombre(e));
    }
    for (const s of e.children) if (getComputedStyle(s).display === 'inline' && s.innerText && s.getBoundingClientRect().right > r.right + 2 && c.textOverflow !== 'ellipsis') m.add('texto fuera de su hueco ' + nombre(s));
  }
  return [...m].slice(0, 8); }"""
