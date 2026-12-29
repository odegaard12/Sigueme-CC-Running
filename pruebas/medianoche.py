"""La carrera sale a las 23:40, no llega señal y pasa la medianoche: sigue siendo la carrera de ahora en la portada, en su página y en
el panel. A la mañana siguiente, ya no. Necesita Playwright (no corre en la CI).
El reloj se mueve de verdad: el servidor y el navegador creen que son las 00:10."""
import atexit, hashlib, json, os, shutil, subprocess, sys, time, urllib.request
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo
from playwright.sync_api import sync_playwright

from comun import RAIZ, carpeta, gpx_inventado, puerto_libre, terminar
W = carpeta('medianoche', ('carrera.json', 'aid_stations.json'))
for f in [*RAIZ.glob('*.html'), *RAIZ.glob('*.js'), *RAIZ.glob('*.css')]: shutil.copy(f, W / f.name)
malos = []
def ok(c, t):
    print('OK ' if c else 'MAL', t, flush=True)
    if not c: malos.append(t)
ZONA = ZoneInfo('Europe/Madrid'); hoy = datetime.now(ZONA).replace(hour=0, minute=10, second=0, microsecond=0) + timedelta(days=1); ayer = hoy - timedelta(days=1)
c = json.loads((W / 'carrera.json').read_text(encoding='utf-8')); c.update(nombre='Nocturna de Prueba', fecha=ayer.strftime('%Y-%m-%d'), hora_salida='23:40', zona_horaria='Europe/Madrid')
(W / 'carrera.json').write_text(json.dumps(c), encoding='utf-8')
(W / 'reloj.py').write_text('''import datetime as d, runpy, sys, time
S = float(sys.argv[1]); sys.argv = sys.argv[2:]; t0 = time.time; time.time = lambda: t0() + S
class D(d.datetime):
    @classmethod
    def now(cls, tz=None): return cls.fromtimestamp(time.time(), tz)
d.datetime = D; runpy.run_path(sys.argv[0], run_name='__main__')''', encoding='utf-8')
sys.path.insert(0, str(W / 'herramientas'))
import directos as dm, invitados as inv, plan_avisos as pa, preparar_ruta as pr
R = str(W); codigo = inv.crear(R, 'ana', 30, 'Ana'); det = inv.crear_ruta(R, 'ana', 'Ruta', gpx_inventado(km=10), pr.preparar, pa.calcular)
varios, _ = dm.crear(R, 'ana', 'Ana', inv._leer_ruta(R, 'ana', det['id']), ayer.strftime('%Y-%m-%d'), '23:40', pa.calcular)
sal = os.urandom(16)
env = dict(os.environ, ADMIN_USER='prueba', BIND_HOST='127.0.0.1', PYTHONIOENCODING='utf-8',
           ADMIN_HASH='scrypt:' + sal.hex() + ':' + hashlib.scrypt(b'clave', salt=sal, n=2**14, r=8, p=1, dklen=32).hex())
def servidor(cuando):
    puerto = puerto_libre(); u = f'http://127.0.0.1:{puerto}'
    s = subprocess.Popen([sys.executable, 'reloj.py', str(cuando.timestamp() - time.time()), 'server.py', str(puerto)], cwd=W, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL); atexit.register(s.terminate)
    for _ in range(60):
        try: urllib.request.urlopen(u + '/robots.txt', timeout=1); break
        except Exception: time.sleep(0.3)
    return s, u
with sync_playwright() as p:
    b = p.chromium.launch(); fallos = []
    def pag(cuando):
        g = b.new_context(viewport={'width': 390, 'height': 844}, locale='es-ES', reduced_motion='reduce', service_workers='block').new_page()
        g.on('pageerror', lambda e: fallos.append(str(e)[:150])); g.clock.install(time=cuando); return g
    def panel(u, cuando):
        g = pag(cuando); g.goto(u + '/mis-rutas.html'); g.fill('#usuario', 'prueba'); g.fill('#codigo', 'clave'); g.press('#codigo', 'Enter'); g.wait_for_url('**/hoy.html*', timeout=20000)
        g.wait_for_selector('#sec-hoy h1'); g.wait_for_timeout(500); return g
    srv, U = servidor(hoy); d = json.load(urllib.request.urlopen(U + '/api/carreras'))
    ok((d['proxima'] or {}).get('nombre') == c['nombre'], 'a las 00:10 la portada la sigue anunciando')
    g = pag(hoy); g.goto(U + '/inicio'); g.wait_for_function("() => document.getElementById('hero-pill').textContent.includes('·')", timeout=20000); t = g.inner_text('#hero-pill') + ' / ' + g.inner_text('#hero-linea')
    ok('sin señal todavía' in t.lower() and '23:40' in t, f'  y dice que aún no hay señal: {t}')
    g = pag(hoy); g.goto(U + '/d/' + varios['id']); g.wait_for_selector('.cara'); ok(g.inner_text('#estado').lower() == 'sin señal todavía', '  el directo de varios también')
    g = pag(hoy); g.goto(U + '/mis-rutas.html'); g.fill('#usuario', 'ana'); g.fill('#codigo', codigo); g.press('#codigo', 'Enter'); g.wait_for_selector('#directos .dir-botones', timeout=20000); ok('sin señal todavía' in g.inner_text('#directos').lower(), '  y «Mis carreras» del invitado')
    g = pag(hoy); g.goto(U + '/index.html', wait_until='domcontentloaded'); g.wait_for_function("() => document.getElementById('estado-carrera').textContent", timeout=30000)
    t = g.inner_text('#estado-carrera'); ok('aún no ha llegado ninguna señal' in t, f'su página dice que espera señal, no que fue ayer: {t}')
    ok(g.inner_text('#pill-estado').lower() == 'sin señal', '  y arriba, «Sin señal»')
    g = panel(U, hoy); t = g.inner_text('#sec-hoy'); ok(c['nombre'].lower() in t.lower() and 'cerrarla' not in t.lower(), 'panel, «Hoy»: no pide cerrarla')
    g.evaluate("() => { location.hash = 'carrera'; }"); g.wait_for_selector('#c-prox'); ok('sin cerrar' not in g.inner_text('#c-prox').lower(), 'panel, «Mis carreras»: tampoco sale «sin cerrar»')
    # la ficha: un límite escrito como hora no se guarda a medias, y no se empieza con cambios sin guardar
    g.click('#c-prox [data-abrir]'); g.wait_for_selector('#c-guardar'); g.click('#c-mas summary'); avisos = []; g.on('dialog', lambda x: (avisos.append(x.message), x.dismiss()))
    g.fill('#c-lim', '5:30'); g.click('#c-empezar'); g.wait_for_timeout(300); ok(not avisos, 'con cambios sin guardar no deja empezar')
    g.click('#c-guardar'); g.wait_for_timeout(1200); ok(json.loads((W / 'carrera.json').read_text(encoding='utf-8')).get('limite_h') == c.get('limite_h') and '5:30' in g.inner_text('body'), 'límite «5:30»: avisa y no guarda 5 horas')
    srv.terminate(); tarde = hoy + timedelta(hours=8); srv, U = servidor(tarde)
    ok(json.load(urllib.request.urlopen(U + '/api/carreras'))['proxima'] is None, 'a las 8:10 ya no se anuncia')
    g = pag(tarde); g.goto(U + '/index.html', wait_until='domcontentloaded'); g.wait_for_function("() => document.getElementById('estado-carrera').textContent", timeout=30000)
    ok('Esta carrera fue el' in g.inner_text('#estado-carrera'), '  su página dice qué día fue')
    ok('cerrarla' in panel(U, tarde).inner_text('#sec-hoy').lower(), '  y el panel pide cerrarla')
    ok(not fallos, f'sin errores de JavaScript {fallos}')
    terminar(malos)
