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
| `panel_corregir.py` | El panel sin carrera preparada: crear la siguiente, conectar su móvil y corregir una terminada, con la hora de paso. Necesita Playwright. |
| `igpsport.py` | El directo con un ciclocomputador iGPSPORT inventado: enlace, carrera entera, cortes, relanzado y meta. Con `panel`, también el panel en un móvil (Playwright). |
| `casos_dificiles.py` | Lo que pasa en una carrera de verdad: móvil encendido tarde, ida y vuelta, calentar en la línea, volver en coche, nadie la cierra. |
| `botones.py` | Que cada botón haga lo que dice, en un móvil simulado (Playwright). |
| `saltos.py` | Que ninguna página pegue saltos al cargar con mala cobertura y que las marcas del mapa tengan nombre (Playwright). |
| `sesion_y_varios.py` | El panel sin red o con la sesión caducada a medio escribir, y el directo con siete corredores (Playwright). |
| `sin_cobertura.py` | La web sin red: páginas ya vistas, copia sin versiones viejas y vuelta sola (Playwright). |
| `buscador.py` | El buscador de carreras y rutas y el salto al contenido con el teclado (Playwright). |
| `proximas.py` | Lo que falta para la salida, las próximas por orden y una carrera sin recorrido subido (Playwright). |
| `seguir.py` | Seguir a un corredor en el directo de varios, su ritmo por km y la lista del panel cuando algo no carga (Playwright). |
| `repeticion.py` | La repetición de una carrera terminada: la foto siempre por el trazado, pausa, salto, velocidad y final (Playwright). |
| `repeticion_varios.py` | La repetición de una carrera de varios corredores en `/d/<id>`: cada uno en su km a cada hora, el orden, la cámara y sin quien se retiró (Playwright). |
| `carrera_pc.py` | La página de una carrera terminada en un ordenador: el mapa en 3D sin atascos, la rueda que baja la página, la ruta encuadrada, la repetición con relieve, el ritmo por km y «Mi ficha» (Playwright). |
| `carga_estable.py` | Que nada salte al cargar (CLS < 0,1) en móvil y PC, y que una carrera archivada salga ya con su resultado (Playwright). |
| `medianoche.py` | La carrera sale a las 23:40 y pasa la medianoche sin señal: portada, su página y el panel, moviendo el reloj (Playwright). |
| `cambiar_hora.py` | Cambiar el día y la hora de una carrera compartida. Con `pantalla`, también los botones. |
| `pantalla_estrecha.py` | Sobre la demo generada: a 320 px y con letra grande nada se sale ni se pisa. Admite otro ancho. |
| `datos_extremos.py` | Nombres larguísimos, 30 corredores y 213 km: ninguna página se rompe. Admite el ancho. |
| `servidor_falla.py` | El servidor da error, contesta otra cosa o no contesta (`error`, `wifi`, `mudo`): cada página lo dice, no echa a nadie y se arregla sola. |
| `disparates.py` | Casi 2.000 envíos absurdos a cada entrada (tipos cambiados, números enormes, GPX rotos): siempre contesta claro y la web sigue entera. Con `-v`, qué contestó cada una. |
| `aguante.py` | Que nadie pueda parar la web ni dejar a otros sin enviar: envíos enormes o a medias, IP compartidas, muchas carreras guardadas, la Pi sin hora. |

```bash
python pruebas/servidor.py
```

Las corre GitHub Actions en cada cambio (`.github/workflows/pruebas.yml`). La
app Android tiene las suyas en `android/` (pruebas de la JVM y una carrera en
el emulador contra este mismo servidor).
