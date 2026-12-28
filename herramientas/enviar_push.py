"""Envía un aviso Web Push a varias suscripciones. Lo lanza avisos_web.py con el Python de ~/sigueme-push/.venv
(el único sitio con pywebpush). Entrada por stdin: {"subs": [...], "data": {...}, "ttl": segundos}; argumento: la clave VAPID privada.
Salida: {"ok": n, "caducadas": [endpoints que el navegador ya dio de baja]}."""
import json, os, sys

from concurrent.futures import ThreadPoolExecutor

import requests
from pywebpush import WebPushException, webpush


class SinRedireccion(requests.Session):
    """Un servicio de avisos no redirige: seguir un 302 llevaría a la Pi a donde dijera quien lo contesta."""
    def request(self, *a, **k):
        k["allow_redirects"] = False
        return super().request(*a, **k)


pem = sys.argv[1]
pedido = json.load(sys.stdin)
# lo que se guarda si el móvil no tiene cobertura. Los del corredor caducan enseguida: «SUBIDA en 300m» llegaba con la subida ya hecha
ttl = int(pedido.get("ttl") or 3600)
contacto = os.environ.get("VAPID_SUB", "mailto:avisos@example.com")


def enviar(s):
    """(enviado, endpoint caducado o None)"""
    try:
        webpush(subscription_info={"endpoint": s["endpoint"], "keys": s["keys"]}, data=json.dumps(pedido["data"]),
                vapid_private_key=pem, vapid_claims={"sub": contacto}, ttl=ttl, headers={"Urgency": "high" if ttl < 600 else "normal"}, timeout=10, requests_session=SinRedireccion())
        return True, None
    except WebPushException as e:
        if e.response is not None and e.response.status_code in (404, 410):
            return False, s["endpoint"]
    except Exception:  # noqa: BLE001 - una suscripción rota no corta las demás
        pass
    return False, None


# a la vez: de uno en uno, tres servicios lentos dejaban sin aviso a todos los de detrás
with ThreadPoolExecutor(16) as grupo:
    hechos = list(grupo.map(enviar, pedido.get("subs", [])))
print(json.dumps({"ok": sum(1 for si, _ in hechos if si), "caducadas": [e for _, e in hechos if e]}))
