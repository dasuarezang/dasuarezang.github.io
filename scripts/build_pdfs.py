"""Genera los PDF del CV (español, inglés y catalán) con estilo LaTeX a partir del contenido de la web.

Uso (desde la carpeta del repositorio):
    uv run --with playwright --with pypdfium2 python scripts/build_pdfs.py
(la primera vez: uv run --with playwright python -m playwright install chromium)

Lee los textos de index.html en cada idioma y los maqueta en una plantilla propia con la tipografía
Latin Modern (la de LaTeX, en scripts/fonts/). Se guardan como cv-daniel-suarez-es.pdf, -en.pdf y -ca.pdf
junto a index.html, y los botones "Descargar CV" de la web enlazan a ellos. Hay que volver a ejecutarlo cada
vez que cambie el contenido del CV (scripts/check.py avisa si los PDF han quedado desactualizados).
"""
import base64
import html
import pathlib
import sys

from playwright.sync_api import sync_playwright

from _site import ROOT, serve

LANGS = {'es': 'es-ES', 'en': 'en-US', 'ca': 'ca-ES'}
MAX_PAGES = 2

# Proyectos que van desarrollados, en este orden (id de la tarjeta en la web). El resto sale en una línea.
FEATURED = ['proyecto-6', 'proyecto-7', 'proyecto-1', 'proyecto-2']
# En el PDF cada proyecto principal va resumido (en la web están completos). Si cambia uno, revisar su resumen aquí.
SUMMARIES = {
    'proyecto-6': {
        'title': {'es': 'Kreix: finanzas personales offline y cifradas', 'en': 'Kreix: offline, encrypted personal finance',
                  'ca': 'Kreix: finances personals offline i xifrades'},
        'es': ['Aplicación de finanzas y cartera de inversión para Windows (Python, PySide6) que funciona sin conexión: importa extractos CSV y Excel sin duplicar movimientos y calcula patrimonio, ahorro, TIR y TWR.',
               'Datos protegidos con cifrado AES y clave derivada con PBKDF2; más de 650 pruebas automáticas, tres idiomas e instalador para Windows.',
               'Versión móvil como PWA, ejecutando el mismo código Python con Pyodide; los datos se traspasan con un QR animado, sin red.'],
        'en': ['Finance and investment portfolio app for Windows (Python, PySide6) that works offline: imports CSV and Excel statements without duplicates and computes net worth, savings, IRR and TWR.',
               'Data protected with AES encryption and a PBKDF2-derived key; more than 650 automated tests, three languages and a Windows installer.',
               'Mobile version as a PWA, running the same Python code with Pyodide; data is transferred with an animated QR code, no network.'],
        'ca': ["Aplicació de finances i cartera d'inversió per a Windows (Python, PySide6) que funciona sense connexió: importa extractes CSV i Excel sense duplicar moviments i calcula patrimoni, estalvi, TIR i TWR.",
               'Dades protegides amb xifratge AES i clau derivada amb PBKDF2; més de 650 proves automàtiques, tres idiomes i instal·lador per a Windows.',
               'Versió mòbil com a PWA, executant el mateix codi Python amb Pyodide; les dades es traspassen amb un QR animat, sense xarxa.']},
    'proyecto-7': {
        'title': {'es': 'MORFEO: pruebas de estrés con tráfico real',
                  'en': 'MORFEO: stress testing with real traffic',
                  'ca': "MORFEO: proves d'estrès amb trànsit real"},
        'es': ['Reto real de ITnow (PAE UPC), en un equipo de 8: un motor que analiza el .jar y los logs de una aplicación Java y genera planes de prueba de JMeter que reproducen el uso de sus clientes a cualquier escala.',
               'La aplicación se ejecuta aislada en Kubernetes, se sigue en Grafana y se obtiene un veredicto con el punto de rotura y los endpoints más débiles.',
               'Construí la API bancaria de referencia (Java 21, Spring Boot 3, PostgreSQL con réplicas), el simulador de usuarios y la recogida de logs.'],
        'en': ["Real ITnow challenge (UPC PAE), in a team of 8: an engine that analyses a Java application's .jar and logs and generates JMeter test plans that reproduce its customers' usage at any scale.",
               'The application runs isolated in Kubernetes, is monitored in Grafana and gets a verdict with its breaking point and weakest endpoints.',
               'I built the reference banking API (Java 21, Spring Boot 3, replicated PostgreSQL), the user simulator and the log collection.'],
        'ca': ["Repte real d'ITnow (PAE UPC), en un equip de 8: un motor que analitza el .jar i els logs d'una aplicació Java i genera plans de prova de JMeter que reprodueixen l'ús dels seus clients a qualsevol escala.",
               "L'aplicació s'executa aïllada a Kubernetes, se segueix a Grafana i s'obté un veredicte amb el punt de trencament i els endpoints més febles.",
               "Vaig construir l'API bancària de referència (Java 21, Spring Boot 3, PostgreSQL amb rèpliques), el simulador d'usuaris i la recollida de logs."]},
    'proyecto-1': {
        'title': {'es': 'Red P2P para distribuir tareas pesadas', 'en': 'P2P network to distribute heavy tasks',
                  'ca': 'Xarxa P2P per distribuir tasques pesades'},
        'es': ['Lideré el desarrollo en la HackUPC de una red P2P que reparte cargas de cómputo intensivas (LLMs) entre varios nodos.',
               'Implementé la red con JavaScript, HyperSwarm y SmolLM2, y diseñé la interfaz de control en HTML.'],
        'en': ['Led the development at HackUPC of a P2P network that shares compute-heavy workloads (LLMs) across nodes.',
               'Implemented the network with JavaScript, HyperSwarm and SmolLM2, and designed the HTML control interface.'],
        'ca': ['Vaig liderar a la HackUPC el desenvolupament d’una xarxa P2P que reparteix càrregues de còmput intensives (LLMs) entre nodes.',
               'Vaig implementar la xarxa amb JavaScript, HyperSwarm i SmolLM2, i vaig dissenyar la interfície de control en HTML.']},
    'proyecto-2': {
        'title': {'es': 'VitalLink: monitorización de salud con LoRaWAN', 'en': 'VitalLink: health monitoring over LoRaWAN',
                  'ca': 'VitalLink: monitoratge de salut amb LoRaWAN'},
        'es': ['Captura de constantes vitales con sensores BITalino (Bluetooth) y procesado en una Raspberry Pi 4 con Python.',
               'Envío a The Things Network con un Arduino MKR 1310 y un gateway LoRaWAN.',
               'Recepción y almacenamiento con Node-RED, MQTT y PostgreSQL, y panel clínico en Next.js.'],
        'en': ['Vital signs captured with BITalino sensors (Bluetooth) and processed on a Raspberry Pi 4 with Python.',
               'Sent to The Things Network with an Arduino MKR 1310 and a LoRaWAN gateway.',
               'Reception and storage with Node-RED, MQTT and PostgreSQL, plus a clinical dashboard in Next.js.'],
        'ca': ['Captura de constants vitals amb sensors BITalino (Bluetooth) i processament en una Raspberry Pi 4 amb Python.',
               'Enviament a The Things Network amb un Arduino MKR 1310 i un gateway LoRaWAN.',
               'Recepció i emmagatzematge amb Node-RED, MQTT i PostgreSQL, i panell clínic en Next.js.']},
}
OTHERS_TITLE = {'es': 'Otros proyectos', 'en': 'Other projects', 'ca': 'Altres projectes'}

# Recoge de la web los textos de un idioma (quita los de los otros dos) y la foto recortada en PNG
EXTRACT = """async lang => {
  const clean = el => {
    if (!el) return '';
    const c = el.cloneNode(true);
    c.querySelectorAll('.t-es,.t-en,.t-ca').forEach(x => { if (!x.classList.contains('t-' + lang)) x.remove(); });
    return c.textContent.replace(/\\s+/g, ' ').replace(/\\u2014|\\u2013/g, '-').trim();
  };
  const one = (root, sel) => clean(root.querySelector(sel));
  const all = (root, sel) => [...root.querySelectorAll(sel)];
  const title = id => one(document, '#' + id + ' .section-head h2');

  const img = document.querySelector('.profile-img');
  await img.decode();
  // Recorta los margenes vacios (la foto queda apoyada en la linea de la cabecera) y la deja en PNG sobre blanco,
  // igual que el papel y sin transparencias; una sombra suave dibuja el contorno del polo blanco
  const w = img.naturalWidth, h = img.naturalHeight;
  const t = document.createElement('canvas'); t.width = w; t.height = h;
  const tg = t.getContext('2d'); tg.drawImage(img, 0, 0);
  const px = tg.getImageData(0, 0, w, h).data;
  let x0 = w, y0 = h, x1 = 0, y1 = 0;
  for (let y = 0; y < h; y++) for (let x = 0; x < w; x++) if (px[(y * w + x) * 4 + 3] > 40) {
    x0 = Math.min(x0, x); x1 = Math.max(x1, x); y0 = Math.min(y0, y); y1 = Math.max(y1, y);
  }
  const m = 8, c = document.createElement('canvas');
  c.width = x1 - x0 + 1 + 2 * m; c.height = y1 - y0 + 1 + m;
  const g = c.getContext('2d');
  g.fillStyle = '#fff'; g.fillRect(0, 0, c.width, c.height);
  g.shadowColor = 'rgba(15,23,42,.38)'; g.shadowBlur = 7;
  g.drawImage(t, x0, y0, x1 - x0 + 1, y1 - y0 + 1, m, m, x1 - x0 + 1, y1 - y0 + 1);

  const edu = document.querySelector('#educacion .edu-card');
  return {
    photo: c.toDataURL('image/png'),
    name: one(document, '.hero h1'),
    loc: one(document, '.hero .loc'),
    mail: document.querySelector('.contact-row a[href^="mailto:"]').getAttribute('href').slice(7),
    links: all(document, '.contact-row a[data-print]').map(a => ({ href: a.href, text: a.dataset.print })),
    titles: { about: title('sobre-mi'), edu: title('educacion'), exp: title('experiencia'),
              skills: title('habilidades'), certs: title('certificados'), proj: title('proyectos') },
    about: all(document, '#sobre-mi .about-text p').map(clean),
    edu: { degree: one(edu, 'h3'), school: one(edu, '.school'), mention: one(edu, '.mention'), period: one(edu, '.period') },
    exp: all(document, '#experiencia .tl-item').map(it => {
      const roles = all(it, '.tl-r').map(r => ({ title: one(r, 'h4'), period: one(r, '.r-period'), points: all(r, 'li').map(clean) }));
      const period = one(it, '.tl-head .period');
      if (roles.length) return { org: one(it, '.tl-head h3'), period, roles };
      return { org: one(it, '.tl-role'), period, roles: [{ title: one(it, '.tl-head h3'), period: '', points: all(it, ':scope > ul > li').map(clean) }] };
    }),
    skills: all(document, '#habilidades .skill-group').map(s => ({ name: one(s, 'h3'), items: all(s, 'ul.ls > li').map(clean) })),
    certs: all(document, '#certificados .cert-item').map(a => ({
      name: one(a, '.name'), issuer: one(a.closest('.cert-group'), '.cert-issuer'), date: one(a, '.date'), href: a.href })),
    projects: all(document, '.proj-card:not(.is-clone)').map(p => ({
      id: p.id, title: one(p, 'h3'), date: one(p, '.date'), points: all(p, ':scope > ul > li').map(clean),
      tags: all(p, '.proj-tags > span').map(clean),
      repo: (p.querySelector('a.proj-link[href*="github.com"]') || {}).href || '' })),
  };
}"""

CSS = """
@page { size: A4; margin: 10mm 16mm; }
* { margin: 0; padding: 0; box-sizing: border-box; }
body { font: 10.8pt/1.32 'LM Roman', serif; color: #000; font-variant-ligatures: none; }
a { color: inherit; text-decoration: none; }
.link { color: #0b3d91; }
header { display: flex; align-items: center; gap: 8mm; border-bottom: .5pt solid #000; }
header img { display: block; height: 38mm; width: auto; flex: none; align-self: flex-end; }
header div { flex: 1; text-align: center; padding-right: 20mm; padding-bottom: 2mm; }
h1 { font-size: 22pt; line-height: 1.15; margin-bottom: 1.5mm; }
header p { line-height: 1.38; }
.loc { font-weight: 700; margin-bottom: 1.6mm; }
header p a { color: #0b3d91; }
h2 { font-size: 11.5pt; text-transform: uppercase; margin: 3mm 0 1.5mm; padding-bottom: .6mm; border-bottom: .5pt solid #000; break-after: avoid; }
.justify + .justify { margin-top: 1.4mm; }
.row { display: flex; justify-content: space-between; align-items: baseline; gap: 5mm; break-after: avoid; }
.row > :last-child:not(:first-child) { flex: none; font-style: italic; }
.entry { break-inside: avoid; }
.entry + .entry { margin-top: 2.4mm; }
.role { font-style: italic; margin-top: .8mm; }
ul { list-style: none; margin-top: .6mm; }
li { position: relative; padding-left: 5mm; break-inside: avoid; }
li + li { margin-top: .5mm; }
li::before { content: '\\2022'; position: absolute; left: 1.5mm; }
.tags { font-size: 10pt; margin-top: .4mm; }
"""


def font_faces():
    faces = ''
    for name, weight, style in (('regular', 400, 'normal'), ('bold', 700, 'normal'),
                                ('italic', 400, 'italic'), ('bolditalic', 700, 'italic')):
        data = base64.b64encode((ROOT / 'scripts' / 'fonts' / ('lmroman10-%s.otf' % name)).read_bytes()).decode()
        faces += ("@font-face { font-family: 'LM Roman'; font-weight: %d; font-style: %s; "
                  "src: url(data:font/otf;base64,%s); }" % (weight, style, data))
    return faces


def render(d, lang):
    e = html.escape

    def bullets(points):
        return '<ul>%s</ul>' % ''.join('<li>%s</li>' % e(p) for p in points)

    def row(left, right=''):
        return '<div class="row"><span>%s</span>%s</div>' % (left, '<span>%s</span>' % e(right) if right else '')

    def section(key, body):
        return '<h2>%s</h2>%s' % (e(d['titles'][key]), body)

    contact = ['<a href="mailto:%s">%s</a>' % (e(d['mail']), e(d['mail']))]
    contact += ['<a href="%s">%s</a>' % (e(l['href']), e(l['text'])) for l in d['links']]
    head = '<header><img src="%s" alt=""><div><h1>%s</h1><p class="loc">%s</p><p>%s</p></div></header>' % (
        d['photo'], e(d['name']), e(d['loc']), '<br>'.join(contact))

    about = ''.join('<p class="justify">%s</p>' % e(p) for p in d['about'])

    ed = d['edu']
    edu = (row('<b>%s</b> | <i>%s</i>' % (e(ed['school']), e(ed['degree']))) +
           bullets([ed['period'], ed['mention']]))

    exp = ''
    for x in d['exp']:
        exp += '<div class="entry">' + row('<b>%s</b>' % e(x['org']), x['period'])
        for r in x['roles']:
            exp += '<div class="role">%s</div>' % row(e(r['title']), r['period']) + bullets(r['points'])
        exp += '</div>'

    skills = '<ul>%s</ul>' % ''.join(
        '<li><b>%s:</b> %s.</li>' % (e(s['name']), e(', '.join(s['items']))) for s in d['skills'])

    # Agrupados por entidad: se leen de un vistazo y no repiten entidad y fecha en cada linea
    groups = {}
    for c in d['certs']:
        groups.setdefault((c['issuer'], c['date']), []).append('<a class="link" href="%s">%s</a>' % (e(c['href']), e(c['name'])))
    certs = '<ul>%s</ul>' % ''.join(
        '<li><b>%s</b> (%s): %s.</li>' % (e(issuer), e(date), '; '.join(names)) for (issuer, date), names in groups.items())

    by_id = {p['id']: p for p in d['projects']}
    proj = ''
    for pid in FEATURED:
        p = by_id[pid]
        repo = ' <a class="link" href="%s">[GitHub]</a>' % e(p['repo']) if p['repo'] else ''
        short = SUMMARIES[pid]
        proj += ('<div class="entry">' + row('<b>%s</b>%s' % (e(short['title'][lang]), repo), p['date']) +
                 bullets(short[lang]) + '</div>')
    others = ''.join('<li>%s (%s)</li>' % (
        '<a class="link" href="%s">%s</a>' % (e(p['repo']), e(p['title'])) if p['repo'] else e(p['title']), e(p['date']))
        for p in d['projects'] if p['id'] not in FEATURED)
    if others:
        proj += '<div class="entry">' + row('<b>%s</b>' % OTHERS_TITLE[lang]) + '<ul>%s</ul></div>' % others

    title = 'CV - %s (%s)' % (d['name'], lang.upper())
    return ('<!doctype html><html lang="%s"><head><meta charset="utf-8"><title>%s</title><style>%s%s</style></head><body>'
            % (lang, e(title), font_faces(), CSS)) + head + section('about', about) + section('edu', edu) + \
        section('exp', exp) + section('skills', skills) + section('certs', certs) + section('proj', proj) + '</body></html>'


def build(out_dir=ROOT):
    """Genera los tres PDF en out_dir y devuelve {idioma: ruta}."""
    srv, base = serve()
    result = {}
    with sync_playwright() as p:
        browser = p.chromium.launch()
        for lang, locale in LANGS.items():
            ctx = browser.new_context(locale=locale)
            page = ctx.new_page()
            page.goto(base + '/index.html')
            data = page.evaluate(EXTRACT, lang)
            cv = ctx.new_page()
            cv.set_content(render(data, lang))
            cv.evaluate('document.fonts.ready')
            path = pathlib.Path(out_dir) / ('cv-daniel-suarez-%s.pdf' % lang)
            path.write_bytes(cv.pdf(prefer_css_page_size=True, print_background=True))
            result[lang] = path
            ctx.close()
        browser.close()
    srv.shutdown()
    return result


def pages_and_text(path):
    import pypdfium2 as pdfium
    pdf = pdfium.PdfDocument(pathlib.Path(path).read_bytes())
    try:
        text = ' '.join(pdf[i].get_textpage().get_text_range() for i in range(len(pdf)))
        return len(pdf), ' '.join(text.split())
    finally:
        pdf.close()


if __name__ == '__main__':
    ok = True
    for lang, path in build().items():
        n, _ = pages_and_text(path)
        print('%s: %s (%d páginas, %d KB)' % (lang, path.name, n, path.stat().st_size // 1024))
        if n > MAX_PAGES:
            ok = False
            print('  AVISO: pasa de %d páginas; hay que acortar contenido o ajustar el CSS de impresión' % MAX_PAGES)
    sys.exit(0 if ok else 1)
