"""El panel desde el móvil: conectar ese mismo móvil sin escanear su propia pantalla, «Mis rutas» sin hueco
vacío debajo y los títulos de cada pestaña. Necesita Playwright (no corre en la CI)."""
import atexit, hashlib, os, pathlib, shutil, subprocess, sys, time, urllib.request
from playwright.sync_api import sync_playwright

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from comun import RAIZ, carpeta, puerto_libre
W = carpeta('panel')
for f in [*RAIZ.glob('*.html'), *RAIZ.glob('*.js'), *RAIZ.glob('*.css'), *RAIZ.glob('*.png')]:
    shutil.copy(f, W / f.name)              # el panel entero (la carpeta común solo trae la web pública)
sys.path.insert(0, str(W / 'herramientas'))
import invitados as inv
codigo = inv.crear(str(W), 'ana', 30, 'Ana')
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
    g.click('#m-cerrar'); g.goto(U + '/hoy.html#rutas')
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
    print('PANEL MAL' if malos else 'PANEL OK', flush=True)
    srv.terminate(); srv.wait(); shutil.rmtree(W, True)
    os._exit(bool(malos))                   # con el PC cargado, el navegador tarda minutos en cerrar
