"""La demostración como páginas estáticas: python demo/generar.py CARPETA

CARPETA/ es la portada del proyecto y CARPETA/demo/ la web.
Arranca la web de verdad en una carpeta temporal con corredores, rutas y carreras INVENTADAS, corre una carrera de
45 minutos y guarda en CARPETA las páginas y lo que contestó el servidor en cada momento. demo.js pone luego esas
respuestas en lugar del servidor. Aquí no entra ningún dato de verdad: ni rutas, ni personas, ni sitios."""
import bisect, hashlib, json, math, os, pathlib, re, shutil, subprocess, sys, tempfile, time, urllib.error, urllib.request
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

AQUI = pathlib.Path(__file__).resolve().parent
RAIZ = AQUI.parent
sys.path.insert(0, str(RAIZ / 'pruebas'))
from comun import puerto_libre

T_INI = time.time()
paso = lambda t: print(f'{time.time() - T_INI:5.1f} s  {t}', flush=True)
SITIO = pathlib.Path(sys.argv[1]).resolve()
SAL = SITIO / 'demo'
DESDE, HASTA, PASO = 20 * 60, 65 * 60, 15          # segundos de carrera grabados, y cada cuántos
MADRID = ZoneInfo('Europe/Madrid')


# ---- rutas inventadas: bucles matemáticos sobre un monte público, que no siguen ningún camino
def bucle(km, giro, formas, alto):
    """[(lat, lon, altura)] cada ~20 m. `formas` deforma el círculo; `alto` son las ondas del perfil."""
    n = int(km / 0.02)
    p = []
    for i in range(n + 1):
        a = 2 * math.pi * i / n
        r = 1 + sum(k * math.sin(j * a + f) for j, k, f in formas)
        p.append((r * math.sin(a + giro), r * math.cos(a + giro)))
    largo = sum(math.dist(a, b) for a, b in zip(p, p[1:]))
    e = km / 111.2 / largo
    la0, lo0 = 40.835, -3.955
    return [(la0 + (y - p[0][0]) * e, lo0 + (x - p[0][1]) * e / math.cos(math.radians(la0)),
             1240 + sum(h * (1 - math.cos(j * 2 * math.pi * i / n)) / 2 for j, h in alto)) for i, (y, x) in enumerate(p)]


def gpx(pts, ritmo=None, sale=None):
    """GPX de la ruta; con `ritmo` y `sale`, el que exporta un reloj (con hora y pulso)."""
    t, trozos = 0.0, []
    for i, (la, lo, h) in enumerate(pts):
        if ritmo:
            t += (ritmo(i, pts) if i else 0)
            hora = (sale + timedelta(seconds=t)).astimezone(timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')
            extra = (f'<time>{hora}</time><extensions><gpxtpx:TrackPointExtension xmlns:gpxtpx="http://www.garmin.com/xmlschemas/TrackPointExtension/v1">'
                     f'<gpxtpx:hr>{int(158 + 9 * math.sin(i / 70))}</gpxtpx:hr></gpxtpx:TrackPointExtension></extensions>')
        else:
            extra = ''
        trozos.append(f'<trkpt lat="{la:.6f}" lon="{lo:.6f}"><ele>{h:.1f}</ele>{extra}</trkpt>')
    return ('<?xml version="1.0" encoding="UTF-8"?><gpx version="1.1" creator="Demo" xmlns="http://www.topografix.com/GPX/1/1"><trk><trkseg>'
            + ''.join(trozos) + '</trkseg></trk></gpx>').encode()


def ritmo(min_km):
    """Segundos del punto i-1 al i: más despacio cuesta arriba."""
    def f(i, p):
        (a, b, h0), (c, d, h1) = p[i - 1], p[i]
        m = math.hypot((c - a) * 111200, (d - b) * 111200 * math.cos(math.radians(a))) or 0.1
        return m / 1000 * min_km * 60 * (1 + max(-0.12, 3.2 * (h1 - h0) / m)) * (1 + 0.03 * math.sin(i / 37))
    return f


def tiempos(pts, min_km):
    f, t = ritmo(min_km), [0.0]
    for i in range(1, len(pts)):
        t.append(t[-1] + f(i, pts))
    return t


def en(pts, ts, s):
    """Punto a los `s` segundos de salir."""
    return pts[min(len(ts) - 1, bisect.bisect_left(ts, s))]


PINAR = bucle(14.2, 0.6, [(2, .22, .4), (3, .12, 1.9), (5, .06, .7), (9, .02, 2.2)], [(1, 210), (3, 90), (7, 14)])
LAGUNA = bucle(10.4, 2.3, [(2, .18, 2.6), (4, .10, .3), (7, .04, 1.1)], [(1, 70), (4, 45), (9, 8)])
CRESTAS = bucle(21.6, 4.1, [(2, .25, 1.2), (3, .10, .2), (6, .05, 2.8)], [(1, 380), (3, 160), (8, 18)])
FUENTES = bucle(7.3, 5.2, [(2, .15, .9), (5, .07, 2.0)], [(2, 60), (5, 16)])

# ---- la web de verdad, en una carpeta temporal (de usar y tirar: sin esperar al disco en cada escritura)
os.fsync = lambda fd: None
W = pathlib.Path(tempfile.mkdtemp(prefix='sigueme-demo-'))
for f in subprocess.run(['git', 'ls-files', '-co', '--exclude-standard'], cwd=RAIZ, capture_output=True, text=True, check=True).stdout.split('\n'):
    if f and not f.startswith(('android/', 'docs/', '.github/', 'pruebas/', 'demo/')) and (RAIZ / f).exists():
        (W / f).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(RAIZ / f, W / f)
sys.path.insert(0, str(W / 'herramientas'))
import directos as dm, invitados as inv, plan_avisos as pa, preparar_ruta as pr

ya = datetime.now(MADRID)
SALE = (ya - timedelta(seconds=HASTA + 90)).replace(second=0, microsecond=0)
inv.crear(str(W), 'lucia', 30, 'Lucía')
inv.crear(str(W), 'mateo', 12, 'Mateo')
RUTAS = {}
for clave, quien, nombre, pts, autor, avits in (
        ('fuentes', 'dueno', 'Vuelta de las fuentes', FUENTES, '', [('Fuente', 3.4)]),
        ('laguna', 'dueno', 'Bucle de la laguna', LAGUNA, '', [('Refugio', 5.2)]),
        ('crestas', 'lucia', 'Travesía de las crestas', CRESTAS, 'Lucía', [('Collado', 7.5), ('Ermita', 14.8)])):
    d = inv.crear_ruta(str(W), quien, nombre, gpx(pts), pr.preparar, pa.calcular)
    inv.guardar_ruta(str(W), quien, d['id'], publica=True, ocultar_m=0, autor=autor, avituallamientos=[{'name': n, 'km': k} for n, k in avits])
    RUTAS[clave] = d['id']

GENTE = [('Lucía', 5.05), ('Mateo', 5.35), ('Irene', 5.7), ('Bruno', 6.3), ('Carmen', 6.9)]


def grupo(nombre, sale, desde, hasta):
    """Una carrera de varios. Devuelve su id y lo que se veía cada PASO segundos, de `desde` a `hasta`."""
    r = dict(inv._leer_ruta(str(W), 'lucia', RUTAS['crestas']), nombre=nombre)
    c, yo = dm.crear(str(W), 'lucia', GENTE[0][0], r, sale.strftime('%Y-%m-%d'), sale.strftime('%H:%M'), pa.calcular)
    s0 = dm.salida(c).timestamp()
    ids = [yo['ident']] + [dm.unirse(str(W), c['id'], c['invitacion'], n, None, ahora=s0 - 600)['ident'] for n, _ in GENTE[1:]]
    ts = [tiempos(CRESTAS, v) for _, v in GENTE]
    pasos, parciales, antes = [], {}, {}
    de_disco, leida = dm.carrera, dm.carrera(str(W), c['id'])
    dm.carrera = lambda raiz, id_: leida                   # sin releer el fichero de la carrera en cada punto
    for s in range(desde, hasta + 1, PASO):
        for ident, t in zip(ids, ts):
            tramo = [x for x in (range(0, s + 1, PASO) if s == desde else (s,)) if x <= t[-1] + 60]      # lo de antes, de una vez
            if tramo:
                dm.recibir(str(W), ident, [{'t': s0 + x, 'lat': en(CRESTAS, t, x)[0], 'lon': en(CRESTAS, t, x)[1], 'bateria': round(96 - x / 200)} for x in tramo],
                           ahora=s0 + s + 1)
        foto = dm.publico(str(W), c['id'], ahora=s0 + s + 1)
        pasos.append(foto['corredores'])
        for g in foto['corredores']:
            if int(g['km']) != antes.get(g['cid']):            # uno nuevo por kilómetro
                antes[g['cid']] = int(g['km'])
                p = dm.parciales(str(W), c['id'], g['cid'])
                parciales.setdefault(g['cid'], []).append([(s - desde) * 1000, {'parciales': p}])
    dm.carrera = de_disco
    return c['id'], foto, pasos, parciales


VIVO, fijo, PASOS_G, PARC_G = grupo('Trail de las crestas', SALE, DESDE, HASTA)
FIN, *_ = grupo('Travesía de otoño', (ya - timedelta(days=16)).replace(hour=9, minute=30), 11000, 11000)
r = dict(inv._leer_ruta(str(W), 'dueno', RUTAS['laguna']), nombre='Nocturna de la laguna')
f = ya + timedelta(days=12)
PROX = dm.crear(str(W), 'lucia', 'Lucía', r, f.strftime('%Y-%m-%d'), '20:30', pa.calcular)[0]['id']

paso('carreras de varios')
sal, puerto = os.urandom(16), puerto_libre()
U = f'http://127.0.0.1:{puerto}'
env = dict(os.environ, ADMIN_USER='demo', BIND_HOST='127.0.0.1', PYTHONIOENCODING='utf-8',
           ADMIN_HASH='scrypt:' + sal.hex() + ':' + hashlib.scrypt(b'demo', salt=sal, n=2**14, r=8, p=1, dklen=32).hex())
SIN_ESPERAS = f"import os, runpy, sys; os.fsync = lambda fd: None; sys.path.insert(0, '.'); sys.argv = ['server.py', '{puerto}']; runpy.run_path('server.py', run_name='__main__')"
srv = subprocess.Popen([sys.executable, '-c', SIN_ESPERAS], cwd=W, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
SESION = ''


def pide(ruta, cuerpo=None, panel=True, tipo='application/json', crudo=False):
    cab = {'Origin': U, 'Content-Type': tipo, **({'Cookie': SESION} if panel and SESION else {})}
    datos = cuerpo if cuerpo is None or isinstance(cuerpo, bytes) else json.dumps(cuerpo).encode()
    try:
        with urllib.request.urlopen(urllib.request.Request(U + ruta, datos, cab), timeout=60) as x:
            t = x.read()
            return t if crudo else json.loads(t)
    except urllib.error.HTTPError as e:
        if crudo or cuerpo is None:
            return None
        raise SystemExit(f'{ruta} {str(cuerpo)[:80]}: {e.code} {e.read()[:200]}')


try:
    for _ in range(80):
        try:
            urllib.request.urlopen(U + '/robots.txt', timeout=1); break
        except OSError:
            time.sleep(0.25)
    with urllib.request.urlopen(urllib.request.Request(U + '/api/login', b'{"usuario":"demo","password":"demo"}',
                                                       {'Origin': U, 'Content-Type': 'application/json'})) as x:
        SESION = x.headers['Set-Cookie'].split(';')[0]

    def carrera(nombre, lugar, sale, pts, avits, **mas):
        c = pide('/api/live', {'action': 'config'})['carrera']
        c.update(nombre=nombre, lugar=lugar, fecha=sale.strftime('%Y-%m-%d'), hora_salida=sale.strftime('%H:%M'), distancia_km=None,
                 desnivel_m=None, limite_h=5, corredor={'nombre': 'Nora', 'dorsal': '27', 'club': 'Club Inventado', 'categoria': ''}, **mas)
        pide('/api/live', {'action': 'guardar_carrera', 'carrera': c})
        pide('/api/gpx', gpx(pts), tipo='application/gpx+xml')
        pide('/api/live', {'action': 'guardar_avituallamientos', 'avituallamientos': [{'name': n, 'km': k} for n, k in avits]})

    # dos carreras terminadas, con el fichero de un reloj inventado
    for nombre, dias, hora, pts, v, avits, corto in (('Diez de la laguna', 96, 10, LAGUNA, 5.0, [('Agua', 5.2)], 'laguna'),
                                              ('Media de las crestas', 37, 9, CRESTAS, 5.6, [('Collado', 7.5), ('Ermita', 14.8)], 'crestas')):
        sale = (ya - timedelta(days=dias)).replace(hour=hora, minute=0, second=0, microsecond=0)
        carrera(nombre, 'Sierra Inventada', sale, pts, avits, slug=f'{sale.year}-{corto}')
        pide('/api/fit', gpx(pts, ritmo(v), sale + timedelta(seconds=9)), tipo='application/octet-stream')
        pide('/api/live', {'action': 'archivar'})

    paso('carreras terminadas')

    # la que se está corriendo
    carrera('Trail del pinar', 'Sierra Inventada', SALE, PINAR, [('Fuente', 4.5), ('Refugio', 9.1), ('Mirador', 12)], slug=f'{SALE.year}-pinar')
    pide('/api/live', {'action': 'generar_avisos'})
    pide('/api/live', {'action': 'empezar', 'hora_salida': SALE.strftime('%H:%M')})
    movil, ts, vistas, s0 = pide('/api/live', {'action': 'gps_info'})['gps_id'], tiempos(PINAR, 5.4), [], SALE.timestamp()
    del_panel = []
    def punto(s):
        la, lo, h = en(PINAR, ts, s)
        return {'timestamp': datetime.fromtimestamp(s0 + s, timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ'), 'battery': {'level': round(.94 - s / 2e4, 2)},
                'coords': {'latitude': la, 'longitude': lo, 'speed': 3, 'accuracy': 5, 'altitude': h}}
    for s in range(DESDE, HASTA + 1, PASO):
        tramo = [punto(x) for x in (range(0, s + 1, PASO) if s == DESDE else (s,))]
        pide('/api/gps', {'device_id': movil, 'location': tramo}, panel=False)
        vistas.append(pide('/live.json', panel=False))
        del_panel.append(pide('/api/live', {'action': 'gps_info'})['live'])
    paso('carrera en directo grabada')

    # ---- lo que contesta el servidor
    gets = ['/api/carreras', '/api/rutas-publicas', '/api/invitado/yo', '/api/sesion', '/api/invitado/rutas', '/api/invitado/directos', '/api/invitado/abiertas']
    gets += [f'/api/ruta-publica?id={i}' for i in RUTAS.values()] + [f'/api/invitado/ruta?id={i}' for i in RUTAS.values()]
    gets += [f'/api/directo?id={i}' for i in (FIN, PROX)]
    gets += [f"/api/directo/parciales?id={FIN}&cid={g['cid']}" for g in pide(f'/api/directo?id={FIN}', panel=False)['corredores']]
    api = {q: {g: d for g in gets if (d := pide(g, panel=q == 'dueno')) is not None} for q in ('publico', 'dueno')}
    panel = {a: pide('/api/live', {'action': a}) for a in ('config', 'gps_info', 'invitados', 'rutas_todas', 'seguridad')}

    # ---- las páginas
    shutil.rmtree(SAL, True)
    (SAL / 'datos').mkdir(parents=True)
    escribe = lambda n, d: (SAL / 'datos' / f'{n}.json').write_text(json.dumps(d, ensure_ascii=False, separators=(',', ':')).replace(U, 'https://sigueme.example').replace('127.0.0.1', '203.0.113.7'), encoding='utf-8')
    escribe('publico', {'vivo': VIVO, 'api': api['publico']}); escribe('dueno', {'api': api['dueno']})
    escribe('panel', panel); escribe('directo', vistas); escribe('movil', del_panel); escribe('grupo', {'fijo': fijo, 'pasos': PASOS_G}); escribe('parciales', PARC_G)
    for f in [*W.glob('*.js'), *W.glob('*.css'), *W.glob('*.png'), W / 'og.jpg', *(W / f'{n}' for n in ('route.geojson', 'elevation.json', 'aid_stations.json', 'carrera.json'))]:
        if f.name not in ('sw.js', 'sw-avisos.js'):
            shutil.copy(f, SAL / f.name)
    (SAL / 'resultado.json').write_text('null')
    for c in ('lib', 'fonts'):
        shutil.copytree(W / c, SAL / c)
    (SAL / 'gpx').mkdir()
    for i in RUTAS.values():
        (SAL / 'gpx' / f'{i}.gpx').write_bytes(pide(f'/api/ruta-publica/reloj.gpx?id={i}', crudo=True))
    (SAL / 'ruta-carrera.gpx').write_bytes(pide('/ruta-carrera.gpx', crudo=True))
    for f in ('demo.js', 'demo.css'):
        shutil.copy(AQUI / f, SAL / f)
    reloj = json.dumps({'T0': int((s0 + DESDE) * 1000), 'DURA': (HASTA - DESDE) * 1000, 'PASO': PASO * 1000})

    def pagina(ruta, fichero):
        html = pide(ruta, crudo=True).decode('utf-8')
        html = re.sub(r'https?://127\.0\.0\.1(:\d+)?', 'https://sigueme.example', html)
        sube = '../' * fichero.count('/')
        html = re.sub(r'<link rel="preload" href="/api/[^>]*>\n?', '', html)      # aquí no hay API: contesta demo.js
        html = re.sub(r'(<(?:link|script|img)\b[^>]*?\b(?:href|src)=")/(?!/)', lambda m: m.group(1) + (sube or './'), html)
        if sube:        # las archivadas piden lo común con rutas relativas
            html = re.sub(r'(<(?:link|script|img)\b[^>]*?\b(?:href|src)=")(?=[\w-]+[./])(?!https?:|data:)', lambda m: m.group(1) + sube, html)
        html = html.replace('url("/fonts/', f'url("{sube}fonts/')
        html = re.sub(r'<link rel="manifest"[^>]*>', '', html)
        html = re.sub(r'<head>', f'<head>\n<meta name="robots" content="noindex">\n<link rel="stylesheet" href="{sube}demo.css">\n<script>window.DEMO_RELOJ = {reloj};</script>\n'
                      f'<script src="{sube}demo.js"></script>', html, count=1)
        (SAL / fichero).parent.mkdir(parents=True, exist_ok=True)
        (SAL / fichero).write_text(html, encoding='utf-8')

    ARCH = [c['slug'] for c in api['publico']['/api/carreras']['carreras']]
    pagina('/index.html', 'index.html')
    for n in ('inicio', 'carreras', 'rutas', 'pulseras', 'privacidad'):
        pagina(f'/{n}' + ('/' if n == 'carreras' else ''), f'{n}/index.html')
    for n in ('hoy.html', 'mis-rutas.html', 'app.html'):
        pagina('/' + n, n)
    for i in RUTAS.values():
        pagina(f'/r/{i}', f'r/{i}/index.html')
    for i in (VIVO, FIN, PROX):
        pagina(f'/d/{i}', f'd/{i}/index.html')
        (SAL / f'd/{i}/ruta.gpx').write_bytes(pide(f'/d/{i}/ruta.gpx', crudo=True))
    for s in ARCH:
        pagina(f'/{s}/', f'{s}/index.html')
        for n in ('carrera.json', 'route.geojson', 'elevation.json', 'aid_stations.json', 'resultado.json'):
            (SAL / s / n).write_bytes(pide(f'/{s}/{n}', crudo=True))
        shutil.copy(SAL / 'rider.png', SAL / s / 'rider.png')
finally:
    srv.terminate(); srv.wait()
    shutil.rmtree(W, True)

# ---- lo que el JavaScript escribe con la dirección entera
for f in SAL.glob('*.js'):
    if f.name == 'demo.js':
        continue
    t = f.read_text(encoding='utf-8')
    t = t.replace("location.origin + '/", "DEMO_BASE + '").replace("location.replace('/", "location.replace(DEMO_BASE + '").replace('location.pathname', 'DEMO_RUTA')
    t = t.replace('src="/rider.png', 'src="rider.png')
    f.write_text(t, encoding='utf-8')
for f in SAL.glob('*.css'):
    f.write_text(f.read_text(encoding='utf-8').replace('url("/fonts/', 'url("fonts/'), encoding='utf-8')
portada = (AQUI / 'index.html').read_text(encoding='utf-8').replace('__VIVO__', f'd/{VIVO}/').replace('__ARCHIVO__', f'{ARCH[0]}/')
(SITIO / 'index.html').write_text(portada, encoding='utf-8')
for f in [AQUI / 'portada.css', *AQUI.glob('*.webp'), RAIZ / 'og.jpg']:
    shutil.copy(f, SITIO / f.name)
print(f'{SAL}: {sum(1 for _ in SAL.rglob("*") if _.is_file())} ficheros, {sum(x.stat().st_size for x in SAL.rglob("*") if x.is_file()) / 1e6:.1f} MB · en directo: d/{VIVO}/')
