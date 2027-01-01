"""La repetición de una carrera terminada de varios corredores (/d/<id>): todos a la vez, con sus parciales, en el orden que llevaban; sin
quien se retiró. Datos inventados, puestos por delante del servidor. Necesita Playwright (no corre en la CI)."""
import atexit, math, subprocess, sys, time, urllib.request
from playwright.sync_api import sync_playwright
from comun import carpeta, puerto_libre, terminar
W = carpeta('repeticion_varios')
malos = []
def ok(c, t, mas=''):
    print('OK ' if c else 'MAL', t, '' if c else mas, flush=True)
    if not c: malos.append(t)
LA, LO = 42.0, -8.0; mk = 1 / 111.2; ml = mk / math.cos(math.radians(LA))
vuelta = [(LA + mk * math.sin(i / 60 * 2 * math.pi) * (1 + .15 * math.sin(i / 4)), LO + ml * (1 - math.cos(i / 60 * 2 * math.pi))) for i in range(60)]
ruta = vuelta + vuelta + [vuelta[0]]; total = round(sum(math.hypot((a[0] - b[0]) / mk, (a[1] - b[1]) / ml) for a, b in zip(ruta, ruta[1:])), 2)
PORT = puerto_libre(); U = f'http://127.0.0.1:{PORT}'
srv = subprocess.Popen([sys.executable, 'server.py', str(PORT)], cwd=W, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL); atexit.register(srv.terminate)
for _ in range(60):
    try: urllib.request.urlopen(U + '/robots.txt', timeout=1); break
    except Exception: time.sleep(0.3)
with sync_playwright() as p:
    b = p.chromium.launch(args=['--use-angle=d3d11', '--enable-gpu', '--ignore-gpu-blocklist']); fallos = []
    pon = lambda g, v, fin='change': g.evaluate("([v, f]) => { const e = document.getElementById('rep-punto'); e.value = v; e.dispatchEvent(new Event('input')); e.dispatchEvent(new Event(f)); }", [v, fin])
    # tres en meta, uno que apagó el móvil en el km 7 y uno retirado
    S0 = 1775808000; c = lambda n, sit, km, s, **m: dict(cid=f'c{n}', n=n, nombre=['Ana', 'Berto', 'Carla', 'Darío', 'Eva'][n], situacion=sit, km=km, salida=S0 + n * 20, tiempo_s=s, **m)
    ritmo = [300, 330, 360, 400]; gente = [c(i, 'en_meta', total, int(ritmo[i] * total), lat=ruta[-1][0], lon=ruta[-1][1]) for i in range(3)] + [c(3, 'corriendo', 7.0, 2800), c(4, 'retirado', 4.0, 1500)]
    datos = {'id': 'aaaaaaaaaa', 'nombre': 'Dos vueltas', 'fecha': '2026-04-10', 'hora_salida': '10:00', 'distancia_km': total, 'desnivel_m': 50, 'ruta': [[q[1], q[0]] for q in ruta], 'perfil': [], 'subidas': [],
             'salida_ts': S0, 'estado': 'terminada', 'corredores': gente}
    pedidos = []
    def parciales(r):
        n = int(r.request.url[-1]); pedidos.append(n); r.fulfill(json={'parciales': [ritmo[n]] * int(gente[n]['km'])})
    def varios(w, **k):
        g = b.new_context(viewport={'width': w, 'height': 800}, locale='es-ES', service_workers='block', is_mobile=w < 700, has_touch=w < 700, **k).new_page(); g.on('pageerror', lambda e: fallos.append(str(e)[:200]))
        g.route('**/api/directo?*', lambda r: r.fulfill(json=datos)); g.route('**/api/directo/parciales?*', parciales)
        g.goto(U + '/d/aaaaaaaaaa', wait_until='domcontentloaded')
        for _ in range(100):
            if g.evaluate("() => !!mapa && estiloListo && !document.getElementById('repetir').hidden"): break
            g.wait_for_timeout(200)
        g.wait_for_timeout(1500); return g
    KM = "() => Object.fromEntries(rep.quien.map(q => [q.g.nombre, q.km]))"
    g = varios(390); antes = g.evaluate("() => Object.fromEntries(Object.entries(marcas).map(([k, m]) => [k, m.getLngLat().toArray()]))"); g.click('#repetir'); g.wait_for_timeout(1500)
    ok(sorted(pedidos) == [0, 1, 2, 3] and set(g.evaluate(KM)) == {'Ana', 'Berto', 'Carla', 'Darío'}, 'salen todos menos quien se retiró', pedidos)
    g.click('#rep-pausa'); pon(g, 500); g.wait_for_timeout(500); s = (ritmo[2] * total + 40) / 2; y = g.evaluate(KM); esp = {n: min(7.0 if n == 'Darío' else total, (s - i * 20) / ritmo[i]) for i, n in enumerate(['Ana', 'Berto', 'Carla', 'Darío'])}
    ok(all(abs(y[n] - esp[n]) < .03 for n in esp), 'cada uno va por el km que le toca a esa hora', (y, esp))
    txt = g.inner_text('#rep-texto'); ok('1º Ana' in txt and '2º Berto a' in txt and '3º Carla a' in txt and 'Darío' not in txt, 'con el orden de la carrera en ese momento', txt)
    ok(g.evaluate("() => { const a = document.getElementById('rep-barra').getBoundingClientRect(), m = document.getElementById('mapa').getBoundingClientRect(); return a.left >= m.left && a.right <= m.right && a.bottom <= m.bottom && document.documentElement.scrollWidth <= screen.width; }"), 'los mandos caben en el mapa')
    if len(sys.argv) > 1: g.screenshot(path=sys.argv[1] + '-rep-varios.png')
    pon(g, 990); g.wait_for_timeout(300); ok('1º Ana ' in g.inner_text('#rep-texto') and 'h ' in g.inner_text('#rep-texto'), 'quien llegó, con su tiempo', g.inner_text('#rep-texto'))
    pon(g, 990, 'pointerup'); g.click('#rep-pausa')
    for _ in range(60):
        if g.is_hidden('#rep-barra'): break
        g.wait_for_timeout(200)
    fin = g.evaluate("() => Object.fromEntries(Object.entries(marcas).map(([k, m]) => [k, m.getLngLat().toArray()]))")
    ok(g.is_hidden('#rep-barra') and '▶' in g.inner_text('#repetir') and fin == antes, 'al acabar se cierra sola y cada uno queda donde estaba', (antes, fin))
    g.evaluate("elegir('c1')"); g.wait_for_timeout(1500); g.click('#repetir'); g.wait_for_timeout(2500); ok(g.evaluate("siguiendo") == 'c1', 'con uno elegido, la cámara va con él')
    g.click('#repetir'); g.wait_for_timeout(300); ok(g.is_hidden('#rep-barra') and g.evaluate('rep === null'), 'y se puede parar a medias')
    g.context.close(); g = varios(1200, reduced_motion='reduce'); g.click('#repetir'); g.wait_for_timeout(1500); ok(g.evaluate('rep !== null && siguiendo === null'), 'con «reducir movimiento», la cámara quieta')
    datos['corredores'] = [gente[4]]; g.reload(); g.wait_for_timeout(2500); ok(g.is_hidden('#repetir'), 'sin nadie que repetir, no hay botón')
    ok(not fallos, 'sin errores', fallos); b.close()
terminar(malos)
