"""Cómo entra el mapa: el recorrido dibujado sale enseguida, coincide al píxel con la línea del mapa y se va solo.
python pruebas/mapa_carga.py [ancho] [carpeta de capturas] [varios|ruta|carrera]     (fotos del satélite simuladas)"""
import json, pathlib, struct, sys, time, urllib.request, zlib
from datetime import datetime, timezone
ANCHO = int(sys.argv[1]) if len(sys.argv) > 1 else 390; FOTOS = pathlib.Path(sys.argv[2]) if len(sys.argv) > 2 else None
SOLO = sys.argv[3:4]; sys.argv = sys.argv[:1]; sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from datos_extremos import U, c, ids, sync_playwright
def png(rgb):
    t = lambda n, d: struct.pack('>I', len(d)) + n + d + struct.pack('>I', zlib.crc32(n + d))
    return b'\x89PNG\r\n\x1a\n' + t(b'IHDR', struct.pack('>IIBBBBB', 256, 256, 8, 2, 0, 0, 0)) + t(b'IDAT', zlib.compress((b'\0' + bytes(rgb) * 256) * 256)) + t(b'IEND', b'')
SAT, ALT = png((62, 84, 52)), png((131, 232, 0)); malos = 0; retenidas = []; suelta = False
def ok(x, que, mas=''):
    global malos
    malos += not x; print('OK ' if x else 'MAL', que, '' if x else mas, flush=True)
def fotos(r):      # retenidas hasta haber medido
    if suelta: sirve(r)
    else: retenidas.append(r)
def sirve(r): r.fulfill(status=200, content_type='image/png', body=ALT if 'elevation' in r.request.url else SAT, headers={'Access-Control-Allow-Origin': '*'})
# lo más que se aparta la línea del dibujo de la del mapa, en píxeles
DESVIO = '''([m, caja]) => { const map = eval(m), p = document.querySelector(caja + ' path'), n = p.getTotalLength(), R = map.getSource('ruta') || map.getSource('route');
  const L = R._data.geometry ? R._data.geometry.coordinates : R._data.features[0].geometry.coordinates, a = p.getAttribute('d').slice(1).split('L').map(q => q.split(',').map(Number));
  const paso = Math.max(1, Math.floor(L.length / 40)); let peor = 0; if (a.length !== L.length) return 'distinto número de puntos ' + a.length + ' ' + L.length;
  for (let i = 0; i < L.length; i += paso) { const q = map.project(L[i]); peor = Math.max(peor, Math.hypot(q.x - a[i][0], q.y - a[i][1])); } return peor; }'''
with sync_playwright() as p:
    b = p.chromium.launch()
    for u, n, caja, m in ((f"/d/{c['id']}", 'varios', '.tapa-mapa', 'mapa'), (f'/r/{ids[1]}', 'ruta', '.tapa-mapa', 'mapa'), ('/', 'carrera', '#cargando', 'map3d')):
        if SOLO and n not in SOLO: continue
        g = b.new_context(viewport={'width': ANCHO, 'height': 800}, locale='es-ES', is_mobile=ANCHO < 700, has_touch=ANCHO < 700, service_workers='block').new_page(); err = []
        suelta = False; retenidas.clear(); g.on('pageerror', lambda e: err.append(str(e)[:200])); g.route('**/World_Imagery/**', fotos); g.route('**/elevation-tiles-prod/**', fotos)
        if n == 'carrera':      # alguien corriendo, a mitad de ruta
            f = json.load(urllib.request.urlopen(U + '/route.geojson'))['features'][0]; q = f['geometry']['coordinates']; q = q[len(q) // 2]
            iso = lambda s: datetime.fromtimestamp(time.time() - s, timezone.utc).isoformat()
            vivo = json.dumps({'status_label': 'En carrera', 'en_marcha': True, 'started_at': iso(3600), 'lat': q[1], 'lon': q[0], 'dist_km': f['properties']['distance_km'] / 2, 'data_at': iso(5), 'fuente_posicion': 'movil'})
            g.route('**/live.json*', lambda r: r.fulfill(status=200, content_type='application/json', body=vivo))
        g.goto(U + u, wait_until='domcontentloaded', timeout=30000)
        g.wait_for_selector(caja + ' .croquis', state='attached', timeout=15000); ok(True, f'{n}: el recorrido, dibujado antes que el mapa')
        if FOTOS: g.evaluate("s => (document.querySelector(s).closest('.mapa,.map-wrap')).scrollIntoView({ block: 'center', behavior: 'instant' })", caja); g.wait_for_timeout(500); g.screenshot(path=str(FOTOS / f'{n}{ANCHO}-0.png'))
        d = None
        try:      # en cuanto el mapa tiene la línea y sigue tapado
            for _ in range(200):
                d = g.evaluate("([m, caja]) => { try { const x = eval(m); return !!document.querySelector(caja + ' .croquis') && !document.querySelector(caja + '.fuera') && !!x && !!(x.getSource('ruta') || (x.getSource('route') && chinchetasPuestas)); } catch (e) { return false; } }", [m, caja])
                if d: break
                g.wait_for_timeout(50)
            d = g.evaluate(DESVIO, [m, caja]) if d else 'no se llegó a ver tapado'
        except Exception as e: d = repr(e)[:200]
        ok(isinstance(d, (int, float)) and d < 2, f'{n}: la línea del mapa cae justo encima del dibujo', d)
        if n == 'carrera':      # mientras carga se ve por dónde va y lo que lleva hecho: el azul acaba en el corredor
            x = g.evaluate('''() => { const s = croquis.svg, h = s.querySelector('.hecho').getAttribute('d') || '', f = h.split('L').pop().split(',').map(Number), c = s.querySelector('circle');
              return [currentKm, h.split('L').length, Math.hypot(f[0] - c.getAttribute('cx'), f[1] - c.getAttribute('cy'))]; }''')
            ok(x[0] > 0 and x[1] > 1 and x[2] < 25, 'carrera: el dibujo enseña lo recorrido, hasta el corredor', x)
        suelta = True
        for r in retenidas: sirve(r)
        for k in range(1, 6):
            if FOTOS: g.wait_for_timeout(120); g.screenshot(path=str(FOTOS / f'{n}{ANCHO}-{k}.png'))
        fin = time.time() + 14
        while time.time() < fin and not g.evaluate("s => { const e = document.querySelector(s); return !e || getComputedStyle(e).opacity === '0'; }", caja): g.wait_for_timeout(200)
        ok(g.evaluate("s => { const e = document.querySelector(s); return !e || getComputedStyle(e).opacity === '0'; }", caja), f'{n}: con las fotos puestas, se va')
        if n == 'carrera':
            g.wait_for_timeout(6500); x = g.evaluate('[map3d.getPitch(), !!map3d.getTerrain(), siguiendo]'); ok(x[0] > 30 and x[1], 'carrera: acaba en 3D, con su relieve', x)
            # el pie con la hora no se reescribe si no cambia: un lector de pantalla lo repetía en cada consulta
            g.evaluate("() => { window.veces = 0; new MutationObserver(q => { veces += q.length; }).observe(document.getElementById('live-updated'), { childList: true, characterData: true, subtree: true }); }")
            for _ in range(3): g.evaluate('pollLive()'); g.wait_for_timeout(700)
            x = g.evaluate("[veces, document.getElementById('live-updated').textContent]"); ok(x[0] == 0 and 'Última' in x[1], 'carrera: el pie no se reescribe con lo mismo', x)
            # con las flechas del teclado se deja de seguir, igual que arrastrando
            g.evaluate("document.getElementById('btn-recenter').click()"); g.wait_for_timeout(900); x = [g.evaluate('siguiendo')]
            g.evaluate('map3d.getCanvas().focus()'); g.keyboard.press('ArrowRight'); g.wait_for_timeout(500); x.append(g.evaluate('siguiendo')); ok(x == [True, False], 'carrera: con las flechas se deja de seguir', x)
        if n == 'varios':      # 3D y vuelta: el relieve sube poco a poco, y pulsando deprisa manda la última
            pulsa = lambda t: g.evaluate("t => [...document.querySelectorAll('#mapa .mapa-vista button')].find(b => b.textContent === t).click()", t)
            pulsa('3D'); x = g.evaluate('mapa.getTerrain()'); ok(x and x['exaggeration'] < .5, 'varios: el relieve no sale de golpe', x)
            g.wait_for_timeout(2500); x = g.evaluate('[mapa.getTerrain().exaggeration, mapa.getPitch()]'); ok(x[0] == 1.4 and x[1] > 50, 'varios: acaba en 3D', x)
            pulsa('2D'); g.wait_for_timeout(150); pulsa('3D'); g.wait_for_timeout(150); pulsa('2D'); g.wait_for_timeout(2500)
            x = g.evaluate('[mapa.getTerrain(), mapa.getPitch()]'); ok(x[0] is None and x[1] < 1, 'varios: pulsando deprisa, queda lo último', x)
        ok(not err, f'{n}: sin errores', err); g.context.close()
        # sin la librería del mapa, el recorrido se queda
        if n != 'carrera':
            g = b.new_context(viewport={'width': ANCHO, 'height': 800}, service_workers='block').new_page(); g.route('**/maplibre-gl*.js', lambda r: r.abort()); g.goto(U + u, wait_until='domcontentloaded'); g.wait_for_timeout(2500)
            ok(g.is_visible('.tapa-mapa .croquis'), f'{n}: sin mapa, queda el recorrido')
            if n == 'varios': x = g.evaluate("[document.querySelectorAll('.croquis g').length, datos.corredores.filter(q => q.lat != null && !q.lejos).length]"); ok(x[0] == x[1] > 0, 'varios: sin mapa, se ve por dónde va cada uno', x); FOTOS and g.locator('#mapa').screenshot(path=str(FOTOS / f'sinmapa{ANCHO}.png'))
            g.context.close()
    b.close()
print('\n' + ('TODO BIEN' if not malos else f'FALLOS: {malos}')); sys.exit(1 if malos else 0)
