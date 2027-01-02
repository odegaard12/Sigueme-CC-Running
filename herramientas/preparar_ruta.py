# -*- coding: utf-8 -*-
"""Prepara la ruta de una carrera desde un GPX (el que da la organización o el
que exportas de Strava, Komoot, Wikiloc…).

    python herramientas/preparar_ruta.py ruta.gpx [--nombre "Mi carrera"] [--distancia 103.4]

Escribe en la raíz del proyecto:
  route.geojson   el trazado (simplificado a ~1.800 puntos, suficiente para el mapa)
  elevation.json  el perfil y las pendientes

--distancia: los km OFICIALES si no coinciden con los del GPX (la web escala
los km de la ruta para que la meta caiga en esa cifra).

Después: pon los avituallamientos en aid_stations.json y revisa carrera.json.
El panel web hace lo mismo al subir el GPX. Solo usa la biblioteca estándar."""
import argparse, json, math, pathlib, sys
import xml.etree.ElementTree as ET

RAIZ = pathlib.Path(__file__).resolve().parent.parent
MAX_PUNTOS = 1800
UMBRAL_DESNIVEL = 3.0     # m: por debajo es ruido del GPS/barómetro y no suma desnivel


def km_entre(a, b):
    la1, lo1, la2, lo2 = map(math.radians, (a[0], a[1], b[0], b[1]))
    h = math.sin((la2 - la1) / 2) ** 2 + math.cos(la1) * math.cos(la2) * math.sin((lo2 - lo1) / 2) ** 2
    return 2 * 6371 * math.asin(math.sqrt(h))


def leer_gpx(raiz):
    """[(lat, lon, ele|None)] de los <trkpt> (o <rtept> si no hay track)."""
    puntos = [e for e in raiz.iter() if e.tag.rsplit('}', 1)[-1] == 'trkpt'] or \
             [e for e in raiz.iter() if e.tag.rsplit('}', 1)[-1] == 'rtept']
    salida = []
    for p in puntos:
        ele = next((h.text for h in p if h.tag.rsplit('}', 1)[-1] == 'ele'), None)
        try:
            lat, lon = float(p.get('lat')), float(p.get('lon'))
        except (TypeError, ValueError):
            continue                  # punto roto: se salta
        try:                          # «12,5» o vacía: se pierde la elevación, no el punto
            e = float(ele.strip().replace(',', '.')) if ele and ele.strip() else None
        except ValueError:
            e = None
        if not (-90 <= lat <= 90 and -180 <= lon <= 180):
            continue
        salida.append((lat, lon, e if e is not None and -500 <= e <= 9000 else None))
    return salida


def quitar_saltos(pts, minimo=0.15):
    """Fuera los saltos de GPS: un punto que se va lejos (> 150 m de los dos vecinos) y vuelve casi al mismo sitio.
    En una ruta grabada, cada salto sumaba dos veces la distancia del salto y movía todos los km de detrás."""
    if len(pts) < 3:
        return pts
    # en una ruta dibujada con pocos puntos, irse y volver es la media vuelta: un salto lo es comparado con lo normal en esa ruta
    pasos = sorted(km_entre(p, q) for p, q in zip(pts, pts[1:]))
    minimo = max(minimo, 5 * pasos[len(pasos) // 2])
    limpio = [pts[0]]
    for i in range(1, len(pts) - 1):
        a, b, c = km_entre(limpio[-1], pts[i]), km_entre(pts[i], pts[i + 1]), km_entre(limpio[-1], pts[i + 1])
        if a > minimo and b > minimo and c < 0.3 * (a + b):
            continue
        limpio.append(pts[i])
    limpio.append(pts[-1])
    return limpio


def desnivel(eles):
    """Subida y bajada con histéresis: solo cuentan los cambios > UMBRAL."""
    sube = baja = 0.0
    ref = eles[0]
    for e in eles[1:]:
        if e - ref >= UMBRAL_DESNIVEL:
            sube += e - ref; ref = e
        elif ref - e >= UMBRAL_DESNIVEL:
            baja += ref - e; ref = e
    return round(sube), round(baja)


def preparar(gpx, nombre='Ruta', distancia=None):
    """GPX (ruta o bytes) → (route.geojson, elevation.json, resumen). Lo usa
    también el panel web al subir el GPX."""
    if isinstance(gpx, bytes):
        # nada de entidades XML en un fichero subido (bomba de entidades)
        if bytes(1) in gpx or gpx[:2] in (bytes([0xFF, 0xFE]), bytes([0xFE, 0xFF])):   # UTF-16, con BOM o sin él
            raise ValueError('El GPX está en UTF-16: expórtalo en UTF-8.')
        if b'<!ENTITY' in gpx or b'<!DOCTYPE' in gpx:
            raise ValueError('El GPX trae declaraciones DOCTYPE/ENTITY: no se admite.')
        from generar_resultado import codificacion_segura
        if not codificacion_segura(gpx):
            raise ValueError('El GPX usa una codificación rara: expórtalo en UTF-8.')
        try:
            raiz = ET.fromstring(gpx)
        except ET.ParseError as exc:
            raise ValueError(f'No es un GPX válido ({exc}).')
    else:
        raiz = ET.parse(gpx).getroot()
    pts = quitar_saltos(leer_gpx(raiz))
    if len(pts) < 2:
        raise ValueError('El GPX no tiene puntos de track ni de ruta.')
    cum = [0.0]
    for p, q in zip(pts, pts[1:]):
        cum.append(cum[-1] + km_entre(p, q))
    largo = cum[-1]
    if largo < 0.1:
        raise ValueError('El GPX mide menos de 100 m.')
    if largo > 2000:             # ⚠️ 500 bytes con puntos de punta a punta del mundo eran 17 000 avisos: minutos de cálculo y toda la memoria de la Pi
        raise ValueError('El GPX mide más de 2000 km.')
    oficial = round(distancia, 2) if distancia else round(largo, 2)
    factor = oficial / largo

    # elevación: si faltan datos en algún punto, se rellena con el anterior
    eles, ultima = [], None
    for p in pts:
        ultima = p[2] if p[2] is not None else ultima
        eles.append(ultima)
    con_ele = any(e is not None for e in eles)
    if con_ele:
        primera = next(e for e in eles if e is not None)
        eles = [primera if e is None else e for e in eles]
    # media de ±50 m antes de contar: con un punto cada 3 m, el ruido del GPS
    # inflaba el desnivel (300 m reales salían 450 con 1 m de ruido)
    def suave(v, w=0.05):
        out, i0, i1, acum = [], 0, 0, 0.0
        for x in cum:
            while i1 < len(cum) and cum[i1] <= x + w:
                acum += v[i1]; i1 += 1
            while cum[i0] < x - w:
                acum -= v[i0]; i0 += 1
            out.append(acum / (i1 - i0))
        return out
    sube, baja = desnivel(suave(eles)) if con_ele else (0, 0)

    # puntos repartidos por igual, siempre con el primero y el último
    m = min(len(pts), MAX_PUNTOS)
    idx = sorted({round(i * (len(pts) - 1) / (m - 1)) for i in range(m)})
    ruta = {'type': 'FeatureCollection', 'features': [{'type': 'Feature', 'properties': {
        'name': nombre, 'distance_km': oficial, 'elevation_gain_m': sube, 'elevation_loss_m': baja,
        'points_original': len(pts), 'points_simplified': len(idx)},
        'geometry': {'type': 'LineString', 'coordinates': [[round(pts[i][1], 6), round(pts[i][0], 6)] for i in idx]}}]}

    perfil, grads = [], []
    if con_ele:
        # un punto cada ~50 m (~80 en 100 km), el último justo en la meta: a saltos fijos el perfil acababa hasta 80 m antes
        n, j = max(1, round(oficial / max(0.05, oficial / 1300))), 0
        for i in range(n + 1):
            d = oficial * i / n
            while j < len(cum) - 2 and cum[j + 1] * factor < d:
                j += 1
            t = (d - cum[j] * factor) / (((cum[j + 1] - cum[j]) * factor) or 1e-9)
            e = eles[j] + max(0.0, min(1.0, t)) * (eles[j + 1] - eles[j])
            g = 0.0 if not perfil else (e - perfil[-1]['ele']) / ((d - perfil[-1]['d']) * 1000 or 1e-9) * 100
            perfil.append({'d': round(d, 2), 'ele': round(e, 1), 'grad': round(g, 1)})
            grads.append(g)
    subidas = [g for g in grads if g > 0.5]
    elev = {'distance_km': oficial, 'elevation_gain_m': sube, 'elevation_loss_m': baja,
            'max_grad_pct': round(max(grads, default=0), 1), 'min_grad_pct': round(min(grads, default=0), 1),
            'avg_up_grad_pct': round(sum(subidas) / len(subidas), 1) if subidas else 0,
            'min_ele_m': round(min(eles), 0) if con_ele else 0, 'max_ele_m': round(max(eles), 0) if con_ele else 0,
            'profile': perfil}
    resumen = {'puntos_gpx': len(pts), 'km_medidos': round(largo, 2), 'distancia_km': oficial,
               'puntos_ruta': len(idx), 'puntos_perfil': len(perfil), 'desnivel_m': sube, 'bajada_m': baja,
               'con_elevacion': con_ele}
    return ruta, elev, resumen


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('gpx')
    ap.add_argument('--nombre', default='Ruta')
    ap.add_argument('--distancia', type=float, help='km oficiales (si no, los del GPX)')
    a = ap.parse_args()
    try:
        ruta, elev, r = preparar(a.gpx, a.nombre, a.distancia)
    except ValueError as exc:
        sys.exit(str(exc))
    (RAIZ / 'route.geojson').write_text(json.dumps(ruta, ensure_ascii=False), encoding='utf-8')
    (RAIZ / 'elevation.json').write_text(json.dumps(elev, ensure_ascii=False), encoding='utf-8')
    print(f"{r['puntos_gpx']} puntos en el GPX · {r['km_medidos']:.2f} km medidos · {r['distancia_km']} km oficiales")
    print(f"route.geojson: {r['puntos_ruta']} puntos · elevation.json: {r['puntos_perfil']} puntos de perfil, +{r['desnivel_m']} m / -{r['bajada_m']} m")
    if not r['con_elevacion']:
        print('⚠ El GPX no trae elevación: el perfil saldrá plano.')
    print(f'Pon en carrera.json: "distancia_km": {r["distancia_km"]}, "desnivel_m": {r["desnivel_m"]}')


if __name__ == '__main__':
    main()
