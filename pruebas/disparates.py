"""Datos absurdos a cada entrada del servidor: ha de contestar claro (nunca un 500 ni cortar) y, después, la web sigue entera.
python pruebas/disparates.py     (servidor local, datos inventados; sin navegador)"""
import collections, json, pathlib, sys, threading, time, urllib.error, urllib.request
from datetime import timedelta
OPC = sys.argv[1:]; sys.argv = sys.argv[:1]
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from datos_extremos import U, ahora, c, clave, gal, ids, pide, todos
candado = threading.Lock(); malos = []; n = 0; tiempos = {}; dice = collections.defaultdict(collections.Counter)
def manda(ruta, cuerpo, galleta='', tipo='application/json', metodo='POST'):
    global n
    with candado: n += 1; yo = n
    b = cuerpo if isinstance(cuerpo, bytes) else json.dumps(cuerpo).encode(); t = time.time()
    q = urllib.request.Request(U + ruta, None if metodo == 'GET' else b, {'Content-Type': tipo, 'Origin': U, 'Cookie': galleta, 'CF-Connecting-IP': f'2001:db8:{yo:x}::1'}, method=metodo)      # cada una desde otra IP: el freno por intentos las paraba todas en la puerta
    try:
        with urllib.request.urlopen(q, timeout=20) as r: st, d = r.status, r.read()
    except urllib.error.HTTPError as e: st, d = e.code, e.read()
    except Exception as e: st, d = 0, repr(e).encode()
    s = time.time() - t; txt = d.decode('utf-8', 'replace'); que = ruta.split('?')[0] + (' ' + str(cuerpo.get('action'))[:20] if isinstance(cuerpo, dict) and 'action' in cuerpo else '')
    dice[que[:46]][st] += 1
    raro = st in (0, 500) or s > 8 or (st >= 400 and any(x in txt for x in ('Traceback', "object has no", 'NoneType', 'not supported between', 'invalid literal', 'KeyError', 'unhashable', 'expected str')))
    if raro: malos.append(f'{metodo} {ruta} {b[:110]!r} -> {st} en {s:.1f} s: {txt[:140]}')
    if raro: print('MAL', malos[-1], flush=True)
    tiempos[ruta[:30]] = tiempos.get(ruta[:30], 0) + s
    return st, txt
pide('/api/live', {'action': 'reset'}, gal)      # con la carrera en marcha, el panel no deja cambiar casi nada
inv = pide('/api/invitado/login', {'usuario': 'maximilianohermenegi', 'codigo': clave})[1]
ANA = todos[1]['ident']
RAROS = [None, '', ' ', 0, -1, 1e308, True, [], {}, ['a'], {'a': 1}, 'x' * 5000, '\x00\ud83d'.encode('utf-16', 'surrogatepass').decode('utf-16', 'replace'), '../../server.py', '<script>', 'NaN', '٣', '2027-02-30', '25:61']
ENTERO = [b'', b'null', b'[]', b'3', b'"a"', b'{', b'\xff\xfe', b'{"a":NaN}', b'[' * 5000, b'{"id":1e999}']
MANANA = (ahora + timedelta(days=3)).strftime('%Y-%m-%d')
CAMPOS = {
 '/api/invitado/ruta': {'id': ids[0], 'nombre': 'Ruta', 'publica': True, 'ocultar_m': 0, 'autor': 'Ana', 'avituallamientos': [{'name': 'Agua', 'km': 3}]},
 '/api/invitado/directo': {'accion': 'mover', 'id': c['id'], 'fecha': MANANA, 'hora': '09:00', 'ruta': ids[0], 'nombre': 'Ana'},
 '/api/invitado/unirse': {'id': c['id'], 'token': c['invitacion'], 'nombre': 'Ana'}, '/api/invitado/apuntarme': {'id': c['id'], 'nombre': 'Ana'},
 '/api/invitado/situacion': {'ident': ANA}, '/api/invitado/volver': {'ident': ANA}, '/api/invitado/retirarme': {'ident': todos[5]['ident']},
 '/api/push/mio': {'ident': ANA, 'sub': {'endpoint': 'x', 'keys': {'p256dh': 'x', 'auth': 'x'}}}, '/api/push/directo': {'id': c['id'], 'sub': {'endpoint': 'x', 'keys': {}}},
 '/api/push/alta': {'endpoint': 'x', 'keys': {'p256dh': 'x', 'auth': 'x'}}, '/api/push/baja': {'endpoint': 'x'}, '/api/push/mio/baja': {'ident': ANA, 'endpoint': 'x'}, '/api/push/directo/baja': {'id': c['id'], 'endpoint': 'x'},
 '/api/gps': {'id': ANA, 'lat': 40.6, 'lon': -4.2, 'timestamp': 1, 'batt': 50, 'speed': 3}, '/api/plan': {'id': ANA, 't': 1, 'accion': 'empezar'}}
CARRERA = {'nombre': 'X', 'lugar': 'Y', 'fecha': '2027-03-01', 'hora_salida': '09:00', 'limite_h': 5, 'distancia_km': 10, 'desnivel_m': 100, 'corredor': {'nombre': 'Ana', 'dorsal': '1'}, 'zona_horaria': 'Europe/Madrid', 'ocultar_m': 0}
ADMIN = {'guardar_carrera': {'carrera': CARRERA}, 'guardar_avituallamientos': {'avituallamientos': [{'name': 'Agua', 'km': 3}]}, 'empezar': {'hora_salida': '09:00'}, 'stop': {'hora_llegada': '10:00'},
         'invitado_crear': {'usuario': 'luisito', 'nombre': 'Luis', 'dias': 3}, 'invitado_renovar': {'usuario': 'luisito', 'dias': 3}, 'invitado_codigo': {'usuario': 'nadie'}, 'ruta_moderar': {'usuario': 'luisito', 'id': 'x', 'publica': False},
         'simular': {'km': 3}, 'generar_avisos': {}, 'gps_info': {}, 'config': {}, 'directo_borrar': {'id': 'x'}, 'invitado_borrar': {'usuario': 'nadie'}, 'dos_pasos_activar': {'codigo': '1'}, 'dos_pasos_quitar': {'codigo': '1'}, 'archivar': {'slug': 'x'}}
def variantes(d):
    for k, v in d.items():
        for r in RAROS: yield {**d, k: r}
        yield {x: y for x, y in d.items() if x != k}
        if isinstance(v, dict):
            for x in variantes(v): yield {**d, k: x}
        if isinstance(v, list) and v and isinstance(v[0], dict):
            for x in variantes(v[0]): yield {**d, k: [x]}
P = b'<trkpt lat="%s" lon="%s"><ele>%s</ele></trkpt>'; G = lambda x: b'<?xml version="1.0"?><gpx xmlns="http://www.topografix.com/GPX/1/1"><trk><trkseg>' + x + b'</trkseg></trk></gpx>'
GPX = [b'', b'hola', b'<gpx/>', b'<?xml version="1.0"?>', G(b''), G(P % (b'40', b'-4', b'1')), G(P % (b'40', b'-4', b'1') * 500), G(P % (b'nan', b'inf', b'1') * 50), G(P % (b'999', b'-4', b'1') * 50), G(P % (b'a', b'b', b'c') * 50),
       G(b''.join(P % (b'%d' % (i % 80), b'%d' % (i % 170), b'1e300') for i in range(300))), G(b''.join(P % (b'40.%04d' % i, b'-4', b'nan') for i in range(300))), G(b''.join(P % (b'%.4f' % (89.9 + i / 1e4), b'179.9%d' % i, b'5') for i in range(9))),
       b'<!DOCTYPE a [<!ENTITY b "bbbb"><!ENTITY c "&b;&b;&b;">]><gpx><trk><name>&c;</name></trk></gpx>', bytes(range(256)) * 20, b'\x1f\x8b' + b'0' * 50, b'PK\x03\x04' + b'0' * 50]
for g in GPX:
    for ruta, k in (('/api/invitado/gpx?nombre=x', inv), ('/api/gpx', gal), ('/api/fit', gal)): manda(ruta, g, k, 'application/gpx+xml')
def panel():
    for e in ENTERO: manda('/api/live', e, gal)
    for a, d in ADMIN.items():
        for v in variantes(d): manda('/api/live', {'action': a, **v}, gal)
    for r in RAROS: manda('/api/live', {'action': r}, gal)
    if manda('/api/live', {'action': 'inventada'}, gal)[0] != 400: malos.append('una orden que no existe contesta «hecho»')
def campos(cuales):
    for ruta, d in cuales:
        for e in ENTERO: manda(ruta, e, inv)
        for v in variantes(d): manda(ruta, v, inv)
L = list(CAMPOS.items())
hilos = [threading.Thread(target=panel)] + [threading.Thread(target=campos, args=(x,)) for x in (L[:1], L[1:7], L[7:])]
for h in hilos: h.start()
for h in hilos: h.join()
for g in GPX[:2] + [b'\x89PNG\r\n\x1a\n' + b'0' * 99, bytes(5000)]: manda('/api/avatar', g, gal, 'image/png')
for r in ('/api/directo', '/api/directo/parciales', '/api/ruta-publica', '/api/ruta-publica/reloj.gpx', '/api/invitado/ruta', '/api/invitado/reloj.gpx', '/d/', '/r/'):
    for q in ('', '?id=', '?id=%00', '?id=..%2F..%2Fserver.py', '?id=' + 'a' * 5000, f"?id={c['id']}&cid=%ff", '?id=1&id=2', '%2e%2e/server.py'): manda(r + q, b'', inv, metodo='GET')
if '-v' in OPC:
    for k, v in dice.items(): print('  ', k, dict(v))
print(n, 'peticiones · lo más lento:', sorted(((round(v, 1), k) for k, v in tiempos.items()), reverse=True)[:5], flush=True)
# y después de todo eso, la web sigue entera y con datos que un navegador entiende
def finito(x): raise ValueError(x)
for ruta in ('/inicio', '/', '/carreras/', '/rutas', f"/d/{c['id']}", '/api/carreras', '/api/rutas-publicas', f"/api/directo?id={c['id']}", '/live.json', '/carrera.json', '/route.geojson', '/aid_stations.json', '/api/invitado/rutas', '/api/invitado/directos', '/api/invitado/yo'):
    st, t = manda(ruta, b'', inv, metodo='GET')
    if st != 200: malos.append(f'después: {ruta} -> {st}')
    elif t[:1] in '[{':
        try: json.loads(t, parse_constant=finito)
        except ValueError as e: malos.append(f'después: {ruta} no es JSON válido: {e}')
st, t = manda('/api/live', {'action': 'config'}, gal)
if st != 200: malos.append(f'después: el panel no abre -> {st} {t[:100]}')
print('\n'.join('MAL ' + m for m in malos if m.startswith('después'))); print('\n' + ('TODO BIEN' if not malos else f'FALLOS: {len(malos)}')); sys.exit(1 if malos else 0)
