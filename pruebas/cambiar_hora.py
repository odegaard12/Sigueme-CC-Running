"""Cambiar el día o la hora de una carrera en directo: los enlaces y los apuntados siguen valiendo, y la del dueño y su compartida van
juntas. Con «pantalla» como argumento prueba además los botones (Playwright). Servidor local, datos inventados."""
import atexit, hashlib, json, os, pathlib, shutil, subprocess, sys, time, urllib.error, urllib.request
from datetime import datetime, timedelta

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from comun import RAIZ, carpeta, gpx_inventado, puerto_libre
W = carpeta('hora')
for f in [*RAIZ.glob('*.html'), *RAIZ.glob('*.js'), *RAIZ.glob('*.css'), *RAIZ.glob('*.png')]:
    if not (W / f.name).exists(): shutil.copy(f, W / f.name)
sys.path.insert(0, str(W / 'herramientas'))
import invitados as inv, directos as dm, plan_avisos as pa, preparar_ruta as pr
malos = []
def ok(c, t):
    print('OK ' if c else 'MAL', t, flush=True)
    if not c: malos.append(t)
R = str(W); Z = dm.ZoneInfo(dm.ZONA); ahora = datetime.now(Z).replace(second=0, microsecond=0)
def cuando(**k): x = ahora + timedelta(**k); return x.strftime('%Y-%m-%d'), x.strftime('%H:%M')
def falla(*a, **k):
    try: dm.mover(*a, **k); return ''
    except ValueError as e: return str(e)

codigo = inv.crear(R, 'ana', 30, 'Ana')
det = inv.crear_ruta(R, 'ana', 'Vuelta', gpx_inventado(km=10), pr.preparar, pa.calcular); ruta = inv._leer_ruta(R, 'ana', det['id'])
# ---- la herramienta
c, yo = dm.crear(R, 'ana', 'Ana', ruta, *cuando(minutes=10), pa.calcular); otro = dm.unirse(R, c['id'], c['invitacion'], 'Bea')
p0 = c['coords'][0]; t = time.time(); dm.recibir(R, yo['ident'], [{'t': t, 'lat': p0[1], 'lon': p0[0], 'bateria': 80}])
nueva = cuando(days=2)
ok(dm.mover(R, c['id'], *nueva, usuario='otra') is False, 'quien no la creó no puede cambiarla')
ok(dm.mover(R, c['id'], *nueva, usuario='ana'), 'quien la creó cambia el día')
d = dm.carrera(R, c['id'])
ok((d['fecha'], d['hora_salida']) == nueva and d['invitacion'] == c['invitacion'] and dm.buscar(R, otro['ident'])[0], 'la invitación y los apuntados siguen valiendo')
st = dm.estado(R, c['id'], yo['cid'])
ok('ult' not in st and st.get('movil_t') and not os.path.exists(dm._f(R, c['id'], yo['cid'], 'pts')), 'lo andado antes se borra y el móvil sigue conectado')
ok(dm.publico(R, c['id'])['estado'] == 'proxima' and dm.plan_app(d)['carrera']['fecha'] == nueva[0], 'sale como próxima y la app recibe la hora nueva')
ok(falla(R, c['id'], '2020-01-01', '10:00') and falla(R, c['id'], nueva[0], '25:00'), 'un día pasado o una hora imposible no valen')
c2, yo2 = dm.crear(R, 'ana', 'Ana', ruta, *cuando(minutes=-30), pa.calcular); s = dm.salida(c2).timestamp()
ok(dm.movible(R, c2), 'con la salida retrasada y nadie corriendo, aún se puede')
for i in range(60):
    q = c2['coords'][min(len(c2['coords']) - 1, i)]; dm.recibir(R, yo2['ident'], [{'t': s + i * 20, 'lat': q[1], 'lon': q[0]}])
ok('ha salido' in falla(R, c2['id'], *nueva), 'con alguien corriendo ya no')
dm.borrar(R, c2['id'])

# ---- la del dueño y su compartida, por la web
dia, hora = cuando(days=3)
(W / 'carrera.json').write_text(json.dumps({'nombre': 'Carrera del dueño', 'fecha': dia, 'hora_salida': hora, 'zona_horaria': 'Europe/Madrid', 'distancia_km': 10}), encoding='utf-8')
rd = inv.crear_ruta(R, inv.DUENO, 'Ruta', gpx_inventado(km=10), pr.preparar, pa.calcular)
cd, _ = dm.crear(R, inv.DUENO, 'Dueño', inv._leer_ruta(R, inv.DUENO, rd['id']), dia, hora, pa.calcular)
sal = os.urandom(16); PORT = puerto_libre(); U = f'http://127.0.0.1:{PORT}'
env = dict(os.environ, ADMIN_USER='prueba', BIND_HOST='127.0.0.1', PYTHONIOENCODING='utf-8',
           ADMIN_HASH='scrypt:' + sal.hex() + ':' + hashlib.scrypt(b'clave', salt=sal, n=2**14, r=8, p=1, dklen=32).hex())
srv = subprocess.Popen([sys.executable, 'server.py', str(PORT)], cwd=W, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL); atexit.register(srv.terminate)
for _ in range(60):
    try: urllib.request.urlopen(U + '/robots.txt', timeout=1); break
    except Exception: time.sleep(0.3)
def pide(ruta, cuerpo, gal=''):
    q = urllib.request.Request(U + ruta, json.dumps(cuerpo).encode(), {'Content-Type': 'application/json', 'Origin': U, 'Cookie': gal})
    try: r = urllib.request.urlopen(q, timeout=30)
    except urllib.error.HTTPError as e: r = e
    return r.status, json.loads(r.read() or b'{}'), '; '.join(x.split(';')[0] for x in r.headers.get_all('Set-Cookie') or [])
_, _, gal = pide('/api/login', {'usuario': 'prueba', 'password': 'clave'})
_, cfg, _ = pide('/api/live', {'action': 'config'}, gal)
otra = cuando(days=4, hours=1); s1, r1, _ = pide('/api/live', {'action': 'guardar_carrera', 'carrera': dict(cfg['carrera'], fecha=otra[0], hora_salida=otra[1])}, gal)
d = dm.carrera(R, cd['id']); ok(s1 == 200 and (d['fecha'], d['hora_salida']) == otra, f'cambiar la hora en el panel cambia también la compartida ({s1})')
tercera = cuando(days=5); s2, r2, _ = pide('/api/invitado/directo', {'accion': 'mover', 'id': cd['id'], 'fecha': tercera[0], 'hora': tercera[1]}, gal)
j = json.loads((W / 'carrera.json').read_text(encoding='utf-8')); ok(s2 == 200 and (j['fecha'], j['hora_salida']) == tercera and j['nombre'] == 'Carrera del dueño', f'y al revés ({s2} {r2})')
s3, _, _ = pide('/api/invitado/directo', {'accion': 'mover', 'id': c['id'], 'fecha': tercera[0], 'hora': '10:00'}, gal); ok(s3 == 404, 'nadie cambia la de otro')
s4, _, _ = pide('/api/invitado/directo', {'accion': 'mover', 'id': c['id'], 'fecha': tercera[0], 'hora': '10:00'}); ok(s4 == 403, 'ni sin sesión')

if 'pantalla' in sys.argv:
    from playwright.sync_api import sync_playwright
    fotos = pathlib.Path(sys.argv[2]) if len(sys.argv) > 2 else None
    with sync_playwright() as p:
        b = p.chromium.launch()
        def entrar(usuario, clave):
            g = b.new_context(viewport={'width': 390, 'height': 844}, locale='es-ES', is_mobile=True, has_touch=True, service_workers='block').new_page(); g.set_default_timeout(30000)
            g.goto(U + '/mis-rutas.html', wait_until='domcontentloaded'); g.fill('#usuario', usuario); g.fill('#codigo', clave); g.press('#codigo', 'Enter'); return g
        fin = cuando(days=6)[0]
        g = entrar('ana', codigo); g.wait_for_selector('.dir-mas summary'); g.click('.dir-mas summary'); g.fill('.dir-cuando input[type=date]', fin); g.fill('.dir-cuando input[type=time]', '09:15')
        if fotos: g.screenshot(path=str(fotos / 'hora-invitado.png'), full_page=True)
        g.click('.dir-cuando button'); g.wait_for_selector('#msg-directos.ok'); d = dm.carrera(R, c['id'])
        ok((d['fecha'], d['hora_salida']) == (fin, '09:15') and '09:15' in g.inner_text('.dir-item'), 'desde el móvil del invitado, con sus botones')
        g = entrar('prueba', 'clave'); g.wait_for_url('**/hoy.html*'); g.goto(U + '/hoy.html#carrera', wait_until='domcontentloaded'); g.click('[data-mover]'); g.fill('.cuando input[type=time]', '08:45')
        if fotos: g.screenshot(path=str(fotos / 'hora-panel.png'))
        g.click('.cuando button'); g.wait_for_selector('#toast:has-text("Cambiada")'); g.wait_for_selector('.cuando', state='detached')
        ok(dm.carrera(R, cd['id'])['hora_salida'] == '08:45' and json.loads((W / 'carrera.json').read_text(encoding='utf-8'))['hora_salida'] == '08:45', 'y desde el panel del dueño')
        ok(g.evaluate('document.documentElement.scrollWidth <= screen.width'), 'sin salirse de la pantalla')
        b.close()
print('\n' + ('TODO BIEN' if not malos else f'FALLOS: {len(malos)}'))
sys.exit(1 if malos else 0)
