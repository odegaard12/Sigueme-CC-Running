"""Avisos de subidas en el iPhone del corredor: solo a SU móvil, una vez cada uno, nunca los ya pasados, solo con posición
fresca y solo con la carrera en marcha. Sin enviar nada real (se captura lo que enviaría). Datos inventados."""
import atexit, json, pathlib, shutil, sys, tempfile, time

# todas las carpetas de esta prueba dentro de una sola, que se borra al acabar (llevan suscripciones de prueba)
tempfile.tempdir = tempfile.mkdtemp(prefix='avruta-')
atexit.register(shutil.rmtree, tempfile.tempdir, True)

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / 'herramientas'))
sys.path.append(str(pathlib.Path(__file__).resolve().parent))
import avisos_web as aw, avisos_ruta as ar
from comun import CLAVES_PUSH

malos = []
def ok(c, t):
    print('OK ' if c else 'MAL', t)
    if not c: malos.append(t)

raiz = tempfile.mkdtemp(prefix='avruta-')
enviados, abre = [], []
cad = []
aw.enviar = lambda subs, datos, ttl=3600: (cad.append(ttl), enviados.append((len(subs), datos['body'], datos['tag'])), abre.append(datos['url']), set())[3]
aw.clave_publica = lambda: 'clave-de-prueba'
# una ruta recta hacia el este de ~10 km (0,0001° de longitud ≈ 8,3 m a esta latitud)
LAT = 42.0
coords = [[-8.0 + i * 0.0001, LAT] for i in range(1200)]
m_por_grado = 111.195 * 0.743
avisos = [{'id': 1, 'km': 2.0, 'valido_hasta': 2.4, 'texto': 'SUBIDA 1', 'tipo': 'subida'},
          {'id': 2, 'km': 5.0, 'valido_hasta': 5.4, 'texto': 'CIMA', 'tipo': 'cima'},
          {'id': 3, 'km': 8.0, 'valido_hasta': 8.4, 'texto': 'ULTIMO KM', 'tipo': 'ultimo_km'}]
ruta = {'features': [{'geometry': {'coordinates': coords}}]}
plan = {'avisos': avisos}
SUB = {'endpoint': 'https://web.push.apple.com/abc', 'keys': CLAVES_PUSH}
CLAVE = 'clave-dueno-de-prueba-12345678'
T0 = 1_800_000_000.0

def en_km(km, t, salida=True):
    return {'started_at': 'hoy' if salida else None, 'gps_ult': [LAT, -8.0 + km / m_por_grado, t]}

ok(not ar.alta(raiz, aw, CLAVE, {'endpoint': 'https://evil.example/x', 'keys': CLAVES_PUSH}), 'una suscripción de un servicio que no es de avisos no se guarda')
ok(ar.alta(raiz, aw, CLAVE, SUB) and ar.alta(raiz, aw, CLAVE, SUB) and len(json.load(open(pathlib.Path(raiz) / '.push_corredor.json'))[CLAVE]) == 1, 'su móvil se apunta (dos veces no se duplica)')
ok(ar.revisar(raiz, aw, en_km(1.0, T0), plan, ruta, CLAVE, None, T0) == 0, 'km 1: aún no hay aviso')
ok(ar.revisar(raiz, aw, en_km(2.1, T0 + 600), plan, ruta, CLAVE, None, T0 + 600) == 1 and enviados[-1][1:] == ('SUBIDA 1', 'subida-1'), 'km 2,1: «SUBIDA 1» a su móvil')
ok(ar.revisar(raiz, aw, en_km(2.2, T0 + 660), plan, ruta, CLAVE, None, T0 + 660) == 0, 'km 2,2: no se repite')
ok(ar.revisar(raiz, aw, en_km(5.1, T0 + 1200), plan, ruta, CLAVE, None, T0 + 1200) == 1 and enviados[-1][1] == 'CIMA', 'km 5,1 (tras un tramo sin cobertura): solo «CIMA»')
n = len(enviados)
ok(ar.revisar(raiz, aw, en_km(9.0, T0 + 2000), plan, ruta, CLAVE, None, T0 + 2000) == 0 and len(enviados) == n, 'km 9: «ULTIMO KM» ya pasó (valía hasta el 8,4): no se manda tarde')
ok(ar.revisar(raiz, aw, en_km(8.1, T0 + 2100), plan, ruta, CLAVE, None, T0 + 2100) == 0, 'los avisos ya dados por pasados no vuelven si el GPS salta atrás')
# casos que no deben mandar nada
raiz2 = tempfile.mkdtemp(prefix='avruta2-'); ar.alta(raiz2, aw, CLAVE, SUB); n = len(enviados)
ok(ar.revisar(raiz2, aw, en_km(2.1, T0, salida=False), plan, ruta, CLAVE, None, T0) == 0, 'carrera sin empezar: nada')
ok(ar.revisar(raiz2, aw, en_km(2.1, T0 - 600), plan, ruta, CLAVE, None, T0) == 0, 'posición de hace 10 min: nada')
lejos = {'started_at': 'hoy', 'gps_ult': [LAT + 0.01, -8.0 + 2.1 / m_por_grado, T0]}
ok(ar.revisar(raiz2, aw, lejos, plan, ruta, CLAVE, None, T0) == 0, 'a más de 150 m de la ruta: nada (no sabe dónde va)')
ok(ar.revisar(raiz2, aw, en_km(2.1, T0), plan, ruta, 'otra-clave', None, T0) == 0 and len(enviados) == n, 'sin móvil apuntado para esa clave: nada')
ar.baja(raiz2, aw, CLAVE, SUB['endpoint'])
ok(ar.revisar(raiz2, aw, en_km(2.1, T0), plan, ruta, CLAVE, None, T0) == 0, 'tras darse de baja: nada')

# (km 1 a km 2,1 en 10 min: el servidor ya no admite saltos que no cuadran con el tiempo; v1.76.0)
# una carrera de varios corredores: cada uno el suyo
class Dm:
    def __init__(s): s.c = {'id': 'abcdef0123', 'plan': {'avisos': avisos}, 'corredores': [{'cid': 'c1', 'ident': 'dir-uno'}, {'cid': 'c2', 'ident': 'dir-dos'}]}
    def _ids(s, r): return ['abcdef0123']
    def carrera(s, r, i): return s.c
    def estado(s, r, i, cid): return {'c1': {'salida_real': T0, 'km': 2.1, 'ult': [LAT, -8.0, T0]}, 'c2': {'salida_real': T0, 'km': 5.2, 'ult': [LAT, -8.0, T0]}}[cid]
raiz3 = tempfile.mkdtemp(prefix='avruta3-'); ar.alta(raiz3, aw, 'dir-uno', SUB)
n = len(enviados)
ok(ar.revisar(raiz3, aw, {}, {}, {}, CLAVE, Dm(), T0) == 1 and enviados[-1][1] == 'SUBIDA 1' and len(enviados) == n + 1, 'directo de varios: el corredor «uno» recibe su aviso (el «dos» no tiene móvil apuntado)')
ok(abre[-1] == '/d/abcdef0123', f'al tocarlo se abre su carrera, no la portada ({abre[-1]})')

# aviso de prueba: solo con avisos activados y no más de uno cada 15 s
raiz4 = tempfile.mkdtemp(prefix='avruta4-'); n = len(enviados)
ok(ar.prueba(raiz4, aw, CLAVE, T0) == 'sin_avisos' and len(enviados) == n, 'prueba sin móvil apuntado: lo dice y no manda nada')
ar.alta(raiz4, aw, CLAVE, SUB)
ok(ar.prueba(raiz4, aw, CLAVE, T0) == 'ok' and enviados[-1][1].startswith('Aviso de prueba'), 'prueba con móvil apuntado: manda el aviso')
ok(ar.prueba(raiz4, aw, CLAVE, T0 + 5) == 'espera' and len(enviados) == n + 1, 'otra a los 5 s: espera')
ok(ar.prueba(raiz4, aw, CLAVE, T0 + 20) == 'ok', 'a los 20 s: otra vez')
class DmRet(Dm):
    def estado(s, r, i, cid): return dict(Dm.estado(s, r, i, cid), retirado=T0)
raiz5 = tempfile.mkdtemp(prefix='avruta5-'); ar.alta(raiz5, aw, 'dir-uno', SUB); n = len(enviados)
ok(ar.revisar(raiz5, aw, {}, {}, {}, CLAVE, DmRet(), T0) == 0 and len(enviados) == n, 'un corredor retirado no recibe avisos de subidas')

# ---- v1.70: avisos para quien sigue una carrera en directo
import directos as dm
DIA = time.strftime('%Y-%m-%d', time.localtime(T0))      # la carrera es del día en que pasa la prueba
raiz6 = tempfile.mkdtemp(prefix='avruta6-')
c6, yo6 = dm.crear(raiz6, 'u1', 'Ana', {'nombre': 'Trail X', 'coords': coords[:50], 'perfil': []}, DIA, '10:00', lambda *a: {})
ok(dm.seguir(raiz6, aw, c6['id'], SUB), 'un móvil sigue la carrera en directo')
n = len(enviados)
ok(dm.avisar_seguidores(raiz6, aw, T0) == 0, 'sin salir nadie: ningún aviso')
dm._escribir(dm._f(raiz6, c6['id'], yo6['cid']), {'salida_real': T0 - 30})
ok(dm.avisar_seguidores(raiz6, aw, T0) == 1 and enviados[-1][1] == 'Ana ha salido', '«Ana ha salido»')
ok(dm.avisar_seguidores(raiz6, aw, T0 + 20) == 0, 'no se repite')
dm._escribir(dm._f(raiz6, c6['id'], yo6['cid']), {'salida_real': T0 - 30, 'llegada': T0 + 3570})
ok(dm.avisar_seguidores(raiz6, aw, T0 + 3600) == 1 and enviados[-1][1] == 'Ana ha llegado a meta en 1h 00m', '«Ana ha llegado a meta en 1h 00m»')
raiz7 = tempfile.mkdtemp(prefix='avruta7-')
c7, yo7 = dm.crear(raiz7, 'u1', 'Luis', {'nombre': 'Trail Y', 'coords': coords[:50], 'perfil': []}, DIA, '10:00', lambda *a: {})
dm._escribir(dm._f(raiz7, c7['id'], yo7['cid']), {'salida_real': T0 - 3600})
dm.seguir(raiz7, aw, c7['id'], SUB); n = len(enviados)
ok(dm.avisar_seguidores(raiz7, aw, T0) == 0 and len(enviados) == n, 'quien se apunta tarde no recibe la salida de hace una hora')

# ---- v2.12: cambia el día o la hora de la carrera
raiz9 = tempfile.mkdtemp(prefix='avruta9-'); AHORA = time.time(); MAS = lambda d: time.strftime('%Y-%m-%d', time.localtime(AHORA + d * 86400))
c9, _ = dm.crear(raiz9, 'u1', 'Noa', {'nombre': 'Trail W', 'coords': coords[:50], 'perfil': []}, MAS(3), '10:00', lambda *a: {})
dm.seguir(raiz9, aw, c9['id'], SUB); dm.mover(raiz9, c9['id'], MAS(4), '09:15', 'u1')
a, m, d = MAS(4).split('-')
ok(dm.avisar_seguidores(raiz9, aw, AHORA) == 1 and enviados[-1][1] == f'Cambia la salida: {d}/{m}/{a} a las 09:15', 'quien sigue la carrera se entera de la hora nueva')
ok(dm.avisar_seguidores(raiz9, aw, AHORA + 20) == 0, 'y una sola vez')

# ---- v1.71: una fecha sin ceros se normaliza, y un alta durante el envío no se pierde
raiz8 = tempfile.mkdtemp(prefix='avruta8-')
c8, yo8 = dm.crear(raiz8, 'u1', 'Eva', {'nombre': 'Trail Z', 'coords': coords[:50], 'perfil': []}, '2026-1-5', '09:05', lambda *a: {})
otra = dm.crear(raiz8, 'u2', 'Pau', {'nombre': 'Otra', 'coords': coords[:50], 'perfil': []}, '2026-1-6', '10:00', lambda *a: {})
ok(c8['fecha'] == '2026-01-05' and dm.salida(c8).day == 5 and otra, 'una fecha sin ceros se guarda con ceros y no rompe las demás carreras')
dm.seguir(raiz8, aw, c8['id'], SUB)
c8['fecha'] = DIA; dm._escribir(dm._f(raiz8, c8['id']), c8)
dm._escribir(dm._f(raiz8, c8['id'], yo8['cid']), {'salida_real': T0 - 30})
SUB2 = dict(SUB, endpoint=SUB['endpoint'] + '2')
enviar_original = aw.enviar
def enviar_y_alguien_se_apunta(subs, datos):
    dm.seguir(raiz8, aw, c8['id'], SUB2)
    return {SUB['endpoint']}
aw.enviar = enviar_y_alguien_se_apunta
dm.avisar_seguidores(raiz8, aw, T0)
aw.enviar = enviar_original
quedan = [s['endpoint'] for s in aw._leer(raiz8, dm.SEGUIDORES, {}).get(c8['id'], [])]
ok(quedan == [SUB2['endpoint']], f'quien se apunta mientras se mandan los avisos no se pierde (quedan {len(quedan)})')

# ---- v2.25: el hueco de la distancia se rellena, y la carrera nueva no arrastra el km de la anterior
PLAN_AV = {'avisos': [{'id': 1, 'km': 2.0, 'valido_hasta': 2.6, 'texto': 'AVITUALLAMIENTO {dist} · Agua', 'tipo': 'avituallamiento', 'objetivo_km': 2.3}]}
for donde, espera in ((2.1, 'AVITUALLAMIENTO en 200m · Agua'), (2.29, 'AVITUALLAMIENTO AQUÍ · Agua')):
    r_av = tempfile.mkdtemp(prefix='avruta-d-'); ar.alta(r_av, aw, CLAVE, SUB); ar.revisar(r_av, aw, en_km(1.5, T0), PLAN_AV, ruta, CLAVE, None, T0)
    ar.revisar(r_av, aw, en_km(donde, T0 + 300), PLAN_AV, ruta, CLAVE, None, T0 + 300)
    ok(enviados[-1][1] == espera, f'a {donde} km dice lo que falta ({enviados[-1][1]})')
PLAN_SUB = {'avisos': [{'id': 1, 'km': 2.0, 'valido_hasta': 2.6, 'texto': 'SUBIDA LARGA · 2,1km · 8%', 'tipo': 'subida'}], 'subidas': [{'n': 1, 'inicio': 2.3, 'fin': 4.4}]}
for donde, espera in ((2.1, 'SUBIDA LARGA en 200m · 2,1km · 8%'), (2.4, 'SUBIDA LARGA · 2,1km · 8%')):
    r_s = tempfile.mkdtemp(prefix='avruta-s-'); ar.alta(r_s, aw, CLAVE, SUB); ar.revisar(r_s, aw, en_km(1.5, T0), PLAN_SUB, ruta, CLAVE, None, T0)
    ar.revisar(r_s, aw, en_km(donde, T0 + 300), PLAN_SUB, ruta, CLAVE, None, T0 + 300)
    ok(enviados[-1][1] == espera, f'subida desde el km {donde}, igual que en la app ({enviados[-1][1]})')
IDA = [[-8.0 + i * 0.0001, LAT] for i in range(600)]; circular = {'features': [{'geometry': {'coordinates': IDA + IDA[::-1]}}]}      # sale y acaba en el mismo sitio
r_c = tempfile.mkdtemp(prefix='avruta-c-'); ar.alta(r_c, aw, CLAVE, SUB)
for i in range(1, 34): ar.revisar(r_c, aw, en_km(min(i * .3, 9.9 - i * .3), T0 + i * 100), plan, circular, CLAVE, None, T0 + i * 100)      # la hace entera
n = len(enviados); T1 = T0 + 7 * 86400
for i in range(1, 9): ar.revisar(r_c, aw, dict(en_km(i * .3, T1 + i * 100), started_at='otro día'), plan, circular, CLAVE, None, T1 + i * 100)
ok([e[1] for e in enviados[n:]] == ['SUBIDA 1'], f'circular, a la semana siguiente: vuelve a avisar desde el principio ({[e[1] for e in enviados[n:]]})')

from datetime import datetime, timezone
ISO = lambda t: datetime.fromtimestamp(t, timezone.utc).isoformat()
r_h = tempfile.mkdtemp(prefix='avruta-h-'); ar.alta(r_h, aw, CLAVE, SUB); n = len(enviados)
for i in range(1, 9): ar.revisar(r_h, aw, dict(en_km(i * .3, T0 + i * 100), started_at=ISO(T0)), plan, ruta, CLAVE, None, T0 + i * 100)
for i in range(9, 18): ar.revisar(r_h, aw, dict(en_km(i * .3, T0 + i * 100), started_at=ISO(T0 - 120)), plan, ruta, CLAVE, None, T0 + i * 100)
ok([e[1] for e in enviados[n:]] == ['SUBIDA 1', 'CIMA'], f'corregir la hora a mitad: sigue donde iba, sin repetir ni perder avisos ({[e[1] for e in enviados[n:]]})')

# la campana de los seguidores: corregir la hora de salida no les repite nada, y la carrera siguiente avisa desde el principio
AV2 = [{'km': 5, 'name': 'Collado'}, {'km': 14}]; r_w = tempfile.mkdtemp(prefix='avruta-w-'); aw.alta(r_w, SUB)
def campana(live):
    n = len(enviados); aw.revisar(r_w, live, AV2, 'X'); return [e[2] for e in enviados[n:]]
YA = time.time(); S1, S2, S3 = ISO(YA - 7200), ISO(YA - 7500), ISO(YA + 2)
ok(campana({'started_at': S1, 'dist_km': 6}) == ['carrera-avit5'], 'campana: pasa por el primer avituallamiento')
ok(campana({'started_at': S2, 'dist_km': 7}) == [], 'campana: corregir la hora en marcha no repite el aviso a todos')
ok(campana({'started_at': S2, 'dist_km': 21, 'finished_at': ISO(YA - 5)}) == ['carrera-meta'], 'campana: la meta')
ok(campana({'started_at': S1, 'dist_km': 21, 'finished_at': ISO(YA - 5)}) == [], 'campana: corregir la hora ya en meta no la repite')
ok(campana({'started_at': S1, 'dist_km': 0}) == ['carrera-salida'], 'campana: puesta a cero y vuelta a empezar, avisa otra vez')
time.sleep(2.2)
ok(campana({'started_at': S3, 'dist_km': 0}) == ['carrera-salida'], 'campana: otra carrera, otra salida')

# el aviso de un avituallamiento sin nombre propio no repite la palabra («AVITUALLAMIENTO en 300 m · Avituallamiento»)
import plan_avisos as pa
perfil = [{'d': i * 0.25, 'ele': 10.0} for i in range(50)]
pl = pa.calcular(perfil, [{'name': 'Avituallamiento', 'km': 5.0}, {'name': 'Escaño', 'km': 8.0}])
tx = [a['texto'] for a in pl['avisos'] if a['tipo'] == 'avituallamiento']
ok(tx == ['AVITUALLAMIENTO {dist}', 'AVITUALLAMIENTO {dist} · Escaño'], f'avisos de avituallamiento sin nombre repetido ({tx})')

# dos casi juntos salen en un aviso: cada uno con su distancia, no los dos con la del primero
pl = pa.calcular(perfil, [{'name': 'Agua', 'km': 5.0}, {'name': 'Fruta', 'km': 5.3}, {'name': 'Gel', 'km': 9.0}, {'name': 'Sal', 'km': 9.0}])
tx = [a['texto'] for a in pl['avisos'] if a['tipo'] == 'avituallamiento']
ok(tx == ['AVITUALLAMIENTO {dist} · Agua · AVITUALLAMIENTO 300m después · Fruta', 'AVITUALLAMIENTO {dist} · Gel · AVITUALLAMIENTO al lado · Sal'], f'dos avituallamientos juntos ({tx})')

# la comprobación que avisos_web lleva dentro (se quedó rota meses sin que nadie la ejecutara)
import subprocess
# salirse de la ruta: a los 90 s, una vez por salida, y nunca de camino a la salida ni por un corte de cobertura
def fuera_de(pasos, inicio='hoy', dm_=None):
    r_f = tempfile.mkdtemp(prefix='avruta-f-'); ar.alta(r_f, aw, CLAVE, SUB); n = len(enviados); cuando = []
    for t, km_, metros in pasos:
        ar.revisar(r_f, aw, {'started_at': inicio, 'gps_ult': [LAT + metros / 111195, -8.0 + km_ / m_por_grado, T0 + t]}, {}, ruta, CLAVE, None, T0 + t)
        if len(enviados) > n: cuando.append((t, enviados[-1][1])); n = len(enviados)
    return cuando
van = [(0, 0.1, 0)] + [(t, 0.1, 300) for t in range(15, 400, 15)]
ok(fuera_de(van) == [(105, 'A 300m · vuelve al recorrido')], f'se sale: un solo aviso, a los 90 s ({fuera_de(van)})')
ok(len(fuera_de(van + [(405, 0.2, 0)] + [(t, 0.2, 300) for t in range(420, 700, 15)])) == 2, 'vuelve y se sale otra vez: avisa otra vez')
ok(fuera_de(van[1:]) == [], 'de camino a la salida, sin haber pisado la ruta: nada')
ok(fuera_de([(0, 0.1, 0), (15, 0.1, 300), (60, 0.1, 300), (75, 0.1, 0), (90, 0.1, 300), (150, 0.1, 300)]) == [], 'un minuto fuera (un baño, un atajo): nada')
ok(fuera_de([(0, 0.1, 0), (15, 0.1, 300), (600, 0.1, 300), (1200, 0.1, 300)]) == [], 'tres posiciones sueltas con cortes largos: nada')
ok(ar._lejos([[-8.0, LAT], [-7.9, LAT]], LAT, -7.95) < 0.02, 'un GPX con dos puntos a 8 km: en medio del tramo no está lejos')
class DmF(Dm):
    def carrera(s, r, i): return dict(s.c, coords=coords, plan={})
    def estado(s, r, i, cid): return {'salida_real': T0, 'km': 2.0, 'fuera_n': 3, 'ult': [LAT + 0.004, -7.97, s.t]}
r_g = tempfile.mkdtemp(prefix='avruta-g-'); ar.alta(r_g, aw, 'dir-uno', SUB); n = len(enviados); dmf = DmF()
for t in range(0, 300, 15):
    dmf.t = T0 + t; ar.revisar(r_g, aw, {}, {}, {}, CLAVE, dmf, T0 + t)
ok([e[1:] for e in enviados[n:]] == [('A 450m · vuelve al recorrido', 'fuera')] and abre[-1] == '/d/abcdef0123', f'directo de varios: también, y una vez ({[e[1:] for e in enviados[n:]]})')

ok(cad[-1] == 180, f'los avisos del corredor caducan a los 3 min: tarde ya no valen ({cad[-1]})')
import subprocess as _sp
falso = pathlib.Path(tempfile.mkdtemp(prefix='avruta-p-'))      # pywebpush de mentira: apunta con qué se le llama
(falso / 'requests.py').write_text('class Session: pass')
(falso / 'pywebpush.py').write_text('import sys\nclass WebPushException(Exception): pass\ndef webpush(**k): print(k["ttl"], k["headers"]["Urgency"], "ttl" in k["data"], file=sys.stderr)')
def manda(**k):
    e = dict(__import__('os').environ, PYTHONPATH=str(falso), PYTHONIOENCODING='utf-8')
    r_ = _sp.run([sys.executable, aw.ENVIAR, 'x.pem'], input=json.dumps({'subs': [SUB], 'data': {'title': 'a', 'body': 'b'}, **k}), capture_output=True, text=True, env=e)
    return r_.stderr.strip()
ok(manda(ttl=180) == '180 high False' and manda() == '3600 normal False', f'la caducidad llega al servicio de avisos ({manda(ttl=180)} · {manda()})')

import avisos_ruta as _ar, plan_avisos as _pa      # noqa: E402
ok([_pa.km_txt(x) for x in (0.26, 0.98, 1.0, 2.34)] == ['250m', '1,0km', '1,0km', '2,3km'], '980 m no sale como «1000m»')
JUNTOS = {'avisos': [{'id': 1, 'km': 2, 'tipo': 'propio', 'texto': 'CRUCE PELIGROSO', 'valido_hasta': 2.3},
                     {'id': 2, 'km': 2.1, 'tipo': 'subida', 'texto': 'SUBIDA · 1,2km', 'valido_hasta': 2.7}], 'subidas': [{'inicio': 2.4}]}
_e = {}
tx = [a['body'] for _, a in _ar._aviso_si_toca(_e, 'x', 'c', JUNTOS, 2.12)]
ok(tx == ['CRUCE PELIGROSO\nSUBIDA en 300m · 1,2km'] and not _ar._aviso_si_toca(_e, 'x', 'c', JUNTOS, 2.2), f'dos avisos a la vez: llegan los dos, juntos y una vez ({tx})')
r = subprocess.run([sys.executable, aw.__file__], capture_output=True, text=True, encoding='utf-8', env={**__import__('os').environ, 'PYTHONIOENCODING': 'utf-8'})
ok(r.returncode == 0, 'avisos_web: su propia comprobación pasa ' + r.stderr[-200:])

print('\nTODO BIEN' if not malos else f'\nFALLOS: {len(malos)}')
sys.exit(1 if malos else 0)
