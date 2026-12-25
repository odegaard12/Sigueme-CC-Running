"""Móvil estrecho y letra grande: nada se sale, se corta ni pisa a lo de al lado, con una carrera en directo (la cabecera más llena).
Va sobre la demostración ya generada:  python demo/generar.py sitio && python pruebas/pantalla_estrecha.py sitio [ancho] [carpeta para capturas]
⚠️ Se mide contra screen.width: si algo se sale, el navegador del móvil ensancha la página y con ella innerWidth, y todo parece caber."""
import functools, http.server, os, pathlib, sys, threading
from playwright.sync_api import sync_playwright

sys.stdout.reconfigure(encoding='utf-8')
SITIO = pathlib.Path(sys.argv[1]); ANCHO = int(sys.argv[2]) if len(sys.argv) > 2 else 320; FOTOS = pathlib.Path(sys.argv[3]) if len(sys.argv) > 3 else None
class H(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a): pass
    def copyfile(self, a, b):
        try: super().copyfile(a, b)
        except ConnectionError: pass                 # la página se cerró a media descarga
srv = http.server.ThreadingHTTPServer(('127.0.0.1', 0), functools.partial(H, directory=str(SITIO))); threading.Thread(target=srv.serve_forever, daemon=True).start()
D = f'http://127.0.0.1:{srv.server_port}/demo/'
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
rel = lambda patron: [p.parent.relative_to(SITIO / 'demo').as_posix() + '/' for p in sorted((SITIO / 'demo').glob(patron))]
PAGINAS = ['inicio/', 'index.html', 'carreras/', 'rutas/', 'pulseras/', 'privacidad/', 'mis-rutas.html', 'hoy.html', 'hoy.html#carrera', 'hoy.html#rutas', 'hoy.html#cuenta',
           *rel('d/*/index.html'), *rel('r/*/index.html')[:1], *rel('20*/index.html')[:1]]
PAGINAS = [u for u in PAGINAS if os.environ.get('SOLO', '') in u and (lambda f: f.is_file() or (f / 'index.html').is_file())(SITIO / 'demo' / u.split('#')[0])]
malos = 0
with sync_playwright() as p:
    b = p.chromium.launch(); g = b.new_context(viewport={'width': ANCHO, 'height': 640}, locale='es-ES', is_mobile=True, has_touch=True, reduced_motion='reduce').new_page()
    for u in PAGINAS:
        g.goto('about:blank'); g.goto(D + u, wait_until='domcontentloaded', timeout=30000); g.wait_for_timeout(1300)
        for letra in (100, 130):
            g.evaluate(f"document.documentElement.style.fontSize = '{letra}%'"); g.wait_for_timeout(150)
            r = g.evaluate(MIDE); malos += len(r); print('MAL' if r else 'OK ', f'{u} letra {letra} %', *('\n     ' + x for x in r), flush=True)
            if FOTOS: g.screenshot(path=str(FOTOS / f"x{ANCHO}-{u.replace('/', '-').replace('#', '-').strip('-')}-{letra}.png"))
    b.close()
print('\n' + ('TODO BIEN' if not malos else f'FALLOS: {malos}'))
sys.exit(1 if malos else 0)
