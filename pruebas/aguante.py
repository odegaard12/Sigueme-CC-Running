"""Que nadie, ni con mala idea ni con mala cobertura, pueda parar la web o dejar a los demás sin enviar. Todo sobre un servidor de prueba
en esta misma máquina, con datos inventados. Los tiempos son de procesador (así no dependen de lo ocupado que esté el equipo)."""
import http.client, json, pathlib, socket, sys, tempfile, threading, time
from datetime import datetime, timedelta, timezone

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from comun import CLAVES_PUSH, carpeta, puerto_libre
W = carpeta('aguante')
sys.path[:0] = [str(W), str(W / 'herramientas')]
import avisos_web as av, directos as dm, invitados as inv, server

malos = []
def ok(c, t):
    print('OK ' if c else 'MAL', t, flush=True)
    if not c: malos.append(t)
def cpu(f):
    a = time.thread_time(); r = f(); return time.thread_time() - a, r
G = 1 / 111.195

# ---------- envíos enormes ----------
grande = json.dumps({'device_id': 'x', 'location': [{}] * 600_000}).encode()
s, (_, puntos) = cpu(lambda: server.puntos_traccar('', grande))
ok(s < 1.5 and len(puntos) <= 5000, f'2 MB de puntos vacíos se despachan en {s:.2f} s de procesador')

# ---------- fuera de una ruta larga ----------
t = tempfile.mkdtemp()
manana = datetime.now(dm.ZoneInfo(dm.ZONA)) + timedelta(days=1)
larga = {'nombre': 'Larga', 'coords': [[-8.0 + (k % 2) * 1e-5, 42.0 + k * 0.035 * G] for k in range(2870)], 'perfil': [], 'distancia_km': 100.0, 'avituallamientos': []}
def nueva(ruta=larga, usuario=None, dias=1, **k):
    d = datetime.now(dm.ZoneInfo(dm.ZONA)) + timedelta(days=dias)
    c, yo = dm.crear(t, usuario, 'Ana', ruta, d.strftime('%Y-%m-%d'), '10:00', lambda *a: {}, **k)
    return c, yo, dm.salida(c).timestamp()
c, yo, sal = nueva()
for lado, (la, lo) in {'al este': (0, 0.02), 'al norte': (110 * G, 0)}.items():
    lote = [{'t': sal + i * 5, 'lat': 42.2 + la, 'lon': -8.0 + lo} for i in range(300)]
    s, _ = cpu(lambda: dm.recibir(t, yo['ident'], lote, ahora=sal + 1600))
    ok(s < 0.6, f'300 puntos lejos de una ruta de 100 km, {lado}: {s:.2f} s')
cum = dm._cum_de(c)
ok(all(abs(dm._elegir_km(cum, c['coords'], 42.0 + k * G, -8.0 + 0.0012, k - 0.1, 30, False) - k) < 0.04 for k in (1, 33, 71.5)), 'a 100 m de la ruta sigue encajando en su km')

# ---------- muchas carreras guardadas ----------
for i in range(60):
    nueva(dias=-90 - i, usuario='ana%d' % i)
dm.lista(t)
s, vistas = cpu(lambda: dm.lista(t))
ok(s < 0.15 and len(vistas) == 1, f'la portada no recalcula las 60 carreras viejas ({s:.3f} s)')
_, dueno, _ = nueva(usuario='dueno', dias=2)
server.ROOT, raiz = t, server.ROOT
d2 = datetime.now(dm.ZoneInfo(dm.ZONA)) + timedelta(days=2)
real, server.carrera = server.carrera, lambda: {'fecha': d2.strftime('%Y-%m-%d'), 'hora_salida': '10:00'}
server.espejos_del_dueno()
s, esp = cpu(lambda: [server.espejos_del_dueno() for _ in range(20)][-1])
ok(esp == [dueno['ident']] and s < 0.6, f'saber si un móvil es el del dueño, 20 veces con 62 carreras: {s:.3f} s')
server.ROOT, server.carrera = raiz, real

# ---------- la zona oculta tampoco se deduce por el km ----------
recta = {'nombre': 'Recta', 'coords': [[-8.0, 42.0 + k * 0.05 * G] for k in range(201)], 'perfil': [], 'distancia_km': 10.0, 'avituallamientos': []}
c, yo, sal = nueva(recta, ocultar_m=500, usuario='pep')
def va(km, seg): dm.recibir(t, yo['ident'], [{'t': sal + seg, 'lat': 42.0 + km * G, 'lon': -8.0}], ahora=sal + seg + 1); return dm.publico(t, c['id'], ahora=sal + seg + 2)['corredores'][0]
for i in range(1, 11): g = va(i * 0.03, i * 9)
ok('lat' not in g and g['km'] == 0, 'saliendo de su casa, el km se queda en 0 hasta pasar la zona oculta')
for i in range(11, 40): g = va(i * 0.03, i * 9)
ok(g.get('lat') and g['km'] > 1, 'fuera de ella, su km de verdad')
co, cu = c['coords'], dm._cum_de(c)
ok(abs(dm.km_tapado(co, cu, 9.8, 500) - 9.5) < 0.06 and dm.km_tapado(co, cu, 5, 500) == 5, 'y llegando, se queda en el borde')

# ---------- parciales ----------
a = dm.parciales(t, c['id'], yo['cid']) or []
ok(len(a) == 1, 'los parciales salen igual')

# ---------- avisos con claves inventadas ----------
sub = lambda k: {'endpoint': 'https://fcm.googleapis.com/fcm/send/1', 'keys': k}
ok(av.valida(sub(CLAVES_PUSH)) and not any(av.valida(sub(k)) for k in ({'p256dh': 'x', 'auth': 'y'}, {'p256dh': CLAVES_PUSH['p256dh']}, {'p256dh': 5, 'auth': None}, dict(CLAVES_PUSH, auth='ñ' * 30))),
   'una suscripción con claves que no son de verdad no ocupa sitio en la lista')

# ---------- los frenos se olvidan ----------
for _ in range(12): server.fallo_de('prueba:1')
ok(server.segundos_de_castigo('prueba:1') > 800, '12 fallos seguidos: 15 min de espera')
server.intentos['prueba:1'] = (12, time.time() - 7 * 86400); server.fallo_de('prueba:1')
ok(server.segundos_de_castigo('prueba:1') == 0, 'un fallo una semana después no vuelve a bloquear')
server.intentos['prueba:2'] = (10, time.time() - 901); server.fallo_de('prueba:2')
ok(server.segundos_de_castigo('prueba:2') > 800, 'y quien insiste cada 15 min sigue frenado')

# ---------- últimos accesos ----------
server.ACCESOS = '.accesos-prueba.json'
server.apuntar_acceso(True, '1.2.3.4', 'Firefox')
for _ in range(40): server.apuntar_acceso(False, '9.9.9.9', 'curl')
acc = server.leer_json(server.ACCESOS)
ok(sum(x['ok'] for x in acc) == 1 and len(acc) == 16, '40 intentos malos no tapan el acceso bueno en «Últimos accesos»')

# ---------- el servidor, por la red ----------
PORT = puerto_libre()
httpd = server._Servidor(('127.0.0.1', PORT), server.Handler)
threading.Thread(target=httpd.serve_forever, daemon=True).start()
def http_(metodo, ruta, cuerpo=None, ip='1.2.3.4'):
    k = http.client.HTTPConnection('127.0.0.1', PORT, timeout=20)
    k.request(metodo, ruta, json.dumps(cuerpo) if cuerpo is not None else None, {'CF-Connecting-IP': ip}); r = k.getresponse(); d = r.read(); k.close()
    return r.status, json.loads(d or b'{}')
c, yo = dm.crear(str(W), None, 'Ana', recta, manana.strftime('%Y-%m-%d'), '10:00', lambda *a: {})
punto = lambda ident: {'device_id': ident, 'location': [{'timestamp': datetime.now(timezone.utc).isoformat(), 'coords': {'latitude': 42.0, 'longitude': -8.0}}]}
sts = [http_('POST', '/api/gps', punto('dir-no-existe'))[0] for _ in range(35)]
ok(sts[0] == 403 and sts[-1] == 429, 'un identificador malo, a los 30 intentos espera')
st, d = http_('POST', '/api/gps', punto(yo['ident']))
ok(st == 200 and d['puntos'] == 1 and 'estado' not in d, 'y el bueno de su misma red sigue entrando')
dm._escribir(dm._f(str(W), c['id'], yo['cid']), {'retirado': time.time()})
ok(http_('POST', '/api/gps', punto(yo['ident']))[1].get('estado') == 'retirado', 'a quien se retiró en la web se le dice a su app')

def lenta(ip):
    s = socket.create_connection(('127.0.0.1', PORT)); s.sendall(f'POST /api/gps HTTP/1.1\r\nHost: x\r\nCF-Connecting-IP: {ip}\r\nContent-Length: 2000000\r\n\r\n{{'.encode()); return s
abiertas = [lenta('5.5.5.5') for _ in range(server.MAX_POST_IP)]; time.sleep(1)
ok(http_('POST', '/api/gps', punto('dir-x'), ip='5.5.5.5')[0] == 503 and http_('POST', '/api/gps', punto('dir-x'), ip='6.6.6.6')[0] == 403, 'una dirección con muchos envíos a medias no pasa del tope, y las demás siguen')
time.sleep(0.5); ok(len(httpd._vivas) == server.MAX_POST_IP, 'están ocupando sitio')
server.MAX_SEGUNDOS = 1; hasta = time.time() + 25       # en Linux se cierran al momento; Windows no despierta la lectura hasta su propio plazo
while httpd._vivas and time.time() < hasta: time.sleep(0.3)
ok(not httpd._vivas and not server._posts, 'pasado el plazo se cierran y lo dejan libre')
server.MAX_SEGUNDOS = 300; [s.close() for s in abiertas]

# recién encendida y sin hora: que el móvil se guarde los puntos
server.hora_dudosa, antes = (lambda: True), server.hora_dudosa
futuro = punto('dir-x'); futuro['location'][0]['timestamp'] = (datetime.now(timezone.utc) + timedelta(minutes=40)).isoformat()
ok(http_('POST', '/api/gps', futuro, ip='7.7.7.7')[0] == 503, 'con el reloj de la Pi atrasado, el móvil no da por enviados sus puntos')
server.hora_dudosa = antes
ok(http_('POST', '/api/gps', futuro, ip='7.7.7.7')[0] == 403, 'con la hora buena, lo de siempre')

# claves: con el comprobador ocupado, «prueba luego» y no «clave incorrecta»
inv._scrypt_sem.acquire(); inv._scrypt_sem.acquire()
st, d = http_('POST', '/api/invitado/login', {'usuario': 'ana', 'codigo': 'AAAA-BBBB-CCCC'}, ip='8.8.4.4')
ok(st == 503 and 'minuto' in d.get('error', ''), 'con mucha gente entrando se pide esperar'); inv._scrypt_sem.release(); inv._scrypt_sem.release()
httpd.shutdown()
print('\n' + ('TODO BIEN' if not malos else f'FALLOS: {len(malos)}'))
sys.exit(1 if malos else 0)
