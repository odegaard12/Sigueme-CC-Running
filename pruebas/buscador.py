"""El buscador de carreras y rutas, el salto al contenido y que con pocas no estorbe. Necesita Playwright (no corre en la CI)."""
import atexit, hashlib, json, os, pathlib, shutil, subprocess, sys, time, urllib.request
from playwright.sync_api import sync_playwright

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from comun import RAIZ, MIDE, carpeta, gpx_inventado, puerto_libre
W = carpeta('buscador')
for f in [*RAIZ.glob('*.html'), *RAIZ.glob('*.js'), *RAIZ.glob('*.css')]: shutil.copy(f, W / f.name)
sys.path.insert(0, str(W / 'herramientas'))
import directos as dm, invitados as inv, plan_avisos as pa, preparar_ruta as pr
NOMBRES = ['Subida al Faro', 'Vuelta a la Laguna', 'Trail del Río', 'Media de la Peña', 'Cresta Norte', 'Ronda del Molino', 'Senda de los Castaños']
malos = []
def ok(c, t):
    print('OK ' if c else 'MAL', t)
    if not c: malos.append(t)
gpx = gpx_inventado(km=8)
for u in ('ana', 'berto'): inv.crear(str(W), u, 30, u.title())
for i, n in enumerate(NOMBRES):
    u = 'ana' if i < 4 else 'berto'
    d = inv.crear_ruta(str(W), u, n, gpx, pr.preparar, pa.calcular); inv.guardar_ruta(str(W), u, d['id'], publica=True)
    t = time.time() - (10 + i) * 86400
    c, _ = dm.crear(str(W), u, u.title(), inv._leer_ruta(str(W), u, d['id']), time.strftime('%Y-%m-%d', time.localtime(t)), '10:00', pa.calcular)
    dm.unirse(str(W), c['id'], c['invitacion'], 'Carla', ahora=t - 86400)
PORT = puerto_libre(); U = f'http://127.0.0.1:{PORT}'; sal = os.urandom(16)
env = dict(os.environ, ADMIN_USER='prueba', BIND_HOST='127.0.0.1', PYTHONIOENCODING='utf-8',
           ADMIN_HASH='scrypt:' + sal.hex() + ':' + hashlib.scrypt(b'clave', salt=sal, n=2**14, r=8, p=1, dklen=32).hex())
srv = subprocess.Popen([sys.executable, 'server.py', str(PORT)], cwd=W, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
atexit.register(srv.terminate)
for _ in range(60):
    try: urllib.request.urlopen(U + '/robots.txt', timeout=1); break
    except Exception: time.sleep(0.3)

g = next(r['id'] for r in inv.publicas(str(W)) if r['nombre'] == 'Media de la Peña')
ok('media-de-la-pena-reloj.gpx' in urllib.request.urlopen(U + '/api/ruta-publica/reloj.gpx?id=' + g).headers['Content-Disposition'], 'el GPX se baja con su nombre, sin tildes ni huecos')
with sync_playwright() as p:
    b = p.chromium.launch(); fallos = []
    for ancho in (390, 1300):
        g = b.new_context(viewport={'width': ancho, 'height': 840}, is_mobile=ancho < 700, has_touch=ancho < 700, locale='es-ES', reduced_motion='reduce').new_page()
        g.on('pageerror', lambda e: fallos.append(str(e)[:150]))
        for u, que in (('/carreras/', 'carreras'), ('/rutas', 'rutas')):
            g.goto(U + u); g.wait_for_selector('.filtro input')
            vis = lambda: g.locator('main article:visible').count()
            todas = vis(); g.fill('.filtro input', 'RIO trail')
            ok(todas == 7 and vis() == 1 and g.inner_text('main article:visible h2').lower() == 'trail del río', f'{que} a {ancho}: sin tilde, en mayúsculas y al revés, la encuentra')
            if len(sys.argv) > 1: g.screenshot(path=f'{sys.argv[1]}-{que}{ancho}.png')
            g.fill('.filtro input', 'la'); n = vis()
            ok(n == 2 and g.inner_text('.filtro-n') == '2 de 7', f'{que} a {ancho}: dice cuántas ({n})')
            g.fill('.filtro input', 'bajar'); ok(vis() == 0, f'{que} a {ancho}: lo que pone en los botones no cuenta')
            g.fill('.filtro input', 'zzz'); ok(vis() == 0 and 'Nada con «zzz»' in g.inner_text('.filtro-n'), f'{que} a {ancho}: sin resultados lo dice')
            g.fill('.filtro input', ''); ok(vis() == 7 and not g.evaluate(MIDE), f'{que} a {ancho}: al borrar vuelven todas y nada se sale')
            if len(sys.argv) > 1: g.screenshot(path=f'{sys.argv[1]}-{que}{ancho}-todas.png')
        g.goto(U + '/rutas'); g.wait_for_selector('main article'); g.keyboard.press('Tab')
        ok(g.evaluate("document.activeElement.className") == 'salto' and g.locator('.salto').bounding_box()['y'] >= 0, f'a {ancho}: la primera parada del teclado es «Saltar al contenido»')
        g.wait_for_timeout(300)
        if len(sys.argv) > 1: g.screenshot(path=f'{sys.argv[1]}-salto{ancho}.png')
        g.keyboard.press('Enter'); ok(g.evaluate("document.activeElement.tagName") == 'MAIN', f'a {ancho}: y lleva al contenido')
    for d in inv.rutas(str(W), 'berto'): inv.borrar_ruta(str(W), 'berto', d['id'])
    g = b.new_page(); g.goto(U + '/rutas'); g.wait_for_selector('main article'); g.wait_for_timeout(300)
    ok(g.locator('main article').count() == 4 and not g.locator('.filtro').count(), 'con cuatro rutas no sale el buscador')
    for i, n in enumerate(NOMBRES):      # el panel: siete carreras archivadas
        d = W / 'carreras' / f'2026-prueba-{i}'; d.mkdir(parents=True)
        (d / 'carrera.json').write_text(json.dumps({'nombre': n, 'fecha': f'2026-0{i + 1}-10', 'hora_salida': '10:00', 'distancia_km': 10 + i}), encoding='utf-8')
        (d / 'resultado.json').write_text(json.dumps({'tiempo_oficial_s': 3600 + i}), encoding='utf-8')
    g = b.new_context(viewport={'width': 390, 'height': 840}, is_mobile=True, has_touch=True, locale='es-ES').new_page(); g.on('pageerror', lambda e: fallos.append(str(e)[:150]))
    g.goto(U + '/mis-rutas.html'); g.fill('#usuario', 'prueba'); g.fill('#codigo', 'clave'); g.press('#codigo', 'Enter'); g.wait_for_url('**/hoy.html*')
    g.wait_for_selector('#sec-hoy h1'); g.goto(U + '/hoy.html#carrera'); g.wait_for_selector('#c-term .filtro input'); g.fill('#c-term .filtro input', 'pena')
    ok(g.locator('#c-term .fila:visible').count() == 1 and g.evaluate("document.querySelector('#c-term h2').nextElementSibling.className") == 'filtro', '«Mis carreras»: el buscador, debajo de «Terminadas»')
    if len(sys.argv) > 1: g.screenshot(path=f'{sys.argv[1]}-panel.png', full_page=True)
    ok(not fallos, f'sin errores de JavaScript {fallos}')
print('BUSCADOR_OK' if not malos else 'FALLAN: ' + '; '.join(malos)); sys.stdout.flush()
srv.terminate(); shutil.rmtree(W, True); os._exit(1 if malos else 0)
