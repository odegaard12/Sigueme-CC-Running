"""Seguir a un corredor en el directo de varios, su ritmo por km y la lista del panel cuando algo no carga. Necesita Playwright (no corre en la CI)."""
import atexit, hashlib, json, os, subprocess, sys, time, urllib.request
from datetime import datetime, timedelta
from playwright.sync_api import sync_playwright

from comun import RAIZ, carpeta, gpx_inventado, puerto_libre, terminar
W = carpeta('seguir')
import shutil
for f in [*RAIZ.glob('*.html'), *RAIZ.glob('*.js'), *RAIZ.glob('*.css')]: shutil.copy(f, W / f.name)
if not (W / 'lib').exists(): shutil.copytree(RAIZ / 'lib', W / 'lib')
sys.path.insert(0, str(W / 'herramientas'))
import directos as dm, invitados as inv, plan_avisos as pa, preparar_ruta as pr
malos = []
def ok(c, t):
    print('OK ' if c else 'MAL', t, flush=True)
    if not c: malos.append(t)
sale = datetime.now() - timedelta(minutes=30)
det = inv.crear_ruta(str(W), inv.DUENO, 'Ruta', gpx_inventado(km=10), pr.preparar, pa.calcular); r = inv._leer_ruta(str(W), inv.DUENO, det['id'])
c, _ = dm.crear(str(W), inv.DUENO, 'Ana', r, sale.strftime('%Y-%m-%d'), sale.strftime('%H:%M'), pa.calcular)
dm.unirse(str(W), c['id'], c['invitacion'], 'Bea')
PORT = puerto_libre(); U = f'http://127.0.0.1:{PORT}'; sal = os.urandom(16)
env = dict(os.environ, ADMIN_USER='prueba', BIND_HOST='127.0.0.1', PYTHONIOENCODING='utf-8',
           ADMIN_HASH='scrypt:' + sal.hex() + ':' + hashlib.scrypt(b'clave', salt=sal, n=2**14, r=8, p=1, dklen=32).hex())
srv = subprocess.Popen([sys.executable, 'server.py', str(PORT)], cwd=W, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
atexit.register(srv.terminate)
for _ in range(60):
    try: urllib.request.urlopen(U + '/robots.txt', timeout=1); break
    except Exception: time.sleep(0.3)
base = json.loads(urllib.request.urlopen(U + '/api/directo?id=' + c['id'], timeout=20).read()); L = base['ruta']; N = len(L)
estado = {'t': 0.1, 'fin': False}
def directo(route, request):
    d = json.loads(json.dumps(base)); d['estado'] = 'terminada' if estado['fin'] else 'en_directo'
    for i, g in enumerate(d['corredores']):
        t = estado['t'] if i == 0 else 0.05; p = L[int(t * (N - 1))]
        g.update(lon=p[0], lat=p[1], km=t * d['distancia_km'], situacion='corriendo', visto=time.time(), salida=time.time() - 1800, tiempo_s=1800, lejos=False)
    route.fulfill(json=d)
CENTRO = """() => { const g = datos.corredores[0], p = mapa.project(sitio(g).pos), c = mapa.getContainer(); const x = p.x / c.clientWidth, y = p.y / c.clientHeight; return x > .1 && x < .9 && y > .1 && y < .9; }"""
with sync_playwright() as p:
    b = p.chromium.launch(); fallos = []
    def pag(w=1100):
        g = b.new_context(viewport={'width': w, 'height': 840}, locale='es-ES', reduced_motion='reduce', service_workers='block').new_page()
        g.on('pageerror', lambda e: fallos.append(str(e)[:150])); return g
    g = pag(); g.route('**/api/directo?*', directo)
    g.goto(U + '/d/' + c['id'], wait_until='domcontentloaded'); g.wait_for_function('() => mapa && estiloListo && Object.keys(marcas).length === 2', timeout=40000)
    def avanza(t): estado['t'] = t; g.evaluate('() => cargar()'); g.wait_for_timeout(500)
    g.locator('.cara').first.click(); g.wait_for_timeout(600)
    ok(g.evaluate(CENTRO), 'al tocar a un corredor, el mapa va a él')
    for t in (0.3, 0.5, 0.7): avanza(t); ok(g.evaluate(CENTRO), f'  y lo sigue al avanzar ({int(t * 100)} % del recorrido)')
    g.evaluate("() => mapa.fire('dragstart')"); avanza(0.2)
    ok(not g.evaluate(CENTRO), '  mover el mapa a mano lo suelta')
    g.evaluate('() => verEnMapa(datos.corredores[0].cid)'); g.wait_for_timeout(600); ant = g.evaluate('siguiendo !== null'); g.evaluate('mapa.getCanvas().focus()'); g.keyboard.press('ArrowRight'); g.wait_for_timeout(400)
    ok(ant and g.evaluate('siguiendo === null'), '  y con las flechas del teclado, también')
    ok('en cuanto lleve el primer' in g.inner_text('#parc-tit'), 'sin un kilómetro hecho: ' + g.inner_text('#parc-tit'))
    estado['fin'] = True; avanza(0.2); ok('no hay ritmo por km' in g.inner_text('#parc-tit'), 'con la carrera acabada no promete nada: ' + g.inner_text('#parc-tit'))
    # el enlace de un corredor: quien lo abre ya lo va siguiendo
    estado.update(fin=False, t=0.6); g = pag(); g.route('**/api/directo?*', directo); g.add_init_script("window.mandado = []; navigator.share = d => { mandado.push(d.url); return Promise.resolve(); }")
    g.goto(U + '/d/' + c['id'], wait_until='domcontentloaded'); g.wait_for_selector('.cara'); g.wait_for_timeout(300); g.click('#compartir')
    g.locator('.cara').first.click(); rot = g.inner_text('#compartir'); g.click('#compartir'); g.wait_for_timeout(200); env1 = g.evaluate('mandado')
    ok('ana' in rot.lower() and env1[0].endswith('/d/' + c['id']) and '#c=' in env1[1], f'con un corredor elegido se comparte el suyo: {rot}')
    LISTO = '() => mapa && estiloListo && Object.keys(marcas).length === 2'
    h = pag(390); h.route('**/api/directo?*', directo); h.goto(env1[1], wait_until='domcontentloaded'); h.wait_for_function(LISTO, timeout=40000); h.wait_for_timeout(500)
    ok(h.evaluate(CENTRO) and h.evaluate('mapa.getZoom()') >= 14 and h.locator('.cara.sel').inner_text().startswith('A') and h.evaluate('scrollY') == 0, '  quien abre el enlace ve el mapa ya en él, sin saltos de página')
    if len(sys.argv) > 1: h.screenshot(path=sys.argv[1] + '-enlace.png', full_page=True)
    estado['t'] = 0.9; h.evaluate('() => cargar()'); h.wait_for_timeout(500); ok(h.evaluate(CENTRO), '  y lo sigue al avanzar')
    h = pag(390); h.route('**/api/directo?*', directo); h.goto(U + '/d/' + c['id'] + '#c=noexiste', wait_until='domcontentloaded'); h.wait_for_function(LISTO, timeout=40000); h.wait_for_timeout(300)
    ok(h.locator('.cara.sel').count() == 0 and h.inner_text('#compartir').lower() == 'compartir el directo', '  un enlace de alguien que ya no está abre la carrera entera')
    g = pag(); g.route('**/api/directo?*', directo); estado['fin'] = False; g.route('**/api/directo/parciales*', lambda route: route.fulfill(status=503, json={'error': 'x'}))
    g.goto(U + '/d/' + c['id'], wait_until='domcontentloaded'); g.wait_for_selector('.cara'); g.locator('.cara').first.click(); g.wait_for_timeout(700)
    ok(g.locator('#parciales').is_hidden(), 'si el servidor falla, no dice que le falte el primer kilómetro')
    # el panel, mirado al día siguiente: la que ya salió y aún no tiene señal sigue en la lista (desaparecía a medianoche)
    g = pag(390); g.clock.install(time=sale + timedelta(days=1)); g.goto(U + '/mis-rutas.html'); g.fill('#usuario', 'prueba'); g.fill('#codigo', 'clave'); g.press('#codigo', 'Enter'); g.wait_for_url('**/hoy.html*', timeout=20000)
    g.evaluate("() => { location.hash = 'carrera'; }"); g.wait_for_selector('#c-prox')
    t = g.inner_text('#c-prox').lower(); ok('ruta' in t and 'sin señal todavía' in t, 'panel: pasada la medianoche, la carrera que espera señal sigue en «Próximas» y lo dice')
    g = pag(390); g.goto(U + '/mis-rutas.html'); g.fill('#usuario', 'prueba'); g.fill('#codigo', 'clave'); g.press('#codigo', 'Enter'); g.wait_for_url('**/hoy.html*', timeout=20000)
    g.route('**/api/invitado/directos', lambda route: route.fulfill(status=500, json={'error': 'x'}))
    g.evaluate("() => { location.hash = 'carrera'; }"); g.wait_for_selector('#c-prox')
    ok(g.get_by_text('Faltan carreras en esta lista').is_visible(), 'panel: si no carga todo, lo dice')
    if len(sys.argv) > 1: g.screenshot(path=sys.argv[1] + '-falta.png')
    g.unroute('**/api/invitado/directos')
    if g.locator('#c-otra').count(): g.click('#c-otra')
    g.wait_for_timeout(1500); ok(not g.get_by_text('Faltan carreras en esta lista').is_visible() and 'Ruta' in g.inner_text('#sec-carrera'), '  y «Reintentar» lo arregla')
    g.click('[data-abrir]'); g.click('#c-anadir'); g.fill('#n-nombre', 'Fuente'); g.fill('#n-km', '45'); g.click('#n-add')
    ok('más allá de la meta' in g.inner_text('#toast') and not g.locator('#c-avit .fila').count(), '  un avituallamiento pasado de la meta avisa al añadirlo: ' + g.inner_text('#toast'))
    g.fill('#n-km', '4,5'); g.click('#n-add'); ok(g.locator('#c-avit .fila').count() == 1, '  y con el km bueno entra')
    # el mapa pequeño de «Hoy» en una ruta circular: la salida y la meta son el mismo sitio
    hecho = lambda x: g.evaluate("x => { RUTA = Array.from({length: 41}, (_, i) => [-8.7 + .01 * Math.cos(i * Math.PI / 20), 42.6 + .01 * Math.sin(i * Math.PI / 20)]); const c = document.createElement('div'); c.innerHTML = mapa(x); const p = c.querySelectorAll('path'); return p.length > 1 ? p[1].getAttribute('d').split(' ').length : 0; }", x)
    v = [hecho(x) for x in (None, 0, .5, 1)]; ok(v[0] == 0 and v[1] <= 2 and 19 <= v[2] <= 23 and v[3] >= 40, f'  el mapa de «Hoy» pinta lo hecho según el km {v}')
    # el punto rojo de «Mi panel» cuenta lo mismo que «Hoy»
    listo = {'nombre': 'X', 'fecha': '2027-05-16', 'hora_salida': '09:00', 'ruta_km': 10, 'avisos': 3, 'id_largo': True, 'app_at': 1}
    def punto(P, L={}):
        h = pag(390); h.context.add_cookies(g.context.cookies()); h.route('**/api/live', lambda route: route.fulfill(json={'ok': True, 'live': L, 'preparacion': P}))
        h.goto(U + '/carreras/'); h.wait_for_selector('a:has-text("Mi panel")'); h.wait_for_timeout(500); return h.locator('[title="Falta algo por preparar"]').count()
    ok(punto(listo) == 0 and punto(dict(listo, ruta_km=0)) == 1, 'punto rojo: sale si falta algo y no si está todo')
    ok(punto(dict(listo, avisos=0, sin_altitud=True)) == 0, '  una ruta sin altitud no puede tener avisos: no falta nada')
    ok(punto(dict(listo, app_at=0), {'igpsport_at': '2026-12-27T10:00:00Z'}) == 0, '  con iGPSPORT ya hay quien mande la posición')
    ok(not fallos, f'sin errores de JavaScript {fallos}')
srv.terminate(); terminar(malos)
