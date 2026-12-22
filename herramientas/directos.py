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


def _escribir(ruta, datos):
    os.makedirs(os.path.dirname(ruta), mode=0o700, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=os.path.dirname(ruta), prefix=".", suffix=".tmp")
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        json.dump(datos, f, ensure_ascii=False)
        f.flush()
        os.fsync(f.fileno())
    os.replace(tmp, ruta)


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


def carrera(raiz, id_):
    return _leer(_f(raiz, id_)) if ID_RE.match(str(id_ or "")) else None


def _ids(raiz):
    try:
        return sorted(n[:-4] for n in os.listdir(_dir(raiz)) if n.endswith(".dat") and ID_RE.match(n[:-4]))
    except OSError:
        return []


def salida(c):
    y, m, d = (int(x) for x in c["fecha"].split("-"))
    hh, mm = (int(x) for x in c["hora_salida"].split(":"))
    return datetime(y, m, d, hh, mm, tzinfo=ZoneInfo(c.get("zona") or ZONA))


def _nuevo_corredor(nombre, usuario=None):
    return {"cid": secrets.token_hex(4), "nombre": _texto(nombre, 30) or "Corredor", "usuario": usuario,
            "ident": IDENT_PREFIJO + secrets.token_urlsafe(18), "creado": datetime.now(timezone.utc).isoformat()}


def crear(raiz, usuario, nombre_corredor, ruta, fecha, hora, calcular, limite_h=6):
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
         "zona": ZONA, "limite_h": limite_h, "creador": usuario, "creada": datetime.now(timezone.utc).isoformat(),
         "invitacion": secrets.token_urlsafe(9), "coords": densificar(ruta["coords"]), "perfil": perfil, "avituallamientos": avit,
         "distancia_km": ruta.get("distancia_km"), "desnivel_m": ruta.get("desnivel_m"), "subidas": ruta.get("subidas") or [],
         "plan": plan, "corredores": [yo]}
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
        if (ahora or time.time()) > (salida(c) + timedelta(hours=c.get("limite_h") or 6)).timestamp() \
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
    for j, p in enumerate(coords):
        if cum[j] < desde - 0.5:
            continue
        if cum[j] > desde + delante:
            break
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


def _pico(antes, la, lo, t, seguidos):
    """¿Un salto imposible del GPS? El km solo va hacia delante: un punto suelto 250 m más allá dejaba al corredor adelantado más
    de un minuto. Si se repite no es un pico: es que está allí de verdad (dos seguidos como mucho)."""
    return bool(antes) and seguidos < 2 and _km((antes[0], antes[1]), (la, lo)) * 1000 > 30 + V_MAX / 3.6 * max(1.0, t - antes[2])


def _km_en_ruta(c, la, lo, desde, dt=None, libre=False):
    """Km de la ruta del punto, siempre hacia delante y sin saltos (ver _elegir_km), o None si está lejos (> 150 m)."""
    return _elegir_km(_cum_de(c), c["coords"], la, lo, desde, dt, libre)


def estado(raiz, id_, cid):
    return _leer(_f(raiz, id_, cid), {}) or {}


def recibir(raiz, ident, puntos, ahora=None):
    """Puntos de un corredor (los de server.puntos_traccar). False si el identificador no es de ninguna carrera."""
    c, co = buscar(raiz, ident)
    if not c:
        return False
    ahora = ahora or time.time()
    con_pos = sorted((p for p in puntos if p.get("lat") is not None), key=lambda p: p["t"])
    with _lock:
        st = estado(raiz, c["id"], co["cid"])
        if st.get("retirado"):
            return True                                   # retirado: se ignoran sus puntos
        bat = [p["bateria"] for p in puntos if p.get("bateria") is not None]
        if bat:
            st["bateria"] = round(bat[-1])
        sal = salida(c)
        fin = sal + timedelta(hours=c.get("limite_h") or 6)
        # solo se guarda lo que cae en la carrera: lo de antes (en casa, en el autobús), lo de días después si se deja el móvil
        # encendido y lo de después de llegar (de vuelta a casa) no se apunta en el servidor
        desde, hasta = sal.timestamp() - ANTES.total_seconds(), fin.timestamp() + GRACIA_FIN_S
        lleg = st.get("llegada")
        con_pos = [p for p in con_pos if desde <= p["t"] <= hasta and not (lleg and p["t"] > lleg + GRACIA_LLEGADA_S)]
        if con_pos:
            with open(_f(raiz, c["id"], co["cid"], "pts"), "a", encoding="utf-8") as f:
                for p in con_pos:
                    f.write(json.dumps([round(p["t"], 1), round(p["lat"], 6), round(p["lon"], 6)]) + "\n")
        if not st.get("en_marcha") and con_pos and sal - ANTES <= datetime.fromtimestamp(ahora, timezone.utc) <= fin:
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
            k = _km_en_ruta(c, p["lat"], p["lon"], st.get("km", 0), p["t"] - ult[2] if ult else None, st.get("fuera_n", 0) >= FUERA_LIBRE)
            st["fuera_n"] = 0 if k is not None else st.get("fuera_n", 0) + 1
            # quien anda (o sube despacio) no llega a la velocidad de salida y se quedaba en «Aún sin salir» toda la carrera: pasada
            # la hora, avanzar 300 m por la ruta también es haber salido (cuenta desde que dejó la línea de salida)
            if not st.get("salida_real") and k is not None and p["t"] >= sal.timestamp():
                if k < 0.05:
                    st["linea_t"] = p["t"]
                elif 0.3 <= k < 3 and _km((p["lat"], p["lon"]), (c["coords"][0][1], c["coords"][0][0])) > 0.15:
                    st["salida_real"] = st.pop("linea_t", None) or sal.timestamp()
                    for k_ in ("mov_n", "mov_t0", "rec"):
                        st.pop(k_, None)
            if k is not None and st.get("salida_real"):
                st["km"] = max(st.get("km", 0), k)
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
        _escribir(_f(raiz, c["id"], co["cid"]), st)
    return True


def empezar_desde_app(raiz, ident):
    """«Empezar seguimiento» en la app Android: en marcha si es el día (como el primer punto)."""
    c, co = buscar(raiz, ident)
    if not c:
        return "no", "Este móvil no es de ninguna carrera"
    sal, ahora = salida(c), datetime.now(timezone.utc)
    if not sal - timedelta(hours=6) <= ahora <= sal + timedelta(hours=c.get("limite_h") or 6):
        return "otro_dia", f"La carrera es el {c['fecha']} a las {c['hora_salida']}: hoy es solo una prueba"
    with _lock:
        st = estado(raiz, c["id"], co["cid"])
        if st.get("en_marcha"):
            return "ya_estaba", "Ya estabas en marcha en la web"
        st["en_marcha"] = sal.astimezone(timezone.utc).isoformat()
        _escribir(_f(raiz, c["id"], co["cid"]), st)
    return "empezada", f"En marcha en la web (salida a las {c['hora_salida']})"


def plan_app(c):
    """Lo mismo que el plan de la carrera del dueño, para la app Android (que no cambia)."""
    pl = c.get("plan") or {}
    return {"carrera": {"nombre": c["nombre"], "fecha": c["fecha"], "hora_salida": c["hora_salida"], "zona_horaria": c.get("zona") or ZONA,
                        "distancia_km": c.get("distancia_km"), "desnivel_m": c.get("desnivel_m"), "limite_h": c.get("limite_h")},
            "ruta": [[x[0], x[1]] for x in c["coords"]],
            "perfil": c.get("perfil") or [], "avituallamientos": c.get("avituallamientos") or [],
            "avisos": pl.get("avisos", []), "subidas": pl.get("subidas", []), "restante": pl.get("restante", []),
            "generado": c.get("creada")}


def guardar_foto(raiz, ident, png):
    """Foto del corredor (PNG pequeño, ya validado). False si el identificador no vale."""
    c, co = buscar(raiz, ident)
    if not c:
        return False
    with _lock:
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
    c, co = buscar(raiz, ident)
    if not c:
        return False
    with _lock:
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
    c, co = buscar(raiz, ident)
    if not c:
        return False
    with _lock:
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
    if (ahora or time.time()) > (salida(c) + timedelta(hours=c.get("limite_h") or 6)).timestamp():
        raise ValueError("esta carrera ya terminó")
    with _lock:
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
        return []
    clave, marca = (id_, cid), os.path.getmtime(ruta)
    if clave in _parciales_cache and _parciales_cache[clave][0] == marca:
        return _parciales_cache[clave][1]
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
    _parciales_cache[clave] = (marca, out)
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
        c = carrera(raiz, id_)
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


def publico(raiz, id_, ahora=None):
    """Lo que ve cualquiera en /d/<id>: la carrera y cada corredor (posición solo desde que está en marcha)."""
    c = carrera(raiz, id_)
    if not c:
        return None
    ahora = ahora or time.time()
    fin_ts = salida(c).timestamp() + (c.get("limite_h") or 6) * 3600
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
            x["lat"], x["lon"], x["visto"] = st["ult"][0], st["ult"][1], st["ult"][2]
            x["bateria"] = st.get("bateria")
        if st.get("salida_real"):
            x["salida"] = st["salida_real"]
            hasta = st.get("llegada") or ahora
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
            "ruta": [[round(x[0], 5), round(x[1], 5)] for x in aclarar(c["coords"], 600)],
            "perfil": aclarar(c.get("perfil") or [], 150),
            "subidas": c.get("subidas") or [], "salida_ts": sal.timestamp(),
            "estado": _estado_carrera(c, gente, ahora), "corredores": gente}


def _estado_carrera(c, gente, ahora):
    sal = salida(c).timestamp()
    # antes de la salida nadie la ha terminado: con el único apuntado retirado, una carrera de dentro de un mes salía «Terminada»
    if ahora >= sal and gente and all(g["situacion"] in ("en_meta", "retirado") for g in gente):
        return "terminada"
    if ahora > sal + (c.get("limite_h") or 6) * 3600:
        return "terminada"
    if any(g["situacion"] not in ("sin_empezar", "retirado") for g in gente):     # alguien ya salió (o llegó): en directo hasta que lleguen todos
        return "en_directo"
    return "proxima"


def lista(raiz, ahora=None):
    """Para la portada y Carreras: las de los últimos 60 días y las próximas. Primero las que están en directo."""
    ahora = ahora or time.time()
    out = []
    for id_ in _ids(raiz):
        p = publico(raiz, id_, ahora)
        if not p or ahora - p["salida_ts"] > 60 * 86400:
            continue
        out.append({"id": id_, "nombre": p["nombre"], "fecha": p["fecha"], "hora_salida": p["hora_salida"],
                    "distancia_km": p["distancia_km"], "desnivel_m": p["desnivel_m"], "estado": p["estado"],
                    "corredores": [{"nombre": g["nombre"], "tiempo_s": g.get("tiempo_s") if g["situacion"] == "en_meta" else None}
                                   for g in p["corredores"] if g["situacion"] != "retirado"],
                    "traza": aclarar(p["ruta"], 80), "salida_ts": p["salida_ts"]})
    orden = {"en_directo": 0, "proxima": 1, "terminada": 2}
    out.sort(key=lambda x: (orden[x["estado"]], x["salida_ts"] if x["estado"] == "proxima" else -x["salida_ts"]))
    return out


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
        out.append({"id": id_, "nombre": c["nombre"], "fecha": c["fecha"], "hora_salida": c["hora_salida"],
                    "estado": pub["estado"] if pub else "terminada",
                    "creador": c.get("creador") == usuario, "invitacion": c["invitacion"] if c.get("creador") == usuario else None,
                    "ident": yo["ident"] if yo else None, "corredores": [x["nombre"] for x in c["corredores"]],
                    "retirado": bool(yo and estado(raiz, id_, yo["cid"]).get("retirado"))})
    out.sort(key=lambda x: x["fecha"], reverse=True)
    return out


def borrar(raiz, id_, usuario=None):
    """La borra su creador (o el dueño de la web, con usuario=None)."""
    with _lock:
        c = carrera(raiz, id_)
        if not c or (usuario is not None and c.get("creador") != usuario):
            return False
        for co in c["corredores"]:
            _indice.pop(co["ident"], None)
            for ext in ("dat", "pts", "png"):
                try:
                    os.remove(_f(raiz, id_, co["cid"], ext))
                except OSError:
                    pass
        os.remove(_f(raiz, id_))
        _cum.pop(id_, None)
    return True


def purgar_ausentes(raiz, vivos):
    """Corredores con cuenta que ya no existe (invitado caducado o borrado): fuera sus datos (su nombre en la carrera, su tiempo, sus
    puntos y su foto). La carrera se queda con su recorrido; si la creó él, queda sin creador (la puede borrar el dueño).
    `vivos` son los usuarios que siguen existiendo. Devuelve cuántos corredores se han quitado."""
    n = 0
    with _lock:
        for id_ in _ids(raiz):
            c = carrera(raiz, id_)
            if not c:
                continue
            cambio = False
            for co in [x for x in c["corredores"] if x.get("usuario") and x["usuario"] not in vivos]:
                for ext in ("dat", "pts", "png"):
                    try:
                        os.remove(_f(raiz, id_, co["cid"], ext))
                    except OSError:
                        pass
                _indice.pop(co["ident"], None)
                c["corredores"].remove(co)
                n += 1
                cambio = True
            if c.get("creador") and c["creador"] not in vivos:
                c["creador"] = None
                c["invitacion"] = secrets.token_urlsafe(9)      # el enlace de invitación viejo deja de valer
                cambio = True
            if cambio:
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
    antes_est, antes_subs = json.dumps(est, sort_keys=True), json.dumps(subs, sort_keys=True)
    n = 0
    cerradas, quitadas = set(), {}      # lo que hay que quitar del fichero de seguidores (se relee al final: puede haber altas nuevas)
    for id_ in list(subs):
        c = carrera(raiz, id_)
        if not c:
            subs.pop(id_, None)
            est.pop(id_, None)
            cerradas.add(id_)
            continue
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
                caducadas = av.enviar(subs[id_], {"title": c["nombre"], "body": texto, "tag": f"dir-{id_}-{co['cid']}-{clave}", "url": f"/d/{id_}"})
                n += 1
                if caducadas:
                    subs[id_] = [s for s in subs[id_] if s.get("endpoint") not in caducadas]
                    quitadas.setdefault(id_, set()).update(caducadas)
    with av.LOCK:
        if json.dumps(est, sort_keys=True) != antes_est:
            av._escribir(raiz, AVISADOS, est)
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
