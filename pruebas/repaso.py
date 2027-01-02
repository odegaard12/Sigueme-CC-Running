"""Repaso general (v2.4.13): acceso en dos pasos, sesiones, y los fallos de las carreras en directo encontrados al revisar."""
import atexit, base64, hashlib, hmac, http.client, json, os, pathlib, subprocess, sys, tempfile, time, urllib.request
from datetime import datetime, timedelta, timezone

AQUI = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI))
from comun import carpeta, puerto_libre
W = carpeta('repaso')
sys.path[:0] = [str(W), str(W / 'herramientas')]
import directos as dm, server

malos = []
def ok(c, t):
    print('OK ' if c else 'MAL', t)
    if not c: malos.append(t)

# ---------- el servidor de verdad: entrar, dos pasos y cerrar sesiones ----------
sal = os.urandom(16)
env = dict(os.environ, ADMIN_USER='prueba', BIND_HOST='127.0.0.1', PYTHONIOENCODING='utf-8',
           ADMIN_HASH='scrypt:' + sal.hex() + ':' + hashlib.scrypt(b'clave', salt=sal, n=2**14, r=8, p=1, dklen=32).hex())
PORT = puerto_libre()
srv = subprocess.Popen([sys.executable, 'server.py', str(PORT)], cwd=W, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
atexit.register(srv.terminate)
for _ in range(60):
    try: urllib.request.urlopen(f'http://127.0.0.1:{PORT}/robots.txt', timeout=1); break
    except Exception: time.sleep(0.3)

class Navegador:
    def __init__(self): self.g = {}
    def pide(self, ruta, cuerpo=None, origen=None):
        con = http.client.HTTPConnection('127.0.0.1', PORT, timeout=20)
        h = {'Origin': origen or f'http://127.0.0.1:{PORT}', 'Content-Type': 'application/json', 'Cookie': '; '.join(f'{k}={v}' for k, v in self.g.items())}
        con.request('GET' if cuerpo is None else 'POST', ruta, None if cuerpo is None else json.dumps(cuerpo), h)
        r = con.getresponse(); self.cab = r.headers
        for c in r.headers.get_all('Set-Cookie') or []:
            k, v = c.split(';')[0].split('=', 1); self.g[k] = v
        d = r.read(); con.close()
        try: return r.status, json.loads(d)
        except ValueError: return r.status, {}
    def entra(self, **mas): return self.pide('/api/invitado/login', dict({'usuario': 'prueba', 'codigo': 'clave'}, **mas))
    def panel(self): return self.pide('/api/live', {'action': 'seguridad'})[0]

def totp(secreto, salto=0):
    h = hmac.new(base64.b32decode(secreto), (int(time.time()) // 30 + salto).to_bytes(8, 'big'), hashlib.sha1).digest()
    i = h[-1] & 15
    return f"{(int.from_bytes(h[i:i + 4], 'big') & 0x7FFFFFFF) % 10**6:06d}"

casa = Navegador()
ok(casa.entra()[0] == 200 and casa.panel() == 200, 'sin dos pasos: usuario y clave bastan')
ok(casa.pide('/api/live', {'action': 'dos_pasos_preparar', 'clave': 'mala'})[0] == 400, 'para activarla hay que repetir la clave')
st, d = casa.pide('/api/live', {'action': 'dos_pasos_preparar', 'clave': 'clave'})
secreto = d.get('secreto', '')
ok(st == 200 and secreto and d['url'].startswith('otpauth://totp/'), 'da el secreto y la dirección del código QR')
ok(Navegador().entra()[0] == 200, 'hasta confirmarla no se pide nada (no deja fuera a nadie a medias)')
st, d = casa.pide('/api/live', {'action': 'dos_pasos_activar', 'codigo': totp(secreto)})
reserva = d.get('reserva') or []
ok(st == 200 and d['dos_pasos'] and len(reserva) == 8, 'confirmada con el código: activa y con 8 códigos de reserva')
otro = Navegador()
st, d = otro.entra()
ok(st == 401 and d.get('dos_pasos') and 'adm' not in otro.g, 'con la clave sola ya no se entra: pide el código')
ok(otro.entra(codigo2=totp(secreto))[0] == 401, 'un código ya usado no vale otra vez')
ok(otro.entra(codigo2=totp(secreto, 1), recordar=True)[0] == 200 and otro.panel() == 200, 'con el código siguiente, dentro')
otro.g.pop('adm'); otro.g.pop('inv')
ok(otro.entra()[0] == 200, 'equipo recordado: la próxima vez no lo pide')
r = Navegador()
ok(r.entra(codigo2=reserva[0])[0] == 200 and Navegador().entra(codigo2=reserva[0])[0] == 401, 'un código de reserva vale una sola vez')
st, d = casa.pide('/api/live', {'action': 'seguridad'})
ok(d['quedan_reserva'] == 7 and any(not a['ok'] for a in d['accesos']) and any(a['ok'] for a in d['accesos']), 'el panel enseña los accesos buenos y los fallidos')
ok(casa.pide('/api/live', {'action': 'cerrar_sesiones'})[0] == 200 and casa.panel() == 200, 'cerrar sesiones: este equipo sigue dentro')
ok(otro.panel() == 403 and otro.pide('/api/invitado/rutas')[0] == 403, 'y los demás, fuera (panel y rutas)')
ok(casa.pide('/api/live', {'action': 'dos_pasos_quitar', 'codigo': reserva[1]})[0] == 200 and Navegador().entra()[0] == 200, 'se quita con un código')
# v2.38.0: la puerta
web = 'https://otra.example'
ok(Navegador().pide('/api/invitado/login', {'usuario': 'prueba', 'codigo': 'clave'}, web)[0] == 403
   and Navegador().pide('/api/login', {'usuario': 'prueba', 'password': 'clave'}, web)[0] == 403, 'desde otra web no se entra, ni con la clave buena')
m1, m2 = (Navegador().entra(usuario=u, codigo='mala')[1].get('error') for u in ('prueba', 'nadie'))
ok(m1 and m1 == m2, 'el mismo mensaje con el usuario del dueño y con uno que no existe')
ok(otro.entra()[0] == 200 and otro.panel() == 200, 'sin dos pasos, otro equipo entra')
secreto = casa.pide('/api/live', {'action': 'dos_pasos_preparar', 'clave': 'clave'})[1]['secreto']
ok(casa.pide('/api/live', {'action': 'dos_pasos_activar', 'codigo': totp(secreto)})[0] == 200 and casa.panel() == 200, 'activada otra vez: este equipo sigue dentro')
ok(otro.panel() == 403, 'y los que ya estaban dentro, fuera')
ok(otro.entra()[0] == 401, 'el equipo que se recordó con la clave de dos pasos anterior vuelve a pedir el código')
ok(casa.pide('/api/live', {'action': 'dos_pasos_quitar', 'codigo': totp(secreto, 1)})[0] == 200, 'y se quita')

vieja = dict(casa.g)
casa.pide('/api/invitado/logout', {})
casa.g = vieja
ok(casa.pide('/api/invitado/rutas')[0] == 403 and casa.panel() == 403, 'al salir, una copia de la cookie deja de valer')
for ruta in ('/', '/api/carreras', '/live.json', '/mis-rutas.html', '/no-existe'):
    casa.pide(ruta)
    ok(len(casa.cab.get_all('Cache-Control') or []) == 1, f'una sola Cache-Control en {ruta}')
ok(casa.pide('/api/invitado/situacion', {'ident': 'dir-inventado'})[0] == 403, 'la situación de un corredor pide su identificador')

# ---------- carreras en directo ----------
G = 1 / 111.195
ruta = {'nombre': 'Recta', 'coords': [[-8.0, 42.0 + k * 0.5 * G] for k in range(21)], 'perfil': [], 'distancia_km': 10.0,
        'avituallamientos': [{'name': 'Fuente', 'km': 5}]}
t = tempfile.mkdtemp()
hoy = datetime.now().strftime('%Y-%m-%d')
for mala in ('9999-12-31', '2020-01-01', 'mañana', None):
    try: dm.fecha_creible(mala); ok(False, f'fecha {mala} tendría que rechazarse')
    except ValueError: ok(True, f'fecha {mala}: rechazada')
ok(dm.fecha_creible(hoy) == hoy, 'la de hoy vale')

def nueva(**k):
    c, yo = dm.crear(t, k.get('usuario'), 'Ana', ruta, '2026-11-28', '10:00', lambda *a: {}, limite_h=3)
    return c, yo, dm.salida(c).timestamp()
def corre(yo, s, desde_s, desde_km, hasta_km, kmh, paso=10):
    r, k = desde_s, desde_km
    while k <= hasta_km + 1e-9:
        dm.recibir(t, yo['ident'], [{'t': s + r, 'lat': 42.0 + k * G, 'lon': -8.0}], ahora=s + r + 1)
        r += paso; k += kmh * paso / 3600
    return r

c, yo, s = nueva()
ok(len(c['coords']) > 150 and c['avituallamientos'], 'un GPX con puntos cada 500 m se rellena, y los avituallamientos se guardan')
p = dm.publico(t, c['id'], ahora=s)
ok(abs(p['ruta'][-1][1] - ruta['coords'][-1][1]) < 1e-4, 'la línea pública llega hasta la meta')
dm.retirar(t, yo['ident'])
ok(dm.publico(t, c['id'], ahora=s - 86400)['estado'] != 'terminada', 'el único corredor se retira antes del día: la carrera no sale «Terminada»')

c, yo, s = nueva()
corre(yo, s, 0, 0, 1.0, 5)                      # andando a 5 km/h
g = dm.publico(t, c['id'], ahora=s + 730)['corredores'][0]
ok(g['situacion'] == 'corriendo' and g['km'] > 0.7, f"quien va andando también sale ({g['situacion']}, km {g['km']})")

c, yo, s = nueva()
r = corre(yo, s, 0, 0, 1.5, 12)
corre(yo, s, r + 900, 4.5, 4.6, 12)             # 3 km de golpe tras un hueco sin señal
x = dm.parciales(t, c['id'], yo['cid'])
ok(len(x) == 4 and min(x) > 60, f'tras un hueco, el tiempo se reparte entre los km cruzados ({x})')

c, yo, s = nueva()
r = corre(yo, s, 0, 0, 9.96, 20)                # llega a 40 m de la meta y apaga el móvil
dm.cerrar_llegadas(t, ahora=s + r + 600)
ok(bool(dm.estado(t, c['id'], yo['cid']).get('llegada')), 'móvil apagado en meta: la llegada queda guardada')
try: dm.retirar(t, yo['ident']); ok(False, 'retirarse tras llegar tendría que negarse')
except ValueError: ok(True, 'y ya no se pierde al pulsar «Retirarme»')

# ---------- la carrera principal ----------
server.punto_de_meta = lambda: (42.0, -8.0)
f = lambda q: datetime.fromtimestamp(q, timezone.utc).isoformat()
t0 = 1_800_000_000
q = [{'t': t0 + i * 10.0, 'lat': 42.0 + abs(0.19 - i * 0.03) * G, 'lon': -8.0} for i in range(12)]
L = {'finished_at': f(q[0]['t'])}
for x in q: L.update(server.afinar_llegada(L, [x]))
ok(L['finished_at'] == f(q[6]['t']), 'la llegada es la del punto más cercano a la meta, no la de entrar a 200 m')
ok(server.afinar_llegada({'finished_at': f(t0 - 500)}, q) == {}, 'la hora escrita a mano no se toca')
ahora = datetime.now(timezone.utc)
ok(not server.corriendo_ahora({'started_at': (ahora + timedelta(minutes=30)).isoformat()}), 'en marcha antes de la hora: aún no está «en directo»')
ok(server.corriendo_ahora({'started_at': (ahora - timedelta(hours=1)).isoformat()}), 'una hora después, sí')
ok(not server.corriendo_ahora({'started_at': (ahora - timedelta(days=9)).isoformat()}), 'una que se quedó sin cerrar no se anuncia para siempre')

print('\nTODO BIEN' if not malos else f'\nFALLOS: {len(malos)}')
sys.exit(0 if not malos else 1)
