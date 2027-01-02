# Preparar una carrera, paso a paso

Todo se hace desde **Mi panel** (`/hoy.html`; lo poco habitual, en **Más**, al final de cada carrera), con cobertura y antes de la
carrera. Arriba, la lista «Preparar la carrera» enseña en todo momento qué está
listo y qué falta:

<p align="center"><img src="capturas/preparacion.jpg" width="380" alt="Mi panel › Hoy: solo lo que falta, cada cosa con su botón"></p>

```
 ┌────────────┐   ┌──────────┐   ┌──────────────┐   ┌───────────┐   ┌──────────────┐
 │ 1. datos   │ → │ 2. GPX   │ → │ 3. avitualla-│ → │ 4. avisos │ → │ 5. app del   │
 │  carrera   │   │  → ruta  │   │    mientos   │   │ (revisar) │   │ móvil (QR)   │
 └────────────┘   └──────────┘   └──────────────┘   └───────────┘   └──────────────┘
                                                                           ↓
          ┌──────────────┐   ┌──────────────────────┐   ┌────────────────────────┐
          │ 8. archivar  │ ← │ 7. resultado (FIT)   │ ← │ 6. día de la carrera   │
          └──────────────┘   └──────────────────────┘   └────────────────────────┘
```

> Con una carrera en marcha el panel no deja cambiar la ruta, los datos ni los
> avituallamientos: así un toque sin querer no la rompe a mitad.

---

## 1 · Datos de la carrera

Nombre, lugar, fecha, hora de salida (la única: el crono y la app cuentan
desde ella), tiempo límite, corredor, dorsal, club, categoría y **tu foto** (se
recorta cuadrada y sale en el mapa y en la ficha). En
«Más datos»: la bici para la ficha, los metros alrededor de salida y meta en
los que no se publica tu posición (si salen de tu casa), la zona horaria y la
dirección que tendrá al archivarla.

<p align="center"><img src="capturas/carrera.jpg" width="380" alt="Formulario de datos de la carrera"></p>

## 2 · La ruta, desde el GPX

El GPX de la organización o el que exportas de Strava, Komoot o Wikiloc. Si la
organización da otra distancia oficial, ponla en «Km oficiales»: la web escala
los km para que la meta caiga ahí.

<p align="center"><img src="capturas/ruta.jpg" width="380" alt="Subir el GPX"></p>

Salen el trazado del mapa y el perfil; la distancia y el desnivel pasan a los
datos de la carrera (si el desnivel oficial es otro, cámbialo en el paso 1).
Hasta 20 MB.

## 3 · Avituallamientos

Nombre y km de cada uno. «grande» lo marca como principal en el mapa.

<p align="center"><img src="capturas/avit.jpg" width="380" alt="Avituallamientos"></p>

## 4 · Los avisos para la pulsera

Se calculan solos del perfil al subir la ruta (y se rehacen al cambiar los
avituallamientos o el desnivel). Revísalos en casa:

<p align="center"><img src="capturas/avisos.jpg" width="380" alt="Plan de avisos"></p>

| Aviso | Cuándo |
|---|---|
| SUBIDA / SUBIDA LARGA / CORTA DURA / RAMPA | antes de cada subida (tipo, largo, %, D+, rampa) |
| MITAD | a mitad de las subidas de más de 1,5 km |
| CIMA | arriba: cómo es la bajada y el D+ que queda |
| AVITUALLAMIENTO | antes de cada uno (lo que falta se calcula al avisar) |
| KM X | resumen cada 3 km (5 o 10 en carreras largas) |
| ÚLTIMA SUBIDA · ÚLTIMO KM | al final |

- **Avisar antes** (300 m) y **Resumen cada** se cambian arriba y se pulsa
  «Rehacer el plan».
- Los textos se cambian a mano; un texto vacío quita ese aviso.
- Repechos de menos de 30 m y falsos llanos (< 3 %) no avisan; dos avisos a
  menos de 400 m se juntan en uno.

Los avisos **no dependen de la cobertura**: los lanza el móvil, que los tiene
guardados (paso 5).

## 5 · La app del móvil

En casa, con cobertura:

1. Escanea el código QR del panel con la cámara del móvil. Se abre una página
   de tu web: la primera vez, **Descargar la app** (APK de la última release)
   e instálala.
2. Vuelve a **esa misma página** (sin escanear otra vez) y pulsa **Abrir en la
   app**: confirma tu servidor y baja la ruta, el perfil y los avisos. No hay
   que volver a escanear nada en las siguientes carreras (salvo si generas un
   identificador nuevo).
3. En la app, sigue el **Siguiente paso** de arriba hasta que ponga «Todo
   listo»: ubicación, notificaciones, sin ahorro de batería, la app de la
   pulsera (**Zepp**, **Mi Fitness** o **Zepp Life**, con su «Acceso a
   notificaciones») y el aviso de prueba.
4. **El aviso de prueba**: llega a los 5 segundos; bloquea el móvil y mira la
   pulsera. Al volver, la app pregunta si llegó. **En Mi Fitness y en Zepp,
   Sígueme CC viene desactivada**: en los ajustes de la pulsera →
   notificaciones de apps, actívala (si no sale en la lista, prueba antes el
   aviso una vez: la lista solo enseña las apps que ya han avisado). El panel
   lo comprueba la app en su paso «Prueba el aviso en la pulsera»:

<p align="center"><img src="capturas/pulsera.jpg" width="380" alt="Tarjeta «Que los avisos lleguen a la pulsera» del panel"></p>

El día de la carrera, **Empezar seguimiento** antes de salir. Con la pantalla
apagada y sin cobertura:

- sigue tu km con el GPS del propio móvil y lanza cada aviso como notificación;
  **Zepp** o **Mi Fitness** la pasan a la pulsera;
- guarda tu posición y la manda a la web en cuanto vuelve la cobertura.

Si cambias algo en el panel después, la app lo pone al día sola cada vez que
la abres con cobertura (o pulsa «Actualizar plan»); la lista dice cuándo se
guardó. Si generas un identificador nuevo, vuelve a escanear el código.

Mientras no tengas la app, la posición se puede mandar con **Traccar Client**
(Android e iPhone) o el reloj Amazfit: en el README, «Elegir cómo se manda tu
posición».

## Opcional · La ruta en el reloj

Para que el reloj te guíe por la ruta, sin móvil y sin cobertura:

1. En Mi panel (**Mis carreras** → abre la carrera → Ruta) pulsa **Al reloj**. Lleva la altitud y, como puntos de control, los
   avituallamientos y el principio y la cima de cada subida.
2. **Huawei** (Watch Fit 4, GT…): en **Huawei Health** → Yo → Mi ruta → Importar
   ruta, elige el fichero y, dentro de la ruta, «Enviar al reloj». En el reloj:
   Entrenamiento → ajustes → Rutas → activa la navegación.
3. **Amazfit, Garmin o Coros** importan el mismo GPX con su app (Zepp, Garmin
   Connect, Coros).

Los menús cambian según el modelo y la versión, y no todos los relojes enseñan
los puntos de control o el perfil: si el tuyo no los enseña, la ruta se sigue igual.

## 6 · El día de la carrera

1. En la app, **Empezar seguimiento** cuando quieras, aunque sea una hora antes
   de la salida: baja el plan al día y pone la carrera en marcha en la web (sin
   cobertura en ese momento, lo hace sola en cuanto la hay). Hasta la hora
   oficial la web dice «En la salida», el crono no corre y no salen avisos.
   Guarda el móvil y olvídate: sigue solo con la pantalla apagada.
2. Sin la app (Traccar o el reloj): no hay que pulsar nada. El primer punto, desde 1 h antes de la salida, pone la
   carrera en marcha, y el tiempo cuenta desde que empiezas a correr. Panel → **Carrera** → **Empezar a seguir ahora**
   solo si quieres empezar a mano.
3. Comparte el enlace con el botón de la web.
4. **Sin cobertura**, la web lo dice («Sin cobertura desde las 12:03, km 44»)
   y una marca transparente avanza por la ruta a tu ritmo medio. También
   enseña la hora prevista al próximo avituallamiento y a meta. Al volver la
   cobertura llegan los puntos guardados y manda otra vez tu posición real.
5. La llegada se detecta sola (si el directo se cortó, pon la hora en el panel
   y **Finalizar seguimiento**).

## 7 · El resultado

Panel → **Resultado** → «Resultado de la carrera»: sube el FIT de tu reloj o
ciclocomputador. La web pasa a modo resultado: tiempo oficial, paso por cada
avituallamiento y la repetición. Si el FIT no vale (no llega a meta, es de otra
carrera…), el panel dice por qué.

## 8 · Archivar

Panel → **Resultado** → **Archivar la carrera terminada**. Queda en `/2027-mi-trail/`, sale en
`/carreras/` y la portada queda a cero para la siguiente. ¿Un avituallamiento que no existió, o el
desnivel mal? Mis carreras → **Corregir**.

---

**Sin panel**, desde la consola, hacen lo mismo:
`python herramientas/preparar_ruta.py ruta.gpx --distancia 21.1` (paso 2) y
`python herramientas/plan_avisos.py [--antes 0.3] [--cada 3]` (paso 4).
