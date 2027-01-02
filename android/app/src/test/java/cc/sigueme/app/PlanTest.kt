package cc.sigueme.app

import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Test

/** Ruta recta de 10 km hacia el norte, una subida y un avituallamiento. */
class PlanTest {
    private val gradoKm = 1 / 111.195          // grados de latitud por km
    private val plan = Plan("""{
      "carrera": {"nombre": "Prueba", "distancia_km": 10},
      "ruta": [${(0..100).joinToString(",") { "[-4.0, ${40.0 + it * 0.1 * gradoKm}]" }}],
      "avisos": [
        {"id": 1, "km": 2.0, "texto": "SUBIDA · 1,2km", "valido_hasta": 2.6},
        {"id": 2, "km": 5.0, "texto": "AVITUALLAMIENTO {dist} · A", "valido_hasta": 5.5, "objetivo_km": 5.3}],
      "subidas": [{"inicio": 2.3, "fin": 3.5, "desnivel_m": 60, "largo_km": 1.2}],
      "restante": [[0, 60], [4, 0]]
    }""")

    @Test fun empezarQueNoLlego() {
        assertEquals("En marcha", Seguimiento.empezada("""{"estado": "empezada", "mensaje": "En marcha"}"""))
        assertEquals("", Seguimiento.empezada("""{"estado": "ya_estaba"}"""))
        assertNull(Seguimiento.empezada("<html>Acepta las condiciones del wifi</html>"))      // 200 de una red que no es la web
        assertNull(Seguimiento.empezada("{}"))
        // las posiciones esperan a EMPEZAR, pero no para siempre
        assertEquals(listOf(true, true, true, false), (1..4).map { Seguimiento.esperarAEmpezar(true, it) })
        assertEquals(false, Seguimiento.esperarAEmpezar(false, 1))
    }

    private fun punto(km: Double) = 40.0 + km * gradoKm

    @Test fun kmEnRuta() {
        assertEquals(4.0, plan.kmEnRuta(punto(4.0), -4.0, 3.5)!!, 0.06)
        assertEquals(9.0, plan.kmEnRuta(punto(9.0), -4.0, 0.0)!!, 0.06)   // salto largo: segunda ventana
        assertNull(plan.kmEnRuta(punto(4.0), -3.99, 3.5))                // a 850 m de la ruta
    }

    @Test fun retomarAMitadDeCarrera() {
        // 60 km rectos; la app vuelve a empezar (km 0) estando en el km 50
        val largo = Plan("""{"carrera": {"distancia_km": 60}, "ruta": [${(0..600).joinToString(",") { "[-4.0, ${40.0 + it * 0.1 * gradoKm}]" }}]}""")
        assertEquals(50.0, largo.kmEnRuta(punto(50.0), -4.0, 0.0)!!, 0.1)
    }

    @Test fun idaYVueltaPorElMismoCamino() {
        // 3 km al norte y vuelta por un camino a 40 m (0.0005° de longitud)
        val ida = (0..30).map { "[-4.0, ${40.0 + it * 0.1 * gradoKm}]" }
        val vuelta = (30 downTo 0).map { "[-3.9995, ${40.0 + it * 0.1 * gradoKm}]" }
        val p = Plan("""{"carrera": {"distancia_km": 6.2}, "ruta": [${(ida + vuelta).joinToString(",")}]}""")
        // en la ida (km 1) con el GPS desviado hacia la vuelta: sigue siendo el km 1, no el 5
        assertEquals(1.0, p.kmEnRuta(punto(1.0), -3.9996, 0.8)!!, 0.1)
        // ya en la vuelta, la ida queda detrás y vale la vuelta
        assertEquals(5.2, p.kmEnRuta(punto(1.0), -3.9996, 4.9)!!, 0.15)
        // vuelve de un hueco de GPS ya en la vuelta: no puede caer en la ida (antes 2,57)
        assertEquals(3.6, p.kmEnRuta(punto(2.5), -3.9995, 2.9)!!, 0.1)
    }

    @Test fun avisoPorEstado() {
        assertEquals(1 to "SUBIDA · 1,2km", plan.avisoQueToca(2.1, 0))
        // llega tarde (sin GPS un rato): el estado de ahora, no el aviso viejo
        assertEquals(1 to "EN SUBIDA · quedan 500m · +25m", plan.avisoQueToca(3.0, 0))
        assertEquals(2 to "AVITUALLAMIENTO en 200m · A", plan.avisoQueToca(5.1, 1))
        assertEquals(2 to "AVITUALLAMIENTO AQUÍ · A", plan.avisoQueToca(5.3, 1))
        assertNull(plan.avisoQueToca(5.3, 2))
        assertEquals(2 to "KM 6 · faltan 4,0km · +0m", plan.avisoQueToca(6.0, 1))
    }

    @Test fun dosAvisosSeguidosSalenLosDos() {
        val p = Plan("""{"carrera": {"distancia_km": 10}, "ruta": [[-4.0, 40.0], [-4.0, 40.1]], "avisos": [
            {"id": 1, "km": 5.0, "texto": "CRUCE PELIGROSO", "valido_hasta": 5.3},
            {"id": 2, "km": 5.0, "texto": "AVITUALLAMIENTO {dist}", "valido_hasta": 5.5, "objetivo_km": 5.4}]}""")
        assertEquals(1 to "CRUCE PELIGROSO", p.avisoQueToca(5.05, 0))
        assertEquals(2, p.avisoQueToca(5.1, 1)!!.first)
        assertEquals(2, p.avisoQueToca(5.4, 0)!!.first)        // el primero ya no vale: el que sí
    }

    @Test fun planNuevoConOtraNumeracion() {
        assertEquals(0, plan.avisoHasta(1.9)); assertEquals(1, plan.avisoHasta(2.0)); assertEquals(2, plan.avisoHasta(9.0))
    }

    @Test fun saltoAOtroTramoQueNoEra() {
        // 3 km al norte y vuelta por una calle paralela a 300 m; parado 12 min a 170 m del km 2,5 acaba encajando en la vuelta
        val lon2 = -4.0 + 0.3 * gradoKm / Math.cos(Math.toRadians(40.0))
        val p = Plan("""{"carrera": {"distancia_km": 6.3}, "ruta": [${((0..30).map { "[-4.0, ${punto(it * 0.1)}]" } + (30 downTo 0).map { "[$lon2, ${punto(it * 0.1)}]" }).joinToString(",")}]}""")
        val fuera = -4.0 + 0.17 * gradoKm / Math.cos(Math.toRadians(40.0))
        assertNull(p.kmEnRuta(punto(2.5), fuera, 2.5, 3.0))
        val salto = p.kmEnRuta(punto(2.5), fuera, 2.5, 14.5)!!
        assertEquals(3.8, salto, 0.1)
        assertNull(p.kmEnRuta(punto(2.6), -4.0, salto, 14.5))                           // de vuelta en su calle ya no encajaba nunca
        assertEquals(2.6, p.kmTrasSalto(punto(2.6), -4.0, 2.5, salto)!!, 0.06)
        assertNull(p.kmTrasSalto(punto(2.0), lon2, 2.5, salto))                         // y si de verdad iba por la otra, no retrocede
    }

    @Test fun esperaALaHoraDeSalida() {
        val p = Plan("""{"carrera": {"fecha": "2027-05-16", "hora_salida": "10:00", "zona_horaria": "Europe/Madrid"}, "ruta": []}""")
        val diez = java.time.ZonedDateTime.of(2027, 5, 16, 10, 0, 0, 0, java.time.ZoneId.of("Europe/Madrid")).toInstant().toEpochMilli()
        assertEquals(diez, p.salida)
        assertEquals(true, p.antesDeSalir(diez - 15 * 60_000))        // 09:45: esperando en la salida
        assertEquals(false, p.antesDeSalir(diez + 1))                 // ya salió
        assertEquals(false, p.antesDeSalir(diez - 3 * 86400_000L))    // tres días antes: una prueba, sin esperar
        assertEquals(false, p.yaPaso(diez + 12 * 3600_000L))          // el mismo día, corriendo
        assertEquals(true, p.yaPaso(diez + 2 * 86400_000L))           // dos días después: ese plan ya no vale
        assertEquals(false, Plan("""{"ruta": []}""").yaPaso(diez))    // sin fecha no se sabe
        val u = Plan("""{"carrera": {"fecha": "2027-05-16", "hora_salida": "10:00", "limite_h": 40, "zona_horaria": "Europe/Madrid"}, "ruta": []}""")
        assertEquals(false, u.yaPaso(diez + 30 * 3600_000L))          // un ultra de 40 h, a las 30: sigue corriendo
        assertEquals(true, u.yaPaso(diez + 41 * 3600_000L))
    }

    @Test fun formatoParaLaPulsera() {
        assertEquals("Subida larga" to "1,2 km · 7 %\n+84 m\nRampa 19 %", Plan.notificacion("SUBIDA LARGA · 1,2km · 7% · +84m · rampa 19%"))
        assertEquals("Cima" to "Bajada 2,9 km · −215 m\nQuedan +185 m", Plan.notificacion("CIMA · bajada 2,9km · -215m · quedan +185m"))
        assertEquals("Avituallamiento en 300 m" to "Fuente del Pinar", Plan.notificacion("AVITUALLAMIENTO en 300m · Fuente del Pinar"))
        // dos avisos juntos: cada uno en su línea, en la pulsera y en la pantalla
        val dos = "AVITUALLAMIENTO en 250m · Fuente · ÚLTIMO KM · ¡a por ello!"
        assertEquals("Avituallamiento en 250 m" to "Fuente\nÚltimo km · ¡a por ello!", Plan.notificacion(dos))
        assertEquals("Avituallamiento en 250 m · Fuente\nÚltimo km · ¡a por ello!", Plan.renglones(dos))
        assertEquals("Cima · Bajada 1,2 km · −40 m · Quedan +90 m\nAvituallamiento aquí", Plan.renglones("CIMA · bajada 1,2km · -40m · quedan +90m · AVITUALLAMIENTO AQUÍ"))
        assertEquals("Último km" to "¡a por ello!", Plan.notificacion("ÚLTIMO KM · ¡a por ello!"))
        assertEquals("Prueba de Sígueme CC" to "Si lo ves en la pulsera · Los avisos funcionan",
            Plan.notificacion("Prueba de Sígueme CC · si lo ves en la pulsera · los avisos funcionan"))
    }

    @Test fun subidaConDistancia() {
        val p = Plan("""{"carrera": {"distancia_km": 10}, "ruta": [${(0..100).joinToString(",") { "[-4.0, ${40.0 + it * 0.1 * gradoKm}]" }}],
          "avisos": [{"id": 1, "km": 2.0, "tipo": "subida", "texto": "SUBIDA LARGA · 1,2km · 7%", "valido_hasta": 2.6}],
          "subidas": [{"inicio": 2.3, "fin": 3.5, "desnivel_m": 84, "largo_km": 1.2}]}""")
        assertEquals(1 to "SUBIDA LARGA en 300m · 1,2km · 7%", p.avisoQueToca(2.0, 0))
    }

    @Test fun enLaSalidaNoSaltaALaMeta() {
        // circuito: la meta a 60 m de la salida; al empezar, un punto torpe pegado a la meta
        val ida = (0..30).map { "[-4.0, ${40.0 + it * 0.1 * gradoKm}]" }
        val vuelta = (30 downTo 0).map { "[-3.9993, ${40.0 + it * 0.1 * gradoKm}]" }
        val p = Plan("""{"carrera": {"fecha": "2027-05-16", "hora_salida": "10:00", "distancia_km": 6.1}, "ruta": [${(ida + vuelta).joinToString(",")}]}""")
        val t = p.salida!! + 10_000
        val k = p.kmEnRuta(40.0, -3.9975, 0.0, p.kmPosible(0.0, t, 0, 0, 0))
        assertEquals(true, k == null || k < 1.0)
        // media hora sin GPS: puede ir por el km 5, no por el 40
        assertEquals(30.35, p.kmPosible(0.0, p.salida!! + 30 * 60_000, 0, 0, 0), 0.01)
        // otro día, empezando a mitad de ruta: tras seis lecturas sin encajar, sin tope
        val otro = p.salida!! - 30 * 24 * 3600_000L
        assertEquals(Double.MAX_VALUE, p.kmPosible(0.0, otro, 0, otro, 6), 0.0)
    }

    @Test fun horaSinCero() {
        val p = Plan("""{"carrera": {"fecha": "2027-05-16", "hora_salida": "9:00"}, "ruta": []}""")
        assertEquals("09:00", p.horaSalida)
        assertEquals(true, p.salida != null)
    }

    @Test fun separaSolo() {
        val h = 3600_000L
        val p = Plan("""{"carrera": {"fecha": "2027-05-16", "hora_salida": "09:00", "limite_h": 3}, "ruta": []}""")
        assertEquals(p.salida!! + 5 * h, p.finMaximo(p.salida!! - h))            // EMPEZAR una hora antes: cuenta desde la salida
        assertEquals(p.salida!! + 6 * h, p.finMaximo(p.salida!! + h))            // empezó tarde
        assertEquals(p.salida!! - 95 * h, p.finMaximo(p.salida!! - 100 * h))     // una prueba días antes no espera a la carrera
        assertEquals(14 * h, Plan("""{"ruta": []}""").finMaximo(0))              // sin límite puesto: 12 h
        assertEquals(14 * h, Plan("""{"carrera": {"limite_h": null}, "ruta": []}""").finMaximo(0))
    }

    @Test fun loSiguiente() {
        val p = Plan("""{"carrera": {"distancia_km": 10}, "ruta": [[-4.0, 40.0], [-4.0, 40.1]],
          "avituallamientos": [{"name": "", "km": 8.0}, {"name": "Fuente", "km": 3.0}, {"name": "Lejos", "km": 99}],
          "subidas": [{"inicio": 5.0, "fin": 6.2, "desnivel_m": 84, "largo_km": 1.2}], "restante": [[0, 84], [6.2, 0]]}""")
        assertEquals(2, p.avituallamientos.size); assertEquals(84, p.desnivel)
        assertEquals("Fuente", p.siguiente(0.0).first); assertEquals(3.0, p.siguiente(0.0).second, 1e-9)
        assertEquals("Subida de 1,2 km", p.siguiente(3.0).first)
        assertEquals("Avituallamiento", p.siguiente(5.5).first)
        assertEquals("Meta" to 0.0, p.siguiente(10.4))
    }

    @Test fun seSaleDeLaRuta() {
        assertEquals(0.0, plan.lejos(punto(4.0), -4.0), 0.001)
        assertEquals(0.85, plan.lejos(punto(4.0), -3.99), 0.01)
        val s = Plan.Salida()
        fun van(desde: Int, hasta: Int, lejos: Double) = (desde..hasta step 5).filter { s.mirar(it * 1000L, lejos) }
        assertEquals(emptyList<Int>(), van(0, 85, 0.4))          // menos de minuto y medio
        assertEquals(emptyList<Int>(), van(90, 90, 0.05))        // vuelve: a cero
        assertEquals(listOf(185), van(95, 600, 0.4))             // una sola vez, a los 90 s
        assertEquals(emptyList<Int>(), van(605, 605, 0.0))
        assertEquals(listOf(700), van(610, 900, 0.4))            // se sale otra vez: avisa otra vez
        val corte = Plan.Salida()                                // dos lecturas sueltas con el GPS perdido en medio
        assertEquals(false, corte.mirar(0, 0.4)); assertEquals(false, corte.mirar(600_000, 0.4))
        assertEquals("Te has salido de la ruta" to "A 250 m · Vuelve al recorrido", Plan.notificacion("TE HAS SALIDO DE LA RUTA · a 250m · vuelve al recorrido"))
    }

    @Test fun carreraHecha() {      // recién terminada, la app no vuelve a decir «Ya puedes salir»; con el plan de la siguiente, sí
        val p = Plan("""{"carrera": {"nombre": "X", "fecha": "2027-03-07", "hora_salida": "10:00", "limite_h": 3}, "ruta": [[-4.0, 43.0], [-4.0, 43.1]]}""")
        val s = p.salida!!
        assertEquals(true, p.corrida(s + 2 * 3600_000L))
        assertEquals(false, p.corrida(s - 7 * 24 * 3600_000L)); assertEquals(false, p.corrida(0)); assertEquals(false, p.corrida(s + 48 * 3600_000L))
    }

    @Test fun textos() {
        assertEquals("250m", Plan.kmTxt(0.26))
        assertEquals("2,3km", Plan.kmTxt(2.34))
        assertEquals("1,0km", Plan.kmTxt(0.98))       // antes «1000m»
    }
}
