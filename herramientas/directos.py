#!/usr/bin/env python3
"""Carreras en directo de varios corredores (v1.54).

Las crea cualquiera con acceso (el dueño o un invitado) desde una de sus rutas: día y hora de salida. Los demás se
apuntan con el enlace de invitación (sin cuenta). Cada corredor tiene su identificador GPS, que pone en la app Android
o en Traccar: el servidor sabe de quién es cada punto por él, así que la app no cambia.

Todo es automático para cada corredor, como aprendimos en la primera carrera con Traccar (1/11/2026):
- en marcha con su primer punto desde 1 h antes de la salida (nadie pulsa nada);
- la salida real es cuando empieza a moverse desde la hora oficial (ese día la salida se retrasó 7 min);
- la meta, el punto más cercano a la meta cuando ya lleva el 80 % (el final del GPX quedaba a 47 m del arco).

Vive en <raíz>/directos/: <id>.dat (la carrera), <id>.<corredor>.dat (su estado) y <id>.<corredor>.pts (sus puntos,
uno por línea). Ninguna extensión se sirve. Las posiciones solo se publican desde que su corredor está en marcha.
"""
import json, math, os, re, secrets, tempfile, threading, time
from bisect import bisect_left
from datetime import datetime, timedelta, timezone
from hmac import compare_digest
from zoneinfo import ZoneInfo

ID_RE = re.compile(r"^[0-9a-f]{10}$")
CID_RE = re.compile(r"^[0-9a-f]{8}$")
IDENT_PREFIJO = "dir-"
MAX_CORREDORES = 30
MAX_DIRECTOS = 40
MAX_POR_INVITADO = 8
ZONA = "Europe/Madrid"
ANTES = timedelta(hours=1)          # se pone en marcha con el primer punto desde 1 h antes de la salida
VEL_SALIDA = 7.0                    # km/h medidos en una ventana de 40 s (5 puntos), dos veces seguidas: ya no anda, corre
# (entre dos puntos seguidos el ruido del GPS da velocidades falsas de ±4 km/h: andando a 3,5 km/h entre la gente la salida
# se marcaba hasta 3 min antes de correr; en 40 s ese ruido baja a ±1,4 km/h)
CERCA_META_M = 100                  # m: ya llegando a meta
PARTE_PARA_META = 0.8               # la meta solo cuenta con el 80 % de la ruta hecho
RADIO_SALIDA_KM = 0.8               # antes de salir solo se ve a quien está a menos de esto de la salida (no en casa ni en el autobús)
GRACIA_FIN_S = 600                  # acabada la carrera (límite de tiempo) se sigue viendo a quien no llegó 10 min más y luego se le deja de seguir
GRACIA_LLEGADA_S = 600              # tras llegar a meta se sigue guardando 10 min (celebración, volver al coche); luego nada
PARADO_EN_META_S = 120              # s sin mandar posición junto a la meta: se da por llegado (apagó el móvil al cruzar)
MAX_PUNTOS = 50000                  # por corredor: de sobra para un ultra; sin tope, un identificador podía llenar la tarjeta
LEJOS_KM = 1.0                      # km: a más de esto del recorrido ya no va en carrera (se retiró sin decirlo): su sitio no se publica
DIAS_AVISOS = 1                     # días tras el final en que se borran las suscripciones de aviso de esa carrera
PARTE_CASI = 0.97                   # con esto hecho y parado a menos de 300 m de la meta, ha llegado
KM_ULTIMOS = 0.08                   # km: la llegada solo se da con el corredor en los últimos 80 m de la ruta

_lock = threading.RLock()
_indice = {}                        # identificador → (id de carrera, corredor)
_indice_t = [0.0]                   # cuándo se releyó por última vez (como mucho una vez cada 5 s)
_cum = {}                           # id de carrera → km acumulados de su ruta


def _dir(raiz):
    return os.path.join(raiz, "directos")


def _f(raiz, id_, cid=None, ext="dat"):
    if not ID_RE.match(str(id_)) or (cid is not None and not CID_RE.match(str(cid))):
        raise ValueError("carrera no válida")
    return os.path.join(_dir(raiz), f"{id_}.{cid}.{ext}" if cid else f"{id_}.{ext}")


def reemplazar(tmp, ruta):
    """os.replace; Windows no deja mientras alguien lee el fichero (en Linux no pasa): se espera un momento."""
    for _ in range(20):
        try:
            return os.replace(tmp, ruta)
        except PermissionError:
            if os.name != "nt":
                raise
            time.sleep(0.02)
    os.replace(tmp, ruta)


def _escribir(ruta, datos):
    os.makedirs(os.path.dirname(ruta), mode=0o700, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=os.path.dirname(ruta), prefix=".", suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(datos, f, ensure_ascii=False)
            f.flush()
            os.fsync(f.fileno())
        reemplazar(tmp, ruta)
    except BaseException:
        try:
            os.unlink(tmp)              # tarjeta llena: que no quede medio fichero con datos de nadie
        except OSError:
            pass
        raise


def _leer(ruta, defecto=None):
    try:
        with open(ruta, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return defecto


def _km(a, b):
    p1, p2 = math.radians(a[0]), math.radians(b[0])
    dp, dl = p2 - p1, math.radians(b[1] - a[1])
    return 2 * 6371 * math.asin(math.sqrt(math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2))


def _texto(v, largo):
    return re.sub(r"[\x00-\x1f\x7f<>]", "", str(v or "")).strip()[:largo]


def fecha_creible(fecha):
    """Lo que llega de fuera: de ayer a dentro de dos años (un «9999-12-31» rompía las cuentas de las demás carreras)."""
    hoy = datetime.now(ZoneInfo(ZONA)).date()
    try:
        dia = datetime.strptime(str(fecha or ""), "%Y-%m-%d").date()
    except ValueError:
        raise ValueError("pon el día de la carrera")
    if not hoy - timedelta(days=1) <= dia <= hoy + timedelta(days=730):
        raise ValueError("el día de la carrera tiene que ser de hoy en adelante (como mucho, dentro de dos años)")
    return str(fecha)


def densificar(coords, paso_km=0.05, tope=40000):
    """Vértices como mucho cada `paso_km`: la app y la web miden el km sobre los vértices y, con un GPX de planificador (rectas
    de 500 m sin puntos en medio), ir por la ruta salía como «fuera de la ruta»."""
    if len(coords) < 2:
        return coords
    out = [coords[0]]
    for a, b in zip(coords, coords[1:]):
        n = int(_km((a[1], a[0]), (b[1], b[0])) / paso_km)
        if n > 0 and len(out) + n < tope:
            for i in range(1, n + 1):
                f = i / (n + 1)
                out.append([round(a[0] + (b[0] - a[0]) * f, 6), round(a[1] + (b[1] - a[1]) * f, 6)])
        out.append(b)
    return out


def aclarar(lista, n):
    """Como mucho unos `n` puntos y SIEMPRE el último (con [::k] la línea se quedaba unos metros antes de la meta)."""
    corta = lista[::max(1, len(lista) // n)]
    return corta if not lista or corta[-1] == lista[-1] else corta + [lista[-1]]


_carreras = {}                      # (raiz, id) → (fecha del fichero, carrera, lo que se dibuja): las últimas usadas


def _marca(raiz, id_):
    e = os.stat(_f(raiz, id_))
    return e.st_mtime_ns, e.st_size, e.st_ino


def _carrera(raiz, id_):
    """(carrera, su recorrido y su perfil para el mapa) sin releer el fichero si no ha cambiado: leer la ruta entera del disco era casi
    todo el trabajo de cada posición recibida y de cada espectador. ⚠️ Es la copia común: quien la vaya a cambiar, con carrera()."""
    if not ID_RE.match(str(id_ or "")):
        return None, None
    try:
        marca = _marca(raiz, id_)
    except OSError:
        _carreras.pop((raiz, id_), None)
        return None, None
    v = _carreras.get((raiz, id_))
    if not v or v[0] != marca:
        c = _leer(_f(raiz, id_))
        if not isinstance(c, dict) or not isinstance(c.get("corredores"), list):      # «[1]» tumbaba la lista entera
            return None, None
        v = (marca, c, {"ruta": [[round(x[0], 5), round(x[1], 5)] for x in aclarar(c.get("coords") or [], 600)], "perfil": aclarar(c.get("perfil") or [], 150)})
        _carreras[raiz, id_] = v
        # la Pi es pequeña: como mucho 60 000 puntos de recorrido en memoria (unos 10 MB); fuera las más antiguas
        while len(_carreras) > 1 and sum(len(x[1].get("coords") or []) for x in list(_carreras.values())) > 60000:
            _carreras.pop(next(iter(list(_carreras))), None)
    return v[1], v[2]


def carrera(raiz, id_):
    c = _carrera(raiz, id_)[0]
    return dict(c, corredores=[dict(x) for x in c["corredores"]]) if c else None


_resumenes = {}                     # (raiz, id) → (fecha del fichero, resumen)


def resumen(raiz, id_):
    """Fecha, hora, salida e identificadores del dueño, sin releer la carrera entera si no ha cambiado (se pregunta por todas con
    cada posición recibida: con 80 guardadas eran 0,3 s de procesador cada vez)."""
    try:
        marca = _marca(raiz, id_)
        if _resumenes.get((raiz, id_), (None,))[0] != marca:
            c = carrera(raiz, id_)
            _resumenes[raiz, id_] = (marca, c and {"fecha": c.get("fecha"), "hora_salida": c.get("hora_salida"), "salida_ts": salida(c).timestamp(),
                                                  "dueno": [x["ident"] for x in c["corredores"] if x.get("usuario") == "dueno"]})
        return _resumenes[raiz, id_][1]
    except (OSError, KeyError, ValueError, TypeError):
        _resumenes.pop((raiz, id_), None)
        return None


def _ids(raiz):
    try:
        return sorted(n[:-4] for n in os.listdir(_dir(raiz)) if n.endswith(".dat") and ID_RE.match(n[:-4]))
    except OSError:
        return []


def salida(c):
    y, m, d = (int(x) for x in c["fecha"].split("-"))
    hh, mm = (int(x) for x in c["hora_salida"].split(":"))
    # en UTC: sumar horas a una hora local se salta el cambio de hora (la noche de marzo, 6 h eran 5)
    return datetime(y, m, d, hh, mm, tzinfo=ZoneInfo(c.get("zona") or ZONA)).astimezone(timezone.utc)


def _limite_de(km):
    """Horas que se sigue una carrera si nadie dice otra cosa: andando a 4 km/h da tiempo, y nunca menos de 6 (con 6 fijas, un
    maratón de monte salía «terminado» con la gente aún corriendo)."""
    return max(6, min(72, math.ceil((km or 0) / 4)))


def fin(c):
    """Instante (segundos) en que se acaba el tiempo de la carrera."""
    return salida(c).timestamp() + (c.get("limite_h") or 6) * 3600


def _nuevo_corredor(nombre, usuario=None):
    return {"cid": secrets.token_hex(4), "nombre": _texto(nombre, 30) or "Corredor", "usuario": usuario,
            "ident": IDENT_PREFIJO + secrets.token_urlsafe(18), "creado": datetime.now(timezone.utc).isoformat()}


def crear(raiz, usuario, nombre_corredor, ruta, fecha, hora, calcular, limite_h=None, ocultar_m=0):
    """Una carrera en directo desde una ruta (la de invitados._leer_ruta). Devuelve (carrera, su corredor)."""
    fecha, hora = _texto(fecha, 10), _texto(hora, 5)
    try:
        fecha = datetime.strptime(fecha, "%Y-%m-%d").date().isoformat()      # 2026-1-5 → 2026-01-05
    except ValueError:
        raise ValueError("pon el día de la carrera")
    if not re.fullmatch(r"([01]\d|2[0-3]):[0-5]\d", hora):
        raise ValueError("pon la hora de salida (HH:MM)")
    if not ruta or len(ruta.get("coords") or []) < 2:
        raise ValueError("esa ruta no existe")
    perfil, avit = ruta.get("perfil") or [], ruta.get("avituallamientos") or []
    try:
        plan = calcular([{"d": d, "ele": e} for d, e in perfil], avit, ruta.get("desnivel_m"), 0.3, None) if len(perfil) >= 10 else {}
    except Exception:
        plan = {}
    for n, a in enumerate(plan.get("avisos", [])):
        a["id"] = n + 1
    yo = _nuevo_corredor(nombre_corredor, usuario)
    c = {"id": secrets.token_hex(5), "nombre": _texto(ruta.get("nombre"), 60) or "Carrera", "fecha": fecha, "hora_salida": hora,
         "zona": ZONA, "limite_h": limite_h or _limite_de(ruta.get("distancia_km")), "creador": usuario, "creada": datetime.now(timezone.utc).isoformat(),
         "invitacion": secrets.token_urlsafe(9), "coords": densificar(ruta["coords"]), "perfil": perfil, "avituallamientos": avit,
         "distancia_km": ruta.get("distancia_km"), "desnivel_m": ruta.get("desnivel_m"), "subidas": ruta.get("subidas") or [],
         "plan": plan, "corredores": [yo]}
    if ocultar_m:
        c["ocultar_m"] = ocultar_m                        # la salida o la meta son su casa (carrera.json del dueño)
    with _lock:
        # el tope cuenta las de los últimos 60 días y las próximas (las viejas no bloquean crear otra)
        recientes = suyas = 0
        for i in _ids(raiz):
            ci = carrera(raiz, i)
            if ci and time.time() - salida(ci).timestamp() < 60 * 86400:
                recientes += 1
                suyas += ci.get("creador") == usuario
        if usuario != "dueno" and suyas >= MAX_POR_INVITADO:       # el tope general es de todos: que uno solo no lo agote
            raise ValueError(f"ya tienes {MAX_POR_INVITADO} carreras en directo: borra alguna antigua")
        if recientes >= MAX_DIRECTOS:
            raise ValueError("hay demasiadas carreras en directo: borra alguna antigua")
        _escribir(_f(raiz, c["id"]), c)
        _indice[yo["ident"]] = (c["id"], yo["cid"])
    return c, yo


def movible(raiz, c, ahora=None):
    """¿Se le puede cambiar aún el día y la hora? Mientras no haya salido nadie (también con la hora ya pasada: salidas retrasadas)."""
    return (ahora or time.time()) <= fin(c) and not any(st.get("salida_real") or st.get("llegada") for st in (estado(raiz, c["id"], x["cid"]) for x in c["corredores"]))


def mover(raiz, id_, fecha, hora, usuario=None, ahora=None):
    """Cambia el día y la hora sin tocar los enlaces ni los apuntados (antes había que borrarla y volver a invitar a todos).
    La cambia su creador (o el dueño de la web, con usuario=None). False si no existe."""
    fecha, hora = fecha_creible(fecha), str(hora or "")
    fecha = datetime.strptime(fecha, "%Y-%m-%d").date().isoformat()
    if not re.fullmatch(r"([01]\d|2[0-3]):[0-5]\d", hora):
        raise ValueError("pon la hora de salida (HH:MM)")
    with _lock:
        c = carrera(raiz, id_)
        if not c or (usuario is not None and c.get("creador") != usuario):
            return False
        if (c["fecha"], c["hora_salida"]) == (fecha, hora):
            return True
        if not movible(raiz, c, ahora):
            raise ValueError("ya ha salido alguien o ha terminado: no se puede cambiar la hora")
        nueva = dict(c, fecha=fecha, hora_salida=hora, cambiada=datetime.now(timezone.utc).isoformat())
        if (ahora or time.time()) > fin(nueva):
            raise ValueError("ese día y esa hora ya han pasado")
        _escribir(_f(raiz, id_), nueva)
        for co in c["corredores"]:           # lo andado hasta ahora era de la otra hora: calentando, o en su casa
            st = estado(raiz, id_, co["cid"])
            if st:
                _escribir(_f(raiz, id_, co["cid"]), {k: st[k] for k in ("foto", "retirado", "app_t", "movil_t", "bateria") if k in st})
            _ultimos.pop(co["ident"], None)
            _parciales_cache.pop((id_, co["cid"]), None)
            try:
                os.remove(_f(raiz, id_, co["cid"], "pts"))
            except OSError:
                pass
    return True


def unirse(raiz, id_, token, nombre, usuario=None, ahora=None, abierto=False):
    """Apuntarse con el enlace de invitación. Devuelve el corredor nuevo (con su identificador) o None."""
    with _lock:
        c = carrera(raiz, id_)
        if not c:
            return None
        if not (abierto and usuario):                 # con cuenta se puede entrar a una carrera abierta sin el enlace
            if not token or not compare_digest(str(token).encode(), c["invitacion"].encode()):
                return None
        if len(c["corredores"]) >= MAX_CORREDORES:
            raise ValueError("esta carrera ya está llena")
        if (ahora or time.time()) > fin(c) \
                or publico(raiz, id_, ahora)["estado"] == "terminada":
            raise ValueError("esta carrera ya terminó")
        if usuario:                                   # con cuenta: apuntarse dos veces no duplica, devuelve el que ya tiene
            ya = next((x for x in c["corredores"] if x.get("usuario") == usuario), None)
            if ya:
                return ya
        yo = _nuevo_corredor(nombre, usuario)
        c["corredores"].append(yo)
        _escribir(_f(raiz, id_), c)
        _indice[yo["ident"]] = (id_, yo["cid"])
    return yo


def buscar(raiz, ident):
    """(carrera, corredor) de un identificador «dir-…», o (None, None)."""
    ident = str(ident or "")
    if not ident.startswith(IDENT_PREFIJO):
        return None, None
    with _lock:
        if ident not in _indice and time.time() - _indice_t[0] > 5:   # carreras nuevas (o de la otra Pi tras un relevo): se relee todo
            _indice_t[0] = time.time()
            _indice.clear()
            for id_ in _ids(raiz):
                for co in (carrera(raiz, id_) or {}).get("corredores", []):
                    _indice[co["ident"]] = (id_, co["cid"])
        id_, cid = _indice.get(ident, (None, None))
        c = carrera(raiz, id_) if id_ else None
        co = next((x for x in (c or {}).get("corredores", []) if x["cid"] == cid and compare_digest(x["ident"], ident)), None)
        return (c, co) if co else (None, None)


def _cum_de(c):
    if c["id"] not in _cum:
        acum = [0.0]
        for a, b in zip(c["coords"], c["coords"][1:]):
            acum.append(acum[-1] + _km((a[1], a[0]), (b[1], b[0])))
        _cum[c["id"]] = acum
    return _cum[c["id"]]


V_MAX = 30.0          # km/h: nadie corre más; limita cuánto puede avanzar el km entre dos puntos
V_ESP = 12.0          # km/h: ritmo normal, para elegir entre dos pasos por el mismo sitio
FUERA_LIBRE = 6       # puntos seguidos sin encajar en la ruta: se vuelve a buscar en toda ella (móvil reiniciado, GPS perdido)


def _elegir_km(cum, coords, la, lo, desde, dt, libre):
    """Km de la ruta de un punto GPS, o None si está a más de 150 m. Hay recorridos que pasan por las mismas calles
    más de una vez (ida y vuelta, lazos): el punto más cercano a secas puede ser el del OTRO paso y el km saltaba
    kilómetros hacia delante (en la simulación del 16K, 6 km). Por eso solo vale avanzar lo que da de sí el tiempo
    desde el punto anterior, y entre dos pasos cercanos gana el más próximo a donde se espera al corredor."""
    dt = 60.0 if dt is None else max(1.0, float(dt))
    delante = 999.0 if libre else min(8.0, 0.35 + V_MAX * dt / 3600)
    esperado = desde if libre else desde + min(delante, V_ESP * dt / 3600)
    mejor = None
    # descartar por latitud y longitud antes de la trigonometría: 300 puntos fuera de una ruta de 100 km paraban a todos casi 2 s
    m_la = 0.0015
    m_lo = m_la / max(0.05, math.cos(math.radians(la)))
    for j in range(bisect_left(cum, desde - 0.5), len(coords)):      # directo a su tramo: desde el principio, miles de vueltas por punto
        p = coords[j]
        if cum[j] > desde + delante:
            break
        if abs(p[1] - la) > m_la or abs(p[0] - lo) > m_lo:
            continue
        d = _km((la, lo), (p[1], p[0]))
        if d >= 0.15:
            continue
        coste = d * 1000 + 0.05 * abs(cum[j] - esperado) * 1000
        if mejor is None or coste < mejor[0]:
            mejor = (coste, j)
    if not mejor:
        return None
    # y dentro de sus dos tramos, el sitio justo: con el punto a secas (uno cada 50 m) los parciales bailaban hasta 8 s
    j, lon1 = mejor[1], math.cos(math.radians(la))
    cerca = (9e9, cum[j])
    for i in (j - 1, j):
        if 0 <= i < len(coords) - 1:
            (ax, ay), (bx, by) = coords[i][:2], coords[i + 1][:2]
            dx, dy, px, py = (bx - ax) * lon1, by - ay, (lo - ax) * lon1, la - ay
            f = max(0.0, min(1.0, (px * dx + py * dy) / ((dx * dx + dy * dy) or 1e-18)))
            cerca = min(cerca, ((px - f * dx) ** 2 + (py - f * dy) ** 2, cum[i] + f * (cum[i + 1] - cum[i])))
    return min(max(cerca[1], desde - 0.5), desde + delante)


def km_tapado(coords, cum, km, ocultar_m):
    """El km que se puede enseñar de quien está en la zona oculta: el del borde de la zona, no el suyo (con la ruta a la vista, el
    km es el sitio exacto). En la de la salida, 0."""
    d = ocultar_m / 1000
    ini, fin_ = coords[0], coords[-1]
    sale = next((k for k, p in zip(cum, coords) if _km((p[1], p[0]), (ini[1], ini[0])) >= d), cum[-1])
    entra = next((k for k, p in zip(reversed(cum), reversed(coords)) if _km((p[1], p[0]), (fin_[1], fin_[0])) >= d), 0.0)
    return 0.0 if km < sale else min(km, max(entra, sale))


def _pico(antes, la, lo, t, seguidos):
    """¿Un salto imposible del GPS? El km solo va hacia delante: un punto suelto 250 m más allá dejaba al corredor adelantado más
    de un minuto. Si se repite no es un pico: es que está allí de verdad (dos seguidos como mucho)."""
    return bool(antes) and seguidos < 2 and _km((antes[0], antes[1]), (la, lo)) * 1000 > 30 + V_MAX / 3.6 * max(1.0, t - antes[2])


def _km_en_ruta(c, la, lo, desde, dt=None, libre=False):
    """Km de la ruta del punto, siempre hacia delante y sin saltos (ver _elegir_km), o None si está lejos (> 150 m)."""
    return _elegir_km(_cum_de(c), c["coords"], la, lo, desde, dt, libre)


def estado(raiz, id_, cid):
    return _leer(_f(raiz, id_, cid), {}) or {}


_ultimos = {}                       # identificador → sus últimas líneas apuntadas


def _abrir_privado(ruta):
    """Descriptor para añadir a un fichero que solo lee su dueño."""
    return os.open(ruta, os.O_WRONLY | os.O_CREAT | os.O_APPEND, 0o600)


def recibir(raiz, ident, puntos, ahora=None):
    """Puntos de un corredor (los de server.puntos_traccar): cómo va (ver _situacion), o False si el identificador no es de ninguna carrera."""
    ahora = ahora or time.time()
    # 3000 puntos (más de 4 h a uno cada 5 s) por envío; la app manda de 300 en 300. Sin tope, uno solo paraba a los demás
    con_pos = sorted((p for p in puntos if p.get("lat") is not None), key=lambda p: p["t"])[-3000:]
    with _lock:                                           # buscar y escribir, juntos: si se borra en medio, sus puntos volvían a nacer
        c, co = buscar(raiz, ident)
        if not c:
            return False
        st = estado(raiz, c["id"], co["cid"])
        if st.get("retirado"):
            return "retirado"                             # se ignoran sus puntos
        if con_pos:
            st["movil_t"] = round(ahora)                  # solo la hora: para decirle a su dueño que el móvil está conectado
        bat = [p["bateria"] for p in puntos if p.get("bateria") is not None]
        if bat:
            st["bateria"] = round(bat[-1])
        sal = salida(c)
        hasta_h = fin(c)
        # solo se guarda lo que cae en la carrera: lo de antes (en casa, en el autobús), lo de días después si se deja el móvil
        # encendido y lo de después de llegar (de vuelta a casa) no se apunta en el servidor
        desde, hasta = sal.timestamp() - ANTES.total_seconds(), hasta_h + GRACIA_FIN_S
        lleg = st.get("llegada")
        con_pos = [p for p in con_pos if desde <= p["t"] <= hasta and not (lleg and p["t"] > lleg + GRACIA_LLEGADA_S)]
        # el móvil repite el lote si no le llega el «recibido»: el mismo punto no se apunta dos veces
        filas = [json.dumps([round(p["t"], 1), round(p["lat"], 6), round(p["lon"], 6)]) + "\n" for p in con_pos]
        vistos = _ultimos.setdefault(co["ident"], {})
        filas = [x for x in dict.fromkeys(filas) if x not in vistos][:max(0, MAX_PUNTOS - st.get("n_pts", 0))]
        if filas:
            with open(_abrir_privado(_f(raiz, c["id"], co["cid"], "pts")), "a", encoding="utf-8") as f:
                f.writelines(filas)
            st["n_pts"] = st.get("n_pts", 0) + len(filas)
            vistos.update(dict.fromkeys(filas))
            for viejo in list(vistos)[:-3000]:
                del vistos[viejo]
        # (los puntos ya son de la carrera: si llegan todos juntos cuando ya pasó el límite —un móvil sin cobertura— también valen)
        if not st.get("en_marcha") and con_pos and sal - ANTES <= datetime.fromtimestamp(ahora, timezone.utc):
            st["en_marcha"] = sal.astimezone(timezone.utc).isoformat()
        meta = (c["coords"][-1][1], c["coords"][-1][0])
        minimo_meta = PARTE_PARA_META * _cum_de(c)[-1]
        for p in con_pos:
            ult = st.get("ult")
            if ult and p["t"] <= ult[2]:
                continue                                  # repetido o viejo (la cola de Traccar al volver la cobertura)
            v = _km((ult[0], ult[1]), (p["lat"], p["lon"])) / max(1.0, p["t"] - ult[2]) * 3600 if ult else 0
            pico = _pico(ult, p["lat"], p["lon"], p["t"], st.get("picos", 0))
            st["picos"] = st.get("picos", 0) + 1 if pico else 0
            if pico:
                continue                                  # ni el km ni el sitio del mapa
            st["ult"] = [p["lat"], p["lon"], p["t"]]
            if not st.get("en_marcha") or st.get("llegada"):
                continue
            # salida real: tres puntos seguidos moviéndose, desde la hora oficial (cuenta desde el primero)
            if not st.get("salida_real") and p["t"] >= sal.timestamp():
                rec = st.setdefault("rec", [])
                rec.append([p["t"], p["lat"], p["lon"]])
                del rec[:-5]
                if len(rec) == 5:
                    a = rec[0]
                    dt_v = p["t"] - a[0]
                    vv = _km((a[1], a[2]), (p["lat"], p["lon"])) / dt_v * 3600 if dt_v > 0 else 0.0
                    if vv > VEL_SALIDA:
                        st["mov_n"] = st.get("mov_n", 0) + 1
                        if st["mov_n"] >= 2:
                            st["salida_real"] = a[0]           # donde empezó la ventana: cuando de verdad empezó a moverse
                            for k_ in ("mov_n", "mov_t0", "rec"):
                                st.pop(k_, None)
                    else:
                        st["mov_n"] = 0
            medio = st.get("medio")                       # sin salida aún y ya visto en mitad de la ruta: [km al verlo, km ahora]
            k = _km_en_ruta(c, p["lat"], p["lon"], medio[1] if medio else st.get("km", 0), p["t"] - ult[2] if ult else None, st.get("fuera_n", 0) >= FUERA_LIBRE)
            st["fuera_n"] = 0 if k is not None else st.get("fuera_n", 0) + 1
            # con la salida retrasada se calienta trotando arriba y abajo: si vuelve a la línea sin haber pasado del medio km, aún no
            # había salido (el tiempo contaba desde el calentamiento)
            if st.get("salida_real") and k is not None and k < 0.03 and 0.1 <= st.get("km", 0) < 0.5:
                st.pop("salida_real")
                st["km"], st["rec"], st["mov_n"], st["linea_t"] = 0, [], 0, p["t"]
            # quien anda (o sube despacio) no llega a la velocidad de salida y se quedaba en «Aún sin salir» toda la carrera: pasada
            # la hora, avanzar 300 m por la ruta también es haber salido (cuenta desde que dejó la línea de salida)
            if not st.get("salida_real") and k is not None and p["t"] >= sal.timestamp():
                if k < 0.05:
                    st["linea_t"] = p["t"]
                    st.pop("medio", None)
                elif _km((p["lat"], p["lon"]), (c["coords"][0][1], c["coords"][0][0])) > 0.15:
                    # quien va andando y enciende el móvil en el km 4 no salía nunca: cuenta lo que avanza desde donde se le ve
                    medio = st["medio"] = [medio[0] if medio else k, max(k, medio[1] if medio else k)]
                    if (st.get("linea_t") and 0.3 <= k < 3) or medio[1] - medio[0] >= 0.3:
                        st["salida_real"] = st.pop("linea_t", None) or sal.timestamp()
            if st.get("salida_real"):
                for k_ in ("mov_n", "mov_t0", "rec", "medio"):
                    st.pop(k_, None)
            if k is not None and st.get("salida_real"):
                st["km"] = max(st.get("km", 0), k)
            # el GPX puede acabar más allá del arco (o el GPS quedarse corto): parado 3 min cerca de la meta con casi todo hecho
            # también es haber llegado, y a la hora en que se paró; si no, su tiempo no se paraba nunca
            q = st.get("quieto")
            if not q or _km((q[1], q[2]), (p["lat"], p["lon"])) > 0.06:
                q = [None, p["lat"], p["lon"]]
            if q[0] is None and ult and v < 3:
                q[0] = ult[2]
            st["quieto"] = q
            if q[0] and p["t"] - q[0] >= 180 and st.get("salida_real") and not st.get("cerca") and st.get("km", 0) >= PARTE_CASI * _cum_de(c)[-1] \
                    and _km((p["lat"], p["lon"]), meta) < 0.3:
                st["llegada"] = q[0]
                continue
            # meta: el punto más cercano a la meta del tramo final, en cuanto se aleja o se para
            if st.get("salida_real") and st.get("km", 0) >= minimo_meta:
                d = _km((p["lat"], p["lon"]), meta) * 1000
                cerca = st.get("cerca")
                # solo cuenta en los últimos metros del recorrido: el trazado puede dar vueltas a menos de 100 m de la meta
                # durante cientos de metros (el 16K de Tui) y daba la llegada 1-2 min antes de tiempo
                if d < CERCA_META_M and st.get("km", 0) >= _cum_de(c)[-1] - KM_ULTIMOS and (not cerca or d < cerca[0]):
                    st["cerca"], st["lejos_n"] = [d, p["t"]], 0
                elif cerca:
                    st["lejos_n"] = st.get("lejos_n", 0) + (1 if d > cerca[0] + 3 or v < 2 else 0)
                    if st["lejos_n"] >= 2 or d >= CERCA_META_M:
                        st["llegada"] = cerca[1]
        u = st.get("ult")
        if u and st.get("fuera_n"):                       # ¿cuánto se ha ido del recorrido?
            st["lejos"] = round(min(_km((u[0], u[1]), (x[1], x[0])) for x in aclarar(c["coords"], 600)), 1)
        else:
            st.pop("lejos", None)
        _escribir(_f(raiz, c["id"], co["cid"]), st)
    return _situacion(st)


def empezar_desde_app(raiz, ident):
    """«Empezar seguimiento» en la app Android: en marcha si es el día (como el primer punto)."""
    c, co = buscar(raiz, ident)
    if not c:
        return "no", "Este móvil no es de ninguna carrera"
    sal, ahora = salida(c), datetime.now(timezone.utc)
    if not sal - timedelta(hours=6) <= ahora or ahora.timestamp() > fin(c):
        return "otro_dia", f"La carrera es el {c['fecha']} a las {c['hora_salida']}: hoy es solo una prueba"
    with _lock:
        if not buscar(raiz, ident)[0]:
            return "no", "Este móvil no es de ninguna carrera"
        st = estado(raiz, c["id"], co["cid"])
        if st.get("en_marcha"):
            return "ya_estaba", "Ya estabas en marcha en la web"
        st["en_marcha"] = sal.astimezone(timezone.utc).isoformat()
        _escribir(_f(raiz, c["id"], co["cid"]), st)
    return "empezada", f"En marcha en la web (salida a las {c['hora_salida']})"


def app_abierta(raiz, ident):
    """La app Android ha bajado su plan: ya está configurada con esta carrera (aunque aún no mande posiciones)."""
    with _lock:
        c, co = buscar(raiz, ident)
        if c:
            st = estado(raiz, c["id"], co["cid"])
            if not st.get("app_t"):
                st["app_t"] = round(time.time())
                _escribir(_f(raiz, c["id"], co["cid"]), st)


def movil(st, ahora=None):
    """Lo que se le enseña al corredor (solo a él) de su móvil: si la app está puesta y hace cuánto llegó su última señal."""
    t = st.get("movil_t") or (st.get("ult") or [0, 0, 0])[2]
    return {"app": bool(st.get("app_t")), "hace": max(0, round((ahora or time.time()) - t)) if t else None, "bateria": st.get("bateria")}


def plan_app(c):
    """Lo mismo que el plan de la carrera del dueño, para la app Android (que no cambia)."""
    pl = c.get("plan") or {}
    return {"carrera": {"nombre": c["nombre"], "fecha": c["fecha"], "hora_salida": c["hora_salida"], "zona_horaria": c.get("zona") or ZONA,
                        "distancia_km": c.get("distancia_km"), "desnivel_m": c.get("desnivel_m"), "limite_h": c.get("limite_h")},
            "ruta": [[x[0], x[1]] for x in c["coords"]],
            "perfil": c.get("perfil") or [], "avituallamientos": c.get("avituallamientos") or [],
            "avisos": pl.get("avisos", []), "subidas": pl.get("subidas", []), "restante": pl.get("restante", []),
            "generado": c.get("cambiada") or c.get("creada")}


def guardar_foto(raiz, ident, png):
    """Foto del corredor (PNG pequeño, ya validado). False si el identificador no vale."""
    with _lock:
        c, co = buscar(raiz, ident)
        if not c:
            return False
        ruta = _f(raiz, c["id"], co["cid"], "png")
        fd, tmp = tempfile.mkstemp(dir=os.path.dirname(ruta), prefix=".foto.", suffix=".tmp")
        with os.fdopen(fd, "wb") as f:
            f.write(png)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, ruta)
        st = estado(raiz, c["id"], co["cid"])
        st["foto"] = int(time.time())
        _escribir(_f(raiz, c["id"], co["cid"]), st)
    return True


def quitar_foto(raiz, ident):
    with _lock:
        c, co = buscar(raiz, ident)
        if not c:
            return False
        try:
            os.remove(_f(raiz, c["id"], co["cid"], "png"))
        except OSError:
            pass
        st = estado(raiz, c["id"], co["cid"])
        if st.pop("foto", None) is not None:
            _escribir(_f(raiz, c["id"], co["cid"]), st)
    return True


def ruta_foto(raiz, id_, cid):
    try:
        ruta = _f(raiz, id_, cid, "png")
    except ValueError:
        return None
    return ruta if os.path.isfile(ruta) else None


def retirar(raiz, ident):
    """El corredor se retira: deja de salir en el mapa y sus puntos ya no cuentan. False si el identificador no vale."""
    with _lock:
        c, co = buscar(raiz, ident)
        if not c:
            return False
        st = estado(raiz, c["id"], co["cid"])
        if st.get("llegada"):
            raise ValueError("ya has llegado a meta: tu tiempo se queda")
        if not st.get("retirado"):
            st["retirado"] = time.time()
            _escribir(_f(raiz, c["id"], co["cid"]), st)
    return True


def volver(raiz, ident, ahora=None):
    """Deshace «Retirarme» mientras la carrera no haya terminado. False si el identificador no vale."""
    c, co = buscar(raiz, ident)
    if not c:
        return False
    if (ahora or time.time()) > fin(c):
        raise ValueError("esta carrera ya terminó")
    with _lock:
        if not buscar(raiz, ident)[0]:
            return False
        st = estado(raiz, c["id"], co["cid"])
        if st.pop("retirado", None) is not None:
            _escribir(_f(raiz, c["id"], co["cid"]), st)
    return True


def abiertas(raiz, usuario, ahora=None):
    """Las carreras de otros a las que un usuario con cuenta puede apuntarse sin enlace (no terminadas ni llenas)."""
    ahora = ahora or time.time()
    out = []
    for id_ in _ids(raiz):
        c = carrera(raiz, id_)
        if not c or c.get("creador") == usuario or any(x.get("usuario") == usuario for x in c["corredores"]):
            continue
        if len(c["corredores"]) >= MAX_CORREDORES or publico(raiz, id_, ahora)["estado"] == "terminada":
            continue
        out.append({"id": id_, "nombre": c["nombre"], "fecha": c["fecha"], "hora_salida": c["hora_salida"],
                    "distancia_km": c.get("distancia_km"), "salida_ts": salida(c).timestamp(),
                    "corredores": [x["nombre"] for x in c["corredores"] if not estado(raiz, id_, x["cid"]).get("retirado")]})
    out.sort(key=lambda x: x["salida_ts"])
    return out


_parciales_cache = {}                # (id, cid) -> (fecha del fichero de puntos, parciales)


_parc_lock = threading.Lock()


def parciales(raiz, id_, cid):
    with _parc_lock:
        return _parciales(raiz, id_, cid)


def _parciales(raiz, id_, cid):
    """Segundos que tardó en cada kilómetro completo, desde su salida real (lista vacía si aún no ha hecho uno)."""
    c = carrera(raiz, id_)
    if not c or not any(x["cid"] == cid for x in c["corredores"]):
        return None
    st = estado(raiz, id_, cid)
    ruta = _f(raiz, id_, cid, "pts")
    if not st.get("salida_real") or not os.path.isfile(ruta):
        return st.get("parciales") or []                  # carrera vieja: los puntos ya se borraron y quedan los parciales
    clave, marca = (id_, cid), os.path.getmtime(ruta)
    hecho = _parciales_cache.get(clave)
    # corriendo entra un punto cada pocos segundos: se rehacen como mucho el 5 % del tiempo (con 5 h de puntos, un cuarto de segundo cada vez)
    if hecho and (hecho[0] == marca or (not st.get("llegada") and time.monotonic() < hecho[2])):
        return hecho[1]
    t_cpu = time.monotonic()
    salida_t, km, siguiente, antes, out = st["salida_real"], 0.0, 1, st["salida_real"], []
    t_ant, fuera, t_ok, ult, picos = None, 0, st["salida_real"], None, 0
    with open(ruta, encoding="utf-8") as f:
        for linea in f:
            try:
                t, la, lo = json.loads(linea)
            except (ValueError, TypeError):
                continue
            if t < salida_t:
                continue
            pico = _pico(ult, la, lo, t, picos)
            picos = picos + 1 if pico else 0
            if pico:
                continue
            ult = (la, lo, t)
            k = _km_en_ruta(c, la, lo, km, t - t_ant if t_ant else None, fuera >= FUERA_LIBRE)
            t_ant = t
            fuera = 0 if k is not None else fuera + 1
            if k is None:
                continue
            km_antes, km = km, max(km, k)
            while km >= siguiente:           # tras un hueco de señal se cruzan varios km de golpe: el tiempo se reparte entre ellos
                cruce = t_ok + (t - t_ok) * (siguiente - km_antes) / (km - km_antes) if km > km_antes else t
                out.append(round(cruce - antes))
                antes, siguiente = cruce, siguiente + 1
            t_ok = t
            if st.get("llegada") and t >= st["llegada"]:
                break
    # el último: una ruta de «10 km» mide 9,99 y al llegar faltaba su km 10
    if st.get("llegada") and 0 < siguiente - _cum_de(c)[-1] < 0.05 and st["llegada"] > antes and len(out) == siguiente - 1:
        out.append(round(st["llegada"] - antes))
    _parciales_cache[clave] = (marca, out, time.monotonic() + min(30, 20 * (time.monotonic() - t_cpu)))
    return out


def _llegada_deducida(st, ahora):
    """Llegó a la meta y apagó el móvil: la llegada es su punto más cercano a ella. None si no es el caso."""
    if not st.get("llegada") and st.get("cerca") and st.get("ult") and not st.get("retirado") and ahora - st["ult"][2] > PARADO_EN_META_S:
        return st["cerca"][1]
    return None


def cerrar_llegadas(raiz, ahora=None):
    """Cada pocos segundos (la Pi con la VIP): guarda las llegadas deducidas. Antes solo se enseñaban: la web decía «En meta», pero
    a los seguidores no les llegaba el aviso y, si luego pulsaba «Retirarme», perdía su tiempo."""
    ahora = ahora or time.time()
    for id_ in _ids(raiz):
        r = resumen(raiz, id_)
        c = carrera(raiz, id_) if r and 0 <= ahora - r["salida_ts"] <= 202 * 3600 else None
        if not c or not 0 <= ahora - salida(c).timestamp() <= ((c.get("limite_h") or 6) + 2) * 3600:
            continue
        for co in c["corredores"]:
            with _lock:
                st = estado(raiz, id_, co["cid"])
                t = _llegada_deducida(st, ahora)
                if t:
                    _escribir(_f(raiz, id_, co["cid"]), dict(st, llegada=t))


def _situacion(st):
    if st.get("retirado"):
        return "retirado"
    if st.get("llegada"):
        return "en_meta"
    if st.get("salida_real"):
        return "corriendo"
    if st.get("en_marcha"):
        return "en_la_salida"
    return "sin_empezar"


def _ocultar_m(raiz, c):
    """Metros sin posición junto a la salida y la meta. En la carrera del dueño manda también lo que diga ahora su carrera.json: aquí
    solo se copiaba al crearla y, puesto después (o la fecha), esta página enseñaba lo que la principal tapaba."""
    p = _leer(os.path.join(raiz, "carrera.json"))
    misma = isinstance(p, dict) and (p.get("fecha"), p.get("hora_salida")) == (c["fecha"], c["hora_salida"]) \
        and any(co.get("usuario") == "dueno" for co in c["corredores"])
    return max(c.get("ocultar_m") or 0, (p.get("ocultar_m") or 0) if misma else 0)


def publico(raiz, id_, ahora=None):
    """Lo que ve cualquiera en /d/<id>: la carrera y cada corredor (posición solo desde que está en marcha)."""
    c, dibujo = _carrera(raiz, id_)
    if not c:
        return None
    ahora = ahora or time.time()
    fin_ts, ocultar = fin(c), _ocultar_m(raiz, c)
    gente = []
    for n, co in enumerate(c["corredores"]):
        st = estado(raiz, id_, co["cid"])
        t_meta = _llegada_deducida(st, ahora)
        if t_meta:
            st = dict(st, llegada=t_meta)
        sit = _situacion(st)
        # privacidad: el móvil puede estar encendido 1-2 h antes (en casa, en el autobús…). Mientras no está en la zona de salida
        # sale «Aún sin salir» y sin posición; y acabada la carrera ya no se sigue en público a quien no llegó (de vuelta a casa).
        if sit == "en_la_salida" and st.get("ult") and _km((st["ult"][0], st["ult"][1]), (c["coords"][0][1], c["coords"][0][0])) > RADIO_SALIDA_KM:
            sit = "sin_empezar"
        fuera_de_tiempo = sit != "en_meta" and ahora > fin_ts + GRACIA_FIN_S
        x = {"cid": co["cid"], "n": n, "nombre": co["nombre"], "situacion": sit, "km": round(st.get("km", 0), 2)}
        if st.get("foto"):
            x["foto"] = st["foto"]
        if sit not in ("sin_empezar", "retirado") and st.get("ult") and not fuera_de_tiempo:
            x["visto"] = st["ult"][2]
            if st.get("lejos", 0) > LEJOS_KM and sit != "en_meta":
                x["lejos"] = True                         # lejos del recorrido: se fue a casa sin pulsar «Retirarme»
            else:
                x["lat"], x["lon"] = st["ult"][0], st["ult"][1]
                if ocultar and 1000 * min(_km((x["lat"], x["lon"]), (e[1], e[0])) for e in (c["coords"][0], c["coords"][-1])) < ocultar:
                    del x["lat"], x["lon"]
                    if sit != "en_meta":
                        x["km"] = round(km_tapado(c["coords"], _cum_de(c), x["km"], ocultar), 2)
            if st.get("bateria") is not None and st["bateria"] < 20:      # solo si se está acabando, que es lo que enseña la web
                x["bateria"] = st["bateria"]
        if st.get("salida_real"):
            x["salida"] = st["salida_real"]
            hasta = st.get("llegada") or st.get("retirado") or ahora      # retirado: su tiempo se para ahí (seguía sumando)
            # carrera acabada sin llegada detectada (apagó el móvil al cruzar la meta, sin batería): el tiempo se para en su
            # último punto; antes seguía contando para siempre
            if not st.get("llegada") and ahora > fin_ts and st.get("ult"):
                hasta = min(ahora, st["ult"][2])
            x["tiempo_s"] = int(max(0, hasta - st["salida_real"]))
        if sit == "en_meta":
            x["lat"], x["lon"] = c["coords"][-1][1], c["coords"][-1][0]
        gente.append(x)
    gente.sort(key=lambda g: (g["situacion"] == "retirado", g["situacion"] != "en_meta", g.get("tiempo_s") if g["situacion"] == "en_meta" else -g["km"]))
    sal = salida(c)
    return {"id": id_, "nombre": c["nombre"], "fecha": c["fecha"], "hora_salida": c["hora_salida"],
            "distancia_km": c.get("distancia_km"), "desnivel_m": c.get("desnivel_m"),
            "ruta": dibujo["ruta"], "perfil": dibujo["perfil"],
            "subidas": c.get("subidas") or [], "salida_ts": sal.timestamp(),
            "estado": _estado_carrera(c, gente, ahora), "corredores": gente}


def _estado_carrera(c, gente, ahora):
    sal = salida(c).timestamp()
    # antes de la salida nadie la ha terminado: con el único apuntado retirado, una carrera de dentro de un mes salía «Terminada»
    if ahora >= sal and gente and all(g["situacion"] in ("en_meta", "retirado") for g in gente):
        return "terminada"
    if ahora > fin(c):
        return "terminada"
    if any(g["situacion"] not in ("sin_empezar", "retirado") for g in gente):     # alguien ya salió (o llegó): en directo hasta que lleguen todos
        return "en_directo"
    return "proxima"


def lista(raiz, ahora=None):
    """Para la portada y Carreras: las de los últimos 60 días y las próximas. Primero las que están en directo."""
    ahora = ahora or time.time()
    out = []
    for id_ in _ids(raiz):
        r = resumen(raiz, id_)
        p = publico(raiz, id_, ahora) if r and ahora - r["salida_ts"] <= 60 * 86400 else None
        if not p:
            continue
        out.append({"id": id_, "nombre": p["nombre"], "fecha": p["fecha"], "hora_salida": p["hora_salida"],
                    "distancia_km": p["distancia_km"], "desnivel_m": p["desnivel_m"], "estado": p["estado"],
                    "corredores": [{"nombre": g["nombre"], "tiempo_s": g.get("tiempo_s") if g["situacion"] == "en_meta" else None}
                                   for g in p["corredores"] if g["situacion"] != "retirado"],
                    "traza": aclarar(p["ruta"], 80), "salida_ts": p["salida_ts"]})
    orden = {"en_directo": 0, "proxima": 1, "terminada": 2}
    out.sort(key=lambda x: (orden[x["estado"]], x["salida_ts"] if x["estado"] == "proxima" else -x["salida_ts"]))
    return out


def corriendo(raiz, ahora=None):
    """Los id de las que se están corriendo ahora (ya dada la salida). Se pregunta en cada página: solo abre las de estos días."""
    ahora = ahora or time.time()
    return [i for i in _ids(raiz) for r in [resumen(raiz, i)]
            if r and 0 <= ahora - r["salida_ts"] <= 73 * 3600 and (publico(raiz, i, ahora) or {}).get("estado") == "en_directo"]


def mias(raiz, usuario):
    """Las carreras de un usuario (las que creó y en las que corre), con SU identificador para configurar el móvil."""
    out = []
    for id_ in _ids(raiz):
        c = carrera(raiz, id_)
        if not c:
            continue
        yo = next((x for x in c["corredores"] if x.get("usuario") == usuario), None)
        if c.get("creador") != usuario and not yo:
            continue
        pub = publico(raiz, id_)      # el mismo estado que la portada: próxima, en directo o terminada (también si ya pasó el límite)
        st = estado(raiz, id_, yo["cid"]) if yo else {}
        out.append({"id": id_, "nombre": c["nombre"], "fecha": c["fecha"], "hora_salida": c["hora_salida"], "salida_ts": salida(c).timestamp(),
                    "estado": pub["estado"] if pub else "terminada",
                    "creador": c.get("creador") == usuario, "movible": c.get("creador") == usuario and movible(raiz, c), "invitacion": c["invitacion"] if c.get("creador") == usuario else None,
                    "ident": yo["ident"] if yo else None, "corredores": [x["nombre"] for x in c["corredores"]],
                    "retirado": bool(st.get("retirado")), "puede_volver": bool(st.get("retirado")) and time.time() <= fin(c), "foto": bool(st.get("foto")), "movil": movil(st) if yo else None})
    out.sort(key=lambda x: x["fecha"], reverse=True)
    return out


def _borrar_ficheros(raiz, id_, co):
    """Todo lo de un corredor en una carrera: estado, puntos y foto."""
    _indice.pop(co["ident"], None)
    _ultimos.pop(co["ident"], None)
    _parciales_cache.pop((id_, co["cid"]), None)
    for ext in ("dat", "pts", "png"):
        try:
            os.remove(_f(raiz, id_, co["cid"], ext))
        except OSError:
            pass


def borrar_corredor(raiz, ident):
    """«Borrar mis datos»: el corredor desaparece de la carrera (nombre, tiempo, puntos y foto). False si el identificador no vale."""
    with _lock:
        c, co = buscar(raiz, ident)
        if not c:
            return False
        c["corredores"] = [x for x in c["corredores"] if x["cid"] != co["cid"]]
        _escribir(_f(raiz, c["id"]), c)
        _borrar_ficheros(raiz, c["id"], co)
    return True


def borrar_solitarias(raiz, usuario):
    """Las carreras que creó `usuario` y en las que no corre nadie más (al borrar su cuenta se van con él)."""
    for id_ in _ids(raiz):
        c = carrera(raiz, id_)
        if c and c.get("creador") == usuario and all(x.get("usuario") == usuario for x in c["corredores"]):
            borrar(raiz, id_, usuario)


def vigentes(raiz, ahora=None):
    """Identificadores de las carreras que no han acabado (o acabaron hace menos de un día)."""
    ahora = ahora or time.time()
    return {co["ident"] for c in (carrera(raiz, i) for i in _ids(raiz)) if c and ahora < fin(c) + DIAS_AVISOS * 86400 for co in c["corredores"]}


def purgar_viejos(raiz, dias, ahora=None):
    """Pasados `dias` del final, se borran las posiciones de cada corredor (de dónde salió, por dónde fue y a qué hora). Quedan su
    nombre, su tiempo y sus parciales. También se van los ficheros sueltos de carreras o corredores que ya no existen."""
    ahora, n = ahora or time.time(), 0
    with _lock:
        ids = _ids(raiz)
        for id_ in ids:
            c = carrera(raiz, id_)
            if not c or ahora < fin(c) + dias * 86400:
                continue
            for co in c["corredores"]:
                pts = _f(raiz, id_, co["cid"], "pts")
                if not os.path.isfile(pts):
                    continue
                st = estado(raiz, id_, co["cid"])
                st["parciales"] = parciales(raiz, id_, co["cid"])
                if st.get("ult"):
                    st["ult"] = [round(st["ult"][0]), round(st["ult"][1]), st["ult"][2]]      # la hora hace falta para su tiempo; el sitio, no
                for k in ("rec", "quieto", "medio", "bateria", "lejos"):
                    st.pop(k, None)
                _escribir(_f(raiz, id_, co["cid"]), st)
                os.remove(pts)
                n += 1
        try:
            nombres = os.listdir(_dir(raiz))
        except OSError:
            nombres = []
        for nom in nombres:
            m = re.fullmatch(r"([0-9a-f]{10})\.([0-9a-f]{8})\.(dat|pts|png)", nom)
            if not m:
                continue
            c = carrera(raiz, m.group(1))
            # con la carrera en su sitio pero ilegible (tarjeta con errores) no se toca nada
            if (m.group(1) not in ids) or (c and all(x["cid"] != m.group(2) for x in c["corredores"])):
                try:
                    os.remove(os.path.join(_dir(raiz), nom))
                except OSError:
                    pass
    return n


def borrar(raiz, id_, usuario=None):
    """La borra su creador (o el dueño de la web, con usuario=None)."""
    with _lock:
        c = carrera(raiz, id_)
        if not c or (usuario is not None and c.get("creador") != usuario):
            return False
        for co in c["corredores"]:
            _borrar_ficheros(raiz, id_, co)
        os.remove(_f(raiz, id_))
        _cum.pop(id_, None)
    return True


def purgar_ausentes(raiz, vivos):
    """Corredores con cuenta que ya no existe (invitado caducado o borrado): fuera sus datos (su nombre en la carrera, su tiempo, sus
    puntos y su foto). La carrera se queda con su recorrido si corre alguien más (sin creador: la puede borrar el dueño); si no
    queda nadie, se borra: el recorrido puede salir de su casa.
    `vivos` son los usuarios que siguen existiendo. Devuelve cuántos corredores se han quitado."""
    n = 0
    with _lock:
        for id_ in _ids(raiz):
            c = carrera(raiz, id_)
            if not c:
                continue
            cambio = False
            for co in [x for x in c["corredores"] if x.get("usuario") and x["usuario"] not in vivos]:
                _borrar_ficheros(raiz, id_, co)
                c["corredores"].remove(co)
                n += 1
                cambio = True
            if c.get("creador") and c["creador"] not in vivos:
                c["creador"] = None
                c["invitacion"] = secrets.token_urlsafe(9)      # el enlace de invitación viejo deja de valer
                cambio = True
            if not c.get("creador") and not c["corredores"]:
                borrar(raiz, id_)
            elif cambio:
                _escribir(_f(raiz, id_), c)
    return n


SEGUIDORES, AVISADOS = ".push_directo.json", ".push_directo_estado.json"
MAX_SEGUIDORES = 200


def seguir(raiz, av, id_, sub):
    """Apunta ESTE móvil a los avisos de una carrera en directo. `av` es avisos_web (valida y guarda)."""
    try:
        c = carrera(raiz, id_)
    except ValueError:
        return False
    if not c or not av.valida(sub):
        return False
    with av.LOCK:
        d = av._leer(raiz, SEGUIDORES, {})
        lista = [s for s in d.get(id_, []) if s.get("endpoint") != sub["endpoint"]]
        if len(lista) >= MAX_SEGUIDORES:
            return False        # llena: no se echa a ningún seguidor de verdad
        d[id_] = lista + [{"endpoint": sub["endpoint"], "keys": sub["keys"]}]
        av._escribir(raiz, SEGUIDORES, d)
    return True


def dejar(raiz, av, id_, endpoint):
    with av.LOCK:
        d = av._leer(raiz, SEGUIDORES, {})
        if id_ in d:
            d[id_] = [s for s in d[id_] if s.get("endpoint") != endpoint]
            if not d[id_]:
                del d[id_]
            av._escribir(raiz, SEGUIDORES, d)


def avisar_seguidores(raiz, av, ahora=None):
    """Cada pocos segundos (la Pi con la VIP): salida, meta o retirada de cada corredor, una vez cada una y solo si es reciente
    (menos de 10 min: quien se apunta tarde no recibe lo de hace una hora). Devuelve cuántos avisos ha mandado."""
    ahora = ahora or time.time()
    subs = av._leer(raiz, SEGUIDORES, {})
    if not subs or not av.clave_publica():
        return 0
    est = av._leer(raiz, AVISADOS, {})
    antes_est = json.dumps(est, sort_keys=True)
    n, envios = 0, []
    cerradas, quitadas = set(), {}      # lo que hay que quitar del fichero de seguidores (se relee al final: puede haber altas nuevas)
    for id_ in list(subs):
        c = carrera(raiz, id_)
        if not c or ahora > fin(c) + DIAS_AVISOS * 86400:      # borrada, o acabada: sus suscripciones ya no sirven para nada
            subs.pop(id_, None)
            est.pop(id_, None)
            cerradas.add(id_)
            continue
        cambio = c.get("cambiada")                # le han cambiado el día o la hora
        if cambio and cambio not in est.setdefault(id_, {}).setdefault("hora", []):
            est[id_]["hora"] = [cambio]
            if ahora - datetime.fromisoformat(cambio).timestamp() <= 600 and subs.get(id_):
                a, m, d = c["fecha"].split("-")
                envios.append((id_, {"title": c["nombre"], "body": f"Cambia la salida: {d}/{m}/{a} a las {c['hora_salida']}", "tag": f"dir-{id_}-hora", "url": f"/d/{id_}"}))
        for co in c["corredores"]:
            st = estado(raiz, id_, co["cid"])
            hechos = est.setdefault(id_, {}).setdefault(co["cid"], [])
            evs = []
            if st.get("salida_real") and "salida" not in hechos:
                evs.append(("salida", st["salida_real"], f"{co['nombre']} ha salido"))
            if st.get("llegada") and st.get("salida_real") and "meta" not in hechos:
                t = int(st["llegada"] - st["salida_real"])
                evs.append(("meta", st["llegada"], f"{co['nombre']} ha llegado a meta en {t // 3600}h {t % 3600 // 60:02d}m"))
            if st.get("retirado") and "retirado" not in hechos:
                evs.append(("retirado", st["retirado"], f"{co['nombre']} se ha retirado"))
            for clave, cuando, texto in evs:
                hechos.append(clave)
                if ahora - cuando > 600 or not subs.get(id_):
                    continue
                envios.append((id_, {"title": c["nombre"], "body": texto, "tag": f"dir-{id_}-{co['cid']}-{clave}", "url": f"/d/{id_}"}))
    # primero se apunta y luego se manda: al revés, con la tarjeta llena el mismo aviso salía cada 15 s
    if json.dumps(est, sort_keys=True) != antes_est:
        with av.LOCK:
            av._escribir(raiz, AVISADOS, est)
    for id_, aviso in envios:
        caducadas = av.enviar(subs[id_], aviso)
        n += 1
        if caducadas:
            subs[id_] = [s for s in subs[id_] if s.get("endpoint") not in caducadas]
            quitadas.setdefault(id_, set()).update(caducadas)
    with av.LOCK:
        if cerradas or quitadas:
            actual = av._leer(raiz, SEGUIDORES, {})
            for id_ in cerradas:
                actual.pop(id_, None)
            for id_, eps in quitadas.items():
                if id_ in actual:
                    actual[id_] = [s for s in actual[id_] if s.get("endpoint") not in eps]
                    if not actual[id_]:
                        del actual[id_]
            av._escribir(raiz, SEGUIDORES, actual)
    return n


def todas(raiz):
    """Para el panel del dueño."""
    return [{"id": i, "nombre": c["nombre"], "fecha": c["fecha"], "hora_salida": c["hora_salida"], "creador": c.get("creador"),
             "corredores": [x["nombre"] for x in c["corredores"]]} for i in _ids(raiz) for c in [carrera(raiz, i)] if c]
