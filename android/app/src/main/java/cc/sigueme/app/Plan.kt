package cc.sigueme.app

import org.json.JSONObject
import kotlin.math.asin
import kotlin.math.cos
import kotlin.math.roundToInt
import kotlin.math.sin
import kotlin.math.sqrt

/** Plan de la carrera bajado del servidor (/api/plan). Sin Android: se prueba en la JVM.
 *  La misma lógica que tenía el servidor con ntfy, ahora en el móvil y sin cobertura. */
class Plan(json: String) {
    data class Aviso(val id: Int, val km: Double, val texto: String, val validoHasta: Double, val objetivoKm: Double?, val tipo: String = "")
    data class Subida(val inicio: Double, val fin: Double, val desnivel: Int, val largo: Double)

    val nombre: String
    val horaSalida: String
    /** Hora oficial de salida (ms), o null si la carrera no la tiene. */
    val salida: Long?
    val distancia: Double
    val lat: DoubleArray
    val lon: DoubleArray
    val km: DoubleArray            // km de cada punto, escalado a la distancia oficial
    val avisos: List<Aviso>
    val subidas: List<Subida>
    /** (km, nombre) de cada avituallamiento, en orden. */
    val avituallamientos: List<Pair<Double, String>>
    private val restante: List<Pair<Double, Int>>
    private val limiteH: Double

    init {
        val j = JSONObject(json)
        val c = j.optJSONObject("carrera") ?: JSONObject()
        nombre = c.optString("nombre", "Carrera")
        horaSalida = c.optString("hora_salida", "").let { if (Regex("^\\d:\\d\\d$").matches(it)) "0$it" else it }   // «9:00» → «09:00»
        salida = try {
            java.time.LocalDateTime.parse(c.getString("fecha") + "T" + horaSalida)
                .atZone(java.time.ZoneId.of(c.optString("zona_horaria", "Europe/Madrid"))).toInstant().toEpochMilli()
        } catch (e: Exception) { null }
        val r = j.getJSONArray("ruta")
        lat = DoubleArray(r.length()) { r.getJSONArray(it).getDouble(1) }
        lon = DoubleArray(r.length()) { r.getJSONArray(it).getDouble(0) }
        val cum = DoubleArray(lat.size)
        for (i in 1 until lat.size) cum[i] = cum[i - 1] + kmEntre(lat[i - 1], lon[i - 1], lat[i], lon[i])
        val medido = if (cum.isEmpty()) 0.0 else cum.last()
        limiteH = c.optDouble("limite_h", 12.0).takeIf { it > 0 } ?: 12.0      // NaN también cae aquí
        distancia = c.optDouble("distancia_km", medido).takeIf { !it.isNaN() } ?: medido
        val f = if (medido > 0) distancia / medido else 1.0
        km = DoubleArray(cum.size) { cum[it] * f }
        val a = j.optJSONArray("avisos")
        avisos = (0 until (a?.length() ?: 0)).map {
            val o = a!!.getJSONObject(it)
            Aviso(o.getInt("id"), o.getDouble("km"), o.getString("texto"), o.optDouble("valido_hasta", o.getDouble("km") + 0.3),
                if (o.has("objetivo_km")) o.getDouble("objetivo_km") else null, o.optString("tipo", ""))
        }.sortedBy { it.km }
        val s = j.optJSONArray("subidas")
        subidas = (0 until (s?.length() ?: 0)).map {
            val o = s!!.getJSONObject(it)
            Subida(o.getDouble("inicio"), o.getDouble("fin"), o.getInt("desnivel_m"), o.getDouble("largo_km"))
        }
        val av = j.optJSONArray("avituallamientos")
        avituallamientos = (0 until (av?.length() ?: 0)).mapNotNull { av!!.optJSONObject(it) }
            .map { it.optDouble("km") to it.optString("name", "").trim() }.filter { it.first in 0.0..distancia }.sortedBy { it.first }
        val re = j.optJSONArray("restante")
        restante = (0 until (re?.length() ?: 0)).map { re!!.getJSONArray(it).let { p -> p.getDouble(0) to p.getInt(1) } }
    }

    /** ¿Esperando en la salida? Se puede dar a EMPEZAR antes de la hora (a las
     *  09:45 para salir a las 10:00): hasta la hora oficial ni km ni avisos. Otro
     *  día (una prueba) no espera. */
    fun antesDeSalir(ahora: Long): Boolean = salida != null && ahora < salida && salida - ahora < 12 * 3600_000L

    /** ¿Es el plan de una carrera de otro día, ya corrida? La app decía «Ya puedes salir» con la del mes pasado. */
    fun yaPaso(ahora: Long): Boolean = salida != null && ahora > salida + dura

    /** ¿Lo que acabó en ese momento era ESTA carrera? Recién llegado a meta, la app volvía a «Ya puedes salir, pulsa el botón media hora antes». */
    fun corrida(fin: Long): Boolean = salida != null && fin >= salida && fin <= salida + dura

    /** Un día, o lo que dure el límite: a las 25 h de un ultra decía que esa carrera ya había pasado. */
    private val dura: Long get() = (maxOf(24.0, limiteH) * 3600_000L).toLong()

    /** Cuándo se para solo aunque no se llegue a meta (retirada, se olvidó pulsar PARAR): el límite de la carrera y 2 h más,
     *  desde la salida oficial o desde EMPEZAR, lo que sea más tarde. Es cuando la web deja también de contar. */
    fun finMaximo(empezarT: Long): Long =
        maxOf(empezarT, salida?.takeIf { it - empezarT < 12 * 3600_000L } ?: 0L) + ((limiteH + 2) * 3600_000L).toLong()

    /** Km de ruta del punto, siempre hacia delante (salida y meta suelen estar
     *  juntas: buscar en toda la ruta saltaría a la meta en la salida). null si
     *  está a más de 150 m de la ruta.
     *  ⚠️ Ida y vuelta por el mismo camino: el punto MÁS cercano podía ser el de
     *  la vuelta y, como solo se avanza, se perdían los avisos de en medio. Vale
     *  la PRIMERA pasada por ese sitio (y dentro de ella, el punto más cercano).
     *  `tope`: el km más lejano al que ha podido llegar (kmPosible). En la salida de un
     *  circuito, con el GPS aún torpe, se saltaba a la meta y el seguimiento se acababa. */
    fun kmEnRuta(la: Double, lo: Double, ultimo: Double, tope: Double = Double.MAX_VALUE): Double? {
        // la última ventana, sin tope: tras un corte muy largo o un reinicio a mitad de carrera.
        // ⚠️ Primero solo HACIA DELANTE y, si no hay nada, hasta 0,5 km atrás: en una ida y
        // vuelta, al volver de un hueco de GPS ya en la vuelta, el mismo sitio en la ida
        // (0,5 km atrás) ganaba y el km iba hacia atrás el resto de la carrera
        for (ventana in doubleArrayOf(5.0, 40.0, Double.MAX_VALUE)) for (atras in doubleArrayOf(0.0, 0.5)) {
            var mejor = 0.15
            var res: Double? = null
            for (i in km.indices) {
                if (km[i] < ultimo - atras || km[i] > ultimo + ventana || km[i] > tope) continue
                val d = kmEntre(la, lo, lat[i], lon[i])
                if (d < mejor) { mejor = d; res = km[i] }
                else if (res != null && d > 0.3) break        // se alejó: fin de la primera pasada
            }
            if (res != null) return res
        }
        return null
    }

    /** Un salto que no era: perdido un rato lejos de la ruta (o parado en el coche), el tope crece y acaba encajando en un tramo
     *  posterior que pasa cerca; como luego solo se avanza, el resto de la carrera salía «Fuera de la ruta». Si tras el salto no
     *  vuelve a encajar, se busca otra vez desde el km de antes, sin llegar al del salto. */
    fun kmTrasSalto(la: Double, lo: Double, antes: Double, salto: Double): Double? = kmEnRuta(la, lo, antes, salto - 0.2)

    /** A cuántos km está del punto más cercano de TODA la ruta. */
    fun lejos(la: Double, lo: Double): Double = lat.indices.minOfOrNull { kmEntre(la, lo, lat[it], lon[it]) } ?: 0.0

    /** «Te has salido»: minuto y medio seguido a más de 150 m de la ruta. Una vez por salida; al volver a ella, se rearma.
     *  Un corte del GPS no cuenta como estar fuera: hacen falta varias lecturas, sin huecos de más de 30 s. */
    class Salida {
        private var desde = 0L
        private var ultima = 0L
        private var lecturas = 0
        var avisada = false; private set

        /** true si toca avisar ahora. */
        fun mirar(ahora: Long, lejosKm: Double): Boolean {
            if (lejosKm <= 0.15) { lecturas = 0; avisada = false; return false }
            if (lecturas == 0 || ahora - ultima > 30_000 || ahora < ultima) { desde = ahora; lecturas = 0 }
            ultima = ahora; lecturas++
            if (avisada || lecturas < 6 || ahora - desde < 90_000) return false
            avisada = true
            return true
        }
    }

    /** El último aviso hasta ese km. Al cambiar el plan en marcha los avisos se renumeran: por el número se perdían o se repetían. */
    fun avisoHasta(k: Double): Int = avisos.lastOrNull { it.km <= k + 0.01 }?.id ?: 0

    /** Hasta qué km ha podido llegar: a 60 km/h desde la última vez que se supo dónde iba (o desde la salida oficial).
     *  Otro día (una prueba, empezando en cualquier punto) cuenta desde que se pulsó EMPEZAR y, tras varias lecturas
     *  sin encajar, sin tope. */
    fun kmPosible(ultimo: Double, ahora: Long, kmT: Long, empezarT: Long, sinEncajar: Int): Double {
        val hoy = salida != null && ahora - salida in 0..dura
        if (!hoy && sinEncajar >= 6) return Double.MAX_VALUE
        val desde = maxOf(kmT, if (hoy) salida!! else empezarT)
        return ultimo + 0.35 + 60.0 * maxOf(0L, ahora - desde) / 3600_000.0
    }

    /** Por ESTADO, no por eventos: si te saltas varios avisos (GPS perdido, móvil
     *  apagado), salen los que aún valen y, si no vale ninguno, cómo estás ahora. Dos en el mismo km (uno puesto a mano y una
     *  subida) salen los dos, uno detrás de otro: antes el primero se perdía. */
    fun avisoQueToca(k: Double, enviado: Int): Pair<Int, String>? {
        val tocan = avisos.filter { it.km <= k && it.id > enviado }
        val a = tocan.firstOrNull { k <= it.validoHasta } ?: tocan.lastOrNull() ?: return null
        if (k > a.validoHasta) return a.id to textoEstado(k)
        val falta = (a.objetivoKm ?: k) - k
        var texto = a.texto.replace("{dist}", if (falta > 0.05) "en " + kmTxt(falta) else "AQUÍ")
        // «subida en 300 m»: lo que falta hasta donde empieza, calculado al avisar
        if (a.tipo == "subida") subidas.firstOrNull { it.inicio >= a.km - 0.05 }?.let {
            val hasta = it.inicio - k
            if (hasta > 0.05) texto = texto.replaceFirst(" · ", " en ${kmTxt(hasta)} · ").let { t -> if (t == texto) "$texto en ${kmTxt(hasta)}" else t }
        }
        return a.id to texto
    }

    val desnivel: Int get() = restante.firstOrNull()?.second ?: 0

    /** Lo próximo que viene y a cuánto está: un avituallamiento, una subida o la meta. */
    fun siguiente(k: Double): Pair<String, Double> {
        val a = avituallamientos.firstOrNull { it.first > k }?.let { it.second.ifEmpty { "Avituallamiento" } to it.first - k }
        val s = subidas.firstOrNull { it.inicio > k }?.let { "Subida de ${suelto(kmTxt(it.largo))}" to it.inicio - k }
        return listOfNotNull(a, s).minByOrNull { it.second } ?: ("Meta" to maxOf(0.0, distancia - k))
    }

    fun textoEstado(k: Double): String {
        subidas.firstOrNull { it.inicio <= k && k < it.fin }?.let {
            val queda = it.fin - k
            return "EN SUBIDA · quedan ${kmTxt(queda)} · +${(it.desnivel * queda / (if (it.largo > 0) it.largo else 1.0)).roundToInt()}m"
        }
        val resto = restante.firstOrNull { it.first >= k }?.second ?: 0
        return "KM ${k.roundToInt()} · faltan ${kmTxt(maxOf(0.0, distancia - k))} · +${resto}m"
    }

    companion object {
        /** Texto del plan → (título, cuerpo) para la pulsera: lo importante en el
         *  título («Subida larga en 300 m»), los números con espacio en el cuerpo
         *  y «rampa»/«quedan» en la última línea. Antes el título era siempre
         *  «Sígueme CC» y todo iba en una línea que la pulsera cortaba. */
        fun notificacion(texto: String): Pair<String, String> {
            val todos = separar(texto)
            val trozos = todos.firstOrNull() ?: return "Sígueme CC" to ""
            val titulo = frase(trozos[0])
            val (finales, resto) = trozos.drop(1).partition { it.startsWith("rampa", true) || it.startsWith("quedan +", true) }
            val lineas = resto.chunked(2).map { it.joinToString(" · ") { t -> frase(t) } } + finales.map { frase(it) } + todos.drop(1).map { enLinea(it) }
            return titulo to lineas.joinToString("\n")
        }

        /** Para la pantalla: cada aviso en su línea. */
        fun renglones(texto: String) = separar(texto).joinToString("\n") { enLinea(it) }

        /** El plan junta en un texto dos avisos que caen casi en el mismo sitio («AVITUALLAMIENTO en 250m · Fuente · ÚLTIMO KM · ¡a por ello!»):
         *  el segundo empieza donde vuelve a haber una palabra del plan en mayúsculas. */
        private val empieza = Regex("""^(ÚLTIM[AO]|SUBIDA|CORTA DURA|RAMPA|MITAD|CIMA|AVITUALLAMIENTO)\b.*""")
        private fun separar(texto: String): List<List<String>> {
            val avisos = mutableListOf<MutableList<String>>()
            texto.split(" · ").map { espacios(it.trim()) }.filter { it.isNotEmpty() }.forEach { if (avisos.isEmpty() || empieza.matches(it)) avisos.add(mutableListOf(it)) else avisos.last().add(it) }
            return avisos
        }
        private fun enLinea(t: List<String>) = t.joinToString(" · ") { frase(it) }

        /** «1,2km» → «1,2 km». */
        fun suelto(t: String) = espacios(t)

        private fun espacios(t: String) = t.replace(Regex("""(\d)(km|m)\b"""), "$1 $2").replace(Regex("""(\d)%"""), "$1 %")
            .replace(Regex("""(^|\s)-(\d)"""), "$1−$2")

        /** «SUBIDA LARGA» → «Subida larga». Solo si empieza por una palabra en
         *  mayúsculas (las del plan): «Prueba de Sígueme CC» o el nombre de un
         *  avituallamiento se quedan como están. */
        private fun frase(t: String): String {
            val mayus = { p: String -> p.any { it.isLetter() } && p == p.uppercase() }
            val palabras = t.split(" ")
            if (!mayus(palabras[0])) return t.replaceFirstChar { it.uppercase() }
            return palabras.joinToString(" ") { if (mayus(it)) it.lowercase() else it }.replaceFirstChar { it.uppercase() }
        }

        fun kmTxt(k: Double): String =
            // de 975 a 999 m redondeaba a «1000m»: desde ahí, en km
            (k * 1000 / 50).roundToInt().times(50).let { m -> if (m < 1000) "${m}m" else String.format(java.util.Locale.ROOT, "%.1f", k).replace('.', ',') + "km" }

        fun kmEntre(la1: Double, lo1: Double, la2: Double, lo2: Double): Double {
            val r = Math.PI / 180
            val h = sin((la2 - la1) * r / 2).let { it * it } + cos(la1 * r) * cos(la2 * r) * sin((lo2 - lo1) * r / 2).let { it * it }
            return 2 * 6371 * asin(sqrt(h))
        }
    }
}
