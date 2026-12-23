"""El directo con un ciclocomputador iGPSPORT: el enlace que se pega, la carrera entera, el corte a mitad, el relanzado y
la llegada. Con un iGPSPORT inventado (no se consulta el de verdad) y una ruta inventada.
Con «panel» detrás, además el panel en un móvil (necesita Playwright)."""
import atexit, hashlib, json, os, subprocess, sys, time, urllib.request
from datetime import datetime, timedelta, timezone

from comun import carpeta, gpx_inventado, puerto_libre, RAIZ
W = carpeta('igps')
ARGS, sys.argv[1:] = sys.argv[1:], []      # server.py lee el puerto de ahí
sys.path[:0] = [str(W), str(W / 'herramientas')]
import server as s, preparar_ruta as pr

KM = 60
s.escribir_json('carrera.json', {'nombre': 'Volta inventada', 'fecha': datetime.now(s.zona_carrera()).date().isoformat(), 'hora_salida': '10:00',
                                 'distancia_km': KM, 'limite_h': 12, 'km_minimos_meta': 50})
s.escribir_json('route.geojson', pr.preparar(gpx_inventado(km=KM))[0])
RUTA = s.puntos_de_la_ruta()
malos = []
def ok(c, t):
    print('OK ' if c else 'MAL', t)
    if not c: malos.append(t)


def polilinea(puntos):
    out, a = '', (0, 0)
    for p in puntos:
        q = tuple(round(x * 1e5) for x in p)
        for d in (q[0] - a[0], q[1] - a[1]):
            v = ~(d << 1) if d < 0 else d << 1
            while v >= 0x20: out += chr((0x20 | (v & 0x1f)) + 63); v >>= 5
            out += chr(v + 63)
        a = q
    return out


def en(km): return RUTA[min(len(RUTA) - 1, round(km / KM * (len(RUTA) - 1)))]
def dato(sitio, dist, **mas):
    return {'code': 0, 'data': {'route': {'gpsCoords': polilinea([RUTA[0], sitio]), 'summary': dict(
        {'totalDistance': dist, 'totalTime': dist * 120, 'currentSpeed': 28.4, 'avgSpeed': 27, 'currentHeartrate': 140, 'avgHeartrate': 138, 'currentCadence': 255}, **mas)}}}
SIN_EMPEZAR = {'code': 40604, 'message': 'x'}
ENLACE = 'https://prod.en.igpsport.com/service/Share/GetShareHtml?id=abc123'
hace = lambda m: (datetime.now(timezone.utc) - timedelta(minutes=m)).isoformat()


class Reloj:
    """Hace de «parar» del lector: sin esperas de verdad, se acaba con la última respuesta y guarda cómo quedó la web tras cada una."""
    def __init__(self, respuestas): self.quedan, self.n, self.fotos, self.esperas = list(respuestas), len(respuestas), [], []
    def is_set(self): return len(self.fotos) >= self.n
    def wait(self, n): self.fotos.append(s.read_live()); self.esperas.append(n)


def carrera(respuestas):
    r = Reloj(respuestas)
    def falso(url):
        x = r.quedan.pop(0)
        if callable(x): x = x()
        if isinstance(x, Exception): raise x
        return json.dumps(x)
    s.fetch_page = falso
    s.poll_loop(ENLACE, r)
    return r


def limpio(**mas): s.write_live(dict({'livetrack_url': ENLACE}, **mas))

# --- el enlace
ok(s.enlace_de('Sigue mi ruta en directo: ' + ENLACE + '. ¡Ánimo!') == ENLACE, 'de la frase que copia la app se saca solo el enlace')
s.fetch_page = lambda u: json.dumps(SIN_EMPEZAR)
ok(s.probar_igpsport('https://example.com/?igpsport.com')[0] == 'mal' and s.probar_igpsport('hola')[0] == 'mal' and s.probar_igpsport(None)[0] == 'mal', 'un enlace de otro sitio, o ninguno: lo dice')
ok(s.probar_igpsport('https://prod.en.igpsport.com/share')[0] == 'mal', 'un enlace de iGPSPORT sin número de ruta: lo dice')
ok(s.probar_igpsport(ENLACE)[0] == 'esperando', 'enlace bueno sin empezar la ruta: dice que falta empezarla')
s.fetch_page = lambda u: json.dumps(dato(en(1), 1))
ok(s.probar_igpsport(ENLACE)[0] == 'recibiendo', 'con la ruta empezada: recibido')
def cae(u): raise OSError('sin red')
s.fetch_page = cae
ok(s.probar_igpsport(ENLACE)[0] == 'esperando', 'si iGPSPORT no contesta no se da el enlace por malo')

# --- respuestas raras
ok(s.extract_igpsport({'data': {'route': {'gpsCoords': '??', 'summary': [1]}}}) is None, 'el punto 0,0 y un resumen que no es un resumen no son datos')
ok('lat' not in (s.extract_igpsport(dato((95.0, 10.0), 3)) or {}), 'una latitud imposible no se publica')

# --- yendo a la salida con el aparato encendido
limpio(started_at=(datetime.now(timezone.utc) + timedelta(minutes=30)).isoformat())
lejos = (RUTA[0][0] + 0.2, RUTA[0][1])
r = carrera([dato(lejos, 5), dato(RUTA[0], 27), dato(RUTA[0], 27.1)])
ok(not s.read_live().get('finished_at') and not s.read_live().get('lejos_de_meta'), 'llegar en coche a la salida no da la carrera por terminada')

def ya_salio():
    s.merge_live({'started_at': hace(1)}); return dato(RUTA[0], 70.2)
limpio(started_at=(datetime.now(timezone.utc) + timedelta(minutes=30)).isoformat())
r = carrera([dato(RUTA[0], 70), ya_salio, dato(en(5), 75)])
ok(not s.read_live().get('finished_at') and s.read_live()['dist_km'] == 5, f"los km de antes de la salida no cuentan ni dan la meta: {[f['dist_km'] for f in r.fotos]}")
r = carrera([dato(en(6), 76)])
ok(s.read_live()['dist_km'] == 6, 'y siguen sin contar tras un reinicio')
limpio(started_at=hace(3))
carrera([dato(RUTA[0], 70)])
ok(not s.read_live().get('finished_at') and s.read_live()['dist_km'] == 0, 'tampoco si el enlace se pega con la salida ya dada')

# --- la carrera entera
limpio(started_at=hace(120))
r = carrera([SIN_EMPEZAR, dato(en(5), 5), dato(en(20), 20), OSError('corte'), OSError('corte'), dato(en(40), 40), dato(en(58), 58)])
km = [f.get('dist_km') for f in r.fotos]
ok(km == [None, 5, 20, 20, 20, 40, 58], f'los km avanzan y en un corte se queda lo último: {km}')
ok(max(r.esperas) <= 60, 'tras un corte vuelve a preguntar en un minuto como mucho')
ok(r.fotos[-1]['hr'] == 140 and 'cadence' not in r.fotos[-1], 'pulso sí; cadencia sin sensor, no')
ok(not r.fotos[-1].get('finished_at'), 'a 2 km de meta aún no ha llegado')

# --- relanzado (reinicio o cambio de Pi): lo viejo no es nuevo
antes = s.read_live()['data_at']
s.merge_live({'lat': 1.0, 'igpsport_at': antes})
r = carrera([dato(en(58), 58)])
ok(s.read_live()['data_at'] == s.read_live()['igpsport_at'] == antes and s.read_live()['lat'] == 1.0, 'al relanzarse, la última posición ya vista no sale como recién llegada')

# --- la app se cierra a mitad y el seguimiento nuevo cuenta desde cero
limpio(started_at=hace(120), dist_km=30.0)
r = carrera([dato(en(30.5), 0.2), dato(en(35), 4.7)])
ok([f['dist_km'] for f in r.fotos] == [30.0, 34.5], f"empezado de nuevo a mitad, los km siguen: {[f['dist_km'] for f in r.fotos]}")

# --- meta, y el camino a casa
limpio(started_at=hace(150))
r = carrera([dato(en(30), 30), dato(RUTA[-1], 60), dato(RUTA[-1], 61.5)])
fin = r.fotos[1].get('finished_at')
ok(fin and r.fotos[2]['finished_at'] == fin and r.fotos[2]['dist_km'] == 60, 'en meta se para el tiempo y los km no crecen después')
s.merge_live({'finished_at': hace(20)}); sitio = s.read_live()['lat']
r = carrera([dato((RUTA[0][0] + 0.005, RUTA[0][1]), 70)])
ok(s.read_live()['lat'] == sitio, 'a los 15 min de llegar ya no se publica dónde está')

# --- con el móvil mandando, manda el móvil
limpio(started_at=hace(30), gps_t=time.time() - 10, lat=en(8)[0], lon=en(8)[1], fuente_posicion='movil')
r = carrera([dato(en(7), 7)])
ok(s.read_live()['fuente_posicion'] == 'movil' and s.read_live()['lat'] == en(8)[0] and s.read_live()['hr'] == 140, 'con el GPS del móvil al día, de iGPSPORT solo se toma el pulso')

if 'panel' in ARGS:
    from playwright.sync_api import sync_playwright
    import shutil
    for f in [*RAIZ.glob('*.html'), *RAIZ.glob('*.js'), *RAIZ.glob('*.css'), *RAIZ.glob('*.png')]: shutil.copy(f, W / f.name)
    falso = W / 'falso.json'; falso.write_text(json.dumps(SIN_EMPEZAR), encoding='utf-8')
    c = (W / 'server.py').read_text(encoding='utf-8')
    c = c.replace('\nif __name__ == "__main__":', '\nPOLL_SECONDS = 1\nfetch_page = lambda url: open(os.path.join(ROOT, "falso.json"), encoding="utf-8").read()\nif __name__ == "__main__":')
    (W / 'server.py').write_text(c, encoding='utf-8')
    s.write_live({})
    hora = (datetime.now(s.zona_carrera()) - timedelta(minutes=2)).strftime('%H:%M')
    s.escribir_json('carrera.json', dict(s.carrera(), hora_salida=hora))
    sal = os.urandom(16); PORT = puerto_libre(); U = f'http://127.0.0.1:{PORT}'
    env = dict(os.environ, ADMIN_USER='prueba', BIND_HOST='127.0.0.1', PYTHONIOENCODING='utf-8',
               ADMIN_HASH='scrypt:' + sal.hex() + ':' + hashlib.scrypt(b'clave', salt=sal, n=2**14, r=8, p=1, dklen=32).hex())
    srv = subprocess.Popen([sys.executable, 'server.py', str(PORT)], cwd=W, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    atexit.register(srv.terminate)
    for _ in range(60):
        try: urllib.request.urlopen(U + '/robots.txt', timeout=1); break
        except Exception: time.sleep(.3)
    foto = (lambda g, n: g.screenshot(path=f'{ARGS[-1]}-{n}.png')) if ARGS[-1] != 'panel' else (lambda g, n: None)
    with sync_playwright() as p:
        g = p.chromium.launch().new_context(viewport={'width': 390, 'height': 844}).new_page()
        errores = []; g.on('pageerror', lambda e: errores.append(str(e)))
        g.goto(U + '/mis-rutas.html'); g.fill('#usuario', 'prueba'); g.fill('#codigo', 'clave'); g.press('#codigo', 'Enter')
        g.wait_for_url('**/hoy.html*'); g.wait_for_selector('#sec-hoy h1'); g.goto(U + '/hoy.html#carrera')
        g.click('[data-abrir]'); g.click('#c-movil'); g.click('#m-igps')
        g.fill('#m-igps-url', 'https://www.strava.com/x'); g.click('#m-igps-ok'); g.wait_for_selector('#m-estado:has-text("no es de iGPSPORT")')
        foto(g, 'mal'); ok(not json.loads((W / 'live.json').read_text(encoding='utf-8')).get('livetrack_url'), 'panel: un enlace malo se explica y no pone nada en marcha')
        g.fill('#m-igps-url', 'Sígueme aquí ' + ENLACE); g.click('#m-igps-ok'); g.wait_for_selector('#m-estado:has-text("Falta que empieces")')
        foto(g, 'espera'); ok(True, 'panel: enlace bueno, dice que falta empezar la ruta')
        falso.write_text(json.dumps(dato(en(1), 1)), encoding='utf-8')
        g.wait_for_selector('#m-estado:has-text("Recibido")', timeout=40000)
        foto(g, 'recibido'); g.fill('#m-igps-url', 'nada'); g.click('#m-igps-ok'); g.wait_for_selector('#m-estado:has-text("no es de iGPSPORT")'); time.sleep(6)
        ok('no es de iGPSPORT' in g.inner_text('#m-estado'), 'panel: lo que llega del enlace anterior no tapa el fallo del nuevo')
        g.click('#m-cerrar'); g.goto(U + '/hoy.html#hoy'); g.wait_for_selector('#sec-hoy .ok2')
        ok('iGPSPORT' in g.inner_text('#sec-hoy .ok2') and 'Sin señal' not in g.inner_text('body'), 'panel: «Hoy» dice que llega la posición por iGPSPORT')
        foto(g, 'hoy'); ok(not errores, f'panel: sin errores de JavaScript {errores}')
print('TODO BIEN' if not malos else f'FALLOS: {malos}')
sys.exit(bool(malos))
