"""Los botones que hacían otra cosa de la que decían: retirarse sin querer y volver, borrar mis datos y seguir en el mapa, guardar y
perder lo escrito, la hora de llegada, una carrera que nadie cerró… En un móvil de verdad (Playwright; no corre en la CI)."""
import atexit, hashlib, json, os, pathlib, shutil, subprocess, sys, time, urllib.request
from datetime import datetime, timedelta, timezone
from playwright.sync_api import sync_playwright

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from comun import RAIZ, carpeta, gpx_inventado, puerto_libre, terminar
W = carpeta('botones')
for f in [*RAIZ.glob('*.html'), *RAIZ.glob('*.js'), *RAIZ.glob('*.css'), *RAIZ.glob('*.png')]:
    shutil.copy(f, W / f.name)
sys.path.insert(0, str(W / 'herramientas'))
import directos as dm, invitados as inv, plan_avisos as pa, preparar_ruta as pr
malos = []
def ok(c, t):
    print('OK ' if c else 'MAL', t)
    if not c: malos.append(t)

codigo = inv.crear(str(W), 'ana', 30, 'Ana')
det = inv.crear_ruta(str(W), 'ana', 'Ruta', gpx_inventado(km=12), pr.preparar, pa.calcular)
R = inv._leer_ruta(str(W), 'ana', det['id'])
Z = dm.ZoneInfo(dm.ZONA)
def carrera(minutos, nombre, hasta=1500):
    sal = datetime.now(Z).replace(second=0, microsecond=0) - timedelta(minutes=minutos)
    c, yo = dm.crear(str(W), 'ana', 'Ana', dict(R, nombre=nombre), sal.strftime('%Y-%m-%d'), sal.strftime('%H:%M'), pa.calcular)
    s = dm.salida(c).timestamp()
    if hasta:
        cum = dm._cum_de(c); i = 0
        for t in range(0, hasta, 15):
            while i < len(cum) - 1 and cum[i] < 11 * t / 3600: i += 1
            p = c['coords'][i]; dm.recibir(str(W), yo['ident'], [{'t': s + t, 'lat': p[1], 'lon': p[0]}], ahora=s + t + 1)
    return c, yo
c1, yo1 = carrera(26, 'La que corre')
c2, yo2 = carrera(-30, 'La que va a salir', 0)
p0 = c2['coords'][0]; dm.recibir(str(W), yo2['ident'], [{'t': time.time(), 'lat': p0[1], 'lon': p0[0]}])

sal = os.urandom(16); PORT = puerto_libre(); U = f'http://127.0.0.1:{PORT}'
env = dict(os.environ, ADMIN_USER='prueba', BIND_HOST='127.0.0.1', PYTHONIOENCODING='utf-8',
           ADMIN_HASH='scrypt:' + sal.hex() + ':' + hashlib.scrypt(b'clave', salt=sal, n=2**14, r=8, p=1, dklen=32).hex())
srv = subprocess.Popen([sys.executable, 'server.py', str(PORT)], cwd=W, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
atexit.register(srv.terminate)
for _ in range(60):
    try: urllib.request.urlopen(U + '/robots.txt', timeout=1); break
    except Exception: time.sleep(0.3)

with sync_playwright() as p:
    b = p.chromium.launch()
    err = []
    # con el ordenador ocupado todo va más lento: se espera a que pase cada cosa, no unos segundos fijos
    def hasta(f, s=20):
        fin = time.time() + s
        while time.time() < fin:
            try:
                if f(): return True
            except Exception: pass
            g.wait_for_timeout(200)
        return False
    def movil():
        g = b.new_context(viewport={'width': 390, 'height': 844}, locale='es-ES').new_page(); g.set_default_timeout(30000)
        g.on('pageerror', lambda e: err.append(str(e)[:200])); g.on('dialog', lambda d: d.accept())
        return g
    def entrar(usuario, clave):
        g = movil(); g.goto(U + '/mis-rutas.html', wait_until='domcontentloaded'); g.fill('#usuario', usuario); g.fill('#codigo', clave); g.press('#codigo', 'Enter'); return g

    # ---- la portada, con alguien en la salida y aún sin salir
    dm.retirar(str(W), yo1['ident'])
    g = movil(); g.goto(U + '/inicio', wait_until='domcontentloaded'); g.wait_for_selector('#hero-boton:not([hidden])')
    ok('sale a las' in g.inner_text('#hero-accion-tit').lower() and 'a punto de salir' in g.inner_text('body').lower() and 'en directo ·' not in g.inner_text('body').lower(), 'media hora antes, con el móvil encendido en la salida, la portada no dice «Está corriendo ahora»')
    dm.volver(str(W), yo1['ident'])
    # el móvil la saca de segundo plano horas después: se vuelve a pedir
    vuelve = "() => { window.sello = 1; const n = Date.now; Date.now = () => n() + %d * 60000; document.dispatchEvent(new Event('visibilitychange')); }"
    g.evaluate(vuelve % 1); g.wait_for_timeout(700)
    ok(g.evaluate('window.sello') == 1, 'la portada no se recarga por volver a ella al minuto')
    with g.expect_navigation(timeout=15000): g.evaluate(vuelve % 60)
    ok(g.evaluate('window.sello') is None, 'pero sí al volver una hora después')

    # ---- con mala red, la lista pedida antes llega después: no puede tapar la nueva
    g = entrar('ana', codigo); g.wait_for_selector('.dir-item')
    r = g.evaluate("""async () => {
      const real = window.fetch, tarda = [600, 0]; let n = 0;
      window.fetch = async (u, o) => { if (!String(u).endsWith('/directos')) return real(u, o); const i = n++, j = await (await real(u, o)).json();      // el turno, al pedir: la segunda puede contestar antes
        if (i === 0) j.directos = []; await new Promise(ok => setTimeout(ok, tarda[i])); return new Response(JSON.stringify(j), { status: 200 }); };
      const vieja = cargarDirectos(); await cargarDirectos(); await vieja; window.fetch = real;
      return document.querySelectorAll('.dir-item').length; }""")
    ok(r > 0, f'una respuesta vieja que llega tarde no borra la lista nueva ({r} carreras)')

    # ---- retirarse sin querer siendo el único que corre
    mira = movil(); mira.goto(U + '/d/' + c1['id'], wait_until='domcontentloaded'); mira.wait_for_selector('.corredor-dir', timeout=20000)
    g = entrar('ana', codigo); g.wait_for_selector('.dir-item')
    fila = g.locator('.dir-item', has_text='La que corre')
    fila.locator('summary').click(); fila.locator('button:has-text("Retirarme")').click()
    volver = g.locator('.dir-item', has_text='La que corre').locator('button:has-text("Volver a la carrera")')
    volver.wait_for(timeout=8000)
    ok(volver.is_visible(), '«Mis carreras»: retirado el último que corría, «Volver a la carrera» sigue a la vista')
    g.goto(U + '/d/' + c1['id'], wait_until='domcontentloaded'); g.wait_for_selector('#retirarme:has-text("Volver a la carrera")', timeout=8000)
    ok(g.is_visible('#retirarme'), 'y en la página de la carrera también')
    g.click('#retirarme'); g.wait_for_selector('#retirarme:has-text("Retirarme de la carrera")')
    g.wait_for_selector('#movil:not([hidden])', state='attached')
    ok(dm.publico(str(W), c1['id'])['estado'] == 'en_directo' and g.inner_text('#estado').lower() == 'en directo', 'al volver, la carrera sigue en directo')
    # ---- borrar mis datos: fuera también del mapa de quien ya estaba mirando
    g.click('#borrarme'); g.wait_for_selector('#r-msg:has-text("se han borrado")')
    mira.evaluate('cargar()')
    ok(hasta(lambda: mira.locator('.corredor-dir').count() == 0), 'borrados sus datos, su marca desaparece del mapa de los demás')
    # ---- la carrera borrada: lo dice y no deja un directo muerto en pantalla
    dm.borrar(str(W), c1['id']); mira.evaluate('cargar()'); hasta(lambda: 'ya no existe' in mira.inner_text('body'))
    ok('ya no existe' in mira.inner_text('body') and not mira.is_visible('#estado') and not mira.is_visible('#compartir'), 'una carrera borrada no sigue poniendo «En directo»')

    # ---- los metros que se ocultan no vuelven solos a los de antes
    g.goto(U + '/mis-rutas.html', wait_until='domcontentloaded'); g.wait_for_selector('.dir-item'); g.click('#pest-panel [data-p=rutas]'); g.click('#lista .btn'); g.wait_for_selector('#pub-ocultar', state='attached')
    g.evaluate("document.querySelectorAll('details').forEach(d => d.open = true)")
    opciones = g.eval_on_selector_all('#pub-ocultar option', 'o => o.map(x => x.value)'); otra = opciones[-1]
    g.select_option('#pub-ocultar', otra); g.fill('#pub-autor', 'Firma'); g.click('#guardar'); hasta(lambda: 'Guardado' in g.inner_text('#msg-ruta')); ok('Guardado' in g.inner_text('#msg-ruta') and g.is_visible('#msg-ruta'), 'escribir y tocar «Guardar», abajo del todo: guarda (el menú no reaparece bajo el dedo y se come el toque)')
    ok(g.input_value('#pub-ocultar') == otra and g.input_value('#pub-autor') == 'Firma', '«Guardar» la ruta no cambia los metros que se van a ocultar al publicarla')
    # ---- «? Ayuda» con la ruta a medio editar: se iba a la lista y se llevaba lo escrito
    h = b.new_context(viewport={'width': 390, 'height': 844}, locale='es-ES', storage_state=g.context.storage_state()).new_page(); h.set_default_timeout(30000)
    h.goto(U + '/mis-rutas.html', wait_until='domcontentloaded'); h.wait_for_selector('#pest-panel'); h.click('#pest-panel [data-p=rutas]'); h.click('#lista .btn'); h.wait_for_selector('#r-nombre'); h.fill('#r-nombre', 'A medias')
    h.on('dialog', lambda d: d.dismiss()); h.evaluate("document.getElementById('btn-guia').click()"); h.wait_for_timeout(300)
    ok(h.is_visible('#r-nombre') and h.input_value('#r-nombre') == 'A medias' and h.is_hidden('#guia-tarjeta'), '«? Ayuda» no se lleva lo escrito sin guardar')
    # ---- carrera para cuando su acceso ya no vale
    g.fill('#d-fecha', (datetime.now() + timedelta(days=60)).strftime('%Y-%m-%d')); g.fill('#d-hora', '10:00'); g.click('#d-crear'); g.wait_for_selector('#msg-directo:has-text("acceso acaba")', timeout=6000)
    ok(True, 'una carrera para después de caducar su acceso: se avisa en vez de borrarla luego')

    # ---- el panel del dueño
    g = entrar('prueba', 'clave'); g.wait_for_url('**/hoy.html*')
    act = lambda d: g.evaluate("async d => { const r = await fetch('/api/live', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(d) }); return [r.status, await r.json()]; }", d)
    ok(200 == g.evaluate("async t => (await fetch('/api/gpx', { method: 'POST', headers: { 'Content-Type': 'application/gpx+xml' }, body: t })).status", gpx_inventado(km=10).decode()), 'el dueño sube su ruta')
    ini = datetime.now(Z) - timedelta(minutes=50)
    s, d = act({'action': 'config'}); cc = d['carrera']; cc['bici'] = {'modelo': '', 'piezas': {}}; cc.update(nombre='Carrera 10K', lugar='Sitio', fecha=ini.strftime('%Y-%m-%d'), hora_salida=ini.strftime('%H:%M'), limite_h=12); act({'action': 'guardar_carrera', 'carrera': cc})
    # avituallamiento escrito y sin pulsar «Añadir»
    g.goto(U + '/hoy.html#carrera', wait_until='domcontentloaded'); g.click('[data-abrir]'); g.click('#c-anadir'); g.fill('#n-nombre', 'Fuente'); g.fill('#n-km', '4'); g.click('#c-guardar')
    f = W / 'aid_stations.json'; hasta(lambda: len(json.load(open(f, encoding='utf-8'))) == 1)
    ok(f.exists() and len(json.load(open(f, encoding='utf-8'))) == 1, 'un avituallamiento escrito y sin «Añadir» también se guarda')
    act({'action': 'empezar', 'hora_salida': cc['hora_salida']}); gid = act({'action': 'gps_info'})[1]['gps_id']
    co = json.load(open(W / 'route.geojson'))['features'][0]['geometry']['coordinates']; n = len(co); t0 = ini.replace(second=0, microsecond=0).timestamp()
    pts = [(t0 + i / n * 10 / 12 * 3600, co[i]) for i in range(0, n // 2, max(1, n // 200))]
    loc = [{'timestamp': datetime.fromtimestamp(t, timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ'), 'coords': {'latitude': q[1], 'longitude': q[0], 'speed': 3, 'accuracy': 5}} for t, q in pts]
    rq = lambda l: urllib.request.urlopen(urllib.request.Request(U + '/api/gps', json.dumps({'device_id': gid, 'location': l}).encode(), {'Content-Type': 'application/json'})).read()
    rq(loc)
    # 25 min corridos y otros 25 sin señal: el panel y la página pública dicen la misma llegada
    g.goto(U + '/hoy.html#hoy', wait_until='domcontentloaded'); g.reload(); g.wait_for_selector('.cifras:has-text("Llegada prevista")')
    pan = g.locator('.cifras > div', has_text='Ritmo').locator('b').inner_text().split()[0]
    w = movil(); w.goto(U + '/index.html', wait_until='domcontentloaded'); w.wait_for_selector('#ritmo:not([hidden])', timeout=15000)
    pub = w.inner_text('#r-ritmo').split()[0]
    a, z = [int(x.split(':')[0]) * 60 + int(x.split(':')[1]) for x in (pan, pub)]
    ok(abs(a - z) <= 3 and 290 <= a <= 310, f'sin señal, el panel no empeora su ritmo solo: {pan} aquí y {pub} en la web')
    # nadie la cerró: al día siguiente
    vivo = json.load(open(W / 'live.json')); atras = 26 * 3600
    v2 = dict(vivo, started_at=(datetime.fromisoformat(vivo['started_at']) - timedelta(seconds=atras)).isoformat(), data_at=(datetime.fromisoformat(vivo['data_at']) - timedelta(seconds=atras)).isoformat(), gps_t=vivo['gps_t'] - atras)
    w.goto('about:blank'); json.dump(v2, open(W / 'live.json', 'w')); w.goto(U + '/index.html', wait_until='domcontentloaded'); hasta(lambda: 'Sin llegada registrada' in w.inner_text('body')); t = w.inner_text('body')
    ok('Sin llegada registrada' in t and 'estará ahora' not in t and 'Meta ~' not in t, 'la carrera de ayer que nadie cerró dice «Sin llegada registrada», sin crono ni previsiones')
    json.dump(vivo, open(W / 'live.json', 'w'))
    # se fue a casa en coche sin cerrar
    fin_t = pts[-1][0]; rq([{'timestamp': datetime.fromtimestamp(fin_t + 60 * i, timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ'), 'coords': {'latitude': co[n // 2][1] + 0.009 * i, 'longitude': co[n // 2][0], 'accuracy': 5}} for i in range(1, 20)])
    w.goto(U + '/index.html', wait_until='domcontentloaded'); hasta(lambda: w.inner_text('#m-dist').strip() not in ('', '—'))
    ok('En meta' not in w.inner_text('#estado-carrera') and json.loads(urllib.request.urlopen(U + '/live.json').read())['km_ruta'] < 5.5, 'quien abandona y vuelve en coche no sale «En meta»')
    # terminar, con la hora de verdad
    g.goto(U + '/hoy.html#carrera', wait_until='domcontentloaded'); g.click('[data-abrir]'); g.wait_for_selector('#c-nombre')
    g.evaluate("document.querySelectorAll('#sec-carrera details').forEach(d => d.open = true)")
    hora = (ini + timedelta(minutes=45)).strftime('%H:%M'); g.evaluate("h => { window.prompt = () => h; }", hora); g.click('#c-terminar'); hasta(lambda: json.load(open(W / 'live.json')).get('finished_at'))
    f = json.load(open(W / 'live.json')).get('finished_at')
    ok(f and datetime.fromisoformat(f).astimezone(Z).strftime('%H:%M') == hora, f'«Terminada» guarda la hora que se escribe ({hora})')
    # la siguiente carrera encima de una sin archivar: avisa del resultado que se queda fuera; si se acepta, el directo viejo se cierra
    dia = lambda: json.load(open(W / 'carrera.json', encoding='utf-8'))['fecha']; hoy_ = dia(); otro = (ini + timedelta(days=5)).strftime('%Y-%m-%d')
    json.dump({'salida': ini.isoformat(), 'tiempo_oficial_s': 2700}, open(W / 'resultado.json', 'w'))
    r = g.evaluate("""async () => {
      const real = window.api, tarda = [600, 0]; let n = 0, buena = CFG.carrera.nombre;
      window.api = async c => { if (c.action !== 'config') return real(c); const i = n++, d = await real(c);
        if (i === 0) d.carrera = { ...d.carrera, nombre: 'VIEJA' }; await new Promise(ok => setTimeout(ok, tarda[i])); return d; };
      const vieja = cargarCarrera(); await cargarCarrera(); await vieja; window.api = real;
      return [n, CFG.carrera.nombre === buena]; }""")
    ok(r[0] >= 2 and r[1], f'panel: una respuesta vieja que llega tarde no pisa la carrera recién guardada {r}')
    g.goto('about:blank'); g.goto(U + '/hoy.html#carrera', wait_until='domcontentloaded'); g.click('[data-abrir]'); g.wait_for_selector('#c-fecha')
    g.evaluate("window.dicho = []; window.confirm = t => { window.dicho.push(t); return false; }; 0"); g.fill('#c-fecha', otro); g.click('#c-guardar'); g.wait_for_timeout(1500)
    ok(dia() == hoy_ and 'sin archivar' in ' '.join(g.evaluate('window.dicho')), 'cambiar de carrera con un resultado sin archivar: pregunta antes')
    g.evaluate("window.confirm = () => true; 0"); g.click('#c-guardar'); hasta(lambda: dia() == otro and not json.load(open(W / 'live.json')).get('finished_at'))
    ok(dia() == otro and not json.load(open(W / 'live.json')).get('finished_at') and not (W / 'resultado.json').exists() and list(W.glob('.resultado-*.json')), 'al aceptar: directo a cero y el resultado viejo apartado, no borrado')
    ok(not err, 'sin errores de JavaScript ' + ' '.join(err))
    terminar(malos)
