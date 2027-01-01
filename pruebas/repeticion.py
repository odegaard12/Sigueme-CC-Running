"""La repetición de una carrera terminada: la foto va siempre por el trazado, aunque el GPS baile, haya una parada larga o el recorrido
pase dos veces por el mismo sitio; pausa, salto a otro momento, velocidad y final. (La de varios, en repeticion_varios.py.) Necesita Playwright (no corre en la CI)."""
import atexit, json, math, random, shutil, subprocess, sys, time, urllib.request
from playwright.sync_api import sync_playwright
from comun import RAIZ, carpeta, puerto_libre, terminar
W = carpeta('repeticion')
for f in [*RAIZ.glob('*.html'), *RAIZ.glob('*.js'), *RAIZ.glob('*.css'), *RAIZ.glob('*.json')]: shutil.copy(f, W / f.name)
if not (W / 'lib').exists(): shutil.copytree(RAIZ / 'lib', W / 'lib')
malos = []
def ok(c, t, mas=''):
    print('OK ' if c else 'MAL', t, '' if c else mas, flush=True)
    if not c: malos.append(t)
# dos vueltas al mismo circuito inventado (unos 6 km cada una) y vuelta a la salida; el corredor recorta los últimos 2 km
LA, LO = 42.0, -8.0; mk = 1 / 111.2; ml = mk / math.cos(math.radians(LA))
vuelta = [(LA + mk * math.sin(i / 60 * 2 * math.pi) * (1 + .15 * math.sin(i / 4)), LO + ml * (1 - math.cos(i / 60 * 2 * math.pi))) for i in range(60)]
ruta = vuelta + vuelta + [vuelta[0]]
dist = lambda a, b: math.hypot((a[0] - b[0]) / mk, (a[1] - b[1]) / ml)
cum = [0]
for a, b in zip(ruta, ruta[1:]): cum.append(cum[-1] + dist(a, b))
total = round(cum[-1], 2); random.seed(3)
def en(km):
    i = next((i for i in range(1, len(cum)) if cum[i] >= km), len(cum) - 1); f = min(1, (km - cum[i - 1]) / (cum[i] - cum[i - 1]))
    return [ruta[i - 1][j] + f * (ruta[i][j] - ruta[i - 1][j]) for j in (0, 1)]
traza, t, km = [], 0, 0.0; ACABA = total - 2; verdad = []
while km < ACABA:
    p = en(km); traza.append([p[0] + random.gauss(0, .012) * mk, p[1] + random.gauss(0, .012) * ml, t]); verdad.append(km)
    if 5 < km < 5.1: t += 700; traza.append([p[0], p[1], t]); verdad.append(km)      # once minutos parado
    t += 30; km += .09
A = W / 'carreras' / '2026-vueltas'; A.mkdir(parents=True, exist_ok=True)
(A / 'carrera.json').write_text(json.dumps({'nombre': 'Dos vueltas', 'fecha': '2026-04-10', 'hora_salida': '10:00', 'distancia_km': total}), encoding='utf-8')
(A / 'route.geojson').write_text(json.dumps({'type': 'FeatureCollection', 'features': [{'type': 'Feature', 'properties': {'name': 'Dos vueltas', 'distance_km': total, 'elevation_gain_m': 50},
    'geometry': {'type': 'LineString', 'coordinates': [[p[1], p[0]] for p in ruta]}}]}), encoding='utf-8')
(A / 'aid_stations.json').write_text(json.dumps([{'name': 'Agua', 'km': 5.0, 'lat': en(5)[0], 'lon': en(5)[1]}]), encoding='utf-8')
(A / 'resultado.json').write_text(json.dumps({'carrera': 'Dos vueltas', 'salida': '2026-04-10T08:00:00+00:00', 'llegada': '2026-04-10T10:00:00+00:00', 'tiempo_oficial_s': t, 'tiempo_movimiento_s': t - 700,
    'distancia_km': round(ACABA, 1), 'desnivel_m': 50, 'pasos': [{'km': 5.0, 'nombre': 'Agua', 'hora': '2026-04-10T08:28:00+00:00'}], 'traza': traza}), encoding='utf-8')
PORT = puerto_libre(); U = f'http://127.0.0.1:{PORT}'
srv = subprocess.Popen([sys.executable, 'server.py', str(PORT)], cwd=W, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL); atexit.register(srv.terminate)
for _ in range(60):
    try: urllib.request.urlopen(U + '/robots.txt', timeout=1); break
    except Exception: time.sleep(0.3)
# en pantalla: cuánto se aparta la foto de su punto del trazado, y cuánto le falta a la línea azul para llegar a su borde (en píxeles)
SEP = '''() => { const r = document.querySelector('.map3d-rider').getBoundingClientRect(), c = map3d.getCanvas().getBoundingClientRect(), q = pointAtKm(currentKm / factorKm), z = map3d.project([q[1], q[0]]);
  const u = pointAtKm(lineaHasta / factorKm), f = map3d.project([u[1], u[0]]);
  return { km: currentKm, foto: Math.hypot(r.x + r.width / 2 - c.x - z.x, r.y + r.height / 2 - c.y - z.y), punta: Math.hypot(f.x - z.x, f.y - z.y) - r.width / 2, dentro: z.x > 0 && z.y > 0 && z.x < c.width && z.y < c.height }; }'''
with sync_playwright() as p:
    b = p.chromium.launch(args=['--use-angle=d3d11', '--enable-gpu', '--ignore-gpu-blocklist']); fallos = []
    def abre(w, **k):
        g = b.new_context(viewport={'width': w, 'height': 800}, locale='es-ES', service_workers='block', is_mobile=w < 700, has_touch=w < 700, **k).new_page(); g.on('pageerror', lambda e: fallos.append(str(e)[:200]))
        g.goto(U + '/2026-vueltas/', wait_until='domcontentloaded'); g.wait_for_selector('#btn-repeticion', state='visible', timeout=20000)
        for _ in range(100):
            if g.evaluate("() => mapReady && !!map3d.getSource('traveled') && routeLatLon.length > 0"): break
            g.wait_for_timeout(200)
        g.wait_for_timeout(2500)
        for _ in range(60):      # quieto del todo: mientras sube el relieve, la foto va un fotograma por detrás
            if g.evaluate("() => (map3d.getTerrain() || {}).exaggeration === 1.4 && !map3d.isMoving() && map3d.areTilesLoaded()"): break
            g.wait_for_timeout(200)
        g.wait_for_timeout(300); return g
    pon = lambda g, v: g.evaluate("v => { const e = document.getElementById('rep-punto'); e.value = v; e.dispatchEvent(new Event('input')); e.dispatchEvent(new Event('change')); }", v)
    suelta = lambda g, v: g.evaluate("v => { const e = document.getElementById('rep-punto'); e.value = v; e.dispatchEvent(new Event('input')); e.dispatchEvent(new Event('pointerup')); }", v)
    g = abre(390)
    ks = g.evaluate('() => { calcularKmsTraza(); return kmsTraza; }'); peor = max(abs(a - b) for a, b in zip(ks, verdad))
    ok(peor < .15 and all(b >= a for a, b in zip(ks, ks[1:])), f'cada punto del GPS cae en su sitio de la ruta, en la vuelta que toca (peor, {peor * 1000:.0f} m)')
    x = g.evaluate(SEP); ok(abs(x['km'] - ACABA) < .2 and x['foto'] < 2, 'sin darle, la foto está donde acabó de verdad, en la línea', x)
    g.click('#btn-repeticion'); g.wait_for_timeout(2600); m = [g.evaluate(SEP) for _ in range(12) if not g.wait_for_timeout(250)]
    ok(max(x['foto'] for x in m) < 2 and max(x['punta'] for x in m) < 0, 'mientras corre, la foto va por el trazado y la línea azul llega siempre hasta debajo de ella', m)
    ok(all(x['dentro'] for x in m) and m[-1]['km'] > m[0]['km'] and g.evaluate('siguiendo'), '  avanza y la cámara la acompaña', m)
    g.evaluate('relieveVivo()'); ok(g.evaluate('map3d.getTerrain()') is None, '  en el móvil, sin relieve mientras dura, ni aunque el mapa acabe de cargar a mitad')
    g.click('#rep-pausa'); a = g.evaluate('currentKm'); g.wait_for_timeout(500); ok(g.evaluate('currentKm') == a and g.get_attribute('#rep-pausa', 'aria-label') == 'Seguir con la repetición', 'la pausa la para')
    pon(g, 700); g.wait_for_timeout(600); y = g.evaluate(SEP); ok(y['km'] > a + 1 and y['foto'] < 2, '  y se puede ir a otro momento', y)
    ok(g.evaluate("document.querySelector('.aid-pin.pasada') !== null") and '10:28' in g.evaluate("document.querySelector('.aid-pin.pasada').dataset.hora"), '  el avituallamiento pasado dice a qué hora')
    pon(g, 100); g.wait_for_timeout(600); y = g.evaluate(SEP); ok(y['km'] < 3 and y['punta'] < 0 and not g.evaluate("!!document.querySelector('.aid-pin.pasada')"), '  también hacia atrás: la línea y las chinchetas se recogen', y)
    g.click('#rep-vel'); ok(g.inner_text('#rep-vel') == '2×' and g.get_attribute('#rep-vel', 'aria-label').startswith('2×'), 'cambia de velocidad, y se lee'); g.click('#btn-recenter'); ok(not g.evaluate('siguiendo'), '«Seguir» suelta la cámara'); g.click('#btn-recenter')
    if len(sys.argv) > 1: g.screenshot(path=sys.argv[1] + '-rep.png')
    g.click('#rep-pausa'); suelta(g, 300); a = g.evaluate('currentKm'); g.wait_for_timeout(500); ok(g.evaluate('currentKm') > a, 'soltar la barra donde estaba no la deja parada')
    pon(g, 985)
    for _ in range(60):
        if g.is_hidden('#rep-barra'): break
        g.wait_for_timeout(200)
    g.wait_for_timeout(2500); y = g.evaluate(SEP)
    ok(g.is_hidden('#rep-barra') and abs(y['km'] - ACABA) < .2 and y['foto'] < 2 and g.evaluate("map3d.getTerrain().exaggeration") == 1.4, 'al llegar se cierra sola, con la foto donde acabó y el relieve de vuelta', y)
    g.click('#btn-repeticion'); g.wait_for_timeout(300); g.click('#btn-repeticion'); g.wait_for_timeout(2200); ok(g.is_hidden('#rep-barra') and g.evaluate("map3d.getTerrain().exaggeration") == 1.4, 'darle y parar deprisa lo deja como estaba')
    g.context.close(); g = abre(1200, reduced_motion='reduce'); g.click('#btn-repeticion'); g.wait_for_timeout(1500); y = g.evaluate(SEP)
    ok(not g.evaluate('siguiendo') and y['km'] > 0 and y['foto'] < 2 and g.evaluate("!!map3d.getTerrain()"), 'con «reducir movimiento», la ruta entera y la cámara quieta', y)
    ok(not fallos, 'sin errores', fallos); b.close()
terminar(malos)
