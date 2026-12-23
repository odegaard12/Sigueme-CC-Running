# Pruebas

Todas arrancan el servidor de verdad en una carpeta temporal, con los datos de
ejemplo del repo y un GPX inventado. No tocan nada fuera de esa carpeta.

| Prueba | Qué comprueba |
| --- | --- |
| `gpx.py` | El lector de GPX: desnivel sin ruido del GPS, elevación con coma, UTF-16 sin BOM. |
| `relojes.py` | Cada marca de reloj: el GPX de resultado que exporta (Garmin, Strava, Huawei, Zepp, Mi Fitness, Coros, Polar, Suunto) se lee bien, la ruta que generamos es válida y los avisos caben en la pantalla. |
| `servidor.py` | Panel (sesión, CSRF, bloqueo por intentos), subir GPX/FIT, datos de la carrera, avituallamientos, plan para la app. |
| `invitados.py` | Invitados: crear con caducidad, entrar, subir una ruta, avituallamientos, GPX para el reloj, aislamiento entre invitados y con el panel, ficheros no públicos, límites. |
| `ensayo.py` | Una carrera entera: preparar, EMPEZAR desde la app, corte de cobertura, meta sola, Finalizar, FIT, archivar. |
| `privacidad.py` | Qué posición se enseña y cuál no, cuánto se guarda, borrar los datos y la cuenta, y que con la tarjeta llena el móvil no pierda puntos. |
| `carga.py [N]` | N espectadores pidiendo el directo cada segundo mientras llegan posiciones. |
| `rendimiento.py` | La web en un móvil lento (4G floja, CPU ×4): tiempos y errores de consola. Necesita Playwright. |
| `panel_movil.py` | El panel desde un Android y un iPhone: conectar ese mismo móvil, «Mis rutas» sin huecos y los títulos. Necesita Playwright. |
| `igpsport.py` | El directo con un ciclocomputador iGPSPORT inventado: enlace, carrera entera, cortes, relanzado y meta. Con `panel`, también el panel en un móvil (Playwright). |
| `casos_dificiles.py` | Lo que pasa en una carrera de verdad: móvil encendido tarde, ida y vuelta, calentar en la línea, volver en coche, nadie la cierra. |
| `botones.py` | Que cada botón haga lo que dice, en un móvil simulado (Playwright). |

```bash
python pruebas/servidor.py
```

Las corre GitHub Actions en cada cambio (`.github/workflows/pruebas.yml`). La
app Android tiene las suyas en `android/` (pruebas de la JVM y una carrera en
el emulador contra este mismo servidor).
