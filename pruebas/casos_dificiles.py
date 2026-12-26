"""Carreras que no salen como en el manual: circuitos a vueltas, la salida con retraso, el móvil encendido tarde o andando, el GPX
que acaba pasado el arco, la vuelta a casa en coche con el GPS encendido, retirarse sin querer, archivar con el reloj aún mandando…
Llama directamente a lo que recibe las posiciones (sin red ni navegador), con rutas inventadas."""
import json, math, os, sys, time
from datetime import datetime, timedelta, timezone

from comun import carpeta, gpx_inventado
W = carpeta('dificiles')
sys.argv[1:] = []
os.chdir(W)
sys.path[:0] = [str(W), str(W / 'herramientas')]
import server as s, directos as dm, invitados as inv, plan_avisos as pa, preparar_ruta as pr

malos = []
def ok(c, t):
    print('OK ' if c else 'MAL', t)
    if not c: malos.append(t)

LA0, LO0 = 40.6, -4.2
def circulo(km, vueltas=1, paso=0.02):
    r = km / (2 * math.pi) / 111.2
    n = int(km / paso)
    return [(LA0 + r * math.sin(2 * math.pi * i / n), LO0 + r * (1 - math.cos(2 * math.pi * i / n)) / math.cos(math.radians(LA0)))
            for i in list(range(n)) * vueltas + [0]]
def recta(km, desde=0.0, paso=0.02):
    return [(LA0 + (desde + i * paso) / 111.2, LO0) for i in range(int(km / paso) + 1)]


# ---------------------------------------------------------------- la carrera principal
def principal(ruta, salio_hace_min, **mas):
    cum = sum(s.km_entre(a, b) for a, b in zip(ruta, ruta[1:]))
    sal = datetime.now(s.zona_carrera()).replace(second=0, microsecond=0) - timedelta(minutes=salio_hace_min)
    s.escribir_json('carrera.json', dict({'nombre': 'Prueba', 'lugar': 'Inventada', 'fecha': sal.date().isoformat(), 'hora_salida': sal.strftime('%H:%M'),
                                          'distancia_km': round(cum, 2), 'limite_h': 12}, **mas))
    s.escribir_json('route.geojson', {'features': [{'properties': {'distance_km': round(cum, 2)}, 'geometry': {'type': 'LineString', 'coordinates': [[b, a] for a, b in ruta]}}]})
    s.write_live({}); s._puntos_vistos.clear(); s._trazado.clear(); s._meta.clear()
    return sal.timestamp()

def punto(t, la, lo, origen='traccar'):
    return {'t': t, 'lat': la, 'lon': lo, 'kmh': None, 'precision': 5, 'bateria': None, 'hr': None, 'origen': origen}

def corre(ruta, t0, kmh, lote=6, cada=10):
    """Puntos cada 10 s por la ruta a ese ritmo."""
    out, t, hecho, i, resto = [], t0, 0.0, 0, 0.0
    cum = [0.0]
    for a, b in zip(ruta, ruta[1:]): cum.append(cum[-1] + s.km_entre(a, b))
    while hecho < cum[-1]:
        while i < len(cum) - 2 and cum[i + 1] < hecho: i += 1
        f = (hecho - cum[i]) / ((cum[i + 1] - cum[i]) or 1)
        out.append((t, ruta[i][0] + f * (ruta[i + 1][0] - ruta[i][0]), ruta[i][1] + f * (ruta[i + 1][1] - ruta[i][1])))
        t += cada; hecho += kmh * cada / 3600
    out.append((t, *ruta[-1]))
    return out

def manda(pts, lote=6):
    for i in range(0, len(pts), lote): s.recibir_gps([punto(*p) for p in pts[i:i + lote]])

def tarda(t0):
    f = s.read_live().get('finished_at')
    return (datetime.fromisoformat(f).timestamp() - t0) / 60 if f else None

ruta = circulo(2, 6)
t0 = principal(ruta, 70)
manda(corre(ruta, t0, 12))
m = tarda(t0)
ok(m and 59 <= m <= 61, f'6 vueltas de 2 km a 12 km/h: la llegada es a la hora, no una vuelta antes ({m and round(m, 1)} min)')

ruta = circulo(20, 2, paso=0.05)
t0 = principal(ruta, 210)
manda(corre(ruta, t0, 12), 30)
m = tarda(t0)
ok(m and 198 <= m <= 201, f'2 vueltas que se alejan más de 5 km de la meta: llegada al final ({m and round(m)} min de 200)')

ruta = circulo(10)
t0 = principal(ruta, 100)
manda([p for p in corre(ruta, t0, 12) if p[0] > t0 + 25 * 60])
m = tarda(t0)
ok(m and 48 <= m <= 51, f'móvil encendido a mitad de carrera en un circuito: también llega ({m and round(m)} min)')

ruta = circulo(10)
t0 = principal(ruta, 100)
manda(corre(ruta, t0, 12))
antes = s.read_live()
manda([(t, la - 0.0, lo) for t, la, lo in corre(recta(15), t0 + 53 * 60, 60)])
v = s.read_live()
ok(v['dist_km'] == antes['dist_km'] and v['gps_dist_km'] <= antes['gps_dist_km'] + 0.05 and len(v['km_t']) <= 10,
   f"de vuelta a casa en coche con el GPS encendido los km no suman ({antes['dist_km']} → {v['dist_km']})")
ok(9.8 <= v['dist_km'] <= 10.2 and not v.get('speed_kmh'), 'los km de la carrera son los suyos')

t0 = principal(ruta, 100)
todo = corre(ruta, t0, 12)
manda(todo + corre(recta(15), todo[-1][0] + 60, 60), 5000)
v = s.read_live()
ok(9.8 <= v['dist_km'] <= 10.3 and 49 <= tarda(t0) <= 51, f"y todo de golpe (sin cobertura hasta casa), igual ({v['dist_km']} km, {tarda(t0):.0f} min)")

# archivar o dejar a cero con el reloj aún encendido
class Falso(s.Handler):
    def __init__(self): self.dicho = None
    def _send_json(self, st, d, *a, **k): self.dicho = (st, d)
t0 = principal(ruta, 100)
manda(corre(ruta, t0, 12))
s.merge_live({k: None for k in ('started_at', 'finished_at', 'gps_t', 'gps_ult', 'gps_dist_km', 'ruta_km', 'km_t')})
s.merge_live({'no_arrancar': s.marca_salida(s.carrera())})
s.recibir_gps([punto(time.time(), LA0, LO0)])
ok(not s.read_live().get('started_at'), 'dejada a cero con el reloj aún encendido: no se vuelve a poner «en directo» sola')
c = s.carrera(); c['hora_salida'] = (datetime.now(s.zona_carrera()) - timedelta(minutes=1)).strftime('%H:%M'); c['fecha'] = datetime.now(s.zona_carrera()).date().isoformat(); s.escribir_json('carrera.json', c)
s.recibir_gps([punto(time.time() + .5, LA0, LO0)])
ok(bool(s.read_live().get('started_at')), 'con otra hora de salida, sí arranca')

t0 = principal(ruta, 3)
s.write_live({'started_at': (datetime.now(timezone.utc) - timedelta(days=30)).isoformat(), 'finished_at': (datetime.now(timezone.utc) - timedelta(days=30, hours=-1)).isoformat()})
s.recibir_gps([punto(time.time(), LA0, LO0)])
ok(s.hace_segundos(s.read_live()['started_at']) < 600 and not s.read_live().get('finished_at'), 'la carrera del mes pasado sin archivar no impide que arranque la de hoy')

# la hora de llegada escrita a mano
f = Falso()
ayer = datetime.now(s.zona_carrera()).replace(hour=10, minute=0, second=0, microsecond=0) - timedelta(days=2)
sale = f.hora_de_llegada({'hora_llegada': '12:30'}, {'started_at': ayer.isoformat()})
ok(sale and datetime.fromisoformat(sale) == ayer + timedelta(hours=2, minutes=30), 'la llegada escrita dos días después cae en el día de la carrera')
ok(f.hora_de_llegada({'hora_llegada': '09:00'}, {'started_at': ayer.isoformat()}) == (ayer + timedelta(hours=23)).astimezone(timezone.utc).isoformat(), 'y una anterior a la salida es del día siguiente')
hace1 = datetime.now(s.zona_carrera()) - timedelta(hours=1)
ok(f.hora_de_llegada({'hora_llegada': (hace1 + timedelta(hours=3)).strftime('%H:%M')}, {'started_at': hace1.isoformat()}) is None, 'una hora que aún no ha llegado no vale')


# ---------------------------------------------------------------- las carreras de varios
def varios(coords, salio_hace_min, limite=None):
    z = datetime.now(dm.ZoneInfo(dm.ZONA)).replace(second=0, microsecond=0) - timedelta(minutes=salio_hace_min)
    gpx = ('<gpx xmlns="http://www.topografix.com/GPX/1/1"><trk><trkseg>' + ''.join(f'<trkpt lat="{a:.6f}" lon="{b:.6f}"><ele>{700 + 20 * math.sin(i / 9):.1f}</ele></trkpt>' for i, (a, b) in enumerate(coords)) + '</trkseg></trk></gpx>').encode()
    det = inv.crear_ruta(str(W), 'ana', 'Prueba', gpx, pr.preparar, pa.calcular)
    c, yo = dm.crear(str(W), 'ana', 'Ana', inv._leer_ruta(str(W), 'ana', det['id']), z.strftime('%Y-%m-%d'), z.strftime('%H:%M'), pa.calcular, limite)
    inv.borrar_ruta(str(W), 'ana', det['id'])
    return c, yo['ident'], dm.salida(c).timestamp()
def envia(ident, pts, ahora=None):
    for i in range(0, len(pts), 6):
        l = [{'t': t, 'lat': la, 'lon': lo} for t, la, lo in pts[i:i + 6]]
        dm.recibir(str(W), ident, l, ahora=ahora or l[-1]['t'] + 1)
def ana(c, ahora=None): return dm.publico(str(W), c['id'], ahora)['corredores'][0]

inv.crear(str(W), 'ana', 30, 'Ana')
diez = circulo(10)
c, id_, t0 = varios(diez, 160)
envia(id_, [p for p in corre(diez, t0, 5) if p[0] > t0 + 48 * 60])
g = ana(c)
ok(g['situacion'] == 'en_meta' and abs(g['tiempo_s'] - 7200) < 90, f"andando a 5 km/h con el móvil encendido en el km 4: sale y llega ({g['situacion']}, {g.get('tiempo_s', 0) // 60} min)")

c, id_, t0 = varios(recta(10.15), 90)
pts = corre(recta(10), t0, 12)
fin = pts[-1]
envia(id_, pts + [(fin[0] + 10 * i, fin[1] + 0.00002 * (i % 2), fin[2]) for i in range(1, 60)])
g = ana(c)
ok(g['situacion'] == 'en_meta' and abs(g['tiempo_s'] - 3000) < 45, f"el GPX acaba 150 m después del arco y se queda allí parado: ha llegado ({g['situacion']}, {g['tiempo_s']} s de 3000)")

c, id_, t0 = varios(diez, 90)
cal = []
for v in range(3):      # trota 150 m arriba y abajo desde las :01, y sale de verdad a los 10 min
    ida = corre(circulo(10)[:9], t0 + 60 + v * 120, 9, cada=5)
    cal += ida + [(ida[-1][0] + (i + 1) * 5, a, b) for i, (_, a, b) in enumerate(reversed(ida))]
espera = [(t, LA0, LO0) for t in range(int(cal[-1][0]) + 10, int(t0) + 600, 10)]
envia(id_, cal + espera + corre(diez, t0 + 600, 12))
g = ana(c)
ok(g['situacion'] == 'en_meta' and abs(g['tiempo_s'] - 3000) < 60, f"salida retrasada 10 min y calentando mientras: el tiempo cuenta desde que sale ({g['tiempo_s']} s de 3000)")

c, id_, t0 = varios(diez, 7 * 60)
envia(id_, corre(diez, t0, 10), ahora=time.time())
g = ana(c)
ok(g['situacion'] == 'en_meta' and abs(g['tiempo_s'] - 3600) < 60, f"todos los puntos llegan de golpe pasado el límite: cuenta igual ({g['situacion']})")

c, id_, t0 = varios(diez, 30)
envia(id_, [p for p in corre(diez, t0, 12) if p[0] < t0 + 1500])
dm.retirar(str(W), id_)
m = next(x for x in dm.mias(str(W), 'ana') if x['id'] == c['id'])
ok(m['estado'] == 'terminada' and m['puede_volver'], 'se retira el único corredor: la carrera termina, pero puede volver')
ok(abs(ana(c, time.time() + 3000)['tiempo_s'] - ana(c)['tiempo_s']) < 2, 'el tiempo de un retirado no sigue corriendo')
dm.volver(str(W), id_)
ok(dm.publico(str(W), c['id'])['estado'] == 'en_directo' and ana(c)['situacion'] == 'corriendo', 'y al volver sigue en directo')

# ---------------------------------------------------------------- más de un día: la misma hora pasa dos veces
H = s.Handler; hace = lambda h: datetime.now(timezone.utc) - timedelta(hours=h)
t0 = principal(circulo(20), 34 * 60, limite_h=40); salio = datetime.fromtimestamp(t0, timezone.utc)
s.write_live({'started_at': salio.isoformat(), 'data_at': hace(4).isoformat()})
llego = hace(4).astimezone(s.zona_carrera()).strftime('%H:%M')
h = (datetime.fromisoformat(H.hora_de_llegada(H, {'hora_llegada': llego}, s.read_live())) - salio).total_seconds() / 3600
ok(29.9 < h < 30.1, f'llegada escrita a mano en una de 30 h: 30 h, no 6 ({h:.1f} h)')
ok(H._empezar_desde_app(H)[0] == 'ya_estaba', 'EMPEZAR otra vez a las 34 h (se apagó el móvil): la carrera ya estaba en marcha')
ok(H._salida_iso(s.carrera()['hora_salida']) == salio.isoformat(), 'y su salida no se va al día siguiente')
t0 = principal(circulo(20), 30 * 60); salio = datetime.fromtimestamp(t0, timezone.utc)
s.write_live({'started_at': salio.isoformat(), 'data_at': hace(1).isoformat()})      # móvil encendido hasta el día siguiente
llego = hace(28).astimezone(s.zona_carrera()).strftime('%H:%M')
h = (datetime.fromisoformat(H.hora_de_llegada(H, {'hora_llegada': llego}, s.read_live())) - salio).total_seconds() / 3600
ok(1.9 < h < 2.1, f'y en una corta con el móvil encendido hasta el día siguiente, siguen siendo 2 h ({h:.1f} h)')

# ---------------------------------------------------------------- la noche del cambio de hora (31/10/2027: a las 3 son las 2)
class Reloj(datetime):
    fijo = None
    @classmethod
    def now(cls, tz=None): return cls.fijo.astimezone(tz)
s.datetime, de_verdad = Reloj, s.datetime
Reloj.fijo = Reloj(2027, 10, 31, 17, 0, tzinfo=timezone.utc)
h = (datetime.fromisoformat(H.hora_de_llegada(H, {'hora_llegada': '14:00'}, {'started_at': '2027-10-30T08:00:00+00:00', 'data_at': '2027-10-30T12:00:00+00:00'}))
     - datetime(2027, 10, 30, 8, tzinfo=timezone.utc)).total_seconds() / 3600
ok(h == 4, f'salida el sábado a las 10:00, cerrada el domingo del cambio de hora con llegada a las 14:00: 4 h ({h:g} h)')
c0 = s.carrera(); carrera_v, empezar_v = s.carrera, H._empezar
s.carrera = lambda: {**c0, 'fecha': '2027-10-30', 'hora_salida': '22:00', 'limite_h': 6}
H._empezar = lambda *a, **k: 'en marcha'
punto = [{'lat': 40.6, 'lon': -4.2, 'origen': 'traccar'}]
for hora, va in ((1, True), (2, False)):      # sale a las 20:00 UTC con 6 h de límite: acaba a las 02:00 UTC
    Reloj.fijo = Reloj(2027, 10, 31, hora, 30, tzinfo=timezone.utc)
    ok((s.arranque_por_gps({}, punto) == 'en marcha') == va, f'y el límite de esa noche son 6 h de verdad (a las {hora}:30 UTC, {"dentro" if va else "fuera"})')
s.datetime, s.carrera, H._empezar = de_verdad, carrera_v, empezar_v

print('\n' + ('TODO BIEN' if not malos else f'FALLOS: {len(malos)}\n- ' + '\n- '.join(malos)))
sys.exit(1 if malos else 0)
