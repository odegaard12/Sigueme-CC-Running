# Cambios

Versiones con [SemVer](https://semver.org/lang/es/): la última cifra para
arreglos, la del medio para funciones nuevas. Cada una tiene su etiqueta y su
release en GitHub.

## v2.38.0

**Mi panel**

- «Nueva carrera» se hace en un solo cuadro: la ruta (o un GPX nuevo), el día y la hora. Antes te mandaba a «Mis rutas».
- «Hoy» ya no se queda vacío al archivar: enseña la siguiente carrera, con lo que falta para salir y si el móvil está conectado, y la última.
- Una carrera terminada se puede corregir: nombre, lugar, desnivel oficial y avituallamientos. La hora de paso por uno nuevo sale de tu recorrido.
- El desnivel de tus rutas también se corrige, para poner el de la organización.
- El móvil se conecta a una carrera con invitados desde el propio panel, con su código QR.
- Los avisos de error salen por encima de los cuadros abiertos: quedaban detrás y no se veían.

**App de Android**

- Si Android cierra la app a media carrera, el aviso fijo dice que el seguimiento se cortó. Antes se quedaba en «Esperando GPS».
- Lo que se guardó sin cobertura sale solo al volver la red, aunque la app esté cerrada.
- Cambiar la hora del móvil ya no altera los tiempos de espera.
- Si el aviso de la salida no llega a la web, las posiciones lo esperan: las que llegaban antes se perdían.
- El identificador no entra en la copia de seguridad del móvil.

**Seguridad**

- Un GPX preparado para dar la vuelta al mundo en cuatro puntos ocupaba el servidor entero. Ahora se rechaza por encima de 2000 km.
- Desde otra web no se puede iniciar sesión en la tuya.
- El mensaje de acceso fallido es el mismo para todos los usuarios: se podía saber cuál era el del dueño.
- Activar la verificación en dos pasos cierra las demás sesiones y olvida los equipos recordados.
- La zona oculta de tu carrera también tapa esa misma carrera cuando la compartes con invitados.
- Herramientas de la app al día: Kotlin 2.5.0 y el complemento de Android 9.5.3.

## v2.37.0

**El mapa en 3D, fluido**

- En un ordenador entraba a 5 imágenes por segundo; ahora va a 40-60, y girarlo también.
- La repetición ya no se para cada segundo, y en el ordenador corre sobre los montes de verdad en vez de sobre un mapa plano.
- En las rutas de monte la cámara sube y baja con el corredor: se quedaba a la altura de la salida y la foto se iba hacia arriba.
- La ruta entera llena el mapa también en 3D, y al cambiar entre 2D y 3D se vuelve a encuadrar.
- Fuera las agujas de cientos de metros que salían en medio del mar: eran fallos de los datos públicos de altura.

**La página de una carrera, en el ordenador**

- La página baja: la rueda sobre el mapa mueve la página y con Ctrl acerca el mapa. Hay botones de + y −.
- El nombre de la carrera se lee entero.
- Al entrar en una carrera, la página se funde con la anterior en vez de cortar.

**Nuevo**

- El ritmo de cada kilómetro, con la media, el mejor y los más lentos. Solo sale si hay tiempos reales del reloj.
- «Mi ficha» suma todas las carreras (kilómetros, desnivel y tiempo) y lleva a cada una.

## v2.36.0

**La repetición, también con varios corredores**

- En una carrera de varios ya terminada hay un botón «Repetición»: salen todos a la vez por el recorrido, con la hora, quién va primero y a cuánto van los demás.
- Lleva los mismos mandos que la de una carrera: pausa, ir a cualquier momento y velocidad. Si eliges a un corredor, la cámara va con él.
- Quien se retiró no sale: al retirarse dejó de verse en el mapa.

**En el móvil cabe más**

- Las carreras y las rutas salen en tarjetas más bajas, con el dibujo pequeño a la derecha. Cabía una por pantalla.

**Arreglos**

- Soltar la barra de la repetición justo donde estaba la dejaba parada.
- Darle a «Repetición» antes de que el mapa acabara de cargar la hacía ir a saltos.
- La ficha de una carrera de otro año dice el año.
- El lector de pantalla dice a qué velocidad va la repetición.
- Terminada la carrera ya no sale «Invitar a correr».

## v2.35.0

**La repetición de una carrera, rehecha**

- La foto va siempre por el trazado y la línea azul acaba justo debajo. Antes seguía el GPS punto a punto y, si no medía lo mismo que la ruta, se separaba de la línea.
- La cámara acompaña al corredor y gira con el recorrido. Mientras dura se quita el relieve, para que no vaya a saltos.
- Mandos en el mapa: pausa, ir a cualquier momento y velocidad (1×, 2× y 4×), con la hora, el km, el ritmo y la altura.
- Los avituallamientos dicen a qué hora pasó. Las paradas largas van deprisa.
- Si alguien recortó el recorrido, se queda donde acabó y no en la meta.

## v2.34.0

**Sin perder lo escrito**

- Si la sesión caduca justo al guardar una ruta o crear una carrera, al volver a entrar todo sigue como estaba. Se perdía.

**App de Android**

- Al terminar, la app dice «Carrera terminada». Decía «Ya puedes salir».
- Si no carga el detalle de una ruta, sale «Reintentar».

**Con teclado y lector de pantalla**

- Mover el mapa con las flechas deja de seguir al corredor, igual que al arrastrarlo. La cámara volvía a él en cada paso.
- El panel conserva el botón en el que estabas al actualizarse.
- La hora del último dato ya no se repite en voz alta cada pocos segundos.

**Textos**

- La guía de Android pide la opción de ubicación que el móvil enseña de verdad: «Mientras se usa la app».
- El código de un invitado sin caducidad se copia sin «vale hasta el 31/12/2099».
- El aviso de mapa que no carga ya no habla de «este móvil» en un ordenador.

## v2.33.0

**Pasada la hora y sin señal**

- La portada, el directo de varios y «Mis carreras» dicen «Sin señal todavía» desde los 5 minutos de la salida. Seguían en «Próxima».

**Rutas**

- Una ruta sin altitud ya no deja un hueco vacío donde iría el perfil.
- El GPX de «Subida a la Peña» se baja como «subida-a-la-pena». Salía «subida-a-la-pe-a».

**Carga más estable**

- La página de una carrera terminada sale ya con su título, su tiempo y su distancia. Salía como «En directo» y, al llegar los datos, todo bajaba de golpe.
- La librería del mapa se comparte entre todas las carreras. Cada una la volvía a bajar entera.
- El listado de carreras y los recorridos se piden siempre al día. No decían cuánto guardarlos y el navegador podía enseñar uno viejo.
- «Mis carreras»: el pie ya no sube y baja mientras se comprueba la sesión.

## v2.32.0

**Carreras que pasan la medianoche**

- Tu carrera sale por la noche y aún no llega señal: a las 00:00 deja de darse por pasada. La portada la sigue anunciando, su página dice que espera señal y el panel no pide cerrarla. Vale hasta 6 horas después de la salida.
- La página de la carrera dice «Sin señal» si pasa la hora y nadie la ha puesto en marcha. Seguía en «Antes de salir».

**Panel**

- «Empezar a seguir ahora» pide guardar antes si hay cambios. Usaba la hora escrita aunque no estuviera guardada.
- Un límite escrito como «5:30» avisa. Se guardaban 5 horas.

## v2.31.0

**Mis carreras**

- Una carrera de varios que salió antes de medianoche y de la que aún no llega señal ya no desaparece de la lista a las 00:00. Sale como «sin señal todavía».

## v2.30.0

**Avisos de la carrera**

- iPhone: también avisa si te sales de la ruta más de minuto y medio, en tu carrera y en las de varios. Como los demás avisos del iPhone, solo con cobertura.
- iPhone: los avisos del corredor caducan a los 3 minutos. Sin cobertura se guardaban una hora y podía llegar «Subida en 300 m» con la subida ya hecha.
- iPhone: con dos avisos en el mismo sitio (un cruce y una subida), llegan los dos. Llegaba solo el último.
- Una distancia de casi 1 km se lee «1,0km» y no «1000m».

**Mapa y rutas**

- Con la salida y la meta en sitios distintos, la chincheta de la salida lleva una «S». Las dos llevaban una «M».
- Mis rutas: una ruta totalmente llana ya no dice que el GPX no trae altitud.

## v2.29.0

**En directo**

- El «En directo» de arriba sale también cuando la que se corre es una carrera de varios, y lleva a ella. Solo miraba la carrera principal.
- «Mis carreras» y el panel dicen «A punto de salir» hasta que llega la hora, como la portada.

**Avisos de la carrera**

- Con dos avituallamientos casi juntos, el aviso dice a qué distancia está cada uno. Ponía la del primero en los dos.

- App de Android: si llevas más de minuto y medio a más de 150 m de la ruta, te avisa en el móvil y en la pulsera. Una vez por salida; al volver al recorrido, la notificación se quita sola.

**Rutas y panel**

- Un GPX sin altitud ya no sale con «0 D+», como si fuera llano, ni con el hueco del perfil vacío.
- Al compartir una ruta, la vista previa pone los km con coma.
- Al quitar a un invitado, sus rutas y carreras desaparecen también de la lista de abajo.
- Después de subir el FIT, el panel avisa si vas a cambiar el día sin haber archivado el resultado.

## v2.28.0

**Mientras carga el mapa**

- Directo: el dibujo del recorrido enseña en azul lo que ya lleva hecho, hasta el corredor. Con el punto solo no se sabía por dónde había salido.
- Carreras de varios: en el dibujo salen los corredores, cada uno con su color. En un móvil que no puede con el mapa quedaba el recorrido vacío.

**Carreras**

- Si alguien ya ha encendido el móvil pero aún no es la hora, pone «A punto de salir» y a qué hora sale, como en la portada. Ponía «En directo».
- Al compartir un resultado, la vista previa lleva los km oficiales, no los que midió el reloj.

## v2.27.0

**Mala cobertura**

- «Mis carreras» y el panel: si una respuesta vieja llegaba después de la nueva, tapaba lo recién hecho (una carrera creada, borrada o retirada volvía a verse como antes). Ahora se descarta.
- Editor de rutas: lo que se escribe mientras se está guardando ya no se borra ni se da por guardado.
- «Retirarme» dice «Un momento…» mientras se manda y no se puede pulsar dos veces.
- Directo: si solo fallaban los avituallamientos al abrirlo, no salían en toda la carrera. Ahora se vuelven a pedir, y el mapa no los espera.
- Directo: si la red no contesta nada más abrirlo, lo dice a los 12 segundos (tardaba más de medio minuto).

**Llegada prevista**

- El margen era demasiado optimista, comprobado con carreras reales: a pie pasa del 10 al 20 % del tiempo que queda. En bici, hasta los tres cuartos de la ruta, avisa de que suele ser más tarde en vez de dar un margen.

## v2.26.0

**Avisos**

- Al cerrar la sesión, el servidor deja de mandar a ese móvil los avisos de subidas de las carreras de la cuenta: seguían llegando y ya no había botón para quitarlos.
- Corredor en una carrera de varios: al tocar un aviso se abre su carrera, no la portada.

**Rutas**

- El perfil de altura llega hasta la meta: se cortaba unos metros antes y movía un poco los puntos del GPX del reloj y el aviso del último km. Vale para las rutas que se suban desde ahora.

## v2.25.0

**Avisos**

- iPhone del corredor: el aviso de avituallamiento llegaba con un «{dist}» sin rellenar; ahora dice lo que falta. El de subida también, como en la app.
- iPhone del corredor: en una ruta circular, la segunda carrera no avisaba de nada (seguía contando desde la meta de la anterior).
- Campana: corregir la hora de salida volvía a mandar el último aviso, incluso «¡En meta!», a todos los que siguen la carrera.

## v2.24.0

**Privacidad**

- Rutas publicadas: «ocultar 300 m» contaba metros recorridos; quien sale dando la vuelta a su manzana enseñaba un principio a 50 m de casa. Ahora la ruta empieza y acaba a esa distancia en línea recta.
- El correo de contacto de la página de privacidad es un enlace.

## v2.23.0

**Carreras y rutas de ida y vuelta**

- Dos carreras el mismo año en el mismo sitio: la segunda se daba por archivada. No salía en el panel ni en la portada, y no se podía archivar. Tampoco hereda ya la dirección de la anterior.
- Preparar la siguiente sin haber archivado la anterior: salía «recién terminada» con el tiempo de la otra, y se podía archivar con su resultado. Ahora se cierra la anterior al cambiar el día.
- Resultado desde el FIT o GPX del reloj: en una ida y vuelta se perdían pasos por los avituallamientos. Usa el mismo cálculo que el directo, y calentar por el recorrido ya no cuenta.
- Subir una ruta de ida y vuelta dibujada con pocos puntos: se comía la media vuelta y salía más corta.
- Avisos a seguidores: cambiar los avituallamientos con la carrera acabada, o a mitad, ya no manda uno repetido.
- Móvil: con un directo en marcha, la cabecera del resultado queda bien colocada.
- Portada: el dibujo de una ruta circular se cierra (faltaba el último punto).
- Mensajes que mandaban pulsar botones que ya no existen.

## v2.22.0

**Compartir a un corredor**

- Directo de varios: con un corredor elegido, el botón comparte el suyo («Compartir el de Ana»). Quien abre el enlace ve el mapa ya en él y lo va siguiendo.
- «Hoy», en el panel: en una ruta circular o de ida y vuelta el mapa pequeño podía pintarte en el sitio que no era. Ahora va por tu kilómetro.
- «Mis rutas»: «? Ayuda» ya no se lleva lo escrito sin guardar, y si un avituallamiento queda fuera de la ruta dice cuál.
- «Mi foto»: mientras se guarda lo dice, y no se puede mandar dos veces.
- App: «Sin señal GPS» se quita de las notificaciones al parar el seguimiento, y si dejas parado uno que se cortó, el siguiente ya no empieza por su kilómetro.
- App, «Rutas»: dice que está cargando. Con mala cobertura se quedaba en blanco.
- Demo: al acabar la grabación de la carrera, vuelve a empezar sola.

## v2.21.0

**Seguir a un corredor, de verdad**

- Directo de varios: al tocar a un corredor el mapa va con él durante toda la carrera. Antes iba una vez y se le escapaba. Moverlo con el dedo lo suelta.
- El ritmo por km ya no promete «sale en cuanto lleve el primer kilómetro» a quien ya terminó, ni cuando lo que falla es el servidor.
- «Mis carreras»: si no se han podido cargar todas, lo dice y deja reintentar. Antes salía «Ninguna».
- Un avituallamiento con el km pasado de la meta avisa al añadirlo, no al guardar.
- El punto rojo de «Mi panel» cuenta lo mismo que «Hoy»: con una ruta sin altitud, o siguiendo con iGPSPORT, se quedaba puesto.

## v2.20.0

**Lo que viene, claro y por orden**

- Cuánto falta para la salida se dice igual en la portada, en «Mi panel» y en el directo de una carrera próxima, que no lo decía. Desde dos días, se cuentan los del calendario: del 27 por la noche al 30 son tres.
- Portada: las carreras próximas van antes que las ya corridas, y las demás no se llaman también «Próxima carrera».
- «Mis carreras»: las próximas, por fecha, con el día encima del nombre en el móvil; «Ver» ya no ocupa toda la fila.
- Una carrera sin recorrido subido lo dice y enseña sus kilómetros oficiales. Antes salía un mapa de otra parte, huecos vacíos y un botón para bajar un GPX que no existía. Al subirlo, aparece solo.
- Un resultado sin hora de llegada ya no enseña «Invalid Date».
- La página del mapa también dice cuánto falta, con la hora de la carrera y no la de quien mira.
- Invitados: en «Mis carreras» sale primero la que antes empieza (salía la más lejana), con las fechas escritas como en el resto de la web, y al apuntarse a una carrera el nombre ya viene puesto.
- En Windows, guardar mientras alguien leía el mismo fichero podía fallar; ahora se espera un momento. En Linux no pasaba.

## v2.19.0

**Encontrar una carrera y moverse con el teclado**

- Con seis carreras o rutas, o más, sale un buscador arriba de la lista: por nombre, sitio, corredor o fecha, sin importar tildes ni mayúsculas. También en «Mis carreras».
- La primera parada del teclado en cada página es «Saltar al contenido», para no pasar por el menú cada vez.
- «Mi panel»: con una carrera lejana dice «Sale en 139 días», sin horas ni minutos.
- App: cuando dos avisos caen casi en el mismo sitio, cada uno va en su línea, en la pantalla y en la pulsera. Al llegar a meta ya no se queda puesto el último.
- El plan de avisos de la carrera ya no se puede bajar desde la web; la app lo sigue pidiendo con su identificador. Una web que abra esta ya no puede tocar su ventana, y la página del panel antiguo no admite ningún código.

## v2.18.0

**Títulos, botones y tarjetas, en su sitio**

- Las tildes y la Ñ de un título de dos líneas ya no se meten en la línea de arriba, y las dos líneas quedan parejas: antes se quedaba una palabra suelta abajo.
- En el móvil, los dos botones de una carrera o de una ruta van en la misma fila.
- En el ordenador, las tarjetas de las rutas llenan todo su hueco; cada una tenía un margen distinto.
- En el mapa, el recorrido ya no pasa por debajo de los botones de acercar y alejar.
- El resultado de una carrera no repite el nombre, el tiempo ni el ritmo cuando son los mismos, y corriendo la cadencia sale en pasos por minuto, no en «rpm».
- App: la pestaña «Rutas» tiene el mismo estilo que «Carrera». Cada ruta sale con su dibujo; al abrirla, el recorrido con los avituallamientos, el perfil y el botón del GPX siempre abajo.
- App: el texto secundario es gris, como en la web, y al llegar a meta ya no sigue poniendo «Carrera en marcha».

## v2.17.0

**El mapa entra sin saltos**

- Mientras carga, el recorrido se dibuja solo, justo donde quedará en el mapa. Las fotos del satélite aparecen debajo y la línea no se mueve. En las carreras de varios y en las rutas antes solo había un cuadro vacío.
- El mapa de la carrera sale plano y se inclina a la vez que crece el relieve. Si va alguien en directo, la cámara se va con él cuando ya se ve algo.
- Al cambiar entre 2D y 3D en una carrera de varios, el relieve sube y baja poco a poco.
- Si el móvil no puede con el mapa, queda el recorrido dibujado. Antes desaparecía el recuadro.

**La app, rehecha por fuera**

- La pantalla de la carrera enseña tu recorrido en grande: lo que llevas en azul, los avituallamientos y dónde estás.
- En marcha se ve el kilómetro, lo siguiente que viene y a cuánto está, y el último aviso.
- El botón de empezar o parar está siempre abajo, a mano. El menú también pasa abajo, como en la web.
- Con todo listo, las comprobaciones son tres líneas. En marcha solo sale lo que falla.

## v2.16.0

**El directo se entiende mejor**

- Cuando varios corredores van juntos en el mapa, sus fichas guardan el orden de la carrera. Antes el segundo podía parecer el primero.
- Si una carrera se ha borrado, la página lo dice y lleva a las demás. Antes seguía ofreciendo bajar el GPX.
- Las carreras de otro año llevan el año en la fecha.
- En móviles muy estrechos, un avituallamiento con el nombre muy largo ya no ensancha la página.

## v2.15.0

**El servidor contesta siempre**

- Si algo falla por dentro, la web lo dice. Antes cortaba la conexión y el móvil enseñaba «Sin conexión», aunque la hubiera.
- Quitar los avisos de subidas con un dato estropeado ya no corta la conexión.
- El panel avisa si pide algo que el servidor no conoce, por ejemplo con una página antigua abierta. Antes contestaba «hecho» sin hacer nada.

**La noche del cambio de hora**

- Una carrera del sábado cerrada el domingo, escribiendo a mano la hora de llegada, salía con una hora de más o de menos.
- El límite de una carrera que pasa esa noche dura lo que dice, no una hora más o menos.

**El proyecto en GitHub**

- La demostración se abre desde la primera pantalla del README, y la insignia enseña siempre la última versión publicada.

## v2.14.0

**Carreras de más de un día**

- La hora de llegada escrita a mano cuenta el día que toca. En una de 30 horas podía salir un tiempo de 6.
- Si el móvil se apaga y vuelves a pulsar EMPEZAR pasadas 20 horas, la carrera sigue siendo la misma. Antes decía que era una prueba.
- La app de Android ya no trata como «pasada» una carrera de más de 24 horas que sigue en marcha.
- «Sin señal desde las 13:26» dice también el día si fue ayer.

**Más fácil de leer y de usar con lector de pantalla**

- La letra del pie de página es algo más grande y el botón de la ficha del corredor tiene nombre.

## v2.13.0

**Carreras con mucha gente**

- La portada y «Mis carreras» enseñan cuatro nombres y «y 26 más». Con treinta apuntados era un muro de texto.
- Un aviso largo («sin señal desde…») ya no echa de la pantalla a los demás corredores.
- Un nombre que empieza por un emoji sale bien en el mapa. Salía un símbolo roto.
- Un nombre muy largo ya no se corta en la ficha del corredor ni ensancha el panel.

**El directo dice lo que pasa**

- Pasada la hora de salida y sin ninguna señal del móvil, la página dice «Sin señal». Seguía en «Antes de salir» toda la mañana.
- Si la llegada prevista es otro día, lo dice: «13:59 (sáb)». En una carrera larga parecía que llegaba en un rato.

**Cuando la web falla a medias**

- «Mis carreras» ya no pide usuario y código a quien tenía la sesión abierta: dice que no ha podido cargar y lo vuelve a intentar.
- Si llega una respuesta que no es de la web, el panel lo dice. Antes la daba por buena, como si hubiera guardado.
- Si el servidor se queda callado, el directo avisa a los 10 segundos. Antes no decía nada.
- Las páginas de rutas se recargan solas cuando vuelve el servidor. Antes solo lo hacían si el móvil perdía la red.

## v2.12.0

**En el móvil**

- Con letra grande y una carrera en directo, la cabecera del panel ya no se sale de la pantalla ni la ensancha.
- En la página de una ruta, «Avituallamientos» ya no pisa a «Subidas» en móviles estrechos.
- En una tableta, «Entrar» ya no se sale en la página de una carrera terminada mientras hay otra en directo.
- Las casillas de «Hoy», la tabla de relojes y los botones largos caben con la letra grande.

**Cambiar el día o la hora**

- Quien tiene activados los avisos de una carrera recibe «Cambia la salida» con el día y la hora nuevos.

## v2.11.0 · 24 dic 2026

**La app Android**

- Si el móvil cierra la app o se reinicia en plena carrera, avisa y al abrirla ofrece «Seguir la carrera». Antes solo decía «Parado».
- Los avisos de «Seguimiento detenido», «Sin GPS» o «La web no reconoce este móvil» ya no se borran solos a los 10 minutos.
- Una carrera corrida entera sin cobertura llega a la web al recuperarla. Antes se quedaba en «Sin iniciar».
- Al pararse sola con posiciones sin mandar, lo dice. La web no admite las de hace más de un día.
- Perderse un rato lejos de la ruta ya no hace saltar el km a un tramo posterior para el resto de la carrera.
- Dos avisos en el mismo km salen los dos, y cambiar el plan en marcha ni los pierde ni los repite.
- Sin GPS, la notificación fija lo dice. Se quedaba en «Posición enviada».
- Distingue «sin cobertura» de «la web no responde», y quita el error viejo cuando vuelve a enviar bien.
- Si en la web consta como retirado, la app lo dice.
- Con la hora del móvil mal puesta, el km y los avisos van con la del GPS.
- Al configurar a mano, un fallo no borra lo escrito y no hace falta poner `https://`.
- En «Rutas», las cifras largas o con letra grande ya no se parten en dos líneas.

**Cambiar el día o la hora**

- Una carrera compartida se puede cambiar de día y de hora mientras no haya salido nadie. Los enlaces y los apuntados siguen valiendo; antes había que borrarla y volver a invitar a todos.
- Al cambiar la hora de la carrera en el panel cambia también la compartida con invitados. Se quedaba con la vieja.
- La carrera del dueño abierta a invitados ya no sale dos veces en la portada y en «Carreras».
- Un enlace copiado con una barra al final se abre igual. Daba «no existe».

**El panel**

- Si la sesión caduca mientras se escribe, al volver a entrar lo escrito sigue ahí. Antes se perdía.
- Sin red al abrir «Mis carreras» hay un botón «Reintentar». Antes no había forma de salir del error.
- Con cambios sin guardar ya no se archiva la carrera con los datos viejos: avisa.
- Al cambiar el GPX con avituallamientos a medio editar, los que quedan más allá de la nueva meta ya no vuelven.

**El directo con varios corredores**

- La tira de corredores se queda donde se deja. Volvía al principio cada 10 segundos.
- Bajo cada corredor salen sus km. Antes, el mismo tiempo para todos.
- Quien quita su foto deja de tenerla también en el mapa de quien ya estaba mirando.
- Quien llega a meta cambia de color sin recargar la página.
- Con la pestaña oculta no se pide nada, y faltando días para la carrera se pregunta cada medio minuto en vez de cada 5 segundos: menos batería y menos datos.

**La web al cargar**

- Al volver la red, «Rutas y relojes» y la ficha de una ruta se cargan solas.
- «Compartir» con dos toques seguidos ya no se queda en «Enlace copiado».
- La copia para ver la web sin cobertura guarda solo la última versión de cada fichero. Se acumulaban todas en el móvil.
- La portada habla en plural cuando corren varios.
- En un móvil sin gráficos 3D se dice que no hay mapa y los datos siguen. Antes se quedaba «Cargando el mapa…» para siempre.
- Con mala cobertura, Inicio, Rutas y las páginas de carrera se pintaban a medias y daban un salto al llegar los datos. Ahora aparecen de una vez y en su sitio.
- La portada enseña la carrera sin esperar a la lista de rutas.
- Quien deja la portada abierta y vuelve más tarde ve lo de ahora, no lo de cuando la abrió.
- En «Hoy», una contestación atrasada ya no deshace un momento lo que se acaba de pulsar, y al desbloquear el móvil se actualiza al instante.
- En la página de una ruta, el mapa explicaba en inglés cómo moverlo.
- Con lector de pantalla, cada marca del mapa dice qué es. Antes, todas «Map marker».

**Privacidad**

- Con la salida o la meta ocultas, el km tampoco delata el sitio: se queda en el borde de la zona.

**El servidor aguanta más**

- Un envío enorme o a medias ya no lo deja ocupado, y una sola dirección no puede llenarlo.
- Muchas posiciones de golpe lejos de la ruta no paran las de los demás.
- Las carreras viejas guardadas ya no hacen más lento cada envío.
- Enseñar el directo le cuesta nueve veces menos y recibir una posición, casi la mitad: leía la ruta entera del disco cada vez.
- Quien comparte red (el wifi de la carrera, la misma operadora) no se queda sin activar los avisos ni sin mandar su posición por culpa de otro.
- Si se va la luz y arranca sin tener aún la hora, le pide al móvil que guarde sus puntos. Antes los apuntaba todos a la misma hora.
- «Últimos accesos» guarda aparte los buenos y los malos: muchos intentos fallidos ya no tapan un acceso de verdad.
- Las altas de avisos con claves falsas se rechazan.
- «Reiniciar» o «Finalizar» mientras entra una posición ya no la deja puesta otra vez.

## v2.10.0 · 23 dic 2026

**iGPSPORT**

- Al pegar el enlace, la web lo comprueba y dice qué pasa: si no es de iGPSPORT, si está incompleto, si falta empezar la ruta o «Recibido». Antes ponía la carrera en marcha con cualquier cosa. Vale pegar la frase entera que copia la app.
- «Hoy» entiende que la posición llega por iGPSPORT. Antes decía «Sin señal» toda la carrera.
- Llegar en coche a la salida con el aparato encendido ya no da la carrera por terminada, y los km de antes de la salida no cuentan.
- Si se corta y se empieza un seguimiento nuevo a mitad, los km siguen donde iban.
- Al reiniciarse el servidor, la última posición ya vista no sale como recién llegada.
- En meta los km dejan de contar y, a los 15 minutos, la posición deja de publicarse, igual que con el móvil.
- Un punto imposible en la respuesta no se publica.

**El seguimiento**

- Terminada sin confundirse: para dar la llegada hay que estar en el final del recorrido. Pasar por la zona de meta en una ruta de ida y vuelta, o abandonar y volver en coche, ya no cuenta.
- Encender el móvil tarde, a mitad de ruta, vale: los km salen de por dónde vas.
- Quien calienta cruzando la línea de salida y vuelve atrás no empieza a contar antes de tiempo.
- Una carrera de ayer que nadie cerró dice «Sin llegada registrada» y ya no impide que arranque la siguiente.
- El km lo calcula el servidor: el panel, el directo y los avisos dicen lo mismo. En un circuito, calentar cerca de la salida ya no parece el último km.
- Sin señal, el panel ya no empeora solo el ritmo y la hora de llegada.
- Quitada o reiniciada una carrera, no se vuelve a abrir sola con la siguiente posición.

**Botones**

- En el móvil, después de escribir, el menú de abajo volvía bajo el dedo y se comía el toque de «Guardar»: no se guardaba y no lo decía.
- Quien se retira sin querer siempre puede volver, también si era el último que corría. El botón está a la vista.
- Quien borra sus datos desaparece al momento del mapa de quien ya lo estaba mirando.
- «Dar por terminada» pregunta la hora de llegada en vez de poner la de pulsar el botón.
- «Guardar» guarda también el avituallamiento que quedó escrito sin «Añadir», y no cambia los metros que se ocultan al publicar una ruta.
- Al cambiar el GPX se quitan los avituallamientos que quedan más allá de la nueva meta.
- Si los avisos no se pueden quitar, lo dice. Antes parecían quitados y seguían llegando.
- Media hora antes de salir, la portada dice «A punto de salir», no «Está corriendo ahora».
- Al volver la red o desbloquear el móvil, el directo se actualiza al momento.

**La web**

- Con la carrera en marcha, «Ver en directo» sale en el móvil antes que el dibujo.
- «Mis carreras» de un invitado: el botón grande es lo que toca, conectar el móvil o, ya conectado, ver el directo. «Compartir el directo» tiene su botón, e invitar, retirarse y borrar van plegados.
- La web y la app dicen lo mismo sobre cuándo encender el móvil: media hora antes. La web decía hasta dos horas, y antes de una no sirve de nada.
- En iPhone, el paso 1 lleva a Traccar Client en la App Store.
- En «Rutas y relojes», los dos botones de cada ruta van iguales y en una fila, y el texto dice bien dónde se publican (en «Mis rutas»).
- «Mis rutas» sin rutas enseña solo cómo subir la primera.
- La guía de relojes es mucho más corta: la ayuda del móvil, de los avisos y de lo que hace la web va plegada.

**App Android**

- Sin una sola lectura del GPS, el seguimiento también se para al pasar el límite de la carrera.
- En un aparato sin GPS lo dice, en vez de cerrarse.
- Sin señal GPS pone «Sin señal GPS · no se está mandando tu posición». Antes seguía en «Enviando ✓».
- Los mensajes largos se desplazan: con letra grande o el móvil tumbado, sus botones quedaban fuera de la pantalla.
- Con las notificaciones o la ubicación denegadas, el botón lleva al ajuste que toca.
- Si Android la cierra en carrera y la relanza sin ubicación, abrirla recupera el GPS.
- Después de meta se para a los 15 minutos aunque no haya GPS, y una lectura que llega horas después ya no se manda.
- Al conectar otra carrera mientras se bajaba el plan, ya no se queda con el de la anterior.

**Pruebas**

- `igpsport.py`: el directo con iGPSPORT de principio a fin, que no tenía ninguna.

## v2.9.0 · 23 dic 2026

**Mi panel**

- Sección nueva, «Cuenta»: invitados, verificación en dos pasos, últimos accesos y cerrar sesión. Antes estaban repartidos entre «Mis rutas» y la cabecera. Los enlaces a `#seguridad` siguen valiendo.
- La cabecera es la misma que la de la web. En el móvil lleva «Ver la web» en vez de «Cerrar sesión».
- Con cambios sin guardar en una carrera, «Guardar» se queda a la vista abajo.
- En el móvil los botones de un mismo grupo llenan la fila, y «Más» lleva la señal de que se abre.

**Tus rutas**

- La página de una ruta pasa de seis pasos a cinco. «Correrla en directo» es el tercero (era el último) y las subidas se abren desde los datos de la ruta. Fuera el aviso al salir que mandaba a buscarlo.

**La web**

- Las páginas que no existen llevan el menú y dos salidas: el inicio y las carreras.
- En «Entrar» ya no sale el botón «Entrar» de arriba, que llevaba a la misma página.
- En «Carreras», en el móvil, el dibujo del recorrido va primero, como en la portada.

## v2.8.0 · 23 dic 2026

**Menú**

- Uno solo para toda la web. En el móvil va abajo, con iconos, y arriba queda una sola fila; en el ordenador, junto al nombre y con la página actual subrayada.
- «En directo» deja de ser una sección y es un aviso junto a «Entrar». En la propia página del directo no sale.
- Al cambiar de página, la web se funde en vez de parpadear.

**Seguimiento**

- Quien corre en una carrera de varios ve si su móvil está conectado, hace cuánto llegó la última señal y su batería. Antes no había forma de saberlo hasta el día de la carrera. De antes de la carrera se guarda la hora de la señal, no la posición.
- Los pasos para conectar el móvil llevan uno nuevo, «Comprueba que funciona», que se marca solo al llegar la primera señal.

**Guía**

- La ayuda de «Mis carreras» es más corta y señala en cada paso lo que hay que pulsar.

## v2.7.1 · 23 dic 2026

**Páginas**

- Los botones del mapa son iguales en todas las páginas y van arriba: ya no tapan el perfil de altura ni el relieve. «2D | 3D» marca el que se está viendo.
- La cámara centra al corredor en el trozo de mapa que se ve, sin perfil ni botones encima.
- El perfil lleva un velo debajo y se lee sobre cualquier terreno.
- En el ordenador, «Compartir» lleva su nombre y al copiar dice «Enlace copiado»; el estado de la carrera va junto a su título.
- «Mis carreras»: ver, invitar y mi móvil van juntos; retirarse y borrar quedan aparte, en pequeño.
- En la portada, el recorrido se dibuja al entrar.
- La leyenda del mapa solo sale si hay avituallamientos de más de un tipo.

## v2.7.0 · 23 dic 2026

**Datos personales**

- Página «Privacidad y cookies», enlazada en el pie de todas las páginas: qué se guarda, para qué, cuánto dura, quién más interviene y cómo borrarlo.
- Cada corredor tiene «Borrar mis datos» en su carrera, también cuando ya ha terminado, y cada invitado «Borrar mi cuenta y mis datos».
- Las posiciones de los corredores se borran a los 90 días de la carrera; el tiempo y los parciales se quedan. Los avisos, un día después.
- Quien se aleja más de 1 km del recorrido sin retirarse deja de verse en el mapa: ya no se enseña que ha vuelto a casa.
- Al caducar un acceso, las carreras en las que solo corría esa persona se borran enteras: el recorrido podía salir de su casa.
- Una carrera que se quedó sin cerrar tampoco enseña la posición pasado su límite.
- Al apuntarse o al crear una carrera se avisa de que el nombre y la posición los ve cualquiera.
- Al cerrar la sesión se borra de ese navegador lo de la cuenta. Sin cobertura ya no finge que se ha cerrado.

**Fiabilidad**

- Si el servidor no puede guardar una posición, lo dice y el móvil la reenvía; antes la daba por buena y se perdía.
- En Windows se perdía algún punto si alguien miraba la carrera justo al guardarlo.
- Los puntos repetidos no se apuntan dos veces y hay un tope por corredor.
- El límite de una carrera de varios sale de su distancia: una de 100 km ya no se cierra a las 12 horas.
- Las carreras que salen cerca de la medianoche, o el día del cambio de hora, cuentan desde la hora buena.
- Con mala cobertura las páginas esperan lo que haga falta si no hay copia guardada, y la portada, las carreras y las rutas también se ven sin red, diciendo de cuándo son.

**App Android**

- Si te retiras y olvidas parar, se para sola 2 horas después del límite de la carrera; antes seguía mandando dónde estabas. En meta sin cobertura, como mucho a las 2 horas.
- Si la web deja de reconocer el móvil, avisa con una notificación en vez de callarse.
- Al conectarla dice que tu posición la verá cualquiera mientras corres, y dónde leer qué se guarda.

**Panel y páginas**

- Lo escrito en una ruta ya no se pierde al publicarla, al crear la carrera o al volver atrás.
- El dueño puede invitar y borrar en sus carreras de varios desde «Mis carreras», y las terminadas salen en la lista.
- Los fallos se dicen en español y con qué hacer; los botones de compartir siempre dan el enlace.
- Con el móvil tumbado la página de la carrera se puede recorrer entera.
- En bici el ritmo va en km/h también en la tarjeta de ritmo.
- Los botones de avisos dejan de decir «activados» si se quitó el permiso en el móvil.

## v2.6.0 · 22 dic 2026

**App Android**

- Sin configurar, la pantalla enseña solo el paso que toca, con un botón que abre la cámara para escanear el código.
- Quien no lleva pulsera lo dice con «No uso pulsera» y llega a «Todo listo»; antes se quedaba en el paso 6 de 7.
- Con el plan de una carrera ya pasada, avisa de que falta el de la siguiente en vez de decir «Ya puedes salir».
- Antes de la carrera sale el día y la hora de salida, y al llegar, «En meta» y a qué hora se para sola.
- El consejo de batería es el de la marca del móvil, no el de Samsung para todos.

**Panel**

- «Conectar el móvil», abierto en ese mismo móvil, tiene un botón que lo conecta: no se puede escanear la propia pantalla. Vale para Android y para iPhone.
- «Mis rutas» ya no deja un hueco vacío antes de «Invitados».
- El botón de compartir se llama igual en todas partes, y el que copia los datos del móvil ya no se confunde con el del directo.
- Los invitados ven el título de la pestaña en la que están.

## v2.5.0 · 22 dic 2026

**Datos**

- Los kilómetros de la carrera se cuentan sobre el trazado y no sumando el GPS. En una carrera real de 14,7 km el GPS medía un 3,7 % menos y las horas de paso y los ritmos por km se iban hasta 3 minutos al final.
- El km de cada corredor es el punto exacto del recorrido (antes, el punto dibujado más cercano), los saltos imposibles del GPS ya no lo adelantan, y al llegar no falta el parcial del último km.
- Si el seguimiento empieza a mitad de carrera, de los km que no se vieron no se inventa la hora.
- A pie, los ritmos van en min/km; en bici, en km/h.

**Mapa**

- Mientras carga, se ve el recorrido dibujado y por dónde va el corredor. El recorrido sale en el mapa sin esperar a las fotos, y con mala cobertura ya no se tira el mapa a medio cargar.

**App Android**

- Avisa si la ubicación del móvil está apagada o si el ahorro de energía puede cortar el GPS, antes de empezar.

**Web**

- La portada en directo enseña el recorrido, el desnivel y la hora de salida.
- Resultado más claro: «Repetición», «datos del reloj» y sin repetir la distancia prevista cuando es la misma.

## v2.4.13 · 22 dic 2026

**Seguridad e inicio de sesión**

- Verificación en dos pasos (opcional) para el dueño, con códigos de reserva y «No volver a pedirlo en este equipo».
- Nuevo apartado **Seguridad** en Mi panel: últimos accesos, buenos y fallidos, y «Cerrar las demás sesiones». Al salir o cambiar la clave, las sesiones viejas dejan de valer también en el servidor.
- Las direcciones de los avisos del navegador se comprueban antes de usarlas y no se siguen redirecciones; tope de carreras en directo por invitado y fechas razonables.
- El dueño ve lo que han publicado sus invitados y puede despublicarlo o borrarlo.
- «Entrar» se ve también en la página de la carrera desde el móvil; ya no asoma el inicio de sesión a quien está dentro.

**Seguimiento**

- La hora de llegada es la del paso por meta, no la de entrar a 200 m. Si el móvil se apaga al llegar, la llegada queda guardada.
- Antes de la hora oficial no se cuentan km ni se publica la posición lejos de la salida. Salidas cerca de medianoche, bien.
- Carreras con varios corredores: el recorrido se dibuja aunque el satélite tarde en cargar; quien sale andando también cuenta; los parciales se reparten tras un hueco sin señal; retirarse antes del día no la da por terminada.
- Las horas son siempre las de España, aunque el móvil esté en otra zona o con el reloj mal.
- Un corte del servidor ya no dice «no existe» ni «sin cobertura»: se distingue y se reintenta.
- Mi panel: lo escrito sin guardar no se pierde y una carrera pasada sin cerrar se avisa.

**App Android**

- El seguimiento se para solo en meta (antes podía quedarse encendido) y lo que quedó sin mandar sale al volver a abrir la app con cobertura.
- En un circuito, la app ya no salta a la meta en la salida.
- «Sin red» solo cuando lo está de verdad; aviso si el GPS lleva 3 minutos callado.
- Si se para sin querer, pregunta si seguir donde iba. Al cambiar de carrera no mezcla datos de la anterior.

## v2.4.12 · 9 dic 2026

- Volta á Ría: el perfil de altura estaba unos 25 m por encima del terreno (27–70 m en una ruta de costa). Rehecho con un modelo de terreno de 30 m: 0–40 m, +175 m / −172 m, y el plan de avisos recalculado.

## v2.4.11 · 9 dic 2026

- «La app» en PC: dos columnas (descargar e instalar / reloj, iPhone y a mano) en vez de media pantalla vacía.
- El aviso «Ponla en tu iPhone…» se quita solo a los 10 segundos y ya no tapa el mapa.

## v2.4.10 · 7 dic 2026

- Los avisos de avituallamiento ya no repiten la palabra (antes «AVITUALLAMIENTO km 5 · Avituallamiento»); se añade el nombre solo si aporta algo.
- Inicio: cuenta atrás hasta la salida de la próxima carrera («Faltan 5 días y 20 h») en la tarjeta principal.

## v2.4.9 · 7 dic 2026

- Mi panel (el del dueño) con la misma cabecera que el resto de la web: marca a la izquierda, menú centrado y «Cerrar sesión» como botón visible, con los mismos márgenes.
- Relojes y pulseras: la caja de búsqueda ya no se estira a todo el ancho en el ordenador.

## v2.4.8 · 7 dic 2026

- Cabecera igual en todas las páginas del ordenador: «Sígueme CC» a la izquierda, el menú (En directo, Inicio, Carreras, Rutas y relojes) siempre en el mismo sitio del centro y, a la derecha, **Entrar** como botón visible (antes era un texto gris pequeño; en la página de la carrera ni aparecía). Con sesión pone «Mi panel» o tu usuario.
- La página de la carrera pasa de llevar el título en la barra y el menú a un lado a la misma cabecera que el resto, con el título debajo.
- Inicio y Mis carreras con los mismos márgenes que Carreras y Rutas (antes empezaban en otro punto).

## v2.4.7 · 7 dic 2026

- Cabecera de la página de la carrera: la campana, compartir y el perfil son del mismo tamaño y están alineados; en el móvil sale «Sígueme CC» a la izquierda como en el resto de páginas y el perfil queda en círculo solo con la foto (en el ordenador, con «Mi ficha»).
- README: cómo conectar el móvil, iPhone, iGPSPORT y Amazfit desde «Conectar el móvil».

## v2.4.6 · 7 dic 2026

- Entrar: en el iPhone el campo de la clave ya no pone mayúsculas solas (rompía la clave del dueño; los códigos de invitado valen en mayúsculas o minúsculas). Casilla «Mostrar», texto más corto y, si fallas, la clave queda seleccionada para reescribirla.
- Carrera con varios corredores ya terminada: sin «Avisarme de salidas y llegadas», «Compartir la carrera» en vez de «el directo», y quien no salió pone «No salió» en vez de «Aún sin salir».

## v2.4.5 · 7 dic 2026

- Vuelve la opción **Amazfit** al conectar el directo (se había perdido con el panel nuevo): pasos numerados y botón «Copiar enlace de configuración» para pegarlo en la miniapp de Zepp.
- Las cuatro opciones (Android, iPhone, iGPSPORT, Amazfit) explican la configuración paso a paso y terminan con el «Recibido ✓».

## v2.4.4 · 2026-12-06
- En el móvil, la fila de cada invitado en «Mis rutas» ya no se sale de la pantalla («Quitar» cortado): los botones pasan a una segunda línea.
- Revisión automática de textos fuera de su recuadro en todas las páginas, en PC y en dos tamaños de móvil, como dueño, invitado y sin sesión: sin ningún caso más.

## v2.4.3 · 2026-12-06
- **Vuelve el enlace de iGPSPORT** al panel nuevo: en «Conectar el móvil» hay ahora tres opciones (Android, iPhone e iGPSPORT); con la última se pega el enlace de seguimiento del ciclocomputador y se empieza. Se había quitado al retirar el panel antiguo.

## v2.4.2 · 2026-12-05
- Las tildes de las mayúsculas (la Ñ de «Camiños») ya no se cortan en la barra de la carrera ni rozan la línea de encima en la portada.

## v2.4.1 · 2026-11-30
- **Carreras pasadas ya no salen como próximas**: la lista de «Mis carreras» (panel y invitado) no traía el estado de cada carrera y la página daba por próxima cualquiera, también las de días ya pasados; ahora el servidor manda el mismo estado que la portada. Prueba nueva que lo vigila.
- El invitado ve sus carreras terminadas como «Terminada», con «Ver la carrera» y sin invitar, configurar el móvil ni retirarse; primero las que vienen.
- **«Ver la carrera» sin saltos**: la cámara se queda quieta con la ruta entera a la vista y solo se mueven la foto y la línea (perseguir al corredor redibujaba el relieve 3D en cada fotograma); «Seguir» sigue disponible.
- El aviso «Cargando el mapa…» desaparece del todo al cargar (antes solo se volvía transparente).
- Revisión completa de la web en tres estados (sin carrera, próxima y en marcha), sin sesión, como dueño y como invitado, en PC y en móvil: sin errores, enlaces rotos, desbordes ni fechas pasadas como próximas.

## v2.4.0 · 2026-11-30
- **Portada y «Rutas y relojes» en recuadros**: carreras y rutas en tarjetas con su trazado, sus cifras y el GPX; los relojes ya caben en la primera pantalla.
- **Sin carreras repetidas**: la carrera del dueño ya archivada no sale otra vez en «Carreras en directo»; en la portada esa sección solo enseña las que están en marcha o por venir.
- **Entrar más claro**: la página dice «Entrar» (no «Mis carreras») y no repite el «Entrar» de la cabecera; el dueño entra directo a «Hoy».
- **«Hoy» sin carrera preparada**: ya no enseña una carrera pasada ni «Móvil listo»; ofrece «+ Nueva carrera». «Mis carreras» lleva también «+ Nueva carrera».
- **Menú de arriba sin raya** bajo la página actual (blanco y en negrita).
- **Mapa más ligero**: la cámara sigue al corredor con viajes cortos cada 300 ms en vez de un salto por fotograma, y la cola se repinta menos.

## v2.3.0 · 2026-11-30
- **Panel antiguo retirado**: todo está en Mi panel. Al final de cada carrera, «Más» junta la foto, el dorsal, el club y la categoría, la distancia, el desnivel y el límite oficiales, empezar o dar por terminada la carrera a mano, dejarla a cero, subir el FIT y archivar, el identificador nuevo y rehacer los avisos. `/admin.html` lleva a Mi panel.
- Al terminar la carrera, «Guardar el resultado» abre la carrera en el panel.
- README y guía sin referencias al panel antiguo; fuera la prueba del panel antiguo.

## v2.2.0 · 2026-11-30
- **Portada nueva**: la carrera en grande (la próxima, la que está en marcha o, si no hay ninguna, la última con su resultado), sus cifras, el mapa y qué se puede hacer; debajo, las últimas carreras.
- **Mi panel ordenado en tres pestañas**: **Hoy** (solo lo que falta), **Mis carreras** (próximas y terminadas; al abrir una, «Correr en directo» arriba con día, hora, tu nombre, conectar el móvil y compartir) y **Mis rutas** (tus GPX y tus invitados).
- **El invitado, con el mismo esquema**: pestañas «Mis carreras» y «Mis rutas».
- **El directo sigue el trazado**: con varios corredores, cada marca avanza por la ruta desde su km anterior; antes iba a la posición GPS en línea recta y cortaba las curvas.
- **Ficha de una ruta más corta**: sin el menú lateral repetido ni párrafos largos.
- Capturas, README y guía al día con el panel nuevo.

## v2.1.0 · 2026-11-30
- **Toda la web sin cobertura**: la portada, «Carreras», «Rutas», «Relojes» y cada carrera terminada se abren sin red (antes solo el directo y el panel); el service worker se instala desde la cabecera común y guarda cualquier página.
- **Un solo estilo en toda la web**: los botones de los dos paneles, la carrera y la parte pública miden lo mismo y llevan la misma letra; títulos y cabecera del panel igualados; «Mi ficha» como píldora con la foto redonda.
- **Mapa más fluido**: la cola del recorrido se repinta a 30 fps y acaba en la foto del corredor; en el directo con varios, cada marca se desliza hasta su posición nueva en vez de saltar.
- **Ficha de una ruta más corta**: fuera el menú lateral repetido, el botón enorme de volver y los párrafos largos de cada paso.
- **HEAD como GET**: las páginas que arma el servidor ya no contestan 404 a HEAD.
- **Avisos en relojes Huawei**: los avisos de la app se ven también con el móvil bloqueado y la guía dice dónde activarlos en Huawei Health.

## v2.0.0 · 2026-11-29
- **Panel nuevo, sin submenús**: tres apartados (Hoy · Carrera · Rutas e invitados) con la misma cabecera de toda la web y «Cerrar sesión». En «Hoy» solo sale lo que falta, cada cosa con su botón (crear avisos, conectar el móvil, renovar el identificador, archivar); «Carrera» junta datos, ruta y avituallamientos con un solo «Guardar» y «+ Añadir»; lo poco habitual queda en «Más opciones». En el móvil, pestañas abajo.
- **Conectar el móvil en un paso**: código QR para Android (app) o iPhone (Traccar) y comprobación en vivo hasta que llega la primera posición («Recibido ✓»).
- **Web que se abre sin cobertura**: el directo, la portada y el panel salen de la copia del móvil con un aviso de la hora de lo guardado y se actualizan solos al volver la red.
- **«● En directo» en el menú** de todas las páginas mientras hay carrera (una carrera sin cerrar deja de anunciarse a las 12 h) y punto rojo en «Mi panel» si falta algo por preparar.
- **Página de la carrera a pantalla completa**: barra fina arriba, mapa hasta abajo con el perfil dibujado dentro, botones y leyenda sobre el mapa, avituallamientos también en las carreras terminadas.
- **Repetición sin saltos**: avanza con la distancia del propio GPS; antes, en recorridos que pasan dos veces por el mismo sitio, saltaba de golpe al final.
- **Directo más claro**: dos botones (compartir y avisos), el GPX al pie, mapa más grande y «última posición hace X» en la ficha del corredor; en el móvil, aviso para añadirla a la pantalla de inicio.
- **Menos texto**: fuera los «?» y los avisos de primera vez de la página de la carrera y de la del invitado; las mismas palabras en toda la web (carrera, ruta, directo).
- **App de Android**: el estado de envío en grande y con color: «Enviando ✓» o «Sin red · N puntos guardados · se mandan solos al volver la red».

## v1.76.0 · 2026-11-27
- **Kilómetros bien en rutas con ida y vuelta o vueltas**: el punto de la ruta se elige por tiempo y velocidad posible, no solo por cercanía, así que el corredor ya no salta de km cuando la ruta pasa dos veces por el mismo sitio; tampoco cuenta una llegada antes de tiempo ni una salida falsa por el ruido del GPS.
- **Salida y llegada de verdad**: el tiempo cuenta desde que el corredor empieza a correr (aunque salga del fondo del cajón) y la meta se da sola al llegar y pararse; si deja de llegar señal, la última posición decide. Lo de antes de la carrera, lo de días después y lo de después de la meta no se guarda.
- **Varios corredores en el mismo mapa**: cada uno con su color y su puesto; los que van juntos o ya han llegado se abren en abanico para que se vean todos.
- **El móvil del dueño vale para las dos páginas** (la principal y la compartida de la misma carrera), y la principal lleva a la compartida, donde salen todos.
- **Sin rechazos con mucha gente mirando**: las herramientas solo se recargan cuando cambia el fichero; antes, con muchos espectadores, una posición buena podía recibir «identificador incorrecto».
- **Una sola entrada y un solo panel**: el panel ya no tiene formulario propio; se entra por «Mis carreras» y una entrada abre las dos sesiones (salir cierra las dos). Las rutas del dueño están dentro del panel, en la pestaña «Rutas».
- **Menús más claros**: la misma cabecera en toda la web (en ordenador, en una línea), «Mi panel» para el dueño y el nombre para el invitado; el estado del móvil dice si llegan posiciones ahora o desde cuándo están paradas; cada pestaña del panel empieza con lo suyo; la guía del móvil va en pasos numerados; lo que no le sirve al invitado va plegado; fechas como 28/11/2026 y sin nombres internos a la vista.
- Pruebas nuevas: concurrencia con espectadores, el espejo del móvil del dueño y la minimización de lo que se guarda; la del panel entra por la entrada única.

## v1.75.0 · 2026-11-24
- **Enlaces de seguimiento a prueba de DNS rebinding**: el servidor se conecta a la IP que acaba de comprobar como pública, sin volver a preguntar al DNS, así que un nombre que cambie a una dirección de la red de casa entre una consulta y otra ya no sirve.
- **Tope de 400 conexiones a la vez**: pasado el tope se cierra la conexión sin atenderla, en lugar de seguir creando hilos hasta agotar la memoria de la Pi.
- **IP real detrás del túnel**: con `SIGUEME_PROXIES` (las máquinas que llevan el túnel, separadas por comas) la cabecera de Cloudflare solo se cree si llega de una de ellas, de la propia máquina o del bucle local; un equipo de la red de casa ya no puede inventarse su IP para saltarse el freno de claves. Sin la variable todo queda como antes.
- **Privacidad por defecto**: las rutas nuevas de invitados salen con 300 m sin enseñar al principio y al final (donde suele estar la casa); se cambia al publicar. Las ya guardadas no se tocan.
- La app de Android codifica el identificador de la ruta en el enlace del GPX del reloj, y la CI fija las versiones de Gradle (9.9.2) y fitdecode (0.11.0).

## v1.74.0 · 2026-11-23
- **Fotos subidas sin nada escondido**: la foto del corredor y la de cada invitado se desmontan y se vuelven a montar solo con la imagen. Lo que vaya pegado detrás, dentro de la imagen comprimida o en metadatos (texto, código, la posición GPS de la foto) no llega a la web; un PNG con trozos raros o la suma de control mal se rechaza.
- **Avisos push a salvo**: como mucho 10 altas por IP cada 15 min, y con la lista llena se rechazan las nuevas en vez de echar a los suscriptores de verdad (antes 500 altas inventadas los borraban a todos).
- **Clave del panel más dura**: un tope global de 60 fallos por hora desde cualquier IP, y con la Pi ocupada o ese tope el login contesta «prueba en un minuto» sin contar el intento como clave incorrecta.
- GPX con codificaciones que esquivaban el filtro de XML (EBCDIC, UTF-7) se rechazan.
- Un aviso del móvil solo abre páginas de esta web y lleva a la que toca aunque ya haya otra abierta; la caché de mapas ya no guarda respuestas opacas que llenaban el espacio de la copia sin cobertura.
- Las pruebas borran sus carpetas temporales al acabar.
## v1.73.0 · 2026-11-23
- **Banco de pruebas de relojes** (`pruebas/relojes.py`): lee GPX de resultado al estilo de Garmin, Strava, Huawei, Zepp, Mi Fitness, Coros, Polar y Suunto (zonas horarias, milisegundos, BOM, pausas, sin pulso ni altura), comprueba que la ruta que generamos es válida y que los avisos caben en la pantalla.
- **Avisos durante la actividad**: las guías de Garmin, Huawei y Apple Watch avisan de la opción que puede silenciarlos mientras grabas («Durante la actividad», «No molestar» y la Concentración «Fitness»), y la ayuda «?» lo dice para todas las marcas.
- La CI de GitHub pasa ahora todas las pruebas sin navegador (antes solo 5 de 14).

## v1.72.0 · 2026-11-23
- **Guía de relojes revisada** (Huawei, Garmin y el resto):
  - Huawei: la ruta se importa desde dentro de Huawei Health con «Mi ruta» (antes la guía decía «Mis rutas»); el resultado explica el camino por Strava si el modelo no exporta la ruta, y se avisa de que la app de Android funciona también en móviles Huawei sin servicios de Google.
  - Apple Watch: repite los avisos de subidas que llegan al iPhone con la web instalada; antes la guía decía que no recibía ninguno.
  - Xiaomi, Huawei, Coros, Polar, Suunto y Apple Watch dicen ahora que el directo lo da el móvil mientras el reloj graba (Garmin y Amazfit ya lo decían).

## v1.71.0 · 2026-11-23
- **Revisión de fiabilidad del servidor**, con una prueba nueva para cada arreglo comprobado:
  - Una fecha escrita sin ceros (2026-1-5) ya no bloquea la creación de carreras en directo: se guarda con ceros.
  - Quien se apunta a los avisos de una carrera mientras se mandan otros ya no se pierde (cerrojo en los ficheros de suscripciones y seguidores).
  - Cerrar dos sesiones a la vez ya no pierde una revocación.
  - Los corredores de un directo ya no hacen cola detrás del GPS del dueño, un identificador desconocido ya no vuelve a leer todas las carreras en cada petición y el ritmo por km se calcula de uno en uno.
  - Con la hora del móvil adelantada, los reenvíos de Traccar ya no repiten puntos en el historial.
  - La foto del corredor y la del dueño se guardan de forma atómica y con fsync: un corte de luz no las deja a cero bytes.
  - Un servicio de avisos que se cuelga retiene el envío 30 s (antes 2 min), y el vigilante del seguimiento deja rastro en el registro si falla.
- **Huawei Watch GT 6 (Huawei Health)**: la guía dice que la ruta se importa desde dentro de la app (Yo → Mi ruta → Importar ruta), no desde el gestor de ficheros, y que luego se envía al reloj para usarla en el modo trail.

## v1.70.1 · 2026-11-05
- README al día con lo nuevo del directo para quien mira: llegada prevista, sin señal y batería baja, ritmo por km, campana de avisos y GPX.

## v1.70.0 · 2026-11-05
- **Campana en la página del directo**: «Avisarme de salidas y llegadas». Quien sigue la carrera recibe en el móvil «Ana ha salido», «Luis ha llegado a meta en 1h 02m» o «… se ha retirado», una vez cada aviso. Quien se apunta tarde no recibe lo de hace más de 10 minutos. En iPhone, con la web instalada en la pantalla de inicio.

## v1.69.0 · 2026-11-05
- **GPX de las carreras en directo**: «Bajar el GPX» en la página del directo, y en Carreras e Inicio cuando la carrera ya terminó (la ruta con las subidas como puntos de control, lista para el reloj).
- Los enlaces dentro de un texto (el de la APK, «Relojes y pulseras»…) se tocan en 44 px sin mover el texto; la letra más pequeña de Pulseras sube a 12 px.

## v1.68.3 · 2026-11-05
- **Directo**: la lista de abajo se llama «Clasificación» (antes había dos títulos «Corredores» seguidos).
- **Más fácil de tocar en el móvil**: los desplegables del panel («Más datos…», «Ver la configuración», «Pruebas»…) con letra más grande y 44 px de alto, el + / − del mapa a 40 px y los «?» de ayuda con zona de toque de 44 px.
- Fuera la raya curva verde de la izquierda: la carrera en directo de Inicio lleva la pastilla «● En directo» como el resto del diseño, y el corredor elegido de la clasificación se marca con el fondo.

## v1.68.2 · 2026-11-05
- **Panel**: si la carrera que tiene ya está archivada (en «Carreras»), lo dice («Archivada», «Ya está en Carreras…») y el botón grande pasa a «Preparar la siguiente ›», que lleva a sus datos. Antes enseñaba «El día de la carrera» de una carrera ya corrida.

## v1.68.1 · 2026-11-05
- **Panel**: al abrirlo sin haber entrado ya no deja un error 403 en la consola; comprueba la sesión con `/api/sesion`, que responde siempre.
- Ensayo completo con una copia de los datos reales (sin claves): panel, Mis carreras, invitado que se apunta, directo y borrar, sin ningún error.

## v1.68.0 · 2026-11-05
- **Directo**: al tocar a un corredor salen las **barras de su ritmo en cada kilómetro** (más alta, más lenta), con su km más rápido y el más lento. El servidor las calcula con sus puntos solo cuando alguien las pide.

## v1.67.2 · 2026-11-05
- **Directo**: si con mala cobertura el mapa carga sin la línea del recorrido, se vuelve a poner en la siguiente actualización (antes podían salir los corredores sin la línea).
- **Capturas nuevas** en el README: la carrera en directo con varios corredores, Mis carreras, y de nuevo Inicio, Rutas y el panel con el diseño de ahora.

## v1.67.1 · 2026-11-04
- **Directo**: la **llegada prevista** de cada corredor («llega hacia las 12:45»), con su ritmo real y los km que le faltan.
- **Arreglo**: el ritmo medio se calcula hasta el último punto recibido; antes, sin señal, empeoraba solo mientras el reloj seguía corriendo.

## v1.67.0 · 2026-11-04
- **Directo**: si un corredor lleva más de 3 minutos sin mandar su posición, su ficha y la lista dicen «sin señal desde las 12:03»; y «batería baja» si su móvil baja del 20 %.

## v1.66.2 · 2026-11-04
- **Panel**: el botón grande de arriba dice «El día de la carrera ›» los días sin carrera (antes «Ir a empezar ▶», que solo cambiaba de pestaña).
- El crono se explica igual en el panel y en la ayuda: el directo cuenta desde la hora de salida; el resultado final, desde que empiezas a correr.
- «Perfil y avisos» cuenta también el iPhone, e «Invitados» que el amigo puede correr contigo en directo.

## v1.66.1 · 2026-11-04
- **Guías paso a paso al día**: la del panel ya llama «Invitados» a la pestaña 5, explica el móvil según iPhone o Android y que la carrera arranca sola; la de Mis carreras enseña el menú de saltos y un paso nuevo, «Correr con otros» (invitar, apuntarse, retirarse y volver).
- **Ayudas «?»**: «Perfil y avisos», «Tus carreras en directo» y «Carreras en las que te puedes apuntar» con los nombres de botones de ahora.
- README y guía escrita: el día de la carrera con Traccar o el reloj no hay que pulsar nada.

## v1.66.0 · 2026-11-04
- **Privacidad**: cuando un invitado caduca o se borra, sus datos salen de las carreras en directo (su nombre en la carrera, su tiempo, sus puntos y su foto). La carrera se queda con su recorrido; si la creó él, queda sin creador y su enlace de invitación deja de valer.
- **Mis carreras**: cada carrera en directo con orden y menos botones: Ver el directo · Invitar a quien corra contigo (con lo que hace) · Mi móvil y mi foto (dentro, Android o iPhone y la foto) · Retirarme · Borrar.
- **Página del directo**: quien la creó puede invitar desde ahí, y se explica la diferencia: «Compartir» para que te sigan, «Invitar» para que corra contigo.

## v1.65.1 · 2026-11-04
- **Carreras**: las carreras en directo ya terminadas salen también aquí, con el tiempo de cada corredor (o «retirado») y el mejor tiempo.
- README al día: ficha y fotos, mapa 2D/3D, ritmo y volver a la carrera.

## v1.65.0 · 2026-11-04
- **«Volver a la carrera»**: quien pulsa «Retirarme» sin querer puede deshacerlo mientras la carrera no termine (en Mis carreras y en la página del directo).
- **Quien ya llegó a meta no se puede retirar**: antes «Retirarme» le borraba el resultado.
- **Tope de carreras en directo**: solo cuentan las de los últimos 60 días y las próximas; las viejas ya no impiden crear otra.
- Sin avisos montados en el servidor, la clave de avisos responde sin error (la consola del navegador queda limpia).

## v1.64.2 · 2026-11-02
- **Directo**: el ritmo medio (min/km) de cada corredor, en su ficha y en la lista, desde que lleva 300 m.

## v1.64.1 · 2026-11-02
- **Mapa del directo**: botón «Ver en 3D» / «Ver en 2D» (el mismo satélite sobre el relieve real).
- **Ordenador**: la ficha de corredor(es) va a la derecha, a la altura del título de la carrera; en el móvil sigue debajo.

## v1.64.0 · 2026-11-02
- **Ficha de corredor** arriba de la página del directo: con un solo corredor, su foto (o inicial), su nombre, su estado, sus km y su tiempo; con 2 o más, la **ficha de corredores** con todas las caras (toca una para verla en el mapa).

## v1.63.3 · 2026-11-02
- **Tira de caras** del directo: solo sale con 2 o más corredores (o si alguien tiene foto); con uno solo y sin foto la lista ya lo dice. Las iniciales, con letra más suave.

## v1.63.2 · 2026-11-02
- **Ajustes del corredor solo con sesión**: la página del directo enseña «Tu móvil», «Mi foto» y «Retirarme» solo con la sesión iniciada; el código guardado en el navegador de antes ya no basta. Se salva quien se apuntó con el enlace y sin cuenta.

## v1.63.1 · 2026-11-02
- **Al cerrar sesión**, la página del directo ya no enseña «Tu móvil», «Mi foto» ni «Retirarme»: esos ajustes solo salen con la sesión iniciada. Quien se apuntó con el enlace (sin cuenta) los sigue viendo en su móvil.

## v1.63.0 · 2026-11-02
- **Mis carreras** empieza por «Tus carreras en directo» (y «Carreras en las que te puedes apuntar»); después, tus carreras y subir una ruta.
- **«Cómo configurar mi móvil»**: dentro se elige primero Android o iPhone y solo se enseña lo de ese móvil (en el móvil se elige solo según el tuyo; en el ordenador se elige a mano).
- **Inicio**: la próxima carrera, también la de un invitado, sale arriba en la tarjeta grande («Próxima carrera»); la última carrera pasa a «Más carreras».

## v1.62.2 · 2026-11-02
- **Tu usuario es tu perfil**: con la sesión iniciada, «Entrar» pasa a ser tu usuario y al pulsarlo vas a Mis carreras (igual en Inicio, Carreras, Rutas y Pulseras).
- **Panel y Mis carreras** con la misma cabecera: sin el nombre del sitio y, en el ordenador, el menú a la izquierda.
- **Pie de página**: fuera el nombre del sitio. El pie de la página de la carrera ya no repite el lugar cuando ya va en el nombre.

## v1.62.1 · 2026-11-02
- **Cabecera**: la página de la carrera ya no pone el nombre del sitio arriba. En el ordenador, el menú (Inicio, Carreras, Rutas y relojes) va a la izquierda de la barra de arriba y a la derecha quedan el perfil, compartir y la ayuda; en el móvil, igual que antes.

## v1.62.0 · 2026-11-02
- **Fotos de los corredores en el directo**: cada uno puede subir su foto (opcional) desde «Tu móvil» en su carrera o desde Mis carreras. Se recorta cuadrada y se reduce a 256 px en su móvil, solo sale en esa carrera y la puede quitar cuando quiera.
- **Tira de caras arriba de la página del directo**: la foto de cada corredor (o su inicial), su nombre y su tiempo; vale para 2, 3 o más. Al tocar uno, el mapa va a él. En el mapa, su marcador lleva su foto.

## v1.61.1 · 2026-11-02
- **Cabecera**: fuera el nombre del sitio de arriba a la izquierda (sobraba). Con un invitado dentro sigue saliendo su usuario.

## v1.61.0 · 2026-11-02
- **Directo con varios corredores**: tocas a un corredor de la lista y el mapa va a él (marcador resaltado y su nombre); vuelves a tocarlo y se quita. La lista dice qué hace cada uno (km y tiempo) y, al llegar, se ordena por tiempo.
- **Inicio**: en una carrera terminada, cada corredor sale con su tiempo (antes solo el mejor).
- El nombre del marcador se lee bien (texto oscuro sobre fondo blanco).

## v1.60.1 · 2026-11-02
- **Inicio**: si hay una carrera en directo de un invitado, sale arriba con el título «En directo ahora», antes que la próxima carrera o los accesos; la del dueño sigue en su tarjeta grande.

## v1.60.0 · 2026-11-02
- **Arriba del todo sale quien ha entrado**: donde ponía el nombre del sitio, un invitado ve su usuario (en Inicio, Carreras, Rutas, Mis carreras…). El dueño sigue viendo el nombre del sitio.
- **Aviso al salir de una ruta**: si aún no tienes ninguna carrera en directo y sales sin haber llegado a «Correr en directo», te lo recuerda una vez y te lleva allí si quieres.

## v1.59.1 · 2026-11-02
- **Mis carreras**: la lista de tus rutas se llama «Tus carreras» (antes «Tus rutas»), como la página; su ayuda «?» y el texto de arriba también.

## v1.59.0 · 2026-11-02
- **Menú de saltos en cada ruta** (Mis carreras): en el móvil, una barra fija arriba con Datos · Avituallamientos · Subidas · Reloj · Publicar · Correr en directo; en el PC, una columna a la izquierda. Marca el paso que estás viendo y salta al pulsar, así «Correr en directo» ya no queda escondido al final.

## v1.58.2 · 2026-11-02
- **Mis carreras**: «Tus carreras en directo» sale siempre; si aún no hay ninguna, dice dónde se configura el móvil (paso 6 de una ruta) y que una carrera pasada no se repite.
- **Página de una ruta**: atajos arriba para saltar a «llevarla al reloj», «publicarla» y «correrla en directo».

## v1.58.1 · 2026-11-02
- **Panel**: la última pestaña se llama «Invitados» (antes «Rutas», que se confundía con la sección Rutas de la web) y el texto de Archivar dice «Carreras», como la página.
- **Mis carreras**: «Subir una ruta» sube justo debajo de «Tus rutas».
- El aviso de prueba del iPhone dice dónde sale el botón.

## v1.58.0 · 2026-11-02
- **Bajar el GPX desde Inicio y Carreras**: cada carrera terminada tiene su botón «Bajar el GPX» (tarjeta grande de Inicio, filas de «Más carreras» y de «Rutas para tu reloj», y página Carreras).
- **Las carreras terminadas no admiten a nadie**: si todos llegaron o se retiraron, ya no sale en «Carreras en las que te puedes apuntar», ni se puede entrar con el enlace.
- **Menos líos**: «Últimas rutas» pasa a «Rutas para tu reloj»; quitado el botón «GPX de la carrera», que no decía de cuál era.

## v1.57.0 · 2026-11-02
- **Aviso de prueba en el iPhone**: botón «Enviar un aviso de prueba» junto a los avisos de subidas. Sirve para que «Sígueme CC» aparezca en la app de la pulsera y dejarlo pasar.
- **«Retirarme»** de una carrera en directo (en Mis carreras y en la página del directo): dejas de salir en el mapa, tus puntos ya no cuentan y no recibes avisos; los demás siguen.
- **Carreras en las que te puedes apuntar**: en Mis carreras salen las carreras en directo de otros que aún no han acabado, con un botón «Apuntarme» (sin pedir el enlace).

## v1.56.0 · 2026-11-02
- **Avisos de subidas en el iPhone**: con la web instalada en la pantalla de inicio, el servidor ve en qué km vas (Traccar) y manda subida, cima y último km como notificación solo a tu móvil; la pulsera la repite. Solo con cobertura.
- **«¿Qué móvil llevas?»** al principio de la pestaña Móvil del panel: iPhone o Android y solo ves lo que te toca; se acuerda tu elección.
- Textos de ayuda, guías de pulsera y de la app explican qué hace cada móvil.

## v1.55.1 · 2026-11-02
- **Un «?» en cada apartado** del panel y de Mis carreras: dos líneas de qué hace y qué poner (de dónde sacar el GPX, qué es el directo, cómo subir el resultado del reloj o de Strava, qué avisos van solo con Android…).

## v1.55.0 · 2026-11-02
- **«Mis rutas» ahora es «Mis carreras»** (cabecera, título, botones, guías y panel).
- **La ruta pública ya no se recorta por defecto**: la distancia y el mapa son los reales («No ocultar»). El selector sigue para quien quiera ocultar su casa.
- **Panel: «Empezar a seguir ahora» a la vista**, como botón principal de la pestaña Carrera (estaba dentro de un desplegable cerrado, «No uso la app»). El enlace de iGPSPORT queda en un desplegable aparte.
- **La guía del panel ya no se abre sola** al entrar (tapaba la pantalla); sigue en «? Guía».

## v1.54.2 · 2026-11-02
- **Carreras en directo**: apuntarse dos veces a la misma con la misma cuenta ya no duplica al corredor.

## v1.54.1 · 2026-11-02
- **Mis rutas, ordenado para el directo**: la cabecera y los pasos 5 (publicar la ruta) y 6 (correrla en directo) dicen claro qué es cada cosa; el directo sale solo en la portada, sin publicar nada. La guía «? Ayuda» tiene un paso para el directo.

## v1.54.0 · 2026-11-02
- **Carreras en directo de varios corredores**: cualquiera con acceso (el dueño o un invitado) crea la carrera desde una de sus rutas (día y hora) en «Mis rutas» → «Correrla en directo»; los demás se apuntan con el enlace de invitación, sin cuenta.
  - Cada corredor tiene su identificador: «Configurar mi móvil» abre la app Sígueme CC (Android) o Traccar (iPhone) ya configurados, de un toque y sin QR.
  - Todo solo para cada uno: en marcha con su primer punto desde 1 h antes, el tiempo cuenta desde que empieza a correr (más rápido que 12 min/km) y la meta se da sola.
  - /d/<id>: el mapa con todos, sus km y sus tiempos, cada 10 s. Sale en la portada («Carreras en directo»); el dueño puede quitarla desde el panel (Rutas).
  - La app Android no cambia: baja el plan y manda la posición con su identificador de corredor.

## v1.53.7 · 2026-11-01
- **Lo que falló el 1/11 al usarlo de verdad**:
  - Mis rutas (invitados): la guía «Paso 1 de 5» se abría sola al entrar y tapaba justo la lista de rutas; el invitado no veía la suya ni cómo editarla. Ya no se abre sola: está en «? Ayuda».
  - Panel: el día de la carrera, el botón de arriba dice «Empezar a seguir ▶» y arranca de verdad (con confirmación); antes decía «Ir a empezar ▶» y solo cambiaba de pestaña.
  - La confirmación de empezar ya no habla de iGPSPORT: dice que la web seguirá el GPS del móvil (Traccar o la app).

## v1.53.6 · 2026-11-01
- **Con Traccar (iPhone) la carrera se pone en marcha sola**: el 1/11 llegaron 1.529 puntos del iPhone y la web siguió «Sin iniciar» toda la carrera (con Traccar no hay botón EMPEZAR en el móvil y nadie pulsó «Empezar a seguir» en el panel). Ahora, el día de la carrera, el primer punto desde 1 h antes de la salida la pone en marcha, con el crono desde la hora oficial.
- Una carrera que ya tiene resultado no sale como «próxima» en la portada.

## v1.53.5 · 2026-10-31
- **«Ver la carrera ▶» de la próxima carrera no abría nada**: llevaba a la portada, que hasta el día de la carrera es la misma página. Ahora abre la página de la carrera (mapa, perfil y salida) antes de su día.

## v1.53.4 · 2026-10-31
- **El panel decía «GPS del móvil: sin datos» aunque Traccar mandaba cada 10 s**: antes de la salida solo miraba un dato que se rellena con la carrera en marcha. Ahora dice que llega y que la web no lo enseña hasta la salida.
- «Ir a empezar ▶» baja hasta el botón «Empezar a seguir».

## v1.53.3 · 2026-10-31
- **Traccar en iPhone, de un escaneo**: la pestaña Móvil del panel trae un QR para Traccar Client (se escanea desde sus ajustes) con la dirección, el identificador y los ajustes buenos.
  - Arreglo: en iPhone, Traccar solo manda cada X segundos con la precisión «máxima»; con «alta» y la distancia en 0 descartaba cada posición («Location filtered»). El panel y la guía decían «precisión alta».

## v1.53.2 · 2026-10-31
- **La próxima carrera, en la portada, con el dibujo de su recorrido** (antes solo lo tenían las carreras archivadas).

## v1.53.1 · 2026-10-31
- **Segunda pasada de diseño en iPhone y PC**:
  - El resultado: con la carrera terminada ya no sale «Primera vez por aquí» (hablaba del directo y empujaba el mapa fuera de la pantalla); sigue a mano con el botón «?».
  - Relojes en el móvil: las tablas de modelos dicen «Ruta» y «Mapa», y el nombre del modelo cabe en una línea.

## v1.53.0 · 2026-10-31
- **Carreras y Rutas con ficha grande**, como la tarjeta de la portada: fecha y lugar (o autor), el nombre grande, las cifras (km, desnivel, tiempo o avituallamientos), los botones y el trazado; las rutas, además, con su perfil. En el PC ya no quedan vacías.
- **El mapa 3D de la carrera salía en negro en Safari (iPhone)**: se dibujaba mientras estaba fuera de la pantalla y, al bajar hasta él, Safari no lo enseñaba hasta que algo lo repintaba (solo se veían los marcadores). Ahora se repinta al entrar en pantalla y al volver a la pestaña.

## v1.52.2 · 2026-10-31
- **Lo que quedó del repaso de diseño**:
  - El resultado: el desnivel como en el resto de la web («2.394 m D+ de 2.629»).
  - En el PC, la columna de datos de la carrera avisa con un degradado de que sigue más abajo.
  - Mis rutas, con el mismo menú de pestañas que las demás páginas y todo alineado con sus tarjetas.

## v1.52.1 · 2026-10-31
- **Repaso de diseño en iPhone y PC**:
  - La página de una ruta: avituallamientos y subidas en una lista compacta (en el PC, una al lado de la otra) y alineadas con el mapa (tenían doble margen).
  - El perfil ya no amontona los kilómetros de los avituallamientos y, en el mapa, los que están muy juntos no se tapan: salen al acercar.
  - El desnivel, igual en todas partes («2.629 D+»); en Carreras, el de la ruta, como en la portada.
  - La página de la app, con el nombre del sitio y el menú como las demás, el texto de los relojes al día (enlaza a la guía) y la dirección sin partirse.
  - El resultado en el móvil: «Terminada en 11h 43m» en una línea y el botón debajo.

## v1.52.0 · 2026-10-30
- **Portada nueva («cartel»)**: «Sígueme CC» en grande y la carrera con sus cifras (km, desnivel y tiempo) y su trazado.
  - Al lado, Carreras, Rutas y Relojes, con lo que hay en cada una; debajo, más carreras y las últimas rutas.
  - En el PC ya no queda media pantalla vacía.
- **Relojes, una marca a la vez**: buscador, botones de marca y una sola ficha a todo el ancho.
  - Los modelos a la izquierda y los pasos (avisos, pasar la ruta, resultado) a la derecha.
  - El resumen de la marca, en su cabecera; fuera la tabla «de un vistazo», que repetía lo mismo.
  - Lo general (qué hace la web, tu móvil, si no llegan los avisos) va después. Sin JavaScript se ven todas las fichas.
- **Arreglo**: `/inicio.html`, `/pulseras.html` y `/ruta.html` enseñaban «{{SITIO}}» en vez del nombre; ahora llevan a su dirección buena.

## v1.51.1 · 2026-10-30
- **La página de la carrera, revisada en todos sus estados** (antes de salir, en directo, sin cobertura y resultado):
  - «Meta» ya no sale dos veces en Avituallamientos cuando el último avituallamiento es la propia meta.
  - Una sección sin nada que enseñar se esconde con su título (antes, en el resultado quedaba «Ritmo» solo).
  - Con la carrera terminada, el primer bloque se llama «Resultado», no «Ahora».
  - Los pasos del resultado con la misma forma que la lista en directo: nombre, debajo km y tiempo, y la hora a la derecha.

## v1.51.0 · 2026-10-30
- **Fuera la hoja antigua:** el panel deja de cargar `style.css` (la de la página de la carrera de antes) y se borran `style.css` y `cartel-directo.css`, que ya no usa ninguna página. Lo que el panel tomaba de ella (letra, `box-sizing`, márgenes) está en `cartel-panel.css`, con los controles del navegador en oscuro. Comparado pestaña a pestaña, en móvil y PC, antes y después.
- **Botones iguales en toda la web:** también en «Mis rutas» y el panel (esquinas de 8 px, Anton, principal lima y secundario con borde).
- **Guía de relojes, modelo a modelo:** en cada marca, una tabla con cada modelo y si lleva **ruta** y **mapa** (Sí · No · Sin confirmar), 66 modelos de 8 marcas sacados de las webs de soporte. Arriba, **«¿Sirve mi reloj?»**: escribes tu modelo y lo dice al momento (busca en esas mismas tablas; si no está, explica cómo comprobarlo en la app del reloj). Las tablas caben en un móvil de 320 px.

## v1.50.0 · 2026-10-30
- **Panel y «Mis rutas» con la misma hoja limpia que el resto de la web** (`cartel-panel.css` escrita de cero): cabecera igual que la pública (enlaces en gris, sin subrayar), explicaciones en gris (antes en verde oliva), esquinas de 8/10/14 px, botón principal lima y secundario con borde lima, y lo peligroso (borrar, parar) en rojo.
- **Capturas del repo al día** con todo el diseño nuevo: la página de la carrera (mapa limpio y datos de arriba abajo), la guía de relojes y el panel con «Perfil y avisos».

## v1.49.0 · 2026-10-30
- **Páginas públicas con una sola hoja escrita de cero** (`cartel.css`), con el mismo sistema que la página de la carrera: portada, carreras, rutas, la página de cada ruta, la guía y la de la app. Medido: 3 radios de esquina, 2 estilos de botón y 2 familias de letra en todas.
- **Guía de relojes rehecha:** qué hace la web con tu reloj (avisos, ruta, directo y resultado, y qué hace falta para cada cosa), una tabla por marca (avisos, ruta, mapa) y una ficha por marca con los modelos que sí y los que no, sacados de las webs de soporte de cada marca. Ahora también Polar, Suunto y Apple Watch. Donde depende del modelo pone «Algunos», no «Sí».
- «Cómo meter la ruta en el reloj» ya no se repite (y se contradice) en tres sitios: la página de la ruta y «Mis rutas» remiten a la ficha de cada marca. La portada deja la lista de marcas.
- Carreras sin «0 carreras con su recorrido…». Prueba de la guía al día (`pruebas/guias.py`).

## v1.48.0 · 2026-10-30
- **Página de la carrera rehecha:** una sola hoja de estilos (`directo.css`) en vez de dos que se pisaban capa sobre capa. El mapa, limpio: nada encima salvo la ruta y sus marcas; «Seguir» y «Ver en 2D/3D» debajo, con la leyenda (también salida y meta). Los datos de arriba abajo, sin hoja deslizable ni pestañas dentro de la página: **Ahora · Perfil · Avituallamientos · Ritmo**.
- **Avituallamientos con hora:** por cuáles ha pasado y a qué hora, y a qué hora se le espera en los siguientes y en meta.
- **Panel: «Perfil y avisos».** El perfil de la ruta con las subidas sombreadas y cada aviso marcado en su km; la lista de avisos siempre a la vista (cambiar el texto o quitarlo con ✕) y **avisos propios** en el km que quieras, que se conservan aunque se rehaga el plan.
- Medido: 0 solapes sobre el mapa (antes 4), 7 radios de esquina distintos (antes 10), una sola familia de letra para los botones.

## v1.47.2 · 2026-10-30
- **Rutas grabadas con saltos de GPS:** ya no inflan la distancia (un circuito de 20 km con 5 saltos medía 31 km y los avisos y los avituallamientos caían en el km equivocado). Se quitan los puntos que saltan lejos y vuelven.
- **Prueba nueva de carga de rutas** (`pruebas/rutas_gpx.py`): track normal, ruta de Komoot (`<rtept>`), sin espacio de nombres, con BOM, con saltos, sin altura, distancia oficial y ficheros malos (no XML, sin puntos, menos de 100 m, ENTITY, UTF-16).
- Capturas del repo con la campana de avisos.

## v1.47.1 · 2026-10-30
- **Campana de avisos, tres fallos arreglados:** en el iPhone el permiso se pide en el mismo toque (Safari no deja pedirlo después de una espera y podía no salir nunca); la suscripción espera a que el service worker de los avisos esté activo (recién registrado, el navegador la rechazaba); y en pantallas de 320 px los botones de la cabecera ya no se salen.
- Si la activación falla, el motivo queda en la consola del navegador.

## v1.47.0 · 2026-10-30
- **Avisos en el móvil de quien sigue la carrera:** campana en la cabecera de la página de la carrera; avisa de la salida, de cada avituallamiento y de la llegada a meta aunque la web esté cerrada (Web Push). En Android, en el navegador; en el iPhone, con la web instalada (Compartir → «Añadir a pantalla de inicio», iOS 16.4 o más). Sin ráfagas: si se juntan varios, solo el último.
- Solo envía la Pi con la IP flotante; el envío va con pywebpush en su propio entorno (~/sigueme-push) y el servidor sigue sin dependencias: sin ese entorno, la campana no sale. Suscripciones solo de servicios de avisos reales (Apple, Google, Mozilla, Microsoft), en un fichero oculto que no se sirve.
- Service worker propio para los avisos, aparte del de «sin cobertura»: apagar ese modo ya no borra las suscripciones.

## v1.46.1 · 2026-10-30
- **Repaso en el teléfono:** la barra del sistema (Android, Safari) sale oscura como la web, no lima; con la web instalada en el iPhone la cabecera del directo ya no queda debajo de la muesca; los chips de marcas de la portada del mismo tamaño que en las demás páginas.

## v1.46.0 · 2026-10-30
- **«Mis rutas» y el panel con el mismo diseño que la web:** cabecera oscura con la misma barra (adiós a la franja lima), enlaces en gris sin subrayar, el resumen de la carrera del panel en tarjeta oscura con el lima solo en la etiqueta y el botón, chips de marcas iguales y la guía de primera vez en tarjeta oscura con borde lima (antes, blanca).
- Capturas del repo al día.

## v1.45.0 · 2026-10-30
- **Un solo diseño en toda la web:** Carreras, Rutas y relojes, la guía de pulseras y la página de cada ruta dejan el bloque lima gigante y pasan al diseño oscuro de la portada y del directo (títulos, tarjetas, botones y chips iguales en todas).
- **Un solo menú:** «Inicio · Carreras · Rutas y relojes» arriba en todas las páginas, también en la página de cada carrera (cuenta como «Carreras»). Fuera los menús repetidos: «Inicio» en la cabecera del directo, enlaces del pie, «‹ Volver al inicio» y «‹ INICIO».
- Pie de la carrera sin el «·» colgando; hojas de estilo con versión nueva para que nadie vea la vieja de la caché.
- Capturas del repo al día.

## v1.44.2 · 2026-10-30
- **Guía de pulseras con las pestañas fijas** (Carrera · Carreras · Rutas y relojes), como el resto de páginas públicas. Auditoría en producción: sin enlaces rotos, todas las páginas y recursos en 200 y sin errores en el registro.

## v1.44.1 · 2026-10-30
- **Repaso del diseño nuevo:** el estado (sin cobertura, antes de salir, resultado) alineado con el título; el botón de la repetición visible (salía oscuro sobre oscuro); el aviso «antes de salir» sin bloque lima; el perfil de altitud ya no queda tapado por la hoja de datos; las cifras en la misma línea que las pestañas.
- **Capturas del repo al día** (`docs/capturas/`) con el diseño nuevo.

## v1.44.0 · 2026-10-30
- **Página en directo nueva («C»):** el mapa manda, a lo alto en el móvil y a la izquierda en el ordenador; los datos van en una hoja oscura con tres pestañas, **Resumen · Ritmo · Avituallamientos**, y el mapa se ve siempre (antes, la pestaña de datos lo tapaba). Cabecera oscura y compacta en vez de la franja lima.
- **Pestañas fijas en las páginas públicas:** Carrera · Carreras · Rutas y relojes, en la portada, en el índice de carreras y en Rutas y relojes.
- **Portada nueva:** la carrera (en directo, próxima o última) en una tarjeta grande con su botón; al lado en el ordenador, o debajo en el móvil, las últimas tres carreras y el acceso a Rutas y relojes con las marcas.
- Avisos (resultado y ayuda) sin bloques lima: fondo oscuro y el lima solo en el botón.

## v1.43.0 · 2026-10-30
- **Pantallas anchas alineadas:** en la página en directo y en la del resultado, el mapa, los datos, la ficha y la barra de la repetición usan el mismo margen que la cabecera (antes: mapa y datos en un bloque centrado de 1280 px y la barra de lado a lado, que en un monitor grande no parecían alineados).
- **«Mis rutas» alineada:** el logo, el título y el saludo van en la misma columna que las tarjetas.
- **Portada sin huecos:** debajo de la carrera, dos accesos claros, «Todas las carreras» (con cuántas hay) y «Rutas y relojes»; antes, con una sola carrera, quedaba todo vacío. El pie se queda en «Entrar (dueño e invitados)».

## v1.42.0 · 2026-10-30
- **Todo alineado:** un solo margen lateral en todas las páginas públicas (portada, rutas y relojes, carreras, guía de pulseras), el mismo que la página en directo: 16 px en el móvil y hasta 36 px en el ordenador. Antes se mezclaban 16, 18 y 22 px, y la guía de pulseras y «Llévala al reloj» iban en una columna centrada.

## v1.41.0 · 2026-10-29
- **Botón «?» de ayuda en la página en directo:** en la cabecera, junto a «Compartir». Vuelve a enseñar el aviso de «cómo leer esta página» cuando se quiera (antes salía una sola vez y no había forma de repetirlo).
- **Cabecera del móvil con sitio para todo:** el nombre «SÍGUEME CC» ya no se parte en dos líneas; «Mi ficha» enseña su texto solo desde 460 px de ancho (antes 380), y en pantallas estrechas queda solo la foto.

## v1.40.0 · 2026-10-29
- **Guía de primera vez y botón «? Ayuda» en «Mis rutas»** (el espacio de los invitados), como la del panel: la primera vez que entran se abre sola una visita de 5 pasos (bienvenida, subir el GPX, avituallamientos, llevársela al reloj y **su fecha de caducidad**, con lo que pasa al caducar), señalando cada cosa en pantalla. Se puede saltar o cerrar con Esc, no vuelve a salir sola y se repite con el botón «? Ayuda» de la cabecera.

## v1.39.1 · 2026-10-29
- **Capturas del repo con la portada nueva** (`docs/capturas/`): la portada con la carrera primero (ordenador y móvil), la página «Rutas y relojes» y el resto al día, con la carrera de ejemplo. Sin cambios de código.

## v1.39.0 · 2026-10-29
**La carrera primero.** Sígueme CC es una web de seguimiento; las rutas y los GPX son un extra y ya no ocupan la portada.
- **Portada (`/inicio`):** la carrera, con su estado («En directo», «Próxima carrera» o «Última carrera») y un botón grande («Ver en directo», «Ver la carrera» o «Ver el resultado»). Debajo, las carreras anteriores.
- **Nueva página «Rutas y relojes» (`/rutas`):** las rutas publicadas, los botones de marca (Xiaomi, Huawei, Amazfit, Garmin, Coros, Android, iPhone), el GPX de la carrera y la guía completa.
- **Menús más claros:** «Admin» sale del menú de las páginas públicas (queda como «Entrar», discreto, en el pie); el pie de la página en directo pasa de cuatro enlaces de rutas y relojes a uno, «Rutas y relojes».
- Los botones de «Rutas y relojes» y de la guía de pulseras se ven ahora sobre fondo oscuro (antes eran negros sobre negro).
- Pruebas actualizadas y nuevas para `/inicio` y `/rutas`.

## v1.38.1 · 2026-10-26
- **Capturas del repo al día** (`docs/capturas/`): el panel nuevo con barra lateral y resumen, la página en directo con la tarjeta de ritmo, el anillo del corredor y el rastro de cometa, la portada y las pantallas de ruta, todas con la carrera de ejemplo. Sin cambios de código.

## v1.38.0 · 2026-10-26
- **Cerrar sesión en el panel la cierra de verdad:** cada sesión lleva un identificador propio y «Cerrar sesión» lo revoca (en las dos Pis, por la réplica). Antes solo se borraba la cookie del navegador, y una cookie copiada seguía valiendo hasta 12 h. Las demás sesiones abiertas no se tocan, y las anteriores a esta versión siguen valiendo hasta caducar.
- **Solo la Pi titular recibe datos de carrera:** `/api/gps` y `/api/plan` contestan 503 en la Pi que no tiene la IP flotante (el móvil o Traccar guardan los puntos y reintentan, y los coge la titular), en vez de aceptarlos para que la réplica los borrara a los 20 s. Sin la IP flotante configurada, no cambia nada.
- Pruebas nuevas de ambas cosas.

## v1.37.0 · 2026-10-26
- **Ayuda de primera vez en la página en directo:** un aviso corto («esta página se actualiza sola; Datos y Ritmo tienen los números y la llegada prevista; Seguir lleva la cámara con el corredor») con botón «Entendido». Sale una sola vez en cada navegador.

## v1.36.0 · 2026-10-25
- **Pestañas en el móvil: Mapa · Datos · Ritmo.** Un control segmentado fino que se queda fijo arriba al bajar; menos scroll. En el PC sigue todo a la vez. Se recuerda la pestaña y el mapa recupera su tamaño al volver a él.
- **Cabecera con aire en el móvil:** un nombre de carrera largo en dos líneas, el estado, las cifras y la hora ya no van casi pegados.
- **Animaciones del mapa 3D** (todas respetan «movimiento reducido»):
  - **Vuelo de entrada:** al abrir una carrera en directo, la cámara recorre la ruta desde la salida hasta el corredor en unos 3 s y se queda siguiéndole. Si tocas el mapa, se corta.
  - **Rastro de cometa:** el último kilómetro recorrido brilla en la cabeza y se apaga hacia atrás, y un anillo late bajo la foto del corredor.
  - **Relieve vivo:** el relieve sube suave al abrir y las sombras del terreno siguen al sol de la hora real (de noche, casi sin sombras).
- **Miniapp para relojes Garmin (Connect IQ), EXPERIMENTAL** en `garmin/`: graba la actividad y manda posición y pulso a la web por el móvil, como la de Amazfit. **Sin compilar ni probar en un reloj real**; el servidor ya acepta su formato (probado). Instrucciones y limitaciones en `garmin/README.md`.
- La guía de Garmin lo menciona.

## v1.35.0 · 2026-10-25
- **Guías para todas las marcas y móviles**, con botones de marca (Xiaomi, Huawei, Amazfit, Garmin, Coros, Android, iPhone) arriba de la guía y en las pantallas de ruta (la pública y la de «Mis rutas»), que llevan directos a su tarjeta:
  - **Garmin** (nueva, separada de Coros): avisos desde Garmin Connect, importar la ruta como Curso en connect.garmin.com, por qué el LiveTrack de Garmin no vale para el directo (lo da el móvil) y cómo exportar el FIT original para el resultado.
  - **Coros** (tarjeta propia).
  - **Android**: instalar el APK de la última versión, configurar con el QR del panel y quitar el ahorro de batería.
  - **iPhone**: seguimiento en directo con Traccar Client y, dicho claramente, que todavía no hay avisos de subida ni de avituallamiento (no hay app para iPhone).
- La tarjeta de la marca elegida se resalta al llegar desde un botón.
- Nueva prueba `pruebas/guias.py`.

## v1.34.0 · 2026-10-25
- **Tarjeta de ritmo en la página en directo:**
  - **Ritmo medio** desde la salida («6:37 /km») y **llegada prevista** a la hora de meta, con un margen aproximado.
  - **Gráfico del ritmo de cada kilómetro** (los últimos 12): cuanto más alta la barra, más lento ese km; la última, resaltada. Con descripción para lectores de pantalla.
  - Sale solo cuando hay datos (desde el km 1) y se queda con la carrera terminada.
- **Servidor:** apunta a qué hora se cruza cada kilómetro (`km_t`, interpolada entre dos puntos GPS; no duplica con un lote reenviado) y lo publica en `/live.json`. Se borra al reiniciar o empezar otra carrera.
- Pruebas nuevas del cálculo de cruces por km.

## v1.33.0 · 2026-10-25
- **El resultado calcula el tiempo en movimiento, el desnivel, el pulso medio y la cadencia solo del tramo salida-meta.** Antes salían de toda la actividad grabada: con calentamiento, trayecto al coche o vuelta a casa en el fichero, la velocidad media y el D+ publicados no eran los de la carrera (en una prueba inventada, 6,7 km/h y 131 ppm en vez de 10,0 km/h y 160 ppm). Si el fichero es casi todo carrera (menos de un 5 % de más), se siguen usando los datos del reloj. Vale para FIT y GPX.
- **El historial no apunta dos veces el mismo punto GPS** cuando el móvil o el reloj reenvían un lote porque no les llegó la respuesta.
- Nueva prueba `pruebas/resultado_tramo.py`.

## v1.32.0 · 2026-10-25
App Android y CI tras la auditoría:
- **Un 403 de la red ya no bloquea el envío para siempre:** solo se considera «identificador no válido» (y pide volver a escanear) si el servidor lo dice; un 403 de un cortafuegos o de Cloudflare se reintenta a los 15 minutos, con su aviso propio.
- **Un lote que el servidor rechaza (400, 413, 422) ya no atasca la cola:** se descarta y se sigue con los de detrás.
- **La pantalla ya no lee el fichero de la cola cada 2 s:** solo lo cuenta cuando cambia de tamaño (con horas sin cobertura podía congelarse).
- **Enlace de configuración (`siguemecc://`):** solo vale con el dominio (sin ruta ni parámetros) y el aviso de confirmación enseña también el principio del identificador.
- **CI:** una etiqueta sin el secreto de firma falla en vez de publicar un APK firmado con la clave de depuración, que no actualiza a los ya instalados.

## v1.31.0 · 2026-10-25
Arreglos de cliente tras la auditoría:
- **Sin cobertura de verdad:** si el túnel o la Pi caen y devuelven un error 5xx, el service worker enseña la última copia guardada en vez de la página de error.
- **La ruta y el perfil se reintentan solos** (cada vez más espaciados) si fallan; antes, un fallo dejaba la web sin km hasta recargar. El resultado de la carrera tiene tiempo límite y ya no puede dejar la página congelada.
- **Movimiento reducido:** con esa opción del sistema, la cámara y la foto del corredor no se animan (antes solo algunos movimientos).
- **Portada:** un fallo de red ya no dice «todavía no hay rutas publicadas»; lo dice claro.
- **Ficha de una ruta:** sin WebGL el mapa se oculta en vez de quedar un recuadro vacío.
- **Botones táctiles de 44 px** (botones del mapa, pestañas del panel, avituallamientos) y marcas de avituallamiento con área pulsable más grande.
- **Panel:** la sesión caducada se detecta aunque el 403 no traiga JSON y también en Invitados; el sondeo no se solapa, tiene tiempo límite y se calla con la pestaña oculta; el foco del teclado no se pierde al repintar los pasos; la guía devuelve el foco al botón, no deja escapar el Tab y su marco sigue al scroll.
- **Reloj Amazfit:** un punto malformado o un envío colgado ya no bloquean las subidas para siempre, el móvil no duplica puntos si el reloj reenvía un lote, vale pegar el enlace de configuración también en el campo del identificador, se completa `https://` si falta, y el reloj no reescribe toda la cola en la memoria tras cada envío.

## v1.30.0 · 2026-10-25
Endurecimiento del servidor tras una auditoría completa:
- **Enlace de seguimiento (SSRF):** ya no se siguen las redirecciones, que podían llevar al servidor a pedir páginas de la red de casa.
- **Freno a la fuerza bruta:** un /64 de IPv6 cuenta como una sola persona y la tabla de intentos no puede crecer sin fin.
- **GPS:** los números infinitos o NaN ya no dejan `live.json` inválido para el navegador, un entero enorme no tumba el hilo, y adivinar el identificador de `/api/gps` tiene freno (30 malos por minuto).
- **`live.json` corrupto** (bytes nulos tras un apagón, `null`, una lista): se trata como vacío en vez de tumbar la web y todas las escrituras.
- **Invitados:** si la lista de usuarios no se puede leer, ya no se purga ni se crea nada (antes se podían borrar las rutas de todos).
- **GPX del resultado:** misma defensa que el de la ruta (sin DOCTYPE/ENTITY ni UTF-16).
- **Clave GPS:** se escribe de forma atómica y con permisos 0600; los temporales fallidos se borran.
- **Peticiones raras:** una línea de petición rota o una ruta con byte nulo ya no dejan trazas.
- Nueva prueba `pruebas/endurecimiento.py` con cada una de estas defensas.

## v1.29.0 · 2026-10-24
- **Textos de ayuda del panel más cortos:** las explicaciones de Carrera, Móvil (app, pulsera, Traccar y
  Amazfit), Preparar (ruta, reloj, avisos), Resultado, Archivar y Rutas dicen lo mismo con menos palabras:
  una idea por frase y el paso concreto primero.

## v1.28.0 · 2026-10-24
- **Guía de primera vez en el panel:** al entrar por primera vez se abre sola una visita de 5 pasos
  (bienvenida, resumen, los 5 pasos, «qué toca ahora» y listo), señalando cada cosa en pantalla. Se puede
  saltar o cerrar con Esc, no vuelve a salir sola y se repite con el botón «? Guía» de la cabecera.

## v1.27.0 · 2026-10-24
- **Panel de administración nuevo:**
  - Cabecera fina (antes, un «ADMIN» gigante que ocupaba un tercio de la pantalla).
  - En el PC, los cinco pasos van en una barra lateral que se queda fija; en el móvil siguen arriba, en pestañas.
  - Arriba del todo, el resumen de la carrera: estado, nombre, fecha, hora y km, un botón grande («Ir a empezar»,
    «Ver el directo» o «Subir el resultado» según toque) y cuatro cifras: listo, móvil, avisos a la pulsera y ruta.

## v1.26.0 · 2026-10-24
- **Seguimiento automático:** al abrir una carrera en directo la cámara ya va con el corredor
  (zoom cercano); si arrastras o haces zoom en el mapa, deja de seguir y respeta tu vista.
- **Botones del mapa con texto:** «Seguir» / «Siguiendo» (el icono late mientras sigue) y
  «Vista 2D» / «Vista 3D», en vez de un icono suelto y un «2D» críptico.

## v1.25.1 · 2026-10-24
- **Seguimiento más fluido:** con 🎯 la cámara va pegada al corredor en cada fotograma (antes, un
  movimiento por segundo que se reiniciaba a mitad y daba tirones); la foto se mueve a ~30 fps.
- **La portada no repite la carrera:** si una ruta publicada es la misma que una carrera
  archivada (mismo nombre y distancia), solo sale la carrera.

## v1.25.0 · 2026-10-24
- **Cabecera compacta** en la página en directo: ocupa mucho menos alto y deja el mapa a la vista.
- **Animaciones con sentido:** los números se resaltan un momento cuando cambian.
- **Cortes y reconexión:** aviso «Sin conexión · último dato hace N min · reintentando…» y, al volver la red, «Conexión recuperada ✓», que se va solo.
- **GPX de la ruta público** (`/ruta-carrera.gpx`, también de carreras archivadas) para cargarlo en cualquier reloj.
- **Guía «Pulseras y relojes»** (`/pulseras`): Xiaomi, Huawei, Amazfit y el resto.
- **Sincronizar sin teclear claves:** el panel copia un enlace de configuración y la miniapp de Amazfit lo acepta pegado.
- Las pruebas usan puertos libres.

## v1.24.0 · 2026-10-24
- **La página en directo, más clara:**
  - **Lo importante, donde se ve:** la frase de estado («Sin cobertura desde las
    11:57, en el km 9,0. A su ritmo estará ahora hacia el km 12 (la marca
    transparente del mapa)») pasa de debajo del mapa, fuera de pantalla en el
    móvil, a la cabecera, junto al estado.
  - **El botón de la ficha dice «Mi ficha»** también en el móvil (antes, un círculo
    sin texto) cuando cabe (desde 380 px de ancho).
  - **El perfil de altura lleva escala:** «Altura 900–1020 m · ruta 21,1 km».
  - **Los números, iguales en todas partes:** 21,1 km (antes «21,10» arriba y
    «21,1» en el resto) y 103,36 si hace falta; «tiempo de carrera» en vez de
    «tiempo».
  - **Antes de salir**, dice que la página se actualiza sola.
- **Mis rutas:** el texto de entrada separa lo del invitado (su acceso caduca y, pasada
  la fecha, se borra todo lo suyo) de lo del dueño; ya dentro, el invitado ve esa
  misma advertencia; y el botón de «elegir fichero» tiene el diseño de la web, en
  Mis rutas y en el panel (antes, el gris del navegador).
- Capturas del repo al día (página en directo, datos de la carrera con la casilla
  nueva y guía).

## v1.23.0 · 2026-10-23
- **La web en directo con cortes de cobertura:**
  - **El último dato se guarda en el móvil de quien mira** (siempre activo): si abre
    la web sin red, ve el último estado en vez de una pantalla vacía, y el aviso
    dice cuánto hace: «Sin conexión · último dato hace 12 min · reintentando…». Tras
    mucho rato sin red, la web pregunta menos (cada 15 s) para gastar menos batería.
  - **«Web que se abre sin cobertura» (experimental, casilla en Datos de la
    carrera; desactivada por defecto):** un service worker guarda la página, la
    ruta, el perfil y las teselas del mapa que ya se vieron, y la web se abre aunque
    no haya red. Probado en un navegador real: abrir, cortar la red, recargar, volve
    la red, y que una versión nueva del código llegue aunque lo tenga todo guardado
    (el fallo de las tres versiones antiguas). Lo vivo (`live.json`, `/api/`) nunca se
    guarda. Desactivada, la web funciona como siempre: sin service worker y
    desinstalando el que hubiera quedado de versiones antiguas.

## v1.22.0 · 2026-10-23
- **Xiaomi, Huawei y Amazfit:**
  - **Resultado desde un GPX:** además del FIT, el panel acepta el GPX que
    exportan Xiaomi Mi Fitness (Smart Band 8 Pro y otras), Huawei Health, Zepp o
    Strava, si trae la hora de cada punto: tiempo oficial, pasos por avituallamiento,
    pulso medio, desnivel y repetición (prueba nueva).
  - **Consejos por marca en la app:** la guía de «activar Sígueme CC en la pulsera»
    añade lo propio de Mi Fitness, Huawei Health y Zepp, y lo que hay que toca
    en móviles Xiaomi (HyperOS/MIUI) y Huawei/Honor, que cierran las apps en
    segundo plano.
  - **Ruta en el reloj:** las páginas de cada ruta explican cómo importarla en
    Amazfit con Zepp (GTR 4, GTS 4, Balance…) y avisan de que las Xiaomi Smart
    Band no importan rutas (se usan los avisos de la app).
- **Distancia oficial:** si cambias los km en el panel después de subir el GPX, el
  perfil y la ruta se reescalan y el plan de avisos se rehace; antes los avisos
  de la app y los km de la web quedaban en dos escalas y se desplazaban unos metros.
- **EMPEZAR sin cobertura y sin hora oficial:** el crono cuenta desde que se pulsó
  EMPEZAR, no desde que vuelve la cobertura (la app manda la hora; solo se acepta
  si es de las últimas 6 h).
- **Km en rutas con pocos puntos:** la app recibe la ruta con un punto como mucho
  cada 100 m. Con un GPX de ruta (pocos puntos) o una ruta de más de 300 km
  reducida a 1800 puntos, a mitad de tramo decía «fuera de la ruta» y el km
  avanzaba a saltos.

## v1.21.0 · 2026-10-23
- **Privacidad:** sin EMPEZAR (un día de prueba, o con el móvil en casa) la web
  ya no publica tu posición, y 15 min después de meta deja de moverse. Antes se
  veía en el mapa aunque el servidor dijera «otro día: la web no cambia».
- **Meta falsa en la salida:** con EMPEZAR en casa, los km hasta la salida se
  sumaban; en un recorrido circular superaban los mínimos y la web daba «En meta
  · 0h 00m» nada más salir. Lo de antes de la salida ya no suma (prueba nueva).
- **Directo:** en una ida y vuelta el km de la web iba hacia atrás toda la vuelta;
  un salto imposible del GPS ya no se publica como posición; el km hecho se
  guarda para quien abre la web a mitad de carrera; un GPX sin altura ya no
  rompe la animación ni la repetición.
- **App:** tras meta el seguimiento se para a los 15 min aunque ya no estés sobre
  la ruta (camino del coche); una línea cortada de la cola ya no estropea la
  siguiente.
- **Panel:** bloqueado por intentos o servidor sin clave ya no se anuncian como
  «usuario o clave incorrectos».
- **Reloj Amazfit:** vale con escribir el dominio (se completa con `/api/gps`; antes
  no llegaba ningún punto), la cola se guarda tras cada envío (sin reenvíos
  repetidos) y colores del diseño cartel.

## v1.20.5 · 2026-10-23
- La plantilla del servicio (`despliegue/sigueme.service`) también deja `/home` de
  solo lectura salvo la carpeta del servidor: `ProtectSystem=strict` no cubre
  `/home`, y sin `ProtectHome=read-only` el servidor aún podía escribir, po
  ejemplo, en `~/.ssh`. Comprobado al encerrar el servicio de verdad en las dos Pis.

## v1.20.4 · 2026-10-23
- **Invitados:**
  - La purga automática de lo caducado usaba otra copia del módulo de invitados,
    con su propio cerrojo: podía pisar una renovación, borrar la carpeta de un
    invitado recién creado o dejar el índice de rutas públicas desfasado.
  - Con «Código nuevo», o al borrar un invitado y crear otro con el mismo nombre,
    las sesiones abiertas seguían valiendo hasta 12 h (la nueva cuenta quedaba
    abierta al anterior). Ahora dejan de valer al momento (prueba nueva).
  - Publicar con un valor raro de «ocultar» mandaba 0 m y la ruta salía entera:
    ahora 300 m. Un GPX vacío lo dice; un acceso sin caducidad ya no pone
    «hasta el 31/12/2099»; `ocultar_m` infinito ya no deja la petición colgada.
- **Portada:** con una carrera ya pasada y sin archivar, `/` saltaba al resultado
  de la carrera anterior; ahora enseña esa carrera. La distancia de cada carrera,
  igual en la portada y en `/carreras/` aunque falte en su `carrera.json`.
- **App, pestaña Rutas:** sin cobertura avisa y deja reintentar (antes abría el
  navegador); el doble toque ya no baja dos copias; un fallo a medias no deja un
  GPX vacío en Descargas; abrir otra ruta deprisa ya no pinta la anterior.

## v1.20.3 · 2026-10-22
- **Seguridad:** un JSON anidado a propósito (miles de niveles de `[[[[`) dejaba
  la petición sin respuesta, también en `/api/gps` sin autenticar: ahora se
  contesta como cualquier JSON malo (prueba nueva en `pruebas/servidor.py`).
- **Servicio encerrado** (`despliegue/sigueme.service`): solo escribe en su
  carpeta, sin privilegios nuevos, `/tmp` propio y el sistema de solo lectura.
- **CI:** acciones de GitHub fijadas por commit (una etiqueta se puede mover) y
  sin guardar las credenciales del checkout.
- Revisado frente a php2shell (CVE-2026-109618 y CVE-2026-109619): el proyecto no
  usa PHP; no le afecta.

## v1.20.2 · 2026-10-22
- **App Android al día:** Android Gradle Plugin 9.4.1 y Kotlin 2.4.21 (las dos
  PR de Dependabot, juntas: por separado no compilan). Con AGP 9 Kotlin va
  dentro del plugin de Android y el CI compila con la última versión de Gradle.
  Probado en el emulador (avisos sin cobertura y carrera completa).
- La misma distancia de cada carrera en la portada y en `/carreras/` (la oficial;
  la recorrida sale en su resultado). En la página en directo, el enlace de
  arriba se llama «Inicio», como en el resto.

## v1.20.1 · 2026-10-21
- **Índice de carreras (`/carreras/`) y página de la app (la del código QR) con el
  diseño cartel**, la misma cabecera que el resto (nombre del sitio, Inicio, Admin).
- **Arreglos:** el índice decía «Carrera en directo ahora» con una carrera solo
  preparada para otro día; ahora solo cuando de verdad está en marcha. En la
  portada, las carreras salen con el dibujo de su recorrido, el tiempo como en el
  resto de la web («2h 32m») y, en el móvil, se ve el tiempo en vez de los km. La
  fecha del índice, como en la portada («16 may 2027»). La página de la app ya no
  habla de «Listo para salir / Arreglar» (pantalla vieja de la app) y nombra
  Huawei Health.

## v1.20.0 · 2026-10-20
- **La página de la carrera en directo, con el diseño cartel:** franja lima con el
  nombre de la carrera en letra condensada, cifras grandes, estado (en directo,
  sin cobertura, resultado) y el mismo aspecto para las carreras archivadas y su
  resultado. El nombre del sitio sale del dominio, como en el resto de páginas.
- **La app Android, con el mismo diseño:** cabecera lima, botones y títulos en
  letra condensada, colores lima y negro, esquinas rectas. La pantalla de la
  carrera sigue enseñando el botón de empezar sin bajar.
- **Icono nuevo** (app, web, pantalla de inicio del móvil y vista previa al
  compartir): chincheta negra con «CC» sobre lima.
- **Revisión de diseño:** el acento de «Sígueme» ya no pisa la línea de arriba en
  el titular de la portada, los desplegables enseñan un «+», las casillas del
  panel salen en lima y la página en directo ya no enseña «admin» ni la versión.
- **Capturas del repo regeneradas** (portada, panel, guía paso a paso, rutas,
  app) con una carrera inventada.
- Banco del emulador: toca los botones sin distinguir mayúsculas y baja la
  pantalla si el botón no se ve.

## v1.19.1 · 2026-10-19
- **Al caducar un acceso se borra todo, y a tiempo:** el día siguiente a la fecha
  de caducidad desaparecen el usuario, sus rutas y las que había publicado (antes
  esperaba siete días y solo se limpiaba cuando alguien entraba). Ahora el servido
  lo revisa solo cada 6 horas.

## v1.19.0 · 2026-10-19
- **Una sola cabecera en todas las páginas** y el mismo diseño cartel (lima, negro,
  letra condensada) en la portada, la página de cada ruta, «Mis rutas» y el panel.
  Botón **Inicio** siempre a mano y un único botón **Admin**: al dueño lo lleva al
  panel (que incluye «Mis rutas»), al invitado a su espacio, donde administra sus rutas.
- **El titular lleva el nombre del dominio** (p. ej. «RUTAS ODEGAARD12»), en la web
  y en la app. Quitado el crédito de la tipografía de las pantallas.
- **El dueño entra directo a «Mis rutas»**, sin cuenta de invitado: vale la sesión
  del panel o su usuario y clave del panel. Sus rutas no caducan.
- **Arreglos:** el nombre de la ruta es el título de su página; pruebas del flujo
  del dueño.

## v1.18.1 · 2026-10-19
- El mensaje de la portada cuando no hay rutas nombra el botón «Mis rutas».

## v1.18.0 · 2026-10-19
- **Portada de rutas** (estilo cartel: lima, negro y letra condensada): es la web
  en `/` cuando no hay una carrera para hoy, y siempre en `/inicio`. Enseña las
  rutas publicadas, las carreras archivadas y, si la hay, la próxima carrera;
  arriba, «Mis rutas» (invitados) y «Admin». Antes redirigía al último resultado.
- **Cada ruta, su página** (`/r/…`): titular, cifras, mapa de satélite con la
  ruta, perfil de altura, avituallamientos, subidas, **Descargar GPX para el
  reloj** y Compartir. Sale con su vista previa al compartir el enlace.
- **Los invitados publican.** Cada ruta es privada hasta que su dueño la publica.
  Lo público va **recortado** (por defecto sin los primeros y últimos 300 m, donde
  suele estar su casa; se puede elegir 0, 500 m o 1 km), con la firma que quiera, y
  deja de verse en cuanto caduca su acceso. En la pestaña nueva **Rutas** del panel
  ves todo lo publicado y lo quitas o borras; también hay cuentas sin caducidad
  (la tuya). El espacio del invitado pasa a `/mis-rutas.html` (el nombre viejo
  redirige).
- **App Android:** pestañas **Rutas | Carrera**. Rutas es la misma portada
  (lista, pantalla de cada ruta con su perfil) y **guarda el GPX en Descargas**
  (Android 10 o más) con «Abrir con…» y «Compartir». Sin cobertura enseña las
  últimas rutas que bajó. Con el seguimiento en marcha, siempre la carrera.
- **Arreglos:** Huawei Health no se detectaba en Android 11 o más (faltaba en el
  manifiesto, error de la v1.16.0); la app solo intentaba bajar el plan al abrirse,
  y sin cobertura en ese momento no volvía a probar: ahora reintenta cada 10 s.
- El banco del emulador publica una ruta y comprueba que la app la muestra, la
  abre y guarda su GPX. Tipografía Anton (SIL OFL) en `fonts/`.

## v1.17.0 · 2026-10-19
- **Invitados:** un amigo prepara **sus** rutas y se las lleva al reloj, sin ver
  nada de tu carrera ni de tu panel. En el panel (pestaña Resultado →
  Invitados) creas un usuario con un código que caduca (30 días por defecto;
  se renueva con un botón, se cambia el código o se quita). Él entra en
  `/rutas.html` desde cualquier móvil, iPhone incluido: sube un GPX, pone sus
  avituallamientos, ve el perfil y las subidas y descarga el GPX para el reloj.
- **Datos de los invitados:** del GPX que suben no se guarda el original, solo
  la ruta simplificada y su perfil; en un sitio que el servidor nunca sirve.
  El código solo se ve al crearlo (en disco queda su hash). Sus datos se
  borran 7 días después de caducar. Máximo 20 invitados y 5 rutas cada uno.
- **Seguridad:** sesión propia (cookie `inv`, firmada con otra clave) que no
  vale en el panel ni al revés; un invitado no ve ni toca las rutas de otro;
  freno a la fuerza bruta; GPX de hasta 8 MB, uno a la vez; la página no sale
  en buscadores.
- Prueba nueva `pruebas/invitados.py` (aislamiento, caducidad, límites,
  ficheros no públicos) y el paso en el flujo de pruebas.

## v1.16.0 · 2026-10-19
- **La ruta en el reloj:** en la tarjeta «Ruta (GPX)» del panel, el botón
  **Descargar GPX para el reloj**. Lleva la altitud y, como puntos de control,
  los avituallamientos y el principio y la cima de cada subida. Se importa en
  Huawei Health (Yo → Mi ruta → Importar ruta → Enviar al reloj), Zepp, Garmin
  o Coros. También desde la consola: `python herramientas/gpx_reloj.py`. Solo
  con sesión del panel. Importación probada solo hasta el fichero: falta
  comprobarla en un reloj Huawei real (Watch Fit 4).
- **Huawei Health** como app de la pulsera en la app Android: la reconoce, la
  guía de «Activar Sígueme CC» y el aviso de «falta la app» la incluyen y
  ofrece instalarla.
- El panel y la guía lo explican; prueba nueva del servidor (sesión, puntos de
  control, altitud en cada punto).

## v1.15.1 · 2026-10-19
- Capturas nuevas: la app con el **siguiente paso**, y el panel en el
  ordenador con las pestañas a lo ancho; las de la guía («Preparar la
  carrera», datos, ruta, avituallamientos y avisos) con el diseño de ahora, y
  una nueva de la tarjeta «Que los avisos lleguen a la pulsera».
- README y guía con los nombres de las pestañas actuales (Preparar, Móvil,
  Carrera y Resultado) y los títulos sin numerar. Sin cambios de código.

## v1.15.0 · 2026-10-19
- **La app te lleva de la mano:** arriba sale el **siguiente paso** («Paso 6
  de 7: instala la app de tu pulsera») con un solo botón verde, hasta «Todo
  listo». «Empezar seguimiento» se queda en gris mientras falten pasos. La
  lista de abajo («Comprobaciones») sigue ahí y cada fila lleva a su sitio.
- **La pulsera, lo que más falla:** Mi Fitness y Zepp traen Sígueme CC
  **desactivada** por defecto. El aviso de prueba ahora es un aviso real
  («Prueba: subida larga en 300 m»), y al volver a la app pregunta «¿Te llegó
  a la pulsera?»; si no, explica paso a paso cómo activarla y abre Mi Fitness.
- **Mensajes con el diseño de la app** (no los del sistema), con título,
  texto claro y botones grandes; «Cómo funciona» en tres líneas.
- Transiciones: la pantalla entra por partes, los botones responden al
  pulsarlos y los cambios se animan; respeta «reducir movimiento».
- **Panel en el PC a lo ancho:** las pestañas son los pasos (1 Preparar, 2
  Móvil, 3 Carrera, 4 Resultado) con su estado y una marca al completarse, y
  el contenido va en dos columnas. Explicaciones en pasos cortos, «Siguiente»
  al final de cada pestaña, una tarjeta nueva para la pulsera y lo de
  iGPSPORT plegado. Al abrir con cosas pendientes, va directo a Preparar.
- App: los botones crecen con la letra grande del móvil. Arreglos: sin cierre
  si el móvil no tiene la pantalla de ahorro de batería y sin ventana colgada
  al girar con un mensaje abierto.
- El banco del emulador guarda el registro de Android cuando una prueba falla.

## v1.14.0 · 2026-10-19
- **El panel guía la preparación de la carrera:** «Preparar la carrera»
  enseña cuántos pasos hay listos («4 de 7 listos»), dice cuál es el
  **siguiente paso** con un botón que te lleva a su sitio (cambia de pestaña,
  baja hasta la sección y la resalta), y cada fila de la lista es pulsable.
  Si falta la ruta, el siguiente paso es subir el GPX; si ya está todo, dice
  «Todo listo. El día de la carrera, abre la app y pulsa Empezar seguimiento».
- La pestaña **Hoy** avisa de lo que falta preparar mientras no haya una
  carrera en marcha.
- Prueba nueva (`pruebas/panel.py`, con Playwright): comprueba los tres
  estados y que el botón lleva a la pestaña y la sección correctas.

## v1.13.10 · 2026-10-19
- **Enlace de seguimiento validado:** el servidor solo usa la vía de iGPSPORT
  si el servidor del enlace es de verdad iGPSPORT (no si el texto lo
  contiene), y cualquier otro enlace solo puede ser http(s) a una dirección
  pública: ni `file://` ni direcciones de la red de casa.
- **Un «NaN» en la respuesta de iGPSPORT (o desde el panel) ya no congela la
  web:** se descarta en vez de escribirse en el live.json, que el navegador
  no aceptaba.
- **«Simular» sin ruta subida** deja un error claro («falta la ruta») en vez
  de una carrera fantasma en marcha que bloqueaba el panel.
- **Foto del corredor:** solo PNG de hasta 1024×1024 (el panel la recorta a
  256); una imagen que declaraba un tamaño enorme obligaba a cada navegador a
  descodificarla.
- **Web:** sin cobertura cerca del final, la hora prevista de meta ya no se
  queda en el pasado.
- Pruebas nuevas para la foto, la simulación sin ruta y el NaN.

## v1.13.9 · 2026-10-19
- **Réplica entre las dos Pis (`despliegue/replicar.sh`):** si la IP flotante
  cambiaba de Pi justo cuando empezaba una copia, la copia llegaba después y
  machacaba los datos nuevos del titular (y con `--delete`, una carrera recién
  archivada). Ahora la Pi de destino se niega si es ella la que tiene la IP.
  Probado: sin la protección la copia entra; con ella, se rechaza.
- Un corte de red a mitad de una copia ya no la deja colgada horas sin
  avisar: `rsync --timeout=30`, ssh con `ServerAlive` y `TimeoutStartSec` en
  el servicio.

## v1.13.8 · 2026-10-18
- **Idas y vueltas por el mismo camino:** si el GPS se perdía unos minutos
  cerca del giro y volvía ya en la vuelta, la app se situaba en el mismo sitio
  de la ida y el km iba hacia atrás el resto de la carrera, sin avisos de la
  vuelta. Ahora busca primero hacia delante y solo retrocede (0,5 km) si no
  encuentra nada. Con su prueba.
- Entre 975 y 999 m la distancia salía «en 1000m»; ahora «en 1,0km».
- **Reloj Amazfit:** con la cola llena (más de ~4 h sin móvil o sin red), los
  puntos que llegaban mientras se enviaba un lote hacían borrar, al
  confirmarse el envío, puntos que no se habían mandado (en el reloj y en el
  lado del móvil). Ahora se quita exactamente lo enviado.

## v1.13.7 · 2026-10-18
- **Dependencias al día** (las PRs de Dependabot, probadas con el emulador y
  la carrera de prueba): actions/checkout 7, actions/setup-java 6,
  gradle/actions 6, actions/upload-artifact 7 y org.json 20260814 (solo para
  las pruebas). El salto a Android Gradle Plugin 9 y Kotlin 2.4 queda aparte:
  son cambios mayores y piden su propia prueba.
- **CI también en las PRs:** pruebas y APK de depuración, para que las
  próximas de Dependabot lleguen ya probadas.
- La guía y el README al día con la app: busca sola Zepp, Mi Fitness o Zepp
  Life, el aviso de prueba llega a los 5 s y el plan se pone al día solo.

## v1.13.6 · 2026-10-18
- **La app con el mismo criterio de diseño que la web:** el estado en frase
  normal («Siguiendo», «Parado») y «Listo para salir» como título, no en
  mayúsculas pequeñas espaciadas; las tarjetas y los botones sin borde fino
  (se separan por tono); el km en grande (76 sp); «Parar seguimiento» como
  botón relleno en rojo apagado en vez de una caja con borde; sin emojis y
  nada de texto por debajo de 14 sp.
- Banco de pruebas del emulador: cierra los avisos del propio sistema
  («Pixel Launcher no responde») que a veces tapaban la app.

## v1.13.5 · 2026-10-18
- **Las pruebas, en el repo y en cada cambio:** `pruebas/` (lector de GPX,
  panel y seguridad del servidor, ensayo de una carrera entera, carga con 60
  espectadores y la web en un móvil lento) y un flujo de GitHub Actions que
  las corre en cada cambio. Usan un GPX inventado, nunca una ruta real.
- **Índice de carreras nuevo:** título grande y cada carrera con el dibujo de
  su propio recorrido, su tiempo destacado y una entrada suave de las filas.
- **Arreglado:** un `carrera.json` archivado que no fuera un objeto (`null`,
  una lista, una fecha numérica) tumbaba el índice y también la portada
  cuando no hay carrera en marcha. Con su prueba.
- **Página de instalación:** en iPhone o en el PC el botón principal era un
  enlace que solo entiende Chrome en Android; ahora allí explica que la app
  es para Android y enseña el identificador para usarlo en Traccar Client.

## v1.13.4 · 2026-10-18
- **Panel revisado con el mismo inspector** (de 10 fallos a 0): los títulos
  sin numeración («Datos de la carrera», no «1 · Datos…»; el orden ya lo da
  la página), la píldora de estado en frase normal, las tarjetas y botones
  sin borde fino (se separan por tono), el botón de elegir el GPX con la piel
  del panel, sin halo degradado en el fondo y sin ✓/⚠ en los mensajes.
- **Pantalla de resultado:** el titular «Terminada en…» bastante más grande
  (es lo primero que se mira), la cabecera dice «21,1 km de 21,10» en vez de
  «(prev. 21,10)» y, si el FIT no trae parciales, ya no sale el título «Paso
  por los avituallamientos» con nada debajo.
- App y panel hablan ya de Zepp o Mi Fitness (no solo Mi Fitness) y de la
  pestaña Móvil.

## v1.13.3 · 2026-10-17
- **Revisión de diseño con un inspector en navegador real** (tasteskill): de
  28 fallos a 0 en el código y de 6 a 3 en la página (los 3 que quedan son de
  una web de presentación, no de una pantalla de seguimiento: fotos, vídeo y
  tamaño de párrafo).
- Fuera los adornos sin función: el halo verde del fondo, el degradado de la
  barra de progreso, el desenfoque de las casillas, las rayas finas y los
  bordes de 1 px (las superficies se separan por tono), la sombra del dorsal
  y el resplandor de la foto del corredor.
- Sin emojis en la interfaz: meta «M» y asistencia «T» en las chinchetas,
  «pulso» en vez de ♥ y textos sin 🏁/📡.
- **Más legible:** nada por debajo de 13 px (leyenda, datos de la ruta,
  créditos), la pendiente aclarada (las bajadas, azul oscuro sobre negro, se
  leían a 2,2:1) y los créditos a un ancho de lectura.
- Se mantiene lo que flota sobre el mapa (sombras de chinchetas, botones y
  el velo del perfil) y la escala de color de la pendiente, que es un dato.

## v1.13.2 · 2026-10-17
- **Diseño más limpio en la web:** las cifras se separan por tono de fondo y
  no por bordes finos; las etiquetas y títulos van en frase normal, no en
  mayúsculas pequeñas espaciadas; las cifras son más grandes y, en el PC, el
  tiempo ocupa su propia fila (la columna de datos quedaba medio vacía). Antes
  de la salida, la hora sale en grande: «Sale a las 10:00 · sábado 17/10».
- **Servidor:** quien cierra la pestaña a mitad de una respuesta ya no deja
  un error en el registro (tapaba los errores de verdad).
- **Repositorio más seguro:** escaneo de secretos con bloqueo al subir,
  alertas y arreglos automáticos de Dependabot (también para las Actions y
  Gradle), la rama principal sin «force push» ni borrado, las Actions con
  permisos de solo lectura salvo el paso que publica la APK, y `SECURITY.md`
  con cómo avisar de un fallo en privado.

## v1.13.1 · 2026-10-17
- **Banco de pruebas con el servidor real:** en cada cambio de la app, el
  emulador corre una carrera de 3 km contra el servidor de verdad: baja el plan
  solo al abrirse, EMPEZAR pone en marcha la web, la mitad del recorrido va en
  modo avión y, al volver la red, la cola se vacía, la web da la meta y sale el
  aviso del avituallamiento (`android/prueba/carrera.sh`). La versión de
  pruebas habla por http con el servidor del banco; la APK publicada no.
- **App sin cobertura:** la cola de posiciones se lee una vez y se limpia de
  golpe (antes, tras horas sin red, se reescribía entera por cada lote y podía
  congelar la pantalla); sin red, la espera entre intentos crece de 20 s a
  5 min (batería y radio) y, en cuanto Android avisa de que vuelve la
  cobertura, la cola sale al momento.
- **Servidor con muchos espectadores:** con una simulación de ~1000 personas
  mirando a la vez rechazaba conexiones (solo admitía 5 en espera); ahora 128
  y ningún error.

## v1.13.0 · 2026-10-17
- **La web carga antes:** la librería del mapa (800 KB) ya no frena el resto.
  Medido en un móvil lento con 4G floja, la primera visita enseña los datos a
  los 2,7 s en vez de a los 9 s; el mapa llega detrás. Si la librería no
  carga (sin red), sale el aviso de mapa roto en vez de un recuadro negro.
- **La app busca la app de la pulsera:** reconoce Zepp (Amazfit), Mi Fitness y
  Zepp Life (Xiaomi) y Gadgetbridge, comprueba que tenga «Acceso a
  notificaciones» y dice qué activar y dónde («Listo para salir» → Arreglar).
  Sin ninguna, ofrece instalar Zepp o Mi Fitness.
- **Aviso de prueba más realista:** llega a los 5 s, para dar tiempo a
  bloquear el móvil (muchas apps solo pasan avisos con la pantalla apagada), y
  ofrece abrir la app de la pulsera.
- **Sin cobertura en la salida:** el plan se pone al día solo cada vez que se
  abre la app con red, y la lista dice cuándo se guardó. Volver a abrir la app
  a mitad de carrera ya no pone el km a 0.
- La app ya no relee y analiza el plan entero cada 2 s (pantalla más ligera).
- Página de instalación: el botón baja el APK directamente y explica lo de la
  pulsera y el iPhone (Traccar).

## v1.12.7 · 2026-10-17
- **Desnivel inflado por el ruido del GPS:** con un punto cada pocos metros, el
  ruido de la elevación se contaba como subida (300 m reales salían 450 con
  1 m de ruido, y más de 2000 con 2 m). Ahora se suaviza ±50 m antes de contar.
- Un GPX con la elevación escrita con coma («12,5») o vacía ya no pierde los
  puntos: solo se pierde esa elevación. Antes se rechazaba el fichero entero.
- Un GPX en UTF-16 sin marca de orden de bytes ya no se cuela por el filtro de
  declaraciones DOCTYPE/ENTITY.

## v1.12.6 · 2026-10-17
- **Archivar ya no puede dejar un archivo a medias:** se llena en una carpeta
  oculta y se mueve de golpe. Antes, un fallo a mitad (tarjeta llena) dejaba
  una carpeta coja que bloqueaba los reintentos con «ya hay una carrera
  archivada», y dos toques a la vez daban un error 500.
- `generar_resultado.py` desde la consola escribe el resultado entero o nada:
  quien abría la web en ese momento podía leer un JSON cortado.

## v1.12.5 · 2026-10-17
- **Empezar con un enlace de LiveTrack arrastraba la carrera anterior:** los km y
  el pulso medio de una prueba en casa (o de la última carrera) se sumaban a los
  de la nueva, y tras «Finalizar» sin hora de salida el crono contaba desde días
  atrás. Ahora una carrera nueva empieza de cero también por esa vía.
- **Panel:** se pueden guardar los datos de la carrera sin hora de salida (antes
  fallaba todo el formulario); «Generar identificador nuevo» y «Archivar»
  avisan si no hay conexión o el servidor falla, en vez de quedarse callados;
  los botones se bloquean mientras se guarda, para que dos toques no suban la
  ruta ni archiven dos veces.

## v1.12.4 · 2026-10-16
- **Meta falsa con un lote repetido:** si la app reenviaba un lote que ya había
  llegado (se perdió la respuesta) y traía los puntos de la salida, junto a la
  meta, la carrera se daba por terminada con tiempo 0. Ahora solo cuentan los
  puntos nuevos. Lo destapó una medición de la web en un móvil simulado.
- **App, carreras largas:** un plan a medio escribir ya no deja la app sin
  avisos toda la carrera (se escribe entero o nada y, si falla, se queda el
  anterior); ante «identificador no válido» o «demasiados intentos» deja de
  insistir en vez de alargar el bloqueo; en meta avisa y se para sola a los
  15 min; avisa si se apaga el GPS o falta el permiso; los envíos no se
  amontonan con mala cobertura y la cola se reescribe sin riesgo; avisa antes
  de empezar si las notificaciones están apagadas; no se cierra si una
  respuesta llega con la pantalla cerrada; consejo para Samsung («Apps que
  nunca se suspenden»); hora de salida «9:00» aceptada.
- **Web, carreras largas:** el directo ya no se puede quedar congelado si una
  respuesta se corta a medias; un dato vacío pasajero no borra lo pintado; el
  aviso de «no se pudo cargar el mapa» vuelve a salir y el mapa recupera sus
  reintentos tras un rato funcionando; los lectores de pantalla no repiten el
  estado cada 5 s; el resultado sin traza o sin pasos no rompe la vista; la
  repetición no se clava tras un hueco largo; el perfil no se repinta al mover
  la barra del navegador; en meta sin hora del servidor el tiempo final no
  sigue creciendo; píldora «Antes de salir» con la carrera preparada.
- Sin errores en la consola del navegador (antes, un 404 de resultado.json en
  cada visita).

## v1.12.3 · 2026-10-16
- **Llegada a meta más fiable:** tras un corte de cobertura, la cola trae el
  paso por meta y lo de después; ahora se mira punto a punto y vale la hora del
  paso real. Nunca hay «llegada» antes de la salida oficial (con EMPEZAR antes
  de la hora y la salida junto a la meta, llegar a la salida contaba como meta).
  El punto de meta se vuelve a leer si cambia la ruta (antes quedaba el de la
  carrera anterior hasta reiniciar).
- **Seguridad:** las claves falsas sin cabecera Origin no sumaban al bloqueo
  por fuerza bruta; ahora sí.
- **Portada:** con una carrera preparada para hoy o más adelante, la portada es
  esa carrera (antes llevaba al último resultado hasta pulsar EMPEZAR).
- La vista previa al compartir (WhatsApp) sale con el dominio de cada uno.
- El servidor arranca sin `curl_cffi` (solo lo necesita iGPSPORT) y crea el
  identificador de los móviles al primer arranque.
- Miniapp de Amazfit: sin dirección por defecto (cada uno pone la de su web) y
  sin perder puntos pendientes al cerrar Zepp.
- Más robusto: el lector de iGPSPORT no escribe después de pararlo ni arranca
  dos veces; «Simular» no machaca una carrera en marcha; sin ruta no se
  publica la posición si hay zona privada; nombres con «\» o tiempos vacíos ya
  no rompen el archivo; entradas raras (horas NaN, cookies absurdas) no dan error.
- Documentación al día: requisitos, cómo crear y cambiar el identificador,
  nombres de botones, la app como opción principal, despliegue paso a paso.

## v1.12.2 · 2026-10-16
- **Avisos legibles en la pulsera** (Xiaomi Band con Mi Fitness, relojes
  Amazfit con Zepp): el título dice lo importante («Subida larga en 300 m»,
  «Avituallamiento en 200 m», «Cima», «Km 12») en vez de repetir «Sígueme CC»;
  el cuerpo lleva los números con espacio («1,2 km · 7 % · +84 m») y lo de
  «rampa» o «quedan +X m» en su propia línea. La distancia a la subida se
  calcula al avisar, como la del avituallamiento.
- La app enseña el último aviso con el mismo formato, y el km como «1,5 de 5,0 km».
- Historial del repositorio limpio de datos de la carrera real (ruta,
  avituallamientos y capturas viejas), sin cambiar el código.

## v1.12.1 · 2026-10-16
- **Ejemplo sin datos reales:** la ruta, el perfil y los avituallamientos de
  ejemplo son ahora un bucle inventado de 21 km; el código ya no nombra ningún
  sitio (el popup de salida usa el lugar de cada carrera) ni centra el mapa en
  una zona concreta.
- Salida y meta: dos banderas si no son el mismo sitio.
- Servidor: un GPX sin altura deja el plan de avisos vacío (antes quedaba el
  de la carrera anterior y la app lo bajaba) y quita el D+ viejo; carrera.json
  con BOM se lee bien y uno roto ya no se sobrescribe; guardados simultáneos
  sin pisarse; la fecha se guarda siempre como AAAA-MM-DD; la hora oficial, en
  la zona de la carrera; EMPEZAR repetido pasada la medianoche no reinicia la
  carrera; /api/plan con su propio contador de fallos; el marcado de taller y
  los textos de avisos cambiados a mano se conservan al guardar.
- Resultado: FIT con datos raros no da error mudo, y los largos se procesan
  mucho más rápido.
- Web: la línea recorrida sale aunque no llegue un dato nuevo; sin
  avituallamientos el mapa encuadra la ruta; las métricas ya no tapan la
  pantalla mientras cargan; cabecera sin cortes en móviles estrechos.
- Panel: el sondeo se para al caducar la sesión.
- App: volver a pulsar EMPEZAR a mitad de carrera sigue donde iba (antes, desde
  el km 40, dejaba de dar avisos); una línea rota en la cola ya no la tumba;
  girar el móvil no la cierra; un identificador viejo no se reintenta sin fin;
  PARAR no pone después la carrera en marcha; avisa si Android la detiene.

## v1.12.0 · 2026-10-16
- **Resultado desde el panel:** se sube el FIT (pestaña «Más») y la web pasa a
  modo resultado; si el FIT no vale (no llega a meta, es de otra carrera), dice
  por qué. Ya no hace falta la consola en ningún paso.
- **Ficha del corredor nueva:** foto, dorsal como un dorsal de carrera, club y
  categoría, y la carrera en casillas (modalidad, distancia, desnivel, salida,
  límite).
- **Foto del corredor desde el panel:** se recorta y se reduce en el navegador
  (sin datos EXIF) y la web la refresca sola.
- **Panel coherente:** la hora de salida está en un solo sitio (los datos de la
  carrera); en «Hoy» sale primero lo que toca (empezar, o el estado en carrera);
  Traccar y Amazfit quedan plegados como alternativa a la app.
- Modo resultado sin casillas vacías de pulso o cadencia, y la barra llena.
- Capturas nuevas en el README (móvil, PC y panel).

## v1.11.0 · 2026-10-16
- **Todo desde la app:** EMPEZAR pone también la carrera en marcha en la web
  (sin abrir el panel) y baja el plan al día. Sin cobertura en ese momento, lo
  reintenta sola con cada envío. Solo el día de la carrera (otro día es una
  prueba y la web no cambia) y una vez (pulsar otra vez no la reinicia).
- **Empezar antes de la hora:** si se pulsa a las 09:45 para salir a las 10:00,
  la web dice «En la salida» y el crono cuenta desde las 10:00; la app no da
  km ni avisos hasta la hora oficial. Se activa y se deja en el bolsillo.
- **Menos códigos QR:** tras instalar la app se vuelve a la misma página para
  abrirla (sin escanear otra vez), y no hace falta volver a escanear en cada
  carrera.
- **Web rediseñada:** estado arriba de un vistazo (En directo, En la salida,
  Sin cobertura, En meta), números grandes, barra de progreso, mapa de borde a
  borde en el móvil, previsiones en tarjeta; leyenda solo con los tipos de
  avituallamiento que tiene la carrera, sin textos propios de MTB.
- **Panel rediseñado** en pestañas (Hoy · Preparar · Móvil · Más), con el
  estado de la carrera arriba y lo importante primero en cada pestaña.

## v1.10.0 · 2026-10-16
- **App rediseñada** con los colores de la web: tarjeta con el km, la barra de
  progreso y el último aviso; botón grande para empezar o parar; lista «Listo
  para salir» (servidor, plan, ubicación, notificaciones, batería, aviso de
  prueba) en la que cada fila lleva a arreglarlo. Se refresca sola.
- **Ida y vuelta por el mismo camino:** el km podía saltar a la vuelta y se
  perdían los avisos de en medio; ahora vale la primera pasada.
- La pantalla ya no dice «Siguiendo» si Android cerró la app; el servicio se
  relanza solo si lo matan y sale limpio si Android no le deja arrancar.
- Un plan actualizado en plena carrera se usa al momento.
- La notificación fija se actualiza una vez por minuto (antes cada 5 s).
- Solo servidores https; avisa si las notificaciones están apagadas.
- Prueba en un emulador Android 14 en GitHub Actions: instala la app, simula
  el GPS por una ruta y comprueba que los avisos salen de verdad.

## v1.9.0 · 2026-10-16
- **App Android Sígueme CC** (`android/`, Kotlin sin librerías, Android 8 o
  superior): sigue tu km con el GPS del móvil con la pantalla apagada, lanza los
  avisos del plan como notificaciones (Mi Fitness las pasa a la pulsera) **sin
  cobertura**, y guarda cada posición para mandarla a la web cuando vuelve. Por
  estado: tras un rato sin GPS sale el aviso de ahora, no los atrasados.
  Botones para probar un aviso y quitar el ahorro de batería.
- GitHub Actions compila la app, pasa sus pruebas y sube el APK firmado a cada
  release (firma fija: las versiones nuevas se instalan encima).
- El QR del panel lleva a `app.html` de tu web, que instala la app y la abre ya
  configurada; el identificador va tras «#» y no llega a ningún registro.

## v1.8.0 · 2026-10-16
- **La carrera se prepara entera desde el panel**, sin consola: datos de la
  carrera, subir el GPX (trazado y perfil), avituallamientos y plan de avisos
  (ajustes «avisar antes» y «resumen cada», textos editables). Todo validado en
  el servidor y bloqueado con una carrera en marcha.
- **Avisos sin cobertura:** el servidor ya no los manda (fuera ntfy). El plan
  lo baja la app del móvil por `/api/plan` con el identificador del GPS, y el
  panel enseña el código QR para configurarla. La app Android, en la siguiente
  versión.
- **Web sin cobertura:** «Sin cobertura desde las HH:MM (km X)», marca
  transparente con la posición estimada a su ritmo medio, y hora prevista al
  próximo avituallamiento y a meta.
- Avisos: una subida con un llano delante empezaba en el llano y se descartaba
  por falso llano (una rampa de 400 m al 17 % medía 3 km al 2 %); la bajada ya
  no cuenta el llano del final; la subida que empieza en la salida avisa en el
  km 0.
- Al subir una ruta más corta se quitan los «km mínimos para dar meta» de la
  carrera anterior (la llegada no se habría detectado nunca).
- `desplegar.sh` copia también carpetas (`herramientas/`, `lib/`).

## v1.7.0 · 2026-10-16
- **Avisos de desnivel a la pulsera:** `herramientas/plan_avisos.py` calcula
  desde el perfil las subidas (larga, corta y dura, rampa), su mitad, la cima con
  la bajada y el D+ que queda, los avituallamientos, resúmenes, la última subida
  y el último km. En carrera el servidor sigue tu km de ruta y manda por ntfy el
  aviso que toca; tras un corte de cobertura manda el estado de ahora, nunca
  avisos atrasados. La distancia al avituallamiento se calcula al enviarlo.
- Panel: lista «Preparar la carrera» (qué está listo y qué falta) y tarjeta
  «Avisos a la pulsera» con aviso de prueba.
- Guía visual `docs/GUIA-CARRERA.md` para preparar una carrera, comprobada con
  un ensayo completo (GPX → plan → carrera simulada con corte → meta → archivo).
- Las carreras archivadas guardan también su plan de avisos.

## v1.6.0 · 2026-10-15
- **Carreras por carpetas:** cada carrera terminada se archiva (botón en el
  panel) en `carreras/<año-nombre>/` y se ve en `/<año-nombre>/` con la misma
  web en modo resultado, sin sondear nada.
- Índice de todas las carreras en `/carreras/` (fecha, lugar, tiempo,
  distancia y desnivel) y enlace «Todas las carreras» al pie.
- Sin carrera en marcha, la portada redirige (302) al último resultado: los
  enlaces viejos siguen sirviendo y la portada vuelve a ser la carrera en
  cuanto empieza la siguiente.
- Compartir comparte la página en la que estás; cada carrera archivada tiene su
  título y su vista previa.

## v1.5.0 · 2026-10-15
Auditoría externa:
- Panel: bloqueo de 15 min por IP real tras 10 fallos (sin bloquear al dueño),
  comprobación de origen (CSRF) y robots.txt sin anunciar rutas.
- GPS: identificador nuevo de 32 caracteres desde el panel; puntos de hace más
  de un día descartados.
- Errores en español con página propia; el servidor ya no se anuncia.
- CSP en la web (scripts por hash; teselas de Esri y AWS).
- `live.json` público sin enlace de iGPSPORT, batería ni datos internos;
  `ocultar_m` en carrera.json para no publicar la posición junto a casa.
- Con resultado: sondeo cada minuto en vez de cada 5 s y live.json cacheable
  3 s; cabecera con distancia y desnivel REALES (previstos entre paréntesis);
  media en movimiento y media total; título y vista previa «Resultado · …».
- Atribución completa de las imágenes de satélite; avatar con texto alternativo.

## v1.4.0 · 2026-10-09
- Arreglado: en directo, antes de haber resultado, salía una caja vacía con el
  botón ▶ encima del mapa; y el aviso de salida llevaba un nombre fijo en vez
  del corredor de `carrera.json`.
- Legibilidad: etiquetas de los datos a 0,72 rem como mínimo (antes ~9 px) y
  créditos con contraste suficiente; «rpm media» en la cadencia.
- Accesibilidad: nombres y estado en los botones del mapa, la ficha y la
  repetición; foco visible con teclado; perfil con descripción; avisos de
  estado anunciados; menos movimiento si el sistema lo pide.
- Botones de 44 px, la muesca del iPhone en horizontal ya no tapa nada y al
  acabar la repetición se respeta la vista 2D/3D elegida.
- Panel: el resultado de «Guardar» siempre a la vista, sin doble envío, las
  pruebas que borran la carrera plegadas, el aviso de identificador mal copiado
  en rojo y textos sin aparatos concretos.

## v1.3.1 · 2026-10-09
- Capturas del README con la carrera de ejemplo.

## v1.3.0 · 2026-10-09
- **Para cualquier carrera:** nombre, fecha, hora de salida, distancia, límite,
  km mínimos para meta, corredor y bici salen de `carrera.json`; el código no
  nombra ninguna carrera.
- `herramientas/preparar_ruta.py`: crea la ruta y el perfil desde un GPX.
- `generar_resultado.py` toma la fecha, la hora y la distancia de `carrera.json`.
- README como guía paso a paso (preparar la carrera, arrancar, día de carrera,
  después); README del reloj con el estado en la tienda y la instalación.
- Plantillas de despliegue con nombres genéricos (`sigueme.service`,
  `SIGUEME_VIP`).

## v1.2.0 · 2026-10-09
- Botón de compartir en la cabecera (menú de compartir en el móvil, copiar el
  enlace en el PC) y vista previa con imagen al compartir el enlace.
- Seguridad (revisión): como mucho dos cálculos de clave a la vez (antes una
  ráfaga de logins podía agotar la memoria), usuario o cookie con «ñ» ya no
  rompen la petición, el freno a la fuerza bruta ya no bloquea al panel con
  sesión, conexiones lentas cortadas a los 20 s, rutas normalizadas y ficheros
  ocultos nunca servidos.
- Panel: un solo sondeo aunque se entre varias veces.
- robots.txt: el panel y la API fuera de los buscadores.
- Plantilla del servicio con `SIGUEME_VIP` activa (se había quedado comentada).

## v1.1.1 · 2026-10-09
- Licencia MIT.
- Ficha del repo en GitHub: descripción, web y temas.

## v1.1.0 · 2026-10-09
- Panel con **usuario y clave**; el servidor solo guarda el hash (scrypt), en un
  fichero que solo lee root. `python3 server.py --hash-clave` genera el hash.
- Sin datos personales: nombre de corredor «Odegaard12» y avatar O12 en vez de
  nombre real y foto.
- Versión visible al pie de la web. README con capturas, CHANGELOG y releases.

## v1.0.1 · 2026-10-09
- La IP flotante sale de la configuración del servicio (`SIGUEME_VIP`); sin
  ella, el servidor funciona como una sola máquina.
- `generar_resultado.py`: el FIT se pasa por argumento y la web se busca en la
  raíz del repo (desde `herramientas/` no encontraba el trazado).

## v1.0.0 · 2026-10-09
- La app pasa a llamarse **Sígueme CC**, con icono nuevo (también en el reloj).

## v0.7.1 · 2026-10-09
- Repo ordenado: README, plantillas de despliegue sin datos de la red y
  saltos de línea LF. Se despliega primero en la Pi que tiene la IP flotante.

## v0.7.0 · 2026-10-08
- Login real del panel: cookie de sesión HttpOnly firmada (12 h) en vez de
  guardar la clave en el navegador. Cabeceras de seguridad y CSP en el panel.

## v0.6.0 · 2026-09-28
- Alta disponibilidad sin perder datos: keepalived con `nopreempt`, la IP se
  queda donde está al volver una Pi y la réplica sale de la que la tiene.

## v0.5.1 · 2026-09-28
- Pasada de errores: lotes de Traccar con forma rara, puntos GPS locos, batería
  por URL, primera carga colgada, horas en hora de España.

## v0.5.0 · 2026-09-28
- Miniapp para relojes Amazfit (Zepp OS): posición y pulso del reloj a la web.
- Servidor: un solo origen de posición (móvil o reloj), pulso del reloj sobre el
  de iGPSPORT, velocidad calculada, aviso de identificador incorrecto.

## v0.4.1 · 2026-09-28
- Web fiable con mala cobertura: tiempo máximo por petición, una sola a la vez,
  aviso de conexión y puesta al día al volver.

## v0.4.0 · 2026-09-28
- Modo resultado: tiempo final, paso por avituallamientos y repetición de la
  carrera. Carga sin pantalla vacía y diseño para móvil, horizontal y PC.

## v0.3.0 · 2026-09-27
- GPS del móvil con Traccar Client, con cola sin cobertura. Convivencia con
  iGPSPORT, sensores caducados ocultos, carrera solo con Traccar, meta detectada
  aunque el seguimiento empiece a mitad y «Finalizar» con hora de llegada.

## v0.2.0 · 2026-09-24
- Seguimiento fluido pegado al trazado, cámara que sigue al corredor, mapa que
  se rehace solo si se cuelga y menos batería en el móvil de quien mira.

## v0.1.0 · 2026-09-24
- Primera versión: mapa 3D con la posición sobre el trazado, perfil,
  avituallamientos, panel y lector del directo de iGPSPORT.
