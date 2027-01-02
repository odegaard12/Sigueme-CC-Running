package cc.sigueme.app

import android.app.job.JobInfo
import android.app.job.JobParameters
import android.app.job.JobScheduler
import android.app.job.JobService
import android.content.ComponentName
import android.content.Context
import kotlin.concurrent.thread

/** Se paró sin cobertura: al volver la red, las posiciones guardadas salen solas, sin abrir la app ni avisar de nada. */
class MandarPendientes : JobService() {
    override fun onStartJob(p: JobParameters): Boolean {
        if (Seguimiento.corriendo) return false                 // otra vez en marcha: ya las manda el servicio
        val c = applicationContext
        thread {
            Seguimiento.hayRed()
            try { Seguimiento.enviarCola(c) } finally { jobFinished(p, !Seguimiento.bloqueado(c) && Seguimiento.pendientes(c) > 0) }
        }
        return true
    }
    override fun onStopJob(p: JobParameters) = true             // se fue la red a medias: otra vez cuando vuelva

    companion object {
        fun programar(c: Context) {
            val orden = JobInfo.Builder(1, ComponentName(c, MandarPendientes::class.java))
                .setRequiredNetworkType(JobInfo.NETWORK_TYPE_ANY).setPersisted(true).build()      // también si el móvil se apaga antes
            try { (c.getSystemService(Context.JOB_SCHEDULER_SERVICE) as JobScheduler).schedule(orden) } catch (_: Exception) {}
        }
    }
}
