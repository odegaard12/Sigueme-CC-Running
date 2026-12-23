"""Datos personales y fiabilidad: qué se enseña, cuánto se guarda, cómo se borra y qué pasa si la tarjeta se llena.
Servidor local en una carpeta limpia, datos inventados."""
import atexit, hashlib, http.client, json, os, pathlib, subprocess, sys, tempfile, threading, time, urllib.parse, urllib.request
from datetime import datetime, timedelta, timezone

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from comun import carpeta, gpx_inventado, puerto_libre
W = carpeta('privacidad')
sys.path[:0] = [str(W), str(W / 'herramientas')]
import directos as dm, invitados as inv, plan_avisos as pa, preparar_ruta as pr, server

malos = []
def ok(c, t):
    print('OK ' if c else 'MAL', t)
    if not c: malos.append(t)

# ---------- módulo: una recta de 10 km ----------
G = 1 / 111.195
ruta = {'nombre': 'Recta', 'coords': [[-8.0, 42.0 + k * 0.5 * G] for k in range(21)], 'perfil': [], 'distancia_km': 10.0, 'avituallamientos': []}
t = tempfile.mkdtemp()
def nueva(**k):
    c, yo = dm.crear(t, k.pop('usuario', None), 'Ana', ruta, '2026-11-28', '10:00', lambda *a: {}, **k)
    return c, yo, dm.salida(c).timestamp()
def corre(yo, s, km, kmh=12):
    for i in range(int(km / kmh * 360) + 1):
        dm.recibir(t, yo['ident'], [{'t': s + i * 10, 'lat': 42.0 + i * kmh / 360 * G, 'lon': -8.0, 'bateria': 60}], ahora=s + i * 10 + 1)
    return s + i * 10
def pts(c, yo): return pathlib.Path(dm._f(t, c['id'], yo['cid'], 'pts'))

c, yo, s = nueva()
ok(dm.fin(c) - s == 6 * 3600, 'una de 10 km se cierra a las 6 h de la salida')
ok(dm._limite_de(100) == 25 and dm._limite_de(1000) == 72, 'una de 100 km tiene 25 h y ninguna pasa de 72')
ok(dm.fin(nueva(limite_h=3)[0]) - s == 3 * 3600, 'con límite propio, el suyo')

fin = corre(yo, s, 3)
g = dm.publico(t, c['id'], ahora=fin + 5)['corredores'][0]
ok(g['lat'] and 'lejos' not in g and g.get('bateria') is None, 'en carrera se ve su sitio, y no su batería')
n = pts(c, yo).read_text().count('\n')
dm.recibir(t, yo['ident'], [{'t': fin, 'lat': 42.0 + 3 * G, 'lon': -8.0}] * 5, ahora=fin + 6)
ok(pts(c, yo).read_text().count('\n') <= n + 1, 'un lote repetido no se apunta dos veces')
for i in range(1, 60):
    dm.recibir(t, yo['ident'], [{'t': fin + i * 30, 'lat': 42.0 + 3 * G, 'lon': -8.0 + i * 0.001, 'bateria': 9}], ahora=fin + i * 30)
g = dm.publico(t, c['id'], ahora=fin + 59 * 30 + 1)['corredores'][0]
ok(g.get('lat') is None and g.get('lon') is None and g.get('lejos'), 'a varios km del recorrido (se fue a casa sin retirarse) su sitio no se publica')
ok(g.get('bateria') == 9, 'la batería solo se enseña cuando se acaba')

antes = dm.parciales(t, c['id'], yo['cid'])
ok(dm.purgar_viejos(t, 90, ahora=dm.fin(c) + 89 * 86400) == 0 and pts(c, yo).exists(), 'a los 89 días siguen las posiciones')
suelto = pathlib.Path(dm._f(t, 'a' * 10, 'b' * 8, 'pts')); suelto.write_text('[1,2,3]\n')
dm.purgar_viejos(t, 90, ahora=dm.fin(c) + 91 * 86400)
ok(not pts(c, yo).exists() and dm.parciales(t, c['id'], yo['cid']) == antes and antes, 'a los 91 se borran, y sus tiempos por km se quedan')
ok('42.02' not in json.dumps(dm.estado(t, c['id'], yo['cid'])), 'tampoco queda la última posición en su ficha')
ok(not suelto.exists(), 'los ficheros de una carrera que ya no existe se borran')

c, yo, s = nueva(); corre(yo, s, 1)
tope, dm.MAX_PUNTOS = dm.MAX_PUNTOS, 40
corre(yo, s + 3600, 2)
ok(pts(c, yo).read_text().count('\n') <= max(40, 31), 'hay un tope de puntos por corredor')
dm.MAX_PUNTOS = tope
otro = dm.unirse(t, c['id'], c['invitacion'], 'Berto', ahora=s)
otro = otro[1] if isinstance(otro, tuple) else otro
ok(dm.borrar_corredor(t, yo['ident']) and not pts(c, yo).exists(), '«Borrar mis datos»: fuera sus puntos')
ok([x['nombre'] for x in dm.publico(t, c['id'])['corredores']] == ['Berto'], 'y su nombre, sin tocar a los demás')
ok(not dm.recibir(t, yo['ident'], [{'t': s, 'lat': 42.0, 'lon': -8.0}], ahora=s + 1) and not pts(c, yo).exists(), 'si su móvil sigue mandando, no vuelve a nacer')
ok(not dm.borrar_corredor(t, 'dir-inventado'), 'con un identificador inventado, nada')
if os.name == 'posix':
    dm.recibir(t, otro['ident'], [{'t': s + 60, 'lat': 42.0, 'lon': -8.0}], ahora=s + 61)
    ok(oct(pts(c, otro).stat().st_mode)[-3:] == '600', 'las posiciones solo las puede leer el usuario del servidor')

f = os.path.join(t, 'leido.dat'); dm._escribir(f, 1)
h = open(f); threading.Timer(0.06, h.close).start(); dm._escribir(f, 2)
ok(dm._leer(f) == 2, 'se guarda aunque alguien esté leyendo ese fichero (en Windows fallaba y el punto se perdía)')

# ---------- cuentas caducadas y casas ----------
sola, _, _ = nueva(usuario='xoel')
conotro, _, _ = nueva(usuario='xoel'); dm.unirse(t, conotro['id'], conotro['invitacion'], 'Berto', ahora=s)
dm.purgar_ausentes(t, {'dueno'})
ok(not dm.carrera(t, sola['id']), 'caduca su cuenta: la carrera en la que solo corría se borra entera (el recorrido puede salir de su casa)')
ok([x['nombre'] for x in dm.carrera(t, conotro['id'])['corredores']] == ['Berto'], 'si corre alguien más, se queda sin su nombre')
c, yo, s = nueva(ocultar_m=500); corre(yo, s, 0.3)
ok(dm.publico(t, c['id'], ahora=s + 95)['corredores'][0].get('lat') is None, 'si la salida es su casa, a menos de 500 m no se ve dónde está')
corre(yo, s, 2)
ok(dm.publico(t, c['id'], ahora=s + 605)['corredores'][0].get('lat'), 'y más allá, sí')

# ---------- la carrera principal: lo público ----------
ya = datetime.now(timezone.utc)
base = {'gps_t': time.time(), 'lat': 42.1, 'lon': -8.1, 'bateria_movil': 50}
def publico(**k):
    server.read_live = lambda: dict(base, **k)
    return server.live_publico()
f = lambda h: (ya - timedelta(hours=h)).isoformat()
ok(publico(started_at=f(1))['lat'] == 42.1, 'en marcha, se ve dónde va')
(W / 'route.geojson').write_text(json.dumps({'type': 'FeatureCollection', 'features': [{'type': 'Feature', 'properties': {}, 'geometry': {'type': 'LineString',
    'coordinates': [[-8.1, 42.05 + k * 0.001] for k in range(100)]}}]}), encoding='utf-8')
ok(publico(started_at=f(1))['lat'] == 42.1, 'en el recorrido, también')
p = publico(started_at=f(1), lon=-8.15)
ok(p['lat'] is None and p['lon'] is None and p['lejos'], 'a 4 km del recorrido (se fue sin cerrar la carrera), no')
(W / 'route.geojson').unlink()
p = publico(started_at=f(30))
ok(p['lat'] is None and not p['en_marcha'], 'de ayer y sin cerrar: ya no se ve dónde está')
ok('gps_id' not in json.dumps(p) and 'bateria_movil' not in p, 'ni identificador ni batería en lo público')

# ---------- el servidor de verdad ----------
sal = os.urandom(16)
env = dict(os.environ, ADMIN_USER='prueba', BIND_HOST='127.0.0.1', PYTHONIOENCODING='utf-8',
           ADMIN_HASH='scrypt:' + sal.hex() + ':' + hashlib.scrypt(b'clave', salt=sal, n=2**14, r=8, p=1, dklen=32).hex())
CLAVE = 'clave-del-gps-de-prueba-0123456789abcdef'
(W / 'gps.clave').write_text(CLAVE, encoding='utf-8')
(W / 'carrera.json').write_text(json.dumps({'nombre': 'De la semana que viene', 'fecha': (datetime.now() + timedelta(days=7)).strftime('%Y-%m-%d'),
                                            'hora_salida': '10:00', 'zona_horaria': 'Europe/Madrid', 'distancia_km': 10}), encoding='utf-8')
(W / 'privacidad.json').write_text(json.dumps({'responsable': 'Quien <b>prueba</b>', 'contacto': 'prueba@example.org'}), encoding='utf-8')
codigo = inv.crear(str(W), 'berto', 30)
codigo = codigo['codigo'] if isinstance(codigo, dict) else codigo[-1] if isinstance(codigo, tuple) else codigo
det = inv.crear_ruta(str(W), 'berto', 'Ruta', gpx_inventado(km=10), pr.preparar, pa.calcular)
r = inv._leer_ruta(str(W), 'berto', det['id'])
sale = datetime.now() - timedelta(minutes=20)
c1, b1 = dm.crear(str(W), 'berto', 'Berto', r, sale.strftime('%Y-%m-%d'), sale.strftime('%H:%M'), pa.calcular)      # suya y solo suya
c2, _ = dm.crear(str(W), None, 'Ana', r, sale.strftime('%Y-%m-%d'), sale.strftime('%H:%M'), pa.calcular)           # de otra persona
b2 = dm.unirse(str(W), c2['id'], c2['invitacion'], 'Berto', usuario='berto'); b2 = b2[1] if isinstance(b2, tuple) else b2
suelta = dm.unirse(str(W), c2['id'], c2['invitacion'], 'Carla'); suelta = suelta[1] if isinstance(suelta, tuple) else suelta
PORT = puerto_libre()
srv = subprocess.Popen([sys.executable, 'server.py', str(PORT)], cwd=W, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
atexit.register(srv.terminate)
for _ in range(60):
    try: urllib.request.urlopen(f'http://127.0.0.1:{PORT}/robots.txt', timeout=1); break
    except Exception: time.sleep(0.3)
galletas = {}
def pide(camino, cuerpo=None, crudo=None):
    con = http.client.HTTPConnection('127.0.0.1', PORT, timeout=20)
    h = {'Origin': f'http://127.0.0.1:{PORT}', 'Content-Type': 'application/json', 'Cookie': '; '.join(f'{k}={v}' for k, v in galletas.items())}
    datos = crudo if crudo is not None else None if cuerpo is None else json.dumps(cuerpo)
    con.request('GET' if datos is None else 'POST', camino, datos, h)
    x = con.getresponse(); d = x.read().decode('utf-8', 'replace')
    for g in x.headers.get_all('Set-Cookie') or []:
        k, v = g.split(';')[0].split('=', 1); galletas[k] = v
    con.close()
    return x.status, d, x.headers

st, d, cab = pide('/privacidad')
ok(st == 200 and 'prueba@example.org' in d and '&lt;b&gt;' in d and '{{' not in d and '90 días' in d, 'página de privacidad: quién responde, contacto y plazo, sin huecos')
ok(not cab.get_all('Set-Cookie'), 'a quien solo mira no se le pone ninguna cookie')
ok(pide('/privacidad.html')[0] == 301, 'la plantilla sin rellenar no se sirve: lleva a la página')
st, d, _ = pide('/.well-known/security.txt')
ok(st == 200 and 'Contact: https://' in d and 'Expires: ' in d, 'security.txt dice cómo avisar de un fallo')
for pagina in ('/inicio', '/carreras/', '/rutas', '/pulseras', '/index.html', '/mis-rutas.html', '/d/' + c2['id']):
    ok('marca-usuario.js' in pide(pagina)[1], f'{pagina}: carga el enlace a Privacidad del pie')

def movil(ident):
    q = urllib.parse.urlencode({'id': ident, 'lat': r['coords'][20][1], 'lon': r['coords'][20][0], 'timestamp': int(time.time()) - 2})
    return pide('/api/gps?' + q, crudo='')[0]
hist = W / 'historial.jsonl'
ok(movil(CLAVE) == 200 and (not hist.exists() or '"lat"' not in hist.read_text(encoding='utf-8')), 'una semana antes de la carrera no se apunta por dónde anda el dueño')
time.sleep(6)                                                                    # el servidor reindexa cada pocos segundos
ok(movil(suelta['ident']) == 200, 'el móvil de un corredor manda')
fp = pathlib.Path(dm._f(str(W), c2['id'], suelta['cid'], 'pts'))
ok(fp.exists(), 'y queda apuntado')
fp.unlink(); fp.mkdir()                                                          # como si no se pudiera escribir en la tarjeta
time.sleep(1.1)
ok(movil(suelta['ident']) == 503, 'si no se puede guardar contesta 503, para que el móvil no borre sus puntos')
fp.rmdir()
time.sleep(1.1)
ok(movil(suelta['ident']) == 200 and fp.is_file(), 'y al volver a poder, los acepta')
ok(pide('/api/invitado/borrarme', {'ident': 'dir-inventado'})[0] == 403, 'borrar con un identificador inventado: no')
ok(pide('/api/invitado/borrarme', {'ident': suelta['ident']})[0] == 200 and not fp.exists(), 'quien se apuntó sin cuenta puede borrar sus datos')
ok('Carla' not in pide('/api/directo?id=' + c2['id'] + '&_=1')[1], 'y ya no sale en la carrera')

ok(pide('/api/invitado/borrar_cuenta', {'usuario': 'berto'})[0] == 403, 'sin entrar no se borra ninguna cuenta')
st, d, _ = pide('/api/invitado/login', {'usuario': 'berto', 'codigo': codigo})
ok(st == 200, 'el invitado entra')
ok(pide('/api/invitado/borrar_cuenta', {'usuario': 'otro'})[0] == 400, 'la confirmación tiene que ser la suya')
ok(pide('/api/invitado/borrar_cuenta', {'usuario': 'berto'})[0] == 200, 'borra su cuenta')
ok(not (W / 'invitados' / 'berto').exists() and 'berto' not in inv._usuarios(str(W)), 'fuera su acceso y sus rutas')
quedan = {i: dm.carrera(str(W), i) for i in dm._ids(str(W))}
ok(c1['id'] not in quedan and [x['nombre'] for x in quedan[c2['id']]['corredores']] == ['Ana'], 'su carrera se va y en la de otra persona solo queda ella')
ok(pide('/api/invitado/rutas')[0] == 403, 'y su sesión ya no vale')
ok(pide('/api/invitado/login', crudo='{"usuario": "\\ud83d", "codigo": "x"}')[0] in (400, 401, 403), 'medio emoji suelto no rompe la conexión')

print('\nFALLOS:', malos if malos else 'ninguno')
sys.exit(1 if malos else 0)
