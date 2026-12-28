"""El servidor falla a medias: da error, contesta otra cosa (la entrada de una wifi) o no contesta. Cada página lo dice claro,
no echa a quien ya estaba dentro, no dice «Guardado» sin guardar y se arregla sola al volver.
python pruebas/servidor_falla.py [error|wifi|mudo] [carpeta para capturas]     (Playwright; servidor local, datos inventados)"""
import pathlib, re, sys, time
MODO = sys.argv[1] if len(sys.argv) > 1 else 'wifi'; FOTOS = pathlib.Path(sys.argv[2]) if len(sys.argv) > 2 else None
sys.argv = sys.argv[:1]
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from datos_extremos import LARGO, PEGADO, U, c, clave, ids, sync_playwright
DATOS = re.compile(r'/api/|\.json(\?|$)|\.geojson')
# página, nombre, lo que dice cuando falla y lo que enseña al volver
PAG = (('/inicio', 'portada', 'No se han podido cargar', LARGO), ('/', 'directo', 'No llegan datos', LARGO), ('/rutas', 'rutas', 'No se han podido cargar', LARGO),
       (f'/r/{ids[1]}', 'ruta', 'No se ha podido cargar', PEGADO), (f"/d/{c['id']}", 'varios', 'Sin cobertura', 'Corredor 9'),
       ('/mis-rutas.html', 'mis-carreras', 'No se han podido cargar tus carreras', 'Tus directos'), ('/hoy.html', 'panel', 'Sin conexión', LARGO))
ROTO = re.compile(r'undefined|Cannot read|JSON|Unexpected|NaN|boom|\bnull\b'); malos = 0
def ok(x, que, mas=''):
    global malos
    malos += not x; print('OK ' if x else 'MAL', f'[{MODO}]', que, '' if x else mas, flush=True)
def averia(r):
    if MODO == 'error': r.fulfill(status=500, content_type='text/plain', body='boom')
    elif MODO == 'wifi': r.fulfill(status=200, content_type='text/html', body='<html><body>Acepta las condiciones de la wifi</body></html>')
def espera(g, texto, s, sin=None):      # «sin»: y que ya no lo diga (el panel enseña lo guardado mientras falla)
    fin = time.time() + s
    def esta(): t = g.inner_text('body').lower(); return texto.lower() in t and not (sin and sin.lower() in t)
    while time.time() < fin and not esta(): g.wait_for_timeout(300)
    return esta()
with sync_playwright() as p:
    b = p.chromium.launch(); ctx = []
    for us, co in (('maximilianohermenegi', clave), ('prueba', 'clave')):
        x = b.new_context(viewport={'width': 390, 'height': 780}, locale='es-ES', is_mobile=True, has_touch=True, reduced_motion='reduce', service_workers='block'); ctx.append(x)
        g = x.new_page(); g.goto(U + '/mis-rutas.html'); g.fill('#usuario', us); g.fill('#codigo', co); g.press('#codigo', 'Enter'); g.wait_for_timeout(1500); g.close()
    inv, adm = ctx
    # el panel, abierto y con algo escrito cuando se estropea: guardar no puede decir que ha guardado
    h = adm.new_page(); h.goto(U + '/hoy.html#cuenta'); h.wait_for_selector('#sec-cuenta', state='visible'); h.wait_for_timeout(800)
    for x in ctx: x.route(DATOS, averia)
    if MODO != 'mudo':
        r = h.evaluate("api({ action: 'config' }).then(() => 'bien', e => e.message)"); ok(r != 'bien' and not ROTO.search(r), 'el panel no da por buena una respuesta que no es nuestra', r)
    h.close(); hojas = []
    for u, n, mal, bien in PAG:
        g = (adm if n == 'panel' else inv).new_page(); f = []; g.on('pageerror', lambda e, f=f: f.append(str(e)[:140])); g.goto(U + u, wait_until='domcontentloaded'); hojas.append((n, g, f, mal, bien))
    for n, g, f, mal, bien in hojas:
        g.bring_to_front(); d = espera(g, mal, 22 if MODO == 'mudo' else 6); t = g.inner_text('body')
        ok(d and not ROTO.search(t) and not f, f'{n}: lo dice claro', (f, t[:400]))
        if n == 'mis-carreras': ok(not g.is_visible('#vista-login'), 'con la sesión abierta no pide entrar otra vez')
        if FOTOS: g.screenshot(path=str(FOTOS / f'f-{MODO}-{n}.png'))
    for x in ctx: x.unroute_all(behavior='ignoreErrors')
    for n, g, f, mal, bien in hojas:
        g.bring_to_front(); ok(espera(g, bien, 34, mal), f'{n}: se arregla sola', g.inner_text('body')[:300])
    # solo fallan los avituallamientos: el mapa no los espera, y al volver salen (se daban por «no hay» toda la carrera)
    g = inv.new_page(); corta = lambda r: r.abort(); g.route('**/aid_stations.json*', corta); g.goto(U + '/', wait_until='domcontentloaded')
    def listo(x, s):
        fin = time.time() + s
        while time.time() < fin and not g.evaluate(x): g.wait_for_timeout(300)
        return g.evaluate(x)
    ok(listo('chinchetasPuestas', 20) and not g.evaluate('aidStations.length'), 'directo sin avituallamientos: el mapa sale igual')
    g.unroute('**/aid_stations.json*', corta)
    ok(listo("aidStations.length > 0 && document.querySelectorAll('.aid-pin').length > aidStations.length", 40), 'y al volver, salen con sus chinchetas', g.evaluate("[aidStations.length, document.querySelectorAll('.aid-pin').length]"))
    n = g.evaluate('[notaLlegada(10, 20, 360, false), notaLlegada(30, 100, 200, true), notaLlegada(90, 100, 200, true)]')
    ok('±12 min' in n[0] and '±' not in n[1] and 'más tarde' in n[1] and '±7 min' in n[2], 'la llegada prevista dice lo que se puede fiar uno', n); g.close()
    if MODO == 'mudo':
        g = inv.new_page(); g.route(DATOS, averia); g.goto(U + '/', wait_until='domcontentloaded')
        ok(espera(g, 'No llegan datos', 15), 'directo mudo desde el principio: a los 12 s lo dice', g.inner_text('body')[:200]); g.unroute_all(behavior='ignoreErrors')
    b.close()
print('\n' + ('TODO BIEN' if not malos else f'FALLOS: {malos}')); sys.exit(1 if malos else 0)
