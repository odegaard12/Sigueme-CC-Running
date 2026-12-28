"""Con un 4G lento, ninguna página pega saltos al llegar los datos (CLS < 0,1), todas acaban de cargar y en el mapa cada marca tiene su
nombre para un lector de pantalla. En un móvil simulado (Playwright; no corre en la CI).
Uso: python pruebas/saltos.py [parte de la dirección, p. ej. previa] [prefijo de las capturas]"""
import atexit, os, pathlib, shutil, subprocess, sys, time, urllib.request
from datetime import datetime, timedelta
from playwright.sync_api import sync_playwright

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from comun import RAIZ, carpeta, gpx_inventado, puerto_libre, terminar
W = carpeta('saltos', ('carrera.json', 'route.geojson', 'aid_stations.json', 'elevation.json'))
for f in [*RAIZ.glob('*.html'), *RAIZ.glob('*.js'), *RAIZ.glob('*.css'), *RAIZ.glob('*.png')]:
    shutil.copy(f, W / f.name)
sys.path.insert(0, str(W / 'herramientas'))
import directos as dm, invitados as inv, plan_avisos as pa, preparar_ruta as pr
malos = []
def ok(c, t):
    print('OK ' if c else 'MAL', t, flush=True)
    if not c: malos.append(t)

inv.crear(str(W), 'ana', 30, 'Ana')
det = inv.crear_ruta(str(W), 'ana', 'Ruta del Mirador de los Tres Valles', gpx_inventado(km=12), pr.preparar, pa.calcular)
inv.guardar_ruta(str(W), 'ana', det['id'], publica=True, ocultar_m=300, autor='Ana', avituallamientos=[{'name': 'Fuente', 'km': 5}])
manana = datetime.now(dm.ZoneInfo(dm.ZONA)) + timedelta(days=1)
c, _ = dm.crear(str(W), 'ana', 'Ana', inv._leer_ruta(str(W), 'ana', det['id']), manana.strftime('%Y-%m-%d'), '10:00', pa.calcular)

PORT = puerto_libre(); U = f'http://127.0.0.1:{PORT}'
srv = subprocess.Popen([sys.executable, 'server.py', str(PORT)], cwd=W, env=dict(os.environ, BIND_HOST='127.0.0.1', PYTHONIOENCODING='utf-8'), stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
atexit.register(srv.terminate)
for _ in range(60):
    try: urllib.request.urlopen(U + '/robots.txt', timeout=1); break
    except Exception: time.sleep(0.3)
publica = __import__('json').load(urllib.request.urlopen(U + '/api/rutas-publicas'))['rutas'][0]['id']

MIDE = '''() => { window.__c = 0; window.__s = []; new PerformanceObserver(l => { for (const e of l.getEntries()) if (!e.hadRecentInput) { __c += e.value;
  __s.push(e.sources.slice(0, 2).map(s => s.node ? s.node.nodeName + '.' + (s.node.className || s.node.id || (s.node.parentElement || {}).id) + ' ' + Math.round(s.previousRect.y) + '→' + Math.round(s.currentRect.y) + ' alto ' + Math.round(s.previousRect.height) + '→' + Math.round(s.currentRect.height) : '?').join(',')); } }).observe({ type: 'layout-shift', buffered: true }); }'''
def media_ruta(r):      # la muestra es circular: hasta la mitad, la salida y la meta quedan en sitios distintos
    q = r.fetch(); d = q.json(); g = d['features'][0]['geometry']; g['coordinates'] = g['coordinates'][:len(g['coordinates']) // 2]
    r.fulfill(response=q, json=d)
with sync_playwright() as p:
    b = p.chromium.launch(); solo = sys.argv[1] if len(sys.argv) > 1 else ''
    for ruta, señal in (('/inicio', '#hero-boton'), ('/rutas', '#rutas article'), ('/r/' + publica, '#cifras'), ('/d/' + c['id'], '.corredor, #tira button'), ('/index.html?previa', '#map3d canvas')):
        if solo not in ruta: continue
        x = b.new_context(viewport={'width': 390, 'height': 844}, locale='es-ES', is_mobile=True, has_touch=True, service_workers='block'); g = x.new_page(); err = []
        g.on('pageerror', lambda e: err.append(str(e)[:120])); g.add_init_script('(' + MIDE + ')()')
        n = x.new_cdp_session(g); n.send('Network.enable'); n.send('Network.emulateNetworkConditions', {'offline': False, 'latency': 200, 'downloadThroughput': 200000, 'uploadThroughput': 90000})
        if 'previa' in ruta: g.route('**/route.geojson*', media_ruta)
        g.goto(U + ruta, wait_until='domcontentloaded', timeout=60000); g.wait_for_selector(señal, timeout=40000); g.wait_for_timeout(1800)
        s, de = g.evaluate('() => [__c, __s]')
        ok(s < 0.1 and not err and not g.locator('.esperando').count(), f'{ruta.split("?")[0][:12]}: sin saltos al cargar ({s:.3f}) {de[:3] if s >= .1 else ""} {err}')
        ok(g.locator('main').count() == 1, '   con su zona principal')
        if len(sys.argv) > 2: g.screenshot(path=f'{sys.argv[2]}-{ruta[1:3].strip('/')}.png')
        if 'previa' in ruta:
            g.wait_for_selector('.aid-pin', timeout=30000, state='attached')
            nom = g.eval_on_selector_all('.aid-pin', 'e => e.map(x => x.getAttribute("aria-label"))')
            letras = g.eval_on_selector_all('.aid-pin', 'e => Object.fromEntries(e.map(x => [x.getAttribute("aria-label"), x.textContent.trim()]))')
            ok(letras.get('Salida') == 'S' and letras.get('Meta') == 'M', f"   la salida lleva una S y la meta una M: {letras.get('Salida')} y {letras.get('Meta')}")
            ok(nom and 'Map marker' not in nom and all(nom), f'   las marcas del mapa dicen qué son: {nom[:3]}')
        x.close()
    terminar(malos)
