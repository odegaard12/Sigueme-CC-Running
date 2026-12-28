"""Lo que falta para la salida, igual en la portada, el panel y el directo, y las próximas por orden. Necesita Playwright (no corre en la CI)."""
import atexit, hashlib, json, os, pathlib, shutil, subprocess, sys, time, urllib.request
from datetime import datetime, timedelta
from playwright.sync_api import sync_playwright

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from comun import RAIZ, MIDE, carpeta, gpx_inventado, puerto_libre, terminar
W = carpeta('proximas')
for f in [*RAIZ.glob('*.html'), *RAIZ.glob('*.js'), *RAIZ.glob('*.css')]: shutil.copy(f, W / f.name)
sys.path.insert(0, str(W / 'herramientas'))
import directos as dm, invitados as inv, plan_avisos as pa, preparar_ruta as pr
malos = []
def ok(c, t):
    print('OK ' if c else 'MAL', t, flush=True)
    if not c: malos.append(t)
dia = lambda n: time.strftime('%Y-%m-%d', time.localtime(time.time() + n * 86400))
c = json.loads((W / 'carrera.json').read_text(encoding='utf-8')); c.update(nombre='Media lejana', fecha=dia(40), hora_salida='09:00')
(W / 'carrera.json').write_text(json.dumps(c), encoding='utf-8')
clave_ana = inv.crear(str(W), 'ana', 30, 'Ana')
det = inv.crear_ruta(str(W), 'ana', 'Trail cercano', gpx_inventado(km=8), pr.preparar, pa.calcular); r = inv._leer_ruta(str(W), 'ana', det['id'])
cerca, _ = dm.crear(str(W), 'ana', 'Ana', r, dia(3), '10:00', pa.calcular)
dm.crear(str(W), 'ana', 'Ana', dict(r, nombre='Cresta de enero'), dia(20), '10:00', pa.calcular)
dm.crear(str(W), 'dueno', 'Prueba', dict(r, nombre='Ronda del Molino'), dia(5), '10:00', pa.calcular)
a = W / 'carreras' / '2026-vieja'; a.mkdir(parents=True)
(a / 'carrera.json').write_text(json.dumps({'nombre': 'Media de la Peña', 'fecha': '2026-04-10', 'hora_salida': '10:00', 'distancia_km': 21.1}), encoding='utf-8')
(a / 'resultado.json').write_text(json.dumps({'tiempo_oficial_s': 6300}), encoding='utf-8')
PORT = puerto_libre(); U = f'http://127.0.0.1:{PORT}'; sal = os.urandom(16)
env = dict(os.environ, ADMIN_USER='prueba', BIND_HOST='127.0.0.1', PYTHONIOENCODING='utf-8',
           ADMIN_HASH='scrypt:' + sal.hex() + ':' + hashlib.scrypt(b'clave', salt=sal, n=2**14, r=8, p=1, dklen=32).hex())
srv = subprocess.Popen([sys.executable, 'server.py', str(PORT)], cwd=W, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
atexit.register(srv.terminate)
for _ in range(60):
    try: urllib.request.urlopen(U + '/robots.txt', timeout=1); break
    except Exception: time.sleep(0.3)
foto = lambda g, n: len(sys.argv) > 1 and g.screenshot(path=f'{sys.argv[1]}-{n}.png', full_page=True)

with sync_playwright() as p:
    b = p.chromium.launch(); fallos = []
    def pag(w):
        g = b.new_context(viewport={'width': w, 'height': 840}, is_mobile=w < 700, has_touch=w < 700, locale='es-ES', reduced_motion='reduce').new_page()
        g.on('pageerror', lambda e: fallos.append(str(e)[:150])); return g
    g = pag(390)
    g.goto(U + '/inicio', wait_until='domcontentloaded'); g.wait_for_selector('#hero-cuenta:not([hidden])')
    ok(g.inner_text('#hero-cuenta').lower() == 'faltan 40 días', 'portada: los días, sin horas sueltas: ' + g.inner_text('#hero-cuenta'))
    ok(g.inner_text('#directos-sec .sec-tit').lower() == 'otras carreras próximas', 'portada: la otra no se llama también «Próxima carrera»'); foto(g, 'inicio')
    ok(g.evaluate("document.querySelector('#directos-sec').getBoundingClientRect().top < document.querySelector('#carreras-sec').getBoundingClientRect().top"), 'portada: lo que viene, antes que lo corrido')
    casos = g.evaluate("[1, 60, 61, 1440, 1505].map(m => window.faltan(m * 60000))")
    ok(casos == ['Falta 1 min', 'Falta 1 h', 'Faltan 1 h 1 min', 'Falta 1 día', 'Faltan 1 día y 1 h'], f'singular y plural {casos}')
    g.goto(U + '/d/' + cerca['id'], wait_until='domcontentloaded'); g.wait_for_selector('.cara')
    ok(g.inner_text('#estado').lower() == 'próxima · faltan 3 días', 'directo: dice cuánto falta: ' + g.inner_text('#estado')); foto(g, 'directo')
    ok(not g.is_visible('#hero-gpx') if g.goto(U + '/inicio') and g.wait_for_selector('#hero-cuenta:not([hidden])') else False, 'carrera sin ruta: la portada no ofrece un GPX que no hay')
    ok(g.locator('.traza:visible').count() == 3 and not g.locator('#carreras .mini-gpx').count(), '  ni deja huecos vacíos')
    g.goto(U + '/carreras/'); ok('Media de la Peña' in g.content() and 'Bajar el GPX' not in g.content() and not g.locator('.hero-traza').count(), '  ni en «Carreras»')
    g.goto(U + '/2026-vieja/', wait_until='domcontentloaded'); g.wait_for_selector('#aviso-resultado:not([hidden])'); g.wait_for_selector('#sin-ruta')
    ok(g.inner_text('#aviso-sub') == '21,1 km' and 'guardado' in g.inner_text('#sin-ruta') and not g.is_visible('#btn-repeticion'), '  un resultado sin hora de llegada ni recorrido no enseña «Invalid Date»: ' + g.inner_text('#aviso-sub'))
    g.goto(U + '/index.html?previa', wait_until='domcontentloaded'); g.wait_for_selector('#sin-ruta'); g.wait_for_timeout(500)
    ok(g.inner_text('#stat-dist') == '21,1' and not g.is_visible('#map3d'), '  su página: los km oficiales y ningún mapa de otra parte')
    g.wait_for_function("document.getElementById('estado-carrera').textContent.includes('Sale a las')"); ok('faltan 40 días' in g.inner_text('#estado-carrera'), '  y cuánto falta: ' + g.inner_text('#estado-carrera')); foto(g, 'sinruta')
    (W / 'route.geojson').write_text(json.dumps({'type': 'FeatureCollection', 'features': [{'type': 'Feature', 'properties': {'distance_km': 21.1, 'elevation_gain_m': 100},
        'geometry': {'type': 'LineString', 'coordinates': [[-8.7, 42.6], [-8.6, 42.6], [-8.6, 42.7]]}}]}), encoding='utf-8')
    g.wait_for_selector('#sin-ruta', state='detached', timeout=40000); ok(g.is_visible('#map3d'), '  y al subir la ruta, aparece sola')
    for w in (390, 320, 1300):
        g = pag(w); g.goto(U + '/mis-rutas.html'); g.fill('#usuario', 'prueba'); g.fill('#codigo', 'clave'); g.press('#codigo', 'Enter'); g.wait_for_url('**/hoy.html*')
        g.wait_for_selector('#sec-hoy h1'); g.goto(U + '/hoy.html#carrera'); g.wait_for_selector('#c-term .btn.t')
        ok(g.locator('#sec-carrera .caja').first.locator('.fila b').all_inner_texts() == ['Ronda del Molino', 'Media lejana'], f'panel a {w}: primero la que antes sale')
        bt, fi = g.locator('#c-term .btn.t').bounding_box(), g.locator('#c-term .fila').bounding_box()
        ok(bt['width'] < fi['width'] / 2 and bt['height'] >= 44 and not g.evaluate(MIDE), f"panel a {w}: «Ver» no ocupa toda la fila ({bt['width']:.0f} de {fi['width']:.0f})"); foto(g, f'panel{w}')
    g = pag(390); g.goto(U + '/mis-rutas.html'); g.fill('#usuario', 'ana'); g.fill('#codigo', clave_ana); g.press('#codigo', 'Enter'); g.wait_for_selector('.dir-item', state='attached')
    ok(g.locator('#directos .dir-item > b').all_text_contents() == ['Trail cercano', 'Cresta de enero'], 'invitada: primero la que antes sale'); g.locator('#pest-panel [data-p="carreras"]').click(); foto(g, 'invitada')
    ya = datetime.now() + timedelta(minutes=30); pronto, _ = dm.crear(str(W), 'ana', 'Ana', dict(r, nombre='Vuelta temprana'), ya.date().isoformat(), ya.strftime('%H:%M'), pa.calcular)
    lon, lat = r['coords'][0][:2]; dm.recibir(str(W), pronto['corredores'][0]['ident'], [{'t': time.time() - 5, 'lat': lat, 'lon': lon, 'kmh': 0, 'precision': 5, 'bateria': 90, 'hr': None, 'origen': 'app'}])
    g.goto(U + '/carreras/'); t = g.locator('a.aviso').all_inner_texts(); ok(len(t) == 1 and 'a punto de salir' in t[0].lower() and ya.strftime('%H:%M') in t[0], f'«Carreras»: con el móvil encendido en la salida, aún no corre nadie {t}')
    vivo = lambda: json.loads(urllib.request.urlopen(U + '/live.json').read()).get('directo')
    ok(vivo() is None, 'el «En directo» de arriba no sale antes de la hora')
    g.goto(U + '/mis-rutas.html'); g.wait_for_selector('.dir-item', state='attached'); t = g.locator('#directos .dir-item > .sub').first.text_content(); ok(t.startswith('A punto de salir'), '  ni en «Mis carreras»: ' + t)
    ya = datetime.now() - timedelta(minutes=5); corre, _ = dm.crear(str(W), 'ana', 'Ana', dict(r, nombre='Ya en marcha'), ya.date().isoformat(), ya.strftime('%H:%M'), pa.calcular)
    dm.recibir(str(W), corre['corredores'][0]['ident'], [{'t': time.time() - 5, 'lat': lat, 'lon': lon, 'kmh': 0, 'precision': 5, 'bateria': 90, 'hr': None, 'origen': 'app'}])
    ok(vivo() == '/d/' + corre['id'], f'en marcha una de varios, el «En directo» lleva a ella ({vivo()})')
    g.goto(U + '/rutas'); g.wait_for_selector('.en-directo'); ok(g.locator('.en-directo').first.get_attribute('href') == '/d/' + corre['id'], '  también en las demás páginas'); foto(g, 'menu')
    g.goto(U + '/d/' + corre['id'], wait_until='domcontentloaded'); g.wait_for_selector('.cara'); g.wait_for_timeout(500); ok(not g.locator('.en-directo').count(), '  y en su propia página sobra')
    inv.guardar_ruta(str(W), 'ana', det['id'], publica=True, ocultar_m=0, autor='Ana'); pub = inv.publica_detalle(str(W), det['id'])
    g.goto(U + '/r/' + det['id'], wait_until='domcontentloaded'); t = g.get_attribute('meta[property="og:description"]', 'content'); ok('.' not in t.split(' km')[0] and t.startswith(str(round(pub['distancia_km'], 1)).replace('.0', '').replace('.', ',') + ' km'), f"por WhatsApp, los km de una ruta con coma: {t} ({pub['distancia_km']})")
    g.goto(U + '/2026-vieja/', wait_until='domcontentloaded'); t = g.get_attribute('meta[property="og:description"]', 'content'); ok(t == 'Media de la Peña: terminada en 1h 45m · 21,1 km', 'por WhatsApp, los km oficiales: ' + t)
    ok(not fallos, f'sin errores de JavaScript {fallos}')
    print('PROXIMAS_OK' if not malos else 'FALLAN: ' + '; '.join(malos)); sys.stdout.flush()
    srv.terminate(); terminar(malos)
