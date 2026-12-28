"""Avisos en el móvil de quien sigue la carrera (Web Push, también en el iPhone con la web instalada).

Quien pulsa la campana en la página de la carrera deja aquí su suscripción. Cada pocos segundos, solo la Pi que tiene
la VIP mira live.json y, si pasa algo nuevo (salida, cada avituallamiento, meta), lo manda. El envío lo hace
enviar_push.py con pywebpush desde su propio entorno (~/sigueme-push/.venv): el servidor sigue sin dependencias y,
si falta ese entorno o las claves, los avisos quedan apagados y la campana no sale.

Ficheros ocultos (no se sirven; la réplica los lleva a la otra Pi): .push_subs.json (suscripciones) y .push_estado.json
(lo ya enviado en esta carrera)."""
import base64, json, os, re, subprocess, tempfile, threading, time
from datetime import datetime, timezone
from urllib.parse import urlparse

DIR = os.environ.get("SIGUEME_PUSH_DIR", os.path.expanduser("~/sigueme-push"))
PY = os.path.join(DIR, ".venv", "bin", "python")
PEM = os.path.join(DIR, "vapid_private.pem")
PUB = os.path.join(DIR, "vapid_public.txt")
ENVIAR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "enviar_push.py")
SUBS, ESTADO = ".push_subs.json", ".push_estado.json"
MAX_SUBS = 500
# solo servicios de avisos de verdad (si no, la Pi haría peticiones a donde dijera cualquiera)
HOSTS = ("fcm.googleapis.com", "updates.push.services.mozilla.com", "web.push.apple.com", "notify.windows.com", "push.services.mozilla.com")


def clave_publica():
    """La clave VAPID pública, o None si los avisos no están montados en esta Pi."""
    try:
        if not (os.path.exists(PY) and os.path.exists(PEM)):
            return None
        with open(PUB, encoding="utf-8") as f:
            return f.read().strip() or None
    except OSError:
        return None


LOCK = threading.Lock()      # los ficheros de suscripciones se cambian de uno en uno (leer, cambiar y escribir)


def _leer(root, nombre, defecto):
    try:
        with open(os.path.join(root, nombre), encoding="utf-8") as f:
            d = json.load(f)
    except (OSError, ValueError):
        return defecto
    return d if defecto is None or isinstance(d, type(defecto)) else defecto      # un «null» en el fichero tumbaba las altas


def _escribir(root, nombre, datos):
    fd, tmp = tempfile.mkstemp(dir=root, prefix="." + nombre + ".", suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(datos, f)
        os.chmod(tmp, 0o600)
        os.replace(tmp, os.path.join(root, nombre))
    except BaseException:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise


def valida(sub):
    """Una suscripción del navegador con buena pinta: endpoint https de un servicio de avisos y sus dos claves."""
    if not isinstance(sub, dict):
        return False
    url, keys = sub.get("endpoint"), sub.get("keys")
    # solo caracteres normales de una dirección, sin usuario ni puerto: con «https://otro.sitio\\@fcm.googleapis.com/» urlparse ve un
    # servidor y la librería que envía se conecta al otro (cualquiera podía mandar a la Pi a la red de casa o descubrir su IP)
    if not isinstance(url, str) or len(url) > 1000 or not isinstance(keys, dict) \
            or not re.fullmatch(r"https://[A-Za-z0-9.-]+/[A-Za-z0-9._~:/?&=%+,;!*()$'-]*", url):
        return False
    u = urlparse(url)
    host = (u.hostname or "").lower()
    if u.scheme != "https" or not any(host == h or host.endswith("." + h) for h in HOSTS):
        return False
    # las dos claves de verdad (un punto de la curva y 16 bytes): con unas inventadas el envío falla al cifrar, nadie las daba de baja
    # y se quedaban ocupando la lista
    try:
        p, a = (base64.urlsafe_b64decode(keys[k][:200] + "=" * (-len(keys[k][:200]) % 4)) for k in ("p256dh", "auth"))
    except (KeyError, TypeError, ValueError):
        return False
    return len(p) == 65 and p[0] == 4 and len(a) == 16


def alta(root, sub):
    if not valida(sub):
        return False
    with LOCK:
        subs = [s for s in _leer(root, SUBS, []) if s.get("endpoint") != sub["endpoint"]]
        if len(subs) >= MAX_SUBS:
            return False        # llena: no se echa a nadie (antes salían los más antiguos, que son los de verdad)
        subs.append({"endpoint": sub["endpoint"], "keys": {"p256dh": sub["keys"]["p256dh"], "auth": sub["keys"]["auth"]}, "t": int(time.time())})
        _escribir(root, SUBS, subs)
    return True


def baja(root, endpoint):
    with LOCK:
        subs = _leer(root, SUBS, [])
        _escribir(root, SUBS, [s for s in subs if s.get("endpoint") != endpoint])


def km(v):
    return str(round(v, 1)).replace(".", ",")


def salida_dada(live):
    """El GPS pone la carrera en marcha hasta 1 h antes, con la hora oficial: hasta que llega esa hora no ha salido nadie."""
    try:
        return datetime.fromisoformat(live["started_at"]) <= datetime.now(timezone.utc)
    except (KeyError, ValueError, TypeError):
        return False


def eventos(live, avit, nombre):
    """Lo que ya ha pasado en esta carrera, en orden: [(id, título, texto)]."""
    if not salida_dada(live):
        return []
    nombre = nombre or "La carrera"
    ev = [("salida", nombre, "¡Salida! Ya está corriendo. Toca para seguirla en directo.")]
    hecho = live.get("dist_km") or 0
    for i, a in enumerate(avit or []):
        try:
            k = float(a.get("km"))
        except (TypeError, ValueError):
            continue
        if hecho >= k:
            ev.append((f"avit{k:g}", nombre, f"Pasa por el avituallamiento {i + 1}" + (f" ({a['name']})" if a.get("name") else "") + f", km {km(k)}."))
    if live.get("finished_at"):
        ev.append(("meta", nombre, "¡En meta! Toca para ver el tiempo y la repetición."))
    return ev


def pendientes(live, avit, nombre, estado):
    """Lo nuevo desde el último aviso. Si se juntan varios (servicio reiniciado a mitad), solo el último: sin ráfagas."""
    carrera = live.get("started_at") or ""
    hechos = set(estado.get("enviados", []))
    if estado.get("carrera") != carrera:
        try:      # solo se ha corregido la hora de salida (ya se había avisado de algo después de ella): a todos les llegaba otra vez «¡En meta!»
            misma = estado["t"] > datetime.fromisoformat(carrera).timestamp() and ("meta" not in hechos or live.get("finished_at"))
        except (KeyError, TypeError, ValueError):
            misma = False
        hechos = hechos if misma else set()
    if "meta" in hechos:      # ya acabó: tocar después los avituallamientos no puede mandar otro aviso
        return carrera, hechos, []
    nuevos = [e for e in eventos(live, avit, nombre) if e[0] not in hechos]
    return carrera, hechos, nuevos[-1:] if len(nuevos) > 1 else nuevos


def revisar(root, live, avit, nombre):
    """Llamado cada pocos segundos por la Pi titular."""
    if not live.get("started_at") or not clave_publica():
        return
    estado = _leer(root, ESTADO, {})
    carrera, hechos, nuevos = pendientes(live, avit, nombre, estado)
    if not nuevos:
        return
    # se apunta ANTES de enviar: si el envío falla a medias, no se repite en bucle cada 15 s
    _escribir(root, ESTADO, {"carrera": carrera, "t": time.time(), "enviados": sorted(hechos | {e[0] for e in eventos(live, avit, nombre)})})
    subs = _leer(root, SUBS, [])
    if not subs:
        return
    _id, titulo, texto = nuevos[0]
    caducadas = enviar(subs, {"title": titulo, "body": texto, "tag": "carrera-" + _id, "url": "/"})
    if caducadas:
        with LOCK:
            _escribir(root, SUBS, [s for s in _leer(root, SUBS, []) if s.get("endpoint") not in caducadas])


def enviar(subs, datos, ttl=3600):
    """Manda el aviso a todos; devuelve los endpoints caducados (el navegador se dio de baja) para borrarlos."""
    try:
        r = subprocess.run([PY, ENVIAR, PEM], input=json.dumps({"subs": subs, "data": datos, "ttl": ttl}), capture_output=True,
                           text=True, timeout=120)
        salida = json.loads(r.stdout or "{}")
        print(f"[avisos] enviados {salida.get('ok', 0)} de {len(subs)} · {datos['body'][:60]}", flush=True)
        return set(salida.get("caducadas", []))
    except (OSError, ValueError, subprocess.SubprocessError) as exc:
        print(f"[avisos] no se pudo enviar: {exc}", flush=True)
        return set()


if __name__ == "__main__":
    # comprobación rápida de la lógica (sin enviar nada)
    T1, T2 = "2026-01-01T10:00:00+00:00", "2026-01-02T10:00:00+00:00"
    av = [{"km": 5, "name": "Collado"}, {"km": 14}]
    assert eventos({}, av, "X") == []
    assert [e[0] for e in eventos({"started_at": T1, "dist_km": 6}, av, "X")] == ["salida", "avit5"]
    c, h, n = pendientes({"started_at": T1, "dist_km": 15}, av, "X", {})
    assert [e[0] for e in n] == ["avit14"], n                       # tres pendientes de golpe: solo el último
    c, h, n = pendientes({"started_at": T1, "dist_km": 15}, av, "X", {"carrera": T1, "enviados": ["salida", "avit5"]})
    assert [e[0] for e in n] == ["avit14"]
    c, h, n = pendientes({"started_at": T2, "dist_km": 0}, av, "X", {"carrera": T1, "enviados": ["salida", "avit5", "avit14"]})
    assert [e[0] for e in n] == ["salida"]                          # carrera nueva: empieza de cero
    assert pendientes({"started_at": T1, "dist_km": 15, "finished_at": T1}, av, "X", {"carrera": T1, "enviados": ["salida", "avit0", "meta"]})[2] == []
    K = {"p256dh": base64.urlsafe_b64encode(b"\x04" + bytes(64)).decode().rstrip("="), "auth": base64.urlsafe_b64encode(bytes(16)).decode().rstrip("=")}
    assert valida({"endpoint": "https://web.push.apple.com/abc", "keys": K})
    assert not valida({"endpoint": "https://web.push.apple.com/abc", "keys": {"p256dh": "x", "auth": "y"}})      # claves inventadas
    assert not valida({"endpoint": "https://evil.example/abc", "keys": K})
    assert not valida({"endpoint": "http://fcm.googleapis.com/abc", "keys": K})
    for mala in ("https://otro.sitio\\@fcm.googleapis.com/x", "https://yo@fcm.googleapis.com/x", "https://fcm.googleapis.com:8443/x", "https://fcm.googleapis.com/x y"):
        assert not valida({"endpoint": mala, "keys": K}), mala
    assert eventos({"started_at": "2099-01-01T10:00:00+00:00", "dist_km": 0}, av, "X") == []      # en marcha antes de la hora: aún no ha salido
    d = tempfile.mkdtemp()
    s = {"endpoint": "https://fcm.googleapis.com/fcm/send/a", "keys": K}
    assert alta(d, s) and alta(d, s) and len(_leer(d, SUBS, [])) == 1   # sin duplicados
    baja(d, s["endpoint"]); assert _leer(d, SUBS, []) == []
    print("avisos_web: TODO BIEN")
