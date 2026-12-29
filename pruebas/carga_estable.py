"""Que nada salte al cargar: con los datos llegando tarde, cuánto se mueve cada página (CLS: bien por debajo de 0,1), y la de una
carrera archivada sale ya con su título y su resultado. Necesita Playwright (no corre en la CI)."""
import atexit, hashlib, json, os, pathlib, re, shutil, subprocess, sys, time, urllib.request
from playwright.sync_api import sync_playwright

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from comun import RAIZ, carpeta, gpx_inventado, puerto_libre, terminar
W = carpeta('carga')
for f in [*RAIZ.glob('*.html'), *RAIZ.glob('*.js'), *RAIZ.glob('*.css')]: shutil.copy(f, W / f.name)
sys.path.insert(0, str(W / 'herramientas'))
import directos as dm, invitados as inv, plan_avisos as pa, preparar_ruta as pr
malos = []; ANCHOS = [int(x) for x in sys.argv[1:2]] or [390, 1280]; FOTOS = sys.argv[2:3]      # python carga_estable.py [ancho] [principio de las fotos]
def ok(c, t):
    print('OK ' if c else 'MAL', t, flush=True)
    if not c: malos.append(t)

R, NOMBRE = str(W), 'Carrera de montaña de la sierra <larga> & sus aldeas'
inv.crear(R, 'ana', 30, 'Ana'); d = inv.crear_ruta(R, 'ana', 'Ruta de la laguna', gpx_inventado(km=10), pr.preparar, pa.calcular); inv.guardar_ruta(R, 'ana', d['id'], publica=True)
ruta = inv._leer_ruta(R, 'ana', d['id']); t0 = time.time() - 1800
from datetime import datetime
from zoneinfo import ZoneInfo
sale = datetime.fromtimestamp(t0, ZoneInfo('Europe/Madrid'))
c, yo = dm.crear(R, 'ana', 'Ana', ruta, sale.strftime('%Y-%m-%d'), sale.strftime('%H:%M'), pa.calcular)
gente = [yo] + [dm.unirse(R, c['id'], c['invitacion'], n) for n in ('Berto', 'Carla', 'Dani')]
s0, n = dm.salida(c).timestamp(), len(c['coords'])
for k, g in enumerate(gente):
    dm.recibir(R, g['ident'], [{'lat': c['coords'][i][1], 'lon': c['coords'][i][0], 't': s0 + i * (17 + k), 'bateria': 80} for i in range(0, n // 3) if s0 + i * (17 + k) < time.time()])
a = W / 'carreras' / '2026-sierra'; a.mkdir(parents=True)
pts = [[x[1], x[0]] for x in c['coords']]
(a / 'carrera.json').write_text(json.dumps({'nombre': NOMBRE, 'lugar': 'Aldea', 'fecha': '2026-05-10', 'hora_salida': '10:00', 'zona_horaria': 'Europe/Madrid', 'distancia_km': 10, 'desnivel_m': 1250, 'limite_h': 3}), encoding='utf-8')
(a / 'route.geojson').write_text(json.dumps({'type': 'FeatureCollection', 'features': [{'type': 'Feature', 'properties': {'distance_km': 10}, 'geometry': {'type': 'LineString', 'coordinates': c['coords']}}]}), encoding='utf-8')
(a / 'resultado.json').write_text(json.dumps({'salida': '2026-05-10T10:00:00+02:00', 'llegada': '2026-05-10T11:05:00+02:00', 'tiempo_oficial_s': 3900, 'tiempo_movimiento_s': 3900, 'distancia_km': 10.1, 'desnivel_m': 1240,
                                             'velocidad_media_mov': 9.3, 'pasos': [], 'traza': [p + [i * 3900 // len(pts)] for i, p in enumerate(pts)]}), encoding='utf-8')
PORT = puerto_libre(); U = f'http://127.0.0.1:{PORT}'; sal = os.urandom(16)
env = dict(os.environ, ADMIN_USER='prueba', BIND_HOST='127.0.0.1', PYTHONIOENCODING='utf-8',
           ADMIN_HASH='scrypt:' + sal.hex() + ':' + hashlib.scrypt(b'clave', salt=sal, n=2**14, r=8, p=1, dklen=32).hex())
srv = subprocess.Popen([sys.executable, 'server.py', str(PORT)], cwd=W, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
atexit.register(srv.terminate)
for _ in range(60):
    try: urllib.request.urlopen(U + '/robots.txt', timeout=1); break
    except Exception: time.sleep(0.3)

r = urllib.request.urlopen(U + '/2026-sierra/'); html = r.read().decode()
ok('sierra &lt;larga> &amp; sus aldeas</h1>' in html and '<larga>' not in html, 'archivada: el título ya viene escrito, y como texto')
ok(all(x in html for x in ('Terminada en 1h 05m', '10,1 km · llegada a las 11:05', '1.240', 'de 3 h', '>Resultado</span>')) and 'id="aviso-resultado" hidden' not in html, '  y su resultado')
ok(r.headers['Cache-Control'] and all('no-cache' in urllib.request.urlopen(U + x).headers['Cache-Control'] for x in ('/2026-sierra/route.geojson', '/carreras/')), '  y se vuelve a pedir en cada visita')
ok('src="lib/' not in html and "'lib/" not in html and 'immutable' in urllib.request.urlopen(U + '/lib/maplibre-gl-4.7.1.js').headers['Cache-Control'], '  con la librería del mapa común a todas las carreras')

MIRA = """window.__cls=0;window.__que=[];new PerformanceObserver(l=>l.getEntries().forEach(x=>{if(!x.hadRecentInput){__cls+=x.value;(x.sources||[]).forEach(s=>s.node&&__que.push(s.node.id||s.node.className||s.node.nodeName))}})).observe({type:'layout-shift',buffered:true})"""
with sync_playwright() as p:
    b = p.chromium.launch(); fallos = []
    for ancho in ANCHOS:
        cx = b.new_context(viewport={'width': ancho, 'height': 844}, is_mobile=ancho < 700, has_touch=ancho < 700, locale='es-ES', service_workers='block'); cx.add_init_script(MIRA)
        cx.route(re.compile(r'^https://'), lambda x: x.abort())
        for que in ('/2026-sierra/', '/d/' + c['id'], '/inicio', '/carreras/', '/rutas', '/r/' + d['id'], '/mis-rutas.html', '/hoy.html'):
            if que == '/hoy.html': cx.request.post(U + '/api/login', data={'usuario': 'prueba', 'password': 'clave'}, headers={'Origin': U})
            g = cx.new_page(); g.on('pageerror', lambda e: fallos.append(str(e)[:150])); cd = cx.new_cdp_session(g); cd.send('Network.enable')
            cd.send('Network.emulateNetworkConditions', {'offline': False, 'latency': 200, 'downloadThroughput': 400000, 'uploadThroughput': 100000})
            g.goto(U + que, wait_until='commit'); g.wait_for_timeout(4500)
            v, q = g.evaluate('[__cls, [...new Set(__que)].slice(0, 5)]'); ok(v < 0.1, f'{ancho} {que.replace(c["id"], "…").replace(d["id"], "…")}: se mueve {v:.3f} {q if v >= .02 else ""}')
            if FOTOS: g.screenshot(path=f'{FOTOS[0]}{ancho}{que.replace("/", "_")}.png')
            g.close()
    ok(not fallos, f'sin errores de JavaScript {fallos[:3]}')
    terminar(malos)
