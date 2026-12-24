package cc.sigueme.app

import android.content.BroadcastReceiver
import android.content.Context
import android.content.Intent

/** El móvil se reinició a media carrera: Android no deja volver a coger el GPS sin abrir la app, así que al menos se avisa. */
class AlEncender : BroadcastReceiver() {
    override fun onReceive(c: Context, i: Intent) {
        if (i.action != Intent.ACTION_BOOT_COMPLETED || !Seguimiento.cortado(c)) return
        Seguimiento.canales(c)
        Seguimiento.avisar(c, "Seguimiento cortado · el móvil se reinició: abre Sígueme CC para seguir")
    }
}
