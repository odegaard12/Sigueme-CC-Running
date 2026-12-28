#!/usr/bin/env python3
"""Avisos de subidas, cimas y último km en el iPhone del CORREDOR (Web Push, con la web instalada) — v1.56.

La app de Android lanza esos avisos ella sola, sin cobertura. En iPhone no hay app: con Traccar mandando la posición, el
servidor ve en qué kilómetro de la ruta va el corredor y, al llegar a cada aviso del plan, manda una notificación SOLO a
sus móviles (la Band la repite como cualquier otra). Solo llega con cobertura. Distinto de avisos_web (campana): ese avisa
de salida, avituallamientos y meta a todos los seguidores.

Ficheros ocultos (no se sirven; la réplica los lleva a la otra Pi): .push_corredor.json ({identificador: [suscripciones]})
y .push_corredor_estado.json (por identificador: carrera, avisos ya enviados y último km). Los envíos los hace avisos_web."""
import json, math, time
from datetime import datetime

from directos import FUERA_LIBRE, _elegir_km, _km      # el mismo km que enseña la web
from plan_avisos import km_txt

SUBS, ESTADO = ".push_corredor.json", ".push_corredor_estado.json"
MAX_IDENT, MAX_POR_IDENT = 100, 3
FRESCO_S = 180                       # solo con una posición de hace menos de 3 min
CADUCA_S = 180                       # sin cobertura, el aviso no espera más: tarde ya no vale
FUERA_KM, FUERA_S = 0.15, 90         # como en la app de Android: minuto y medio a más de 150 m de la ruta
_cum_cache = {}


def alta(root, av, ident, sub):
    """Guarda la suscripción de ESTE móvil para ese corredor. `av` es la herramienta avisos_web."""
    if not ident or not av.valida(sub):
        return False
    with av.LOCK:
        d = av._leer(root, SUBS, {})
        if ident not in d and len(d) >= MAX_IDENT:
            return False
        nuevas = [s for s in d.get(ident, []) if s.get("endpoint") != sub["endpoint"]] + [{"endpoint": sub["endpoint"], "keys": sub["keys"]}]
        d[ident] = nuevas[-MAX_POR_IDENT:]
        av._escribir(root, SUBS, d)
    return True


def baja(root, av, ident, endpoint):
    _quitar(root, av, ident, {endpoint})


def _quitar(root, av, ident, endpoints):
    with av.LOCK:
        d = av._leer(root, SUBS, {})
        if ident in d:
            d[ident] = [s for s in d[ident] if s.get("endpoint") not in endpoints]
            if not d[ident]:
                del d[ident]
            av._escribir(root, SUBS, d)


def purgar(root, av, vivos):
    """Fuera las suscripciones de carreras acabadas o borradas (se quedaban para siempre y, con 100, no cabía nadie nuevo)."""
    with av.LOCK:
        for nombre in (SUBS, ESTADO):
            d = av._leer(root, nombre, {})
            quedan = {k: v for k, v in d.items() if k in vivos and v}
            if len(quedan) != len(d):
                av._escribir(root, nombre, quedan)


_ULT_PRUEBA = {}


def prueba(root, av, ident, ahora=None):
    """Un aviso de prueba al móvil de ese corredor (para que la app de la pulsera lo apunte en su lista).
    Devuelve 'ok', 'sin_avisos' (no los tiene activados) o 'espera' (uno hace menos de 15 s)."""
    ahora = ahora or time.time()
    subs = av._leer(root, SUBS, {}).get(ident) or []
    if not subs:
        return "sin_avisos"
    if ahora - _ULT_PRUEBA.get(ident, 0) < 15:
        return "espera"
    _ULT_PRUEBA[ident] = ahora
    caducadas = av.enviar(subs, {"title": "Sígueme CC", "body": "Aviso de prueba: así te llegarán las subidas. ¿Lo ves en el reloj?", "tag": "prueba", "url": "/"})
    if caducadas:
        _quitar(root, av, ident, caducadas)
    return "ok"


def _acumulados(coords):
    k = (len(coords), tuple(coords[0][:2]), tuple(coords[-1][:2]))
    if k not in _cum_cache:
        a = [0.0]
        for p, q in zip(coords, coords[1:]):
            a.append(a[-1] + _km((p[1], p[0]), (q[1], q[0])))
        _cum_cache.clear()
        _cum_cache[k] = a
    return _cum_cache[k]


def km_en_ruta(coords, lat, lon, desde=0.0, dt=None, libre=False):
    """Km de la ruta del punto, siempre hacia delante y sin saltos (ver _elegir_km), o None si va a más de 150 m."""
    return _elegir_km(_acumulados(coords), coords, lat, lon, desde, dt, libre)


def _id(a):
    return str(a.get("id") if a.get("id") is not None else f"{a.get('tipo')}{a.get('km')}")


def _aviso_si_toca(estado, ident, clave_carrera, plan, km_ahora, url="/"):
    """El aviso que toca mandar a ese corredor (o nada): los del plan a los que ya ha llegado y siguen vigentes, en una sola
    notificación (con un cruce y una subida en el mismo km, solo llegaba uno). Los de antes se dan por pasados."""
    est = estado.get(ident) if (estado.get(ident) or {}).get("carrera") == clave_carrera else {"carrera": clave_carrera, "enviados": []}
    hechos, avisos = set(est.get("enviados", [])), (plan or {}).get("avisos", [])
    llegados = [a for a in avisos if isinstance(a.get("km"), (int, float)) and a["km"] <= km_ahora]
    vigentes = [a for a in llegados if km_ahora <= a.get("valido_hasta", a["km"] + 0.5) and _id(a) not in hechos]
    est["enviados"] = sorted(hechos | {_id(a) for a in llegados})
    est["km"] = km_ahora
    estado[ident] = est
    if not vigentes:
        return []
    vigentes.sort(key=lambda x: x["km"])
    texto = "\n".join(t for t in (_texto(a, plan, km_ahora) for a in vigentes) if t)
    return [(ident, {"title": "Sígueme CC", "body": texto, "tag": "subida-" + _id(vigentes[-1]), "url": url})] if texto else []


def _texto(a, plan, km_ahora):
    """El texto de ese aviso con lo que falta desde donde va."""
    falta = (a.get("objetivo_km") or km_ahora) - km_ahora      # como en la app: sin esto llegaba «{dist}» tal cual
    texto = str(a.get("texto") or "").strip().replace("{dist}", "en " + km_txt(falta) if falta > 0.05 else "AQUÍ")
    if a.get("tipo") == "subida":      # «SUBIDA en 300m · 2,1km»: sin decirlo, parece que ya ha empezado
        hasta = next((s["inicio"] for s in plan.get("subidas", []) if s["inicio"] >= a["km"] - 0.05), km_ahora) - km_ahora
        if hasta > 0.05:
            texto = texto.replace(" · ", f" en {km_txt(hasta)} · ", 1) if " · " in texto else f"{texto} en {km_txt(hasta)}"
    return texto


def _lejos(coords, lat, lon):
    """Km hasta el trazado (a los tramos, no solo a los puntos: un GPX dibujado a mano puede tenerlos a 500 m)."""
    kx, ky = 111.195 * math.cos(math.radians(lat)), 111.195
    pts, mejor = [((c[0] - lon) * kx, (c[1] - lat) * ky) for c in coords], float("inf")
    for (ax, ay), (bx, by) in zip(pts, pts[1:]):
        dx, dy = bx - ax, by - ay
        t = max(0.0, min(1.0, -(ax * dx + ay * dy) / (dx * dx + dy * dy or 1e-12)))
        mejor = min(mejor, math.hypot(ax + t * dx, ay + t * dy))
    return mejor


def _se_ha_salido(e, ident, coords, u, fuera, url="/"):
    """«Te has salido de la ruta»: una vez por salida; al volver a ella, se rearma. Un corte de cobertura no cuenta como estar
    fuera: hacen falta tres posiciones, sin huecos de más de 2 min."""
    if e.get("sal_t") == u[2]:                   # la misma posición de antes
        return []
    lejos = _lejos(coords, u[0], u[1]) if fuera else 0.0
    if lejos <= FUERA_KM:
        for k in ("sal_t", "sal_desde", "sal_n", "sal_dicho"):
            e.pop(k, None)
        return []
    if not 0 < u[2] - e.get("sal_t", 0) <= 120:
        e["sal_desde"], e["sal_n"] = u[2], 0
    e["sal_t"], e["sal_n"] = u[2], e["sal_n"] + 1
    if e.get("sal_dicho") or e["sal_n"] < 3 or u[2] - e["sal_desde"] < FUERA_S:
        return []
    e["sal_dicho"] = True
    return [(ident, {"title": "Te has salido de la ruta", "body": f"A {km_txt(lejos)} · vuelve al recorrido", "tag": "fuera", "url": url})]


def revisar(root, av, live, plan, ruta, clave_dueno, dm, ahora=None):
    """Cada pocos segundos, solo la Pi con la VIP. Devuelve cuántos avisos ha mandado (para las pruebas)."""
    ahora = ahora or time.time()
    subs = av._leer(root, SUBS, {})
    if not subs or not av.clave_publica():
        return 0
    estado = av._leer(root, ESTADO, {})
    antes = json.dumps(estado, sort_keys=True)
    envios = []
    # la carrera del dueño: su identificador es la clave del GPS
    ult = live.get("gps_ult") or []
    if clave_dueno in subs and live.get("started_at") and not live.get("finished_at") and len(ult) == 3 and ahora - ult[2] < FRESCO_S:
        try:
            coords = ruta["features"][0]["geometry"]["coordinates"]
        except (KeyError, IndexError, TypeError):
            coords = []
        if len(coords) > 1:
            esta, prev = "dueno:" + str(live.get("started_at")), estado.get(clave_dueno) or {}
            if prev.get("carrera") != esta:      # la de otro día acabó en su meta: en una circular, la nueva empezaba en ese km y no avisaba de nada
                try:      # solo se ha corregido la hora de salida: es la misma, sigue donde iba
                    misma = prev["tg"] > datetime.fromisoformat(live["started_at"]).timestamp()
                except (KeyError, TypeError, ValueError):
                    misma = False
                prev = estado[clave_dueno] = {**prev, "carrera": esta} if misma else {"carrera": esta, "enviados": []}
            dt = ult[2] - prev["tg"] if prev.get("tg") and ult[2] > prev["tg"] else 30
            k = km_en_ruta(coords, ult[0], ult[1], prev.get("km", 0.0), dt, prev.get("fuera", 0) >= FUERA_LIBRE)
            fuera = 0 if k is not None else prev.get("fuera", 0) + 1
            if k is not None:
                envios += _aviso_si_toca(estado, clave_dueno, esta, plan, k)
            e = estado.setdefault(clave_dueno, {})
            e["tg"], e["fuera"] = ult[2], fuera
            try:
                ya = ahora >= datetime.fromisoformat(live["started_at"]).timestamp()      # se pone en marcha hasta 1 h antes de la hora
            except (TypeError, ValueError):
                ya = True
            if ya and "km" in e:                 # solo si ya iba por ella: de camino a la salida, no
                envios += _se_ha_salido(e, clave_dueno, coords, ult, fuera)
    # las carreras en directo de varios corredores: el km de cada uno ya lo lleva su estado
    for id_ in (dm._ids(root) if dm else []):
        c = dm.carrera(root, id_)
        for co in (c or {}).get("corredores", []):
            if co["ident"] not in subs:
                continue
            st = dm.estado(root, id_, co["cid"])
            u = st.get("ult") or []
            if st.get("salida_real") and not st.get("llegada") and not st.get("retirado") and len(u) == 3 and ahora - u[2] < FRESCO_S:
                envios += _aviso_si_toca(estado, co["ident"], "dir:" + id_, c.get("plan"), st.get("km", 0.0), "/d/" + id_)      # al tocarlo, su carrera (abría la portada)
                if st.get("km", 0) > 0 and len(c.get("coords") or []) > 1:
                    envios += _se_ha_salido(estado[co["ident"]], co["ident"], c["coords"], u, st.get("fuera_n", 0), "/d/" + id_)
    if json.dumps(estado, sort_keys=True) != antes:
        av._escribir(root, ESTADO, estado)      # antes de mandar: si no se puede apuntar, no se manda (se repetiría cada 15 s)
    for ident, aviso in envios:
        caducadas = av.enviar(subs[ident], aviso, ttl=CADUCA_S)
        if caducadas:
            _quitar(root, av, ident, caducadas)
    return len(envios)
