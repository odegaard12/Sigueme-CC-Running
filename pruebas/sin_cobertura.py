"""La web sin cobertura: las páginas ya vistas se abren, la copia no acumula versiones viejas y al volver la red se recuperan solas
(Playwright; no corre en la CI). Servidor local, datos inventados."""
import atexit, pathlib, shutil, subprocess, sys, time, urllib.request
from playwright.sync_api import sync_playwright

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from comun import RAIZ, carpeta, gpx_inventado, puerto_libre
W = carpeta('sinred', ('carrera.json', 'route.geojson', 'aid_stations.json', 'elevation.json'))
for f in [*RAIZ.glob('*.html'), *RAIZ.glob('*.js'), *RAIZ.glob('*.css'), *RAIZ.glob('*.png')]:
    if not (W / f.name).exists(): shutil.copy(f, W / f.name)
sys.path.insert(0, str(W / 'herramientas'))
import invitados as inv, plan_avisos as pa, preparar_ruta as pr
malos = []
def ok(c, t):
    print('OK ' if c else 'MAL', t, flush=True)
    if not c: malos.append(t)

inv.crear(str(W), 'ana', 30, 'Ana')
det = inv.crear_ruta(str(W), 'ana', 'Vuelta del faro', gpx_inventado(km=12), pr.preparar, pa.calcular)
PORT = puerto_libre(); U = f'http://127.0.0.1:{PORT}'
srv = subprocess.Popen([sys.executable, 'server.py', str(PORT)], cwd=W, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
atexit.register(srv.terminate)
for _ in range(60):
    try: urllib.request.urlopen(U + '/robots.txt', timeout=1); break
    except Exception: time.sleep(0.3)

with sync_playwright() as p:
    b = p.chromium.launch(); cx = b.new_context(viewport={'width': 390, 'height': 844}, locale='es-ES'); g = cx.new_page(); g.set_default_timeout(20000)
    # sin haber entrado nunca y sin red a mitad: se recupera sola
    g.route('**/api/rutas-publicas', lambda r: r.abort())
    g.goto(U + '/rutas', wait_until='domcontentloaded'); g.wait_for_selector('#sin-rutas:has-text("No se han podido cargar")'); g.unroute('**/api/rutas-publicas')
    with g.expect_navigation(): g.evaluate("dispatchEvent(new Event('online'))")
    ok(True, 'Rutas: al volver la red se carga sola')
    # el service worker, ya al mando
    g.evaluate("navigator.serviceWorker.ready.then(() => 1)"); g.goto(U + '/rutas', wait_until='load'); g.wait_for_function('!!navigator.serviceWorker.controller')
    g.goto(U + '/inicio', wait_until='load'); g.wait_for_timeout(1500)
    r = g.evaluate("""async () => { const pide = v => fetch('/rutas.js?v=' + v).then(r => r.status); await pide(901); await pide(902); await new Promise(o => setTimeout(o, 800));
      const c = await caches.open((await caches.keys()).find(k => k.endsWith('-datos')));
      return (await c.keys()).map(k => k.url).filter(u => u.includes('/rutas.js')); }""")
    ok(len(r) == 1 and r[0].endswith('v=902'), f'de cada fichero solo se guarda la última versión ({len(r)})')
    cx.set_offline(True)
    ok(g.evaluate("fetch('/rutas.js?v=77').then(r => r.status, () => 0)") == 200, 'sin red, si falta esa versión sirve la que haya')
    g.goto(U + '/rutas', wait_until='domcontentloaded'); ok(g.locator('.pestanas-sitio a').count() == 3 and 'Sin conexión' not in g.title(), 'sin red, una página ya vista se abre')
    cx.set_offline(False)
    # «Compartir» con dos toques seguidos
    g.goto(U + '/inicio', wait_until='domcontentloaded')
    t = g.evaluate("""async () => { Object.defineProperty(navigator, 'share', { value: undefined, configurable: true });
      Object.defineProperty(navigator, 'clipboard', { value: { writeText: async () => {} }, configurable: true });
      const b = document.createElement('button'); b.textContent = 'Compartir'; await compartirEnlace('a', 'b', b); await compartirEnlace('a', 'b', b); const ya = b.textContent;
      await new Promise(o => setTimeout(o, 2800)); return [ya, b.textContent]; }""")
    ok(t == ['Enlace copiado', 'Compartir'], f'«Compartir» con dos toques vuelve a su texto {t}')
    b.close()
print('\n' + ('TODO BIEN' if not malos else f'FALLOS: {len(malos)}'))
sys.exit(1 if malos else 0)
