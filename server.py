import http.server
import json
import math
import os
import re
import socket
import sys
import threading
import time
import traceback
import http.client
import urllib.request
import zlib
try:
    from curl_cffi import requests as cffi_requests      # solo para iGPSPORT
except ImportError:
    cffi_requests = None
from datetime import datetime, timedelta, timezone
import base64
import mimetypes
import shutil
import unicodedata
import hashlib
import importlib
from zoneinfo import ZoneInfo
import ipaddress
import secrets
import hmac
from hmac import compare_digest
import pathlib
import posixpath
import tempfile
from urllib.parse import parse_qs, unquote, urlparse

ROOT = os.path.dirname(os.path.abspath(__file__))
LIVE_PATH = os.path.join(ROOT, "live.json")
CARRERA_PATH = os.path.join(ROOT, "carrera.json")


def carrera():
    """Datos de la carrera (carrera.json): distancia, km mínimos para meta…
    Se lee cada vez (es pequeño) para poder cambiarlo sin reiniciar."""
    try:
        with open(CARRERA_PATH, encoding="utf-8-sig") as f:
            d = json.load(f)
            return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


def carrera_editable():
    """Como carrera(), pero None si el fichero existe y no se entiende: así
    nadie lo sobrescribe con un trozo y se pierden nombre, fecha y hora."""
    if not os.path.exists(CARRERA_PATH):
        return {}
    try:
        with open(CARRERA_PATH, encoding="utf-8-sig") as f:
            d = json.load(f)
        return d if isinstance(d, dict) else None
    except (OSError, ValueError):
        return None


def zona_carrera():
    try:
        return ZoneInfo(carrera().get("zona_horaria") or "Europe/Madrid")
    except Exception:
        return ZoneInfo("Europe/Madrid")


def km_minimos_meta():
    """Km hechos a partir de los cuales pasar cerca de meta cuenta como llegada
    (la salida suele estar junto a la meta). Por defecto, el 80 % de la ruta."""
    c = carrera()
    return c.get("km_minimos_meta") or 0.8 * (c.get("distancia_km") or 100)
# ⚠️ NUNCA poner la clave de verdad aquí: este fichero estaba servido por la
# propia web (http://.../server.py devolvía 200) y cualquiera podía leerla.
# Ahora la clave llega solo por el entorno (systemd) y, además, el servidor no
# entrega ficheros que no sean los de la web (ver EXTENSIONES_PUBLICAS).
# Panel: usuario y HASH de la clave (scrypt), nunca la clave en claro. Se
# generan con:  python3 server.py --hash-clave
ADMIN_USER = os.environ.get("ADMIN_USER", "")
ADMIN_HASH = os.environ.get("ADMIN_HASH", "")


def _scrypt(clave, sal):
    return hashlib.scrypt(clave.encode(), salt=sal, n=2 ** 14, r=8, p=1, dklen=32).hex()


if sys.argv[1:2] == ["--hash-clave"]:
    import getpass
    _sal = os.urandom(16)
    print(f"ADMIN_HASH=scrypt:{_sal.hex()}:{_scrypt(getpass.getpass('Clave nueva: '), _sal)}")
    sys.exit(0)


# ⚠️ Cada scrypt usa ~16 MB: sin tope, cientos de intentos a la vez dejaban a
# la Pi sin memoria. Como mucho dos a la vez; el resto espera o se rechaza.
_scrypt_sem = threading.BoundedSemaphore(2)


# Freno GLOBAL a la clave del panel: el de por IP no para a quien prueba desde cien IP.
# Más de FALLOS_GLOBALES fallos en una hora y no se comprueba ninguna clave más hasta que
# baje (quien ya tiene sesión sigue entrando: la sesión no pasa por aquí).
FALLOS_GLOBALES = 60
_fallos_admin = []                       # momentos de los fallos de la última hora
_fallos_admin_lock = threading.Lock()


def _admin_frenado():
    with _fallos_admin_lock:
        ahora = time.time()
        _fallos_admin[:] = [t for t in _fallos_admin if ahora - t < 3600]
        return len(_fallos_admin) >= FALLOS_GLOBALES


def credenciales_ok(usuario, clave, conocido=False):
    """conocido: el navegador ya entró antes con la clave buena (cookie disp). A ese no le afecta el freno global:
    si no, cualquiera que fallase 60 claves a propósito dejaba al dueño fuera de su panel durante una hora.
    True/False si la clave es buena o mala; None si ahora no se puede comprobar
    (Pi ocupada o freno global): el que llama contesta 503 y NO lo cuenta como fallo,
    para que una avalancha de intentos no haga pasar por mala la clave del dueño."""
    if not (ADMIN_USER and ADMIN_HASH):
        return False
    try:
        tipo, sal, esperado = ADMIN_HASH.split(":")
        sal = bytes.fromhex(sal)
    except ValueError:
        return False
    if not conocido and _admin_frenado():
        return None
    if not _scrypt_sem.acquire(timeout=3):
        return None
    try:
        calculado = _scrypt(str(clave), sal)
    finally:
        _scrypt_sem.release()
    # en bytes: compare_digest con texto no ASCII ("ñ") lanzaba una excepción.
    # Las dos comparaciones siempre, en tiempo constante.
    ok = (compare_digest(str(usuario).encode(), ADMIN_USER.encode())
          & compare_digest(calculado.encode(), esperado.encode())) and tipo == "scrypt"
    if not ok and not conocido:
        _fallo_global()
    return bool(ok)


def _fallo_global():
    with _fallos_admin_lock:
        _fallos_admin.append(time.time())


# --- fotos subidas: PNG reconstruido, sin nada escondido -----------------------
# Antes bastaba con que empezara como un PNG: detrás podía ir cualquier cosa (un
# ejecutable, una página web, la posición GPS de la foto en un trozo eXIf) y se
# servía desde nuestro dominio. Ahora se desmonta, se comprueba trozo a trozo y se
# vuelve a montar solo con la imagen: lo que no sea imagen no sobrevive.
_PNG_FIRMA = b"\x89PNG\r\n\x1a\n"
_PNG_CANALES = {0: 1, 2: 3, 3: 1, 4: 2, 6: 4}


def _trozo_png(tipo, datos):
    return len(datos).to_bytes(4, "big") + tipo + datos + (zlib.crc32(tipo + datos) & 0xFFFFFFFF).to_bytes(4, "big")


def png_limpio(datos, max_lado):
    """El PNG reconstruido (IHDR, PLTE, tRNS, IDAT recomprimido, IEND) o None si no es un PNG sano."""
    if not datos.startswith(_PNG_FIRMA):
        return None
    pos, trozos = len(_PNG_FIRMA), []
    while pos + 12 <= len(datos):
        largo = int.from_bytes(datos[pos:pos + 4], "big")
        tipo, cuerpo = datos[pos + 4:pos + 8], datos[pos + 8:pos + 8 + largo]
        if len(cuerpo) != largo or pos + 12 + largo > len(datos):
            return None
        crc = int.from_bytes(datos[pos + 8 + largo:pos + 12 + largo], "big")
        if crc != zlib.crc32(tipo + cuerpo) & 0xFFFFFFFF:
            return None
        trozos.append((tipo, cuerpo))
        pos += 12 + largo
        if tipo == b"IEND":
            break                                  # lo que venga detrás de IEND se tira
    if not trozos or trozos[0][0] != b"IHDR" or trozos[-1][0] != b"IEND" or len(trozos[0][1]) != 13:
        return None
    ihdr = trozos[0][1]
    ancho, alto = int.from_bytes(ihdr[0:4], "big"), int.from_bytes(ihdr[4:8], "big")
    bits, color, entrelazado = ihdr[8], ihdr[9], ihdr[12]
    if not (0 < ancho <= max_lado and 0 < alto <= max_lado) or color not in _PNG_CANALES \
            or bits not in (1, 2, 4, 8, 16) or ihdr[10] or ihdr[11] or entrelazado:
        return None                                # el navegador nunca manda PNG entrelazado
    if any(t[:1].isupper() and t not in (b"IHDR", b"PLTE", b"IDAT", b"IEND") for t, _ in trozos):
        return None                                # trozo crítico desconocido: no es un PNG normal
    esperado = alto * (1 + (ancho * _PNG_CANALES[color] * bits + 7) // 8)
    d = zlib.decompressobj()
    try:
        crudo = d.decompress(b"".join(c for t, c in trozos if t == b"IDAT"), esperado + 1)
    except zlib.error:
        return None
    if len(crudo) != esperado or not d.eof or d.unused_data or d.unconsumed_tail:
        return None                                # datos de más dentro o detrás de la imagen
    salida = [_PNG_FIRMA, _trozo_png(b"IHDR", ihdr)]
    salida += [_trozo_png(t, c) for t, c in trozos if t in (b"PLTE", b"tRNS")]
    salida += [_trozo_png(b"IDAT", zlib.compress(crudo, 9)), _trozo_png(b"IEND", b"")]
    return b"".join(salida)
PORT = int(sys.argv[1]) if len(sys.argv) > 1 else 8710
BIND_HOST = os.environ.get("BIND_HOST", "0.0.0.0")
# Preguntar cada 8 s eran 5 400 peticiones en las 12 h de carrera a una API de
# iGPSPORT que no es pública: demasiado para que no se fijen en nosotros. El
# ciclocomputador sube por el móvil cada pocos segundos, así que con 15 s no se pierde
# nada útil. Ante errores se espera cada vez más (hasta 5 min) en vez de
# insistir, que es lo que de verdad hace que te corten.
POLL_SECONDS = 15
ESPERA_MAXIMA = 300

live_lock = threading.Lock()
poller = {"thread": None, "stop": None, "url": None}

# --- freno a la fuerza bruta contra el panel admin -------------------------
# La web es pública el día de la carrera: sin esto, cualquiera puede probar
# claves a mil por hora. A partir del 5º fallo desde la misma IP, cada intento
# espera; a los 10, medio minuto. Un acierto lo borra todo.
intentos_lock = threading.Lock()
intentos = {}   # ip -> [fallos, momento_del_ultimo_fallo]
# los intentos castigados pasan de uno en uno: con 50 a la vez, cada uno
# esperaba su segundo en paralelo y el freno no frenaba nada
castigo_lock = threading.Lock()


def _clave_ip(ip):
    """Quien tiene IPv6 tiene un /64 entero: se cuenta por red, no por dirección."""
    try:
        if ipaddress.ip_address(ip).version == 6:
            return str(ipaddress.ip_network(f"{ip}/64", strict=False).network_address)
    except ValueError:
        pass
    return ip


def segundos_de_castigo(ip, tope=10):
    with intentos_lock:
        fallos, ultimo = intentos.get(ip, (0, 0))
    if fallos < 5:
        return 0
    # del 5º al 9º fallo, frenazo; desde el 10º, 15 min bloqueada esa IP
    castigo = 5 if fallos < tope else 900
    restante = castigo - (time.time() - ultimo)
    return int(restante) + 1 if restante > 0 else 0


def fallo_de(ip):
    with intentos_lock:
        if len(intentos) > 2000:                       # rotar IPs no puede llenar la memoria
            viejas = [k for k, v in intentos.items() if time.time() - v[1] > 3600]
            for k in viejas:
                del intentos[k]
        fallos, ultimo = intentos.get(ip, (0, 0))
        # se olvida uno cada 15 min (lo mismo que dura el bloqueo): antes, diez de la semana pasada dejaban a esa IP a un intento cada 15 min
        intentos[ip] = (max(0, fallos - int((time.time() - ultimo) // 900)) + 1, time.time())


def acierto_de(ip):
    with intentos_lock:
        intentos.pop(ip, None)

# --- live.json público -------------------------------------------------------
# ⚠️ live.json guarda TODO el estado (enlace de iGPSPORT, batería del móvil,
# avisos, contadores internos). Al público solo va lo que pinta la web.
CAMPOS_PUBLICOS = ("status_label", "started_at", "finished_at", "data_at", "updated", "lat", "lon",
                   "dist_km", "elapsed", "speed_kmh", "speed_kmh_avg", "hr", "hr_avg", "hr_at",
                   "cadence", "cadence_avg", "igpsport_at", "fuente_posicion", "km_t")


def km_es(v):
    """12.3 → «12,3» y 21.0 → «21»."""
    return f"{round(float(v), 1):g}".replace(".", ",")


def live_publico():
    d = read_live()
    p = {k: d[k] for k in CAMPOS_PUBLICOS if k in d}
    p["en_seguimiento"] = bool(d.get("livetrack_url"))
    p["en_marcha"] = corriendo_ahora(d)         # con su límite de horas de verdad: cada página se inventaba el suyo
    if not d.get("started_at") or (hace_segundos(d["started_at"]) > 0 and not d.get("finished_at") and not p["en_marcha"]):
        # sin empezar, o pasado el límite sin cerrarla (se seguiría viendo dónde está al día siguiente)
        p["lat"] = p["lon"] = None
    elif p.get("lat") is not None and p.get("lon") is not None:
        # puesta en marcha antes de la hora (desde 1 h antes): hasta la salida solo se ve si ya está en ella, no en casa ni en el coche
        try:
            if datetime.fromisoformat(d["started_at"]) > datetime.now(timezone.utc) \
                    and km_entre((p["lat"], p["lon"]), puntos_de_la_ruta()[0]) > 0.8:
                p["lat"] = p["lon"] = None
        except (OSError, ValueError, KeyError, IndexError, TypeError):
            p["lat"] = p["lon"] = None
    # lejos del recorrido ya no va en carrera (se fue a casa sin pulsar «Finalizar»): su sitio no se publica, igual que en /d/
    if p.get("lat") is not None and p.get("lon") is not None:
        dm, ruta = herramienta("directos"), ruta_aclarada()
        if ruta and min(km_entre((p["lat"], p["lon"]), x) for x in ruta) > dm.LEJOS_KM:
            p["lat"] = p["lon"] = None
            p["lejos"] = True
    # su km sobre el trazado (sin zigzag del GPS ni la vuelta a casa): cada página lo calculaba por su cuenta y, en un circuito, al
    # calentar trotando arriba y abajo de la salida se creía en el último km
    tz = trazado() if d.get("ruta_km") and d.get("started_at") else None
    if tz:
        p["km_ruta"] = round(tz[1][-1] * tz[2] if d.get("finished_at") else d["ruta_km"][0] * tz[2], 2)
    # carrera.json "ocultar_m": si la salida o la meta son en casa, la posición
    # no se publica a menos de esos metros de ellas
    ocultar = carrera().get("ocultar_m") or 0
    if ocultar and p.get("lat") is not None and p.get("lon") is not None:
        try:
            ruta = puntos_de_la_ruta()
            cerca = min(km_entre((p["lat"], p["lon"]), ruta[0]), km_entre((p["lat"], p["lon"]), ruta[-1]))
            if cerca * 1000 < ocultar:
                p["lat"] = p["lon"] = None
                if not d.get("finished_at"):          # ni el km: con la ruta a la vista, «va por el km 0,3» es el sitio exacto
                    p["dist_km"] = None
                    if tz:
                        p["km_ruta"] = p["dist_km"] = round(herramienta("directos").km_tapado(tz[0], tz[1], d["ruta_km"][0], ocultar) * tz[2], 2)
        except Exception:
            p["lat"] = p["lon"] = None        # sin poder comprobarlo, mejor no publicarla
    return p


# --- archivo de carreras ---------------------------------------------------
# Cada carrera terminada se guarda en carreras/<AAAA-nombre>/ con sus datos
# (carrera.json, ruta, perfil, avituallamientos, resultado, avatar) y se ve en
# /<AAAA-nombre>/ con la misma web en modo resultado. Índice en /carreras/.
ARCHIVO_DIR = os.path.join(ROOT, "carreras")
mimetypes.add_type("application/geo+json", ".geojson")
mimetypes.add_type("application/manifest+json", ".webmanifest")
mimetypes.add_type("font/woff2", ".woff2")
SLUG_RE = re.compile(r"^/(\d{4}-[a-z0-9-]{1,60})(/.*)?$")
FICHEROS_CARRERA = ("carrera.json", "route.geojson", "elevation.json", "aid_stations.json", "rider.png", "avisos.json")


def nombre_fichero(texto):
    """«Subida a la Peña» → «subida-a-la-pena» (quitando solo lo raro salía «subida-a-la-pe-a»)."""
    return re.sub(r"[^a-z0-9]+", "-", unicodedata.normalize("NFKD", str(texto)).encode("ascii", "ignore").decode().lower()).strip("-")


def slug_de(c):
    if c.get("slug"):
        return str(c["slug"])
    base = nombre_fichero(c.get("lugar") or c.get("nombre") or "carrera")[:40]
    return f"{(c.get('fecha') or time.strftime('%Y'))[:4]}-{base or 'carrera'}"


def _hm(s):
    """«2h 06m», «53m»; vacío si no hay tiempo."""
    h, m = divmod(int(s or 0) // 60, 60)
    return (f"{h}h {m:02d}m" if h else f"{m}m") if s else ""


def carreras_archivadas():
    """[(slug, carrera, resultado)] de la más reciente a la más antigua."""
    salida = []
    try:
        nombres = os.listdir(ARCHIVO_DIR)
    except OSError:
        return salida
    for slug in nombres:
        d = os.path.join(ARCHIVO_DIR, slug)
        if not SLUG_RE.match("/" + slug) or not os.path.isdir(d):
            continue
        datos = []
        for n in ("carrera.json", "resultado.json"):
            try:
                with open(os.path.join(d, n), encoding="utf-8") as f:
                    v = json.load(f)
                # «null», una lista o una fecha numérica tumbaban el índice y la portada
                datos.append(v if isinstance(v, dict) else {})
            except (OSError, ValueError):
                datos.append({})
        salida.append((slug, datos[0], datos[1]))
    return sorted(salida, key=lambda x: str(x[1].get("fecha") or x[0]), reverse=True)


def ya_archivada(c):
    """¿Esta carrera ya está en el archivo? La dirección es año y lugar: sin mirar la fecha, la segunda carrera del año en el
    mismo sitio se daba por archivada (no salía en el panel ni en la portada, y no se podía archivar)."""
    s = slug_de(c)
    return any(a.get("fecha") == c.get("fecha") and re.fullmatch(re.escape(s) + r"(-\d+)?", slug) for slug, a, _ in carreras_archivadas())


def dia_del_resultado():
    """El día de la carrera a la que pertenece resultado.json, o None."""
    return str((leer_json("resultado.json") or {}).get("salida") or "")[:10] or None


def cerrar_la_anterior(fecha):
    """Los datos pasan a ser los de otra carrera (otro día): si la anterior terminó y se quedó sin archivar, la nueva salía «recién
    terminada» con su tiempo. Su resultado se aparta, no se borra. True si hay que dejar el directo a cero."""
    if dia_del_resultado() not in (None, fecha):
        os.replace(os.path.join(ROOT, "resultado.json"), os.path.join(ROOT, f".resultado-{int(time.time())}.json"))
    live = read_live()
    try:
        return bool(live.get("finished_at")) and datetime.fromisoformat(live["started_at"]).astimezone(zona_carrera()).date().isoformat() != fecha
    except (KeyError, TypeError, ValueError):
        return False


# días que se guardan las posiciones de los corredores tras la carrera (su nombre, tiempo y parciales se quedan)
DIAS_PUNTOS = max(1, int(os.environ.get("SIGUEME_DIAS_PUNTOS") or 90))


def purgar_invitados():
    """Borra a los invitados caducados y, de las carreras en directo, los datos de quien ya no existe (se queda el recorrido)."""
    inv = invitados_mod()
    inv.purgar(ROOT)
    todos = inv._usuarios_seguro(ROOT)
    dm = herramienta("directos")
    if todos is not None:                              # lista ilegible: no se toca nada
        dm.purgar_ausentes(ROOT, set(todos) | {inv.DUENO})
    dm.purgar_viejos(ROOT, DIAS_PUNTOS)
    herramienta("avisos_ruta").purgar(ROOT, herramienta("avisos_web"), dm.vigentes(ROOT) | {clave_gps()})
    # escrituras que se quedaron a medias (un apagón): copias parciales con los mismos datos, que nadie volvía a mirar
    for carpeta in (ROOT, os.path.join(ROOT, "directos"), os.path.join(ROOT, "invitados")):
        try:
            for n in os.listdir(carpeta):
                f = os.path.join(carpeta, n)
                if n.startswith(".") and n.endswith(".tmp") and os.path.isfile(f) and time.time() - os.path.getmtime(f) > 3600:
                    os.remove(f)
        except OSError:
            pass


def traza_svg(slug, puntos=None):
    """El recorrido archivado como dibujo pequeño (SVG en línea) para el
    índice. Vacío si no hay ruta o no se entiende."""
    try:
        if puntos is None:
            with open(os.path.join(ARCHIVO_DIR, slug, "route.geojson"), encoding="utf-8") as f:
                puntos = json.load(f)["features"][0]["geometry"]["coordinates"]
        pts = [(float(p[0]), float(p[1])) for p in puntos[::max(1, len(puntos) // 120)]]
        if len(pts) < 2:
            raise ValueError
        k = math.cos(math.radians(sum(p[1] for p in pts) / len(pts)))
        xs = [p[0] * k for p in pts]; ys = [-p[1] for p in pts]
        lado = max(max(xs) - min(xs), max(ys) - min(ys)) or 1
        d = "M" + " L".join(f"{(x - min(xs)) / lado * 88 + 6 + (88 - (max(xs) - min(xs)) / lado * 88) / 2:.1f},"
                            f"{(y - min(ys)) / lado * 88 + 6 + (88 - (max(ys) - min(ys)) / lado * 88) / 2:.1f}"
                            for x, y in zip(xs, ys))
        return (f'<svg class="indice-traza" viewBox="0 0 100 100" aria-hidden="true"><path d="{d}" fill="none" '
                'stroke="currentColor" stroke-width="3" stroke-linejoin="round" stroke-linecap="round"/></svg>')
    except (OSError, ValueError, KeyError, IndexError, TypeError):
        pass
    return '<span class="indice-traza" aria-hidden="true"></span>'      # el hueco, para que la fila no se descoloque


def traza_puntos(slug, n=80, fichero=None):
    """El recorrido archivado (o el de `fichero`), ~n puntos [lon, lat], para el dibujo de la portada. Vacío si no hay ruta."""
    try:
        with open(fichero or os.path.join(ARCHIVO_DIR, slug, "route.geojson"), encoding="utf-8") as f:
            pts = json.load(f)["features"][0]["geometry"]["coordinates"]
        return [[round(float(p[0]), 4), round(float(p[1]), 4)] for p in pts[:-1:max(1, len(pts) // n)] + pts[-1:]]
    except (OSError, ValueError, KeyError, IndexError, TypeError):
        return []



# --- preparar la carrera desde el panel ------------------------------------
# GPX → ruta y perfil, datos de la carrera, avituallamientos y plan de avisos
# se hacen desde el panel (las mismas funciones que herramientas/*.py). El plan
# de avisos NO lo manda el servidor: lo baja la app del móvil antes de salir y
# lo lanza ella, sin cobertura (el móvil enseña la notificación y Mi Fitness la
# pasa a la pulsera).
AVISOS_PATH = os.path.join(ROOT, "avisos.json")
HERRAMIENTAS = os.path.join(ROOT, "herramientas")
MAX_GPX = 20_000_000          # bytes: un GPX de 100 km con 1 punto/s ronda 5 MB


_herr_lock = threading.Lock()
_herr_version = {}      # herramienta → fecha del fichero con el que se cargó


def herramienta(nombre):
    """Importa herramientas/<nombre>.py al usarla: si falta la carpeta, el
    servidor arranca igual y solo falla esa acción."""
    if HERRAMIENTAS not in sys.path:
        sys.path.insert(0, HERRAMIENTAS)
    # Se recarga SOLO cuando el fichero ha cambiado (al desplegar una herramienta nueva no hace falta reiniciar el servidor).
    # Antes se recargaba en CADA petición: al coincidir dos a la vez, el módulo se reiniciaba por debajo de la otra (índice de
    # corredores vacío un instante) y un móvil con identificador válido recibía «identificador incorrecto»; con decenas de
    # espectadores mirando una carrera en directo pasaba casi siempre. Con el candado, nunca se recarga a la vez.
    with _herr_lock:
        modulo = importlib.import_module(nombre)
        try:
            version = os.path.getmtime(modulo.__file__)
        except (OSError, AttributeError, TypeError):
            version = None
        if _herr_version.get(nombre) != version:
            modulo = importlib.reload(modulo)
            _herr_version[nombre] = version
        return modulo


def leer_json(nombre, defecto=None):
    try:
        with open(os.path.join(ROOT, nombre), encoding="utf-8-sig") as f:
            return json.load(f)
    except (OSError, ValueError):
        return defecto


datos_lock = threading.Lock()      # carrera.json, avisos.json, ruta…: un cambio cada vez


def escribir_json(nombre, datos):
    """Atómico, como live.json: o el fichero viejo entero o el nuevo entero.
    Temporal con punto (no se sirve), .tmp (no se replica) y nombre único."""
    destino = os.path.join(ROOT, nombre)
    fd, tmp = tempfile.mkstemp(dir=os.path.dirname(destino), prefix="." + os.path.basename(nombre) + ".", suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(datos, f, ensure_ascii=False, indent=1)
            f.flush()
            os.fsync(f.fileno())
        herramienta("directos").reemplazar(tmp, destino)
    except BaseException:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise


def plan_avisos():
    return leer_json("avisos.json")


def generar_plan(antes=None, cada=None, forzar=False):
    """Rehace avisos.json con el perfil, los avituallamientos y el D+ oficial.
    forzar (botón «Rehacer el plan»): con estos ajustes y textos automáticos.
    Si no: los ajustes del plan anterior, y se respetan los textos cambiados y
    los avisos quitados a mano (si siguen en el mismo km).
    Sin perfil escribe un plan vacío (nunca el de la carrera anterior) y devuelve None."""
    perfil = (leer_json("elevation.json") or {}).get("profile") or []
    viejo = plan_avisos() or {}
    if len(perfil) < 10:
        escribir_json("avisos.json", {"avisos": [], "subidas": [], "restante": [], "sin_perfil": True})
        return None
    if not forzar:
        antes = viejo.get("antes_km", 0.3)
        cada = viejo.get("cada_fijo")                                 # None = según la distancia
    plan = herramienta("plan_avisos").calcular(
        perfil, leer_json("aid_stations.json") or [], carrera().get("desnivel_m"), antes or 0.3, cada)
    plan["cada_fijo"] = cada
    if not forzar:
        cerca = lambda a, b: a.get("tipo") == b.get("tipo") and abs(a.get("km", -9) - b.get("km", 9)) < 0.05
        editados = [a for a in viejo.get("avisos", []) if a.get("editado")]
        quitados = [q for q in viejo.get("quitados", []) if isinstance(q, dict)]
        nuevos = []
        for a in plan["avisos"]:
            if any(cerca(a, q) for q in quitados):
                continue
            mio = next((e for e in editados if cerca(a, e)), None)
            nuevos.append(dict(a, texto=mio["texto"], editado=True) if mio else a)
        plan["avisos"], plan["quitados"] = nuevos, quitados
    mezclar_propios(plan, viejo.get("propios", []))
    escribir_json("avisos.json", plan)
    return plan


def mezclar_propios(plan, propios):
    """Los avisos puestos a mano en un km («CRUCE PELIGROSO»): van dentro del plan, en su sitio, y se guardan aparte
    para que rehacer el plan no los borre. Ids seguidos de nuevo (la app y el panel los usan)."""
    plan["propios"] = propios
    avisos = [a for a in plan.get("avisos", []) if a.get("tipo") != "propio"]
    avisos += [{"km": p["km"], "tipo": "propio", "texto": p["texto"], "valido_hasta": round(p["km"] + 0.3, 2), "prio": 0} for p in propios]
    avisos.sort(key=lambda a: (a["km"], a.get("prio", 9)))
    for n, a in enumerate(avisos):
        a["id"] = n + 1
    plan["avisos"] = avisos
    return plan


def limpiar_propios(lista):
    """Avisos propios del panel: como mucho 50, km dentro de la ruta y texto de como mucho 120 letras."""
    if not isinstance(lista, list) or len(lista) > 50:
        return None, "como mucho 50 avisos propios"
    total = float(carrera().get("distancia_km") or 2000)
    limpio = []
    for p in lista:
        try:
            km = float(str(p.get("km")).replace(",", "."))
            texto = _texto(p.get("texto"), 120)
        except (TypeError, ValueError, AttributeError):
            km, texto = -1, ""
        if not texto or not 0 <= km <= total:
            return None, f"cada aviso propio necesita texto y un km entre 0 y {km_es(total)}"
        limpio.append({"km": round(km, 2), "texto": texto})
    return sorted(limpio, key=lambda p: p["km"]), None


def _texto(valor, largo):
    return re.sub(r"[\x00-\x1f\x7f]", "", str(valor or "")).strip()[:largo]


def _numero_en(valor, minimo, maximo):
    """Número dentro de [minimo, maximo], None si viene vacío; ValueError si no vale."""
    if valor is None or valor == "":
        return None
    n = float(valor)
    if not (minimo <= n <= maximo):          # también descarta NaN
        raise ValueError
    return n


def limpiar_carrera(d):
    """Valida lo que manda el formulario del panel. Devuelve (carrera, error)."""
    base = carrera_editable()
    if base is None:
        return None, "carrera.json no se puede leer: arréglalo a mano antes de guardar"
    c = dict(base)
    try:
        for k, largo in (("nombre", 80), ("lugar", 80), ("modalidad", 40)):
            if k in d:
                c[k] = _texto(d[k], largo)
        if "fecha" in d:
            c["fecha"] = _texto(d["fecha"], 10)
            if c["fecha"]:
                c["fecha"] = datetime.strptime(c["fecha"], "%Y-%m-%d").date().isoformat()
        if "hora_salida" in d:
            c["hora_salida"] = _texto(d["hora_salida"], 5)
            if c["hora_salida"] and not re.fullmatch(r"([01]\d|2[0-3]):[0-5]\d", c["hora_salida"]):
                return None, "hora de salida no válida (HH:MM)"
        if "zona_horaria" in d:
            c["zona_horaria"] = _texto(d["zona_horaria"], 40) or "Europe/Madrid"
            ZoneInfo(c["zona_horaria"])
        for k, lo, hi in (("limite_h", 0.5, 200), ("distancia_km", 0.1, 2000), ("desnivel_m", 0, 50000),
                          ("km_minimos_meta", 0, 2000), ("ocultar_m", 0, 5000)):
            if k in d:
                c[k] = _numero_en(d[k], lo, hi)
                if c[k] is not None and k in ("desnivel_m", "ocultar_m"):
                    c[k] = int(c[k])
        if "modo_offline" in d:
            c["modo_offline"] = True if d["modo_offline"] is True else None      # None: se quita (por defecto, desactivado)
        if "slug" in d:
            c["slug"] = _texto(d["slug"], 65).lower()
            if c["slug"] and not re.fullmatch(r"\d{4}-[a-z0-9-]{1,60}", c["slug"]):
                return None, "dirección del archivo no válida: año-nombre, p. ej. 2027-mi-trail"
        if isinstance(d.get("corredor"), dict):
            c["corredor"] = {k: _texto(d["corredor"].get(k), n) for k, n in
                             (("nombre", 60), ("dorsal", 12), ("club", 60), ("categoria", 40))
                             if _texto(d["corredor"].get(k), n)}
        if isinstance(d.get("bici"), dict):
            piezas = d["bici"].get("piezas") or {}
            if not isinstance(piezas, dict) or len(piezas) > 30:
                return None, "piezas de la bici no válidas"
            c["bici"] = {"modelo": _texto(d["bici"].get("modelo"), 80),
                         "piezas": {_texto(k, 30): _texto(v, 60) for k, v in piezas.items() if _texto(k, 30)}}
            if not c["bici"]["modelo"] and not c["bici"]["piezas"]:
                c["bici"] = None
    except (TypeError, ValueError, KeyError, AttributeError):
        return None, "algún dato no es válido (revisa fecha, números y zona horaria)"
    except Exception:                       # ZoneInfoNotFoundError y compañía
        return None, "zona horaria desconocida (p. ej. Europe/Madrid)"
    c = {k: v for k, v in c.items() if v is not None and v != ""}
    if c.get("km_minimos_meta") and c.get("distancia_km") and c["km_minimos_meta"] >= c["distancia_km"]:
        return None, "los km mínimos para dar meta tienen que ser menos que la distancia (vacío = el 80 %)"
    if not c.get("nombre"):
        return None, "falta el nombre de la carrera"
    return c, None


def corregir_archivada(d):
    """Nombre, lugar, desnivel oficial y avituallamientos de una carrera ya terminada. ValueError con lo que no vale."""
    slug = str(d.get("slug") or "")
    c, r = next(((c, r) for s, c, r in carreras_archivadas() if s == slug), ({}, {}))
    if not c:
        raise ValueError("esa carrera no existe")
    nombre = _texto(d.get("nombre"), 80)
    if not nombre:
        raise ValueError("falta el nombre de la carrera")
    try:
        desnivel = _numero_en(d.get("desnivel_m"), 0, 50000)
    except (TypeError, ValueError):
        raise ValueError("el desnivel tiene que ser un número entre 0 y 50000")
    carpeta = "carreras/" + slug + "/"
    geo = leer_json(carpeta + "route.geojson") or {}
    try:
        total = float(geo["features"][0]["properties"]["distance_km"])
    except (KeyError, IndexError, TypeError, ValueError):
        total = float(c.get("distancia_km") or r.get("distancia_km") or 2000)
    avit, error = limpiar_avituallamientos(d.get("avituallamientos"), total)      # km de la ruta: no siempre es la distancia que se corrió
    if error:
        raise ValueError(error)
    antes = leer_json(carpeta + "aid_stations.json") or []
    nueva = {k: v for k, v in dict(c, nombre=nombre, lugar=_texto(d.get("lugar"), 80), desnivel_m=None if desnivel is None else int(desnivel)).items()
             if v not in (None, "")}
    if avit != antes and r:
        try:
            r = dict(r, pasos=herramienta("generar_resultado").repasar(r, geo, antes, avit))
        except (KeyError, IndexError, TypeError, ValueError):      # sin ruta o sin traza que se entienda: los pasos, como estaban
            pass
        else:
            escribir_json(carpeta + "resultado.json", r)
    escribir_json(carpeta + "aid_stations.json", avit)
    escribir_json(carpeta + "carrera.json", nueva)
    return {"carrera": nueva, "avituallamientos": avit, "pasos": r.get("pasos") or []}


def limpiar_avituallamientos(lista, total=None):
    if not isinstance(lista, list) or len(lista) > 60:
        return None, "lista de avituallamientos no válida"
    total = total or carrera().get("distancia_km") or 2000
    salida = []
    try:
        for a in lista:
            nombre, km = _texto(a.get("name"), 40), _numero_en(a.get("km"), 0, total + 1)
            if not nombre or km is None:
                raise ValueError
            fila = {"name": nombre, "km": round(km, 2)}
            for marca in ("principal", "taller"):
                if a.get(marca):
                    fila[marca] = True
            salida.append(fila)
    except (AttributeError, TypeError, ValueError):
        return None, f"cada avituallamiento necesita nombre y km (entre 0 y {km_es(total)})"
    return sorted(salida, key=lambda a: a["km"]), None


def densificar(coords, paso_km=0.1, tope=40000):
    return herramienta("directos").densificar(coords, paso_km, tope)


def reescalar_ruta(nueva):
    """La ruta y el perfil llevan los km OFICIALES con los que se prepararon: si se cambian en el panel, se
    reescalan. Devuelve True si cambió algo."""
    ruta = leer_json("route.geojson") or {}
    elev = leer_json("elevation.json") or {}
    try:
        props = ruta["features"][0]["properties"]
    except (KeyError, IndexError, TypeError):
        return False
    vieja = props.get("distance_km") or elev.get("distance_km")
    if not vieja or not nueva or abs(nueva - vieja) < 0.005:
        return False
    f = nueva / vieja
    if not 0.5 < f < 2:
        return False
    props["distance_km"] = round(nueva, 2)
    escribir_json("route.geojson", ruta)
    if elev.get("profile"):
        for p in elev["profile"]:
            p["d"] = round(p["d"] * f, 2)
        elev["distance_km"] = round(nueva, 2)
        escribir_json("elevation.json", elev)
    return True


def plan_para_la_app():
    """Todo lo que la app del móvil baja antes de salir para funcionar sin
    cobertura: carrera, ruta, perfil, avituallamientos y avisos."""
    ruta = leer_json("route.geojson") or {}
    try:
        coords = ruta["features"][0]["geometry"]["coordinates"]
    except (KeyError, IndexError, TypeError):
        coords = []
    plan = plan_avisos() or {}
    return {"carrera": carrera(), "ruta": densificar(coords),
            "perfil": [[p["d"], p["ele"]] for p in (leer_json("elevation.json") or {}).get("profile", [])],
            "avituallamientos": leer_json("aid_stations.json") or [],
            "avisos": plan.get("avisos", []), "subidas": plan.get("subidas", []),
            "restante": plan.get("restante", []), "generado": plan.get("generado")}


def preparacion():
    """Lista de comprobación de la carrera para el panel."""
    c, plan = carrera(), plan_avisos()
    ruta = leer_json("route.geojson") or {}
    avit = leer_json("aid_stations.json") or []
    try:
        props = ruta["features"][0]["properties"]
    except (KeyError, IndexError, TypeError):
        props = {}
    live = read_live()
    return {"archivada": ya_archivada(c),
            "nombre": c.get("nombre"), "fecha": c.get("fecha"), "hora_salida": c.get("hora_salida"),
            "distancia_km": c.get("distancia_km"), "ruta_km": props.get("distance_km"),
            "sin_altitud": bool(props) and len((leer_json("elevation.json") or {}).get("profile") or []) < 10,
            "avituallamientos": len(avit), "avisos": len((plan or {}).get("avisos", [])),
            "subidas": len((plan or {}).get("subidas", [])), "id_largo": len(clave_gps()) >= 30,
            "resultado_pendiente": os.path.exists(os.path.join(ROOT, "resultado.json")),
            "app_at": live.get("app_at"), "gps_t": live.get("gps_t"),
            "salida_ts": salida_oficial().timestamp() if salida_oficial() else None, "en_marcha": corriendo_ahora(live),
            "bici": bool(c.get("bici") or re.search(r"\b(btt|mtb|bici|ciclis)", str(c.get("nombre") or ""), re.I))}


def nombre_sitio(host):
    """El nombre de la web, del dominio: «odegaard12» para odegaard12.online; «Sígueme CC» si es una IP o localhost."""
    h = re.sub(r"^www\.", "", host.lower())
    if not h or h == "localhost" or re.fullmatch(r"[\d.]+|\[.*\]", h):
        return "Sígueme CC"
    return h.split(".")[0]


def salida_oficial():
    """El instante oficial de salida de la carrera preparada (fecha y hora de carrera.json), o None."""
    c = carrera()
    try:
        return datetime.fromisoformat(f"{c['fecha']}T{c['hora_salida']}").replace(tzinfo=zona_carrera())
    except (KeyError, ValueError, TypeError):
        return None


def sigue_su_dia(oficial):
    """De 6 h antes de la salida hasta 20 h después o lo que dure su límite: a las 22 h de un ultra seguía siendo la misma carrera."""
    return oficial is not None and timedelta(hours=-6) <= datetime.now(timezone.utc) - oficial < timedelta(hours=max(20.0, float(carrera().get("limite_h") or 0)))


def espera_senal(oficial):
    """Salió hace menos de 6 h: aunque pase la medianoche sin llegar señal, sigue siendo la carrera de ahora."""
    return oficial is not None and timedelta(0) <= datetime.now(timezone.utc) - oficial < timedelta(hours=6)


def corriendo_ahora(live):
    """¿Está corriendo de verdad? Con la salida ya dada (el GPS la pone en marcha hasta 1 h antes, con la hora oficial), sin
    meta y dentro del límite: una carrera que se quedó sin cerrar no puede anunciarse «en directo» para siempre."""
    if not live.get("started_at") or live.get("finished_at"):
        return False
    try:
        va = (datetime.now(timezone.utc) - datetime.fromisoformat(live["started_at"])).total_seconds()
        return 0 <= va < 3600 * max(12.0, float(carrera().get("limite_h") or 0))
    except (ValueError, TypeError):
        return False


def directo_ahora():
    """¿La portada es la carrera? En marcha, o preparada para hoy (o ya pasada y sin archivar).
    Con una carrera para otro día, la portada es la de las rutas (con la carrera como «próxima»)."""
    d = read_live()
    if d.get("started_at") or d.get("livetrack_url"):
        return True
    fecha = carrera().get("fecha") or ""
    try:
        hoy = datetime.now(zona_carrera()).date().isoformat()
        return bool(fecha) and fecha <= hoy and not ya_archivada(carrera())
    except Exception:
        return False


def hay_carrera_en_marcha():
    """En marcha, o preparada para hoy o más adelante: la portada es esa carrera
    (antes, quien entraba a las 08:00 iba al resultado de la anterior)."""
    d = read_live()
    if d.get("started_at") or d.get("livetrack_url"):
        return True
    fecha = carrera().get("fecha") or ""
    try:
        return fecha >= datetime.now(zona_carrera()).date().isoformat() and \
            not ya_archivada(carrera())
    except Exception:
        return False


_csp = {"mtime": None, "valor": ""}


def csp_web():
    """CSP de la web pública. Los dos <script> en línea de index.html van por
    su hash (sin 'unsafe-inline'); teselas de Esri (imagen) y AWS (relieve)."""
    ruta = os.path.join(ROOT, "index.html")
    try:
        mtime = os.path.getmtime(ruta)
        if mtime != _csp["mtime"]:
            with open(ruta, encoding="utf-8") as f:
                scripts = re.findall(r"<script>(.*?)</script>", f.read(), re.S)
            hashes = " ".join("'sha256-" + base64.b64encode(hashlib.sha256(x.encode()).digest()).decode() + "'"
                              for x in scripts)
            teselas = "https://server.arcgisonline.com https://s3.amazonaws.com"
            _csp.update(mtime=mtime, valor=(
                f"default-src 'self'; script-src 'self' {hashes}; style-src 'self' 'unsafe-inline'; "
                f"img-src 'self' data: blob: {teselas}; connect-src 'self' {teselas}; "
                "worker-src 'self' blob:; child-src blob:; frame-src 'self'; font-src 'self'; object-src 'none'; "
                "base-uri 'self'; form-action 'self'; frame-ancestors 'self'"))
    except OSError:
        pass
    return _csp["valor"]


# --- sesión del panel --------------------------------------------------------
# Antes el panel guardaba la CLAVE en el navegador (sessionStorage) y la mandaba
# en cada petición: cualquier script que corriera en la página podía leerla.
# Ahora la clave se manda una vez y el servidor devuelve una cookie HttpOnly
# (JavaScript no la ve) firmada con HMAC. Sin estado: vale en las dos Pis (las
# dos tienen la misma clave) y cambiar la clave invalida todas las sesiones.
SESION_HORAS = 12


EPOCA = ".sesiones_epoca"            # «Cerrar todas las sesiones» la cambia: todo lo firmado antes deja de valer


def _epoca():
    try:
        with open(os.path.join(ROOT, EPOCA), encoding="ascii") as f:
            return f.read().strip()
    except (OSError, ValueError):
        return ""


def cerrar_todas_las_sesiones():
    fd, tmp = tempfile.mkstemp(dir=ROOT, prefix=".epoca.", suffix=".tmp")
    with os.fdopen(fd, "w", encoding="ascii") as f:
        f.write(secrets.token_hex(16))
        f.flush()
        os.fsync(f.fileno())
    os.replace(tmp, os.path.join(ROOT, EPOCA))


def _firma(exp):
    clave = hashlib.sha256(b"sesion-panel\0" + ADMIN_HASH.encode() + _epoca().encode()).digest()
    return hmac.new(clave, str(exp).encode(), hashlib.sha256).hexdigest()


REVOCADAS = ".sesiones_revocadas"       # oculto (no se sirve); la réplica lo lleva a la otra Pi
_revocadas_cache = {"mtime": None, "datos": {}}


def _revocadas():
    """{nonce: caducidad} de las sesiones cerradas. Cacheado por fecha del fichero."""
    ruta = os.path.join(ROOT, REVOCADAS)
    try:
        m = os.path.getmtime(ruta)
    except OSError:
        return {}
    if m != _revocadas_cache["mtime"]:
        try:
            with open(ruta, encoding="utf-8") as f:
                d = json.load(f)
            _revocadas_cache.update(mtime=m, datos=d if isinstance(d, dict) else {})
        except (OSError, ValueError):
            _revocadas_cache.update(mtime=m, datos={})
    return _revocadas_cache["datos"]


def nueva_sesion(nonce=None):
    exp = int(time.time()) + SESION_HORAS * 3600
    nonce = nonce or secrets.token_hex(8)
    return f"{exp}.{nonce}.{_firma(f'{exp}.{nonce}')}"


def _partes_sesion(cabecera_cookie):
    """(exp, nonce|None, firma, mensaje_firmado) de la cookie adm, o None si no está o es ilegible."""
    for trozo in (cabecera_cookie or "").split(";"):
        nombre, _, valor = trozo.strip().partition("=")
        if nombre == "adm":
            p = valor.split(".")
            if len(p) == 2:                       # sesiones anteriores a v1.38 (sin identificador): valen hasta caducar
                exp, firma, nonce, msg = p[0], p[1], None, p[0]
            elif len(p) == 3:
                exp, nonce, firma = p
                msg = f"{exp}.{nonce}"
                if not (nonce.isascii() and nonce.isalnum() and len(nonce) <= 32):
                    return None
            else:
                return None
            if exp.isascii() and exp.isdigit() and len(exp) < 15:
                return int(exp), nonce, firma, msg
    return None


def sesion_valida(cabecera_cookie):
    if not ADMIN_HASH or not cabecera_cookie:
        return False
    p = _partes_sesion(cabecera_cookie)
    if not p:
        return False
    exp, nonce, firma, msg = p
    if exp <= time.time() or not compare_digest(firma.encode(), _firma(msg).encode()):
        return False
    return not (nonce and nonce in _revocadas())


revocadas_lock = threading.Lock()


def revocar_sesion(cabecera_cookie):
    """Cerrar sesión de verdad: la cookie robada o copiada deja de valer en las dos Pis."""
    fuera = {}
    p = _partes_sesion(cabecera_cookie)
    if p and p[1] and compare_digest(p[2].encode(), _firma(p[3]).encode()):
        fuera[p[1]] = p[0]
    i = _partes_invitado(cabecera_cookie)         # la de «Mis carreras» también: antes seguía valiendo 12 h tras salir
    if i:
        fuera[i[2]] = i[1]
    if not fuera:
        return
    ahora = time.time()
    with revocadas_lock:
        datos = {k: v for k, v in _revocadas().items() if isinstance(v, (int, float)) and v > ahora}
        datos.update(fuera)
        try:
            escribir_json(REVOCADAS, datos)
        except OSError:
            pass


# --- invitados: rutas para el reloj de un amigo ------------------------------
# Usuario + código que caduca (los crea el dueño en el panel). Sesión propia, en otra
# cookie (inv, solo para /api/invitado) y firmada con otra clave: la del panel no vale
# aquí ni al revés. Sin estado: vale en las dos Pis.
INV_SESION_HORAS = 12
_inv_mod = None


def invitados_mod():
    """herramientas/invitados.py, importado UNA vez (guarda un cerrojo: recargarlo lo rompería)."""
    global _inv_mod
    if _inv_mod is None:
        if HERRAMIENTAS not in sys.path:
            sys.path.insert(0, HERRAMIENTAS)
        _inv_mod = importlib.import_module("invitados")
    return _inv_mod


def _inv_huella(usuario):
    """Un trozo del hash del código del invitado (el dueño, fijo): cambia con un código nuevo o una cuenta nueva."""
    inv = invitados_mod()
    if usuario == inv.DUENO:
        return "dueno" + _epoca()
    return str((inv._registro(ROOT, usuario) or {}).get("hash", ""))[-16:]


def _inv_firma(usuario, exp, nonce):
    clave = hashlib.sha256(b"sesion-invitado\0" + ADMIN_HASH.encode()).digest()
    return hmac.new(clave, f"{usuario}.{exp}.{nonce}.{_inv_huella(usuario)}".encode(), hashlib.sha256).hexdigest()


def nueva_sesion_invitado(usuario, nonce=None):
    exp = int(time.time()) + INV_SESION_HORAS * 3600
    nonce = nonce or secrets.token_hex(8)
    return f"{usuario}.{exp}.{nonce}.{_inv_firma(usuario, exp, nonce)}"


def _partes_invitado(cabecera_cookie):
    """(usuario, exp, nonce) de la cookie inv si está bien firmada y no ha caducado ni se ha cerrado; si no, None."""
    for trozo in (cabecera_cookie or "").split(";"):
        nombre, _, valor = trozo.strip().partition("=")
        p = valor.split(".") if nombre == "inv" else ()
        if len(p) != 4:
            continue
        usuario, exp, nonce, firma = p
        if invitados_mod().USUARIO_RE.match(usuario) and exp.isascii() and exp.isdigit() and len(exp) < 15 \
                and nonce.isascii() and nonce.isalnum() and len(nonce) <= 32 and int(exp) > time.time() \
                and compare_digest(firma.encode(), _inv_firma(usuario, int(exp), nonce).encode()) \
                and nonce not in _revocadas():
            return usuario, int(exp), nonce
    return None


def invitado_de(cabecera_cookie):
    """El usuario de la cookie inv si está bien firmada, no ha caducado y el invitado sigue vigente."""
    if not ADMIN_HASH or not cabecera_cookie:
        return None
    inv = invitados_mod()
    if sesion_valida(cabecera_cookie):
        return inv.DUENO              # quien está dentro del panel es el dueño: entra directo a «Mis rutas»
    p = _partes_invitado(cabecera_cookie)
    return p[0] if p and inv.activo(ROOT, p[0]) else None


# --- acceso del dueño: equipo conocido, verificación en dos pasos y registro de accesos ---------------
DISP_DIAS = 180
ACCESO_MAL = "Usuario o clave incorrectos, o el acceso ha caducado"      # el mismo para todos: con dos textos se sabía cuál es el del dueño
DOS_PASOS = ".dos_pasos.json"          # {secreto, ultimo, reserva}: oculto (no se sirve) y solo legible por el servicio
ACCESOS = ".accesos.json"
_dos_pasos_nuevo = {}                  # secreto enseñado en el panel y aún sin confirmar
_acceso_lock = threading.Lock()


def _firma_disp(msg):
    clave = hashlib.sha256(b"dispositivo\0" + ADMIN_HASH.encode() + _epoca().encode()).digest()
    return hmac.new(clave, msg.encode(), hashlib.sha256).hexdigest()


def nuevo_dispositivo(recordar):
    """Cookie de equipo conocido. recordar: además, aquí no se vuelve a pedir el segundo paso."""
    msg = f"{int(time.time()) + DISP_DIAS * 86400}.{int(bool(recordar))}.{secrets.token_hex(8)}"
    return f"{msg}.{_firma_disp(msg)}"


def dispositivo_de(cabecera_cookie):
    """(conocido, recordado)"""
    for trozo in (cabecera_cookie or "").split(";"):
        nombre, _, valor = trozo.strip().partition("=")
        p = valor.split(".") if nombre == "disp" else ()
        if len(p) == 4 and p[0].isascii() and p[0].isdigit() and len(p[0]) < 15 and int(p[0]) > time.time() \
                and compare_digest(p[3].encode(), _firma_disp(".".join(p[:3])).encode()):
            return True, p[1] == "1"
    return False, False


def _codigo_totp(secreto, paso):
    """RFC 6238 (SHA-1, 30 s, 6 cifras): lo que entienden todas las apps de códigos."""
    h = hmac.new(base64.b32decode(secreto), paso.to_bytes(8, "big"), hashlib.sha1).digest()
    i = h[-1] & 15
    return f"{(int.from_bytes(h[i:i + 4], 'big') & 0x7FFFFFFF) % 1_000_000:06d}"


def _paso_totp(secreto, codigo, desde=-1):
    """El intervalo al que corresponde el código (el actual o los de al lado, por relojes desajustados); None si no vale."""
    ahora = int(time.time()) // 30
    for paso in (ahora, ahora - 1, ahora + 1):
        if paso > desde and compare_digest(_codigo_totp(secreto, paso).encode(), codigo.encode()):
            return paso
    return None


def dos_pasos_activo():
    return os.path.exists(os.path.join(ROOT, DOS_PASOS))


def segundo_paso_ok(codigo):
    """Código de la app o uno de reserva. Cada uno vale una vez. Con el fichero ilegible no se deja pasar."""
    codigo = re.sub(r"[\s-]", "", str(codigo or "")).upper()
    with _acceso_lock:
        d = leer_json(DOS_PASOS)
        try:
            if re.fullmatch(r"[0-9]{6}", codigo):
                paso = _paso_totp(d["secreto"], codigo, int(d.get("ultimo") or -1))
                if paso is None:
                    return False
                d["ultimo"] = paso
            else:
                h = hashlib.sha256(codigo.encode()).hexdigest()
                if h not in d["reserva"]:
                    return False
                d["reserva"].remove(h)
            escribir_json(DOS_PASOS, d)
            return True
        except (KeyError, TypeError, ValueError, AttributeError, OSError):
            return False


def dos_pasos_activar(codigo):
    """Confirma el secreto recién enseñado; devuelve los códigos de reserva (solo se ven ahora) o None."""
    secreto = _dos_pasos_nuevo.get("secreto")
    codigo = re.sub(r"\s", "", str(codigo or ""))
    paso = _paso_totp(secreto, codigo) if secreto and re.fullmatch(r"[0-9]{6}", codigo) else None
    if paso is None:
        return None
    reserva = ["".join(secrets.choice("ABCDEFGHJKMNPQRSTUVWXYZ23456789") for _ in range(10)) for _ in range(8)]
    with _acceso_lock:
        escribir_json(DOS_PASOS, {"secreto": secreto, "ultimo": paso,
                                  "reserva": [hashlib.sha256(c.encode()).hexdigest() for c in reserva]})
        _dos_pasos_nuevo.clear()
    return [c[:5] + "-" + c[5:] for c in reserva]


def navegador_de(agente):
    """«Chrome en Windows»: lo justo para que el dueño reconozca su propio acceso."""
    a = str(agente or "")
    nav = next((n for m, n in (("Edg", "Edge"), ("OPR", "Opera"), ("SamsungBrowser", "Samsung Internet"), ("Firefox", "Firefox"),
                               ("FxiOS", "Firefox"), ("CriOS", "Chrome"), ("Chrome", "Chrome"), ("Safari", "Safari")) if m in a), "Otro programa")
    so = next((n for m, n in (("iPhone", "iPhone"), ("iPad", "iPad"), ("Android", "Android"), ("Windows", "Windows"),
                              ("Mac OS", "Mac"), ("Linux", "Linux")) if m in a), "")
    return nav + (" en " + so if so else "")


def apuntar_acceso(ok, ip, agente):
    """Los últimos accesos al panel, buenos y malos: el dueño los ve en «Seguridad»."""
    with _acceso_lock:
        lista = leer_json(ACCESOS)
        lista = lista if isinstance(lista, list) else []
        try:
            lista.append({"t": int(time.time()), "ok": bool(ok), "ip": ip, "nav": navegador_de(agente)})
            # 15 de cada: treinta intentos malos seguidos tapaban el acceso bueno que vino detrás (el que hay que ver)
            escribir_json(ACCESOS, sorted((x for b in (True, False) for x in [y for y in lista if y.get("ok") is b][-15:]), key=lambda x: x["t"]))
        except OSError:
            pass


_gpx_inv_sem = threading.BoundedSemaphore(1)     # un GPX de invitado a la vez: la Pi es pequeña


# --- iGPSPORT ---------------------------------------------------------------
# El enlace que comparte la app (prod.en.igpsport.com/.../GetShareHtml?id=...)
# es solo el envoltorio: redirige a analyse.en.igpsport.com/livetracing y ESA
# página pide los datos, cada pocos segundos, a una API JSON abierta (sin
# login):
#
#   https://analyse.en.igpsport.com/en/analyse/api/Track/GetLivetrack?id=<id>
#
# Descubierto el 2026-09-22 espiando las peticiones del navegador con un
# enlace real. Devuelve:
#   data.route.gpsCoords  -> polilínea codificada (algoritmo de Google), el
#                            último punto es la posición actual
#   data.route.summary    -> totalDistance, totalTime, currentSpeed, avgSpeed,
#                            currentHeartrate, avgHeartrate, currentCadence...
# OJO: pulso y cadencia valen 255 (y potencia 65535) cuando el sensor NO está
# conectado; hay que tratarlos como "sin dato", no como 255 ppm.
IGPSPORT_API = "https://analyse.en.igpsport.com/en/analyse/api/Track/GetLivetrack?id="
# 255/65535 = sensor ausente. El 0 solo es "sin dato" en pulso y cadencia: en
# velocidad o distancia un 0 es real (parado, o recién salido).
SIN_SENSOR = {255, 65535}
SIN_SENSOR_PULSO = {0, 255, 65535}


def es_de_igpsport(url):
    """Por el nombre del servidor, no por el texto: «http://127.0.0.1/?igpsport.com» colaba."""
    h = (urlparse(url).hostname or "") if isinstance(url, str) else ""
    return h == "igpsport.com" or h.endswith(".igpsport.com")


def igpsport_id(url):
    """Saca el id de cualquier enlace de iGPSPORT (share o livetracing)."""
    if not es_de_igpsport(url):
        return None
    m = re.search(r"[?&]id=([\w.%-]+)", url)
    return m.group(1) if m else None


def enlace_de(texto):
    """El enlace dentro de lo que se pega: al compartir, la app copia una frase entera con el enlace en medio."""
    m = re.search(r"https?://[^\s<>\"']+", texto if isinstance(texto, str) else "")
    return m.group(0).rstrip(".,;)") if m else ""


def probar_igpsport(texto):
    """Qué pasa con ese enlace, sin tocar la carrera: (estado, frase). estado: recibiendo, esperando o mal."""
    url = enlace_de(texto)
    if not es_de_igpsport(url):
        return "mal", "Ese enlace no es de iGPSPORT. Copia el del seguimiento en directo, desde su app."
    if not igpsport_id(url):
        return "mal", "El enlace está incompleto: le falta el número de tu ruta. Vuelve a copiarlo desde la app de iGPSPORT."
    try:
        telemetria, _ = leer_telemetria(url)
    except Exception as exc:
        print(f"[igpsport] prueba: {str(exc)[:160]}", flush=True)
        return "esperando", "iGPSPORT no contesta ahora mismo. Se sigue intentando solo."
    if telemetria and "lat" in telemetria:
        return "recibiendo", "Recibido: ya está llegando tu posición."
    return "esperando", "Enlace bueno. Falta que empieces la ruta en el ciclocomputador, con su app abierta en el móvil."


def decode_polyline(encoded):
    """Polilínea codificada de Google -> [(lat, lon), ...]."""
    puntos, i, lat, lon = [], 0, 0, 0
    while i < len(encoded):
        for eje in range(2):
            shift, result = 0, 0
            while i < len(encoded):
                b = ord(encoded[i]) - 63
                i += 1
                result |= (b & 0x1F) << shift
                shift += 5
                if b < 0x20:
                    break
            delta = ~(result >> 1) if result & 1 else (result >> 1)
            if eje == 0:
                lat += delta
            else:
                lon += delta
        puntos.append((lat / 1e5, lon / 1e5))
    return puntos


def _num(valor, sentinelas=SIN_SENSOR):
    try:
        n = float(valor)
    except (TypeError, ValueError):
        return None
    # «NaN» o 1e999 en la respuesta: json.dumps los escribe tal cual y el
    # navegador no acepta ese live.json (la web se congelaba para todos)
    return None if not math.isfinite(n) or n in sentinelas else n


def extract_igpsport(payload):
    datos = payload.get("data") or {}
    if not isinstance(datos, dict):
        return None
    # por si otra sesión llega sin el nivel "route" (no se pudo comprobar el
    # 26/09: el seguimiento nuevo no dio datos y no quedó su respuesta)
    ruta = datos.get("route") if isinstance(datos.get("route"), dict) else datos
    resumen = ruta.get("summary") or datos.get("summary") or {}
    resumen = resumen if isinstance(resumen, dict) else {}
    fuera = {}

    coords = ruta.get("gpsCoords") or datos.get("gpsCoords") or ""
    puntos = decode_polyline(coords) if isinstance(coords, str) else []
    # una polilínea cortada daba un punto imposible (o el 0,0, en el golfo de Guinea)
    if puntos and abs(puntos[-1][0]) <= 90 and abs(puntos[-1][1]) <= 180 and puntos[-1] != (0.0, 0.0):
        fuera["lat"], fuera["lon"] = puntos[-1]

    for clave, campo, sentinelas in (
            ("speed_kmh", "currentSpeed", SIN_SENSOR),
            ("speed_kmh_avg", "avgSpeed", SIN_SENSOR),
            ("hr", "currentHeartrate", SIN_SENSOR_PULSO),
            ("hr_avg", "avgHeartrate", SIN_SENSOR_PULSO),
            ("cadence", "currentCadence", SIN_SENSOR_PULSO),
            ("cadence_avg", "avgCadence", SIN_SENSOR_PULSO),
            ("dist_km", "totalDistance", SIN_SENSOR)):
        valor = _num(resumen.get(campo), sentinelas)
        if valor is not None:
            fuera[clave] = valor

    t = _num(resumen.get("totalTime"), ())
    if t is not None:
        fuera["elapsed"] = t

    return fuera or None


PATTERNS = {
    "lat": re.compile(r'"lat(?:itude)?"\s*:\s*(-?\d{1,3}\.\d+)', re.I),
    "lon": re.compile(r'"l(?:ng|on|ongitude)"\s*:\s*(-?\d{1,3}\.\d+)', re.I),
    "speed_kmh": re.compile(r'"speed(?:_?kmh)?"\s*:\s*(-?\d+(?:\.\d+)?)', re.I),
    "hr": re.compile(r'"(?:hr|heart_?rate)"\s*:\s*(\d{2,3})', re.I),
    "cadence": re.compile(r'"cadence"\s*:\s*(\d{1,3})', re.I),
    "dist_km": re.compile(r'"dist(?:ance)?(?:_?km)?"\s*:\s*(-?\d+(?:\.\d+)?)', re.I),
}


def extract_telemetry(html):
    found = {}
    for key, pattern in PATTERNS.items():
        m = pattern.search(html)
        if m:
            found[key] = float(m.group(1))
    if "lat" not in found or "lon" not in found:
        return None
    return found


class RespuestaHTTP(Exception):
    def __init__(self, code):
        super().__init__(f"HTTP {code}")
        self.code = code


def fetch_page(url):
    # ⚠️ Cloudflare bloquea por huella TLS (JA3), no por cabeceras: con
    # urllib.request daba 403 SIEMPRE, aunque llevara User-Agent, Referer y
    # sec-ch-ua de Chrome de verdad. curl_cffi reproduce la huella TLS real
    # de Chrome (BoringSSL) y con eso Cloudflare deja pasar la petición.
    if es_de_igpsport(url):
        if cffi_requests is None:
            raise RuntimeError("falta curl_cffi en el servidor (pip install curl_cffi) para leer iGPSPORT")
        r = cffi_requests.get(url, impersonate="chrome120", timeout=10)
        # curl_cffi no lanza excepción con los errores HTTP (urllib sí), así que
        # el freno ante 403/429 no saltaba nunca. OJO: iGPSPORT contesta 403
        # CON su JSON {"code":40604} cuando la actividad aún no ha empezado;
        # eso no es un bloqueo y se deja pasar para que se lea como "sin datos".
        cuerpo = r.text
        if r.status_code == 429 or (r.status_code >= 400 and not cuerpo.lstrip().startswith("{")):
            raise RespuestaHTTP(r.status_code)
        return cuerpo
    # otros enlaces: solo http(s) y a direcciones públicas (ni file://, ni la red de casa)
    pu = urlparse(url)
    try:
        ips = [a[4][0] for a in socket.getaddrinfo(pu.hostname, None)] if pu.scheme in ("http", "https") and pu.hostname else []
        publica = bool(ips) and all(ipaddress.ip_address(i).is_global for i in ips)
    except (OSError, ValueError):
        publica = False
    if not publica:
        raise ValueError("enlace no permitido: solo http(s) a direcciones públicas")
    req = urllib.request.Request(url, headers={
        "User-Agent": "Mozilla/5.0 (compatible; SiguemeCC/1.3)"
    })
    # se conecta a la IP que acabamos de comprobar, no a lo que el DNS diga en el segundo intento
    # (DNS rebinding: primero una IP pública y justo después la de la red de casa)
    with _abrir_fijado(ips[0]).open(req, timeout=10) as resp:
        return resp.read(2_000_000).decode("utf-8", errors="ignore")


class _SinRedireccion(urllib.request.HTTPRedirectHandler):
    """Comprobamos que el host es público, pero una redirección saltaba esa comprobación."""
    def redirect_request(self, *a, **k):
        return None


def _abrir_fijado(ip):
    """Un opener que siempre conecta a `ip` (sin volver a preguntar al DNS), con el nombre del
    sitio intacto para la cabecera Host y el certificado."""
    class _Http(http.client.HTTPConnection):
        def connect(self):
            self.sock = socket.create_connection((ip, self.port), self.timeout)

    class _Https(http.client.HTTPSConnection):
        def connect(self):
            crudo = socket.create_connection((ip, self.port), self.timeout)
            self.sock = self._context.wrap_socket(crudo, server_hostname=self.host)

    class _H(urllib.request.HTTPHandler):
        def http_open(self, r):
            return self.do_open(lambda h, **k: _Http(h, **k), r)

    class _S(urllib.request.HTTPSHandler):
        def https_open(self, r):
            return self.do_open(lambda h, **k: _Https(h, **k), r)
    return urllib.request.build_opener(_SinRedireccion, _H, _S)


def read_live():
    """Siempre un dict: con el fichero corrupto (bytes nulos tras un apagón, «null», una lista) devuelve {} en vez de
    tumbar /live.json y todas las escrituras."""
    try:
        with open(LIVE_PATH, encoding="utf-8") as f:
            d = json.load(f)
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


def write_live(current):
    """Escritura atómica: fichero temporal + reemplazo.

    Si se va la luz justo mientras se guarda, con la escritura normal el
    live.json podía quedar a medias; al arrancar, el JSON roto se leía como
    vacío y se perdían el enlace y la hora de salida (la carrera "empezaba de
    cero"). Con os.replace, o está el fichero viejo entero o el nuevo entero.
    """
    tmp = LIVE_PATH + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(current, f, ensure_ascii=False, indent=2)
        f.flush()
        os.fsync(f.fileno())
    herramienta("directos").reemplazar(tmp, LIVE_PATH)


def merge_live(patch):
    with live_lock:
        current = read_live()
        current.update(patch)
        current["updated"] = datetime.now(timezone.utc).isoformat()
        write_live(current)
        return current


# lo último que dijo iGPSPORT cuando NO dio datos (p. ej. 40604 "no se
# encuentra la actividad, ¿ha terminado o no ha empezado?")
aviso_igpsport = {"texto": None}
_formato_visto = set()


def leer_telemetria(url):
    """Devuelve (telemetria, via). Con un enlace de iGPSPORT va por su API
    JSON; con cualquier otro, raspado genérico del HTML."""
    ident = igpsport_id(url)
    if ident:
        crudo = fetch_page(IGPSPORT_API + ident)
        payload = json.loads(crudo)
        codigo = payload.get("code") if isinstance(payload, dict) else None
        # iGPSPORT contesta en chino; el caso de siempre, traducido
        mensaje = ("su directo ha terminado o aún no ha empezado" if codigo == 40604
                   else payload.get("message", "") if isinstance(payload, dict) else "")
        aviso_igpsport["texto"] = (None if codigo in (0, None) else f"{codigo}: {mensaje}"[:160])
        telemetria = extract_igpsport(payload)
        # iGPSPORT dice "bien" pero no entendemos lo que manda: se guarda la
        # respuesta (una vez por enlace) para poder adaptar el lector
        if telemetria is None and codigo in (0, None) and ident not in _formato_visto:
            _formato_visto.add(ident)
            datos = payload.get("data") if isinstance(payload, dict) else None
            apuntar_historial("igpsport_formato_desconocido", id=ident,
                              claves=sorted(datos) if isinstance(datos, dict) else str(type(datos)),
                              muestra=crudo[:3000])
            print(f"[poller] iGPSPORT respondió bien pero sin datos reconocibles (id {ident})", flush=True)
        if telemetria is None and codigo in (0, None):
            aviso_igpsport["texto"] = "respuesta con un formato que no reconocemos (guardada en el historial)"
        return telemetria, "igpsport"
    return extract_telemetry(fetch_page(url)), "generico"


_meta = []


def punto_de_meta():
    """Último punto de la ruta; se vuelve a leer si cambia route.geojson."""
    mtime = os.path.getmtime(os.path.join(ROOT, "route.geojson"))
    if not _meta or _meta[0] != mtime:
        _meta[:] = [mtime, puntos_de_la_ruta()[-1]]
    return _meta[1]


_trazado = []


def trazado():
    """(puntos [lon, lat], km acumulados sobre la línea, factor a km oficiales) de la ruta, o None si no hay. Se relee si cambia."""
    try:
        mtime = os.path.getmtime(os.path.join(ROOT, "route.geojson"))
        if not _trazado or _trazado[0] != (ROOT, mtime):
            f = leer_json("route.geojson")["features"][0]
            pts, cum = f["geometry"]["coordinates"], [0.0]
            for a, b in zip(pts, pts[1:]):
                cum.append(cum[-1] + km_entre((a[1], a[0]), (b[1], b[0])))
            oficial = (f.get("properties") or {}).get("distance_km") or cum[-1]
            _trazado[:] = [(ROOT, mtime), (pts, cum, oficial / cum[-1])]
        return _trazado[1]
    except (OSError, ValueError, KeyError, IndexError, TypeError, ZeroDivisionError):
        return None


def km_entre(a, b):
    la1, lo1, la2, lo2 = map(math.radians, (a[0], a[1], b[0], b[1]))
    h = (math.sin((la2 - la1) / 2) ** 2
         + math.cos(la1) * math.cos(la2) * math.sin((lo2 - lo1) / 2) ** 2)
    return 2 * 6371 * math.asin(math.sqrt(h))


def ha_llegado(t, se_alejo=False, avance=None):
    """A menos de 200 m del punto de meta, y o bien con los km mínimos hechos
    (carrera.json, km_minimos_meta), o
    bien habiéndose alejado antes más de 5 km de meta.
    ⚠️ Solo con los km mínimos, un seguimiento nuevo empezado a mitad de carrera
    (que cuenta desde 0) no llegaba nunca a meta: pasó el 26/09.
    ⚠️ Y en un circuito a vueltas la ruta pasa por meta en cada una: con el 80 % de los km (o tras alejarse 5 km) se daba la llegada
    una vuelta antes. `avance` es su km sobre el trazado: tiene que ir ya por el final (o llevar casi todos los km hechos)."""
    if t.get("lat") is None or t.get("lon") is None:
        return False
    hechos, tz = t.get("dist_km") or 0, trazado() if avance else None
    al_final = bool(tz) and avance[0] >= tz[1][-1] - 0.3
    if hechos < km_minimos_meta() and not se_alejo and not (al_final and hechos >= 1):
        return False
    if tz and not al_final and not carrera().get("km_minimos_meta") and hechos < 0.97 * tz[1][-1] * tz[2]:
        return False
    try:
        return km_entre((t["lat"], t["lon"]), punto_de_meta()) < 0.2
    except (OSError, ValueError, KeyError, IndexError, TypeError):
        return False                      # sin ruta no hay meta, pero la posición se publica


def afinar_llegada(live, puntos):
    """La llegada se da en cuanto entra a menos de 200 m (así la web no se queda esperando), pero a pie eso es casi un minuto
    antes de cruzar: mientras se sigue acercando, la hora se corrige a la del punto más cercano a la meta. Se deja de mirar
    cuando se aleja 20 m o pasan 5 min. Solo toca la llegada que puso el GPS: la escrita a mano no coincide con la marca."""
    fin = live.get("finished_at")
    if not fin:
        return {}
    marca = live.get("meta_gps") or {}
    try:
        meta, fin_t = punto_de_meta(), datetime.fromisoformat(fin).timestamp()
        if marca.get("fin") != fin:
            q = next((q for q in puntos if abs(q["t"] - fin_t) < 0.01), None)
            if not q:
                return {}
            marca = {"fin": fin, "t0": fin_t, "d": km_entre((q["lat"], q["lon"]), meta)}
        for q in puntos:
            if marca.get("hecho") or q["t"] <= fin_t:
                continue
            d = km_entre((q["lat"], q["lon"]), meta)
            if d > marca["d"] + 0.02 or q["t"] - marca["t0"] > 300:
                marca = dict(marca, hecho=True)
            elif d < marca["d"]:
                fin_t = q["t"]
                marca = dict(marca, d=d, fin=datetime.fromtimestamp(fin_t, timezone.utc).isoformat())
    except (OSError, ValueError, KeyError, IndexError, TypeError):
        return {}
    return {"finished_at": marca["fin"], "meta_gps": marca}


def alejado_de_meta(lat, lon):
    try:
        return lat is not None and lon is not None and km_entre((lat, lon), punto_de_meta()) > 5
    except (OSError, ValueError, KeyError, IndexError, TypeError):
        return False


# --- GPS del móvil (Traccar Client) --------------------------------------
# En la carrera del 26/09/2026 la posición de iGPSPORT iba a saltos con los
# datos del móvil y, a las 14:51 (km 46), dejó de llegar para siempre: su
# directo depende de ciclocomputador -> Bluetooth -> app -> servidor de iGPSPORT, y
# con cobertura mala esa cadena se rompe y no recupera lo perdido.
# Traccar Client (gratis, Android e iPhone) manda la posición del móvil
# directamente aquí y, sin cobertura, GUARDA los puntos y los envía todos al
# volver. Mientras mande posición, manda sobre la de iGPSPORT; iGPSPORT sigue
# aportando pulso, cadencia y distancia.
GPS_CLAVE_PATH = os.path.join(ROOT, "gps.clave")      # no se sirve: sin extensión pública
HISTORIAL_PATH = os.path.join(ROOT, "historial.jsonl")  # ídem
GPS_VIGENTE = 120      # s: con un punto del móvil más reciente, no se usa el de iGPSPORT
PRECISION_MAXIMA = 100  # m: puntos peores se descartan (arranque en frío, túneles)


gps_fallos_lock = threading.Lock()
gps_fallos = {}     # ip -> (identificadores malos en esta ventana, inicio de la ventana)


def escribir_clave_gps(texto):
    """Atómica y solo legible por el dueño (antes, 0644 y con un hueco vacío mientras se escribía)."""
    fd, tmp = tempfile.mkstemp(dir=ROOT, prefix=".gps.", suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write(texto + "\n")
        os.chmod(tmp, 0o600)
        os.replace(tmp, GPS_CLAVE_PATH)
    except BaseException:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise


def clave_gps():
    try:
        with open(GPS_CLAVE_PATH, encoding="utf-8") as f:
            return f.read().strip()
    except FileNotFoundError:
        return ""


def apuntar_historial(fuente, **datos):
    """Una línea por dato recibido: para poder auditar después qué llegó y
    cuándo (el día de la carrera solo se guardaba el último punto)."""
    try:
        with open(os.open(HISTORIAL_PATH, os.O_WRONLY | os.O_CREAT | os.O_APPEND, 0o600), "a", encoding="utf-8") as f:
            f.write(json.dumps({"recibido": datetime.now(timezone.utc).isoformat(),
                                "fuente": fuente, **datos}, ensure_ascii=False) + "\n")
    except OSError:
        pass


def hace_segundos(iso):
    try:
        return time.time() - datetime.fromisoformat(str(iso).replace("Z", "+00:00")).timestamp()
    except (TypeError, ValueError):
        return float("inf")


# Dos envíos a la vez (Traccar reintentando y el reloj, o el poller) leían el
# mismo estado y uno pisaba la distancia del otro
gps_lock = threading.Lock()
rechazo = {"t": 0.0}


def gps_reciente(live):
    t = live.get("gps_t")
    return bool(t) and time.time() - t < GPS_VIGENTE


def _segundos(valor):
    """Hora del punto: segundos o milisegundos Unix, o ISO 8601."""
    if valor in (None, ""):
        return time.time()
    try:
        n = float(valor)
        if math.isfinite(n):
            return n / 1000 if n > 1e11 else n
        return time.time()
    except (TypeError, ValueError):
        pass
    try:
        return datetime.fromisoformat(str(valor).replace("Z", "+00:00")).timestamp()
    except ValueError:
        return time.time()


def _numero(valor):
    try:
        n = float(valor)
    except (TypeError, ValueError, OverflowError):
        return None
    return n if math.isfinite(n) else None


def _fraccion(valor):
    """Traccar 9 (JSON) da la batería de 0 a 1; la URL, en %: "batt=1" es 1 %."""
    n = _numero(valor)
    return n * 100 if n is not None and n <= 1 else n


def puntos_traccar(query, cuerpo):
    """Devuelve (identificador, [puntos]). Acepta los dos formatos de Traccar
    Client: parámetros en la URL (protocolo OsmAnd, velocidad en nudos, que
    usan también OsmAnd y GPSLogger) y JSON (Traccar Client 9, velocidad en
    m/s, varios puntos de golpe cuando vuelve la cobertura)."""
    q = {k: v[0] for k, v in parse_qs(query).items()}
    crudos, ident = [], None
    if cuerpo:
        try:
            j = json.loads(cuerpo)
        except (ValueError, UnicodeDecodeError, RecursionError):
            j = None
        if isinstance(j, dict):
            ident = j.get("device_id") or j.get("id")
            locs = j.get("location") or j.get("locations") or []
            # la app manda de 300 en 300; sin tope, un solo envío anónimo de 2 MB de «{}» tenía la Pi 18 s ocupada
            for loc in (locs if isinstance(locs, list) else [locs])[:5000]:
                if not isinstance(loc, dict):
                    continue
                for k in ("coords", "battery", "extras"):
                    if not isinstance(loc.get(k), dict):
                        loc[k] = {}
                c = loc["coords"]
                v = _numero(c.get("speed"))
                crudos.append({"lat": c.get("latitude"), "lon": c.get("longitude"),
                               "t": _segundos(loc.get("timestamp")),
                               "kmh": _numero(v * 3.6) if v is not None and v >= 0 else None,
                               "precision": c.get("accuracy"),
                               "bateria": _fraccion((loc.get("battery") or {}).get("level")),
                               # el reloj (miniapp de Amazfit) manda el pulso aquí
                               "hr": (loc.get("extras") or {}).get("hr"),
                               "origen": (loc.get("extras") or {}).get("origen")})
        elif j is None:
            try:
                q.update({k: v[0] for k, v in parse_qs(cuerpo.decode("utf-8")).items()})
            except UnicodeDecodeError:
                pass
    if "lat" in q and "lon" in q:
        v = _numero(q.get("speed"))
        crudos.append({"lat": q["lat"], "lon": q["lon"], "t": _segundos(q.get("timestamp")),
                       "kmh": _numero(v * 1.852) if v is not None and v >= 0 else None,
                       "precision": q.get("accuracy"), "bateria": q.get("batt"), "hr": q.get("hr")})
    ident = ident or q.get("id") or q.get("deviceid")

    puntos = []
    ahora = time.time()
    for p in crudos:
        # ⚠️ Un aparato con la hora adelantada dejaba gps_t en el futuro y
        # todos los puntos buenos siguientes se descartaban por "viejos": la
        # foto se quedaba clavada hasta que el reloj real alcanzaba esa hora.
        p["t0"] = p["t"]
        p["t"] = min(p["t"], ahora)
        if p["t"] < ahora - 86400:
            continue                     # de hace más de un día: no es de esta carrera
        hr = _numero(p.get("hr"))
        hr = hr if hr is not None and 30 <= hr <= 240 else None
        bateria = _numero(p["bateria"])
        bateria = bateria if bateria is not None and 0 <= bateria <= 100 else None      # hay móviles que no la saben y mandan un disparate
        lat, lon = _numero(p["lat"]), _numero(p["lon"])
        precision = _numero(p["precision"])
        valida = not (lat is None or lon is None or not (-90 <= lat <= 90 and -180 <= lon <= 180)
                      or (lat == 0 and lon == 0)
                      or (precision is not None and precision > PRECISION_MAXIMA))
        if not valida:
            # sin posición buena pero con pulso (el reloj aún buscando GPS):
            # vale para el pulso
            if hr is None:
                continue
            lat = lon = None
        puntos.append({"lat": lat, "lon": lon, "t": p["t"], "kmh": p["kmh"] if valida else None,
                       "precision": precision, "bateria": bateria, "hr": hr, "t0": p["t0"],
                       "origen": str(p.get("origen") or "movil")[:20]})
    return ident, puntos


_puntos_vistos = {}      # los últimos puntos recibidos (hora, lat, lon, pulso): un reenvío no se repite en el historial


def _repetido(p):
    k = (round(p.get("t0", p["t"]), 1), p["lat"], p["lon"], p["hr"])
    if k in _puntos_vistos:
        return True
    _puntos_vistos[k] = True
    if len(_puntos_vistos) > 6000:
        for viejo in list(_puntos_vistos)[:1000]:
            del _puntos_vistos[viejo]
    return False


def marca_salida(c):
    """Qué carrera es (día y hora), para no volver a poner en marcha sola una que ya se dejó a cero o se archivó."""
    return f"{c.get('fecha')} {c.get('hora_salida')}"


def arranque_por_gps(live, puntos):
    """⚠️ 1/11/2026: con Traccar (iPhone) no hay EMPEZAR en el móvil y la web siguió «Sin iniciar» toda la carrera
    con 1.529 puntos llegando. El día de la carrera, el primer punto con posición desde 1 h antes de la salida (y
    hasta el límite) la pone en marcha, como EMPEZAR en la app Android: crono desde la hora oficial. Una vez."""
    c = carrera()
    oficial = salida_oficial()
    try:      # una carrera anterior terminada y sin archivar no impide que arranque la de hoy (EMPEZAR en la app ya lo hacía así)
        anterior = live.get("finished_at") and oficial and datetime.fromisoformat(live["started_at"]) < oficial - timedelta(hours=20)
    except (KeyError, TypeError, ValueError):
        anterior = False
    if live.get("started_at") and not anterior:
        return live
    # dejada a cero o archivada después de su hora: con el reloj aún encendido, el siguiente punto la volvía a poner «en directo»
    if live.get("no_arrancar") == marca_salida(c):
        return live
    try:
        if oficial and os.path.getmtime(os.path.join(ROOT, "resultado.json")) > oficial.timestamp():
            return live                       # ya tiene su resultado subido
    except OSError:
        pass
    # la app Android tiene su EMPEZAR (y manda puntos de prueba antes): esto es para Traccar y el reloj
    if not any(p["lat"] is not None and p.get("origen") != "app" for p in puntos):
        return live
    try:
        salida = datetime.fromisoformat(f"{c['fecha']}T{c['hora_salida']}").replace(tzinfo=zona_carrera()).astimezone(timezone.utc)
        limite = timedelta(hours=float(c.get("limite_h") or 12))
    except (KeyError, ValueError, TypeError):
        return live
    if not salida - timedelta(hours=1) <= datetime.now(timezone.utc) <= salida + limite:
        return live
    print(f"[gps] llega el GPS el día de la carrera: en marcha (salida a las {c['hora_salida']})", flush=True)
    return Handler._empezar(Handler, c["hora_salida"], origen="gps")


def espejos_del_dueno():
    """Identificadores del dueño en las carreras en directo que son LA MISMA que la principal (misma fecha y hora). La portada
    enseña las dos y su móvil solo puede mandar a una: lo que llegue a una se copia a la otra, así ninguna se queda en «Sin iniciar»."""
    salida = []
    try:
        c0 = carrera()
        if not (c0.get("fecha") and c0.get("hora_salida")):
            return salida
        dm = herramienta("directos")
        for id_ in dm._ids(ROOT):
            r = dm.resumen(ROOT, id_)
            if r and (r["fecha"], r["hora_salida"]) == (c0["fecha"], c0["hora_salida"]):
                salida += r["dueno"]
    except Exception as exc:
        print(f"[espejo] {exc!r}", flush=True)
    return salida


def directo_espejo():
    """Id de la carrera en directo que es LA MISMA que la principal (mismo día y hora) y lleva al dueño. La página principal
    lleva ahí: una sola página por carrera (con todos los que corren), no una solo del dueño y otra con todos."""
    try:
        c0 = carrera()
        if not (c0.get("fecha") and c0.get("hora_salida")):
            return None
        dm = herramienta("directos")
        for id_ in dm._ids(ROOT):
            r = dm.resumen(ROOT, id_)
            if r and r["dueno"] and (r["fecha"], r["hora_salida"]) == (c0["fecha"], c0["hora_salida"]):
                return id_
    except Exception as exc:
        print(f"[espejo] {exc!r}", flush=True)
    return None


def recibir_gps(puntos):
    puntos.sort(key=lambda p: p["t"])
    puntos[:] = [p for p in puntos if not _repetido(p)]
    for p in puntos:
        p.pop("t0", None)
    if not puntos:
        return
    actual, oficial = read_live(), salida_oficial()
    # las posiciones solo se apuntan con la carrera en marcha o en su día: con el móvil mandando siempre, era un diario de dónde
    # está el dueño a cada hora, para siempre
    apuntar = corriendo_ahora(actual) or bool(oficial and timedelta(hours=-3) <= datetime.now(timezone.utc) - oficial <= timedelta(hours=24))
    for p in puntos if apuntar else ():
        apuntar_historial("gps", lat=p["lat"], lon=p["lon"],
                          hora=datetime.fromtimestamp(p["t"], timezone.utc).isoformat(),
                          kmh=p["kmh"], precision=p["precision"], bateria=p["bateria"], hr=p["hr"])
    live = arranque_por_gps(actual, puntos)
    extra = {}
    # pulso del reloj: el más reciente, y la media de todo lo recibido
    nuevos_hr = [p for p in puntos if p["hr"] is not None and p["t"] > (live.get("hr_t") or 0)]
    if nuevos_hr:
        suma = (live.get("hr_suma") or 0) + sum(p["hr"] for p in nuevos_hr)
        n = (live.get("hr_n") or 0) + len(nuevos_hr)
        u = nuevos_hr[-1]
        extra.update(hr=round(u["hr"]), hr_t=u["t"], hr_suma=suma, hr_n=n, hr_avg=round(suma / n),
                     hr_at=datetime.fromtimestamp(u["t"], timezone.utc).isoformat())
    con_bateria = [p for p in puntos if p["bateria"] is not None]
    if con_bateria:
        extra["bateria_movil"] = round(con_bateria[-1]["bateria"])
    puntos = [p for p in puntos if p["lat"] is not None]
    # Móvil (Traccar) y reloj (Amazfit) a la vez: la posición la da solo UNO,
    # el que ya estaba mandando. Alternando entre dos GPS la foto temblaba y
    # la distancia sumaba el zigzag entre los dos. Si el que manda se calla
    # 2 min, toma el relevo el otro. El pulso vale de cualquiera.
    manda = live.get("gps_origen") if gps_reciente(live) else None
    if puntos:
        manda = manda or puntos[-1]["origen"]
        puntos = [p for p in puntos if p["origen"] == manda]
    # los que llegan de la cola (sin cobertura) pueden ser más viejos que lo
    # que ya tenemos: al historial sí, a la posición en directo no
    if not puntos or puntos[-1]["t"] <= (live.get("gps_t") or 0):
        if extra:
            merge_live(extra)
        return
    ultimo = puntos[-1]
    try:
        salida_t = datetime.fromisoformat(live["started_at"]).timestamp() if live.get("started_at") else None
    except ValueError:
        salida_t = None
    # Distancia recorrida con el GPS del móvil: sin enlace de iGPSPORT no
    # había ninguna, y la llegada a meta la necesita (km mínimos). Los
    # saltos imposibles (más de 90 km/h entre dos puntos) no suman.
    # ⚠️ y lo de antes de la salida tampoco: con EMPEZAR en casa, los km hasta la
    # salida (junto a la meta) ya superaban los mínimos y se daba la llegada en la salida
    dist = live.get("gps_dist_km") or 0.0
    previo = live.get("gps_ult")
    velocidad = None
    cruces = list(live.get("km_t") or [])    # hora de cada km entero cruzado (None: no se sabe)
    cruces_antes = len(cruces)
    # ⚠️ los km se cuentan sobre el trazado: sumando el GPS, en Entre Pontes (1/11) salían 14,1 km de 14,7 y las horas de paso
    # iban hasta 3 min tarde. avance = [km de la línea, hora de ese km, puntos seguidos fuera de la ruta, hora del último punto]
    tz, dm = trazado() if salida_t is not None else None, herramienta("directos")
    avance = live.get("ruta_km") or [0.0, salida_t, 0, None]
    for p in puntos:
        antes_de_salir = salida_t is None or p["t"] < salida_t or (previo is not None and previo[2] < salida_t)
        if previo and p["t"] > previo[2] and antes_de_salir:
            previo = [p["lat"], p["lon"], p["t"]]     # referencia al día, sin sumar
            p["_dist"] = dist
            continue
        if previo and p["t"] > previo[2]:
            tramo = km_entre((previo[0], previo[1]), (p["lat"], p["lon"]))
            v = tramo / max(1.0, p["t"] - previo[2]) * 3600
            if v < 90:
                antes = dist
                dist += tramo
                while not tz and tramo > 0 and len(cruces) < int(dist) < 1000:
                    k = len(cruces) + 1
                    frac = min(1.0, max(0.0, (k - antes) / tramo))
                    cruces.append(round(previo[2] + frac * (p["t"] - previo[2])))
                # el reloj no manda velocidad: se saca de los dos últimos
                # puntos (si no, se quedaba la última de iGPSPORT, de horas antes)
                velocidad = v if p["t"] - previo[2] <= 120 else None
            elif p["t"] - previo[2] < 60:
                # salto imposible: se ignora el punto y la referencia sigue
                # siendo el último bueno (si el "salto" dura más de 1 min, es
                # que la referencia era la mala y se cambia)
                continue
        if not previo or p["t"] > previo[2]:
            previo = [p["lat"], p["lon"], p["t"]]
        p["_dist"] = dist                 # km hechos en este punto (meta dentro del lote)
        if tz and p["t"] > (avance[3] or salida_t):
            km0, t0, fuera, t_ult = avance
            libre = fuera >= dm.FUERA_LIBRE
            km = dm._elegir_km(tz[1], tz[0], p["lat"], p["lon"], km0, p["t"] - t_ult if t_ult else None, libre)
            if km is None or km <= km0:
                avance = p["_avance"] = [km0, t0 if km is None else p["t"], fuera + 1 if km is None else 0, p["t"]]
                continue
            while len(cruces) < int(km * tz[2] + 1e-6) < 1000:
                k = (len(cruces) + 1) / tz[2]
                # seguimiento empezado a mitad: de los km que no se vieron no se inventa la hora
                cruces.append(None if libre or k <= km0 else round(t0 + min(1.0, max(0.0, (k - km0) / (km - km0))) * (p["t"] - t0)))
            avance = p["_avance"] = [km, p["t"], 0, p["t"]]
    patch = {"gps_t": ultimo["t"], "fuente_posicion": "movil", "gps_origen": manda,
             "gps_dist_km": round(dist, 3), "gps_ult": previo}
    if len(cruces) != cruces_antes:
        patch["km_t"] = cruces
    if tz:
        patch["ruta_km"] = avance
    # la posición publicada es la del último punto BUENO (no la de un salto imposible); solo con la
    # carrera empezada (un día de prueba no enseña dónde estás) y hasta 15 min después de meta
    try:
        fin_t = datetime.fromisoformat(live["finished_at"]).timestamp() if live.get("finished_at") else None
    except ValueError:
        fin_t = None
    if previo and salida_t is not None and not (fin_t and previo[2] > fin_t + 900):
        hora = datetime.fromtimestamp(previo[2], timezone.utc).isoformat()
        patch.update(lat=previo[0], lon=previo[1], gps_at=hora, data_at=hora)
    distancia = max(live.get("dist_km") or 0, dist)
    if salida_t is not None:
        patch["dist_km"] = round(distancia, 2)       # el km hecho: la web lo usa de ancla (antes no se guardaba nunca)
    # ⚠️ antes de la salida no cuenta nada: con EMPEZAR a las 09:45 y la salida
    # junto a la meta, llegar a la salida «desde lejos» se daba por llegada
    # ⚠️ y solo los NUEVOS: si la app reenvía un lote que ya había llegado (se
    # perdió la respuesta), los puntos de la salida, junto a la meta, daban la
    # carrera por terminada con tiempo 0
    previo_t = live.get("gps_t") or 0
    en_carrera = [q for q in puntos if salida_t is not None and q["t"] >= salida_t and q["t"] > previo_t
                  and q.get("lat") is not None]
    # punto a punto y en orden: «se alejó de meta» solo cuenta lo que pasó ANTES
    # de cada punto (mirando el lote entero, el de la salida ya era «llegada»)
    lejos = bool(live.get("lejos_de_meta"))
    base = live.get("dist_km") or 0
    for q in en_carrera:
        if not live.get("finished_at") and "finished_at" not in patch and \
                ha_llegado({"lat": q["lat"], "lon": q["lon"], "dist_km": max(base, q.get("_dist", dist))}, lejos, q.get("_avance", avance)):
            patch["finished_at"] = datetime.fromtimestamp(q["t"], timezone.utc).isoformat()
        lejos = lejos or alejado_de_meta(q["lat"], q["lon"])
    if lejos and not live.get("lejos_de_meta"):
        patch["lejos_de_meta"] = True
    patch.update(afinar_llegada(dict(live, **patch), en_carrera))
    if ultimo["kmh"] is not None:
        patch["speed_kmh"] = round(ultimo["kmh"], 1)
    else:
        patch["speed_kmh"] = round(velocidad, 1) if velocidad is not None else None
    # en meta se acabaron los km: con el móvil encendido, la vuelta a casa en coche sumaba y «Hoy» daba 25 km y un ritmo falso
    fin = patch.get("finished_at") or live.get("finished_at")
    try:
        tope = datetime.fromisoformat(fin).timestamp() + 60 if fin else None
    except ValueError:
        tope = None
    if tope and ultimo["t"] > tope:
        hechos = [q["_dist"] for q in puntos if "_dist" in q and q["t"] <= tope]
        dist = hechos[-1] if hechos else live.get("gps_dist_km") or 0.0
        patch.update(gps_dist_km=round(dist, 3), dist_km=round(max(live.get("dist_km") or 0, dist), 2), speed_kmh=None)
        if "km_t" in patch:
            patch["km_t"] = [x for x in cruces if x is None or x <= tope]
    patch.update(extra)
    merge_live(patch)


def avanzar(avance, lat, lon, t, salida_t):
    """El siguiente avance sobre el trazado con un punto suelto (iGPSPORT); mismo formato que en recibir_gps."""
    tz, dm = trazado(), herramienta("directos")
    if not tz:
        return avance
    km0, t0, fuera, t_ult = avance or [0.0, salida_t, 0, None]
    km = dm._elegir_km(tz[1], tz[0], lat, lon, km0, t - (t_ult or salida_t), fuera >= dm.FUERA_LIBRE)
    if km is None:
        return [km0, t0, fuera + 1, t]
    return [max(km0, km), t, 0, t]


def huella(t):
    """Lo que cambia cuando de verdad llega un dato nuevo del ciclocomputador."""
    return tuple(t.get(k) for k in ("lat", "lon", "dist_km", "elapsed"))


def poll_loop(url, stop_event):
    first = True
    fallos = 0
    sin_datos = False
    # al relanzarse (reinicio, cambio de Pi) lo último ya visto no es «nuevo»: la posición vieja salía como recién llegada
    inicial = read_live()
    ultima_huella = tuple(inicial["igps_huella"]) if isinstance(inicial.get("igps_huella"), list) else None
    # lo que hay que sumar a los km de iGPSPORT para que sean los de la carrera (se guarda: sobrevive a un reinicio)
    ajuste = _numero(inicial.get("igps_ajuste"))
    ultimos_sensores = None
    frenados = False
    sums = {"speed_kmh": 0.0, "hr": 0.0, "cadence": 0.0}
    counts = {"speed_kmh": 0, "hr": 0, "cadence": 0}
    while not stop_event.is_set():
        try:
            fin = read_live()
            if fin.get("finished_at") and hace_segundos(fin["finished_at"]) > 900:
                # sin nadie que pulsara «Terminar» se le seguía preguntando a iGPSPORT cada 20 s días y días
                if fin.get("livetrack_url") == url:
                    merge_live({"livetrack_url": None, "extract_status": None})
                print("[poller] 15 min en meta: se deja de consultar iGPSPORT", flush=True)
                break
            telemetry, via = leer_telemetria(url)
            if stop_event.is_set():
                break                     # lo pararon mientras preguntaba: no escribir datos viejos
            if telemetry:
                estado = read_live()
                salida_hace = hace_segundos(estado.get("started_at")) if estado.get("started_at") else -1
                nuevo = huella(telemetry) != ultima_huella
                cruda = huella(telemetry)
                if telemetry.get("dist_km") is not None:
                    crudos = telemetry["dist_km"]
                    if salida_hace < 0 or (ajuste is None and crudos > 1 + salida_hace / 45):
                        # antes de la salida, o más de 80 km/h de media: los hizo yendo hasta allí. Contándolos, estar en la
                        # salida (junto a la meta) con «los km hechos» daba la carrera por terminada nada más empezar
                        ajuste = -crudos
                    elif ajuste is None:
                        # vuelto a empezar a mitad de carrera, iGPSPORT cuenta desde 0: los km de la web no van hacia atrás
                        ajuste = max(0.0, (estado.get("dist_km") or 0) - crudos)
                    telemetry["dist_km"] = max(0.0, round(crudos + ajuste, 2))
                patch = dict(telemetry, igps_ajuste=ajuste)
                # iGPSPORT ya da sus propias medias; solo las calculamos
                # nosotros cuando la fuente no las trae
                for key in ("speed_kmh", "hr", "cadence"):
                    if key in telemetry and key + "_avg" not in telemetry:
                        sums[key] += telemetry[key]
                        counts[key] += 1
                        patch[key + "_avg"] = round(sums[key] / counts[key], 1)
                patch["extract_status"] = "ok (" + via + ")"
                # ⚠️ "updated" se renueva en CADA consulta, llegue algo nuevo o
                # no: con el móvil sin cobertura la web seguía diciendo
                # "Última actualización: ahora" con la posición congelada, y en
                # meta el tiempo final seguía creciendo. data_at solo avanza
                # cuando el dato cambia de verdad.
                sensores = (telemetry.get("hr"), telemetry.get("cadence"))
                # igpsport_at: cuándo dio iGPSPORT algo nuevo por última vez.
                # La web oculta pulso y cadencia si lleva 3 min callado: si su
                # directo muere, se quedaban clavados en el último valor.
                if not nuevo and ultimos_sensores is None:
                    ultimos_sensores = sensores       # recién relanzado y sin nada nuevo: tampoco el pulso es de ahora
                if nuevo or sensores != ultimos_sensores:
                    ultimos_sensores = sensores
                    patch["igpsport_at"] = datetime.now(timezone.utc).isoformat()
                if nuevo:
                    ultima_huella = cruda
                    patch["igps_huella"] = list(cruda)
                    patch["data_at"] = datetime.now(timezone.utc).isoformat()
                    apuntar_historial("igpsport", **{k: telemetry.get(k) for k in (
                        "lat", "lon", "dist_km", "elapsed", "speed_kmh", "hr", "cadence")})
                # ⚠️ La posición de iGPSPORT solo se escribe si es un punto
                # NUEVO y el móvil lleva 2 min sin mandar nada. Antes se
                # reescribía en cada consulta aunque no cambiara: si Traccar
                # se callaba, la foto saltaba hacia atrás al último punto
                # (más viejo) de iGPSPORT.
                if not nuevo or gps_reciente(read_live()):
                    for k in ("lat", "lon", "speed_kmh"):
                        patch.pop(k, None)
                if "lat" in patch:
                    patch["fuente_posicion"] = "igpsport"
                # pulso: si llega del reloj, manda el reloj (si no, la cifra
                # y la media saltaban entre los dos cada pocos segundos)
                if hace_segundos(read_live().get("hr_at")) < GPS_VIGENTE:
                    patch.pop("hr", None)
                    patch.pop("hr_avg", None)
                patch["igpsport_aviso"] = None
                # la hora de llegada se apunta UNA vez: si después sigue
                # pedaleando (hasta el coche, a casa) el tiempo final no crece
                # ⚠️ solo con la salida dada: yendo en coche a la salida con el aparato encendido,
                # llegar allí (junto a la meta) daba la carrera por terminada antes de empezar
                estado = read_live()
                avance = estado.get("ruta_km")
                if nuevo and salida_hace >= 0 and "lat" in patch and not estado.get("finished_at"):
                    avance = patch["ruta_km"] = avanzar(avance, telemetry["lat"], telemetry["lon"], time.time(), time.time() - salida_hace)
                se_alejo = salida_hace >= 0 and (estado.get("lejos_de_meta") or alejado_de_meta(
                    telemetry.get("lat"), telemetry.get("lon")))
                if se_alejo and not estado.get("lejos_de_meta"):
                    patch["lejos_de_meta"] = True
                if salida_hace >= 0 and ha_llegado(telemetry, se_alejo, avance) and not estado.get("finished_at"):
                    patch["finished_at"] = datetime.now(timezone.utc).isoformat()
                if estado.get("finished_at"):
                    # ya en meta: los km no crecen camino del coche y, a los 15 min, la posición deja de salir (como con el móvil)
                    for k in ("dist_km", "elapsed", "speed_kmh_avg", "hr_avg", "cadence_avg"):
                        patch.pop(k, None)
                    if hace_segundos(estado["finished_at"]) > 900:
                        for k in ("lat", "lon", "speed_kmh", "hr", "cadence", "data_at", "fuente_posicion"):
                            patch.pop(k, None)
                merge_live(patch)
                fallos = 0
                sin_datos = False
            else:
                fallos += 1
                # solo se apunta al empezar a faltar datos, no cada 20 s
                if not sin_datos:
                    apuntar_historial("igpsport_sin_datos", aviso=aviso_igpsport["texto"])
                    print(f"[poller] iGPSPORT sin datos: {aviso_igpsport['texto']}", flush=True)
                sin_datos = True
                if first or fallos > 3:
                    merge_live({"extract_status": "sin_datos",
                                "igpsport_aviso": aviso_igpsport["texto"]})
        except Exception as exc:
            fallos += 1
            # los valores ya recibidos NO se tocan: si deja de compartir (o se
            # queda sin cobertura), la web sigue enseñando el último estado
            codigo = getattr(exc, "code", None)
            sin_datos = False
            frenados = codigo in (403, 429)
            if frenados:
                # nos están frenando: retirarse un buen rato, no insistir
                fallos = max(fallos, 6)
                print(f"[poller] iGPSPORT devolvió {codigo}: esperando", flush=True)
            else:
                print(f"[poller] error: {str(exc)[:160]}", flush=True)
            merge_live({"extract_status": ("sin señal" if fallos > 3
                                           else "error: " + str(exc)[:120])})
        first = False
        # espera normal si todo va bien; si falla, el doble cada vez
        espera = POLL_SECONDS if fallos == 0 else min(
            ESPERA_MAXIMA, POLL_SECONDS * (2 ** min(fallos, 5)))
        # "La actividad aún no ha empezado" no es un error: si se pega el
        # enlace a las 08:15 y se espera hasta 5 min entre consultas, la web
        # tardaba eso en enterarse de que ya había salido. Tope de 1 min.
        # ⚠️ Con un fallo de red cualquiera se llegaba a esperar 5 min: al
        # volver la cobertura la web tardaba en enterarse. Solo un bloqueo de
        # verdad (403/429 sin datos) espera tanto; lo demás, 1 min como mucho,
        # y "aún sin datos", 20 s.
        if not frenados:
            espera = min(espera, 60)
        if sin_datos:
            espera = min(espera, 20)
        frenados = False
        stop_event.wait(espera)


# --- simulador de carrera --------------------------------------------------
# Recorre la ruta real a toda pastilla escribiendo en live.json lo mismo que
# escribiría el ciclocomputador. Sirve para ver moverse la foto, el trazado azul, el
# perfil y las métricas sin esperar al sábado.
simulador = {"thread": None, "stop": None}


def puntos_de_la_ruta():
    with open(os.path.join(ROOT, "route.geojson"), encoding="utf-8") as f:
        coords = json.load(f)["features"][0]["geometry"]["coordinates"]
    return [(lat, lon) for lon, lat in coords]


_aclarada = {"m": None, "p": []}


def ruta_aclarada():
    """Unos 600 puntos de la ruta principal (se piden cada 3 s: solo se relee si cambia). [] si no hay ruta que valga."""
    try:
        m = os.stat(os.path.join(ROOT, "route.geojson")).st_mtime_ns
        if _aclarada["m"] != m:
            _aclarada.update(p=herramienta("directos").aclarar(puntos_de_la_ruta(), 600), m=m)
        return _aclarada["p"]
    except (OSError, ValueError, KeyError, IndexError, TypeError):
        return []


def simular_loop(stop_event, segundos, puntos):
    total = len(puntos)
    inicio = time.time()
    hr_base, cad_base = 138, 82
    i = 0
    while not stop_event.is_set() and i < total:
        avance = (time.time() - inicio) / segundos      # 0 -> 1
        i = min(total - 1, int(avance * total))
        lat, lon = puntos[i]
        recorrido = (carrera().get("distancia_km") or 100) * (i / (total - 1))
        merge_live({
            "status_label": "SIMULACIÓN",
            "lat": lat, "lon": lon,
            "speed_kmh": round(22 + 8 * ((i % 37) / 37), 1),
            "speed_kmh_avg": 24.5,
            "hr": hr_base + (i % 25),
            "hr_avg": hr_base + 6,
            "cadence": cad_base + (i % 11),
            "cadence_avg": cad_base + 3,
            "dist_km": round(recorrido, 2),
            "extract_status": "simulación",
            "igpsport_at": datetime.now(timezone.utc).isoformat(),
            "data_at": datetime.now(timezone.utc).isoformat(),
        })
        if avance >= 1:
            break
        stop_event.wait(1)
    if not stop_event.is_set():
        merge_live({"status_label": "Finalizada (simulación)",
                    "finished_at": datetime.now(timezone.utc).isoformat()})


def parar_simulacion():
    if simulador["stop"] is not None:
        simulador["stop"].set()
    simulador["thread"] = None
    simulador["stop"] = None


def arrancar_simulacion(segundos=120):
    # la ruta se lee ANTES de poner la carrera en marcha: sin GPX el hilo moría
    # y quedaba una «carrera» empezada que bloqueaba el panel hasta un reset
    puntos = puntos_de_la_ruta()
    if len(puntos) < 2:
        raise ValueError("ruta sin puntos")
    parar_simulacion()
    stop_event = threading.Event()
    hilo = threading.Thread(target=simular_loop, args=(stop_event, segundos, puntos), daemon=True)
    simulador["thread"] = hilo
    simulador["stop"] = stop_event
    merge_live({"started_at": datetime.now(timezone.utc).isoformat(), "livetrack_url": None, "ruta_km": None,
                "finished_at": None})
    hilo.start()


poller_lock = threading.RLock()     # el panel y el vigilante no arrancan dos a la vez


def start_poller(url):
    with poller_lock:
        stop_previous_poller()
        stop_event = threading.Event()
        thread = threading.Thread(target=poll_loop, args=(url, stop_event), daemon=True)
        poller["thread"] = thread
        poller["stop"] = stop_event
        poller["url"] = url
        thread.start()


def stop_previous_poller():
    with poller_lock:
        if poller["stop"] is not None:
            poller["stop"].set()
        poller["thread"] = None
        poller["stop"] = None
        poller["url"] = None


# Lista blanca: cualquier otra cosa (server.py, los .sh de réplica, las
# configuraciones de keepalived con su auth_pass, __pycache__...) se responde
# como si no existiera.
EXTENSIONES_PUBLICAS = {
    ".html", ".css", ".js", ".json", ".geojson", ".webmanifest",
    ".png", ".jpg", ".jpeg", ".svg", ".ico", ".webp", ".txt", ".woff2",
}


PROXIES_CONFIANZA = {p.strip() for p in os.environ.get("SIGUEME_PROXIES", "").split(",") if p.strip()}
MAX_CONEXIONES = 400       # conexiones atendidas a la vez; la oleada de una carrera (medida con carga.py) es de unas decenas


MAX_SEGUNDOS = 300         # lo que puede durar una petición entera (subir un FIT de 40 MB con mala cobertura cabe)
MAX_POST_IP = 25           # envíos a la vez desde una misma dirección (los corredores de una operadora pueden compartirla)
_posts = {}
_posts_lock = threading.Lock()


class _Servidor(http.server.ThreadingHTTPServer):
    """Con tope de hilos: sin él, miles de conexiones abiertas a la vez (cada una con su hilo y sus
    20 s de espera) podían agotar la memoria de la Pi. Pasado el tope se cierra la conexión sin leerla."""
    _plazas = threading.BoundedSemaphore(MAX_CONEXIONES)
    _vivas = {}                    # conexión → cuándo empezó

    def process_request(self, request, client_address):
        if not self._plazas.acquire(blocking=False):
            self.shutdown_request(request)
            return
        super().process_request(request, client_address)

    def process_request_thread(self, request, client_address):
        self._vivas[request] = time.monotonic()
        try:
            super().process_request_thread(request, client_address)
        finally:
            self._vivas.pop(request, None)
            self._plazas.release()

    def handle_error(self, request, client_address):
        # quien se va a media petición (o al que se le corta por lento) no es un fallo: sin esto, 30 líneas de registro cada vez
        if not isinstance(sys.exc_info()[1], (ConnectionError, TimeoutError)):
            super().handle_error(request, client_address)

    def service_actions(self):
        # los 20 s de espera son por lectura: mandando un byte de vez en cuando se quedaba una plaza para siempre
        for s, t in list(self._vivas.items()):
            if time.monotonic() - t > MAX_SEGUNDOS:
                try:
                    s.shutdown(socket.SHUT_RDWR)
                except OSError:
                    pass


ESTILOS_WEB = '<link rel="stylesheet" href="/cartel.css?v=50"><link rel="stylesheet" href="/menu.css?v=6">'


def cabecera_web(actual=""):
    """La cabecera con el menú de las páginas que escribe el servidor (la lista de carreras y los errores)."""
    enlaces = "".join(f'<a href="{u}"{" aria-current=page" if u == actual else ""}>{t}</a>'
                      for u, t in (("/inicio", "Inicio"), ("/carreras/", "Carreras"), ("/rutas", "Rutas y relojes")))
    return ('<header class="barra"><a class="marca" href="/inicio" aria-label="Inicio"></a>'
            f'<nav class="pestanas-sitio" aria-label="Secciones">{enlaces}</nav>'
            '<nav class="cuenta" aria-label="Tu cuenta"><a href="/mis-rutas.html">Entrar</a></nav></header>')


class Handler(http.server.SimpleHTTPRequestHandler):
    server_version = "SiguemeCC"   # antes "SimpleHTTP/0.6 Python/3.x"
    sys_version = ""
    timeout = 20

    def send_error(self, code, message=None, explain=None):
        """Errores en español y con la cara de la web (la página por defecto,
        en inglés, delataba http.server)."""
        textos = {400: ("Petición no válida", "Algo en la dirección no está bien."),
                  404: ("Esta página no existe", "Puede que el enlace esté mal copiado o que ya se haya borrado."),
                  405: ("No permitido", "Esta acción no está permitida."),
                  500: ("Error del servidor", "Algo ha fallado. Prueba otra vez en un momento.")}
        titulo, texto = textos.get(code, ("Error", "No se ha podido atender la petición."))
        cuerpo = ('<!doctype html><html lang="es"><head><meta charset="utf-8"><meta name="robots" content="noindex">'
                  '<meta name="viewport" content="width=device-width,initial-scale=1"><meta name="theme-color" content="#0e1110">'
                  f'<title>{code} · {titulo} · Sígueme CC</title><link rel="icon" type="image/png" href="/favicon.png?v=4">{ESTILOS_WEB}'
                  f'</head><body class="cartel"><div class="campo">{cabecera_web()}<h1 class="gigante">{titulo}</h1>'
                  f'<div class="bajo"><p>{texto} <small>(error {code})</small></p></div></div>'
                  '<main><section class="oscuro"><div class="hero-botones" style="margin-top:18px"><a class="boton-hero" href="/inicio">Ir al inicio</a>'
                  '<a class="boton-hero claro" href="/carreras/">Ver las carreras</a></div></section></main>'
                  '<script src="/marca-usuario.js?v=30" defer></script></body></html>').encode()
        self.send_response(code, titulo)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(cuerpo)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        if getattr(self, "command", None) != "HEAD":
            self.wfile.write(cuerpo)

    def ip_cliente(self):
        """IP real: detrás del túnel de Cloudflare todas llegan desde una IP
        privada; ahí (y solo ahí) se cree a CF-Connecting-IP. Así el freno a la
        fuerza bruta es por persona y un atacante no bloquea al dueño."""
        directa = self.client_address[0]
        try:
            privada = ipaddress.ip_address(directa).is_private
            # con SIGUEME_PROXIES (IP de las máquinas que llevan el túnel, separadas por comas) la cabecera solo
            # vale si llega de una de ellas o de esta misma máquina; sin ella, de cualquier IP privada (como antes).
            # Así un equipo de la red de casa no puede inventarse la IP para saltarse el freno de claves.
            if privada and PROXIES_CONFIANZA and not (
                    ipaddress.ip_address(directa).is_loopback or directa in PROXIES_CONFIANZA
                    or directa == self.request.getsockname()[0]):
                privada = False
            real = self.headers.get("CF-Connecting-IP", "").strip()
            if privada and real:
                ipaddress.ip_address(real)
                return _clave_ip(real)
        except ValueError:
            pass
        return _clave_ip(directa)

    def mismo_origen(self):
        """Protección CSRF: un navegador siempre manda Origin (o Referer) en un
        POST; si viene de otra web, fuera."""
        origen = self.headers.get("Origin") or self.headers.get("Referer") or ""
        if not origen:
            return None                       # sin cabecera: no es un navegador
        return urlparse(origen).netloc == self.headers.get("Host", "")
    # una conexión que no manda nada no se queda un hilo para siempre

    def _ruta(self):
        """Ruta pedida, decodificada y normalizada ("/./admin.html", "//admin.html"
        o "%61dmin.html" son "/admin.html": si no, se saltaban las cabeceras)."""
        crudo = unquote(self.path.split("?")[0].split("#")[0])
        return "/" + posixpath.normpath(crudo).lstrip("/") if crudo.strip("/") else "/"

    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=ROOT, **kwargs)

    def _ruta_publica(self):
        if "\x00" in unquote(self.path):
            return False
        if self.path.split("?")[0].endswith("/") and self.path.split("?")[0] != "/":
            return False                 # nada de listados de directorio
        ruta = self._ruta()
        if ruta in ("/", "/index.html"):
            return True
        return self._ruta_permitida(ruta)

    @staticmethod
    def _ruta_permitida(ruta):
        # nada de carpetas o ficheros ocultos (.git, .vscode…)
        if any(trozo.startswith(".") for trozo in ruta.split("/")):
            return False
        if ruta.lower().split("/")[1] in ("invitados", "directos", "herramientas", "pruebas", "despliegue", "android"):
            return False                 # datos de la gente y código: nunca se sirven como fichero
        if ruta.lower().rsplit("/", 1)[-1] == "avisos.json":
            return False                 # el plan de la pulsera: la app lo pide por /api/plan con su identificador
        return os.path.splitext(ruta)[1].lower() in EXTENSIONES_PUBLICAS

    def _gps(self, cuerpo=b""):
        _, _, query = self.path.partition("?")
        ip = self.ip_cliente()
        with gps_fallos_lock:
            n, t0 = gps_fallos.get(ip, (0, 0))
            if time.time() - t0 > 60:
                n, t0 = 0, time.time()
            if n >= 120:                    # muchos identificadores malos en un minuto: a esperar, sin mirar más
                self._send_json(429, {"error": "demasiados intentos"})
                return
        try:
            ident, puntos = puntos_traccar(query, cuerpo)
        except Exception as exc:
            print(f"[gps] petición ilegible: {exc!r}", flush=True)
            self._send_json(400, {"error": "petición no válida"})
            return
        # recién encendida (vuelve la luz) y aún sin hora buena: esos puntos se apuntarían todos a la misma. Que el móvil los guarde
        if puntos and hora_dudosa() and max(p["t0"] for p in puntos) > time.time() + 120:
            return self._send_json(503, {"error": "el servidor aún no tiene la hora: reintenta"})
        # desde 30 malos se frena, pero solo a los malos: dos móviles de una carrera borrada dejaban sin mandar a los de su misma red
        malo = (429, {"error": "demasiados intentos"}) if n >= 30 else (403, {"error": "identificador incorrecto"})
        if str(ident or "").startswith("dir-"):        # un corredor de una carrera en directo (v1.54): su carrera
            try:
                for p in puntos:
                    p.pop("t0", None)
                hecho = herramienta("directos").recibir(ROOT, ident, puntos)
                if not hecho:                                       # una vez más: que un móvil bueno no reciba un 403 por un despiste
                    time.sleep(0.15)
                    hecho = herramienta("directos").recibir(ROOT, ident, puntos)
                if hecho and ident in espejos_del_dueno():          # el móvil del dueño: también vale para la página principal
                    with gps_lock:
                        recibir_gps([dict(p) for p in puntos])
            except OSError as exc:                                  # tarjeta llena o con errores: que el móvil los guarde y reintente
                print(f"[directo] no se pudo guardar: {exc!r}", flush=True)
                _puntos_vistos.clear()
                return self._send_json(503, {"error": "no se pudo guardar: reintenta"})
            except Exception as exc:
                print(f"[directo] error con {len(puntos)} puntos: {exc!r}", flush=True)
                hecho = True                 # 200 igual: si no, el móvil reintenta ese lote para siempre
            if not hecho:
                with gps_fallos_lock:
                    if len(gps_fallos) > 2000:
                        gps_fallos.clear()
                    gps_fallos[ip] = (n + 1, t0)
                self._send_json(*malo)
                return
            # la app lo dice en pantalla: retirado desde la web, seguía poniendo «Enviando ✓» y gastando batería
            self._send_json(200, dict({"ok": True, "puntos": len(puntos)}, **({"estado": hecho} if hecho in ("retirado", "en_meta") else {})))
            return
        clave = clave_gps()
        if not clave or not ident or not compare_digest(str(ident).encode(), clave.encode()):
            with gps_fallos_lock:
                if len(gps_fallos) > 2000:
                    gps_fallos.clear()
                gps_fallos[ip] = (n + 1, t0)
            # El panel avisa: con el identificador mal copiado, Traccar o el
            # reloj mandaban y la web no se movía, sin pista de por qué. Solo
            # la hora (live.json es público) y como mucho una vez por minuto.
            # (solo si trae identificador: un escáner cualquiera sin él no avisa)
            if puntos and ident and time.time() - rechazo["t"] > 60:
                rechazo["t"] = time.time()
                merge_live({"gps_rechazado_at": datetime.now(timezone.utc).isoformat()})
            self._send_json(*malo)
            return
        if puntos:
            copia = [dict(p) for p in puntos]                       # recibir_gps recorta la lista: se copia antes
            for ident_dir in espejos_del_dueno():                   # y su corredor en la carrera compartida, si hay
                try:
                    herramienta("directos").recibir(ROOT, ident_dir, [dict(p) for p in copia])
                except Exception as exc:
                    print(f"[espejo] {exc!r}", flush=True)
            try:
                with gps_lock:
                    recibir_gps(puntos)
            except OSError as exc:
                # sin poder guardar (tarjeta llena), un 200 le haría borrar de su cola puntos que no tenemos
                print(f"[gps] no se pudo guardar: {exc!r}", flush=True)
                _puntos_vistos.clear()               # al reintentar no son «repetidos»
                return self._send_json(503, {"error": "no se pudo guardar: reintenta"})
            except Exception as exc:
                # contestar igual: si no, el móvil reintenta ese lote para siempre
                print(f"[gps] error procesando {len(puntos)} puntos: {exc!r}", flush=True)
        # Traccar solo borra los puntos de su cola si le contestamos 200
        self._send_json(200, {"ok": True, "puntos": len(puntos)})

    def do_GET(self):
        if self.path.startswith("/api/gps"):
            if not soy_titular():                    # igual que por POST: la réplica borraría esos puntos
                return self._send_json(503, {"error": "esta Pi no es la titular: reintenta"})
            self._gps()
            return
        crudo = self.path.split("?")[0]
        if crudo == "/api/sesion":                   # «¿ya hay sesión en el panel?» sin un 403 en la consola de quien aún no ha entrado
            return self._send_json(200, {"sesion": bool(sesion_valida(self.headers.get("Cookie")))}, cache="no-store")
        if crudo == "/api/push/clave":
            c = herramienta("avisos_web").clave_publica()
            return self._send_json(200, {"clave": c or None})      # sin avisos montados: clave null (sin 404 en la consola)
        if crudo == "/api/reloj.gpx":
            return self._gpx_reloj()
        if crudo == "/rutas.html":
            return self._redirigir("/mis-rutas.html", 301)       # el espacio del invitado se llama /mis-rutas.html
        if crudo == "/app.html":
            return self._pagina("app.html")
        if re.fullmatch(r"/(inicio|rutas|pulseras|privacidad|d/[0-9a-f]{10}|r/[0-9a-f]{12})/", crudo):      # la barra que se cuela al copiar un enlace
            q = urlparse(self.path).query
            return self._redirigir(crudo[:-1] + ("?" + q if q else ""), 301)
        if crudo in ("/inicio.html", "/pulseras.html", "/ruta.html", "/privacidad.html"):   # plantillas: tal cual, saldría {{SITIO}}
            return self._redirigir({"/inicio.html": "/inicio", "/pulseras.html": "/pulseras", "/ruta.html": "/rutas",
                                     "/privacidad.html": "/privacidad"}[crudo], 301)
        if crudo in ("/api/rutas-publicas", "/api/ruta-publica", "/api/ruta-publica/reloj.gpx", "/api/carreras"):
            return self._publico_get(crudo)
        if crudo == "/api/directo/parciales":
            q = parse_qs(urlparse(self.path).query)
            try:
                r = herramienta("directos").parciales(ROOT, (q.get("id") or [""])[0], (q.get("cid") or [""])[0])
            except ValueError:
                r = None
            return self._send_json(200 if r is not None else 404, {"parciales": r} if r is not None else {"error": "no existe"},
                                   cache="public, max-age=10, s-maxage=10")
        if crudo == "/api/directo":
            p = herramienta("directos").publico(ROOT, (parse_qs(urlparse(self.path).query).get("id") or [""])[0])
            return self._send_json(200 if p else 404, p or {"error": "esa carrera no existe"}, cache="public, max-age=5, s-maxage=5")
        m_gpxd = re.fullmatch(r"/d/([0-9a-f]{10})/ruta\.gpx", crudo)
        if m_gpxd:
            c = herramienta("directos").carrera(ROOT, m_gpxd.group(1))
            try:
                cuerpo = herramienta("gpx_reloj").generar(c["nombre"], c["coords"], c.get("perfil") or [], (), c.get("subidas") or []).encode("utf-8") if c else None
            except (ValueError, KeyError, TypeError):
                cuerpo = None
            if not cuerpo:
                return self._send_json(404, {"error": "esa carrera no existe"})
            nombre = nombre_fichero(c["nombre"]) or "ruta"
            self.send_response(200)
            self.send_header("Content-Type", "application/gpx+xml; charset=utf-8")
            self.send_header("Content-Disposition", f'attachment; filename="{nombre}-reloj.gpx"')
            self.send_header("Content-Length", str(len(cuerpo)))
            self.send_header("Cache-Control", "public, max-age=300")
            self.end_headers()
            if self.command != "HEAD":
                self.wfile.write(cuerpo)
            return
        m_foto = re.fullmatch(r"/d/([0-9a-f]{10})/foto/([0-9a-f]{8})\.png", crudo)
        if m_foto:
            ruta_f = herramienta("directos").ruta_foto(ROOT, m_foto.group(1), m_foto.group(2))
            if not ruta_f:
                return self._send_json(404, {"error": "sin foto"})
            with open(ruta_f, "rb") as f:
                cuerpo = f.read()
            self.send_response(200)
            self.send_header("Content-Type", "image/png")
            self.send_header("Content-Length", str(len(cuerpo)))
            self.send_header("Cache-Control", "public, max-age=300")            # poco: «Quitar mi foto» tiene que notarse
            self.send_header("Cloudflare-CDN-Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.end_headers()
            if self.command != "HEAD":
                self.wfile.write(cuerpo)
            return
        m_dir = re.fullmatch(r"/d/([0-9a-f]{10})", crudo)
        if m_dir:
            c = herramienta("directos").carrera(ROOT, m_dir.group(1))
            acabada = bool(c) and herramienta("directos").publico(ROOT, c["id"])["estado"] == "terminada"
            return self._pagina("directo.html", {"TITULO": c["nombre"] if c else "Carrera no disponible", "ESTADO": "resultado" if acabada else "en directo",
                                                 "DESC": "La clasificación, con el recorrido y el tiempo de cada corredor." if acabada
                                                 else "Síguela en directo: el mapa con cada corredor y su tiempo."}, 200 if c else 404)
        if crudo == "/inicio":
            return self._pagina("inicio.html")
        if crudo == "/pulseras":
            return self._pagina("pulseras.html")
        if crudo == "/rutas":
            return self._pagina("rutas.html")
        if crudo == "/privacidad":
            q = leer_json("privacidad.json")             # quién responde y cómo escribirle: de cada instalación, no del repositorio
            q = q if isinstance(q, dict) else {}
            return self._pagina("privacidad.html", {"RESPONSABLE": str(q.get("responsable") or "La persona que lleva esta web")[:120],
                                                    "CONTACTO": str(q.get("contacto") or "la persona que te pasó el enlace")[:160], "DIAS": DIAS_PUNTOS}, correo=True)
        if crudo == "/.well-known/security.txt":
            hasta = (datetime.now(timezone.utc) + timedelta(days=180)).strftime("%Y-%m-%dT00:00:00Z")
            cuerpo = (f"Contact: https://github.com/odegaard12/Sigueme-CC-Running/security/advisories/new\nExpires: {hasta}\n"
                      "Preferred-Languages: es, gl, en\n").encode()
            self.send_response(200)
            self.send_header("Content-Type", "text/plain; charset=utf-8")
            self.send_header("Content-Length", str(len(cuerpo)))
            self.end_headers()
            if self.command != "HEAD":
                self.wfile.write(cuerpo)
            return
        if crudo == "/ruta-carrera.gpx":
            return self._gpx_publico(ROOT)
        m_ruta = re.fullmatch(r"/r/([0-9a-f]{12})", crudo)
        if m_ruta:
            return self._pagina_ruta(m_ruta.group(1))
        if crudo.startswith("/api/invitado/"):
            return self._invitado_get(crudo)
        ruta = self._ruta()
        if ruta == "/carreras":
            return self._indice_carreras()
        m = SLUG_RE.match(ruta)
        if m and os.path.isdir(os.path.join(ARCHIVO_DIR, m.group(1))):
            if not m.group(2) and not crudo.endswith("/"):
                return self._redirigir("/" + m.group(1) + "/", 301)   # sin la barra, los enlaces relativos fallan
            return self._servir_archivada(m.group(1), (m.group(2) or "/").lstrip("/"))
        if ruta == "/" and not directo_ahora() and not os.path.exists(os.path.join(ROOT, "resultado.json")):
            return self._pagina("inicio.html")          # sin carrera para hoy: la portada son las rutas
        if ruta in ("/", "/index.html") and "?previa" not in self.path and not os.path.exists(os.path.join(ROOT, "resultado.json")):
            espejo = directo_espejo()
            if espejo:                                      # una sola página por carrera: la que tiene a todos los que corren
                return self._redirigir("/d/" + espejo, 302)
        if ruta in ("/", "/index.html") and not hay_carrera_en_marcha() and not directo_ahora() \
                and not os.path.exists(os.path.join(ROOT, "resultado.json")) and "?previa" not in self.path:
            # sin carrera en marcha: la portada lleva al último resultado (302,
            # no 301: cuando empiece la siguiente carrera, la portada será ella)
            archivadas = carreras_archivadas()
            if archivadas:
                return self._redirigir("/" + archivadas[0][0] + "/", 302)
        if not self._ruta_publica():
            self.send_error(404, "Not Found")
            return
        ruta = self._ruta()
        if ruta == "/live.json":
            d = live_publico()
            if not d["en_marcha"]:                          # la que corre es de varios: el «En directo» de arriba lleva a ella
                vivas = herramienta("directos").corriendo(ROOT)
                d["directo"] = None if not vivas else f"/d/{vivas[0]}" if len(vivas) == 1 else "/carreras/"
            self._send_json(200, d, cache="public, max-age=3, s-maxage=3")
            return
        if ruta == "/resultado.json" and not os.path.exists(os.path.join(ROOT, "resultado.json")):
            # sin resultado todavía: «null», no un 404 (que salía en rojo en la consola de cada visitante)
            self._send_json(200, None, cache="public, max-age=30, s-maxage=30")
            return
        if ruta in ("/", "/index.html") and os.path.exists(os.path.join(ROOT, "resultado.json")):
            self._index_resultado()
            return
        if ruta in ("/", "/index.html"):
            self._index_vivo()
            return
        super().do_GET()

    def _index_vivo(self):
        """index.html con og:url y og:image del dominio de quien la sirve: la
        vista previa de WhatsApp sale con TU dominio, no con uno escrito a mano."""
        with open(os.path.join(ROOT, "index.html"), encoding="utf-8") as f:
            html = f.read()
        host = self.headers.get("Host", "")
        if re.fullmatch(r"[A-Za-z0-9.-]+(:\d{1,5})?", host):
            html = re.sub(r'(<meta property="og:url" content=")[^"]*', lambda m: m.group(1) + f"https://{host}/", html, count=1)
            html = re.sub(r'(<meta property="og:image" content=")[^"]*', lambda m: m.group(1) + f"https://{host}/og.jpg", html, count=1)
        cuerpo = html.encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(cuerpo)))
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(cuerpo)

    def _redirigir(self, destino, codigo):
        self.send_response(codigo)
        self.send_header("Location", destino)
        self.send_header("Content-Length", "0")
        self.end_headers()

    def _servir_fichero(self, ruta_fichero):
        with open(ruta_fichero, "rb") as f:
            cuerpo = f.read()
        tipo = mimetypes.guess_type(ruta_fichero)[0] or "application/octet-stream"
        if tipo.startswith("text/") or tipo in ("application/javascript", "application/json"):
            tipo += "; charset=utf-8"
        self.send_response(200)
        self.send_header("Content-Type", tipo)
        self.send_header("Content-Length", str(len(cuerpo)))
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(cuerpo)

    def _servir_archivada(self, slug, nombre):
        """/<slug>/X: X de la carpeta de la carrera si lo tiene (sus datos);
        si no, el de la web (app.js, estilos, librería)."""
        if nombre in ("", "index.html"):
            return self._index_resultado(os.path.join(ARCHIVO_DIR, slug), slug)
        if nombre == "ruta-carrera.gpx":
            return self._gpx_publico(os.path.join(ARCHIVO_DIR, slug), slug)
        if ".." in nombre or nombre.startswith(".") or os.path.splitext(nombre)[1].lower() not in EXTENSIONES_PUBLICAS:
            return self.send_error(404)
        if nombre.lower() == "avisos.json":
            return self.send_error(404)
        propio = os.path.join(ARCHIVO_DIR, slug, nombre)
        if "/" not in nombre and os.path.isfile(propio):
            return self._servir_fichero(propio)
        if nombre == "live.json":                    # carrera archivada: ya terminó
            return self._send_json(200, {"status_label": "Finalizada"}, cache="public, max-age=300")
        if nombre == "admin.html" or nombre in ("resultado.json", "carrera.json"):
            return self.send_error(404)
        if not self._ruta_permitida("/" + nombre):
            return self.send_error(404)
        web = os.path.join(ROOT, nombre)
        if os.path.isfile(web):
            return self._servir_fichero(web)
        return self.send_error(404)

    def _indice_carreras(self):
        esc = lambda t: str(t).replace("&", "&amp;").replace("<", "&lt;").replace('"', "&quot;")
        filas = []
        for slug, c, r in carreras_archivadas():
            f = str(c.get("fecha") or "")
            fecha = (f"{int(f[8:10])} {'ene feb mar abr may jun jul ago sep oct nov dic'.split()[int(f[5:7]) - 1]} {f[:4]}"
                     if re.match(r"^\d{4}-(0[1-9]|1[0-2])-\d{2}$", f) else f)
            tiempo = _hm(r.get("tiempo_oficial_s"))
            dist = c.get("distancia_km") or r.get("distancia_km")      # la oficial, como en la portada
            km = f"{round(float(dist), 1):g}".replace(".", ",") if dist else ""
            des = c.get("desnivel_m") or r.get("desnivel_m")           # el de la ruta, como en la portada
            des = f"{int(des):,}".replace(",", ".") if des else ""
            # una ficha grande por carrera, como la tarjeta de la portada
            cifras = "".join(f'<div class="cifra"><b>{esc(v)}</b><span>{u}</span></div>' for v, u in ((km, "KM"), (des, "D+"), (tiempo, "TIEMPO")) if v)
            enlace, dibujo = f"/{esc(slug)}/", traza_svg(slug)
            con_ruta = dibujo.startswith("<svg")                # sin recorrido no hay GPX que bajar ni dibujo que enseñar
            filas.append(f'<article class="hero-tarj ficha-grande"><div class="hero-txt">'
                         f'<span class="pill-hero">{esc(" · ".join(x for x in (fecha, c.get("lugar", "")) if x))}</span>'
                         f'<h2 class="hero-titulo"><a href="{enlace}">{esc(c.get("nombre") or slug)}</a></h2>'
                         f'<div class="hero-cifras">{cifras}</div><div class="hero-botones"><a class="boton-hero" href="{enlace}">Ver el resultado ▶</a>'
                         + (f'<a class="boton-hero claro" href="{enlace}ruta-carrera.gpx" download>Bajar el GPX</a>' if con_ruta else '') + '</div></div>'
                         + (f'<a class="hero-traza" href="{enlace}" tabindex="-1" aria-hidden="true">{dibujo}</a>' if con_ruta else '') + '</article>')
        sitio = esc(os.environ.get("SIGUEME_SITIO") or nombre_sitio(re.sub(r":\d+$", "", self.headers.get("Host", ""))))
        live = read_live()          # «en directo» solo si de verdad corre (una carrera preparada para otro día no lo está)
        en_marcha = '<a class="aviso" href="/">En directo: ' + esc(carrera().get("nombre") or "la carrera") + '<small>Sigue la carrera</small></a>' if corriendo_ahora(live) else ""
        dm, filas_dir = herramienta("directos"), []
        archivadas = {(c.get("fecha"), c.get("hora_salida")) for _, c, _ in carreras_archivadas()}
        def repetida(id_):       # la misma carrera del dueño ya sale arriba, archivada; las de los invitados de ese día, no
            c = dm.carrera(ROOT, id_) or {}
            return (c.get("fecha"), c.get("hora_salida")) in archivadas and any(x.get("usuario") == "dueno" for x in c.get("corredores", []))
        todas_dir = [p for p in (dm.publico(ROOT, i) for i in dm._ids(ROOT) if not repetida(i)) if p]
        terminadas = [p for p in todas_dir if p["estado"] == "terminada"]
        espejo = directo_espejo() if en_marcha else None          # la misma carrera: ya sale en el aviso de arriba
        # con el móvil ya encendido en la salida cuenta como directo, pero aún no corre nadie (lo mismo que dice la portada)
        en_marcha += "".join(f'<a class="aviso" href="/d/{esc(p["id"])}">'
                             + (f'A punto de salir: {esc(p["nombre"])}<small>Sale a las {esc(p["hora_salida"])}</small></a>' if time.time() < p["salida_ts"]
                                else f'En directo: {esc(p["nombre"])}<small>Sigue la carrera</small></a>')
                             for p in todas_dir if p["estado"] == "en_directo" and p["id"] != espejo)
        for p in sorted(terminadas, key=lambda x: -x["salida_ts"]):
            f = str(p.get("fecha") or "")
            fecha = (f"{int(f[8:10])} {'ene feb mar abr may jun jul ago sep oct nov dic'.split()[int(f[5:7]) - 1]} {f[:4]}"
                     if re.match(r"^\d{4}-(0[1-9]|1[0-2])-\d{2}$", f) else f)
            con_tiempo = [g for g in p["corredores"] if g.get("tiempo_s") and g["situacion"] == "en_meta"]
            km = f"{round(float(p['distancia_km']), 1):g}".replace(".", ",") if p.get("distancia_km") else ""
            des = f"{int(p['desnivel_m']):,}".replace(",", ".") if p.get("desnivel_m") else ""
            mejor = _hm(min(g["tiempo_s"] for g in con_tiempo)) if con_tiempo else ""
            cifras = "".join(f'<div class="cifra"><b>{esc(v)}</b><span>{u}</span></div>' for v, u in ((km, "KM"), (des, "D+"), (mejor, "MEJOR")) if v)
            gente = " · ".join(esc(g["nombre"]) + (" " + _hm(g["tiempo_s"]) if g in con_tiempo else (" retirado" if g["situacion"] == "retirado" else ""))
                               for g in p["corredores"])
            enlace = f"/d/{esc(p['id'])}"
            filas_dir.append(f'<article class="hero-tarj ficha-grande"><div class="hero-txt">'
                             f'<span class="pill-hero">{esc(fecha)} · {len(p["corredores"])} {"corredor" if len(p["corredores"]) == 1 else "corredores"}</span>'
                             f'<h2 class="hero-titulo"><a href="{enlace}">{esc(p["nombre"])}</a></h2>'
                             f'<div class="hero-cifras">{cifras}</div><p class="hero-linea">{gente}</p>'
                             f'<div class="hero-botones"><a class="boton-hero" href="{enlace}">Ver la carrera ▶</a>'
                             f'<a class="boton-hero claro" href="{enlace}/ruta.gpx" download>Bajar el GPX</a></div></div>'
                             f'<a class="hero-traza" href="{enlace}" tabindex="-1" aria-hidden="true">{traza_svg("", p.get("ruta"))}</a></article>')
        n = len(filas) + len(filas_dir)
        if filas_dir:
            filas += ['<h2 class="sec-tit">Carreras con varios corredores</h2>'] + filas_dir
        bajo = (f'{n} {"carrera" if n == 1 else "carreras"} con su recorrido, su tiempo y la repetición.' if n
                else 'Aquí quedan las carreras terminadas, con su recorrido, su tiempo y la repetición.')
        html = ('<!doctype html><html lang="es"><head><meta charset="utf-8">'
                '<meta name="viewport" content="width=device-width,initial-scale=1"><meta name="theme-color" content="#0e1110">'
                f'<title>Carreras · {sitio}</title><meta name="description" content="Todas las carreras seguidas con Sígueme CC">'
                '<link rel="icon" type="image/png" href="/favicon.png?v=4">'
                f'{ESTILOS_WEB}'
                '</head><body class="cartel"><div class="campo">'
                f'{cabecera_web("/carreras/")}'
                '<h1 class="gigante">Carreras</h1>'
                f'<div class="bajo"><p>{bajo}</p></div></div>'
                f'<main>{en_marcha}<section class="oscuro" aria-label="Todas las carreras" data-buscar="carrera">'
                f'{"".join(filas) or "<p class=vacio>Todavía no hay carreras archivadas.</p>"}</section></main>'
                f'<footer class="pie"></footer><script src="/marca-usuario.js?v=30" defer></script></body></html>').encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(html)))
        self.end_headers()
        self.wfile.write(html)

    def _index_resultado(self, base=ROOT, slug=None):
        """Con resultado.json, el título, la descripción y la vista previa del
        enlace dicen "Resultado" (los buscadores y WhatsApp no ejecutan JS).
        En una carrera archivada, además, la web no sondea (meta archivo)."""
        try:
            with open(os.path.join(base, "resultado.json"), encoding="utf-8") as f:
                r = json.load(f)
            try:
                with open(os.path.join(base, "carrera.json"), encoding="utf-8") as f:
                    c = json.load(f)
            except (OSError, ValueError):
                c = {}
            nombre = c.get("nombre") or r.get("carrera") or "la carrera"
            dist = c.get("distancia_km") or r.get("distancia_km")      # la oficial, como en «Carreras»: por WhatsApp salía la del reloj
            hechos = [f"terminada en {_hm(r['tiempo_oficial_s'])}" if r.get("tiempo_oficial_s") else "terminada"]
            hechos += [f"{round(float(dist), 1):g} km".replace(".", ",")] if dist else []
            desc = f"{nombre}: {' · '.join(hechos)}"
            with open(os.path.join(ROOT, "index.html"), encoding="utf-8") as f:
                html = f.read()
            titulo = f"Resultado · {nombre}"
            esc = lambda t: t.replace("&", "&amp;").replace('"', "&quot;").replace("<", "&lt;")
            html = re.sub(r"<title>.*?</title>", lambda _: f"<title>{esc(titulo)}</title>", html, count=1)
            html = re.sub(r'(<meta property="og:title" content=")[^"]*', lambda x: x.group(1) + esc(titulo), html, count=1)
            html = re.sub(r'(<meta property="og:description" content=")[^"]*', lambda x: x.group(1) + esc(desc), html, count=1)
            html = re.sub(r'(<meta name="description" content=")[^"]*', lambda x: x.group(1) + esc(desc), html, count=1)
            if slug:
                url = f"https://{self.headers.get('Host', '')}/{slug}/"
                html = re.sub(r'(<meta property="og:url" content=")[^"]*', lambda x: x.group(1) + esc(url), html, count=1)
                html = html.replace("<head>", '<head>\n<meta name="archivo" content="1">', 1)
                try:
                    html = self._resultado_puesto(html, c, r, esc)
                except (TypeError, ValueError):       # un dato raro en el fichero: la página sale sin adelantar nada, como siempre
                    pass
            cuerpo = html.encode("utf-8")
        except (OSError, ValueError):
            return super().do_GET()
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(cuerpo)))
        self.end_headers()
        self.wfile.write(cuerpo)

    @staticmethod
    def _resultado_puesto(html, c, r, esc):
        """El título, las cifras y el aviso del resultado, ya escritos (los mismos textos que app.js): la página salía como «En directo»
        y, al llegar los datos, todo bajaba de golpe."""
        def pon(id_, texto):
            nonlocal html
            html = re.sub(rf'(id="{id_}"[^>]*>)[^<]*', lambda m: m.group(1) + esc(str(texto)), html, count=1)
        tiempo = _hm(r.get("tiempo_oficial_s"))
        if not tiempo:
            return html
        if c.get("nombre"):
            pon("titulo-cd", c["nombre"])
        dist, des = r.get("distancia_km") or c.get("distancia_km"), r.get("desnivel_m") or c.get("desnivel_m")
        km = f"{float(dist):.1f}".replace(".", ",") if dist else ""
        try:
            llegada = datetime.fromisoformat(r["llegada"]).astimezone(ZoneInfo(c.get("zona_horaria") or "Europe/Madrid")).strftime("%H:%M")
        except (KeyError, TypeError, ValueError, OSError):
            llegada = ""
        pon("aviso-titulo", f"Terminada en {tiempo}")
        pon("aviso-sub", " · ".join(x for x in (f"{km} km" if km else "", f"llegada a las {llegada}" if llegada else "") if x))
        pon("stat-limite", tiempo)
        pon("live-updated", "Datos del " + ("ciclocomputador" if c.get("bici") else "reloj"))
        if km:
            pon("stat-dist", km)
        if des:
            pon("stat-gain", f"{round(float(des)):,}".replace(",", "."))
        limite = f"{float(c['limite_h']):g}".replace(".", ",") if c.get("limite_h") else ""
        return (html.replace("<i>para completar</i>", f"<i>{f'de {limite} h' if limite else 'de tiempo'}</i>", 1)
                .replace('id="aviso-resultado" hidden', 'id="aviso-resultado"', 1)
                .replace('<span class="pill-estado sin-saber" id="pill-estado">&nbsp;', '<span class="pill-estado meta" id="pill-estado">Resultado', 1))

    def do_HEAD(self):
        """Igual que GET (mismo estado y cabeceras) pero sin cuerpo: antes las páginas que arma el servidor
        (/d/…, /inicio, cada carrera) contestaban 404 a HEAD y los comprobadores de enlaces las daban por rotas."""
        real = self.wfile
        self._solo_cabeceras = True
        try:
            self.do_GET()
        finally:
            self._solo_cabeceras = False
            self.wfile = real

    def send_header(self, clave, valor):
        if clave.lower() == "cache-control":
            if getattr(self, "_con_cache", False):       # ya hay una: dos órdenes distintas en la misma respuesta se anulan entre sí
                return
            self._con_cache = True
        super().send_header(clave, valor)

    def send_response(self, *a, **k):
        self._con_cache = False
        super().send_response(*a, **k)

    def end_headers(self):
        # El navegador se quedaba con el css/js viejo y el usuario veía la web
        # rota después de desplegar. Con no-cache revalida siempre: para
        # ficheros de 16 KB no cuesta nada y evita enseñar una versión antigua.
        ruta = self._ruta() if hasattr(self, "path") else ""
        if ruta.startswith("/lib/"):
            # la librería lleva la versión en el nombre y no cambia nunca: sin
            # esto, Cloudflare preguntaba a la Pi en cada visita (REVALIDATED)
            self.send_header("Cache-Control", "public, max-age=31536000, immutable")
        elif ruta == "/admin.html":
            self.send_header("Cache-Control", "no-store")
        elif ruta.endswith((".html", ".css", ".js", ".json", ".geojson", "/")) or "." not in ruta:      # sin nada, el navegador decide por su cuenta cuánto la guarda
            self.send_header("Cache-Control", "no-cache, must-revalidate")
        # buenas prácticas: que nadie meta la web en un iframe ajeno, que el
        # navegador no "adivine" tipos, y no regalar la URL al salir
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("X-Frame-Options", "SAMEORIGIN")
        self.send_header("Referrer-Policy", "strict-origin-when-cross-origin")
        self.send_header("Permissions-Policy", "camera=(), microphone=(), geolocation=(), payment=()")
        self.send_header("Strict-Transport-Security", "max-age=31536000")
        self.send_header("Cross-Origin-Opener-Policy", "same-origin")      # una web que nos abra no puede tocar nuestra ventana
        if ruta == "/admin.html":
            # el panel solo habla con su propio servidor y no sale en Google
            self.send_header("Content-Security-Policy",
                             "default-src 'self'; script-src 'none'; "
                             "style-src 'self' 'unsafe-inline'; img-src 'self' data: blob:; "
                             "connect-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'self'")
            self.send_header("X-Robots-Tag", "noindex, nofollow")
        elif csp_web():
            self.send_header("Content-Security-Policy", csp_web())
        if ruta == "/mis-rutas.html":
            self.send_header("X-Robots-Tag", "noindex, nofollow")   # el espacio de invitados no sale en Google
        super().end_headers()
        if getattr(self, "_solo_cabeceras", False):
            import io
            self.wfile = io.BytesIO()       # HEAD: lo que venga detrás de las cabeceras no sale

    def _send_json(self, status, payload, cookie=None, cache="no-store", galleta="adm", extras=()):
        body = json.dumps(payload).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Cache-Control", cache)
        # Secure solo si llega por https (Cloudflare); por la red de casa
        # (http) el navegador no guardaría una cookie Secure
        https = "https" in (self.headers.get("X-Forwarded-Proto", "") + self.headers.get("Cf-Visitor", ""))
        # extras: más cookies en la misma respuesta. El dueño tiene DOS sesiones (panel y «Mis carreras»): una entrada abre las dos y una salida cierra las dos
        for valor, nombre in (([(cookie, galleta)] if cookie is not None else []) + list(extras)):
            horas = {"inv": INV_SESION_HORAS, "disp": DISP_DIAS * 24}.get(nombre, SESION_HORAS)
            self.send_header("Set-Cookie", f"{nombre}={valor}; Path={'/api/invitado' if nombre == 'inv' else '/api'}; HttpOnly; SameSite=Strict"
                             + ("; Secure" if https else "")
                             + (f"; Max-Age={horas * 3600}" if valor else "; Max-Age=0"))
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    @staticmethod
    def hora_a_iso(hhmm):
        """'08:30' -> instante UTC de HOY a esa hora local del servidor.

        Odegaard12 enciende el GPS en la salida (08:15) pero la carrera arranca a
        las 08:30; sin esto el cronómetro de la web iría 15 min adelantado."""
        try:
            h, m = [int(x) for x in str(hhmm).strip().split(":")[:2]]
        except Exception:
            return None
        if not (0 <= h < 24 and 0 <= m < 60):
            return None
        local = datetime.now(zona_carrera()).replace(
            hour=h, minute=m, second=0, microsecond=0)
        return local.astimezone(timezone.utc).isoformat()

    @staticmethod
    def _salida_iso(hora):
        """El instante de salida a esa hora. Cerca de la medianoche manda el día de la carrera: EMPEZAR a las 23:45 para salir a las
        00:00 es del día siguiente, y pegar el enlace a las 00:30 de una que salió a las 22:00, del anterior."""
        inicio, oficial = Handler.hora_a_iso(hora) if hora else None, salida_oficial()
        if inicio and oficial and hora == carrera().get("hora_salida") and sigue_su_dia(oficial):
            return oficial.astimezone(timezone.utc).isoformat()
        return inicio

    def hora_de_llegada(self, data, actual):
        """Hora de llegada al pulsar "Finalizar": la que se escriba en el
        panel; si no, la que detectó el GPS; si no, la del último dato si es
        reciente; y si no, ahora.
        ⚠️ Antes usaba siempre el último dato: con la web clavada desde las
        14:51, el tiempo final habría salido de cuando se cortó el directo."""
        escrita = str(data.get("hora_llegada") or "").strip()
        if escrita and self.hora_a_iso(escrita):
            # en hora local: en UTC, restar un día la noche del cambio de hora movía la llegada una hora
            llegada, ahora = datetime.fromisoformat(self.hora_a_iso(escrita)).astimezone(zona_carrera()), datetime.now(timezone.utc)
            try:      # la primera vez que fue esa hora desde la salida (escrita al día siguiente caía en el día equivocado)
                salio = datetime.fromisoformat(actual["started_at"])
                while llegada - timedelta(days=1) > salio:
                    llegada -= timedelta(days=1)
                if llegada <= salio:
                    llegada += timedelta(days=1)
                # en una de más de un día esa hora pasa dos veces o más: la más cercana a su última señal (30 h salían como 6)
                pista = datetime.fromisoformat(actual.get("finished_at") or actual.get("data_at") or llegada.isoformat())
                tope = min(ahora + timedelta(minutes=5), salio + timedelta(hours=float(carrera().get("limite_h") or 12)))
                while llegada + timedelta(days=1) <= tope and abs(llegada + timedelta(days=1) - pista) < abs(llegada - pista):
                    llegada += timedelta(days=1)
            except (KeyError, TypeError, ValueError):
                if llegada > ahora + timedelta(minutes=5):
                    llegada -= timedelta(days=1)          # escrita pasada la medianoche
            return llegada.astimezone(timezone.utc).isoformat() if llegada <= ahora + timedelta(minutes=5) else None
        if actual.get("finished_at"):
            return actual["finished_at"]
        ultimo = actual.get("data_at")
        if ultimo:
            try:
                if (datetime.now(timezone.utc) - datetime.fromisoformat(ultimo)).total_seconds() < 300:
                    return ultimo
            except ValueError:
                pass
        return datetime.now(timezone.utc).isoformat()

    # --- invitados --------------------------------------------------------------
    def _inv_json(self, tope=8192):
        try:
            largo = int(self.headers.get("Content-Length", 0))
        except ValueError:
            largo = -1
        if not 0 <= largo <= tope:
            return None
        try:
            d = json.loads(self.rfile.read(largo) or b"{}")
        except (ValueError, UnicodeDecodeError, RecursionError):
            return None
        return d if isinstance(d, dict) else None

    def _invitado_get(self, ruta):
        usuario = invitado_de(self.headers.get("Cookie"))
        if ruta == "/api/invitado/yo":
            # «¿ya hay sesión?» sin que el navegador pinte un error 403 en la consola
            self._send_json(200, {"sesion": bool(usuario), "dueno": usuario == invitados_mod().DUENO,
                                  "usuario": usuario if usuario and usuario != invitados_mod().DUENO else ""})
            return
        if not usuario:
            self._send_json(403, {"error": "entra primero"})
            return
        inv = invitados_mod()
        id_ = (parse_qs(urlparse(self.path).query).get("id") or [""])[0]
        try:
            if ruta == "/api/invitado/rutas":
                reg = inv.activo(ROOT, usuario)
                self._send_json(200, {"usuario": usuario, "nombre": reg["nombre"], "caduca": reg["caduca"],
                                      "dueno": usuario == inv.DUENO, "rutas": inv.rutas(ROOT, usuario)})
                return
            if ruta == "/api/invitado/directos":
                self._send_json(200, {"directos": herramienta("directos").mias(ROOT, usuario)})
                return
            if ruta == "/api/invitado/abiertas":
                self._send_json(200, {"abiertas": herramienta("directos").abiertas(ROOT, usuario)})
                return
            if ruta == "/api/invitado/ruta":
                r = inv.ruta(ROOT, usuario, id_)
                self._send_json(200 if r else 404, {"ok": True, "ruta": r} if r else {"error": "esa ruta no existe"})
                return
            if ruta == "/api/invitado/reloj.gpx":
                nombre, gpx = inv.gpx_reloj(ROOT, usuario, id_, herramienta("gpx_reloj").generar)
                if gpx is None:
                    self._send_json(404, {"error": "esa ruta no existe"})
                    return
                cuerpo = gpx.encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "application/gpx+xml; charset=utf-8")
                self.send_header("Content-Disposition",
                                 f'attachment; filename="{nombre_fichero(nombre) or "ruta"}-reloj.gpx"')
                self.send_header("Content-Length", str(len(cuerpo)))
                self.send_header("Cache-Control", "no-store")
                self.end_headers()
                self.wfile.write(cuerpo)
                return
        except ValueError as e:
            self._send_json(400, {"error": str(e)})
            return
        self._send_json(404, {"error": "not found"})

    def _entrar_dueno(self, usuario, clave, codigo2, recordar, ip):
        """Acceso del dueño, el mismo desde las dos puertas (/api/login y «Mis carreras»). Contesta siempre."""
        galletas = self.headers.get("Cookie", "")
        conocido, recordado = dispositivo_de(galletas)
        agente = self.headers.get("User-Agent")
        ok = credenciales_ok(usuario, clave, conocido)
        if ok is None:
            return self._send_json(503, {"error": "hay muchos intentos ahora mismo: prueba en un minuto"})
        if not ok:
            fallo_de(ip)
            apuntar_acceso(False, self.ip_cliente(), agente)
            print(f"[admin] clave incorrecta (login) desde {self.ip_cliente()}", flush=True)
            return self._send_json(403, {"error": ACCESO_MAL})
        if dos_pasos_activo() and not recordado:
            if not str(codigo2 or "").strip():
                return self._send_json(401, {"error": "Escribe el código de tu app de verificación", "dos_pasos": True})
            if not segundo_paso_ok(codigo2):
                fallo_de(ip)
                _fallo_global()
                apuntar_acceso(False, self.ip_cliente(), agente)
                return self._send_json(401, {"error": "Ese código no vale o ya se ha usado: espera al siguiente", "dos_pasos": True})
            recordado = recordar is True
        acierto_de(ip)
        apuntar_acceso(True, self.ip_cliente(), agente)
        return self._send_json(200, {"ok": True}, extras=self._galletas_dueno(recordado))

    @staticmethod
    def _galletas_dueno(recordado):
        nonce = secrets.token_hex(8)             # el mismo en las dos sesiones: al salir de una caen las dos
        return [(nueva_sesion(nonce), "adm"), (nueva_sesion_invitado(invitados_mod().DUENO, nonce), "inv"),
                (nuevo_dispositivo(recordado), "disp")]

    def _seguridad(self, accion, data):
        """Apartado «Seguridad» del panel: verificación en dos pasos, últimos accesos y cerrar todas las sesiones."""
        ip, extra, cookies = self.ip_cliente(), {}, ()
        if accion in ("dos_pasos_preparar", "dos_pasos_quitar", "cerrar_sesiones") and not soy_titular():
            return self._send_json(503, {"error": "esta Pi no es la titular: prueba otra vez"})
        if accion in ("dos_pasos_preparar", "dos_pasos_activar", "dos_pasos_quitar") and segundos_de_castigo(ip) > 5:
            return self._send_json(429, {"error": "demasiados intentos: espera unos minutos"})
        if accion == "dos_pasos_preparar":
            if dos_pasos_activo():
                return self._send_json(409, {"error": "ya está activada"})
            # con la clave otra vez: quien se encuentre el panel abierto no puede dejar fuera al dueño
            if not credenciales_ok(ADMIN_USER, data.get("clave", ""), True):
                fallo_de(ip)
                return self._send_json(400, {"error": "La clave no es correcta"})
            _dos_pasos_nuevo["secreto"] = base64.b32encode(secrets.token_bytes(20)).decode()
            extra = {"secreto": _dos_pasos_nuevo["secreto"],
                     "url": f"otpauth://totp/Sigueme%20CC:{ADMIN_USER}?secret={_dos_pasos_nuevo['secreto']}&issuer=Sigueme%20CC"}
        elif accion == "dos_pasos_activar":
            reserva = dos_pasos_activar(data.get("codigo"))
            if not reserva:
                fallo_de(ip)
                return self._send_json(400, {"error": "Ese código no vale: escribe el que sale ahora en la app"})
            extra = {"reserva": reserva}
            # móvil perdido, dos pasos quitados y puestos otra vez: el móvil viejo seguía «recordado» y no los pedía
            cerrar_todas_las_sesiones()
            cookies = self._galletas_dueno(False)              # este equipo sigue dentro
        elif accion == "dos_pasos_quitar":
            if not segundo_paso_ok(data.get("codigo")):
                fallo_de(ip)
                return self._send_json(400, {"error": "Ese código no vale o ya se ha usado"})
            os.remove(os.path.join(ROOT, DOS_PASOS))
        elif accion == "cerrar_sesiones":
            recordado = dispositivo_de(self.headers.get("Cookie", ""))[1]
            cerrar_todas_las_sesiones()
            cookies = self._galletas_dueno(recordado)          # este equipo sigue dentro
        accesos = leer_json(ACCESOS)
        d = leer_json(DOS_PASOS) if dos_pasos_activo() else None
        self._send_json(200, dict(extra, ok=True, dos_pasos=dos_pasos_activo(),
                                  quedan_reserva=len(d.get("reserva") or []) if isinstance(d, dict) else 0,
                                  accesos=list(reversed(accesos))[:12] if isinstance(accesos, list) else []), extras=cookies)

    def _invitado_post(self):
        ruta = self.path.split("?")[0]
        inv = invitados_mod()
        if ruta == "/api/invitado/login":
            ip = "inv:" + self.ip_cliente()
            d = self._inv_json(2048)
            if d is None:
                self._send_json(400, {"error": "invalid json"})
                return
            espera = segundos_de_castigo(ip)
            if espera > 5:
                self._send_json(429, {"error": "demasiados intentos: espera unos minutos"})
                return
            if espera:
                if not castigo_lock.acquire(timeout=5):
                    self._send_json(429, {"error": "demasiados intentos: espera un poco"})
                    return
                try:
                    time.sleep(1)
                finally:
                    castigo_lock.release()
            usuario = str(d.get("usuario") or "").strip().lower()
            # el dueño también puede entrar aquí con su usuario y su clave del panel
            if ADMIN_USER and usuario == ADMIN_USER.lower():
                self._entrar_dueno(ADMIN_USER, d.get("codigo", ""), d.get("codigo2"), d.get("recordar"), ip)
                return
            try:
                bien = inv.comprobar(ROOT, usuario, d.get("codigo", ""))
            except inv.Ocupado:
                return self._send_json(503, {"error": "hay mucha gente entrando: prueba en un minuto"})
            if not bien:
                fallo_de(ip)
                print(f"[invitado] acceso incorrecto desde {self.ip_cliente()}", flush=True)
                self._send_json(403, {"error": ACCESO_MAL})
                return
            acierto_de(ip)
            purgar_invitados()
            print(f"[invitado] {usuario} entra", flush=True)
            self._send_json(200, {"ok": True}, cookie=nueva_sesion_invitado(usuario), galleta="inv")
            return
        # lo demás: desde esta misma web y con sesión de invitado
        if self.mismo_origen() is not True:
            self._send_json(403, {"error": "origen no permitido"})
            return
        if ruta == "/api/invitado/unirse":           # apuntarse con la invitación: sin cuenta (con sesión, sale en «Mis rutas»)
            ip = "dir:" + self.ip_cliente()
            if segundos_de_castigo(ip) > 5:
                self._send_json(429, {"error": "demasiados intentos: espera unos minutos"})
                return
            d = self._inv_json(2048)
            if d is None:
                self._send_json(400, {"error": "invalid json"})
                return
            try:
                yo = herramienta("directos").unirse(ROOT, str(d.get("id") or ""), d.get("token"), d.get("nombre"),
                                                    invitado_de(self.headers.get("Cookie")))
            except ValueError as e:
                self._send_json(400, {"error": str(e)})
                return
            if not yo:
                fallo_de(ip)
                self._send_json(403, {"error": "esa invitación no vale (pídele el enlace otra vez a quien la creó)"})
                return
            acierto_de(ip)
            self._send_json(200, {"ok": True, "ident": yo["ident"], "nombre": yo["nombre"]})
            return
        if ruta == "/api/invitado/foto":             # foto del corredor: PNG pequeño; lo identifica su identificador (cabecera X-Ident)
            ip = "foto:" + self.ip_cliente()
            if segundos_de_castigo(ip) > 5:
                self._send_json(429, {"error": "demasiados intentos: espera unos minutos"})
                return
            ident = str(self.headers.get("X-Ident") or "")
            dm = herramienta("directos")
            if not ident.startswith("dir-") or not dm.buscar(ROOT, ident)[0]:
                fallo_de(ip)
                self._send_json(403, {"error": "identificador incorrecto"})
                return
            acierto_de(ip)
            try:
                largo = int(self.headers.get("Content-Length", 0))
            except ValueError:
                largo = -1
            if self.headers.get("X-Quitar") == "1":
                if 0 < largo <= 1_000_000:
                    self.rfile.read(largo)
                dm.quitar_foto(ROOT, ident)
                self._send_json(200, {"ok": True})
                return
            if not 0 < largo <= 300_000:
                self._send_json(413, {"error": "la foto tiene que pesar menos de 300 KB"})
                return
            cuerpo = png_limpio(self.rfile.read(largo), 512)
            if cuerpo is None:
                self._send_json(400, {"error": "la foto tiene que llegar en PNG"})
                return
            dm.guardar_foto(ROOT, ident, cuerpo)
            self._send_json(200, {"ok": True})
            return
        if ruta == "/api/invitado/retirarme":        # retirarse: basta el identificador del móvil (es secreto)
            ip = "ret:" + self.ip_cliente()
            if segundos_de_castigo(ip) > 5:
                self._send_json(429, {"error": "demasiados intentos: espera unos minutos"})
                return
            d = self._inv_json(2048)
            ident = str(d.get("ident") or "") if isinstance(d, dict) else ""
            try:
                hecho = ident.startswith("dir-") and herramienta("directos").retirar(ROOT, ident)
            except ValueError as e:
                self._send_json(400, {"error": str(e)})
                return
            if not hecho:
                fallo_de(ip)
                self._send_json(403, {"error": "identificador incorrecto"})
                return
            acierto_de(ip)
            self._send_json(200, {"ok": True})
            return
        if ruta == "/api/invitado/borrarme":         # borrar todo lo suyo de esa carrera: también quien se apuntó sin cuenta
            ip = "ret:" + self.ip_cliente()
            if segundos_de_castigo(ip) > 5:
                self._send_json(429, {"error": "demasiados intentos: espera unos minutos"})
                return
            d = self._inv_json(2048)
            if not herramienta("directos").borrar_corredor(ROOT, str(d.get("ident") or "") if isinstance(d, dict) else ""):
                fallo_de(ip)
                self._send_json(403, {"error": "identificador incorrecto"})
                return
            acierto_de(ip)
            purgar_invitados()                       # y sus avisos
            self._send_json(200, {"ok": True})
            return
        if ruta == "/api/invitado/situacion":        # ¿se había retirado? (para enseñar el botón que toca al recargar)
            ip = "ret:" + self.ip_cliente()
            if segundos_de_castigo(ip) > 5:
                self._send_json(429, {"error": "demasiados intentos: espera unos minutos"})
                return
            d = self._inv_json(2048)
            dm = herramienta("directos")
            c, co = dm.buscar(ROOT, str(d.get("ident") or "") if isinstance(d, dict) else "")
            if not c:
                fallo_de(ip)
                self._send_json(403, {"error": "identificador incorrecto"})
                return
            st = dm.estado(ROOT, c["id"], co["cid"])
            self._send_json(200, {"retirado": bool(st.get("retirado")), "puede_volver": bool(st.get("retirado")) and time.time() <= dm.fin(c), "foto": bool(st.get("foto")), "movil": dm.movil(st)})
            return
        if ruta == "/api/invitado/volver":           # deshacer «Retirarme»: basta el identificador del móvil
            ip = "ret:" + self.ip_cliente()
            if segundos_de_castigo(ip) > 5:
                self._send_json(429, {"error": "demasiados intentos: espera unos minutos"})
                return
            d = self._inv_json(2048)
            ident = str(d.get("ident") or "") if isinstance(d, dict) else ""
            try:
                hecho = ident.startswith("dir-") and herramienta("directos").volver(ROOT, ident)
            except ValueError as e:
                self._send_json(400, {"error": str(e)})
                return
            if not hecho:
                fallo_de(ip)
                self._send_json(403, {"error": "identificador incorrecto"})
                return
            acierto_de(ip)
            self._send_json(200, {"ok": True})
            return
        usuario = invitado_de(self.headers.get("Cookie"))
        if not usuario:
            self._send_json(403, {"error": "sesión caducada: entra otra vez"})
            return
        try:
            if ruta == "/api/invitado/logout":
                revocar_sesion(self.headers.get("Cookie", ""))       # si es el dueño, también cae la sesión del panel
                self._send_json(200, {"ok": True}, cookie="", galleta="inv", extras=[("", "adm")])
                return
            if ruta == "/api/invitado/gpx":
                self._invitado_subir(usuario, inv)
                return
            d = self._inv_json()
            if d is None:
                self._send_json(400, {"error": "invalid json"})
                return
            if ruta == "/api/invitado/ruta":
                r = inv.guardar_ruta(ROOT, usuario, d.get("id"), d.get("nombre"), d.get("avituallamientos"),
                                     d.get("publica"), d.get("ocultar_m"), d.get("autor"), d.get("desnivel_m"))
                self._send_json(200 if r else 404, {"ok": True, "ruta": r} if r else {"error": "esa ruta no existe"})
                return
            if ruta == "/api/invitado/borrar_cuenta":
                if usuario == inv.DUENO:
                    self._send_json(400, {"error": "la cuenta del dueño no se borra desde aquí"})
                    return
                if d.get("usuario") != usuario:              # confirmación: su propio nombre de usuario
                    self._send_json(400, {"error": "no se ha confirmado"})
                    return
                herramienta("directos").borrar_solitarias(ROOT, usuario)
                inv.borrar(ROOT, usuario)
                purgar_invitados()
                self._send_json(200, {"ok": True}, cookie="", galleta="inv")
                return
            if ruta == "/api/invitado/borrar":
                hecho = inv.borrar_ruta(ROOT, usuario, d.get("id"))
                self._send_json(200 if hecho else 404, {"ok": True} if hecho else {"error": "esa ruta no existe"})
                return
            if ruta == "/api/invitado/apuntarme":
                yo = herramienta("directos").unirse(ROOT, str(d.get("id") or ""), None, d.get("nombre"), usuario, abierto=True)
                self._send_json(200 if yo else 404, {"ok": True, "ident": yo["ident"]} if yo else {"error": "esa carrera no existe"})
                return
            if ruta == "/api/invitado/directo":
                dm = herramienta("directos")
                if d.get("accion") == "borrar":
                    hecho = dm.borrar(ROOT, str(d.get("id") or ""), usuario)
                    self._send_json(200 if hecho else 404, {"ok": True} if hecho else {"error": "esa carrera no existe"})
                    return
                if d.get("accion") == "mover":
                    with datos_lock:
                        es_la_principal = usuario == inv.DUENO and str(d.get("id") or "") == directo_espejo()
                        if es_la_principal and self._en_carrera():
                            raise ValueError("la carrera está en marcha: termínala antes de cambiar la hora")
                        self._acceso_llega(inv, dm, usuario, d.get("fecha"))
                        hecho = dm.mover(ROOT, str(d.get("id") or ""), d.get("fecha"), d.get("hora"), usuario)
                        if hecho and es_la_principal:      # es la misma carrera: la del panel, a la vez
                            c = dm.carrera(ROOT, d["id"])
                            escribir_json("carrera.json", dict(carrera(), fecha=c["fecha"], hora_salida=c["hora_salida"]))
                    self._send_json(200 if hecho else 404, {"ok": True} if hecho else {"error": "esa carrera no existe"})
                    return
                self._acceso_llega(inv, dm, usuario, d.get("fecha"))
                r = inv._leer_ruta(ROOT, usuario, str(d.get("ruta") or ""))
                # la compartida de la carrera principal dura lo mismo que ella (la portada lleva a una y a otra)
                c0 = carrera()
                es_la_misma = usuario == inv.DUENO and d.get("fecha") == c0.get("fecha") and d.get("hora") == c0.get("hora_salida")
                limite = float(c0.get("limite_h") or 12) if es_la_misma else None
                c, yo = dm.crear(ROOT, usuario, d.get("nombre"), r, dm.fecha_creible(d.get("fecha")), d.get("hora"), herramienta("plan_avisos").calcular, limite,
                                  c0.get("ocultar_m") if es_la_misma else 0)
                self._send_json(200, {"ok": True, "id": c["id"], "invitacion": c["invitacion"], "ident": yo["ident"]})
                return
        except ValueError as e:
            self._send_json(400, {"error": str(e)})
            return
        self._send_json(404, {"error": "not found"})

    @staticmethod
    def _acceso_llega(inv, dm, usuario, fecha):
        hasta = (inv.activo(ROOT, usuario) or {}).get("caduca") if usuario != inv.DUENO else None
        if hasta and str(dm.fecha_creible(fecha)) > hasta:
            raise ValueError(f"tu acceso acaba el {hasta[8:]}/{hasta[5:7]}/{hasta[:4]} y entonces se borra lo tuyo: pide que te lo alarguen para esa fecha")

    def _invitado_subir(self, usuario, inv):
        try:
            largo = int(self.headers.get("Content-Length", 0))
        except ValueError:
            largo = -1
        if largo == 0:
            self._send_json(400, {"error": "el fichero está vacío"})
            return
        if not 0 < largo <= inv.MAX_GPX:
            self._send_json(413, {"error": f"el GPX tiene que pesar menos de {inv.MAX_GPX // 1_000_000} MB"})
            return
        cuerpo = self.rfile.read(largo)
        nombre = (parse_qs(urlparse(self.path).query).get("nombre") or [""])[0]
        if not _gpx_inv_sem.acquire(timeout=20):
            self._send_json(429, {"error": "hay otra ruta preparándose: prueba en un momento"})
            return
        try:
            detalle = inv.crear_ruta(ROOT, usuario, nombre, cuerpo,
                                     herramienta("preparar_ruta").preparar, herramienta("plan_avisos").calcular)
        finally:
            _gpx_inv_sem.release()
        print(f"[invitado] {usuario} sube una ruta", flush=True)
        self._send_json(200, {"ok": True, "ruta": detalle})

    # --- rutas públicas (portada, página de cada ruta y GPX para el reloj) ---------
    def _publico_get(self, ruta):
        inv = invitados_mod()
        cache = "public, max-age=60, s-maxage=60"
        if ruta == "/api/rutas-publicas":
            self._send_json(200, {"rutas": inv.publicas(ROOT)}, cache=cache)
            return
        if ruta == "/api/carreras":
            lista = [{"slug": slug, "nombre": c.get("nombre"), "lugar": c.get("lugar"), "fecha": c.get("fecha"), "hora_salida": c.get("hora_salida"),
                      "modalidad": c.get("modalidad"), "distancia_km": c.get("distancia_km") or r.get("distancia_km"),
                      "desnivel_m": c.get("desnivel_m"), "tiempo_s": r.get("tiempo_oficial_s"), "traza": traza_puntos(slug)}
                     for slug, c, r in carreras_archivadas()]
            c, live = carrera(), read_live()
            hoy = datetime.now(zona_carrera()).date().isoformat()
            proxima = None
            if c.get("nombre") and ((c.get("fecha") or "") >= hoy or espera_senal(salida_oficial())) and not live.get("finished_at") \
                    and not ya_archivada(c) and not os.path.exists(os.path.join(ROOT, "resultado.json")):
                proxima = {k: c.get(k) for k in ("nombre", "lugar", "fecha", "hora_salida", "modalidad", "distancia_km", "desnivel_m")}
                proxima["traza"] = traza_puntos(None, fichero=os.path.join(ROOT, "route.geojson"))
            if proxima and salida_oficial():
                proxima["salida_ts"] = salida_oficial().timestamp()       # la cuenta atrás no depende de la zona horaria de quien mira
            recien = None                    # terminada y sin archivar todavía: que se pueda llegar a ella
            if live.get("finished_at") and c.get("nombre") and not ya_archivada(c) and not directo_espejo():
                try:
                    seg = int((datetime.fromisoformat(live["finished_at"]) - datetime.fromisoformat(live["started_at"])).total_seconds())
                except (KeyError, ValueError, TypeError):
                    seg = None
                recien = dict({k: c.get(k) for k in ("nombre", "lugar", "fecha", "distancia_km", "desnivel_m")}, tiempo_s=seg,
                              traza=traza_puntos(None, fichero=os.path.join(ROOT, "route.geojson")))
            directos, en_marcha = herramienta("directos").lista(ROOT), corriendo_ahora(live)
            espejo = directo_espejo() if proxima or en_marcha else None
            if espejo:                       # la misma carrera, abierta a invitados: salía dos veces en la portada
                directos = [d for d in directos if d["id"] != espejo]
                if proxima:
                    proxima["directo"] = espejo
            self._send_json(200, {"carreras": lista, "proxima": proxima, "recien": recien, "directos": directos,
                                  "en_marcha": en_marcha}, cache=cache)
            return
        id_ = (parse_qs(urlparse(self.path).query).get("id") or [""])[0]
        if ruta == "/api/ruta-publica":
            d = inv.publica_detalle(ROOT, id_)
            self._send_json(200 if d else 404, d or {"error": "esa ruta no existe o ya no es pública"}, cache=cache if d else "no-store")
            return
        if ruta == "/api/ruta-publica/reloj.gpx":
            nombre, gpx = inv.gpx_publico(ROOT, id_, herramienta("gpx_reloj").generar)
            if gpx is None:
                self._send_json(404, {"error": "esa ruta no existe o ya no es pública"})
                return
            cuerpo = gpx.encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "application/gpx+xml; charset=utf-8")
            self.send_header("Content-Disposition",
                             f'attachment; filename="{nombre_fichero(nombre) or "ruta"}-reloj.gpx"')
            self.send_header("Content-Length", str(len(cuerpo)))
            self.send_header("Cache-Control", cache)
            self.end_headers()
            self.wfile.write(cuerpo)
            return
        self._send_json(404, {"error": "not found"})

    # --- páginas de la web de rutas -------------------------------------------------
    def _pagina(self, nombre, reemplazos=None, estado=200, correo=False):
        """Una página de la web con og:url y og:image del dominio de quien la sirve y, si trae
        {{TOKENS}}, sus valores ya escapados."""
        from html import escape
        with open(os.path.join(ROOT, nombre), encoding="utf-8") as f:
            html = f.read()
        host = self.headers.get("Host", "")
        if re.fullmatch(r"[A-Za-z0-9.-]+(:\d{1,5})?", host):
            html = re.sub(r'(<meta property="og:url" content=")[^"]*', lambda m: m.group(1) + f"https://{host}{self._ruta()}", html, count=1)
            html = re.sub(r'(<meta property="og:image" content=")[^"]*', lambda m: m.group(1) + f"https://{host}/og.jpg", html, count=1)
        sitio = os.environ.get("SIGUEME_SITIO") or nombre_sitio(re.sub(r":\d+$", "", host))
        for k, v in dict({"SITIO": sitio}, **(reemplazos or {})).items():
            v = escape(str(v), quote=True)
            if correo and k == "CONTACTO" and re.fullmatch(r"[\w.+-]+@[\w.-]+\.\w+", v):
                v = f'<a href="mailto:{v}">{v}</a>'
            html = html.replace("{{" + k + "}}", v)
        cuerpo = html.encode("utf-8")
        self.send_response(estado)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(cuerpo)))
        self.send_header("Cache-Control", "no-cache, must-revalidate")
        self.send_header("X-Robots-Tag", "noindex, nofollow")
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(cuerpo)

    def _pagina_ruta(self, id_):
        d = invitados_mod().publica_detalle(ROOT, id_)
        if d:
            titulo = d["nombre"]
            desc = f"{km_es(d['distancia_km'])} km · " + (f"+{d['desnivel_m']:,} m · ".replace(",", ".") if d.get("desnivel_m") else "") + "mapa, perfil y GPX para tu reloj"
        else:
            titulo, desc = "Ruta no disponible", "Esta ruta ya no está disponible."
        return self._pagina("ruta.html", {"TITULO": titulo, "DESC": desc}, 200 if d else 404)

    def _gpx_publico(self, base, slug=""):
        """La ruta de la carrera (la de hoy o una archivada) como GPX para el reloj, con los avituallamientos y las
        subidas como puntos de control. Es pública: la ruta ya se ve en el mapa de la web."""
        try:
            cuerpo = herramienta("gpx_reloj").desde_ficheros(base).encode("utf-8")
        except (ValueError, OSError):
            return self.send_error(404)
        nombre = re.sub(r"[^a-z0-9-]+", "-", (slug or slug_de(carrera()) or "ruta").lower()).strip("-") or "ruta"
        self.send_response(200)
        self.send_header("Content-Type", "application/gpx+xml; charset=utf-8")
        self.send_header("Content-Disposition", f'attachment; filename="{nombre}-reloj.gpx"')
        self.send_header("Content-Length", str(len(cuerpo)))
        self.send_header("Cache-Control", "public, max-age=300")
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(cuerpo)

    def _gpx_reloj(self):
        """La ruta con altitud y los avituallamientos y subidas como puntos de control,
        para importarla en el reloj (Huawei Health, Zepp, Garmin...). Solo con sesión."""
        if not sesion_valida(self.headers.get("Cookie")):
            self._send_json(403, {"error": "entra en el panel primero"})
            return
        try:
            cuerpo = herramienta("gpx_reloj").desde_ficheros(ROOT).encode("utf-8")
        except ValueError as e:
            self._send_json(400, {"error": str(e)})
            return
        self.send_response(200)
        self.send_header("Content-Type", "application/gpx+xml; charset=utf-8")
        self.send_header("Content-Disposition", f'attachment; filename="{slug_de(carrera()) or "ruta"}-reloj.gpx"')
        self.send_header("Content-Length", str(len(cuerpo)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(cuerpo)

    def _sesion_panel(self):
        """Peticiones del panel que no son JSON (subir el GPX): solo con sesión
        y desde esta misma web."""
        return self.mismo_origen() is True and sesion_valida(self.headers.get("Cookie"))

    def _en_carrera(self):
        live = read_live()
        return bool(live.get("started_at") and not live.get("finished_at"))

    def _subir_gpx(self):
        if not self._sesion_panel():
            self._send_json(403, {"error": "sesión caducada"})
            return
        try:
            largo = int(self.headers.get("Content-Length", 0))
        except ValueError:
            largo = -1
        if largo == 0:
            self._send_json(400, {"error": "el fichero está vacío"})
            return
        if not 0 < largo <= MAX_GPX:
            self._send_json(413, {"error": "el GPX tiene que pesar menos de 20 MB"})
            return
        cuerpo = self.rfile.read(largo)
        if self._en_carrera():
            self._send_json(409, {"error": "hay una carrera en marcha: termínala antes de cambiar la ruta"})
            return
        consulta = parse_qs(urlparse(self.path).query)
        try:
            distancia = _numero_en((consulta.get("distancia") or [""])[0], 0.1, 2000)
        except ValueError:
            self._send_json(400, {"error": "distancia oficial no válida"})
            return
        c = carrera_editable()
        if c is None:
            self._send_json(409, {"error": "carrera.json no se puede leer: arréglalo antes de subir la ruta"})
            return
        try:
            ruta, elev, resumen = herramienta("preparar_ruta").preparar(cuerpo, c.get("nombre") or "Ruta", distancia)
        except ValueError as exc:
            self._send_json(400, {"error": str(exc)})
            return
        escribir_json("route.geojson", ruta)
        escribir_json("elevation.json", elev)
        # la distancia y el D+ de la carrera pasan a ser los de esta ruta
        c["distancia_km"] = resumen["distancia_km"]
        if resumen["con_elevacion"]:
            c["desnivel_m"] = resumen["desnivel_m"]
        else:
            c.pop("desnivel_m", None)          # el de la carrera anterior no vale
        # ⚠️ km mínimos de la carrera anterior (80 en una de 21 km): la llegada
        # no se detectaría nunca. Fuera, y vale el 80 % de la ruta nueva.
        if (c.get("km_minimos_meta") or 0) >= resumen["distancia_km"]:
            c.pop("km_minimos_meta", None)
        escribir_json("carrera.json", c)
        # los avituallamientos que quedan más allá de la meta eran de otra ruta (y con ellos «Guardar» daba error)
        avit = leer_json("aid_stations.json") or []
        caben = [a for a in avit if (a.get("km") or 0) <= resumen["distancia_km"]]
        if len(caben) != len(avit):
            escribir_json("aid_stations.json", caben)
        try:
            plan = generar_plan()
        except Exception as exc:
            print(f"[gpx] no se pudo rehacer el plan: {exc!r}", flush=True)
            plan = None
        apuntar_historial("gpx", km=resumen["distancia_km"], puntos=resumen["puntos_gpx"])
        self._send_json(200, {"ok": True, "resumen": resumen, "carrera": c, "plan": plan, "avituallamientos": len(caben),
                              "avituallamientos_fuera": len(avit) - len(caben), "preparacion": preparacion()})

    def _subida(self, maximo, que):
        """Cuerpo de una subida del panel (con sesión), o None si ya se contestó."""
        if not self._sesion_panel():
            self._send_json(403, {"error": "sesión caducada"})
            return None
        try:
            largo = int(self.headers.get("Content-Length", 0))
        except ValueError:
            largo = -1
        if not 0 < largo <= maximo:
            self._send_json(413, {"error": f"{que} tiene que pesar menos de {maximo // 1_000_000} MB"})
            return None
        return self.rfile.read(largo)

    def _subir_fit(self):
        """El FIT del reloj o del ciclocomputador → resultado.json (modo resultado)."""
        cuerpo = self._subida(40_000_000, "el fichero")
        if cuerpo is None:
            return
        if self._en_carrera():
            self._send_json(409, {"error": "la carrera sigue en marcha: pulsa antes «Dar por terminada»"})
            return
        try:
            res = herramienta("generar_resultado").generar(cuerpo, pathlib.Path(ROOT))
        except ImportError as exc:
            self._send_json(500, {"error": "falta fitdecode en el servidor (pip install fitdecode)" if "fitdecode" in str(exc)
                                  else f"falta una herramienta en el servidor ({exc})"})
            return
        except ValueError as exc:
            self._send_json(400, {"error": str(exc)})
            return
        except Exception as exc:
            print(f"[fit] {exc!r}", flush=True)
            self._send_json(400, {"error": "no se pudo sacar el resultado de ese fichero (¿la ruta subida es la de esta carrera?)"})
            return
        escribir_json("resultado.json", res)
        apuntar_historial("resultado", tiempo_s=res["tiempo_oficial_s"])
        self._send_json(200, {"ok": True, "resultado": {k: res[k] for k in
                              ("tiempo_oficial_s", "distancia_km", "llegada", "velocidad_media_mov")},
                              "pasos": len(res["pasos"]), "preparacion": preparacion()})

    def _subir_avatar(self):
        """Foto del corredor: el panel la recorta a 256×256 y la manda en PNG."""
        cuerpo = self._subida(2_000_000, "la foto")
        if cuerpo is None:
            return
        # PNG de verdad, reconstruido y de como mucho 1024×1024 (el panel la recorta a 256): una
        # imagen que declara 30000×30000 en 2 MB obligaba a cada navegador a descodificarla
        cuerpo = png_limpio(cuerpo, 1024)
        if cuerpo is None:
            self._send_json(400, {"error": "la foto tiene que llegar en PNG"})
            return
        fd, tmp = tempfile.mkstemp(dir=ROOT, prefix=".rider.", suffix=".tmp")
        with os.fdopen(fd, "wb") as f:
            f.write(cuerpo)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, os.path.join(ROOT, "rider.png"))
        c = carrera_editable()
        if c is None:
            self._send_json(200, {"ok": True, "carrera": carrera()})
            return
        c["avatar_v"] = int(time.time())        # la web pide rider.png?v=… y no enseña la vieja
        escribir_json("carrera.json", c)
        self._send_json(200, {"ok": True, "carrera": c})

    def _preparar(self, accion, data):
        if accion in ("guardar_carrera", "guardar_avituallamientos") and self._en_carrera():
            self._send_json(409, {"error": "hay una carrera en marcha: termínala antes de cambiar sus datos"})
            return
        if accion == "guardar_carrera":
            c, error = limpiar_carrera(data.get("carrera") if isinstance(data.get("carrera"), dict) else {})
            if error:
                self._send_json(400, {"error": error})
                return
            antes, espejo = carrera(), directo_espejo()
            if c.get("slug") and c.get("fecha") != antes.get("fecha") and any(s == c["slug"] and a.get("fecha") != c.get("fecha") for s, a, _ in carreras_archivadas()):
                c.pop("slug")                # la dirección era de la anterior, ya archivada: esta tendrá la suya
            escribir_json("carrera.json", c)
            cerrada = c.get("fecha") != antes.get("fecha") and cerrar_la_anterior(c.get("fecha"))
            if cerrada:
                self._a_cero()
            if espejo and (c.get("fecha"), c.get("hora_salida")) != (antes.get("fecha"), antes.get("hora_salida")):
                try:                         # la misma carrera, abierta a invitados: se quedaba con la hora vieja y ya no iban juntas
                    herramienta("directos").mover(ROOT, espejo, c.get("fecha"), c.get("hora_salida"))
                except ValueError as e:
                    print(f"[espejo] sigue con su hora: {e}", flush=True)
            reescalada = bool(c.get("distancia_km")) and reescalar_ruta(float(c["distancia_km"]))
            # el D+ oficial escala el "quedan +X m" de los avisos (y la distancia, sus km)
            plan = generar_plan() if reescalada or c.get("desnivel_m") != antes.get("desnivel_m") else plan_avisos()
            self._send_json(200, {"ok": True, "carrera": c, "plan": plan, "preparacion": preparacion(), "anterior_cerrada": bool(cerrada)})
            return
        if accion == "guardar_avituallamientos":
            lista, error = limpiar_avituallamientos(data.get("avituallamientos"))
            if error:
                self._send_json(400, {"error": error})
                return
            escribir_json("aid_stations.json", lista)
            self._send_json(200, {"ok": True, "avituallamientos": lista, "plan": generar_plan(), "preparacion": preparacion()})
            return
        if accion == "generar_avisos":
            try:
                antes = _numero_en(data.get("antes_m"), 50, 2000)
                cada = _numero_en(data.get("cada_km"), 1, 100)
            except (TypeError, ValueError):
                self._send_json(400, {"error": "ajustes no válidos: aviso entre 50 y 2000 m antes, resumen cada 1–100 km"})
                return
            plan = generar_plan(antes / 1000 if antes else 0.3, cada or None, forzar=True)
            if plan is None:
                self._send_json(400, {"error": "esta ruta no trae altitud y sin ella no hay avisos: sube un GPX con altitud (Strava, Komoot y Wikiloc la llevan)"
                                      if (leer_json("route.geojson") or {}).get("features") else "falta la ruta: sube antes el GPX"})
                return
            self._send_json(200, {"ok": True, "plan": plan, "preparacion": preparacion()})
            return
        # guardar_avisos: textos cambiados a mano; vacío = ese aviso se quita
        plan = plan_avisos()
        cambios = data.get("avisos")
        if not plan or not isinstance(cambios, list) or len(cambios) > 1000:
            self._send_json(400, {"error": "no hay plan de avisos que cambiar"})
            return
        textos = {}
        for x in cambios:
            if isinstance(x, dict) and isinstance(x.get("id"), int):
                textos[x["id"]] = _texto(x.get("texto"), 120)
        quitados = plan.get("quitados", [])
        nuevos = []
        for a in plan["avisos"]:
            if a.get("tipo") == "propio":          # los propios llegan aparte, en «propios»
                continue
            t = textos.get(a["id"], a["texto"])
            if not t:
                quitados.append({"tipo": a["tipo"], "km": a["km"]})
            elif t != a["texto"]:
                nuevos.append(dict(a, texto=t, editado=True))
            else:
                nuevos.append(a)
        plan["avisos"], plan["quitados"] = nuevos, quitados
        propios = plan.get("propios", [])
        if "propios" in data:
            propios, error = limpiar_propios(data.get("propios"))
            if error:
                self._send_json(400, {"error": error})
                return
        mezclar_propios(plan, propios)
        escribir_json("avisos.json", plan)
        self._send_json(200, {"ok": True, "plan": plan, "preparacion": preparacion()})

    @staticmethod
    def _a_cero():
        """El directo, como si no hubiera salido nadie."""
        parar_simulacion()
        stop_previous_poller()
        oficial = salida_oficial()
        with gps_lock:          # con un lote del GPS a medio apuntar, la posición de antes volvía después de borrarla
            return merge_live({
            "no_arrancar": marca_salida(carrera()) if oficial and datetime.now(timezone.utc) >= oficial else None,
            "status_label": "Sin iniciar", "livetrack_url": None,
            "extract_status": None, "started_at": None, "elapsed": None,
            "lat": None, "lon": None, "speed_kmh": None, "speed_kmh_avg": None,
            "hr": None, "hr_avg": None, "cadence": None, "cadence_avg": None,
            "dist_km": None, "data_at": None, "finished_at": None,
            "gps_t": None, "gps_at": None, "bateria_movil": None,
            "gps_dist_km": None, "gps_ult": None, "igpsport_at": None,
            "fuente_posicion": None, "igpsport_aviso": None, "igps_huella": None, "igps_ajuste": None, "lejos_de_meta": None,
            "hr_t": None, "hr_at": None, "hr_suma": None, "hr_n": None, "gps_origen": None, "gps_rechazado_at": None, "km_t": None,
            "ruta_km": None, "aviso_id": None, "aviso_t": None, "aviso_texto": None, "aviso_km": None, "hora_salida": None,
        })

    def _empezar(self, hora, origen="panel", desde=None):
        """Carrera en marcha: el crono cuenta desde la hora OFICIAL (si se empieza
        a las 09:45 para salir a las 10:00, la web dice «en la salida» hasta las
        10:00 y luego cuenta desde las 10:00, no desde las 09:45)."""
        inicio = self._salida_iso(hora)
        parar_simulacion()
        stop_previous_poller()
        apuntar_historial("empezar", hora_salida=hora, origen=origen)
        return merge_live({
            "status_label": "En carrera", "livetrack_url": None, "extract_status": None,
            "started_at": inicio or desde or datetime.now(timezone.utc).isoformat(),
            "hora_salida": hora or None, "finished_at": None, "elapsed": None,
            "speed_kmh": None, "speed_kmh_avg": None, "hr": None, "hr_avg": None,
            "cadence": None, "cadence_avg": None, "dist_km": None, "data_at": None,
            "gps_dist_km": 0, "gps_ult": None, "igpsport_at": None, "igpsport_aviso": None,
            "gps_t": None, "gps_at": None, "lejos_de_meta": None, "hr_t": None, "hr_at": None, "hr_suma": None, "hr_n": None,
            "ruta_km": None, "aviso_id": None, "aviso_t": None, "aviso_texto": None,
            "gps_origen": None, "gps_rechazado_at": None, "km_t": None,
        })

    def _empezar_desde_app(self, desde_ms=None):
        """EMPEZAR en la app = carrera en marcha en la web, sin abrir el panel.
        Solo el día de la carrera (otro día es una prueba: no toca la web) y una
        vez: si ya está en marcha hoy, no se reinicia."""
        c = carrera()
        zona = zona_carrera()
        hoy = datetime.now(zona).date().isoformat()
        live = read_live()
        try:
            empezada = datetime.fromisoformat(live["started_at"]) if live.get("started_at") else None
        except ValueError:
            empezada = None
        reciente = empezada is not None and (corriendo_ahora(live) or datetime.now(timezone.utc) - empezada < timedelta(hours=20))
        if reciente and not live.get("finished_at"):
            return "ya_estaba", "La carrera ya estaba en marcha en la web"
        if reciente:
            return "terminada", "La carrera de hoy ya está terminada en la web"
        oficial = salida_oficial()
        cerca = sigue_su_dia(oficial)
        if c.get("fecha") and c["fecha"] != hoy and not cerca:
            return "otro_dia", f"La carrera es el {c['fecha']}: hoy es solo una prueba (la web no cambia)"
        desde = None
        try:     # cuándo pulsó EMPEZAR (sin cobertura la petición llega tarde); solo si es creíble: últimas 6 h
            t = float(desde_ms) / 1000
            if time.time() - 6 * 3600 <= t <= time.time() + 120:
                desde = datetime.fromtimestamp(t, timezone.utc).isoformat()
        except (TypeError, ValueError, OverflowError):
            pass
        self._empezar(c.get("hora_salida") or "", origen="app", desde=desde)
        return "empezada", f"Carrera en marcha en la web (salida a las {c.get('hora_salida') or 'ya'})"

    def _plan_app(self):
        """La app del móvil baja aquí el plan, con el mismo identificador que
        usa para mandar la posición (no hace falta la clave del panel)."""
        ip = "app:" + self.ip_cliente()
        if segundos_de_castigo(ip) > 5:
            self._send_json(429, {"error": "demasiados intentos: espera unos minutos"})
            return
        try:
            largo = int(self.headers.get("Content-Length", 0))
            cuerpo = json.loads(self.rfile.read(largo) if 0 < largo <= 4096 else b"{}")
            ident = str(cuerpo.get("device_id") or "")
        except (ValueError, AttributeError, RecursionError):
            cuerpo, ident = {}, ""
        if ident.startswith("dir-"):                  # un corredor de una carrera en directo: su plan (la app no cambia)
            dm = herramienta("directos")
            c, _ = dm.buscar(ROOT, ident)
            if not c:
                fallo_de(ip)
                self._send_json(403, {"error": "identificador incorrecto"})
                return
            acierto_de(ip)
            dm.app_abierta(ROOT, ident)
            respuesta = dm.plan_app(c)
            if cuerpo.get("accion") == "empezar":
                respuesta["estado"], respuesta["mensaje"] = dm.empezar_desde_app(ROOT, ident)
                if ident in espejos_del_dueno():             # la principal es la misma carrera: si no, su panel seguía en «antes de salir»
                    self._empezar_desde_app(cuerpo.get("t"))
            self._send_json(200, respuesta)
            return
        clave = clave_gps()
        if not clave or not ident or not compare_digest(ident.encode(), clave.encode()):
            fallo_de(ip)
            self._send_json(403, {"error": "identificador incorrecto"})
            return
        acierto_de(ip)
        merge_live({"app_at": datetime.now(timezone.utc).isoformat()})
        respuesta = plan_para_la_app()
        if cuerpo.get("accion") == "empezar":
            respuesta["estado"], respuesta["mensaje"] = self._empezar_desde_app(cuerpo.get("t"))
        self._send_json(200, respuesta)

    def _push_post(self):
        """Alta o baja de los avisos en el móvil (la suscripción Web Push del navegador)."""
        if not soy_titular():          # la réplica desde la titular lo borraría
            return self._send_json(503, {"error": "esta Pi no es la titular: reintenta"})
        try:
            largo = int(self.headers.get("Content-Length", 0))
        except ValueError:
            largo = -1
        if not 0 < largo <= 4096:
            return self._send_json(413, {"error": "petición demasiado grande"})
        try:
            sub = json.loads(self.rfile.read(largo))
        except (json.JSONDecodeError, UnicodeDecodeError, RecursionError):
            return self._send_json(400, {"error": "invalid json"})
        if self.path in ("/api/push/mio", "/api/push/mio/baja", "/api/push/mio/prueba"):
            return self._push_mio(sub)
        # altas sin cuenta: como mucho 40 por IP (la red de una operadora o el wifi de la carrera se comparten) antes de 15 min de espera. Sin esto, 500 altas
        # inventadas echaban de la lista a todos los suscriptores de verdad.
        if not self.path.endswith("/baja"):
            ip = "pushalta:" + self.ip_cliente()
            if segundos_de_castigo(ip, 40) > 5:
                return self._send_json(429, {"error": "demasiadas altas desde aquí: espera unos minutos"})
            fallo_de(ip)
        if self.path in ("/api/push/directo", "/api/push/directo/baja"):        # seguir una carrera en directo (v1.70)
            d = sub if isinstance(sub, dict) else {}
            dm, av = herramienta("directos"), herramienta("avisos_web")
            with datos_lock:
                if self.path.endswith("/baja"):
                    dm.dejar(ROOT, av, str(d.get("id") or ""), d.get("endpoint"))
                    return self._send_json(200, {"ok": True})
                si = dm.seguir(ROOT, av, str(d.get("id") or ""), d.get("sub"))
            return self._send_json(200 if si else 400, {"ok": si})
        av = herramienta("avisos_web")
        # tope de 500: con la lista llena se rechazan las nuevas (las falsas caducan solas con 404/410 al enviar)
        with datos_lock:
            if self.path == "/api/push/baja":
                av.baja(ROOT, sub.get("endpoint") if isinstance(sub, dict) else None)
                return self._send_json(200, {"ok": True})
            si = av.alta(ROOT, sub)
        return self._send_json(200 if si else 400, {"ok": si})

    def _push_mio(self, d):
        """Alta o baja de los avisos de subidas de UN corredor (su identificador de GPS) en ESTE móvil (v1.56)."""
        ip = "pushmio:" + self.ip_cliente()
        if segundos_de_castigo(ip) > 5:
            return self._send_json(429, {"error": "demasiados intentos: espera unos minutos"})
        d = d if isinstance(d, dict) else {}
        ident = str(d.get("ident") or "")
        clave = clave_gps()
        es_dueno = bool(clave) and compare_digest(ident.encode(), clave.encode())
        if not (es_dueno or (ident.startswith("dir-") and herramienta("directos").buscar(ROOT, ident)[0])):
            fallo_de(ip)
            return self._send_json(403, {"error": "identificador incorrecto"})
        acierto_de(ip)
        av, ar = herramienta("avisos_web"), herramienta("avisos_ruta")
        if self.path.endswith("/prueba"):
            r = ar.prueba(ROOT, av, ident)
            msgs = {"sin_avisos": "este móvil no tiene los avisos activados", "espera": "espera unos segundos antes de otra prueba"}
            return self._send_json(200 if r == "ok" else (429 if r == "espera" else 400), {"ok": r == "ok", "error": msgs.get(r)})
        with datos_lock:
            if self.path.endswith("/baja"):
                ar.baja(ROOT, av, ident, str(d.get("endpoint") or ""))
                return self._send_json(200, {"ok": True})
            si = ar.alta(ROOT, av, ident, d.get("sub"))
        return self._send_json(200 if si else 400, {"ok": si})

    def do_POST(self):
        ip = _clave_ip(self.ip_cliente())
        with _posts_lock:
            lleno = _posts.get(ip, 0) >= MAX_POST_IP and not ipaddress.ip_address(ip).is_private
            if not lleno:
                _posts[ip] = _posts.get(ip, 0) + 1
        if lleno:                               # antes de leer nada: así una sola dirección no ocupa todas las plazas
            self.close_connection = True
            return self._send_json(503, {"error": "demasiados envíos a la vez: reintenta"})
        try:
            self._post()
        except UnicodeEncodeError:              # medio emoji suelto en un texto no se puede ni cifrar ni guardar
            self._send_json(400, {"error": "hay un carácter que no vale"})
        except (ConnectionError, TimeoutError):
            raise
        except Exception:                       # un fallo nuestro: se cortaba sin contestar y el móvil decía «Sin conexión»
            traceback.print_exc()
            self.close_connection = True
            self._send_json(500, {"error": "la web ha fallado: prueba otra vez"})
        finally:
            with _posts_lock:
                _posts[ip] -= 1
                if not _posts[ip]:
                    del _posts[ip]

    def _post(self):
        # la Pi de respaldo no recibe datos de carrera: la réplica desde la titular los borraría a los 20 s y el
        # móvil creería que llegaron. Con 503 el móvil o Traccar los guardan y reintentan (la titular los coge).
        # y tampoco borrados, altas ni retiradas: dirían «hecho» y volverían a aparecer
        # ni entradas: el código de un solo uso gastado aquí volvía a valer en cuanto la réplica pisaba el fichero
        if (self.path.startswith("/api/gps") or self.path == "/api/plan" or (self.path.startswith("/api/invitado/")
                and not self.path.startswith("/api/invitado/logout"))
                or self.path in ("/api/live", "/api/login", "/api/avatar") or self.path.startswith(("/api/gpx", "/api/fit"))) and not soy_titular():
            self._send_json(503, {"error": "esta Pi no es la titular: reintenta"})
            return
        # otra web no puede meter a nadie en una cuenta ajena (lo que subiera después acabaría allí)
        if self.path.startswith(("/api/login", "/api/invitado/login")) and self.mismo_origen() is False:
            self._send_json(403, {"error": "origen no permitido"})
            return
        if self.path.startswith("/api/gps"):
            try:
                largo = int(self.headers.get("Content-Length", 0))
            except ValueError:
                largo = -1
            # con la cola llena (horas sin cobertura) Traccar manda muchos
            # puntos de golpe: tope generoso, pero tope
            if not 0 <= largo <= 2_000_000:
                self._send_json(413, {"error": "petición demasiado grande"})
                return
            self._gps(self.rfile.read(largo) if largo else b"")
            return
        if self.path in ("/api/push/alta", "/api/push/baja", "/api/push/mio", "/api/push/mio/baja", "/api/push/mio/prueba",
                         "/api/push/directo", "/api/push/directo/baja"):
            return self._push_post()
        if self.path.startswith("/api/invitado/"):
            return self._invitado_post()
        if self.path.startswith("/api/gpx") or self.path in ("/api/fit", "/api/avatar"):
            with datos_lock:
                {"/api/fit": self._subir_fit, "/api/avatar": self._subir_avatar}.get(self.path, self._subir_gpx)()
            return
        if self.path == "/api/plan":
            self._plan_app()
            return
        if self.path == "/api/logout":
            revocar_sesion(self.headers.get("Cookie", ""))
            self._send_json(200, {"ok": True}, cookie="", extras=[("", "inv")])
            return
        if self.path not in ("/api/live", "/api/login"):
            self._send_json(404, {"error": "not found"})
            return
        # el panel manda pocos KB (formularios, avisos); sin tope, cualquiera
        # podía hacer que el servidor leyera en memoria lo que quisiera
        try:
            length = int(self.headers.get("Content-Length", 0))
        except ValueError:
            length = -1
        if not 0 <= length <= 65_536:
            self._send_json(413, {"error": "petición demasiado grande"})
            return
        try:
            data = json.loads(self.rfile.read(length) or b"{}")
        except (json.JSONDecodeError, UnicodeDecodeError, RecursionError):
            self._send_json(400, {"error": "invalid json"})
            return

        ip = self.ip_cliente()
        # ⚠️ Detrás de Cloudflare TODAS las visitas llegan con la misma IP, así
        # que castigar por IP dejaba fuera también a Odegaard12 si alguien probaba
        # claves. Ahora el castigo NO rechaza de entrada: frena el intento un
        # segundo y luego compara. Al que acierta le da igual; al que adivina,
        # le limita el ritmo igual que antes.
        # ⚠️ Solo frena los intentos CON clave: antes frenaba también al panel
        # (con sesión), y detrás de Cloudflare todos comparten IP: un atacante
        # dejaba a Odegaard12 sin poder pulsar "Finalizar" en plena carrera.
        # Sin cola infinita: si ya hay uno esperando, 429.
        pide_clave = self.path == "/api/login" or (isinstance(data, dict) and "password" in data)
        espera = segundos_de_castigo(ip) if pide_clave else 0
        if espera > 5:
            # 10 fallos desde esta IP: bloqueada un rato (solo ella)
            self.send_response(429)
            self.send_header("Retry-After", str(espera))
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(b'{"error": "demasiados intentos: espera unos minutos"}')
            return
        if espera:
            if not castigo_lock.acquire(timeout=5):
                self._send_json(429, {"error": "demasiados intentos: espera un poco"})
                return
            try:
                time.sleep(1)
            finally:
                castigo_lock.release()

        if not (ADMIN_USER and ADMIN_HASH):
            print("[admin] sin ADMIN_USER/ADMIN_HASH: no se admite ningún acceso", flush=True)
            self._send_json(503, {"error": "servidor sin clave configurada"})
            return
        if not isinstance(data, dict):
            self._send_json(400, {"error": "invalid json"})
            return
        # login: usuario y clave una vez, a cambio de la cookie de sesión
        if self.path == "/api/login":
            self._entrar_dueno(data.get("usuario", ""), data.get("password", ""), data.get("codigo2"), data.get("recordar"), ip)
            return
        # el resto: con sesión (panel) o con usuario y clave en el cuerpo (scripts)
        con_clave = "password" in data and credenciales_ok(data.get("usuario", ""), data.get("password", ""))
        if con_clave and dos_pasos_activo():         # la clave sola ya no basta: si no, esta puerta se saltaba el segundo paso
            self._send_json(403, {"error": "con la verificación en dos pasos hay que entrar por la web"})
            return
        if con_clave is None:
            self._send_json(503, {"error": "hay muchos intentos ahora mismo: prueba en un minuto"})
            return
        # ⚠️ el fallo se cuenta ANTES de mirar el origen: sin Origin (curl) cada
        # clave falsa se iba por «origen no permitido» sin sumar al bloqueo
        if "password" in data and not con_clave:
            fallo_de(ip)
            print(f"[admin] clave incorrecta desde {ip}", flush=True)
            self._send_json(403, {"error": "sesión caducada o clave incorrecta"})
            return
        # con sesión de navegador, la petición tiene que venir de esta misma web
        if not con_clave and self.mismo_origen() is not True:
            self._send_json(403, {"error": "origen no permitido"})
            return
        if not con_clave and not sesion_valida(self.headers.get("Cookie")):
            self._send_json(403, {"error": "sesión caducada o clave incorrecta"})
            return
        if con_clave:
            acierto_de(ip)

        accion = data.get("action")

        if accion in ("invitados", "invitado_crear", "invitado_renovar", "invitado_codigo", "invitado_borrar",
                      "rutas_todas", "ruta_moderar", "directo_borrar"):
            # los amigos que pueden preparar sus rutas para el reloj (el código solo se ve al crearlo)
            inv = invitados_mod()
            usuario = str(data.get("usuario") or "").strip().lower()
            extra = {}
            try:
                if accion == "invitado_crear":
                    extra = {"usuario": usuario, "codigo": inv.crear(ROOT, usuario, data.get("dias", 30), data.get("nombre", ""))}
                elif accion == "invitado_renovar":
                    extra = {"caduca": inv.renovar(ROOT, usuario, data.get("dias", 30))}
                elif accion == "invitado_codigo":
                    extra = {"usuario": usuario, "codigo": inv.codigo_nuevo(ROOT, usuario)}
                elif accion == "invitado_borrar":
                    inv.borrar(ROOT, usuario)
                elif accion == "ruta_moderar":
                    inv.moderar(ROOT, usuario, str(data.get("id") or ""), str(data.get("accion") or ""))
                elif accion == "directo_borrar":
                    herramienta("directos").borrar(ROOT, str(data.get("id") or ""))
                purgar_invitados()
            except ValueError as e:
                self._send_json(400, {"error": str(e)})
                return
            self._send_json(200, dict(extra, ok=True, invitados=inv.listar(ROOT), rutas=inv.todas(ROOT), directos=herramienta("directos").todas(ROOT)))
            return

        if accion in ("seguridad", "dos_pasos_preparar", "dos_pasos_activar", "dos_pasos_quitar", "cerrar_sesiones"):
            self._seguridad(accion, data)
            return

        if accion == "rotar_gps":
            # identificador nuevo (32 caracteres al azar) para cada carrera: el
            # viejo deja de valer al momento; hay que ponerlo en Traccar/reloj
            nueva = "odg-" + secrets.token_urlsafe(24)
            escribir_clave_gps(nueva)
            apuntar_historial("gps_rotado")
            self._send_json(200, {"ok": True, "gps_id": nueva, "live": read_live()})
            return

        if accion == "config":
            # lo que el panel necesita para los formularios de preparación
            self._send_json(200, {"ok": True, "carrera": carrera(), "avituallamientos": leer_json("aid_stations.json") or [],
                                  "plan": plan_avisos(), "preparacion": preparacion()})
            return

        if accion in ("guardar_carrera", "guardar_avituallamientos", "generar_avisos", "guardar_avisos"):
            with datos_lock:
                self._preparar(accion, data)
            return

        if accion == "corregir_archivada":
            try:
                with datos_lock:
                    hecho = corregir_archivada(data)
            except ValueError as e:
                self._send_json(400, {"error": str(e)})
                return
            self._send_json(200, dict(hecho, ok=True))
            return

        if accion == "gps_info":
            self._send_json(200, {"ok": True, "gps_id": clave_gps(), "live": read_live(), "preparacion": preparacion()})
            return

        if accion == "probar_igpsport":
            estado, texto = probar_igpsport(data.get("url"))
            self._send_json(200, {"ok": True, "estado": estado, "texto": texto})
            return

        if accion == "simular":
            if self._en_carrera() and read_live().get("status_label") != "SIMULACIÓN":
                self._send_json(409, {"error": "hay una carrera en marcha: no se puede simular encima"})
                return
            try:
                segundos = min(3600, max(10, int(data.get("segundos", 120))))
            except (TypeError, ValueError):
                self._send_json(400, {"error": "segundos no válidos"})
                return
            try:
                arrancar_simulacion(segundos)
            except (OSError, ValueError, KeyError, IndexError, TypeError):
                self._send_json(400, {"error": "falta la ruta: sube antes el GPX"})
                return
            self._send_json(200, {"ok": True, "live": read_live()})
            return

        archivada = None
        if accion == "archivar":
            # la carrera terminada pasa a carreras/<slug>/ y la portada queda
            # libre para la siguiente (después se hace lo mismo que "reset")
            if not os.path.exists(os.path.join(ROOT, "resultado.json")):
                self._send_json(400, {"error": "falta el resultado: sube antes el FIT o GPX del reloj"})
                return
            archivada = slug_de(carrera())
            if not re.fullmatch(r"\d{4}-[a-z0-9-]{1,60}", archivada or ""):
                self._send_json(400, {"error": "no se puede archivar sin la fecha: ponla en los datos de la carrera"})
                return
            if dia_del_resultado() not in (None, carrera().get("fecha")):
                self._send_json(400, {"error": "el resultado subido es de otro día: sube el FIT o GPX de esta carrera"})
                return
            if ya_archivada(carrera()):
                self._send_json(409, {"error": "esta carrera ya está archivada en «Carreras»"})
                return
            # otra del mismo año en el mismo sitio: /2026-sitio-2/
            base, n = archivada[:60], 2
            while os.path.exists(os.path.join(ARCHIVO_DIR, archivada)):
                archivada, n = f"{base}-{n}", n + 1
            destino = os.path.join(ARCHIVO_DIR, archivada)
            # se llena en una carpeta oculta y se renombra de golpe: si falla a
            # medias (tarjeta llena) no queda un archivo cojo que bloquee los reintentos
            os.makedirs(ARCHIVO_DIR, exist_ok=True)
            tmp = tempfile.mkdtemp(dir=ARCHIVO_DIR, prefix="." + archivada + ".")
            try:
                for n in FICHEROS_CARRERA + ("resultado.json",):
                    if os.path.exists(os.path.join(ROOT, n)):
                        shutil.copy2(os.path.join(ROOT, n), tmp)
                os.rename(tmp, destino)
            except OSError:
                shutil.rmtree(tmp, ignore_errors=True)
                self._send_json(409, {"error": f"no se pudo archivar en /{archivada}/ (¿ya existe o falta espacio?)"})
                return
            os.remove(os.path.join(ROOT, "resultado.json"))
            apuntar_historial("archivada", slug=archivada)
            accion = "reset"

        if accion == "reset":
            apuntar_historial("reset")
            current = self._a_cero()
            self._send_json(200, {"ok": True, "live": current, "archivada": archivada})
            return

        if accion == "empezar":
            # Carrera solo con Traccar: sin enlace de iGPSPORT el crono no
            # arrancaba nunca (se ponía en marcha al pegar el enlace).
            hora = str(data.get("hora_salida") or read_live().get("hora_salida") or "").strip()
            self._send_json(200, {"ok": True, "live": self._empezar(hora)})
            return

        if accion == "stop":
            # ⚠️ Antes borraba started_at y las medias: pulsar "Finalizar" en
            # meta dejaba la web sin tiempo final y sin medias justo cuando
            # todo el mundo mira el resultado. Solo se para la consulta.
            actual = read_live()
            llegada = self.hora_de_llegada(data, actual)
            if not llegada:
                self._send_json(400, {"error": f"a las {data['hora_llegada']} aún no había terminado: revisa la hora de llegada"})
                return
            parar_simulacion()
            stop_previous_poller()
            with gps_lock:
              llegada = self.hora_de_llegada(data, read_live()) or llegada      # el lote que se estaba apuntando ya puede traer la llegada
              current = merge_live({
                "status_label": "Finalizada", "livetrack_url": None, "extract_status": None,
                # si el GPS ya marcó la llegada se respeta; si no (móvil muerto
                # en los últimos km), vale la hora del último dato recibido
                "finished_at": llegada,
            })
            self._send_json(200, {"ok": True, "live": current})
            return

        if accion:                              # contestaba «hecho» a una orden que no conoce
            self._send_json(400, {"error": "la web no conoce esa orden: recarga la página"})
            return

        # los campos de número se fuerzan a número: si en "Avanzado" se cuela
        # un texto, la web recibía NaN y se quedaba con la gráfica en blanco
        NUMEROS = ("speed_kmh", "hr", "cadence", "dist_km", "lat", "lon",
                   "speed_kmh_avg", "hr_avg", "cadence_avg")
        patch = {}
        for key in ("status_label", "livetrack_url", "elapsed") + NUMEROS:
            if key not in data:
                continue
            valor = data[key]
            if key in NUMEROS and valor is not None and valor != "":
                try:
                    valor = float(valor)
                except (TypeError, ValueError):
                    continue
                if not math.isfinite(valor):          # «nan» también era float
                    continue
            patch[key] = valor

        # cualquier enlace que se pegue reinicia el seguimiento y el reloj,
        # aunque sea el mismo: si lo vuelves a pegar es que quieres empezar
        new_url = data.get("livetrack_url")
        if new_url:
            new_url = patch["livetrack_url"] = enlace_de(new_url) or str(new_url).strip()
            if not enlace_de(new_url):
                self._send_json(400, {"error": "ahí no hay ningún enlace (empieza por https://)"})
                return
            if es_de_igpsport(new_url) and not igpsport_id(new_url):
                self._send_json(400, {"error": "el enlace está incompleto: le falta el número de tu ruta"})
                return
            patch["igps_huella"] = patch["igps_ajuste"] = patch["igpsport_at"] = patch["igpsport_aviso"] = None
            patch.setdefault("status_label", "En carrera")
            patch["finished_at"] = None
            patch["extract_status"] = "buscando…"
            # Si hay hora oficial de salida, el reloj cuenta SIEMPRE desde
            # ella. Si no la hubiera, solo se pone en marcha la primera vez:
            # así, pegar otro enlace a mitad de carrera (móvil muerto, app
            # cerrada...) no reinicia el cronómetro.
            actual = read_live()
            corriendo = bool(actual.get("started_at") and not actual.get("finished_at"))
            if not corriendo:
                # carrera nueva: fuera los km y el pulso de la anterior (o de una
                # prueba en casa), como en _empezar; si no, se sumaba casa→salida
                patch.update({"gps_dist_km": 0, "gps_ult": None, "gps_t": None, "gps_at": None, "gps_origen": None,
                              "hr_suma": None, "hr_n": None, "hr_t": None, "hr_at": None, "dist_km": None, "km_t": None,
                              "ruta_km": None, "lejos_de_meta": None, "aviso_id": None, "aviso_t": None,
                              "aviso_texto": None, "elapsed": None})
                actual["started_at"] = None
            # (y en marcha no se toca: tras la medianoche, «las 22:00 de hoy» era una salida futura)
            guardada = actual.get("hora_salida")
            if not actual.get("started_at"):
                patch["started_at"] = self._salida_iso(guardada) or datetime.now(timezone.utc).isoformat()
            apuntar_historial("enlace", id=igpsport_id(new_url), url=new_url[:300])
            print(f"[admin] enlace nuevo: id={igpsport_id(new_url)}", flush=True)
            patch["igpsport_aviso"] = None

        # hora oficial de salida (HH:MM). Manda sobre el momento de pegar el
        # enlace, pero por sí sola NO pone el crono en marcha: guardarla días
        # antes no puede hacer que la web se crea que la carrera ha empezado.
        if "hora_salida" in data:
            valor = str(data.get("hora_salida") or "").strip()
            if not valor:
                patch["hora_salida"] = None
            else:
                iso = self._salida_iso(valor)
                if iso:
                    if not (new_url and corriendo):
                        patch["hora_salida"] = valor
                    # ⚠️ volver a pegar el enlace en marcha no toca la salida: con la carrera retrasada (empezada a mano a las
                    # 10:30) la devolvía a la hora oficial y el tiempo sumaba media hora
                    if not corriendo if new_url else read_live().get("livetrack_url"):
                        patch["started_at"] = iso

        current = merge_live(patch)
        # ⚠️ el poller arranca DESPUÉS de guardar el enlace: si arrancaba antes,
        # el vigilante (watch_live_file) podía leer el enlace viejo del disco
        # justo en medio y volver a lanzar el poller con él
        if new_url:
            start_poller(new_url)
        self._send_json(200, {"ok": True, "live": current})

    def log_message(self, fmt, *args):
        pass


# IP flotante (keepalived) de la instalación con dos Pis, desde la configuración
# del servicio. Sin ella, una sola máquina: siempre es la que sirve.
VIP = os.environ.get("SIGUEME_VIP", "")


def hora_dudosa():
    """¿La Pi acaba de arrancar y aún no ha puesto su reloj en hora por Internet? (no tiene pila: arranca con la hora del apagón)"""
    try:
        with open("/proc/uptime", encoding="ascii") as f:
            return bool(VIP) and float(f.read().split()[0]) < 1800 and not os.path.exists("/run/systemd/timesync/synchronized")
    except (OSError, ValueError):
        return False


_titular = {"t": 0.0, "v": True}


def soy_titular():
    """tengo_la_vip() con caché de 2 s (abre un socket en cada llamada)."""
    if time.time() - _titular["t"] > 2:
        _titular.update(t=time.time(), v=tengo_la_vip())
    return _titular["v"]


def tengo_la_vip():
    """¿Es esta Pi la que está sirviendo la carrera?

    Se comprueba intentando reservar un puerto cualquiera en la VIP: si la
    dirección no está puesta en esta máquina, el sistema lo impide. Sin
    dependencias ni llamar a `ip`."""
    if not VIP:
        return True
    probe = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    try:
        probe.bind((VIP, 0))
        return True
    except OSError:
        return False
    finally:
        probe.close()


def watch_live_file():
    """En el respaldo, live.json llega replicado desde el titular. Si trae un
    enlace distinto del que estamos siguiendo, arrancamos el poller aquí — así
    la Pi de respaldo sigue dando datos si el titular se cae."""
    while True:
        try:
            # ⚠️ El respaldo recibe live.json replicado CON el enlace dentro.
            # Sin esta comprobación, las dos Pis preguntaban a iGPSPORT a la
            # vez: el doble de peticiones (más papeletas para que nos corten)
            # y dos escrituras pisándose. Solo consulta quien tiene la VIP.
            if not tengo_la_vip():
                if poller["url"]:
                    stop_previous_poller()
                threading.Event().wait(20)
                continue
            with poller_lock:
                url = read_live().get("livetrack_url")
                # ⚠️ si el hilo del poller muere por algo imprevisto (p. ej. un
                # error al guardar dentro de su propio except), nadie lo relanzaba:
                # el seguimiento se paraba en silencio hasta reiniciar el servicio
                muerto = poller["thread"] is not None and not poller["thread"].is_alive()
                if url and (url != poller["url"] or muerto):
                    if muerto:
                        print("[poller] el hilo había muerto: relanzado", flush=True)
                    start_poller(url)
                elif not url and poller["url"]:
                    stop_previous_poller()
        except Exception as exc:
            print(f"[watch] {exc!r}", flush=True)
        threading.Event().wait(20)


def asegurar_clave_gps():
    if not clave_gps():
        escribir_clave_gps("odg-" + secrets.token_urlsafe(24))
        print("[gps] identificador nuevo creado (se cambia en el panel: Móvil → Ver la configuración)", flush=True)


if __name__ == "__main__":
    asegurar_clave_gps()
    live = read_live()
    if live.get("livetrack_url") and tengo_la_vip():
        start_poller(live["livetrack_url"])
    threading.Thread(target=watch_live_file, daemon=True).start()

    def purga_invitados():
        # sin esperar a que alguien entre: lo caducado se borra solo (cada 6 h; solo la Pi que tiene la VIP)
        while True:
            try:
                if tengo_la_vip():
                    purgar_invitados()
            except Exception as exc:
                print(f"[invitado] purga: {exc}", flush=True)
            time.sleep(6 * 3600)
    threading.Thread(target=purga_invitados, daemon=True).start()

    def avisos_loop():
        # avisos en el móvil de quien sigue la carrera: salida, avituallamientos y meta (solo la Pi con la VIP)
        while True:
            try:
                if tengo_la_vip():
                    herramienta("avisos_web").revisar(ROOT, read_live(), leer_json("aid_stations.json") or [], carrera().get("nombre"))
            except Exception as exc:
                print(f"[avisos] {exc}", flush=True)
            try:        # subidas, cimas y último km en el iPhone del corredor (v1.56)
                if tengo_la_vip():
                    herramienta("avisos_ruta").revisar(ROOT, herramienta("avisos_web"), read_live(), leer_json("avisos.json") or {},
                                                       leer_json("route.geojson") or {}, clave_gps(), herramienta("directos"))
            except Exception as exc:
                print(f"[avisos-ruta] {exc}", flush=True)
            try:        # salidas, llegadas y retiradas para quien sigue una carrera en directo (v1.70)
                if tengo_la_vip():
                    herramienta("directos").cerrar_llegadas(ROOT)
                    herramienta("directos").avisar_seguidores(ROOT, herramienta("avisos_web"))
            except Exception as exc:
                print(f"[avisos-directo] {exc}", flush=True)
            time.sleep(15)
    threading.Thread(target=avisos_loop, daemon=True).start()
    # ThreadingHTTPServer y NO TCPServer: el de un solo hilo atiende una
    # petición cada vez, así que un móvil con mala cobertura dejaba clavado al
    # resto. Con la web abierta en varios teléfonos pidiendo live.json cada
    # 15 s, eso llegó a tumbar el chequeo de keepalived y a mover la VIP.
    http.server.ThreadingHTTPServer.allow_reuse_address = True
    http.server.ThreadingHTTPServer.daemon_threads = True
    # cola de conexiones: con 5 (lo de serie), una oleada de espectadores (todos
    # sondean a la vez) recibía conexiones rechazadas; medido con f1/carga.py
    http.server.ThreadingHTTPServer.request_queue_size = 128
    # quien cierra la pestaña a mitad de respuesta no es un fallo: sin esto, cada
    # una dejaba un Traceback en el registro y tapaba los errores de verdad
    _error_de_serie = http.server.ThreadingHTTPServer.handle_error
    def _sin_ruido(srv, peticion, cliente):
        if not isinstance(sys.exc_info()[1], ConnectionError):
            _error_de_serie(srv, peticion, cliente)
    http.server.ThreadingHTTPServer.handle_error = _sin_ruido
    with _Servidor((BIND_HOST, PORT), Handler) as httpd:
        print(f"Sígueme CC en http://127.0.0.1:{PORT}"
          + ("" if ADMIN_USER and ADMIN_HASH else "  ⚠️ SIN ADMIN_USER/ADMIN_HASH: el panel no dejará entrar")
          + ("" if VIP else "  · sin SIGUEME_VIP: una sola máquina (con dos Pis, las dos leerían iGPSPORT)"))
        httpd.serve_forever()
