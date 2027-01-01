"""La página de una carrera terminada en un ordenador: el mapa entra en 3D sin rehacer el relieve en cada fotograma, la rueda baja la
página (y con Ctrl acerca), la ruta llena el mapa, el ritmo de cada km es el del reloj y «Mi ficha» lleva a las demás carreras.
Necesita Playwright (no corre en la CI). Con una carpeta, deja capturas."""
import atexit, json, math, shutil, subprocess, sys, time, urllib.request
from playwright.sync_api import sync_playwright
from comun import RAIZ, carpeta, puerto_libre, terminar
W = carpeta('carrera_pc')
for f in [*RAIZ.glob('*.html'), *RAIZ.glob('*.js'), *RAIZ.glob('*.css'), *RAIZ.glob('*.json')]: shutil.copy(f, W / f.name)
for d in ('lib', 'herramientas'): shutil.copytree(RAIZ / d, W / d, dirs_exist_ok=True)
malos = []
def ok(c, t, mas=''):
    print('OK ' if c else 'MAL', t, '' if c else mas, flush=True)
    if not c: malos.append(t)
# un circuito inventado de 12 km; el km 4 más rápido, el 7 más lento y once minutos parado en el 10
LA, LO = 42.0, -8.0; mk = 1 / 111.195; ml = mk / math.cos(math.radians(LA)); R = 12 / (2 * math.pi)
en = lambda km: [LA + mk * R * math.sin(km / R), LO + ml * R * (1 - math.cos(km / R))]
RITMO = [330] * 12; RITMO[3] = 290; RITMO[6] = 390; RITMO[9] += 660
def traza(ritmo):
    t, l = 0.0, []
    for i in range(241): km = i / 20; l.append([*en(km), round(t)]); t += ritmo[min(11, int(km))] / 20
    return l
def carrera(slug, nombre, fecha, tr):
    a = W / 'carreras' / slug; a.mkdir(parents=True, exist_ok=True); pon = lambda n, d: (a / n).write_text(json.dumps(d), encoding='utf-8')
    pon('carrera.json', {'nombre': nombre, 'fecha': fecha, 'hora_salida': '10:00', 'distancia_km': 12, 'desnivel_m': 100, 'modalidad': 'Carrera'})
    pon('route.geojson', {'type': 'FeatureCollection', 'features': [{'type': 'Feature', 'properties': {'name': nombre, 'distance_km': 12, 'elevation_gain_m': 100}, 'geometry': {'type': 'LineString', 'coordinates': [en(i / 20)[::-1] for i in range(241)]}}]})
    pon('aid_stations.json', [{'name': 'Agua', 'km': 6.0, 'lat': en(6)[0], 'lon': en(6)[1]}])
    pon('resultado.json', {'carrera': nombre, 'salida': fecha + 'T08:00:00+00:00', 'llegada': fecha + 'T09:30:00+00:00', 'tiempo_oficial_s': tr[-1][2], 'distancia_km': 12, 'desnivel_m': 100, 'pasos': [], 'traza': tr})
carrera('2026-real', 'Una con un nombre largo de los que no caben en una línea · Memorial de la Ría', '2026-04-10', traza(RITMO))
carrera('2026-repartida', 'Repartida a ritmo fijo', '2026-03-10', traza([340] * 12))
PORT = puerto_libre(); U = f'http://127.0.0.1:{PORT}'
srv = subprocess.Popen([sys.executable, 'server.py', str(PORT)], cwd=W, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL); atexit.register(srv.terminate)
for _ in range(60):
    try: urllib.request.urlopen(U + '/robots.txt', timeout=1); break
    except Exception: time.sleep(0.3)
CUENTA = '''window.__rel = 0; let ml; Object.defineProperty(window, 'maplibregl', { configurable: true, get: () => ml, set: v => { ml = v; const p = v.Map.prototype, o = p.setTerrain; p.setTerrain = function (t) { if (t) window.__rel++; return o.call(this, t); }; } });'''
CABE = '''() => { const c = map3d.getCanvas(), h = HUECO_MAPA(), p = routeLatLon.map(q => map3d.project([q[1], q[0]])), x = p.map(q => q.x), y = p.map(q => q.y), an = c.clientWidth, al = c.clientHeight - h.top - h.bottom;
  return { x: [Math.min(...x), Math.max(...x)].map(Math.round), y: [Math.min(...y), Math.max(...y)].map(Math.round), caja: [an, h.top, c.clientHeight - h.bottom], dentro: Math.min(...x) > 0 && Math.max(...x) < an && Math.min(...y) > h.top - 5 && Math.max(...y) < c.clientHeight - h.bottom + 5, llena: Math.max((Math.max(...x) - Math.min(...x)) / an, (Math.max(...y) - Math.min(...y)) / al) }; }'''
def espera(g, js, n=100):
    for _ in range(n):
        if g.evaluate(js): return True
        g.wait_for_timeout(200)
with sync_playwright() as p:
    b = p.chromium.launch(args=['--use-angle=d3d11', '--enable-gpu', '--ignore-gpu-blocklist']); fallos = []
    def abre(slug, w, h, espera_mapa=True):
        g = b.new_context(viewport={'width': w, 'height': h}, locale='es-ES', service_workers='block').new_page(); g.on('pageerror', lambda e: fallos.append(str(e)[:200])); g.add_init_script(CUENTA)
        g.goto(f'{U}/{slug}/', wait_until='domcontentloaded')
        ok(espera(g, "() => mapReady && routeLatLon.length > 0 && !document.getElementById('aviso-resultado').hidden" + (" && (map3d.getTerrain() || {}).exaggeration === 1.4 && !map3d.isMoving()" if espera_mapa else '')), f'{slug} a {w}×{h} carga'); g.wait_for_timeout(300); return g
    g = abre('2026-real', 2133, 950)
    x = g.evaluate(CABE); ok(x['dentro'] and x['llena'] > .85, 'en 3D la ruta entera llena el mapa, sin quedar bajo los botones ni el perfil', x)
    ok(g.evaluate('__rel') <= 1, 'el relieve se monta una vez, no en cada fotograma', g.evaluate('__rel'))
    z = g.evaluate('map3d.getZoom()'); g.mouse.move(800, 500); g.mouse.wheel(0, 400); g.wait_for_timeout(600)
    ok(g.evaluate('scrollY') > 200 and g.evaluate('map3d.getZoom()') == z, 'la rueda sobre el mapa baja la página', [g.evaluate('scrollY'), g.evaluate('map3d.getZoom()') - z])
    g.evaluate('scrollTo(0, 0)'); g.wait_for_timeout(200)
    for i, cual in ((0, '2D'), (1, '3D')):
        g.click(f'#btn-vista button >> nth={i}'); g.wait_for_timeout(1500); x = g.evaluate(CABE); ok(x['dentro'] and x['llena'] > .8, f'al pasar a {cual} se reencuadra', x)
    ok(g.evaluate('__rel') <= 1 and g.evaluate('map3d.getTerrain().exaggeration') == 1.4, '  y tampoco rehace el relieve', g.evaluate('__rel'))
    g.click('.maplibregl-ctrl-zoom-in'); g.wait_for_timeout(700); ok(g.evaluate('map3d.getZoom()') > z + .5, 'el botón + acerca'); z = g.evaluate('map3d.getZoom()')
    g.keyboard.down('Control'); g.mouse.move(800, 500); g.mouse.wheel(0, -300); g.keyboard.up('Control'); g.wait_for_timeout(700); ok(g.evaluate('map3d.getZoom()') > z, 'con Ctrl, la rueda acerca')
    t = g.evaluate("() => { const e = document.getElementById('titulo-cd'); return e.scrollWidth <= e.clientWidth && getComputedStyle(e).textOverflow !== 'ellipsis' && document.documentElement.scrollWidth <= innerWidth; }"); ok(t, 'el título sale entero')
    k = g.evaluate("[...document.querySelectorAll('#km-barras li')].map(l => [l.querySelector('.km').textContent, l.querySelector('b').textContent, l.className])")
    mm = lambda s: f'{s // 60}:{s % 60:02d}'; seg = lambda v: int(v.split(':')[0]) * 60 + int(v.split(':')[1])
    ok(len(k) == 12 and all(abs(seg(a[1]) - r) <= 6 for a, r in zip(k, RITMO)), 'el ritmo de cada km es el del reloj', k)
    ok('mejor' in k[3][2] and 'rapido' in k[3][2] and 'lento' in k[9][2], '  y señala el mejor y el más lento', k)
    if len(sys.argv) > 1: g.screenshot(path=sys.argv[1] + '/carrera_pc.png', full_page=True)
    # la repetición: con el relieve puesto, la foto a media altura aunque suba al monte, y sin tocar los datos de las líneas (paraba la gráfica)
    g.evaluate("() => { window.__datos = 0; const p = Object.getPrototypeOf(map3d.getSource('route')), o = p.setData; p.setData = function (d) { window.__datos++; return o.call(this, d); }; }")
    g.click('#btn-repeticion'); g.wait_for_timeout(2500)
    foto = "() => { const r = document.querySelector('.map3d-rider').getBoundingClientRect(), c = map3d.getCanvas().getBoundingClientRect(); return [currentKm, (r.top + r.height / 2 - c.top) / c.height]; }"; v = []
    for x in (200, 500, 800):
        g.evaluate("v => { const e = document.getElementById('rep-punto'); e.value = v; e.dispatchEvent(new Event('input')); e.dispatchEvent(new Event('change')); }", x); g.wait_for_timeout(2500); v.append(g.evaluate(foto))
    ok(v[0][0] < v[1][0] < v[2][0] and all(.3 < y < .6 for _, y in v), 'en la repetición la cámara sube y baja con la foto', v)
    ok(g.evaluate('__datos') == 0 and g.evaluate('(map3d.getTerrain() || {}).exaggeration') == 1.4, '  con el relieve puesto y sin volver a subir las líneas', g.evaluate('__datos'))
    g.click('#btn-repeticion'); g.wait_for_timeout(2000); x = g.evaluate(CABE); ok(x['dentro'] and x['llena'] > .8, '  y al parar vuelve a la ruta entera', x)
    g.click('#ver-ficha'); espera(g, "!document.getElementById('ficha-otras').hidden", 30)
    f = g.evaluate("({ total: document.getElementById('ficha-total').innerText, otras: [...document.querySelectorAll('#ficha-lista a')].map(a => a.pathname), aqui: document.querySelectorAll('#ficha-lista [aria-current]').length })")
    ok('24' in f['total'] and f['otras'] == ['/2026-repartida/'] and f['aqui'] == 1, '«Mi ficha» suma las carreras y lleva a las demás', f)
    g.click('#ficha-lista a'); ok(espera(g, "location.pathname === '/2026-repartida/' && typeof mapReady !== 'undefined'", 40), '  y el salto de una a otra va con su fundido', fallos); g.wait_for_timeout(1500)
    g.context.close(); g = abre('2026-real', 1366, 768)
    # alturas públicas con agujas: una de 2 puntos de ancho y un pozo se igualan; una ladera de verdad ni se toca
    a = g.evaluate('''async () => { const A = (x, y) => 10 + y * 20 + (x >= 99 && x <= 100 && y >= 99 && y <= 100 ? 900 : 0) - (x === 200 && y === 50 ? 2000 : 0), c = document.createElement('canvas'); c.width = c.height = 256; const t = c.getContext('2d', { willReadFrequently: true }), d = t.createImageData(256, 256);
      for (let i = 0; i < 65536; i++) { const v = A(i % 256, i >> 8) + 32768; d.data.set([v >> 8, v & 255, 0, 255], i * 4); } t.putImageData(d, 0, 0); const png = await new Promise(r => c.toBlob(r)), de = window.fetch; window.fetch = async () => new Response(png);
      const r = await bajarAlturas({ url: 'alturas://x/terrarium/10/1/1.png' }, {}); window.fetch = de; t.drawImage(r.data, 0, 0); const n = t.getImageData(0, 0, 256, 256).data, h = (x, y) => n[(y * 256 + x) * 4] * 256 + n[(y * 256 + x) * 4 + 1] - 32768;
      return [h(99, 99), h(100, 100), h(100, 99), h(200, 50), h(30, 200), !!alturasLimpias('https://s3/terrarium/10/1/1.png'), !!alturasLimpias('https://s3/terrarium/11/1/1.png'), !!alturasLimpias('https://s3/terrarium/14/1/1.png')]; }''')
    ok(all(abs(v - r) <= 60 for v, r in zip(a, (1990, 2010, 1990, 1010))) and a[4] == 4010 and a[5:] == [True, False, False], 'las agujas de las alturas públicas se quitan, y solo en los niveles de lejos', a)
    g.context.close(); g = abre('2026-repartida', 1366, 768, False); g.wait_for_timeout(500)
    ok(g.is_hidden('#bloque-km'), 'un tiempo repartido a ritmo fijo no se enseña como ritmo de cada km')
    ok(g.evaluate("document.querySelector('#map3d').getBoundingClientRect().bottom") < 768, 'a 1366×768 el mapa cabe entero, con lo siguiente asomando')
    ok(not fallos, 'sin errores', fallos); b.close()
terminar(malos)
