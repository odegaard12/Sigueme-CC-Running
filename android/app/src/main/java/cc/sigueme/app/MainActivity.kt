package cc.sigueme.app

import android.Manifest
import android.animation.LayoutTransition
import android.app.Activity
import android.app.Dialog
import android.app.NotificationManager
import android.content.Intent
import android.content.pm.PackageManager
import android.content.res.ColorStateList
import android.graphics.Color
import android.graphics.Typeface
import android.graphics.drawable.ColorDrawable
import android.graphics.drawable.GradientDrawable
import android.location.LocationManager
import android.net.Uri
import android.os.Build
import android.os.Bundle
import android.os.Handler
import android.os.Looper
import android.os.PowerManager
import android.provider.Settings
import android.text.InputType
import android.view.Gravity
import android.view.MotionEvent
import android.view.View
import android.view.Window
import android.view.animation.DecelerateInterpolator
import android.widget.EditText
import android.widget.FrameLayout
import android.widget.ImageView
import android.widget.LinearLayout
import android.widget.ScrollView
import android.widget.TextView
import org.json.JSONObject
import java.io.File
import java.util.Locale
import kotlin.concurrent.thread

/** Sin librerías. Arriba, el recorrido; debajo, el SIGUIENTE PASO (la app te lleva de la mano hasta «Todo listo») o, en
 *  marcha, el km y lo que viene. El botón de empezar o parar está siempre abajo, encima del menú. Los mensajes llevan el mismo diseño que la pantalla. */
class MainActivity : Activity() {
    // los colores de la web
    private val fondoC = Color.rgb(12, 15, 14)
    private val tarjetaC = Color.rgb(21, 27, 23)
    private val textoC = Color.rgb(244, 247, 230)
    private val apagadoC = Color.rgb(154, 165, 150)
    private val verdeC = Color.rgb(217, 242, 74)
    private val rojoC = Color.rgb(255, 138, 122)
    private val ambarC = Color.rgb(243, 201, 105)
    private val guiaC = Color.rgb(35, 44, 18)
    private val rojoFondoC = Color.rgb(58, 30, 27)
    private val botonC = Color.rgb(34, 42, 38)
    private val campoC = Color.rgb(17, 22, 20)
    private val anton: Typeface by lazy { try { Typeface.createFromAsset(assets, "fonts/Anton-Regular.ttf") } catch (e: Exception) { Typeface.DEFAULT_BOLD } }

    /** Una línea de datos: qué es, encima; el texto a la izquierda y la cifra a la derecha. */
    private class Dato(val vista: View, val texto: TextView, val cifra: TextView)
    private class Pestana(val vista: View, val icono: ImageView, val texto: TextView)
    private class Boton(val texto: String, val accion: () -> Unit)
    private class Paso(val ok: Boolean, val fila: String, val titulo: String, val texto: String, val boton: String, val accion: () -> Unit)

    private val prefs by lazy { Seguimiento.prefs(this) }
    private var sinAvisosOk = false
    private var conAhorroOk = false
    private var planCache: Pair<Long, Plan?> = -1L to null
    private fun plan(): Plan? {
        val t = File(filesDir, "plan.json").lastModified()
        if (t != planCache.first) planCache = t to Seguimiento.cargarPlan(this)
        return planCache.second
    }

    /** Apps que pasan las notificaciones a la pulsera: paquete y nombre. */
    private val pulseras = listOf(
        "com.huami.watch.hmwatchmanager" to "Zepp",
        "com.xiaomi.wearable" to "Mi Fitness",
        "com.mi.health" to "Mi Fitness",
        "com.xiaomi.hm.health" to "Zepp Life",
        "com.huawei.health" to "Huawei Health",
        "nodomain.freeyourgadget.gadgetbridge" to "Gadgetbridge")
    private fun instalada(p: String) = try { packageManager.getPackageInfo(p, 0); true } catch (e: PackageManager.NameNotFoundException) { false }
    /** ¿Tiene esa app «Acceso a notificaciones»? null si Android no deja saberlo. */
    private fun leeNotificaciones(p: String): Boolean? =
        Settings.Secure.getString(contentResolver, "enabled_notification_listeners")?.contains("$p/")
    /** La app de la pulsera instalada; si hay varias, la que ya lee las notificaciones. */
    private fun pulsera() = pulseras.filter { instalada(it.first) }.let { l -> l.firstOrNull { leeNotificaciones(it.first) == true } ?: l.firstOrNull() }

    private val reloj = Handler(Looper.getMainLooper())
    private val repintar = object : Runnable {
        override fun run() {
            pintar()
            // sin plan (la primera vez, o sin cobertura al abrir): reintenta cada 10 s hasta bajarlo
            if (!Seguimiento.corriendo && prefs.getString("url", null) != null && !File(filesDir, "plan.json").exists() &&
                System.currentTimeMillis() - ultimoIntentoPlan > 10_000) { ultimoIntentoPlan = System.currentTimeMillis(); bajarPlan(callado = true) }
            mandarLoQueQuede()
            // «¿te llegó el aviso a la pulsera?»: cuando el aviso ya ha salido y no hay otro mensaje abierto
            if (prefs.getBoolean("prueba_preguntar", false) && dialogoAbierto == null &&
                System.currentTimeMillis() - prefs.getLong("prueba_t", 0) > 9000) preguntarPrueba()
            reloj.postDelayed(this, 2000)
        }
    }

    private lateinit var carreraTxt: TextView
    private lateinit var guiaCard: LinearLayout
    private lateinit var guiaPaso: TextView
    private lateinit var guiaTitulo: TextView
    private lateinit var guiaTexto: TextView
    private lateinit var guiaBoton: TextView
    private lateinit var guiaOtro: TextView
    private lateinit var estadoTxt: TextView
    private lateinit var recorrido: RecorridoView
    private lateinit var estadoCard: View
    private lateinit var abajo: View
    private lateinit var siguienteFila: Dato
    private lateinit var ultimoFila: Dato
    private lateinit var secundarios: View
    private lateinit var comprobaciones: View
    private lateinit var ayuda: View
    private lateinit var kmTxt: TextView
    private lateinit var deTxt: TextView
    private lateinit var redTxt: TextView
    private lateinit var botonGrande: TextView
    private lateinit var lista: LinearLayout
    private var firmaLista = ""
    private var dialogoAbierto: Dialog? = null
    private lateinit var vistaCarrera: ScrollView
    private lateinit var pantallaRutas: RutasPantalla
    private lateinit var tabRutas: Pestana
    private lateinit var tabCarrera: Pestana
    private var conBoton = false
    private var ultimoIntentoPlan = 0L

    private fun Int.px() = (this * resources.displayMetrics.density).toInt()

    override fun onCreate(b: Bundle?) {
        super.onCreate(b)
        Seguimiento.canales(this)
        window.statusBarColor = fondoC
        window.navigationBarColor = tarjetaC
        val caja = LinearLayout(this).apply { orientation = LinearLayout.VERTICAL; setPadding(20.px(), 20.px(), 20.px(), 24.px()) }

        // de quién es la pantalla: la carrera y, a la derecha, cuándo sale o cómo va el envío
        caja.clipToPadding = false                      // el recorrido llega a los bordes
        val cab = LinearLayout(this).apply { orientation = LinearLayout.HORIZONTAL; gravity = Gravity.CENTER_VERTICAL }
        carreraTxt = texto(17f, textoC).apply { typeface = Typeface.DEFAULT_BOLD }
        estadoTxt = texto(14f, apagadoC).apply { gravity = Gravity.END; setPadding(12.px(), 0, 0, 0) }
        cab.addView(carreraTxt, LinearLayout.LayoutParams(0, -2, 1f)); cab.addView(estadoTxt)
        caja.addView(cab)

        recorrido = RecorridoView(this).apply { contentDescription = "Dibujo del recorrido" }
        caja.addView(recorrido, LinearLayout.LayoutParams(-1, 250.px()).apply { leftMargin = -20.px(); rightMargin = -20.px(); topMargin = 4.px() })

        // el siguiente paso: la app te lleva de la mano
        guiaCard = LinearLayout(this).apply { orientation = LinearLayout.VERTICAL }
        guiaPaso = texto(14f, verdeC).apply { typeface = Typeface.DEFAULT_BOLD }
        guiaTitulo = texto(34f, textoC).apply { typeface = anton; includeFontPadding = false; setPadding(0, 6.px(), 0, 8.px()) }
        guiaTexto = texto(16f, Color.rgb(205, 212, 207)).apply { setLineSpacing(0f, 1.15f) }
        guiaBoton = boton("", true, 56) {}
        guiaCard.addView(guiaPaso); guiaCard.addView(guiaTitulo); guiaCard.addView(guiaTexto)
        guiaCard.addView(guiaBoton, LinearLayout.LayoutParams(-1, -2).apply { topMargin = 16.px() })
        guiaOtro = texto(16f, verdeC).apply { typeface = Typeface.DEFAULT_BOLD; gravity = Gravity.CENTER; minimumHeight = 48.px(); pulsable(this) }
        guiaCard.addView(guiaOtro, LinearLayout.LayoutParams(-1, -2).apply { topMargin = 6.px() })
        caja.addView(guiaCard, LinearLayout.LayoutParams(-1, -2).apply { topMargin = 8.px() })

        // en marcha: el km, lo que viene y el último aviso
        val estado = LinearLayout(this).apply { orientation = LinearLayout.VERTICAL }
        estadoCard = estado
        val kms = LinearLayout(this).apply { orientation = LinearLayout.HORIZONTAL }
        kmTxt = texto(84f, textoC).apply { typeface = anton; includeFontPadding = false }
        deTxt = texto(17f, apagadoC).apply { setPadding(12.px(), 0, 0, 0) }
        kms.addView(kmTxt); kms.addView(deTxt, LinearLayout.LayoutParams(0, -2, 1f))
        estado.addView(kms)
        siguienteFila = filaDato("Siguiente"); ultimoFila = filaDato("Último aviso")
        estado.addView(siguienteFila.vista); estado.addView(ultimoFila.vista)
        caja.addView(estado)

        // si la web no recibe la posición, se ve bien; si todo va, una línea y ya
        redTxt = texto(16f, textoC).apply { setTypeface(null, Typeface.BOLD) }
        caja.addView(redTxt, LinearLayout.LayoutParams(-1, -2).apply { topMargin = 10.px() })

        // las comprobaciones, y lo que se hace pocas veces
        lista = LinearLayout(this).apply { orientation = LinearLayout.VERTICAL }
        comprobaciones = lista
        caja.addView(lista, LinearLayout.LayoutParams(-1, -2).apply { topMargin = 14.px() })
        val fila = LinearLayout(this).apply { orientation = LinearLayout.HORIZONTAL }
        for ((t, accion) in listOf<Pair<String, () -> Unit>>("Probar aviso" to { probarAviso() }, "Actualizar plan" to { bajarPlan() }))
            fila.addView(texto(16f, verdeC).apply {
                text = t; typeface = Typeface.DEFAULT_BOLD; gravity = Gravity.CENTER_VERTICAL; minimumHeight = 48.px()
                setOnClickListener { accion() }; pulsable(this)
            }, LinearLayout.LayoutParams(-2, -2).apply { rightMargin = 28.px() })
        caja.addView(fila, LinearLayout.LayoutParams(-1, -2).apply { topMargin = 6.px() })
        secundarios = fila

        // cómo funciona, en tres líneas
        val como = LinearLayout(this).apply { orientation = LinearLayout.VERTICAL; setPadding(0, 20.px(), 0, 0) }
        como.addView(texto(22f, textoC).apply { text = "Cómo funciona"; typeface = anton; isAllCaps = true; setPadding(0, 0, 0, 6.px()) })
        como.addView(texto(15f, apagadoC).apply {
            setLineSpacing(0f, 1.2f)
            text = "Con la pantalla apagada y sin cobertura, la app:\n" +
                "•  sigue tu km con el GPS del móvil,\n" +
                "•  lanza cada aviso como una notificación (Mi Fitness, Zepp o Huawei Health la repiten en la pulsera),\n" +
                "•  guarda tu posición y la manda a la web cuando vuelve la cobertura."
        })
        // lo de la marca de ESTE móvil (antes, el consejo de Samsung salía en todos)
        consejoMovil().trim().takeIf { it.isNotEmpty() }?.let { como.addView(texto(15f, apagadoC).apply {
            setLineSpacing(0f, 1.2f); setPadding(0, 12.px(), 0, 0); text = it
        }) }
        como.addView(texto(15f, verdeC).apply {
            text = "Configurar a mano"; typeface = Typeface.DEFAULT_BOLD; gravity = Gravity.CENTER_VERTICAL; minimumHeight = 48.px()
            setPadding(0, 8.px(), 0, 0); setOnClickListener { aMano() }
            pulsable(this)
        })
        ayuda = como
        caja.addView(como)
        caja.addView(texto(13f, apagadoC).apply {
            text = "Versión " + (try { packageManager.getPackageInfo(packageName, 0).versionName } catch (e: Exception) { null } ?: "")
            setPadding(0, 8.px(), 0, 0)
        })
        vistaCarrera = ScrollView(this).apply { setBackgroundColor(fondoC); addView(caja) }
        pantallaRutas = RutasPantalla(this, prefs, { elegirPestana("carrera") },
            { titulo, texto, botones -> mostrar(titulo, texto, *botones.map { Boton(it.first, it.second) }.toTypedArray()) })
        // el botón de empezar o parar, siempre a mano
        botonGrande = boton("", false, 62) { carrera() }
        botonGrande.textSize = 24f
        abajo = FrameLayout(this).apply { setPadding(20.px(), 10.px(), 20.px(), 12.px()); addView(botonGrande, FrameLayout.LayoutParams(-1, -2)) }
        tabCarrera = pestana("Carrera", R.drawable.ic_carrera) { elegirPestana("carrera") }
        tabRutas = pestana("Rutas", R.drawable.ic_rutas) { elegirPestana("rutas") }
        val pestanas = LinearLayout(this).apply { orientation = LinearLayout.HORIZONTAL; setBackgroundColor(tarjetaC) }
        for (t in listOf(tabCarrera, tabRutas)) pestanas.addView(t.vista, LinearLayout.LayoutParams(0, -2, 1f))
        val contenido = FrameLayout(this).apply { addView(vistaCarrera); addView(pantallaRutas.vista) }
        setContentView(LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL; setBackgroundColor(fondoC)
            addView(contenido, LinearLayout.LayoutParams(-1, 0, 1f)); addView(abajo); addView(pestanas)
        })
        // con el seguimiento en marcha, siempre la carrera; si no, la última pestaña; la primera vez, la carrera
        // (la guía de preparación) salvo quien solo tiene servidor y ninguna carrera: para él, las rutas
        elegirPestana(
            if (Seguimiento.corriendo) "carrera"
            else prefs.getString("pestana", null) ?: if (prefs.getString("url", null) == null || plan() != null) "carrera" else "rutas")
        pedirPermisos()
        // al reabrirla desde Recientes, Android entrega otra vez el enlace con el que se abrió: podía ser el de una carrera vieja
        if ((intent?.flags ?: 0) and Intent.FLAG_ACTIVITY_LAUNCHED_FROM_HISTORY == 0) leerEnlace(intent)

        // la pantalla entra por partes (cabecera, guía, estado...) y los cambios se animan solos
        for (i in 0 until caja.childCount) {
            val v = caja.getChildAt(i)
            v.alpha = 0f; v.translationY = 16.px().toFloat()
            v.animate().alpha(1f).translationY(0f).setStartDelay(60L * i).setDuration(320).setInterpolator(DecelerateInterpolator()).start()
        }
        caja.layoutTransition = LayoutTransition().apply { enableTransitionType(LayoutTransition.CHANGING) }
    }

    override fun onNewIntent(i: Intent) { super.onNewIntent(i); leerEnlace(i) }
    override fun onResume() {
        super.onResume(); Seguimiento.hayRed(); reloj.post(repintar)
        if (Seguimiento.cortado(this)) mostrar("El seguimiento se cortó", "El móvil cerró la app o se reinició. Ahora mismo la web no recibe tu posición y no hay avisos.",
            Boton("Seguir la carrera") { retomarCortado = true; carrera() },
            Boton("Dejarlo parado") { retomarCortado = false; prefs.edit().putBoolean("en_marcha", false).apply() })
        // en marcha y sin GPS desde hace un minuto (Android lo relanzó sin ubicación): abrir la app lo recupera
        if (Seguimiento.corriendo && Seguimiento.ahoraReloj() - Seguimiento.ultimaLectura > 60_000)
            try { startForegroundService(Intent(this, Seguimiento::class.java)) } catch (e: Exception) {}
        // el plan al día cada vez que se abre con cobertura: así en la salida,
        // sin cobertura, va el último (sin diálogos si no hay red)
        val f = File(filesDir, "plan.json")
        if (!Seguimiento.corriendo && prefs.getString("url", null) != null &&
            System.currentTimeMillis() - f.lastModified() > 30 * 60_000L) bajarPlan(callado = true)
    }
    /** Se paró sin cobertura: lo guardado sale en cuanto se abre la app con red (antes se quedaba en el móvil para siempre). */
    private fun mandarLoQueQuede() {
        if (Seguimiento.corriendo || prefs.getString("url", null) == null || Seguimiento.bloqueado(this) ||
            Seguimiento.ahoraReloj() < Seguimiento.esperaHasta || Seguimiento.pendientes(this) == 0) return
        val c = applicationContext
        thread { Seguimiento.enviarCola(c) }
    }
    override fun onPause() { reloj.removeCallbacks(repintar); super.onPause() }
    override fun onDestroy() { dialogoAbierto?.dismiss(); super.onDestroy() }

    private var retomarCortado = false
    private var pestanaActual = "carrera"
    private fun elegirPestana(t: String) {
        pestanaActual = t
        prefs.edit().putString("pestana", t).apply()
        for ((v, nombre) in listOf<Pair<View, String>>(vistaCarrera to "carrera", pantallaRutas.vista to "rutas")) {
            val entra = t == nombre && v.visibility != View.VISIBLE
            v.visibility = if (t == nombre) View.VISIBLE else View.GONE
            if (entra) { v.alpha = 0f; v.animate().alpha(1f).setDuration(180).start() }
        }
        for ((p, nombre) in listOf(tabRutas to "rutas", tabCarrera to "carrera")) {
            val activa = t == nombre
            p.texto.setTextColor(if (activa) verdeC else apagadoC)
            p.texto.typeface = if (activa) Typeface.DEFAULT_BOLD else Typeface.DEFAULT
            p.icono.imageTintList = ColorStateList.valueOf(if (activa) verdeC else apagadoC)
            p.vista.isSelected = activa                 // para quien usa la app con lector de pantalla
        }
        ponerBoton()
        if (t == "rutas") pantallaRutas.mostrar()
    }

    private fun ponerBoton() { abajo.visibility = if (conBoton && pestanaActual == "carrera") View.VISIBLE else View.GONE }

    // «atrás» dentro de una ruta vuelve a la lista de rutas, no cierra la app
    override fun onBackPressed() {
        if (pestanaActual == "rutas" && pantallaRutas.atras()) return
        super.onBackPressed()
    }

    private fun hace(t: Long): String {
        val min = (System.currentTimeMillis() - t) / 60_000
        return when {
            min < 2 -> "ahora"
            min < 60 -> "hace $min min"
            min < 48 * 60 -> "hace ${min / 60} h"
            else -> "hace ${min / 1440} días"
        }
    }

    // ---------- piezas ----------
    private fun fondo(color: Int, radio: Int, borde: Int? = null) = GradientDrawable().apply {
        setColor(color); cornerRadius = (if (radio >= 10) 6 else radio).px().toFloat(); if (borde != null) setStroke(1.px(), borde)
    }
    private fun texto(tam: Float, color: Int) = TextView(this).apply { textSize = tam; setTextColor(color) }
    private fun fijar(v: TextView, t: String) { if (v.text.toString() != t) v.text = t }
    private fun filaDato(titulo: String): Dato {
        val txt = texto(17f, textoC).apply { typeface = Typeface.DEFAULT_BOLD }
        val cifra = texto(23f, textoC).apply { typeface = anton; maxLines = 1; setPadding(12.px(), 0, 0, 0) }
        val izq = LinearLayout(this).apply { orientation = LinearLayout.VERTICAL; addView(texto(14f, apagadoC).apply { text = titulo }); addView(txt) }
        return Dato(LinearLayout(this).apply {
            orientation = LinearLayout.HORIZONTAL; gravity = Gravity.BOTTOM; setPadding(0, 9.px(), 0, 9.px())
            addView(izq, LinearLayout.LayoutParams(0, -2, 1f)); addView(cifra)
        }, txt, cifra)
    }
    private fun pestana(nombre: String, icono: Int, accion: () -> Unit): Pestana {
        val i = ImageView(this).apply { setImageResource(icono) }
        val t = texto(13f, apagadoC).apply { text = nombre; setPadding(0, 3.px(), 0, 0) }
        return Pestana(LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL; gravity = Gravity.CENTER; minimumHeight = 62.px(); setPadding(0, 8.px(), 0, 8.px())
            addView(i, LinearLayout.LayoutParams(24.px(), 24.px())); addView(t, LinearLayout.LayoutParams(-2, -2))
            isClickable = true; setOnClickListener { accion() }; pulsable(this)
        }, i, t)
    }

    /** Se encoge un poco al pulsarlo: se nota que ha respondido. */
    private fun pulsable(v: View) {
        v.setOnTouchListener { vista, e ->
            when (e.actionMasked) {
                MotionEvent.ACTION_DOWN -> vista.animate().scaleX(0.97f).scaleY(0.97f).setDuration(80).start()
                MotionEvent.ACTION_UP, MotionEvent.ACTION_CANCEL -> vista.animate().scaleX(1f).scaleY(1f).setDuration(120).start()
            }
            false
        }
    }
    private fun boton(txt: String, principal: Boolean, alto: Int, accion: () -> Unit) = TextView(this).apply {
        text = txt; gravity = Gravity.CENTER; textSize = if (alto >= 56) 21f else 18f; typeface = anton; isAllCaps = true; isClickable = true
        setTextColor(if (principal) fondoC else textoC)
        background = fondo(if (principal) verdeC else tarjetaC, 16)
        minimumHeight = alto.px(); setPadding(14.px(), 12.px(), 14.px(), 12.px())
        setOnClickListener { accion() }
        pulsable(this)
    }

    private fun filaLista(ok: Boolean, txt: String, arreglo: () -> Unit) = LinearLayout(this).apply {
        orientation = LinearLayout.HORIZONTAL; gravity = Gravity.CENTER_VERTICAL; setPadding(0, 10.px(), 0, 10.px()); minimumHeight = 48.px()
        addView(TextView(this@MainActivity).apply {
            text = if (ok) "✓" else "!"; gravity = Gravity.CENTER; textSize = 14f; typeface = Typeface.DEFAULT_BOLD
            setTextColor(fondoC); background = fondo(if (ok) verdeC else ambarC, 11)
        }, LinearLayout.LayoutParams(24.px(), 24.px()).apply { rightMargin = 12.px() })
        addView(texto(15f, if (ok) textoC else ambarC).apply { text = txt }, LinearLayout.LayoutParams(0, -2, 1f))
        if (!ok) addView(texto(14f, verdeC).apply { text = "Ir ›"; typeface = Typeface.DEFAULT_BOLD })
        isClickable = true; setOnClickListener { arreglo() }
        pulsable(this)
    }

    // ---------- mensajes con el diseño de la app ----------
    private fun mostrar(titulo: String?, texto: String, vararg botones: Boton) = mostrarVista(titulo, texto, null, *botones)

    private fun mostrarVista(titulo: String?, texto: String, vista: View?, vararg botones: Boton): Dialog? {
        // la respuesta del servidor puede llegar con la pantalla ya cerrada: sin esto, la app se caía
        if (isFinishing || isDestroyed) return null
        dialogoAbierto?.dismiss()                       // uno solo a la vez
        val d = Dialog(this)
        d.requestWindowFeature(Window.FEATURE_NO_TITLE)
        val caja = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL; background = fondo(tarjetaC, 24); setPadding(22.px(), 22.px(), 22.px(), 18.px())
        }
        if (!titulo.isNullOrEmpty()) caja.addView(texto(26f, textoC).apply { text = titulo; typeface = anton; isAllCaps = true; setPadding(0, 0, 0, 10.px()) })
        caja.addView(texto(16f, Color.rgb(205, 212, 207)).apply { text = texto; setLineSpacing(0f, 1.18f) })
        if (vista != null) caja.addView(vista, LinearLayout.LayoutParams(-1, -2).apply { topMargin = 14.px() })
        botones.forEachIndexed { i, b ->
            val v = TextView(this).apply {
                text = b.texto; gravity = Gravity.CENTER; textSize = 19f; typeface = anton; isAllCaps = true; isClickable = true
                setTextColor(if (i == 0) fondoC else textoC)
                background = fondo(if (i == 0) verdeC else botonC, 16)
                minimumHeight = 52.px(); setPadding(14.px(), 12.px(), 14.px(), 12.px())
                setOnClickListener { d.dismiss(); b.accion() }
            }
            pulsable(v)
            caja.addView(v, LinearLayout.LayoutParams(-1, -2).apply { topMargin = if (i == 0) 20.px() else 8.px() })
        }
        // con desplazamiento: con letra grande o el móvil tumbado, los botones se quedaban fuera de la pantalla
        d.setContentView(ScrollView(this).apply { setPadding(20.px(), 0, 20.px(), 0); isVerticalScrollBarEnabled = false; addView(caja, FrameLayout.LayoutParams(-1, -2)) })
        d.window?.setBackgroundDrawable(ColorDrawable(Color.TRANSPARENT))
        d.window?.setLayout(-1, -2)
        d.window?.setWindowAnimations(android.R.style.Animation_Dialog)
        d.setOnDismissListener { if (dialogoAbierto === d) dialogoAbierto = null }
        dialogoAbierto = d
        d.show()
        return d
    }

    private fun dialogo(titulo: String?, t: String) { mostrar(titulo, t, Boton("Vale") {}) }

    // ---------- los pasos hasta «Todo listo» ----------
    private fun avisosActivados(): Boolean {
        val nm = getSystemService(NOTIFICATION_SERVICE) as NotificationManager
        return nm.areNotificationsEnabled() &&
            (nm.getNotificationChannel(Seguimiento.CANAL_AVISOS)?.importance ?: 0) >= NotificationManager.IMPORTANCE_DEFAULT
    }

    private fun pasos(plan: Plan?, url: String?): List<Paso> {
        val pm = getSystemService(POWER_SERVICE) as PowerManager
        val pb = pulsera()
        val lee = pb?.let { leeNotificaciones(it.first) }
        val subidas = plan?.subidas?.size ?: 0
        val pasada = plan != null && plan.yaPaso(System.currentTimeMillis())
        val conAvisos = plan != null && plan.avisos.isNotEmpty() && !pasada
        val avisosOn = avisosActivados()
        val pruebaOk = prefs.getBoolean("prueba_ok", false)
        val sinPulsera = prefs.getBoolean("sin_pulsera", false)
        val base = listOf(
            Paso(url != null,
                if (url != null) "Servidor: ${Uri.parse(url).host}" else "Sin conectar con el servidor",
                "Conecta la app con tu servidor",
                "En la web, pulsa «Conectar el móvil». Escanea el código con la cámara y pulsa «Abrir en la app».",
                "Abrir la cámara") { abrir(Intent(android.provider.MediaStore.INTENT_ACTION_STILL_IMAGE_CAMERA)) },
            Paso(conAvisos,
                when {
                    conAvisos -> "Plan: ${plan!!.avisos.size} avisos, $subidas " + (if (subidas == 1) "subida" else "subidas") +
                        " · guardado " + hace(File(filesDir, "plan.json").lastModified())
                    pasada -> "«${plan!!.nombre}» ya pasó: falta el plan de la siguiente"
                    plan != null -> "Plan sin avisos: falta la ruta en el panel"
                    else -> "Falta bajar el plan"
                },
                if (pasada) "Prepara la siguiente carrera" else "Baja el plan de la carrera",
                if (pasada) "«${plan!!.nombre}» ya pasó. Pon en el panel la ruta, el día y la hora de la próxima y baja su plan."
                else if (plan != null) "El plan no tiene avisos: sube la ruta en el panel (Mis carreras) y vuelve a bajarlo."
                else "Trae la ruta y los avisos al móvil, para que funcionen sin cobertura.",
                "Bajar el plan") { bajarPlan() },
            Paso(tiene(Manifest.permission.ACCESS_FINE_LOCATION) && gpsEncendido(),
                if (tiene(Manifest.permission.ACCESS_FINE_LOCATION) && !gpsEncendido()) "La ubicación del móvil está apagada" else "Ubicación precisa",
                if (tiene(Manifest.permission.ACCESS_FINE_LOCATION)) "Enciende la ubicación del móvil" else "Permite la ubicación precisa",
                "La app necesita el GPS para saber en qué km vas y lanzar cada aviso a tiempo.",
                if (tiene(Manifest.permission.ACCESS_FINE_LOCATION)) "Encender la ubicación" else "Permitir la ubicación") {
                if (tiene(Manifest.permission.ACCESS_FINE_LOCATION)) abrir(Intent(Settings.ACTION_LOCATION_SOURCE_SETTINGS))
                else if (shouldShowRequestPermissionRationale(Manifest.permission.ACCESS_FINE_LOCATION)) pedirPermisos() else ajustesApp()
            },
            Paso(avisosOn, if (avisosOn) "Notificaciones de avisos" else "Notificaciones apagadas",
                "Activa las notificaciones",
                "Los avisos son notificaciones del móvil: sin ellas no llega nada a la pulsera.",
                "Activar las notificaciones") { ajustesAvisos() },
            Paso(pm.isIgnoringBatteryOptimizations(packageName), "Sin ahorro de batería",
                "Quita el ahorro de batería a la app",
                "Con la pantalla apagada, Android duerme las apps para ahorrar. Si duerme esta, se pierden km y avisos.",
                "Quitar el ahorro") { sinAhorro() })
        // quien no lleva pulsera se quedaba para siempre en el paso 6, sin llegar a «Todo listo»
        if (sinPulsera) return base + Paso(true, "Sin pulsera: los avisos suenan en el móvil", "", "", "") {
            mostrar("¿Vas a usar pulsera o reloj?", "Los avisos le llegan a través de su app: Mi Fitness, Zepp o Huawei Health.",
                Boton("Sí, configurarla") { prefs.edit().putBoolean("sin_pulsera", false).apply(); pintar() }, Boton("No") {})
        }
        return base + listOf(
            Paso(pb != null && lee != false,
                when {
                    pb == null -> "Falta la app de la pulsera (Mi Fitness, Zepp o Huawei Health)"
                    lee == false -> "${pb.second} no puede leer las notificaciones"
                    else -> "App de la pulsera: ${pb.second}"
                },
                if (pb == null) "Instala la app de tu pulsera" else "Deja que ${pb.second} lea las notificaciones",
                if (pb == null) "Los avisos llegan a la pulsera a través de su app: Mi Fitness (Xiaomi), Zepp (Amazfit) o Huawei Health (Huawei)."
                else "Android solo deja que ${pb.second} pase las notificaciones a la pulsera si se lo permites tú.",
                if (pb == null) "Cómo instalarla" else "Dar el permiso") {
                if (pb == null) guiaPulsera(null) else accesoNotificaciones(pb)
            },
            Paso(pruebaOk,
                if (pruebaOk) "Aviso de prueba recibido en la pulsera" else "Aviso de prueba pendiente",
                "Prueba el aviso en la pulsera",
                "Pulsa el botón, bloquea el móvil y mira la pulsera." +
                    (if (pb != null && pb.second == "Huawei Health") " Si no llega: en Huawei Health, Dispositivos › tu reloj › Notificaciones › activa Sígueme CC (viene desactivada)."
                     else if (pb != null) " Si no llega, falta activar Sígueme CC dentro de ${pb.second}: viene desactivada." else ""),
                "Probar el aviso") { probarAviso() })
    }

    // ---------- estado ----------
    private fun pintar() {
        val plan = plan()
        val url = prefs.getString("url", null)
        val activo = Seguimiento.corriendo
        val pasos = pasos(plan, url)
        val siguiente = pasos.firstOrNull { !it.ok }
        fijar(carreraTxt, plan?.nombre ?: "Sígueme CC")
        // sin conectar ni plan, solo el paso que toca: el km a cero y «Empezar» no servían de nada
        val nueva = !activo && url == null && plan == null
        for (v in listOf(secundarios, comprobaciones)) v.visibility = if (nueva) View.GONE else View.VISIBLE
        conBoton = !nueva; ponerBoton()
        estadoCard.visibility = if (activo) View.VISIBLE else View.GONE
        ayuda.visibility = if (activo) View.GONE else View.VISIBLE

        // la guía: el siguiente paso, o «Todo listo»; no se enseña mientras se sigue la carrera
        guiaCard.visibility = if (activo) View.GONE else View.VISIBLE
        // parada sola al acabar, o a mano ya en meta
        val hecha = !activo && plan != null && plan.corrida(maxOf(prefs.getLong("acabada_t", 0), prefs.getLong("meta_t", 0)))
        guiaPaso.visibility = if (hecha) View.GONE else View.VISIBLE
        if (hecha) {
            fijar(guiaTitulo, "Carrera terminada")
            fijar(guiaTexto, "Tu recorrido está en la web. Cuando prepares la siguiente en el panel, pulsa «Actualizar plan».")
            guiaBoton.visibility = View.GONE; guiaOtro.visibility = View.GONE
        } else if (siguiente != null) {
            fijar(guiaPaso, "Paso ${pasos.indexOf(siguiente) + 1} de ${pasos.size}")
            fijar(guiaTitulo, siguiente.titulo); fijar(guiaTexto, siguiente.texto); fijar(guiaBoton, siguiente.boton)
            guiaBoton.visibility = View.VISIBLE
            guiaBoton.setOnClickListener { siguiente.accion() }
            // los dos últimos pasos son los de la pulsera
            val dePulsera = pasos.indexOf(siguiente) >= 5
            guiaOtro.visibility = if (url == null || dePulsera) View.VISIBLE else View.GONE
            fijar(guiaOtro, if (dePulsera) "No uso pulsera" else "Escribir la dirección a mano")
            guiaOtro.setOnClickListener { if (dePulsera) { prefs.edit().putBoolean("sin_pulsera", true).apply(); pintar() } else aMano() }
        } else {
            fijar(guiaPaso, "Todo listo")
            fijar(guiaTitulo, "Ya puedes salir")
            val n = plan?.avituallamientos?.size ?: 0
            fijar(guiaTexto, listOfNotNull(plan?.let { String.format(Locale("es", "ES"), "%.1f km", it.distancia) }, plan?.desnivel?.takeIf { it > 0 }?.let { "$it m D+" },
                if (n > 0) "$n " + (if (n == 1) "avituallamiento" else "avituallamientos") else null).joinToString(" · ") + "\nPulsa el botón media hora antes de la salida.")
            guiaBoton.visibility = View.GONE; guiaOtro.visibility = View.GONE
        }

        val meta = if (activo) prefs.getLong("meta_t", 0) else 0L
        val km = if (activo) prefs.getFloat("km", 0f).toDouble() else 0.0
        recorrido.visibility = if ((plan?.lat?.size ?: 0) > 1) View.VISIBLE else View.GONE
        recorrido.poner(plan, km, activo)
        fijar(kmTxt, String.format(Locale("es", "ES"), "%.1f", km))
        fijar(deTxt, when {
            plan == null -> "km"
            meta > 0 -> if (System.currentTimeMillis() - meta > 15 * 60_000) "Se para solo al mandar lo que queda"
                else "Se para solo a las " + java.text.SimpleDateFormat("HH:mm", Locale("es", "ES")).format(meta + 15 * 60_000)
            // el estado solo si dice algo que no sea el km (fuera de la ruta, sin GPS)
            activo -> String.format(Locale("es", "ES"), "de %.1f km", plan.distancia) + (prefs.getString("estado_km", null)
                ?.takeUnless { it.startsWith("Km ") }?.let { " · $it" } ?: if (prefs.contains("estado_km")) "" else " · buscando GPS…")
            else -> ""
        })
        if (activo) {
            val sig = plan?.siguiente(km)
            siguienteFila.vista.visibility = if (sig != null && meta == 0L) View.VISIBLE else View.GONE
            if (sig != null) { fijar(siguienteFila.texto, sig.first); fijar(siguienteFila.cifra, Plan.suelto(Plan.kmTxt(sig.second))) }
            val ultimo = prefs.getString("ultimo_aviso", null)
            fijar(ultimoFila.texto, ultimo?.let { Plan.renglones(it) } ?: "Esperando el primero…")
            ultimoFila.vista.visibility = if (meta == 0L) View.VISIBLE else View.GONE      // en meta seguía «Avituallamiento en 250 m»
            fijar(ultimoFila.cifra, if (ultimo != null && prefs.contains("aviso_km")) "km " + String.format(Locale("es", "ES"), "%.1f", prefs.getFloat("aviso_km", 0f)) else "")
        }

        val cola = Seguimiento.pendientes(this)
        val enviado = prefs.getLong("enviado_t", 0)
        val min = (System.currentTimeMillis() - enviado) / 60000
        val ultima = if (enviado == 0L || min < 1) "" else "Última posición, hace $min min"
        // cuadro grande: de un vistazo, si la web te está viendo o si el móvil está guardando los puntos sin red
        val (cabecera, colorTexto, colorFondo) = when {
            cola > 0 && url == null -> Triple("Falta conectar la web · $cola puntos guardados", fondoC, ambarC)
            cola > 0 && Seguimiento.bloqueado(this) -> Triple("La web no acepta las posiciones · $cola guardadas", fondoC, ambarC)
            !activo && cola > 0 -> Triple("Quedan $cola posiciones por mandar · salen solas al volver la red", fondoC, ambarC)
            activo && prefs.getBoolean("retirado", false) -> Triple("Retirado en la web · tu posición no se enseña. Si ya no corres, para el seguimiento", fondoC, ambarC)
            activo && enviado < prefs.getLong("empezar_t", 0) && !Seguimiento.sinEnviar(this) -> Triple("", apagadoC, fondoC)
            cola > 0 && Seguimiento.sinEnviar(this) && Seguimiento.servidorCaido -> Triple("La web no responde · $cola puntos guardados · se reintenta solo", fondoC, ambarC)
            cola > 0 && Seguimiento.sinEnviar(this) -> Triple("Sin red · $cola puntos guardados · se mandan solos al volver la red", fondoC, ambarC)
            // nada en la cola y nada enviado en 90 s: el GPS no da posiciones (decía «Enviando ✓» sin mandar nada)
            activo && Seguimiento.sinEnviar(this) -> Triple("Sin señal GPS · no se está mandando tu posición", fondoC, ambarC)
            activo -> Triple(ultima, apagadoC, fondoC)
            else -> Triple("", textoC, fondoC)
        }
        val mal = colorFondo == ambarC
        redTxt.setTextColor(colorTexto); redTxt.background = fondo(colorFondo, 12)
        if (mal) redTxt.setPadding(14.px(), 12.px(), 14.px(), 12.px()) else redTxt.setPadding(0, 0, 0, 0)
        fijar(estadoTxt, when {
            meta > 0 -> "En meta"
            activo && prefs.getBoolean("retirado", false) -> "Retirado"
            activo && mal -> "Sin enviar"
            activo -> if (enviado < prefs.getLong("empezar_t", 0)) "Conectando…" else "Enviando"
            else -> plan?.salida?.takeIf { it > System.currentTimeMillis() }?.let { java.text.SimpleDateFormat("EEE d MMM, HH:mm", Locale("es", "ES")).format(it) } ?: ""
        })
        estadoTxt.setTextColor(if (!activo) apagadoC else if (mal) ambarC else verdeC)
        estadoTxt.typeface = if (activo) Typeface.DEFAULT_BOLD else Typeface.DEFAULT
        fijar(redTxt, (cabecera + when {
            !activo -> ""
            prefs.getBoolean("empezar_pendiente", false) -> "\nLa web se pondrá en marcha en cuanto haya cobertura"
            meta > 0 && !mal -> ""                          // ya dice «En meta»: debajo seguía «Carrera en marcha»
            else -> prefs.getString("web_estado", null)?.takeIf { it.isNotBlank() }?.let { "\n" + it.replaceFirstChar { c -> c.uppercase() } } ?: ""
        }).trim())

        redTxt.visibility = if (redTxt.text.isNullOrBlank()) View.GONE else View.VISIBLE
        // verde solo cuando todo está listo (o ya se sigue): mientras faltan pasos, el verde es el de la guía
        val listo = siguiente == null
        fijar(botonGrande, if (activo) "Parar seguimiento" else "Empezar seguimiento")
        botonGrande.setTextColor(if (activo) rojoC else if (listo && !hecha) fondoC else textoC)
        // parar, relleno en rojo apagado; empezar, el verde de la web
        botonGrande.background = if (activo) fondo(rojoFondoC, 18) else fondo(if (listo && !hecha) verdeC else tarjetaC, 18)

        // en marcha, solo lo que falla; con todo listo, tres líneas; si falta algo, la lista entera
        val filas = when {
            activo -> pasos.filter { !it.ok }
            !listo -> pasos
            else -> listOf(lineaOk("GPS y permisos") { ajustesApp() },
                lineaOk("Web conectada · plan guardado " + hace(File(filesDir, "plan.json").lastModified())) { bajarPlan() },
                if (prefs.getBoolean("sin_pulsera", false)) pasos.last() else lineaOk("Avisos en la pulsera", pasos.last().accion))
        }
        // solo se reconstruyen si cambian (y así no parpadean cada 2 s)
        val firma = filas.joinToString("|") { "${it.ok}:${it.fila}" }
        if (firma != firmaLista) {
            firmaLista = firma
            lista.removeAllViews()
            filas.forEach { lista.addView(filaLista(it.ok, it.fila, it.accion)) }
        }
    }
    private fun lineaOk(txt: String, accion: () -> Unit) = Paso(true, txt, "", "", "", accion)

    /** El permiso puede estar dado y la ubicación apagada en los ajustes rápidos: el seguimiento arrancaba y no salía ni un punto. */
    private fun gpsEncendido() = (getSystemService(LOCATION_SERVICE) as LocationManager).isProviderEnabled(LocationManager.GPS_PROVIDER)
    private fun tiene(permiso: String) = checkSelfPermission(permiso) == PackageManager.PERMISSION_GRANTED

    // ---------- acciones ----------
    /** El QR del panel abre app.html, que abre siguemecc://config?u=…&id=… */
    private fun leerEnlace(i: Intent?) {
        val d = i?.data ?: return
        if (d.scheme != "siguemecc" || !d.isHierarchical) return
        val u = d.getQueryParameter("u")?.trimEnd('/') ?: return
        val id = d.getQueryParameter("id") ?: return
        setIntent(Intent(this, MainActivity::class.java))       // no volver a preguntar al girar la pantalla
        configurar(u, id)
    }

    private fun configurar(u: String, id: String, escrito: Boolean = false) {
        val uri = Uri.parse(u)
        val host = uri.host
        // solo https: Android no deja mandar datos sin cifrar, y así no van en claro; y solo el dominio, sin ruta ni parámetros
        if (!u.startsWith("https://") || host.isNullOrBlank() || id.length < 8
            || !(uri.path.isNullOrEmpty() || uri.path == "/") || uri.query != null || uri.fragment != null) {
            val que = "La dirección es solo el dominio, con https://, y el identificador tiene que ser el que enseña el panel."
            if (escrito) mostrar("Configuración no válida", que, Boton("Corregir") { aMano(u, id) }, Boton("Cancelar") {})
            else dialogo("Configuración no válida", que)
            return
        }
        val otro = prefs.getString("url", null) != null && (prefs.getString("url", null) != u || prefs.getString("id", null) != id)
        if (otro && Seguimiento.corriendo) {
            dialogo("Hay un seguimiento en marcha", "Páralo antes de cambiar de carrera: si no, sus posiciones irían a la nueva.")
            return
        }
        val quedan = if (otro) Seguimiento.pendientes(this) else 0
        mostrar("¿Usar este servidor?", "Tu posición se mandará a:\n\n$host\n\nMientras corres la ve cualquiera que entre en esa web. Qué se guarda y cómo borrarlo: $host/privacidad\n\nIdentificador: ${id.take(8)}…" +
                (if (quedan > 0) "\n\nSe borran $quedan posiciones de la carrera anterior que aún no se habían mandado." else ""),
            Boton("Sí, usarlo") {
                val e = prefs.edit().putString("url", u).putString("id", id).remove("bloqueado_hasta").remove("malos")
                if (otro) {      // nada de la carrera anterior: ni sus posiciones, ni su plan, ni su km
                    e.remove("km").remove("km_t").remove("aviso").remove("meta_t").remove("ultimo_aviso").remove("estado_km").remove("web_estado").remove("empezar_pendiente").remove("aviso_km").remove("retirado").remove("en_marcha").remove("acabada_t")
                    if (prefs.getString("url", null) != u) File(filesDir, "rutas.json").delete()      // las rutas eran del otro sitio
                    File(filesDir, "cola.jsonl").delete(); File(filesDir, "plan.json").delete()
                }
                e.apply()
                bajarPlan()
            }, Boton("No") {})
    }

    private var bajando = false
    private var verResultado = false      // alguien pulsó: enseñar el resultado aunque ya fuera bajando callado
    private fun bajarPlan(callado: Boolean = false) {
        val url = prefs.getString("url", null)
        val id = prefs.getString("id", null)
        if (url == null || id == null) {
            if (!callado) dialogo("Falta conectar la app", "Escanea antes el código QR del panel («Conectar el móvil») o escribe la dirección a mano.")
            return
        }
        if (!callado) { verResultado = true; fijar(estadoTxt, "Bajando el plan…") }
        if (bajando) return
        bajando = true
        thread {
            val (titulo, msg) = try {
                val (codigo, txt) = Seguimiento.post("$url/api/plan", JSONObject().put("device_id", id).toString())
                // mientras bajaba se conectó otra carrera: este plan ya no es el suyo
                if (url != prefs.getString("url", null) || id != prefs.getString("id", null)) {
                    runOnUiThread { bajando = false; if (!isFinishing && !isDestroyed) bajarPlan(!verResultado) }
                    return@thread
                }
                when (codigo) {
                    200 -> {
                        val plan = Plan(txt)                      // si no se entiende, no se guarda
                        Seguimiento.escribirSeguro(File(filesDir, "plan.json"), txt)
                        Seguimiento.desbloquear(this)             // el servidor nos reconoce
                        // a mitad de carrera (Android cerró la app y se vuelve a abrir) NO se
                        // pone el km a 0: sin ruta desde ahí no habría más avisos
                        if (!Seguimiento.corriendo && System.currentTimeMillis() - prefs.getLong("km_t", 0) > 6 * 3600_000L)
                            prefs.edit().putFloat("km", 0f).putInt("aviso", 0).apply()
                        "Plan listo" to "${plan.nombre}: ${plan.avisos.size} avisos guardados en el móvil. Ya puedes ir sin cobertura."
                    }
                    403 -> if (!txt.contains("identificador")) "La red rechazó la petición" to "Prueba otra vez en unos minutos, o con otra conexión." else "La app no está conectada" to "El servidor no reconoce el identificador: vuelve a escanear el código del panel."
                    429 -> "Demasiados intentos" to "Espera 15 minutos antes de volver a probar."
                    else -> "No se pudo bajar el plan" to "El servidor contestó $codigo."
                }
            } catch (e: org.json.JSONException) { "No se pudo leer el plan" to "La respuesta no es la del servidor. Si estás en un wifi que pide iniciar sesión, ábrelo antes en el navegador."
            } catch (e: Exception) { "Sin conexión" to "No hay conexión con el servidor. Prueba otra vez cuando tengas cobertura." }
            runOnUiThread {
                bajando = false
                val ver = verResultado; verResultado = false
                if (!isFinishing && !isDestroyed) { pintar(); if (ver) dialogo(titulo, msg) }
            }
        }
    }

    private fun probarAviso() {
        // 5 s para apagar la pantalla: Zepp y Mi Fitness suelen pasar los avisos
        // solo con el móvil bloqueado, como irá en carrera. Es un aviso de verdad
        // (el mismo diseño que los de la carrera) para ver cómo se ve en la pulsera.
        // con la pantalla apagada Android duerme la CPU: sin esto el aviso salía al volver a encenderla
        (getSystemService(POWER_SERVICE) as PowerManager).newWakeLock(PowerManager.PARTIAL_WAKE_LOCK, "sigueme:prueba").acquire(10_000)
        reloj.postDelayed({
            Seguimiento.notificar(this, "Prueba: subida larga en 300 m", "2,3 km · 9 % · +210 m\nSi lo ves en la pulsera, los avisos funcionan.")
        }, 5000)
        prefs.edit().putLong("prueba_t", System.currentTimeMillis()).putBoolean("prueba_preguntar", true).apply()
        pintar()
        val botones = mutableListOf(Boton("Vale") {})
        pulsera()?.let { p -> packageManager.getLaunchIntentForPackage(p.first)?.let { li -> botones.add(Boton("Abrir ${p.second}") { abrir(li) }) } }
        mostrar("Aviso de prueba en 5 segundos", "Bloquea el móvil y mira la pulsera. Cuando vuelvas aquí te preguntaré si llegó.", *botones.toTypedArray())
    }

    private fun preguntarPrueba() {
        // la marca se quita al CONTESTAR: si otro mensaje tapa la pregunta, vuelve a salir
        val pb = pulsera()
        val listo = { prefs.edit().putBoolean("prueba_preguntar", false).apply() }
        mostrar("¿Te llegó el aviso a la pulsera?", "Era una prueba: «Subida larga en 300 m».",
            Boton("Sí, llegó") { listo(); prefs.edit().putBoolean("prueba_ok", true).apply(); pintar() },
            Boton("No llegó") { listo(); guiaPulsera(pb) },
            Boton("Más tarde") { listo() })?.setCancelable(false)
    }

    /** Lo que casi siempre falla: en Mi Fitness (y en Zepp) cada app viene DESACTIVADA por defecto. */
    private fun guiaPulsera(pb: Pair<String, String>?) {
        if (pb == null) {
            mostrar("Falta la app de la pulsera",
                "Los avisos llegan a la pulsera a través de su app:\n\n•  Xiaomi Smart Band → Mi Fitness\n•  Amazfit → Zepp\n•  Huawei → Huawei Health\n\nInstálala y enlaza la pulsera.",
                Boton("Instalar Mi Fitness") { tienda("com.xiaomi.wearable") },
                Boton("Instalar Zepp") { tienda("com.huami.watch.hmwatchmanager") },
                Boton("Instalar Huawei Health") { tienda("com.huawei.health") },
                Boton("Cerrar") {})
            return
        }
        val botones = mutableListOf(Boton("Probar el aviso otra vez") { probarAviso() })
        packageManager.getLaunchIntentForPackage(pb.first)?.let { li -> botones.add(0, Boton("Abrir ${pb.second}") { abrir(li) }) }
        botones.add(Boton("Cerrar") {})
        mostrar("Activar Sígueme CC en ${pb.second}",
            "${pb.second} trae cada app DESACTIVADA por defecto. Para activarla:\n\n" +
                "1.  Abre ${pb.second} y entra en los ajustes de tu pulsera (Dispositivo).\n" +
                "2.  Busca «Notificaciones» o «Alertas de apps».\n" +
                "3.  Busca «Sígueme CC» en la lista y actívala.\n" +
                "4.  Vuelve aquí y prueba el aviso.\n\n" +
                "Si no sale en la lista, pulsa antes «Probar aviso» una vez: la lista solo enseña las apps que ya han mandado una notificación. " +
                "Los nombres de los menús cambian un poco según la versión." + consejoMarca(pb.second) + consejoMovil(),
            *botones.toTypedArray())
    }

    /** Lo que suele fallar en cada marca de pulsera o reloj. */
    private fun consejoMarca(app: String): String = when (app) {
        "Mi Fitness" -> "\n\nXiaomi Smart Band (8, 8 Pro…): en Mi Fitness deja las notificaciones de apps activadas y pon Mi Fitness SIN restricciones de batería (Ajustes de Android → Apps → Mi Fitness → Batería) y con «Inicio automático». En la banda, sin «No molestar» ni modo sueño."
        "Huawei Health" -> "\n\nHuawei: en Huawei Health activa las notificaciones de la app y deja Huawei Health sin restricciones de batería."
        "Zepp", "Zepp Life" -> "\n\nAmazfit: en Zepp → tu reloj → Notificaciones y recordatorios → Notificaciones de apps → Sígueme CC. Deja Zepp sin restricciones de batería."
        else -> ""
    }

    /** Móviles que cierran las apps en segundo plano aunque se lo pidas: lo que hay que tocar. */
    private fun consejoMovil(): String = when (Build.MANUFACTURER.lowercase(Locale.ROOT)) {
        "xiaomi", "redmi", "poco" -> "\n\nEn móviles Xiaomi (HyperOS o MIUI) el sistema mata las apps en segundo plano: en Ajustes → Apps → Sígueme CC activa «Inicio automático» y pon el ahorro de batería en «Sin restricciones»."
        "samsung" -> "\n\nEn móviles Samsung: Ajustes → Batería → Límites de uso en segundo plano → «Apps que nunca se suspenden» → añade Sígueme CC."
        "huawei", "honor" -> "\n\nEn móviles Huawei u Honor: Ajustes → Batería → Inicio de aplicaciones → Sígueme CC → gestionar a mano y activa las tres opciones."
        else -> ""
    }

    private fun accesoNotificaciones(pb: Pair<String, String>) {
        mostrar("${pb.second} necesita acceso a las notificaciones",
            "Android deja que ${pb.second} lea las notificaciones del móvil solo si tú se lo permites. Activa ${pb.second} en la lista que se abre.",
            Boton("Abrir la lista") { abrir(Intent(Settings.ACTION_NOTIFICATION_LISTENER_SETTINGS)) },
            Boton("Cerrar") {})
    }

    private fun tienda(p: String) {
        try { startActivity(Intent(Intent.ACTION_VIEW, Uri.parse("market://details?id=$p"))) }
        catch (e: Exception) { abrir(Intent(Intent.ACTION_VIEW, Uri.parse("https://play.google.com/store/apps/details?id=$p"))) }
    }

    private fun abrir(i: Intent) {
        try { startActivity(i) } catch (e: Exception) { dialogo("No se pudo abrir", "Ábrelo a mano desde el menú de apps del móvil.") }
    }

    private fun carrera() {
        val servicio = Intent(this, Seguimiento::class.java)
        if (Seguimiento.corriendo) {
            mostrar("¿Parar el seguimiento?", "La web deja de recibir tu posición y la app deja de lanzar avisos.",
                Boton("Parar") {
                    prefs.edit().putBoolean("en_marcha", false).apply()
                    stopService(servicio)
                    reloj.postDelayed({ pintar() }, 300)
                },
                Boton("Seguir") {})
            return
        }
        if (!tiene(Manifest.permission.ACCESS_FINE_LOCATION)) {
            pedirPermisos()
            // denegada dos veces, Android ya no pregunta: hace falta el camino a los ajustes
            mostrar("Falta la ubicación", "Permite la ubicación precisa para que la app sepa en qué km vas. Si Android no te pregunta, actívala en los ajustes: Permisos → Ubicación.",
                Boton("Abrir ajustes") { ajustesApp() }, Boton("Vale") {})
            return
        }
        if (LocationManager.GPS_PROVIDER !in (getSystemService(LOCATION_SERVICE) as LocationManager).allProviders) {
            mostrar("Este aparato no tiene GPS", "Sin él no se puede saber por dónde vas. Usa otro móvil para el seguimiento.", Boton("Vale") {})
            return
        }
        if (!gpsEncendido()) {
            mostrar("Ubicación apagada", "El GPS del móvil está apagado: la web no te vería y no habría avisos.",
                Boton("Encenderla") { abrir(Intent(Settings.ACTION_LOCATION_SOURCE_SETTINGS)) }, Boton("Ahora no") {})
            return
        }
        // el modo de ahorro de energía apaga el GPS con la pantalla bloqueada en muchos móviles
        if ((getSystemService(POWER_SERVICE) as PowerManager).isPowerSaveMode && !conAhorroOk) {
            mostrar("Ahorro de energía activado", "Con la pantalla apagada puede cortar el GPS y dejarte sin seguimiento. Quítalo hasta llegar a meta.",
                Boton("Quitarlo") { abrir(Intent(Settings.ACTION_BATTERY_SAVER_SETTINGS)) },
                Boton("Empezar igual") { conAhorroOk = true; carrera() })
            return
        }
        // sin notificaciones no llega nada a la pulsera: mejor saberlo en casa
        if (!avisosActivados() && !sinAvisosOk) {
            mostrar("Notificaciones apagadas", "Sin ellas no llegará ningún aviso a la pulsera.",
                Boton("Activarlas") { ajustesAvisos() },
                Boton("Empezar igual") { sinAvisosOk = true; carrera() })
            return
        }
        if (plan() == null) {
            mostrar("Sin plan de avisos", "Solo se mandará la posición, sin avisos de subidas ni avituallamientos. ¿Empezar igual?",
                Boton("Empezar igual") { arrancar(servicio) }, Boton("No") {})
            return
        }
        arrancar(servicio)
    }

    private fun arrancar(servicio: Intent) {
        if (retomarCortado) { retomarCortado = false; arrancar(servicio, true); return }
        // se paró hace poco y sin llegar a meta: ¿es la misma carrera (parada sin querer) o una nueva?
        val km = prefs.getFloat("km", 0f)
        val reciente = System.currentTimeMillis() - prefs.getLong("km_t", 0) < 6 * 3600_000L && !prefs.contains("meta_t")
        if (reciente && km > 0.5f) {
            val t = String.format(Locale("es", "ES"), "%.1f", km)
            mostrar("¿Seguir donde ibas?", "El último seguimiento se quedó en el km $t.",
                Boton("Seguir desde el km $t") { arrancar(servicio, true) },
                Boton("Empezar de cero") { arrancar(servicio, false) })
        } else arrancar(servicio, false)
    }

    private fun arrancar(servicio: Intent, retomar: Boolean) {
        val e = prefs.edit().putBoolean("empezar_pendiente", true).putBoolean("en_marcha", true).remove("retirado").remove("acabada_t").putLong("empezar_t", System.currentTimeMillis()).remove("web_estado")
        if (!retomar) e.putFloat("km", 0f).putInt("aviso", 0).remove("aviso_km").remove("ultimo_aviso").remove("estado_km").remove("meta_t").remove("km_t")
        e.apply()
        startForegroundService(servicio)
        reloj.postDelayed({ pintar() }, 500)
        // la carrera también en la web, sin abrir el panel (y el plan al día)
        thread {
            val msg = Seguimiento.empezarEnLaWeb(this)
            reloj.postDelayed({
                pintar()
                if (!Seguimiento.corriendo) return@postDelayed        // se paró mientras contestaba la web
                dialogo("Seguimiento en marcha", (msg ?: if (Seguimiento.bloqueado(this)) "La web no acepta ahora las posiciones de este móvil: se guardan y se reintenta. Si sigue así, vuelve a escanear el código del panel."
                    else if (Seguimiento.servidorCaido) "La web no responde ahora mismo: se reintenta sola."
                    else "Sin cobertura ahora mismo: la web se pondrá en marcha sola en cuanto la haya.") +
                    "\n\nYa puedes guardar el móvil: la app sigue sola con la pantalla apagada.")
            }, 700)
        }
    }

    private fun sinAhorro() {
        val pm = getSystemService(POWER_SERVICE) as PowerManager
        if (pm.isIgnoringBatteryOptimizations(packageName)) { dialogo("Ya está", "La app ya está sin ahorro de batería."); return }
        abrir(Intent(Settings.ACTION_REQUEST_IGNORE_BATTERY_OPTIMIZATIONS, Uri.parse("package:$packageName")))
    }

    private fun ajustesApp() {
        abrir(Intent(Settings.ACTION_APPLICATION_DETAILS_SETTINGS, Uri.parse("package:$packageName")))
    }

    private fun ajustesAvisos() {
        // con la app entera bloqueada, la pantalla del canal sale sin interruptor: primero la de la app
        if (!(getSystemService(NOTIFICATION_SERVICE) as android.app.NotificationManager).areNotificationsEnabled()) {
            abrir(Intent(Settings.ACTION_APP_NOTIFICATION_SETTINGS).putExtra(Settings.EXTRA_APP_PACKAGE, packageName)); return
        }
        abrir(Intent(Settings.ACTION_CHANNEL_NOTIFICATION_SETTINGS)
            .putExtra(Settings.EXTRA_APP_PACKAGE, packageName).putExtra(Settings.EXTRA_CHANNEL_ID, Seguimiento.CANAL_AVISOS))
    }

    private fun aMano(u: String = prefs.getString("url", "") ?: "", i: String = prefs.getString("id", "") ?: "") {
        fun campo(pista: String, valor: String, tipo: Int) = EditText(this).apply {
            hint = pista; setText(valor); inputType = tipo; textSize = 16f; setSingleLine()
            setTextColor(textoC); setHintTextColor(apagadoC)
            background = fondo(campoC, 14); setPadding(16.px(), 14.px(), 16.px(), 14.px())
        }
        val url = campo("https://tu-dominio", u, InputType.TYPE_CLASS_TEXT or InputType.TYPE_TEXT_VARIATION_URI)
        val id = campo("Identificador", i, InputType.TYPE_CLASS_TEXT)
        val caja = LinearLayout(this).apply { orientation = LinearLayout.VERTICAL }
        caja.addView(url); caja.addView(id, LinearLayout.LayoutParams(-1, -2).apply { topMargin = 10.px() })
        mostrarVista("Configurar a mano", "La dirección y el identificador salen en el panel, en «Conectar el móvil».", caja,
            Boton("Guardar") {
                val dir = url.text.toString().trim().trimEnd('/')
                configurar(if ("://" in dir) dir else "https://$dir", id.text.toString().trim(), escrito = true)
            },
            Boton("Cancelar") {})
    }

    private fun pedirPermisos() {
        val faltan = mutableListOf(Manifest.permission.ACCESS_FINE_LOCATION, Manifest.permission.ACCESS_COARSE_LOCATION)
        if (Build.VERSION.SDK_INT >= 33) faltan += Manifest.permission.POST_NOTIFICATIONS
        faltan.removeAll { tiene(it) }
        if (faltan.isNotEmpty()) requestPermissions(faltan.toTypedArray(), 1)
    }
}
