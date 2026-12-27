package cc.sigueme.app

import android.animation.ValueAnimator
import android.content.Context
import android.graphics.Canvas
import android.graphics.Color
import android.graphics.Paint
import android.graphics.Path
import android.graphics.PathMeasure
import android.view.View
import android.view.animation.DecelerateInterpolator
import kotlin.math.abs
import kotlin.math.cos

/** El recorrido de una carrera o de una ruta en grande, sin mapa: lo hecho en azul, lo que falta en verde, los avituallamientos y tú. */
class RecorridoView(c: Context) : View(c) {
    private val d = c.resources.displayMetrics.density
    private val lima = Color.rgb(217, 242, 74)
    private val azul = Color.rgb(92, 194, 232)
    private val papel = Color.rgb(244, 247, 230)
    private val fondo = Color.rgb(12, 15, 14)
    private val linea = Paint(Paint.ANTI_ALIAS_FLAG).apply { style = Paint.Style.STROKE; strokeJoin = Paint.Join.ROUND; strokeCap = Paint.Cap.ROUND }
    private val relleno = Paint(Paint.ANTI_ALIAS_FLAG)
    private var plan: Plan? = null
    private var activo = false
    private var km = 0.0            // el que se ve: va hasta el de verdad poco a poco
    private var destino = 0.0
    private var trazado = 0f        // al abrir, el recorrido se dibuja solo
    private var anima: ValueAnimator? = null
    private var xs = FloatArray(0)
    private var ys = FloatArray(0)
    private val todo = Path()

    fun poner(p: Plan?, k: Double, enMarcha: Boolean, dibujar: Boolean = true) {
        val nuevo = p !== plan
        if (nuevo) {
            plan = p; encajar()
            if (!dibujar) { trazado = 1f; invalidate() } else ValueAnimator.ofFloat(0f, 1f).apply {
                duration = 900; interpolator = DecelerateInterpolator()
                addUpdateListener { trazado = it.animatedValue as Float; invalidate() }
            }.start()
        }
        if (enMarcha != activo) { activo = enMarcha; invalidate() }
        if (k == destino && !nuevo) return
        destino = k
        anima?.cancel()
        // al abrir, con otro plan o tras un hueco largo de GPS: directo a su sitio
        if (nuevo || abs(k - km) > 1) { km = k; invalidate(); return }
        anima = ValueAnimator.ofFloat(km.toFloat(), k.toFloat()).apply {
            duration = 900
            addUpdateListener { km = (it.animatedValue as Float).toDouble(); invalidate() }
            start()
        }
    }

    override fun onSizeChanged(w: Int, h: Int, ow: Int, oh: Int) = encajar()
    override fun onDetachedFromWindow() { anima?.cancel(); super.onDetachedFromWindow() }

    private fun encajar() {
        todo.reset(); xs = FloatArray(0); ys = xs
        val p = plan ?: return
        if (p.lat.size < 2 || width == 0 || height == 0) return
        val k = cos(Math.toRadians(p.lat[0]))
        val x0 = p.lon.minOrNull()!! * k
        val y1 = p.lat.maxOrNull()!!
        val ancho = p.lon.maxOrNull()!! * k - x0
        val alto = y1 - p.lat.minOrNull()!!
        val m = 24 * d
        val esc = minOf((width - 2 * m) / maxOf(ancho, 1e-9), (height - 2 * m) / maxOf(alto, 1e-9))
        val ox = (width - ancho * esc) / 2
        val oy = (height - alto * esc) / 2
        xs = FloatArray(p.lon.size) { ((p.lon[it] * k - x0) * esc + ox).toFloat() }
        ys = FloatArray(p.lat.size) { ((y1 - p.lat[it]) * esc + oy).toFloat() }
        todo.moveTo(xs[0], ys[0])
        for (i in 1 until xs.size) todo.lineTo(xs[i], ys[i])
    }

    /** El punto de la pantalla en ese km y el índice del anterior. */
    private fun en(k: Double): Triple<Float, Float, Int> {
        val q = plan!!.km
        val i = (q.indexOfFirst { it > k }.let { if (it < 0) q.size - 1 else it } - 1).coerceIn(0, q.size - 2)
        val t = if (q[i + 1] > q[i]) ((k - q[i]) / (q[i + 1] - q[i])).coerceIn(0.0, 1.0).toFloat() else 0f
        return Triple(xs[i] + (xs[i + 1] - xs[i]) * t, ys[i] + (ys[i + 1] - ys[i]) * t, i)
    }

    override fun onDraw(canvas: Canvas) {
        val p = plan ?: return
        if (xs.size < 2) return
        linea.color = lima; linea.alpha = if (activo) 115 else 255; linea.strokeWidth = 4 * d
        if (trazado < 1f) {
            val m = PathMeasure(todo, false)
            val trozo = Path()
            m.getSegment(0f, m.length * trazado, trozo, true)
            canvas.drawPath(trozo, linea)
            return
        }
        canvas.drawPath(todo, linea)
        val (x, y, n) = en(if (activo) km else 0.0)
        if (activo) {
            val hecho = Path().apply { moveTo(xs[0], ys[0]); for (i in 1..n) lineTo(xs[i], ys[i]); lineTo(x, y) }
            linea.color = azul; linea.strokeWidth = 6 * d
            canvas.drawPath(hecho, linea)
        }
        for ((k, _) in p.avituallamientos) {
            val (ax, ay, _) = en(k)
            val pasado = activo && k < km
            relleno.color = if (pasado) azul else fondo
            canvas.drawCircle(ax, ay, 5.5f * d, relleno)
            linea.color = if (pasado) azul else lima; linea.strokeWidth = 2.5f * d
            canvas.drawCircle(ax, ay, 5.5f * d, linea)
        }
        if (activo) { relleno.color = azul; relleno.alpha = 56; canvas.drawCircle(x, y, 19 * d, relleno) }
        relleno.color = fondo; canvas.drawCircle(x, y, 11 * d, relleno)
        relleno.color = if (activo) azul else papel; canvas.drawCircle(x, y, 8 * d, relleno)
    }
}
