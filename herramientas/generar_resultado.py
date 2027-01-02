# -*- coding: utf-8 -*-
"""resultado.json a partir del FIT de la carrera: tiempos, pasos por
avituallamiento y la traza real recortada a salida-meta. La fecha, la hora
de salida, la distancia y el nombre salen de carrera.json.

    python herramientas/generar_resultado.py actividad.fit

El panel hace lo mismo al subir el FIT («Más», en la carrera). Necesita fitdecode
(pip install fitdecode)."""
import io, json, math, pathlib, sys
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

from directos import FUERA_LIBRE, _elegir_km      # el mismo km que enseña el directo

# la web (route.geojson, aid_stations.json, resultado.json) está en la raíz del repo
RAIZ = pathlib.Path(__file__).resolve().parent.parent
SC = 180 / 2 ** 31


def hav(a, b):
    la1, lo1, la2, lo2 = map(math.radians, (a[0], a[1], b[0], b[1]))
    h = math.sin((la2 - la1) / 2) ** 2 + math.cos(la1) * math.cos(la2) * math.sin((lo2 - lo1) / 2) ** 2
    return 2 * 6371 * math.asin(math.sqrt(h))


def _es_gpx(datos):
    if isinstance(datos, (str, pathlib.Path)):
        return str(datos).lower().endswith('.gpx')
    return b'.FIT' not in datos[:16] and b'<gpx' in datos[:4096].lower()


def _movimiento(recs):
    """Tiempo en movimiento: tramos de menos de 1 min a más de 1 km/h."""
    mov = 0.0
    for a, b in zip(recs, recs[1:]):
        dt = (b[0] - a[0]).total_seconds()
        if 0 < dt <= 60 and hav(a[1:], b[1:]) / dt * 3600 > 1:
            mov += dt
    return mov


def _desnivel(alts):
    """Desnivel positivo con 3 m de histéresis (el ruido del barómetro no suma)."""
    sube, ref = 0.0, alts[0] if alts else 0.0
    for e in alts:
        if e - ref >= 3:
            sube += e - ref
            ref = e
        elif ref - e >= 3:
            ref = e
    return sube


def codificacion_segura(datos):
    """El filtro de DOCTYPE/ENTITY busca bytes ASCII: con una codificación no compatible con ASCII
    (EBCDIC «cp037», UTF-7…) la declaración pasaba disfrazada. Solo las que escriben ASCII igual."""
    import re
    m = re.match(rb'\s*<\?xml[^>]*?encoding\s*=\s*["\']([A-Za-z0-9._-]+)["\']', datos[:300])
    return not m or m.group(1).decode().lower().replace('_', '-') in (
        'utf-8', 'utf8', 'us-ascii', 'ascii', 'iso-8859-1', 'latin-1', 'latin1', 'iso-8859-15', 'windows-1252', 'cp1252')


def _leer_gpx(datos):
    """GPX de un reloj o pulsera (Mi Fitness, Huawei Health, Zepp, Strava…) → (puntos [(hora, lat, lon)], sesión).
    Necesita la hora de cada punto; el pulso y la altura, si los trae."""
    import xml.etree.ElementTree as ET
    if not isinstance(datos, bytes):
        datos = pathlib.Path(datos).read_bytes()
    if bytes(1) in datos or datos[:2] in (bytes([0xFF, 0xFE]), bytes([0xFE, 0xFF])):
        raise ValueError('el GPX está en UTF-16: expórtalo en UTF-8')
    if b'<!ENTITY' in datos or b'<!DOCTYPE' in datos:
        raise ValueError('el GPX trae declaraciones DOCTYPE/ENTITY: no se admite')
    if not codificacion_segura(datos):
        raise ValueError('el GPX usa una codificación rara: expórtalo en UTF-8')
    try:
        raiz = ET.fromstring(datos)
    except ET.ParseError as exc:
        raise ValueError(f'no se pudo leer el GPX ({str(exc)[:60]})')
    local = lambda e: e.tag.rsplit('}', 1)[-1]
    recs, hrs, alts, extra = [], [], [], []
    for pt in raiz.iter():
        if local(pt) != 'trkpt':
            continue
        try:
            la, lo = float(pt.get('lat')), float(pt.get('lon'))
        except (TypeError, ValueError):
            continue
        hora = ele = hr = None
        for h in pt.iter():
            n = local(h)
            try:
                if n == 'time' and h.text:
                    hora = datetime.fromisoformat(h.text.strip().replace('Z', '+00:00'))
                elif n == 'ele' and h.text:
                    ele = float(h.text)
                elif n == 'hr' and h.text:
                    hr = float(h.text)
            except ValueError:
                pass
        if hora is None:
            continue
        if hora.tzinfo is None:
            hora = hora.replace(tzinfo=timezone.utc)
        recs.append((hora, la, lo))
        extra.append((ele, hr if hr and 30 < hr < 250 else None, None))
        if hr and 30 < hr < 250:
            hrs.append(hr)
        if ele is not None:
            alts.append(ele)
    orden = sorted(range(len(recs)), key=lambda i: recs[i][0])
    recs = [recs[i] for i in orden]
    extra = [extra[i] for i in orden]
    sube = _desnivel(alts)
    return recs, {'total_timer_time': _movimiento(recs), 'total_ascent': round(sube) if alts else None,
                  'avg_heart_rate': round(sum(hrs) / len(hrs)) if hrs else None, '_extra': extra}


def _punto_en_km(ruta, cum, k):
    for i in range(len(cum) - 1):
        if cum[i + 1] >= k:
            t = (k - cum[i]) / ((cum[i + 1] - cum[i]) or 1e-9)
            return (ruta[i][0] + t * (ruta[i + 1][0] - ruta[i][0]), ruta[i][1] + t * (ruta[i + 1][1] - ruta[i][1]))
    return ruta[-1]


def _km_de_la_ruta(recs, i0, ruta, cum, total):
    """km de ruta de cada punto, en km oficiales, con el mismo cálculo que el directo: con «el más cercano hasta 8 km por delante», en
    una ida y vuelta saltaba al otro sentido y se perdían pasos por los avituallamientos. Desde la salida: calentar por el recorrido
    no cuenta."""
    coords = [(lo, la) for la, lo in ruta]
    km, fuera, antes, kms = 0.0, 0, None, [0.0] * i0
    for t, la, lo in recs[i0:]:
        k = _elegir_km(cum, coords, la, lo, km, (t - antes).total_seconds() if antes else None, fuera >= FUERA_LIBRE)
        fuera = 0 if k is not None else fuera + 1
        if k is not None:
            km, antes = max(km, k), t
        kms.append(km)
    return [k * total / cum[-1] for k in kms]


def _pasos(avis, recs, kms, i0, i1, ruta, cum, total):
    """Pasos por avituallamiento: momento de máxima cercanía a la chincheta."""
    pasos, desde = [], i0
    for s in avis:
        pin = _punto_en_km(ruta, cum, s['km'] * cum[-1] / total)
        candidatos = [i for i in range(desde, i1 + 1) if abs(kms[i] - s['km']) < 3]
        if not candidatos:
            continue
        # cerca de una media vuelta se pasa dos veces casi seguidas por el mismo sitio: manda el paso de su km
        i = min(candidatos, key=lambda k: hav(recs[k][1:], pin) + 0.05 * abs(kms[k] - s['km']))
        if hav(recs[i][1:], pin) > 0.3:
            continue
        pasos.append({'nombre': s['name'], 'km': s['km'], 'hora': recs[i][0].isoformat(),
                      'principal': bool(s.get('principal')), 'taller': bool(s.get('taller'))})
        desde = i
    return pasos


def repasar(resultado, geo, antes, avis):
    """Los pasos de una carrera ya terminada al corregir sus avituallamientos (`antes` → `avis`): el que sigue en su km conserva su
    hora, que salió del fichero del reloj; el nuevo o movido se busca en la traza guardada (un punto cada 20-40 s)."""
    viejos, estaban = {p['km']: p for p in resultado.get('pasos') or []}, {a['km'] for a in antes}
    nuevos, traza, hechos = [a for a in avis if a['km'] not in estaban], resultado.get('traza') or [], {}
    linea = geo['features'][0]
    ruta = [(c[1], c[0]) for c in linea['geometry']['coordinates']]
    if nuevos and len(traza) > 1 and len(ruta) > 1:
        cum = [0.0]
        for a, b in zip(ruta, ruta[1:]):
            cum.append(cum[-1] + hav(a, b))
        total, salida = linea.get('properties', {}).get('distance_km') or cum[-1], datetime.fromisoformat(resultado['salida'])
        recs = [(salida + timedelta(seconds=s), la, lo) for la, lo, s in traza]
        hechos = {p['km']: p for p in _pasos(nuevos, recs, _km_de_la_ruta(recs, 0, ruta, cum, total), 0, len(recs) - 1, ruta, cum, total)}
    return [dict(p, nombre=a['name']) for a in avis for p in [viejos.get(a['km']) or hechos.get(a['km'])] if p]


def generar(fit, raiz=RAIZ):
    """FIT o GPX (ruta o bytes) → diccionario de resultado.json. ValueError con el
    motivo en castellano si el fichero no vale para esta carrera."""
    carrera = json.loads((raiz / 'carrera.json').read_text(encoding='utf-8'))
    try:
        salida_oficial = datetime.fromisoformat(f"{carrera['fecha']}T{carrera['hora_salida']}").replace(
            tzinfo=ZoneInfo(carrera.get('zona_horaria', 'Europe/Madrid')))
    except (KeyError, ValueError):
        raise ValueError('falta la fecha o la hora de salida en los datos de la carrera')

    # ruta tal como la usa la web (route.geojson) y avituallamientos
    ruta = [(c[1], c[0]) for c in json.loads((raiz / 'route.geojson').read_text(encoding='utf-8'))['features'][0]['geometry']['coordinates']]
    if len(ruta) < 2:
        raise ValueError('falta la ruta de la carrera (sube antes el GPX)')
    cum = [0.0]
    for a, b in zip(ruta, ruta[1:]):
        cum.append(cum[-1] + hav(a, b))
    total_oficial = carrera.get('distancia_km') or cum[-1]
    try:
        avis = json.loads((raiz / 'aid_stations.json').read_text(encoding='utf-8-sig'))
    except (OSError, ValueError):
        avis = []

    recs, sesion, extra = [], {}, []
    if _es_gpx(fit):
        recs, sesion = _leer_gpx(fit)
        extra = sesion.pop('_extra', [])
    else:
        import fitdecode
        try:
            with fitdecode.FitReader(io.BytesIO(fit) if isinstance(fit, bytes) else str(fit)) as fr:
                for f in fr:
                    if isinstance(f, fitdecode.FitDataMessage):
                        d = {x.name: x.value for x in f.fields}
                        if (f.name == 'record' and d.get('position_lat') is not None
                                and d.get('position_long') is not None and d.get('timestamp')):
                            recs.append((d['timestamp'], d['position_lat'] * SC, d['position_long'] * SC))
                            alt = d.get('enhanced_altitude') if d.get('enhanced_altitude') is not None else d.get('altitude')
                            hrr = d.get('heart_rate')
                            extra.append((alt, hrr if hrr and 30 < hrr < 250 else None, d.get('cadence')))
                        elif f.name == 'session':
                            sesion = d
        except Exception as exc:
            raise ValueError(f'no se pudo leer el FIT ({exc.__class__.__name__})')
    if len(recs) < 10:
        raise ValueError('el fichero no trae posiciones GPS con hora')

    # salida: primer punto desde la hora oficial de salida
    i0 = next((i for i, (t, la, lo) in enumerate(recs) if t >= salida_oficial), None)
    if i0 is None:
        raise ValueError(f'el fichero termina antes de la salida oficial ({salida_oficial:%d/%m %H:%M}): ¿es de otra carrera?')
    kms = _km_de_la_ruta(recs, i0, ruta, cum, total_oficial)

    meta_pt = ruta[-1]
    # meta: punto más cercano a meta en el último tramo (últimos 3,5 km de ruta)
    # ⚠️ y con el 80 % hecho: en un circuito corto con salida y meta juntas, los 3,5 km eran la carrera entera (tiempo 0)
    finales = [i for i in range(i0, len(recs)) if kms[i] > max(total_oficial - 3.5, total_oficial * 0.8)]
    if not finales:
        raise ValueError(f'el fichero no llega a meta (se queda en el km {kms[-1]:.1f} de {total_oficial:g})')
    # la PRIMERA vez que llega: si después vuelve a pasar por el arco sin parar el reloj, esa vuelta no cuenta
    i1 = min(finales, key=lambda i: hav(recs[i][1:], meta_pt))
    primera = next((i for i in finales if kms[i] >= total_oficial - 0.3 and hav(recs[i][1:], meta_pt) < 0.1), None)
    if primera is not None:
        fin = next((i for i in range(primera, len(recs)) if hav(recs[i][1:], meta_pt) >= 0.1), len(recs))
        i1 = min(range(primera, fin), key=lambda i: hav(recs[i][1:], meta_pt))
    llegada = recs[i1][0]

    tramo = recs[i0:i1 + 1]
    dist = sum(hav(a[1:], b[1:]) for a, b in zip(tramo, tramo[1:]))

    # ⚠️ La distancia es salida-meta, pero el tiempo en movimiento, el desnivel y el pulso salían de TODA la actividad:
    # con calentamiento, trayecto al coche o vuelta a casa en el fichero, la velocidad media y el D+ no eran los de la
    # carrera. Si el fichero es bastante más largo que la carrera (más de un 5 %), se recalculan solo con el tramo.
    if extra and len(extra) == len(recs) and len(tramo) < 0.95 * len(recs):
        ex = extra[i0:i1 + 1]
        altos = [e[0] for e in ex if e[0] is not None]
        pulsos = [e[1] for e in ex if e[1]]
        cads = [e[2] for e in ex if e[2]]
        sesion = {'total_timer_time': _movimiento(tramo),
                  'total_ascent': round(_desnivel(altos)) if altos else None,
                  'avg_heart_rate': round(sum(pulsos) / len(pulsos)) if pulsos else None,
                  'avg_cadence': round(sum(cads) / len(cads)) if cads else None}

    pasos = _pasos(avis, recs, kms, i0, i1, ruta, cum, total_oficial)

    # traza cada 20 s (hora relativa a la salida oficial)
    traza, ultimo = [], None
    for t, la, lo in tramo:
        if ultimo is None or (t - ultimo).total_seconds() >= 20:
            traza.append([round(la, 5), round(lo, 5), int((t - salida_oficial).total_seconds())])
            ultimo = t
    traza.append([round(meta_pt[0], 5), round(meta_pt[1], 5), int((llegada - salida_oficial).total_seconds())])

    mov = sesion.get('total_timer_time') or 0
    return {
        'carrera': carrera.get('nombre', ''),
        'salida': salida_oficial.isoformat(),
        'llegada': llegada.isoformat(),
        'tiempo_oficial_s': int((llegada - salida_oficial).total_seconds()),
        'tiempo_movimiento_s': int(mov),
        'distancia_km': round(dist, 1),
        'desnivel_m': sesion.get('total_ascent'),
        'pulso_medio': sesion.get('avg_heart_rate'),
        'cadencia_media': sesion.get('avg_cadence'),
        'velocidad_media_mov': round(dist / (mov / 3600), 1) if mov else None,
        'pasos': pasos,
        'traza': traza,
    }


def main():
    if len(sys.argv) != 2:
        sys.exit('uso: python herramientas/generar_resultado.py actividad.fit')
    try:
        res = generar(pathlib.Path(sys.argv[1]))
    except ValueError as exc:
        sys.exit(str(exc))
    tmp = RAIZ / '.resultado.json.tmp'          # entero o nada: la web lo lee mientras tanto
    tmp.write_text(json.dumps(res, ensure_ascii=False, separators=(',', ':')), encoding='utf-8')
    tmp.replace(RAIZ / 'resultado.json')
    h, m = divmod(res['tiempo_oficial_s'] // 60, 60)
    print(f"tiempo oficial {h}h {m:02d}m · {res['distancia_km']} km · media en movimiento {res['velocidad_media_mov']} km/h")
    print(f"pasos por avituallamiento: {len(res['pasos'])} · traza {len(res['traza'])} puntos")
    for p in res['pasos']:
        print(f"   {p['hora'][11:16]} UTC  km {p['km']:5}  {p['nombre']}")


if __name__ == '__main__':
    main()
