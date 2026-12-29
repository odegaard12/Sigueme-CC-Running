"""El panel desde el móvil: conectar ese mismo móvil sin escanear su propia pantalla, «Mis rutas» sin hueco
vacío debajo, los títulos de cada pestaña, que no se pierda lo escrito, y salir y borrar los datos. Necesita Playwright (no corre en la CI)."""
import atexit, hashlib, json, os, pathlib, shutil, subprocess, sys, time, urllib.request
from playwright.sync_api import sync_playwright

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from comun import RAIZ, carpeta, gpx_inventado, puerto_libre
W = carpeta('panel')
for f in [*RAIZ.glob('*.html'), *RAIZ.glob('*.js'), *RAIZ.glob('*.css'), *RAIZ.glob('*.png')]:
    shutil.copy(f, W / f.name)              # el panel entero (la carpeta común solo trae la web pública)
sys.path.insert(0, str(W / 'herramientas'))
import directos as dm, invitados as inv, plan_avisos as pa, preparar_ruta as pr
codigo = inv.crear(str(W), 'ana', 30, 'Ana')
det = inv.crear_ruta(str(W), 'ana', 'Ruta', gpx_inventado(km=8), pr.preparar, pa.calcular)
import re
inv.crear(str(W), 'llana', 30, 'Llana'); sa = inv.crear_ruta(str(W), 'llana', 'Sin altitud', re.sub(rb'<ele>.*?</ele>', b'', gpx_inventado(km=6)), pr.preparar, pa.calcular)
inv.guardar_ruta(str(W), 'llana', sa['id'], publica=True, ocultar_m=0, autor='Llana')
manana = time.strftime('%Y-%m-%d', time.localtime(time.time() + 86400))
c, _ = dm.crear(str(W), 'ana', 'Ana', inv._leer_ruta(str(W), 'ana', det['id']), manana, '10:00', pa.calcular)
hace10 = time.time() - 10 * 86400
vieja, _ = dm.crear(str(W), 'ana', 'Ana', inv._leer_ruta(str(W), 'ana', det['id']), time.strftime('%Y-%m-%d', time.localtime(hace10)), '10:00', pa.calcular)
viejo = dm.unirse(str(W), vieja['id'], vieja['invitacion'], 'Berto', ahora=hace10 - 86400)
malos = []
def ok(c, t):
    print('OK ' if c else 'MAL', t)
    if not c: malos.append(t)

sal = os.urandom(16); PORT = puerto_libre(); U = f'http://127.0.0.1:{PORT}'
env = dict(os.environ, ADMIN_USER='prueba', BIND_HOST='127.0.0.1', PYTHONIOENCODING='utf-8',
           ADMIN_HASH='scrypt:' + sal.hex() + ':' + hashlib.scrypt(b'clave', salt=sal, n=2**14, r=8, p=1, dklen=32).hex())
srv = subprocess.Popen([sys.executable, 'server.py', str(PORT)], cwd=W, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
atexit.register(srv.terminate)
for _ in range(60):
    try: urllib.request.urlopen(U + '/robots.txt', timeout=1); break
    except Exception: time.sleep(0.3)

ANDROID = 'Mozilla/5.0 (Linux; Android 15; Pixel 8) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/140.0.0.0 Mobile Safari/537.36'
IPHONE = 'Mozilla/5.0 (iPhone; CPU iPhone OS 18_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/18.0 Mobile/15E148 Safari/604.1'
with sync_playwright() as p:
    b = p.chromium.launch()
    def entrar(ua, usuario, clave):
        g = b.new_context(viewport={'width': 390, 'height': 844}, user_agent=ua).new_page()
        g.goto(U + '/mis-rutas.html'); g.fill('#usuario', usuario); g.fill('#codigo', clave); g.press('#codigo', 'Enter')
        return g
    def enlace(g):
        g.wait_for_url('**/hoy.html*'); g.wait_for_selector('#sec-hoy h1'); g.goto(U + '/hoy.html#carrera')
        g.click('[data-abrir]'); g.click('#c-movil'); g.wait_for_selector('#m-qr svg')
        return g.get_attribute('#m-aqui', 'href') if g.is_visible('#m-aqui') else None
    g = entrar(ANDROID, 'prueba', 'clave'); e = enlace(g) or ''
    ok(e.startswith(U + '/app.html#id='), 'en un Android, «Conectar este móvil» abre la página de la app con su identificador')
    if len(sys.argv) > 1: g.screenshot(path=sys.argv[1] + '-conectar.png')
    g.click('#m-iphone'); ok(not g.is_visible('#m-aqui'), 'en un Android, en la pestaña del iPhone no sale')
    g.click('#m-cerrar')
    # «Guardar» se queda a la vista mientras haya algo sin guardar, y solo entonces
    fija = lambda: g.evaluate("() => { scrollTo(0, 0); const r = document.querySelector('#c-guardar').getBoundingClientRect(), t = document.querySelector('.tabs').getBoundingClientRect(); return r.top > 0 && r.bottom <= t.top; }")
    antes = fija(); g.fill('#c-lugar', 'Otro sitio'); ok(not antes and fija(), 'con cambios sin guardar, «Guardar» sale abajo sin tapar el menú')
    g.click('#c-guardar'); time.sleep(2)
    ok(not fija() and g.input_value('#c-lugar') == 'Otro sitio', 'guardado: vuelve a su sitio')
    # «Cuenta»: invitados, dos pasos y cerrar sesión, juntos; el enlace viejo #seguridad lleva ahí
    g.goto(U + '/hoy.html#seguridad'); g.wait_for_selector('#seg-accesos .fila, #seg-accesos p')
    ok(all(g.is_visible(x) for x in ('#inv-anadir', '#seg-estado', '#salir')) and g.get_attribute('.tabs [data-sec=cuenta]', 'aria-current') == 'page', '«Cuenta» reúne invitados, seguridad y cerrar sesión')
    # un GPX sin altitud no es una ruta llana: nada de «0 D+»
    for u, sel in (('/rutas', '#rutas article'), ('/r/' + sa['id'], '#cifras > *'), ('/inicio', '#rutas .fila')):
        g.goto(U + u); g.wait_for_selector(sel); t = g.inner_text('body').split(); ok(not any(a == '0' and b_ == 'D+' for a, b_ in zip(t, t[1:])), f'{u.split("/")[1]}: sin altitud no pone «0 D+»')
        if u[1] == 'r' and u[2] == '/': ok(not g.is_visible('#perfil'), '  ni deja vacío el hueco del perfil')
    g.goto(U + '/rutas'); g.wait_for_selector('#rutas article'); ok(g.locator('article:has-text("Sin altitud") .mini-perfil').count() == 0, 'rutas: sin altitud no deja el hueco del perfil')
    # al quitar a un invitado, lo que tenía a la vista de todos se va también de la lista de abajo
    g.goto(U + '/hoy.html#cuenta'); g.wait_for_selector('#inv-suyo .fila'); antes = g.locator('#inv-suyo').inner_text(); g.on('dialog', lambda d: d.accept())
    g.locator('#inv-lista .fila', has_text='llana').locator('.quitar').click(); g.wait_for_timeout(1200)
    ok('Sin altitud' in antes and 'Sin altitud' not in g.locator('#inv-suyo').inner_text(), 'quitar a un invitado quita también sus rutas de la lista')
    g.goto(U + '/esto-no-existe'); ok(g.locator('.pestanas-sitio a').count() == 3 and 'no existe' in g.inner_text('h1').lower(), 'una página que no existe lleva el menú para seguir')
    g.goto(U + '/hoy.html#rutas')
    f = g.frame_locator('#marco-rutas'); f.locator('#pest-panel').wait_for(state='attached'); time.sleep(2)
    marco = g.locator('#marco-rutas').bounding_box()['height']
    fin = f.locator('body').evaluate("b => Math.max(...[...b.querySelectorAll('.card, section, details, form')].filter(e => e.offsetHeight).map(e => e.getBoundingClientRect().bottom))")
    ok(marco - fin < 60, f'«Mis rutas»: el marco mide {marco:.0f} px y el contenido acaba en {fin:.0f}')
    if len(sys.argv) > 1: g.screenshot(path=sys.argv[1] + '-rutas.png', full_page=True)
    e = enlace(entrar(IPHONE, 'prueba', 'clave')) or ''
    ok(e.startswith('org.traccar.client://config?url=') and '&id=' in e, 'en un iPhone, abre Traccar con sus datos')
    ok(enlace(entrar('Mozilla/5.0 (Windows NT 10.0) Chrome/140.0', 'prueba', 'clave')) is None, 'en el ordenador solo sale el código')
    g = entrar(ANDROID, 'ana', codigo); g.wait_for_selector('#pest-panel button', state='visible')
    for pest, titulo in (('rutas', 'Mis rutas'), ('carreras', 'Mis carreras')):
        g.evaluate("p => document.querySelector(`#pest-panel button[data-p=${p}]`).click()", pest)
        ok(g.inner_text('.topbar h1').lower() == titulo.lower(), f'invitada, pestaña {pest}: el título es «{titulo}»')
    # en su carrera, el botón grande es lo que toca: sin móvil conectado, conectarlo; lo secundario, plegado
    ok(g.inner_text('#directos .btn.principal').lower() == 'conectar mi móvil', 'sin móvil conectado, el botón principal es conectarlo')
    ok(not g.is_visible('#directos .dir-menos') and g.is_visible('#directos .dir-mas summary'), 'retirarse y borrar van plegados')
    g.click('#directos .b-movil'); ok(g.is_visible('#directos .paso-dir'), 'y al pulsarlo salen los pasos')
    # lo escrito en una ruta no se pierde
    avisos = []; g.on('dialog', lambda d: (avisos.append(d.message), d.accept()))
    g.click('#pest-panel button[data-p=rutas]'); g.click('#lista .btn'); g.wait_for_selector('#vista-ruta', state='visible')
    g.fill('#r-nombre', 'Con otro nombre'); g.click('#publicar'); g.wait_for_selector('#msg-pub.ok')
    ok(inv._leer_ruta(str(W), 'ana', det['id'])['nombre'] == 'Con otro nombre', 'publicar guarda antes lo escrito')
    r = g.evaluate("""async () => { const real = window.fetch, n = document.getElementById('r-nombre');
      window.fetch = async (u, o) => { if (String(u).endsWith('/ruta')) await new Promise(ok => setTimeout(ok, 500)); return real(u, o); };
      document.getElementById('guardar').click(); n.value = 'Escrito mientras guardaba'; n.dispatchEvent(new Event('input', { bubbles: true }));
      await new Promise(ok => setTimeout(ok, 2500)); window.fetch = real; return [n.value, sucio]; }""")
    ok(r == ['Escrito mientras guardaba', True], f'lo escrito mientras se guarda no se pierde ni se da por guardado {r}')
    avisos.clear(); g.fill('#r-nombre', 'Sin guardar'); g.click('#volver'); g.wait_for_selector('#vista-lista', state='visible')
    ok(any('sin guardar' in a for a in avisos), 'volver con cambios sin guardar: pregunta')
    # salir: sin red no se finge; con red se va lo de la cuenta y se queda lo de quien se apuntó sin ella
    g.evaluate("() => { localStorage.setItem('directo.' + 'b'.repeat(10), 'dir-otro'); localStorage.setItem('directo.' + 'b'.repeat(10) + '.anonimo', '1'); }")
    ok(g.evaluate("id => localStorage.getItem('directo.' + id + '.cuenta')", c['id']) == 'ana', 'su identificador queda a nombre de su cuenta')
    g.context.set_offline(True); g.click('#salir'); g.wait_for_selector('#msg-salir.err')
    ok('sigue abierta' in g.inner_text('#msg-salir'), 'salir sin red: dice que la sesión sigue abierta')
    g.context.set_offline(False); g.click('#salir'); g.wait_for_selector('#vista-login', state='visible')
    ok(g.evaluate("id => [localStorage.getItem('directo.' + id), localStorage.getItem('directo.' + 'b'.repeat(10))]", c['id']) == [None, 'dir-otro'],
       'salir con red: fuera lo de la cuenta y no lo de quien se apuntó sin ella')
    # apuntarse con el enlace y borrar los datos
    h = b.new_context(viewport={'width': 390, 'height': 844}, user_agent=ANDROID).new_page(); h.on('dialog', lambda d: d.accept())
    h.goto(U + '/d/' + c['id'] + '#unirse=' + c['invitacion']); h.fill('#u-nombre', 'Berto'); h.click('#u-boton'); h.wait_for_selector('#borrarme', state='visible')
    ok(len(dm.carrera(str(W), c['id'])['corredores']) == 2, 'se apunta con el enlace')
    if len(sys.argv) > 1: h.screenshot(path=sys.argv[1] + '-apuntado.png', full_page=True)
    h.click('#borrarme'); h.wait_for_selector('#r-msg:has-text("se han borrado")')
    ok([x['nombre'] for x in dm.carrera(str(W), c['id'])['corredores']] == ['Ana'] and not h.evaluate("id => localStorage.getItem('directo.' + id)", c['id']),
       'y borra sus datos de la carrera y de su móvil')
    # terminada: ya no hay móvil que preparar, pero su foto y sus datos se siguen pudiendo quitar
    h.goto(U + '/inicio'); h.evaluate("([i, k]) => { localStorage.setItem('directo.' + i, k); localStorage.setItem('directo.' + i + '.anonimo', '1'); }", [vieja['id'], viejo['ident']])
    h.goto(U + '/d/' + vieja['id']); h.wait_for_selector('#borrarme', state='visible'); h.wait_for_selector('#tit-movil:has-text("Tus datos")')
    ok(not h.is_visible('#movil') and not h.is_visible('#retirarme'), 'carrera terminada: queda «Borrar mis datos» y no lo del móvil')
    if len(sys.argv) > 1: h.screenshot(path=sys.argv[1] + '-terminada.png', full_page=True)
    h.click('#borrarme'); h.wait_for_selector('#r-msg:has-text("se han borrado")')
    ok([x['nombre'] for x in dm.carrera(str(W), vieja['id'])['corredores']] == ['Ana'], 'y funciona')
    # la portada con la copia guardada: no dice «En directo» con lo de hace horas
    copia = json.loads(urllib.request.urlopen(U + '/api/carreras').read()); copia['en_marcha'] = True
    q = b.new_context(viewport={'width': 390, 'height': 844}, service_workers='block').new_page()      # si no, contesta sw.js y no esto
    q.route('**/api/carreras', lambda r: r.fulfill(status=200, content_type='application/json', headers={'X-Sin-Red': 'Tue, 22 Dec 2026 10:00:00 GMT'}, body=json.dumps(copia)))
    q.goto(U + '/inicio'); q.wait_for_selector('#hero-pill:has-text("guardado")')
    ok('Sin conexión' in q.text_content('#hero-pill') and 'corriendo ahora' not in q.text_content('#hero-accion-tit'), 'portada sin red: dice que es lo guardado')
    if len(sys.argv) > 1: q.screenshot(path=sys.argv[1] + '-sinred.png')
    h.goto(U + '/d/' + c['id'])
    # el menú: abajo en el móvil, con las tres secciones a la vista, y nada se sale de ancho
    m = h.evaluate("""() => { const n = document.querySelector('.pestanas-sitio'), r = n.getBoundingClientRect();
        return { abajo: Math.abs(r.bottom - innerHeight) < 2, n: n.querySelectorAll('a').length, alto: Math.min(...[...n.querySelectorAll('a')].map(x => x.offsetHeight)),
                 pie: parseFloat(getComputedStyle(document.body).paddingBottom) >= r.height - 1, ancho: document.scrollingElement.scrollWidth <= screen.width }; }""")
    ok(m['abajo'] and m['n'] == 3 and m['alto'] >= 44 and m['pie'] and m['ancho'], f'menú: abajo, tres secciones que se pueden tocar y sin tapar el final de la página {m}')
    # los botones del mapa: 2D | 3D dice cuál está puesto, y los nombres se leen (llegaron a salir en blanco sobre blanco)
    h.wait_for_selector('#mapa .mapa-vista')
    puesto = lambda: h.eval_on_selector_all('#mapa .mapa-vista button', "b => b.filter(x => x.getAttribute('aria-pressed') === 'true').map(x => x.textContent).join()")
    antes = puesto(); h.click('#mapa .mapa-vista button >> text=3D'); h.click('#mapa .mapa-vista button >> text=3D')
    ok(antes == '2D' and puesto() == '3D', 'mapa: 2D | 3D marca el que se ve, y pulsar el mismo dos veces no lo cambia')
    col = h.evaluate("""() => { const p = document.createElement('div'); p.className = 'maplibregl-popup-content'; document.getElementById('mapa').append(p);
        const c = getComputedStyle(p), r = [c.color, c.backgroundColor]; p.remove(); return r.map(x => x.match(/\\d+/g).slice(0, 3).reduce((a, b) => a + +b, 0) / 3); }""")
    ok(col[0] - col[1] > 120, f'mapa: el nombre del corredor se lee sobre su etiqueta {col}')
    h.click('a.pie-priv'); h.wait_for_url('**/privacidad'); ok('Privacidad' in h.title(), 'el pie lleva a la página de privacidad')
    print('PANEL MAL' if malos else 'PANEL OK', flush=True)
    srv.terminate(); srv.wait(); shutil.rmtree(W, True)
    os._exit(bool(malos))                   # con el PC cargado, el navegador tarda minutos en cerrar
