"""El panel sin ninguna carrera preparada (como queda al archivar la última): crear la siguiente sin salir del cuadro, conectar su
móvil, y corregir una ya terminada (nombre, desnivel y avituallamientos, con su hora de paso). Playwright: no corre en la CI."""
import atexit, hashlib, json, os, pathlib, shutil, subprocess, sys, time, urllib.error, urllib.request
from datetime import date, datetime, timedelta
from playwright.sync_api import sync_playwright

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from comun import MIDE, RAIZ, carpeta, gpx_inventado, puerto_libre, terminar
W = carpeta('corregir')
for f in [*RAIZ.glob('*.html'), *RAIZ.glob('*.js'), *RAIZ.glob('*.css')]:
    shutil.copy(f, W / f.name)
sys.path.insert(0, str(W / 'herramientas'))
import directos as dm, invitados as inv, preparar_ruta as pr
malos = []
def ok(c, t):
    print('OK ' if c else 'MAL', t, flush=True)
    if not c: malos.append(t)

# una carrera archivada a 12 km/h, con un punto cada 30 s, y la principal es esa misma
ruta, elev, _ = pr.preparar(gpx_inventado(km=12), 'Trail inventado')
SLUG, D = '2026-trail-inventado', W / 'carreras' / '2026-trail-inventado'; D.mkdir(parents=True)
co = ruta['features'][0]['geometry']['coordinates']
traza = [[co[min(len(co) - 1, round(i * (len(co) - 1) / 120))][1], co[min(len(co) - 1, round(i * (len(co) - 1) / 120))][0], i * 30] for i in range(121)]
C = {'nombre': 'Trail inventado', 'lugar': 'Valle', 'fecha': '2026-11-15', 'hora_salida': '10:00', 'zona_horaria': 'Europe/Madrid', 'distancia_km': 12.0, 'desnivel_m': 200, 'slug': SLUG}
R = {'carrera': C['nombre'], 'salida': '2026-11-15T10:00:00+01:00', 'llegada': '2026-11-15T11:00:00+01:00', 'tiempo_oficial_s': 3600, 'distancia_km': 12.0, 'desnivel_m': 190,
     'pasos': [{'nombre': 'Fuente', 'km': 4.0, 'hora': '2026-11-15T10:20:07+01:00', 'principal': False, 'taller': False}], 'traza': traza}
for n, d in (('carrera', C), ('resultado', R), ('elevation', elev), ('aid_stations', [{'name': 'Fuente', 'km': 4.0}, {'name': 'Sobra', 'km': 10.0}])):
    (D / f'{n}.json').write_text(json.dumps(d), encoding='utf-8')
(D / 'route.geojson').write_text(json.dumps(ruta), encoding='utf-8')
(W / 'carrera.json').write_text(json.dumps(C), encoding='utf-8')
(W / 'nueva.gpx').write_bytes(gpx_inventado(km=9, lat0=41.2))

sal = os.urandom(16); PORT = puerto_libre(); U = f'http://127.0.0.1:{PORT}'
env = dict(os.environ, ADMIN_USER='prueba', BIND_HOST='127.0.0.1', PYTHONIOENCODING='utf-8',
           ADMIN_HASH='scrypt:' + sal.hex() + ':' + hashlib.scrypt(b'clave', salt=sal, n=2**14, r=8, p=1, dklen=32).hex())
srv = subprocess.Popen([sys.executable, 'server.py', str(PORT)], cwd=W, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
atexit.register(srv.terminate)
for _ in range(60):
    try: urllib.request.urlopen(U + '/robots.txt', timeout=1); break
    except Exception: time.sleep(0.3)
J = lambda n: json.loads((D / f'{n}.json').read_text(encoding='utf-8'))
def manda(cuerpo, cookie='', ruta='/api/live', **cab):
    try:
        r = urllib.request.urlopen(urllib.request.Request(U + ruta, json.dumps(cuerpo).encode(), {'Content-Type': 'application/json', 'Origin': U, 'Cookie': cookie, **cab}), timeout=30)
        return r.status, json.load(r), r.headers
    except urllib.error.HTTPError as e: return e.code, json.loads(e.read() or b'{}'), e.headers

# la puerta: desde otra web no se entra, y el mensaje no dice cuál es el usuario del dueño
st = manda({'usuario': 'prueba', 'password': 'clave'}, ruta='/api/login', Origin='https://otra.example')[0]
st2 = manda({'usuario': 'prueba', 'codigo': 'clave'}, ruta='/api/invitado/login', Origin='https://otra.example')[0]
ok((st, st2) == (403, 403), f'otra web no puede meter a nadie en una cuenta: {st} {st2}')
m1, m2 = (manda({'usuario': u, 'codigo': 'mala'}, ruta='/api/invitado/login')[1].get('error') for u in ('prueba', 'nadie'))
ok(m1 and m1 == m2, f'el mismo mensaje con el usuario del dueño y con uno que no existe: «{m1}»')
h = manda({'usuario': 'prueba', 'password': 'clave'}, ruta='/api/login')[2]
CK = '; '.join(v.split(';')[0] for v in h.get_all('Set-Cookie'))
bien = {'action': 'corregir_archivada', 'slug': SLUG, 'nombre': 'x', 'avituallamientos': []}
ok(manda(bien)[0] == 403, 'sin sesión no se corrige nada')
for mal, txt in (({'slug': '../../etc'}, 'otra carpeta'), ({'slug': '2026-no-existe'}, 'una que no existe'), ({'nombre': ' '}, 'sin nombre'), ({'desnivel_m': 'mucho'}, 'desnivel que no es un número'),
                 ({'avituallamientos': [{'name': 'Lejos', 'km': 40}]}, 'avituallamiento más allá de la meta'), ({'avituallamientos': 'x'}, 'lista rota')):
    ok(manda({**bien, **mal}, CK)[0] == 400, 'rechaza ' + txt)
ok(J('carrera') == C and len(J('aid_stations')) == 2, 'y con todo eso la carrera sigue como estaba')

with sync_playwright() as p:
    b = p.chromium.launch(); err = []
    g = b.new_context(viewport={'width': 390, 'height': 844}, is_mobile=True, has_touch=True, locale='es-ES', service_workers='block').new_page(); g.set_default_timeout(30000)
    g.on('pageerror', lambda e: err.append(str(e)[:200])); g.on('dialog', lambda d: d.accept())
    def hasta(f, s=25):
        fin = time.time() + s
        while time.time() < fin:
            try:
                if f(): return True
            except Exception: pass
            g.wait_for_timeout(200)
        return False
    def cabe(donde): m = g.evaluate(MIDE); ok(not m, f'{donde}: nada se sale de la pantalla {m or ""}')
    g.goto(U + '/mis-rutas.html'); g.fill('#usuario', 'prueba'); g.fill('#codigo', 'clave'); g.press('#codigo', 'Enter'); g.wait_for_url('**/hoy.html*')
    hoy = g.locator('#sec-hoy')
    ok(hasta(lambda: 'La última' in hoy.inner_text() or 'LA ÚLTIMA' in hoy.inner_text()) and 'Trail inventado' in hoy.inner_text() and '1h 00m' in hoy.inner_text(), 'Hoy, sin carrera preparada: la última, con su tiempo')
    cabe('Hoy sin carrera')
    # la siguiente, entera en el mismo cuadro: sube el GPX, día y hora
    hoy.get_by_role('button', name='+ Nueva carrera').click(); g.wait_for_selector('#dlg-nueva[open]')
    g.set_input_files('#nu-gpx', str(W / 'nueva.gpx'))
    ok(hasta(lambda: g.input_value('#nu-ruta') != ''), 'el GPX subido queda elegido como ruta')
    g.fill('#nu-dia', (date.today() + timedelta(days=3)).isoformat()); g.fill('#nu-hora', '10:00'); g.fill('#nu-nombre', 'Nora'); cabe('Nueva carrera'); g.click('#nu-ok')
    ok(hasta(lambda: 'Sale en' in hoy.inner_text() and 'nueva' in hoy.inner_text().lower()), 'creada: Hoy la enseña con lo que falta para salir')
    ok('Conecta el móvil' in hoy.inner_text(), 'y pide conectar el móvil'); cabe('Hoy con la siguiente')
    hoy.get_by_role('button', name='Conectar', exact=True).click(); g.wait_for_selector('#dlg-movil[open]')
    ident = g.evaluate("decodeURIComponent(document.getElementById('m-qr').dataset.url.split('#id=')[1])")
    c, _ = dm.buscar(str(W), ident)
    ok(ident.startswith('dir-') and c and c['corredores'][0]['nombre'] == 'Nora' and g.locator('#m-igps').is_hidden(), 'el código QR es el de esa carrera, no el de la principal')
    p0 = c['coords'][0]; manda({}, ruta=f'/api/gps?id={ident}&lat={p0[1]}&lon={p0[0]}&timestamp={int(time.time())}')
    ok(hasta(lambda: 'Recibido' in g.inner_text('#m-estado')), 'llega su primera posición y el cuadro lo dice'); g.click('#m-cerrar')
    ok(hasta(lambda: 'Móvil conectado' in hoy.inner_text()), 'y Hoy pasa a «Móvil conectado»')
    # corregir la terminada
    g.locator('.tabs [data-sec="carrera"]').click(); g.wait_for_selector('#c-term [data-corregir]'); cabe('Mis carreras')
    g.click('#c-term [data-corregir]'); g.wait_for_selector('#dlg-corregir[open]')
    ok(g.input_value('#co-nombre') == 'Trail inventado' and g.locator('#co-avit .avit-fila').count() == 2, 'el cuadro sale con lo que hay'); cabe('Corregir')
    arriba = "(() => { const t = document.getElementById('toast'), r = t.getBoundingClientRect(); return !t.hidden && document.elementFromPoint(r.x + r.width / 2, r.y + r.height / 2) === t ? t.textContent : ''; })()"
    g.fill('#co-desn', 'mucho'); g.click('#co-ok')
    ok(hasta(lambda: 'mucho' in g.evaluate(arriba)) and g.locator('#dlg-corregir').is_visible(), 'un dato malo se dice por encima del cuadro, que sigue abierto')
    g.fill('#co-nombre', 'II Trail inventado'); g.fill('#co-desn', '1.250')
    filas = g.locator('#co-avit .avit-fila'); filas.nth(1).locator('button').click()
    filas.nth(0).locator('input').nth(0).fill('Fuente vieja'); g.click('#co-mas')
    filas.nth(1).locator('input').nth(0).fill('Ermita'); filas.nth(1).locator('input').nth(1).fill('6,5'); g.click('#co-ok')
    ok(hasta(lambda: not g.locator('#dlg-corregir').is_visible()) and 'II Trail inventado' in g.inner_text('#c-term') and '+1.250 m' in g.inner_text('#c-term'), 'la lista ya sale corregida')
    c, r, a = J('carrera'), J('resultado'), J('aid_stations')
    ok(c['nombre'] == 'II Trail inventado' and c['desnivel_m'] == 1250 and c['fecha'] == C['fecha'] and a == [{'name': 'Fuente vieja', 'km': 4.0}, {'name': 'Ermita', 'km': 6.5}], f'guardado: {c["nombre"]}, {c["desnivel_m"]} m, {a}')
    pasos = {x['nombre']: x['hora'] for x in r['pasos']}
    ok(pasos.get('Fuente vieja') == '2026-11-15T10:20:07+01:00', 'el que sigue en su km conserva la hora del reloj')
    t = (datetime.fromisoformat(pasos['Ermita']) - datetime.fromisoformat(R['salida'])).total_seconds() if 'Ermita' in pasos else 0
    ok(abs(t - 6.5 / 12 * 3600) <= 45 and len(pasos) == 2, f'el nuevo, con la hora a la que pasó por allí ({t:.0f} s; 1950 previstos)')
    ok(r['traza'] == traza and r['tiempo_oficial_s'] == 3600, 'el tiempo y la traza no se tocan')
    g.goto(U + f'/{SLUG}/'); ok(hasta(lambda: 'II Trail inventado' in g.inner_text('body').replace('\n', ' ') or 'II TRAIL INVENTADO' in g.inner_text('body')), 'la página pública sale con el nombre nuevo')
    # el desnivel de una ruta suya
    g.goto(U + '/hoy.html#rutas'); m = g.frame_locator('#marco-rutas'); m.locator('.ruta-fila button').first.click(); m.locator('#r-desn').fill('410'); m.locator('#guardar').click()
    ok(hasta(lambda: '+410 m' in m.locator('#r-datos').inner_text()) and inv.rutas(str(W), 'dueno')[0]['desnivel_m'] == 410, 'el desnivel de una ruta también se corrige')
    ok(not err, f'sin errores de JavaScript {err[:2] or ""}')
    terminar(malos)
