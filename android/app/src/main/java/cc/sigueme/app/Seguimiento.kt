package cc.sigueme.app

import android.app.Notification
import android.app.NotificationChannel
import android.app.NotificationManager
import android.app.PendingIntent
import android.app.Service
import android.content.Context
import android.content.Intent
import android.content.pm.ServiceInfo
import android.location.Location
import android.net.ConnectivityManager
import android.net.Network
import android.location.LocationListener
import android.location.LocationManager
import android.os.BatteryManager
import android.os.Build
import android.os.IBinder
import android.os.Looper
import android.os.PowerManager
import android.os.SystemClock
import org.json.JSONArray
import org.json.JSONObject
import java.io.File
import java.net.HttpURLConnection
import java.net.URL
import java.text.SimpleDateFormat
import java.util.Date
import java.util.Locale
import java.util.TimeZone
import java.util.concurrent.Executors
import java.util.concurrent.atomic.AtomicBoolean

/** Servicio en primer plano: GPS del móvil cada 5 s, avisos locales (sin
 *  cobertura) y cola de posiciones que se manda a la web cuando hay red. */
class Seguimiento : Service(), LocationListener {
    private lateinit var lm: LocationManager
    private var cierre: PowerManager.WakeLock? = null
    private var plan: Plan? = null
    private val red = Executors.newSingleThreadExecutor()
    private var ultimoEnvio = 0L
    private var ultimoAviso = 0L
    private var ultimaFija = 0L
    private var sinEncajar = 0            // lecturas seguidas sin sitio en la ruta
    private var avisadoSinGps = false
    private var relanzado = false         // lo revivió Android por su cuenta, sin abrir la app
    private val salida = Plan.Salida()
    private var antesDelSalto = -1.0      // km de antes de un salto grande hacia delante, por si no era de verdad
    private var salto = 0.0
    private var desfase = 0L              // lo que va mal la hora del móvil respecto a la del GPS (puesta a mano): sin esto, ni km ni avisos
    private val vigia = android.os.Handler(Looper.getMainLooper())
    // el GPS se calla (el móvil lo duerme, muy tapado): antes, ni un aviso y la familia veía «sin señal» sin saberlo él
    private val mirarGps = object : Runnable {
        override fun run() {
            // sin una sola lectura del GPS (en casa, bajo techo) no se miraba nada de esto y el seguimiento no se paraba nunca
            if (tocaParar(pendientes(this@Seguimiento))) return
            if (!avisadoSinGps && ahoraReloj() - ultimaLectura > 3 * 60_000) {
                avisadoSinGps = true
                // relanzado por Android, sacar el móvil no arregla nada: hasta que se abra la app no le da la ubicación
                avisar(this@Seguimiento, if (relanzado) "Seguimiento cortado · el móvil cerró la app: ábrela para seguir"
                    else "Sin señal GPS · saca el móvil o mira que la ubicación esté encendida", id = SIN_GPS)
                // la fija solo cambiaba con cada lectura: se quedaba en «Km 5,2 · Posición enviada»
                nm().notify(FIJA, fija(if (relanzado) "Abre Sígueme CC" else "Sin señal GPS", "No se está mandando tu posición")); ultimaFija = 0L
            }
            vigia.postDelayed(this, 60_000)
        }
    }
    private var planCargado = 0L          // fecha de plan.json: si cambia, se recarga en marcha
    // vuelve la cobertura: fuera la espera y la cola sale ya, sin esperar al siguiente intento
    private val alVolverLaRed = object : ConnectivityManager.NetworkCallback() {
        override fun onAvailable(network: Network) {
            hayRed()
            val c = applicationContext
            try { red.execute { enviarCola(c) } } catch (_: Exception) {}
        }
    }

    override fun onBind(intent: Intent?): IBinder? = null

    override fun onCreate() {
        super.onCreate()
        canales(this)
        recargarPlan()
        // ⚠️ Si Android relanza el servicio desde segundo plano (lo mató por memoria),
        // en Android 14 puede no dejar arrancarlo: fuera limpio, sin bucle de cierres
        try { alFrente() } catch (e: Exception) {
            avisar(this, "Seguimiento detenido · abre Sígueme CC y pulsa EMPEZAR")
            stopSelf(); return
        }
        corriendo = true
        // con la pantalla apagada Android duerme la CPU entre lectura y lectura del
        // GPS: sin esto, la cola tardaba en salir al volver la cobertura. Cuesta algo
        // de batería; se prefiere a que la familia no vea la posición.
        cierre = (getSystemService(POWER_SERVICE) as PowerManager)
            .newWakeLock(PowerManager.PARTIAL_WAKE_LOCK, "sigueme:carrera").apply { acquire(maxOf(16 * 3600_000L, finMaximo() - System.currentTimeMillis())) }
        try { (getSystemService(CONNECTIVITY_SERVICE) as ConnectivityManager).registerDefaultNetworkCallback(alVolverLaRed) } catch (_: Exception) {}
        ultimaLectura = ahoraReloj()
        vigia.postDelayed(mirarGps, 60_000)
        lm = getSystemService(LOCATION_SERVICE) as LocationManager
        pedirGps()
    }

    private fun alFrente() {
        val n = fija("Siguiendo la carrera", plan?.nombre ?: "Sin plan: solo se manda la posición")
        if (Build.VERSION.SDK_INT >= 29) startForeground(FIJA, n, ServiceInfo.FOREGROUND_SERVICE_TYPE_LOCATION)
        else startForeground(FIJA, n)
    }

    private fun pedirGps() {
        try {
            lm.requestLocationUpdates(LocationManager.GPS_PROVIDER, 5000L, 0f, this, Looper.getMainLooper())
        } catch (e: SecurityException) {
            avisar(this, "Seguimiento detenido · falta el permiso de ubicación precisa")
            stopSelf()
        } catch (e: IllegalArgumentException) {          // una tableta sin GPS: la app se cerraba sin decir por qué
            avisar(this, "Seguimiento detenido · este aparato no tiene GPS")
            prefs(this).edit().putBoolean("en_marcha", false).apply()
            stopSelf()
        }
    }

    /** Hasta cuándo sigue como mucho: sin plan, 14 h desde EMPEZAR. */
    private fun finMaximo(): Long = finMaximo(this, plan, desfase)

    /** Lo que para el seguimiento solo: el límite de la carrera, o 15 min después de meta. */
    private fun tocaParar(pend: Int): Boolean {
        val ahora = System.currentTimeMillis()
        val meta = prefs(this).getLong("meta_t", 0)
        val pasada = ahora > finMaximo()
        if (!pasada && !(meta > 0 && acabada(ahora - meta, pend))) return false
        if (pasada) avisar(this, "Seguimiento parado · pasó el límite de la carrera")
        // la web no admite lo de hace más de un día: si nadie abre la app, esas posiciones se pierden
        if (pend > 0) avisar(this, "Quedan $pend posiciones por mandar · abre la app hoy, con cobertura")
        prefs(this).edit().remove("km_t").remove("meta_t").putLong("acabada_t", ahora).putBoolean("en_marcha", false).apply()      // acabada: la próxima, desde cero
        stopSelf()
        return true
    }

    // si Android mata el proceso, que lo vuelva a arrancar en cuanto pueda. ⚠️ Relanzado así, desde segundo plano, Android 11
    // o más no le da la ubicación: al abrir la app se le llama otra vez (onResume) y aquí vuelve a pedirla, ya con permiso
    override fun onStartCommand(intent: Intent?, flags: Int, startId: Int): Int {
        // sin «intent» es Android quien lo revive: la ubicación se da por perdida ya, para decirlo en un minuto y pedirla nada más abrir la app
        relanzado = intent == null
        if (relanzado) ultimaLectura = 0L
        if (corriendo && ::lm.isInitialized) try { alFrente(); pedirGps() } catch (e: Exception) {}
        return START_STICKY
    }

    /** ⚠️ Solo se da por cargado si se entiende: leer un plan.json a medio escribir
     *  dejaba la app sin avisos toda la carrera. Si falla, se queda el anterior. */
    private fun recargarPlan() {
        val f = File(filesDir, "plan.json")
        if (f.lastModified() == planCargado) return
        cargarPlan(this)?.let {
            plan = it; planCargado = f.lastModified()
            val p = prefs(this)
            if (p.getInt("aviso", 0) > 0 && p.contains("aviso_km")) p.edit().putInt("aviso", it.avisoHasta(p.getFloat("aviso_km", 0f).toDouble())).apply()
        }
    }

    override fun onDestroy() {
        corriendo = false
        vigia.removeCallbacks(mirarGps)
        nm().cancel(FUERA)
        nm().cancel(SIN_GPS)                  // parado: «Sin señal GPS» se quedaba en las notificaciones
        // PARAR: la web ya no se pone en marcha. ⚠️ Salvo que haya posiciones sin mandar: corrida entera sin cobertura, llegaban sin el
        // «empezar» y la web se quedaba en «Sin iniciar»
        if (pendientes(this) == 0) prefs(this).edit().putBoolean("empezar_pendiente", false).apply()
        try { (getSystemService(CONNECTIVITY_SERVICE) as ConnectivityManager).unregisterNetworkCallback(alVolverLaRed) } catch (_: Exception) {}
        if (!::lm.isInitialized) { super.onDestroy(); return }
        try { lm.removeUpdates(this) } catch (_: Exception) {}
        cierre?.let { if (it.isHeld) it.release() }
        val c = applicationContext
        // parado en un valle y el móvil al bolsillo: lo guardado esperaba a que alguien abriera la app y, pasado un día, la web ya no lo quería
        if (pendientes(c) > 0) MandarPendientes.programar(c)
        red.execute { enviarCola(c) }        // lo que quede, si hay red
        red.shutdown()
        super.onDestroy()
    }

    override fun onLocationChanged(l: Location) {
        if (l.hasAccuracy() && l.accuracy > 100) return          // arranque en frío, túneles
        val p = prefs(this)
        // ⚠️ ANTES de apuntar este punto: contándolo, la cola nunca estaba a 0 y el seguimiento no se paraba solo en meta
        val pend = pendientes(this)
        recargarPlan()
        val ahora = System.currentTimeMillis()
        ultimaLectura = ahoraReloj(); relanzado = false
        val reloj = ahoraReloj()             // para las esperas entre avisos y envíos: la hora del móvil puede dar un salto atrás y las paraba
        if (avisadoSinGps) { avisadoSinGps = false; nm().cancel(SIN_GPS) }
        desfase = (l.time - ahora).takeIf { l.time > 0 && Math.abs(it) in 120_000L..12 * 3600_000L } ?: 0L
        // retirado y sin pulsar PARAR, o en meta hace rato (también camino del coche). Antes de apuntar: el GPS que vuelve horas
        // después, ya en casa, no se manda
        if (tocaParar(pend)) return
        apuntar(this, l, bateria())
        val e = p.edit()                     // un solo guardado por lectura (antes, tres)
        var texto = "Sin plan de avisos"
        val pl = plan
        if (pl != null && pl.antesDeSalir(ahora + desfase)) {
            texto = "En la salida · empieza a las ${pl.horaSalida}"
        } else if (pl != null) {
            val ultimo = p.getFloat("km", 0f).toDouble()
            val bien = { t: Long -> if (t > 0) t + desfase else t }
            var k = pl.kmEnRuta(l.latitude, l.longitude, ultimo,
                pl.kmPosible(ultimo, ahora + desfase, bien(p.getLong("km_t", 0)), bien(p.getLong("empezar_t", 0)), sinEncajar))
            if (k != null && k - ultimo > 1.0 && ultimo > 0) { antesDelSalto = ultimo; salto = k }
            if (k == null && antesDelSalto >= 0 && sinEncajar >= 12) {
                k = pl.kmTrasSalto(l.latitude, l.longitude, antesDelSalto, salto)
                if (k != null) {
                    p.edit().putInt("aviso", pl.avisoHasta(antesDelSalto)).remove("meta_t").apply()      // los avisos de en medio, otra vez
                    antesDelSalto = -1.0
                }
            }
            sinEncajar = if (k == null) sinEncajar + 1 else 0
            texto = if (k == null) "Fuera de la ruta (más de 150 m)" else String.format(Locale("es", "ES"), "Km %.1f de %.1f km", k, pl.distancia)
            // solo si ya iba por la ruta (de camino a la salida no) y sin meta ni retirada
            if (p.getLong("km_t", 0) > 0 && p.getLong("meta_t", 0) == 0L && !p.getBoolean("retirado", false)) {
                val lejos = if (k != null) 0.0 else pl.lejos(l.latitude, l.longitude)
                val antes = salida.avisada
                if (salida.mirar(ahora, lejos)) {
                    ultimoAviso = reloj
                    avisar(this, "TE HAS SALIDO DE LA RUTA · a ${Plan.kmTxt(lejos)} · vuelve al recorrido", id = FUERA)
                } else if (antes && !salida.avisada) nm().cancel(FUERA)
            }
            if (k != null) {
                e.putFloat("km", k.toFloat()).putLong("km_t", ahora)
                val toca = pl.avisoQueToca(k, p.getInt("aviso", 0))
                // dos avisos seguidos se pisan en la pulsera: 20 s entre uno y otro (el
                // que espera sale en la lectura siguiente: por estado, no se pierde)
                if (toca != null && reloj - ultimoAviso > 20_000) {
                    ultimoAviso = reloj
                    e.putInt("aviso", toca.first).putFloat("aviso_km", (pl.avisos.firstOrNull { it.id == toca.first }?.km ?: k).toFloat()).putString("ultimo_aviso", toca.second)
                    avisar(this, toca.second, caduca = true)
                }
                // meta: aviso y, a los 15 min, el seguimiento se para solo (batería y,
                // sobre todo, que no se siga publicando dónde estás después)
                if (k >= pl.distancia - 0.1) {
                    if (p.getLong("meta_t", 0) == 0L) {
                        e.putLong("meta_t", ahora)
                        avisar(this, "¡Meta! · el seguimiento se para solo en 15 min", caduca = true)
                    }
                }
            }
        }
        e.putString("estado_km", texto).apply()
        // la notificación fija, una vez por minuto: cada 5 s gastaba y alguna app de
        // pulsera la podía reenviar
        if (reloj - ultimaFija > 60_000) {
            ultimaFija = reloj
            nm().notify(FIJA, fija(texto, when {
                bloqueado(this) -> "La web no acepta las posiciones: abre la app"
                p.getBoolean("retirado", false) -> "Retirado en la web: tu posición no se enseña"
                pend > 0 && sinEnviar(this) -> if (servidorCaido) "$pend posiciones guardadas: la web no responde" else "$pend posiciones esperando cobertura"
                p.getLong("enviado_t", 0) > p.getLong("empezar_t", 0) -> "Posición enviada"
                else -> "Conectando…"
            }))
        }
        // un envío cada vez: con mala cobertura cada intento tarda; sin esto se amontonaban
        if (reloj - ultimoEnvio > 20_000 && reloj >= esperaHasta && !enviando.get()) {
            ultimoEnvio = reloj
            val c = applicationContext
            red.execute { enviarCola(c) }
        }
    }

    /** A los 15 min de meta con todo mandado; sin cobertura, como mucho 2 h (lo que quede sale al abrir la app con red). */
    private fun acabada(desdeMeta: Long, pend: Int) = desdeMeta > 15 * 60_000 && (pend == 0 || desdeMeta > 2 * 3600_000L)

    @Deprecated("API vieja") override fun onStatusChanged(provider: String?, status: Int, extras: android.os.Bundle?) {}
    override fun onProviderEnabled(provider: String) {}
    // GPS apagado en ajustes rápidos o por el ahorro de energía: antes, ni un aviso
    override fun onProviderDisabled(provider: String) {
        avisar(this, "Sin GPS · enciende la ubicación o no habrá avisos ni posición", id = SIN_GPS)
        nm().notify(FIJA, fija("Sin GPS", "No se está mandando tu posición")); ultimaFija = 0L
        avisadoSinGps = true
    }

    private fun bateria(): Int = (getSystemService(BATTERY_SERVICE) as BatteryManager).getIntProperty(BatteryManager.BATTERY_PROPERTY_CAPACITY)
    private fun nm() = getSystemService(NOTIFICATION_SERVICE) as NotificationManager

    private fun fija(titulo: String, texto: String): Notification {
        val abrir = PendingIntent.getActivity(this, 0, Intent(this, MainActivity::class.java), PendingIntent.FLAG_IMMUTABLE)
        return Notification.Builder(this, CANAL_FIJO).setSmallIcon(R.drawable.ic_noti).setContentTitle(titulo)
            .setContentText(texto).setOngoing(true).setOnlyAlertOnce(true).setContentIntent(abrir).build()
    }

    companion object {
        const val FIJA = 1
        const val SIN_GPS = 2
        const val FUERA = 3
        const val CANAL_FIJO = "seguimiento"
        const val CANAL_AVISOS = "avisos"
        private val cola = Any()
        private val enviando = AtomicBoolean(false)
        private val empezando = AtomicBoolean(false)
        /** De verdad en marcha en este proceso (si Android lo mata, vuelve a false). */
        @Volatile var corriendo = false
        @Volatile var ultimaLectura = 0L      // del GPS: si se queda vieja, al abrir la app se le vuelve a pedir
        /** Hay red pero la web contesta con un error suyo: no es que falte cobertura. */
        @Volatile var servidorCaido = false
        private var nAviso = 100

        /** Hasta cuándo sigue como mucho: sin plan, 14 h desde EMPEZAR. */
        fun finMaximo(c: Context, plan: Plan?, desfase: Long = 0L): Long {
            val t = prefs(c).getLong("empezar_t", 0L).let { if (it > 0) it else System.currentTimeMillis() } + desfase
            return (plan?.finMaximo(t) ?: (t + 14 * 3600_000L)) - desfase
        }
        /** Se pulsó EMPEZAR, no se ha parado y no está en marcha: Android cerró la app o se reinició el móvil. */
        fun cortado(c: Context) = !corriendo && prefs(c).getBoolean("en_marcha", false) && System.currentTimeMillis() < finMaximo(c, cargarPlan(c))

        /** Lo que lleva encendido el móvil: nunca va hacia atrás (la hora, sí). */
        fun ahoraReloj() = SystemClock.elapsedRealtime()
        fun prefs(c: Context) = c.getSharedPreferences("sigueme", MODE_PRIVATE)
        fun cargarPlan(c: Context): Plan? = try { Plan(File(c.filesDir, "plan.json").readText()) } catch (e: Exception) { null }

        /** Escribe entero o nada: a un temporal y luego se renombra. */
        fun escribirSeguro(f: File, texto: String) {
            val tmp = File(f.parentFile, f.name + ".tmp")
            try { tmp.writeText(texto) } catch (e: Exception) { tmp.delete(); throw e }      // móvil sin espacio
            if (!tmp.renameTo(f)) { f.delete(); tmp.renameTo(f) }
        }

        fun canales(c: Context) {
            val nm = c.getSystemService(NOTIFICATION_SERVICE) as NotificationManager
            nm.createNotificationChannel(NotificationChannel(CANAL_FIJO, "Seguimiento en marcha", NotificationManager.IMPORTANCE_LOW))
            nm.createNotificationChannel(NotificationChannel(CANAL_AVISOS, "Avisos de la carrera", NotificationManager.IMPORTANCE_HIGH).apply {
                enableVibration(true); vibrationPattern = longArrayOf(0, 400, 200, 400)
            })
        }

        /** Notificación normal y nueva cada vez: es lo que Mi Fitness pasa a la pulsera.
         *  Título = lo importante; cuerpo = los números (Plan.notificacion). */
        fun avisar(c: Context, texto: String, caduca: Boolean = false, id: Int = nAviso++) {
            val (titulo, cuerpo) = Plan.notificacion(texto)
            notificar(c, titulo, cuerpo, caduca, id)
        }

        /** Título y cuerpo ya hechos (el aviso de prueba usa este, con el mismo diseño que los de la carrera).
         *  Solo caducan los de la ruta: «Seguimiento detenido» se borraba solo a los 10 min y nadie se enteraba. */
        fun notificar(c: Context, titulo: String, cuerpo: String, caduca: Boolean = true, id: Int = nAviso++) {
            val abrir = PendingIntent.getActivity(c, 0, Intent(c, MainActivity::class.java), PendingIntent.FLAG_IMMUTABLE)
            val n = Notification.Builder(c, CANAL_AVISOS).setSmallIcon(R.drawable.ic_noti).setContentTitle(titulo)
                .setContentText(cuerpo.replace('\n', ' ')).setStyle(Notification.BigTextStyle().bigText(cuerpo))
                .setSubText("Sígueme CC").setVisibility(Notification.VISIBILITY_PUBLIC).setShowWhen(true)
                .setCategory(Notification.CATEGORY_MESSAGE).setAutoCancel(true).setContentIntent(abrir)
                .apply { if (caduca) setTimeoutAfter(10 * 60 * 1000L) }.build()
            (c.getSystemService(NOTIFICATION_SERVICE) as NotificationManager).notify(id, n)
        }

        private fun hora(t: Long) = SimpleDateFormat("yyyy-MM-dd'T'HH:mm:ss.SSS'Z'", Locale.ROOT)
            .apply { timeZone = TimeZone.getTimeZone("UTC") }.format(Date(t))

        fun apuntar(c: Context, l: Location, bateria: Int) {
            val o = JSONObject().put("timestamp", hora(l.time))
                .put("coords", JSONObject().put("latitude", l.latitude).put("longitude", l.longitude)
                    .put("speed", if (l.hasSpeed()) l.speed.toDouble() else -1.0)
                    .put("accuracy", if (l.hasAccuracy()) l.accuracy.toDouble() else 0.0)
                    .put("altitude", if (l.hasAltitude()) l.altitude else 0.0))
                .apply { if (bateria in 0..100) put("battery", JSONObject().put("level", bateria / 100.0)) }
                .put("extras", JSONObject().put("origen", "app"))
            // con el móvil sin espacio no se cae el servicio: ese punto se pierde y ya
            try {
                synchronized(cola) {
                    val f = File(c.filesDir, "cola.jsonl")
                    val corta = f.length() > 0 && java.io.RandomAccessFile(f, "r").use { it.seek(f.length() - 1); it.read() } != '\n'.code
                    val sabida = if (f.exists()) f.length() == cacheLong else true.also { cacheCuenta = 0 }
                    f.appendText((if (corta) "\n" else "") + o.toString() + "\n")
                    // horas sin cobertura son miles de líneas: se releían todas a cada punto solo para contarlas
                    if (sabida) { cacheCuenta++; cacheLong = f.length() }
                }
            } catch (e: Exception) {}
        }

        private var cacheLong = -1L
        private var cacheCuenta = 0
        fun pendientes(c: Context): Int = synchronized(cola) {
            val f = File(c.filesDir, "cola.jsonl")
            if (!f.exists()) { cacheLong = -1L; cacheCuenta = 0 }
            else if (f.length() != cacheLong) { cacheLong = f.length(); cacheCuenta = f.useLines { it.count() } }
            cacheCuenta
        }

        /** ¿El servidor nos ha dicho que paremos? 403 = identificador no válido (hasta
         *  volver a configurar), 429 = demasiados intentos (15 min). Insistir solo
         *  alargaba el bloqueo de la IP. */
        fun bloqueado(c: Context) = System.currentTimeMillis() < prefs(c).getLong("bloqueado_hasta", 0)
        private fun identificadorMalo(codigo: Int, cuerpo: String) = codigo == 403 && cuerpo.contains("identificador")
        private fun bloquear(c: Context, codigo: Int, cuerpo: String = ""): Boolean {
            // un 403 de la red (WAF, Cloudflare) viene con HTML y es pasajero: no hay que volver a escanear nada
            // y uno solo de «identificador» tampoco basta (una de las dos Pis recién arrancada, sin los datos al día): a la tercera
            val malos = if (identificadorMalo(codigo, cuerpo)) prefs(c).getInt("malos", 0) + 1 else 0
            val permanente = malos >= 3
            val hasta = if (permanente) Long.MAX_VALUE else System.currentTimeMillis() + (if (malos > 0) 3 else 15) * 60_000L
            prefs(c).edit().putInt("malos", malos).putLong("bloqueado_hasta", hasta).putString("web_estado",
                if (malos in 1..2) "el servidor no reconoce el identificador: se reintenta en 3 min"
                else if (permanente) "identificador no válido: vuelve a escanear el código del panel"
                else if (codigo == 403) "la red rechazó el acceso: se reintenta en 15 min"
                else "demasiados intentos: se reintenta en 15 min").apply()
            // hasta volver a conectarla no llega nada a la web: que lo sepa quien corre, no solo quien mire la pantalla
            if (permanente && corriendo) avisar(c, "La web no reconoce este móvil · abre la app y vuelve a escanear el código")
            return permanente
        }
        fun desbloquear(c: Context) = prefs(c).edit().remove("bloqueado_hasta").remove("malos").apply()

        /** Más de 90 s sin poder mandar nada. Con cobertura siempre hay algún punto esperando su turno (salen cada 20 s). */
        fun sinEnviar(c: Context) = prefs(c).let { System.currentTimeMillis() - maxOf(it.getLong("enviado_t", 0), it.getLong("empezar_t", 0)) > 90_000 }

        /** EMPEZAR pone en marcha la carrera en la web; sin cobertura en ese
         *  momento, se reintenta con cada envío hasta que llega. Baja también el
         *  plan al día. Una sola petición a la vez. */
        fun empezarEnLaWeb(c: Context): String? {
            val p = prefs(c)
            val url = p.getString("url", null) ?: return null
            val id = p.getString("id", null) ?: return null
            if (bloqueado(c) || !empezando.compareAndSet(false, true)) return null
            try {
                if (!p.getBoolean("empezar_pendiente", false)) return null      // PARAR entre medias
                val (codigo, txt) = try { post("$url/api/plan", JSONObject().put("device_id", id).put("accion", "empezar").put("t", p.getLong("empezar_t", 0L)).toString()) }
                                    catch (e: Exception) { return null }
                if (codigo == 403 || codigo == 429) {
                    val malo = bloquear(c, codigo, txt)
                    if (malo) p.edit().putBoolean("empezar_pendiente", false).apply()
                    return if (malo) "El servidor no reconoce el identificador: vuelve a escanear el código del panel («Conectar el móvil»)."
                           else if (identificadorMalo(codigo, txt)) "El servidor no reconoce el identificador. La app lo reintenta sola en 3 minutos; si sigue igual, vuelve a escanear el código del panel."
                           else if (codigo == 403) "La red rechazó la petición (403): la app lo reintenta sola en 15 minutos."
                           else "Demasiados intentos fallidos: la app lo reintenta sola en 15 minutos."
                }
                servidorCaido = codigo >= 500
                if (codigo != 200) return null
                // un wifi con página de acceso contesta 200 a todo: sin el «estado» del servidor, la carrera no ha empezado
                val msg = empezada(txt) ?: return null
                try { Plan(txt); escribirSeguro(File(c.filesDir, "plan.json"), txt) } catch (e: Exception) {}
                sinEmpezar = 0
                p.edit().putBoolean("empezar_pendiente", false).putString("web_estado", msg).remove("malos").remove("bloqueado_hasta").apply()
                return msg
            } finally {
                empezando.set(false)
            }
        }

        /** El mensaje de la web si de verdad ha contestado ella a EMPEZAR; si no, null. */
        fun empezada(txt: String): String? = try { JSONObject(txt).let { if (it.has("estado")) it.optString("mensaje", "") else null } } catch (e: Exception) { null }

        // envíos seguidos en los que EMPEZAR no ha llegado a la web
        @Volatile private var sinEmpezar = 0
        /** ¿Las posiciones esperan a EMPEZAR? La web pone a cero los km al empezar: las que llegaban antes se perdían. Tres intentos como
         *  mucho: si lo que falla es solo EMPEZAR, que la familia vea al menos dónde está. */
        fun esperarAEmpezar(pendiente: Boolean, fallos: Int) = pendiente && fallos <= 3

        /** Sin cobertura, cada intento fallido dobla la espera (20 s → 5 min): antes
         *  se probaba cada 20 s durante horas con la radio y la CPU despiertas. En
         *  cuanto Android avisa de que hay red, la espera se olvida. */
        @Volatile var esperaHasta = 0L
        @Volatile private var espera = 20_000L
        private fun fallo() {
            espera = minOf(espera * 2, 5 * 60_000L)
            esperaHasta = ahoraReloj() + espera
        }
        fun hayRed() { espera = 20_000L; esperaHasta = 0L; sinEmpezar = 0 }

        /** Manda la cola en lotes de 300; solo borra lo que el servidor confirmó (200). */
        fun enviarCola(c: Context) {
            if (!enviando.compareAndSet(false, true)) return
            try {
                val p = prefs(c)
                val url = p.getString("url", null) ?: return
                val id = p.getString("id", null) ?: return
                if (bloqueado(c)) return
                if (p.getBoolean("empezar_pendiente", false)) {
                    empezarEnLaWeb(c)
                    if (esperarAEmpezar(p.getBoolean("empezar_pendiente", false), ++sinEmpezar)) { fallo(); return }
                }
                // ⚠️ Se lee UNA vez y se quita lo enviado de golpe al final: quitar tras
                // cada lote reescribía el fichero entero (horas sin cobertura = miles de
                // líneas) y bloqueaba la pantalla, que espera al mismo cerrojo
                val todas = synchronized(cola) {
                    File(c.filesDir, "cola.jsonl").takeIf { it.exists() }?.readLines() ?: emptyList()
                }
                var hechas = 0
                try {
                    for (lote in todas.chunked(300)) {
                        // una línea rota (proceso cortado a mitad de escribir) se salta: antes tumbaba la app y bloqueaba la cola
                        val puntos = lote.mapNotNull { try { JSONObject(it) } catch (e: Exception) { null } }
                        if (puntos.isNotEmpty()) {
                            val cuerpo = JSONObject().put("device_id", id).put("location", JSONArray(puntos))
                            val (codigo, respuesta) = try { post("$url/api/gps", cuerpo.toString()) } catch (e: Exception) { servidorCaido = false; fallo(); return }
                            servidorCaido = codigo >= 500
                            if (codigo == 403 || codigo == 429) { bloquear(c, codigo, respuesta); return }
                            // el servidor no acepta ESE lote y reintentar no lo arregla: se descarta, o taparía los de detrás
                            if (codigo == 400 || codigo == 413 || codigo == 422) { hechas += lote.size; continue }
                            // un wifi con página de acceso (hotel, bar) contesta 200 a todo: solo vale el «ok» del servidor
                            val r = try { JSONObject(respuesta) } catch (e: Exception) { JSONObject() }
                            if (codigo != 200 || !r.optBoolean("ok")) { fallo(); return }
                            if (r.optInt("puntos", 1) == 0 && puntos.last().optString("timestamp") < hora(System.currentTimeMillis() - 86400_000L))
                                avisar(c, "${puntos.size} posiciones no han entrado en la web · eran de hace más de un día")
                            // la web contesta cómo va: retirado allí, aquí se seguía leyendo «Enviando ✓»
                            if (corriendo) {
                                p.edit().putBoolean("retirado", r.optString("estado") == "retirado").apply()
                                if (r.optString("estado") == "en_meta" && p.getLong("meta_t", 0L) == 0L) {
                                    p.edit().putLong("meta_t", System.currentTimeMillis()).apply()
                                    avisar(c, "¡Meta! · el seguimiento se para solo en 15 min", caduca = true)
                                }
                            }
                        }
                        hechas += lote.size
                    }
                    espera = 20_000L; esperaHasta = 0L
                } finally {
                    if (hechas > 0) {
                        val e = p.edit().putLong("enviado_t", System.currentTimeMillis()).remove("malos")
                        if (p.contains("bloqueado_hasta")) e.remove("bloqueado_hasta").remove("web_estado")      // ya entra: fuera el error viejo
                        e.apply()
                        // sin espacio no se puede reescribir la cola: se volverá a mandar (el servidor descarta los repetidos)
                        try { quitar(c, hechas) } catch (e: Exception) { fallo() }
                    }
                }
            } finally {
                enviando.set(false)
            }
        }

        private fun quitar(c: Context, n: Int) = synchronized(cola) {
            val f = File(c.filesDir, "cola.jsonl")
            val resto = f.readLines().drop(n)
            escribirSeguro(f, if (resto.isEmpty()) "" else resto.joinToString("\n", postfix = "\n"))
        }

        fun post(url: String, cuerpo: String): Pair<Int, String> {
            val con = URL(url).openConnection() as HttpURLConnection
            con.connectTimeout = 15_000; con.readTimeout = 30_000
            con.requestMethod = "POST"; con.doOutput = true
            con.setRequestProperty("Content-Type", "application/json")
            try {
                con.outputStream.use { it.write(cuerpo.toByteArray()) }
                val codigo = con.responseCode
                val txt = (if (codigo < 400) con.inputStream else con.errorStream)?.bufferedReader()?.use { it.readText() } ?: ""
                return codigo to txt
            } finally {
                con.disconnect()
            }
        }
    }
}
