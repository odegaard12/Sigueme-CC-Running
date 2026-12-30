package cc.sigueme.app

import android.app.Activity
import android.content.Context
import android.content.Intent
import android.content.SharedPreferences
import android.graphics.Canvas
import android.graphics.Color
import android.graphics.Paint
import android.graphics.Path
import android.graphics.Typeface
import android.graphics.drawable.GradientDrawable
import android.net.Uri
import android.view.Gravity
import android.view.MotionEvent
import android.view.View
import android.view.animation.DecelerateInterpolator
import android.widget.FrameLayout
import android.widget.LinearLayout
import android.widget.ScrollView
import android.widget.TextView
import android.widget.Toast
import java.util.Locale
import kotlin.concurrent.thread
import kotlin.math.cos

/** El recorrido de una ruta, dibujado en pequeño (sin mapa: sin librerías ni teselas). */
class TrazaView(c: Context, private val puntos: List<DoubleArray>, private val tintaTraza: Int) : View(c) {
    private val d = c.resources.displayMetrics.density
    private val pincel = Paint(Paint.ANTI_ALIAS_FLAG).apply {
        style = Paint.Style.STROKE; strokeWidth = 2.5f * d; strokeJoin = Paint.Join.ROUND; strokeCap = Paint.Cap.ROUND; color = tintaTraza
    }

    override fun onDraw(canvas: Canvas) {
        if (puntos.size < 2) return
        val k = cos(Math.toRadians(puntos[0][1]))
        val xs = puntos.map { it[0] * k }
        val ys = puntos.map { -it[1] }
        val x0 = xs.minOrNull() ?: 0.0
        val y0 = ys.minOrNull() ?: 0.0
        val ancho = (xs.maxOrNull() ?: 0.0) - x0
        val alto = (ys.maxOrNull() ?: 0.0) - y0
        val lado = maxOf(ancho, alto).takeIf { it > 0 } ?: 1.0
        val esc = (minOf(width, height) - 8f * d) / lado
        val ox = (width - ancho * esc) / 2
        val oy = (height - alto * esc) / 2
        val path = Path()
        for (i in puntos.indices) {
            val x = ((xs[i] - x0) * esc + ox).toFloat()
            val y = ((ys[i] - y0) * esc + oy).toFloat()
            if (i == 0) path.moveTo(x, y) else path.lineTo(x, y)
        }
        canvas.drawPath(path, pincel)
    }
}

/** El perfil de altura de una ruta, con los avituallamientos marcados. */
class PerfilView(c: Context, private val perfil: List<DoubleArray>, private val avits: List<Double>,
                 lima: Int, gris: Int, private val fondo: Int) : View(c) {
    private val d = c.resources.displayMetrics.density
    private val relleno = Paint(Paint.ANTI_ALIAS_FLAG).apply { style = Paint.Style.FILL; color = lima; alpha = 217 }
    private val linea = Paint(Paint.ANTI_ALIAS_FLAG).apply { style = Paint.Style.STROKE; strokeWidth = 2f * d; color = fondo }
    private val letra = Paint(Paint.ANTI_ALIAS_FLAG).apply { textSize = 12f * c.resources.displayMetrics.scaledDensity; color = gris }
    private val es = Locale("es", "ES")
    init { if (perfil.size > 1) contentDescription = "Perfil: de ${perfil.minOf { it[1] }.toInt()} a ${perfil.maxOf { it[1] }.toInt()} metros de altura" }

    override fun onDraw(canvas: Canvas) {
        if (perfil.size < 2) return
        val abajo = letra.textSize + 8f * d
        val total = perfil.last()[0].takeIf { it > 0 } ?: 1.0
        val eMin = perfil.minOf { it[1] }
        val eMax = maxOf(perfil.maxOf { it[1] }, eMin + 10)
        val suelo = height - abajo
        fun x(dist: Double) = (width * dist / total).toFloat()
        // el punto más bajo también se ve: una franja fina, no un hueco
        fun y(e: Double) = (suelo - 4f * d - (suelo - 4f * d) * (e - eMin) / (eMax - eMin)).toFloat()
        val path = Path().apply {
            moveTo(0f, suelo)
            for (p in perfil) lineTo(x(p[0]), y(p[1]))
            lineTo(width.toFloat(), suelo); close()
        }
        canvas.drawPath(path, relleno)
        for (a in avits) canvas.drawLine(x(a), 0f, x(a), suelo, linea)
        val alturas = "de ${eMin.toInt()} a ${perfil.maxOf { it[1] }.toInt()} m de altura"
        canvas.drawText(alturas, 0f, height - 4f * d, letra)
        val fin = String.format(es, "%.1f km", total)
        canvas.drawText(fin, width - letra.measureText(fin), height - 4f * d, letra)
    }
}

/** La pestaña «Rutas» de la app: la portada con las rutas publicadas y la pantalla de cada una, en el
 *  mismo estilo que Carrera: el dibujo, el nombre y el botón siempre abajo. */
class RutasPantalla(private val act: Activity, private val prefs: SharedPreferences,
                    private val irACarrera: () -> Unit,
                    private val avisar: (String, String, List<Pair<String, () -> Unit>>) -> Unit) {
    private val lima = Color.rgb(217, 242, 74)
    private val tinta = Color.rgb(12, 15, 14)
    private val papel = Color.rgb(244, 247, 230)
    private val apagado = Color.rgb(154, 165, 150)
    private val anton: Typeface = try { Typeface.createFromAsset(act.assets, "fonts/Anton-Regular.ttf") } catch (e: Exception) { Typeface.DEFAULT_BOLD }
    private fun Int.px() = (this * act.resources.displayMetrics.density).toInt()
    private val es = Locale("es", "ES")

    val vista = FrameLayout(act)
    private val contLista = LinearLayout(act).apply { orientation = LinearLayout.VERTICAL }
    private val scrollLista = ScrollView(act).apply { setBackgroundColor(tinta); addView(contLista) }
    private val contDetalle = LinearLayout(act).apply { orientation = LinearLayout.VERTICAL }
    private val scrollDetalle = ScrollView(act).apply { addView(contDetalle) }
    private val pie = LinearLayout(act).apply { orientation = LinearLayout.VERTICAL; setPadding(20.px(), 10.px(), 20.px(), 6.px()) }
    private val vistaDetalle = LinearLayout(act).apply {
        orientation = LinearLayout.VERTICAL; setBackgroundColor(tinta); visibility = View.GONE
        addView(scrollDetalle, LinearLayout.LayoutParams(-1, 0, 1f)); addView(pie)
    }
    private val dibujo = RecorridoView(act).apply { contentDescription = "Dibujo del recorrido" }
    private var cargando = false
    private var abierta: String? = null     // la ruta que se está viendo
    private var bajando = false             // una descarga del GPX a la vez (el doble toque bajaba dos copias)

    init { vista.addView(scrollLista); vista.addView(vistaDetalle) }

    private fun url() = prefs.getString("url", null)
    private fun km(v: Double) = String.format(es, "%.1f", v)

    private fun t(txt: String, size: Float, color: Int, fuente: Typeface? = null) = TextView(act).apply {
        text = txt; textSize = size; setTextColor(color); typeface = fuente ?: Typeface.DEFAULT_BOLD
    }

    /** Se aclara un poco al pulsarlo: se nota que ha respondido. */
    private fun pulsable(v: View) {
        v.isClickable = true
        v.setOnTouchListener { vista, e ->
            when (e.actionMasked) {
                MotionEvent.ACTION_DOWN -> vista.animate().alpha(0.7f).setDuration(80).start()
                MotionEvent.ACTION_UP, MotionEvent.ACTION_CANCEL -> vista.animate().alpha(1f).setDuration(120).start()
            }
            false
        }
    }

    private fun botonClaro(txt: String, accion: () -> Unit) = TextView(act).apply {
        text = txt.uppercase(); textSize = 20f; typeface = anton; gravity = Gravity.CENTER
        setTextColor(tinta); minimumHeight = 56.px(); setPadding(16.px(), 12.px(), 16.px(), 12.px())
        background = GradientDrawable().apply { cornerRadius = 6.px().toFloat(); setColor(lima) }
        setOnClickListener { accion() }
        pulsable(this)
    }

    // ---------------------------------------------------------------- la portada
    fun mostrar() {
        vistaDetalle.visibility = View.GONE
        scrollLista.visibility = View.VISIBLE
        val u = url()
        if (u == null) { pintarLista(null, false); return }
        if (cargando) return
        cargando = true
        if (contLista.childCount == 0) {         // con mala cobertura, casi un minuto en blanco sin decir nada
            contLista.addView(cabeceraLista())
            contLista.addView(mensaje("Cargando las rutas…").apply { setPadding(20.px(), 22.px(), 20.px(), 14.px()) })
        }
        thread {
            val r = Rutas.lista(act, u)
            act.runOnUiThread {
                cargando = false
                if (!act.isFinishing && !act.isDestroyed) pintarLista(r?.first, r?.second ?: false)
            }
        }
    }

    /** Vuelve de una ruta a la lista; false si ya estaba en la lista. */
    fun atras(): Boolean {
        if (vistaDetalle.visibility != View.VISIBLE) return false
        vistaDetalle.visibility = View.GONE
        scrollLista.visibility = View.VISIBLE
        return true
    }

    private fun cabeceraLista() = LinearLayout(act).apply {
        orientation = LinearLayout.VERTICAL; setPadding(20.px(), 24.px(), 20.px(), 6.px())
        addView(t("Rutas", 40f, papel, anton).apply { includeFontPadding = false })
        addView(t("Mira la ruta y llévala al reloj.", 16f, apagado, Typeface.DEFAULT).apply { setPadding(0, 6.px(), 0, 0) })
    }

    private fun mensaje(txt: String) = t(txt, 17f, papel).apply { setPadding(0, 22.px(), 0, 14.px()); setLineSpacing(0f, 1.15f) }

    private fun pintarLista(rs: List<Rutas.Resumen>?, sinCobertura: Boolean) {
        contLista.removeAllViews()
        contLista.addView(cabeceraLista())
        val cuerpo = LinearLayout(act).apply { orientation = LinearLayout.VERTICAL; setPadding(20.px(), 8.px(), 20.px(), 28.px()) }
        when {
            url() == null -> {
                cuerpo.addView(mensaje("Conecta la app con tu servidor para ver aquí las rutas que se publican en la web."))
                cuerpo.addView(botonClaro("Ir a «Carrera»") { irACarrera() })
            }
            rs == null -> {
                cuerpo.addView(mensaje("No se han podido cargar las rutas. Mira la cobertura y prueba otra vez."))
                cuerpo.addView(botonClaro("Reintentar") { mostrar() })
            }
            rs.isEmpty() -> cuerpo.addView(mensaje("Todavía no hay rutas publicadas."))
            else -> {
                if (sinCobertura) cuerpo.addView(t("Sin cobertura: estas son las últimas rutas que se bajaron.", 13f, apagado).apply { setPadding(0, 14.px(), 0, 4.px()) })
                rs.forEachIndexed { i, r -> cuerpo.addView(fila(r, i)) }
            }
        }
        contLista.addView(cuerpo)
    }

    private fun metros(v: Int) = String.format(es, "%,d", v)

    private fun fila(r: Rutas.Resumen, i: Int): View {
        val f = LinearLayout(act).apply { orientation = LinearLayout.HORIZONTAL; gravity = Gravity.CENTER_VERTICAL; setPadding(0, 10.px(), 0, 10.px()) }
        f.addView(TrazaView(act, r.traza, lima), LinearLayout.LayoutParams(88.px(), 68.px()).apply { rightMargin = 16.px() })
        val datos = LinearLayout(act).apply { orientation = LinearLayout.VERTICAL }
        datos.addView(t(r.nombre, 18f, papel))
        datos.addView(t("${km(r.km)} km · ${metros(r.desnivel)} m D+", 15f, apagado, Typeface.DEFAULT).apply { setPadding(0, 2.px(), 0, 0) })
        if (r.autor.isNotEmpty()) datos.addView(t("de ${r.autor}", 14f, apagado, Typeface.DEFAULT))
        f.addView(datos, LinearLayout.LayoutParams(0, -2, 1f))
        f.setOnClickListener { abrir(r) }
        pulsable(f)
        f.alpha = 0f; f.translationY = 14.px().toFloat()
        f.animate().alpha(1f).translationY(0f).setStartDelay(55L * minOf(i, 10)).setDuration(380).setInterpolator(DecelerateInterpolator()).start()
        return f
    }

    // ---------------------------------------------------------------- una ruta
    private fun abrir(r: Rutas.Resumen) {
        scrollLista.visibility = View.GONE
        vistaDetalle.visibility = View.VISIBLE
        scrollDetalle.scrollTo(0, 0)
        abierta = r.id
        pintarDetalle(r, null, true)
        val u = url() ?: return
        thread {
            val d = Rutas.detalle(u, r.id)
            act.runOnUiThread {
                if (!act.isFinishing && !act.isDestroyed && vistaDetalle.visibility == View.VISIBLE && abierta == r.id) pintarDetalle(r, d, false)
            }
        }
    }

    private fun titulo(txt: String) = t(txt, 24f, papel, anton).apply { setPadding(0, 26.px(), 0, 4.px()); includeFontPadding = false }

    private fun pintarDetalle(r: Rutas.Resumen, d: Rutas.Detalle?, cargandoAun: Boolean) {
        contDetalle.removeAllViews(); pie.removeAllViews()
        contDetalle.setPadding(20.px(), 8.px(), 20.px(), 24.px()); contDetalle.clipToPadding = false
        contDetalle.addView(t("‹ Rutas", 16f, lima).apply {
            minimumHeight = 48.px(); minimumWidth = 88.px(); gravity = Gravity.CENTER_VERTICAL
            setOnClickListener { atras() }; pulsable(this)
        }, LinearLayout.LayoutParams(-2, -2))
        // con lo que trae la lista ya se dibuja; al llegar el detalle solo se le ponen los avituallamientos
        if (cargandoAun) dibujo.poner(r.plan(), 0.0, false) else d?.plan?.let { dibujo.poner(it, 0.0, false, dibujar = false) }
        if (d?.plan != null || r.traza.size > 1)
            contDetalle.addView(dibujo, LinearLayout.LayoutParams(-1, 220.px()).apply { leftMargin = -20.px(); rightMargin = -20.px() })
        contDetalle.addView(t(r.nombre, 34f, papel, anton).apply { includeFontPadding = false; setPadding(0, 10.px(), 0, 6.px()) })
        val av = d?.avits?.size ?: r.avituallamientos
        val su = d?.subidas?.size ?: 0
        contDetalle.addView(t(listOfNotNull("${km(r.km)} km", "${metros(r.desnivel)} m D+",
            if (av > 0) "$av avituallamiento" + (if (av == 1) "" else "s") else null,
            if (su > 0) "$su subida" + (if (su == 1) "" else "s") else null,
            r.autor.takeIf { it.isNotEmpty() }?.let { "de $it" }).joinToString(" · "), 16f, apagado, Typeface.DEFAULT))
        when {
            cargandoAun -> contDetalle.addView(t("Cargando el perfil…", 15f, apagado, Typeface.DEFAULT).apply { setPadding(0, 18.px(), 0, 0) })
            d == null -> {
                contDetalle.addView(mensaje("No se han podido cargar el perfil ni los avituallamientos. Mira la cobertura."))
                contDetalle.addView(t("Reintentar", 16f, lima).apply { minimumHeight = 48.px(); gravity = Gravity.CENTER_VERTICAL; setOnClickListener { abrir(r) }; pulsable(this) }, LinearLayout.LayoutParams(-2, -2))
            }
            else -> {
                if (d.perfil.size >= 2) contDetalle.addView(PerfilView(act, d.perfil, d.avits.map { it.second }, lima, apagado, tinta),
                    LinearLayout.LayoutParams(-1, 112.px()).apply { topMargin = 18.px() })
                if (d.avits.isNotEmpty()) {
                    contDetalle.addView(titulo("Avituallamientos"))
                    d.avits.forEach { contDetalle.addView(filaDato(it.first, "faltan ${km(maxOf(0.0, d.km - it.second))} km", "km ${km(it.second)}")) }
                }
                if (d.subidas.isNotEmpty()) {
                    contDetalle.addView(titulo("Subidas"))
                    d.subidas.forEach {
                        contDetalle.addView(filaDato("Del km ${km(it.inicio)} al ${km(it.fin)}", "${km(it.largo)} km al ${String.format(es, "%.1f", it.pendiente)} %",
                            "+${metros(it.desnivel)} m"))
                    }
                }
                contDetalle.addView(t("Quien publica una ruta puede ocultar dónde empieza y dónde acaba.", 13f, apagado, Typeface.DEFAULT).apply { setPadding(0, 24.px(), 0, 0) })
            }
        }
        pie.addView(botonClaro("GPX para el reloj") { bajarGpx(r) }, LinearLayout.LayoutParams(-1, -2))
        pie.addView(t("Ver el mapa en la web", 16f, lima).apply {
            gravity = Gravity.CENTER; minimumHeight = 48.px()
            setOnClickListener { abrirEnNavegador("${url()}/r/${r.id}") }; pulsable(this)
        }, LinearLayout.LayoutParams(-1, -2))
    }

    private fun filaDato(nombre: String, sub: String, valor: String) = LinearLayout(act).apply {
        orientation = LinearLayout.HORIZONTAL; gravity = Gravity.CENTER_VERTICAL; setPadding(0, 9.px(), 0, 9.px())
        addView(LinearLayout(act).apply {
            orientation = LinearLayout.VERTICAL
            addView(t(nombre, 17f, papel)); addView(t(sub, 14f, apagado, Typeface.DEFAULT))
        }, LinearLayout.LayoutParams(0, -2, 1f))
        addView(t(valor, 23f, papel, anton).apply { maxLines = 1; setPadding(12.px(), 0, 0, 0) })
    }

    // ---------------------------------------------------------------- el GPX para el reloj
    private fun bajarGpx(r: Rutas.Resumen) {
        val u = url() ?: return
        if (bajando) return
        bajando = true
        Toast.makeText(act, "Bajando la ruta…", Toast.LENGTH_SHORT).show()
        thread {
            val uri = Rutas.guardarGpx(act, u, r.id, r.nombre)
            act.runOnUiThread {
                bajando = false
                if (act.isFinishing || act.isDestroyed) return@runOnUiThread
                if (uri != null) {
                    avisar("Ruta guardada en Descargas",
                        "Ahora ábrela con la app de tu reloj:\n\n•  Huawei Health: ábrela desde dentro de la app (Yo → Mi ruta → Importar ruta), no desde el gestor de ficheros; luego «Enviar al reloj»\n•  Zepp, Garmin Connect o Coros: importar GPX",
                        listOf("Abrir con…" to { abrirGpx(uri) }, "Compartir" to { compartirGpx(uri) }, "Cerrar" to {}))
                } else if (android.os.Build.VERSION.SDK_INT < android.os.Build.VERSION_CODES.Q) {
                    // Android 8 o 9: la app no puede guardar en Descargas; lo baja el navegador
                    abrirEnNavegador("$u/api/ruta-publica/reloj.gpx?id=${Uri.encode(r.id)}")
                } else {
                    avisar("No se pudo bajar la ruta", "Sin cobertura o la ruta ya no está publicada. Prueba otra vez cuando tengas red.",
                        listOf("Reintentar" to { bajarGpx(r) }, "Cerrar" to {}))
                }
            }
        }
    }

    private fun abrirGpx(uri: Uri) {
        try {
            val i = Intent(Intent.ACTION_VIEW).setDataAndType(uri, "application/gpx+xml").addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION)
            act.startActivity(Intent.createChooser(i, "Abrir la ruta con"))
        } catch (e: Exception) {
            avisar("No se pudo abrir", "Ábrela desde la app Archivos, en la carpeta Descargas.", listOf("Vale" to {}))
        }
    }

    private fun compartirGpx(uri: Uri) {
        try {
            val i = Intent(Intent.ACTION_SEND).setType("application/gpx+xml").putExtra(Intent.EXTRA_STREAM, uri).addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION)
            act.startActivity(Intent.createChooser(i, "Compartir la ruta"))
        } catch (e: Exception) {
            avisar("No se pudo compartir", "Ábrela desde la app Archivos, en la carpeta Descargas.", listOf("Vale" to {}))
        }
    }

    private fun abrirEnNavegador(direccion: String) {
        try { act.startActivity(Intent(Intent.ACTION_VIEW, Uri.parse(direccion))) }
        catch (e: Exception) { avisar("No se pudo abrir", "Abre esta dirección en el navegador:\n\n$direccion", listOf("Vale" to {})) }
    }
}
