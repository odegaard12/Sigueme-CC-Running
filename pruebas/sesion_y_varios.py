"""El panel cuando algo se corta (sin red, sesión caducada a medio escribir) y el directo con muchos corredores (Playwright; no corre en la
CI). Servidor local, datos inventados."""
import atexit, hashlib, io, os, pathlib, subprocess, sys, time, urllib.request, zlib, struct
from datetime import datetime, timedelta
from playwright.sync_api import sync_playwright

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from comun import RAIZ, carpeta, gpx_inventado, puerto_libre, terminar
import shutil
W = carpeta('sesion', ('carrera.json', 'route.geojson', 'aid_stations.json', 'elevation.json'))
for f in [*RAIZ.glob('*.html'), *RAIZ.glob('*.js'), *RAIZ.glob('*.css'), *RAIZ.glob('*.png')]:
    if not (W / f.name).exists(): shutil.copy(f, W / f.name)
sys.path.insert(0, str(W / 'herramientas'))
import directos as dm, invitados as inv, plan_avisos as pa, preparar_ruta as pr
malos = []
def ok(c, t):
    print('OK ' if c else 'MAL', t, flush=True)
    if not c: malos.append(t)

cod = inv.crear(str(W), 'ana', 30, 'Ana'); inv.crear(str(W), 'fija', 0, 'Fija')
det = inv.crear_ruta(str(W), 'ana', 'Ruta', gpx_inventado(km=12), pr.preparar, pa.calcular)
sal_ = datetime.now(dm.ZoneInfo(dm.ZONA)).replace(second=0, microsecond=0) - timedelta(minutes=20)
c, yo = dm.crear(str(W), 'ana', 'Ana', inv._leer_ruta(str(W), 'ana', det['id']), sal_.strftime('%Y-%m-%d'), sal_.strftime('%H:%M'), pa.calcular)
gente = [yo] + [dm.unirse(str(W), c['id'], c['invitacion'], n) for n in ('Bea', 'Carlos', 'Dora', 'Eloy', 'Fina', 'Gael')]
s = dm.salida(c).timestamp()
for j, g in enumerate(gente):
    for i in range(0, 40):
        q = c['coords'][min(len(c['coords']) - 1, i * (j + 2) // 4)]; dm.recibir(str(W), g['ident'], [{'t': s + i * 28, 'lat': q[1], 'lon': q[0]}], ahora=s + i * 28 + 1)

sal = os.urandom(16); PORT = puerto_libre(); U = f'http://127.0.0.1:{PORT}'
env = dict(os.environ, ADMIN_USER='prueba', BIND_HOST='127.0.0.1', PYTHONIOENCODING='utf-8',
           ADMIN_HASH='scrypt:' + sal.hex() + ':' + hashlib.scrypt(b'clave', salt=sal, n=2**14, r=8, p=1, dklen=32).hex())
srv = subprocess.Popen([sys.executable, 'server.py', str(PORT)], cwd=W, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
atexit.register(srv.terminate)
for _ in range(60):
    try: urllib.request.urlopen(U + '/robots.txt', timeout=1); break
    except Exception: time.sleep(0.3)

with sync_playwright() as p:
    b = p.chromium.launch(); err = []
    def movil():              # («Transition was aborted»: el navegador se salta su propia animación al encadenar dos páginas; no es un fallo)
        g = b.new_context(viewport={'width': 390, 'height': 844}, locale='es-ES', is_mobile=True, has_touch=True, service_workers='block').new_page()
        g.set_default_timeout(40000); g.on('pageerror', lambda e: err.append(str(e)[:200]) if 'Transition was' not in str(e) else None); g.on('dialog', lambda d: d.accept()); return g

    # ---- el directo con siete corredores
    g = movil(); g.goto(U + '/d/' + c['id'], wait_until='domcontentloaded'); g.wait_for_selector('#tira button'); g.wait_for_selector('.corredor-dir', state='attached')
    g.evaluate("document.querySelector('#tira').scrollLeft = 150"); antes = g.evaluate("document.querySelector('#tira').scrollLeft")
    g.evaluate('cargar()'); g.wait_for_timeout(1500)
    ok(antes > 50 and g.evaluate("document.querySelector('#tira').scrollLeft") == antes, 'al actualizarse, la tira de corredores se queda donde estaba')
    pide = []; g.on('request', lambda r: pide.append(r.url) if 'parciales' in r.url else None)
    g.locator('#tira button').nth(2).click(); g.wait_for_selector('#parciales:not([hidden])')
    ok(len(pide) == 1, f'al elegir a uno, su ritmo se pide una sola vez ({len(pide)})')
    # con foto y luego sin ella, y el que llega a meta: el mapa de quien ya miraba lo dice
    r = g.evaluate("""() => { const d = JSON.parse(JSON.stringify(datos)), x = d.corredores[0]; x.foto = 'abc'; pintar(d); const e = marcas[x.cid].getElement(), con = e.classList.contains('con-foto');
      const f = JSON.parse(JSON.stringify(d)); f.corredores[0].foto = null; f.corredores[0].situacion = 'en_meta'; pintar(f);
      return [con, e.classList.contains('con-foto'), e.style.backgroundImage, e.textContent, e.classList.contains('meta')]; }""")
    ok(r[0] and not r[1] and not r[2] and r[3], 'quien quita su foto deja de tenerla en el mapa de los que ya miraban')
    ok(r[4], 'y quien llega a meta cambia de color sin recargar')

    # ---- un móvil sin gráficos 3D: lo dice, y los datos siguen
    g = movil(); g.add_init_script("const o = HTMLCanvasElement.prototype.getContext; HTMLCanvasElement.prototype.getContext = function (t, ...a) { return /webgl/.test(t) ? null : o.call(this, t, ...a); }")
    g.goto(U + '/index.html', wait_until='domcontentloaded'); g.wait_for_selector('#cargando .btn-recargar')
    ok('No se pudo cargar el mapa' in g.inner_text('#cargando'), 'un móvil sin gráficos 3D: lo dice en vez de quedarse en «Cargando el mapa…»')

    # ---- el panel: sin red al abrir «Mis carreras», y la sesión que caduca a medio escribir
    def clave(g): g.wait_for_selector('#usuario', state='visible'); g.fill('#usuario', 'prueba'); g.fill('#codigo', 'clave'); g.press('#codigo', 'Enter'); g.wait_for_url('**/hoy.html*')
    g = movil(); g.goto(U + '/mis-rutas.html', wait_until='domcontentloaded'); clave(g); g.wait_for_selector('#sec-hoy h1')
    g.route('**/api/live', lambda r: r.abort()); g.evaluate("location.hash = 'carrera'"); g.wait_for_selector('#c-otra'); g.unroute('**/api/live')
    g.click('#c-otra'); g.wait_for_selector('[data-abrir]')
    ok(True, 'sin red al abrir «Mis carreras»: «Reintentar» la carga')
    g.click('[data-abrir]'); g.fill('#c-lugar', 'Escrito a medias'); g.click('#c-anadir'); g.fill('#n-nombre', 'Fuente'); g.fill('#n-km', '3'); g.click('#n-add')
    g.evaluate("document.querySelector('#c-mas').open = true"); g.click('#c-archivar'); g.wait_for_selector('#toast:has-text("Guardar")')
    ok(True, 'con cambios sin guardar no se archiva: lo dice')
    g.context.clear_cookies(); g.wait_for_url('**/mis-rutas.html*'); clave(g); g.wait_for_selector('#c-lugar')
    ok(g.input_value('#c-lugar') == 'Escrito a medias' and 'Fuente' in g.inner_text('#c-avit'), 'la sesión caduca a medio escribir: al volver a entrar, lo escrito sigue ahí')
    # ---- el panel en directo se repinta cada 8 s: el botón en el que se está no pierde el foco
    g.evaluate("location.hash = 'hoy'"); g.wait_for_selector('#sec-hoy button', state='visible')
    r = g.evaluate("""() => { const s = document.getElementById('sec-hoy'), b = s.querySelector('button'), t = b.textContent; b.focus(); const era = hoyPintado; ponerHoy(era + '<!-- -->');
      return [document.activeElement !== b, document.activeElement.textContent === t]; }""")
    ok(r == [True, True], f'al repintarse el panel, el foco sigue en su botón {r}')
    # el código de quien no caduca: el mensaje decía «vale hasta el 31/12/2099»
    g.evaluate("() => { navigator.clipboard.writeText = async t => { window.copiado = t; }; location.hash = 'cuenta'; }"); f = g.locator('#inv-lista .fila', has_text='fija'); f.get_by_role('button', name='Código nuevo').click()
    g.click('#inv-copiar'); r = g.evaluate('copiado'); ok('usuario fija' in r and '2099' not in r and 'vale hasta' not in r, 'el código de quien no caduca se copia sin fecha')
    # ---- un invitado: la sesión caduca justo al pulsar «Guardar» (se perdía lo escrito) y al pulsar otra cosa sin haber escrito nada
    def ana(g): g.fill('#usuario', 'ana'); g.fill('#codigo', cod); g.press('#codigo', 'Enter')
    g = movil(); g.goto(U + '/mis-rutas.html', wait_until='domcontentloaded'); g.wait_for_selector('#usuario', state='visible'); ana(g); g.wait_for_selector('#pest-panel', state='visible')
    g.click('#pest-panel [data-p=rutas]'); g.click('#lista .btn'); g.wait_for_selector('#r-nombre'); g.fill('#r-nombre', 'Escrito a medias')
    g.context.clear_cookies(); g.click('#guardar'); g.wait_for_selector('#usuario', state='visible'); ana(g); g.wait_for_selector('#msg-ruta:has-text("Sesión renovada")')
    ok(g.input_value('#r-nombre') == 'Escrito a medias' and 'Guardar' in g.inner_text('#msg-ruta'), 'la sesión caduca al guardar una ruta: al volver a entrar, lo escrito sigue ahí')
    g.click('#guardar'); g.wait_for_selector('#msg-ruta:has-text("Guardado")')
    ok(inv._leer_ruta(str(W), 'ana', det['id'])['nombre'] == 'Escrito a medias', 'y entonces se guarda')
    g.fill('#d-fecha', (datetime.now() + timedelta(days=9)).strftime('%Y-%m-%d')); g.fill('#d-hora', '10:00'); g.context.clear_cookies(); g.click('#d-crear'); g.wait_for_selector('#usuario', state='visible'); ana(g)
    g.wait_for_selector('#msg-ruta:has-text("Sigue donde estabas")')
    ok(g.input_value('#d-hora') == '10:00', 'y si caduca al crear la carrera, el día y la hora puestos también siguen')
    # ---- cerrar la sesión: el servidor deja de mandar a este móvil los avisos de sus carreras (los de quien se apuntó sin cuenta, no)
    g = movil(); g.goto(U + '/inicio', wait_until='domcontentloaded'); bajas = []
    g.route('**/api/push/mio/baja', lambda r: (bajas.append(r.request.post_data_json), r.fulfill(json={'ok': True})))
    r = g.evaluate("""async ([a, b]) => {
      Object.defineProperty(navigator, 'serviceWorker', { configurable: true, value: { getRegistration: async () => ({ pushManager: { getSubscription: async () => ({ endpoint: 'https://fcm.googleapis.com/x' }) } }) } });
      const s = localStorage; s.setItem('directo.0123456789', a); s.setItem('avisos_subidas.' + a, '1'); s.setItem('directo.abcdefabcd', b); s.setItem('directo.abcdefabcd.anonimo', '1'); s.setItem('avisos_subidas.' + b, '1');
      await window.cerrarSesion('/api/logout'); return [s.getItem('avisos_subidas.' + a), s.getItem('avisos_subidas.' + b)]; }""", ['dir-ana', 'dir-suelto'])
    ok([x['ident'] for x in bajas] == ['dir-ana'] and bajas[0]['endpoint'].startswith('https://') and r == [None, '1'], f'cerrar sesión quita sus avisos también en el servidor ({bajas}, {r})')
    ok(not err, f'sin errores en las páginas {err[:3]}')
    terminar(malos)
