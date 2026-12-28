"""Nombres larguísimos, 30 corredores y cifras de ultratrail: nada se sale, se pisa ni da error en ninguna página.
python pruebas/datos_extremos.py [ancho] [carpeta para capturas]     (Playwright; servidor local, datos inventados)"""
import atexit, hashlib, json, os, pathlib, shutil, subprocess, sys, time, urllib.request
from datetime import datetime, timedelta

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from comun import MIDE, RAIZ, carpeta, gpx_inventado, puerto_libre
from playwright.sync_api import sync_playwright
ANCHO = int(sys.argv[1]) if len(sys.argv) > 1 else 360; FOTOS = pathlib.Path(sys.argv[2]) if len(sys.argv) > 2 else None
W = carpeta('extremos'); R = str(W)
for f in [*RAIZ.glob('*.html'), *RAIZ.glob('*.js'), *RAIZ.glob('*.css'), *RAIZ.glob('*.png')]:
    if not (W / f.name).exists(): shutil.copy(f, W / f.name)
sys.path.insert(0, str(W / 'herramientas'))
import directos as dm, invitados as inv, plan_avisos as pa, preparar_ruta as pr
os.fsync = lambda fd: None
LARGO = 'Ultramaratón Transfronterizo de las Siete Sierras Inventadas'; PEGADO = 'Superultramegatransintercontinentalísimamente' + 'X' * 15
GENTE = ['MaximilianoHermenegildoBartolo', 'María de los Ángeles Fernández', '🏃‍♀️ Noa 🏔️', 'Ü', '<b>Ana</b> & "Luis"'] + [f'Corredor {i}' for i in range(6, 31)]
ahora = datetime.now(dm.ZoneInfo(dm.ZONA)).replace(second=0, microsecond=0)
cuando = lambda **k: ((ahora + timedelta(**k)).strftime('%Y-%m-%d'), (ahora + timedelta(**k)).strftime('%H:%M'))
clave = inv.crear(R, 'maximilianohermenegi', 30, 'Maximiliano Hermenegildo Bartolomé Fdez'); G = gpx_inventado(km=213)
ids = []
for quien, nombre in (('maximilianohermenegi', LARGO), ('maximilianohermenegi', PEGADO), (inv.DUENO, PEGADO)):
    x = inv.crear_ruta(R, quien, nombre, G, pr.preparar, pa.calcular)
    inv.guardar_ruta(R, quien, x['id'], publica=True, ocultar_m=0, autor=GENTE[0], avituallamientos=[{'name': 'AvituallamientoDeFontesalgueiroDeAbaixo' if k % 2 else 'Área recreativa del embalse de las Nieves', 'km': k * 20} for k in range(1, 11)])
    ids.append(x['id'])
r = inv._leer_ruta(R, 'maximilianohermenegi', ids[0]); r2 = inv._leer_ruta(R, 'maximilianohermenegi', ids[1])
c, yo = dm.crear(R, 'maximilianohermenegi', GENTE[0], r, *cuando(hours=-5), pa.calcular); s0 = dm.salida(c).timestamp()
todos = [yo] + [dm.unirse(R, c['id'], c['invitacion'], n) for n in GENTE[1:]]
for i, co in enumerate(todos[:-3]):
    dm.recibir(R, co['ident'], [{'t': s0 + k * 60, 'lat': q[1], 'lon': q[0], 'bateria': 5} for k in range(0, 296, 3) for q in [c['coords'][int(k * (2.6 - i * .05)) % len(c['coords'])]]])
dm.retirar(R, todos[3]['ident'])
c2, _ = dm.crear(R, 'maximilianohermenegi', GENTE[0], r2, *cuando(days=9), pa.calcular); dm.crear(R, inv.DUENO, GENTE[1], inv._leer_ruta(R, inv.DUENO, ids[2]), *cuando(days=300), pa.calcular)

sal = os.urandom(16); PORT = puerto_libre(); U = f'http://127.0.0.1:{PORT}'
env = dict(os.environ, ADMIN_USER='prueba', BIND_HOST='127.0.0.1', PYTHONIOENCODING='utf-8', ADMIN_HASH='scrypt:' + sal.hex() + ':' + hashlib.scrypt(b'clave', salt=sal, n=2**14, r=8, p=1, dklen=32).hex())
srv = subprocess.Popen([sys.executable, 'server.py', str(PORT)], cwd=W, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL); atexit.register(srv.terminate)
for _ in range(60):
    try: urllib.request.urlopen(U + '/robots.txt', timeout=1); break
    except Exception: time.sleep(0.3)
def pide(ruta, cuerpo, gal='', tipo='application/json'):
    with urllib.request.urlopen(urllib.request.Request(U + ruta, cuerpo if isinstance(cuerpo, bytes) else json.dumps(cuerpo).encode(), {'Content-Type': tipo, 'Origin': U, 'Cookie': gal}), timeout=60) as x:
        return json.loads(x.read() or b'{}'), '; '.join(k.split(';')[0] for k in x.headers.get_all('Set-Cookie') or [])
gal = pide('/api/login', {'usuario': 'prueba', 'password': 'clave'})[1]
cfg = pide('/api/live', {'action': 'config'}, gal)[0]['carrera']; f, h = cuando(hours=-4)
cfg.update(nombre=LARGO, lugar='San Bartolomé de las Abiertas y Alrededores', fecha=f, hora_salida=h, distancia_km=None, desnivel_m=None, limite_h=60, corredor={'nombre': GENTE[0], 'dorsal': '123456', 'club': 'Agrupación Deportiva Interprovincial Inventada', 'categoria': 'Veteranísimos B'})
pide('/api/live', {'action': 'guardar_carrera', 'carrera': cfg}, gal); pide('/api/gpx', G, gal, 'application/gpx+xml')
pide('/api/live', {'action': 'guardar_avituallamientos', 'avituallamientos': [{'name': 'AvituallamientoDeFontesalgueiroDeAbaixo', 'km': k * 20} for k in range(1, 11)]}, gal)
pide('/api/live', {'action': 'empezar', 'hora_salida': h}, gal)

if __name__ == '__main__':
    malos = 0
    def mira(g, u, nombre, pulsa=None):
        global malos
        fallos.clear(); g.goto('about:blank'); g.goto(U + u, wait_until='domcontentloaded', timeout=30000); g.wait_for_timeout(1800)
        if pulsa: g.click(pulsa); g.wait_for_timeout(700)
        m = g.evaluate(MIDE) + [f'error de la página: {x}' for x in fallos if 'webgl' not in x.lower()]; malos += len(m)
        print('MAL' if m else 'OK ', nombre, *('\n     ' + x for x in m), flush=True)
        if nombre == 'mis-rutas': x = 'mis rutas' in g.inner_text('h1:visible').lower(); malos += not x; print('OK ' if x else 'MAL', 'abre Mis rutas')
        if nombre == 'panel-carrera': otro = (ahora + timedelta(days=300)).year; x = otro == ahora.year or str(otro) in g.inner_text('body'); malos += not x; print('OK ' if x else 'MAL', 'una carrera de otro año lleva el año')
        if nombre == 'directo':
            t = g.inner_text('body'); x = 'aún no ha llegado ninguna señal' in t and 'Antes de salir' not in t; malos += not x; print('OK ' if x else 'MAL', 'pasada la hora y sin señal, lo dice')
        if nombre == 'varios':
            dias = ['(' + 'dom lun mar mié jue vie sáb'.split()[int((ahora + timedelta(days=n)).strftime('%w'))] + ')' for n in (1, 2)]      # de noche, a unas 25 h, ya es pasado mañana
            t = g.inner_text('body'); x = any(d in t for d in dias); malos += not x; print('OK ' if x else 'MAL', 'si no llega hoy, dice qué día', [d for d in dias if d in t])
            # fichas que se pisan en el mapa: en fila por el camino y en su orden (juntas, dos grupos que chocan, en la salida, en la meta, 30 a la vez y sueltas)
            casos = [[3.29, 3.09, 2.9, 2.64, 2.4], [5, 4.9, 3.6, 3.5], [0, 0.01, 0.02], [20, 19.99], [10 + i / 100 for i in range(30)], [2, 9]]
            r = g.evaluate('c => c.map(k => enFila(k, 1, 20))', casos); x = r[5] == [2, 9]
            for k, q in zip(casos, r):
                f = [b for _, b in sorted(zip(k, q))]; x = x and f[0] >= 0 and f[-1] <= 20 and all(b - a >= (0.99 if len(k) < 7 else 0.19) for a, b in zip(f, f[1:]))
            malos += not x; print('OK ' if x else 'MAL', 'las fichas juntas en el mapa guardan el orden de la carrera', '' if x else r)
            g.route('**/api/directo?*', lambda q: q.fulfill(status=404, body='{}')); g.evaluate('cargar()'); g.wait_for_selector('#no-existe', timeout=8000)
            t = g.inner_text('body').lower(); x = 'ya no existe' in t and 'ver las carreras' in t and 'gpx' not in t and 'sale en el mapa' not in t; malos += not x
            print('OK ' if x else 'MAL', 'carrera borrada: lo dice y da salida'); g.unroute('**/api/directo?*')
            if FOTOS: g.screenshot(path=str(FOTOS / f'z{ANCHO}-borrada.png'))
        if FOTOS: g.screenshot(path=str(FOTOS / f'z{ANCHO}-{nombre}.png'), full_page=u.split('#')[0] not in ('/',))
    fallos = []
    with sync_playwright() as p:
        b = p.chromium.launch()
        def nueva():
            g = b.new_context(viewport={'width': ANCHO, 'height': 740}, locale='es-ES', is_mobile=ANCHO < 700, has_touch=ANCHO < 700, reduced_motion='reduce', service_workers='block').new_page()
            g.on('pageerror', lambda e: fallos.append(str(e)[:160])); return g
        def entrar(g, usuario, codigo):
            g.goto(U + '/mis-rutas.html', wait_until='domcontentloaded'); g.fill('#usuario', usuario); g.fill('#codigo', codigo); g.press('#codigo', 'Enter')
        g = nueva()
        for u, n in (('/inicio', 'portada'), ('/', 'directo'), ('/carreras/', 'carreras'), ('/rutas', 'rutas'), (f'/r/{ids[1]}', 'ruta'), (f"/d/{c['id']}", 'varios'), (f"/d/{c2['id']}#unirse={c2['invitacion']}", 'invitacion')): mira(g, u, n)
        g = nueva(); entrar(g, 'maximilianohermenegi', clave); g.wait_for_selector('.dir-item'); mira(g, '/mis-rutas.html', 'mis-carreras'); mira(g, '/mis-rutas.html', 'mis-rutas', '#pest-panel [data-p=rutas]')
        g = nueva(); entrar(g, 'prueba', 'clave'); g.wait_for_url('**/hoy.html*')
        for s in ('hoy', 'carrera', 'rutas', 'cuenta'): mira(g, f'/hoy.html#{s}', f'panel-{s}')
        b.close()
    print('\n' + ('TODO BIEN' if not malos else f'FALLOS: {malos}'))
    sys.exit(1 if malos else 0)
