#!/usr/bin/env python3
"""يجهّز مشروع الأندرويد بعد `npx cap add android`:
- أيقونة التطبيق (عادية ودائرية وأمامية للأيقونة التكيّفية)
- أيقونة شريط الإشعارات ic_stat_icon (هلال أبيض على خلفية شفافة)
- صلاحيات الإشعارات والتنبيه الدقيق والموقع
- رقم الإصدار: versionCode = GITHUB_RUN_NUMBER و versionName = 1.0.<GITHUB_RUN_NUMBER>
- التوقيع بمفتاح ثابت (KS_PATH / KS_PASS / KS_ALIAS) كي يتحدّث التطبيق فوق القديم بدون حذف بياناته
- حقن رقم البناء داخل index.html ليعرف التطبيق نسخته عند فحص التحديثات
- طبقة جافا أصلية للمنبّهات: RuhAlarmReceiver (setAlarmClock) + ملحق RuhBattery.scheduleAlarms + إعدادات WebView في MainActivity
"""
import os, re, sys
from PIL import Image, ImageDraw

RES = 'android/app/src/main/res'
MANIFEST = 'android/app/src/main/AndroidManifest.xml'
if not os.path.isdir(RES):
    sys.exit('android project not found: run `npx cap add android` first')

def load(*names):
    for n in names:
        if os.path.exists(n):
            return Image.open(n).convert('RGBA')
    sys.exit('icon not found: ' + ', '.join(names))

icon = load('icon-512.png', 'www/icon-512.png')
maskable = load('icon-maskable-512.png', 'icon-512.png', 'www/icon-512.png')

def save(img, path, size):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    img.resize((size, size), Image.LANCZOS).save(path)

def circle(img, size):
    im = img.resize((size, size), Image.LANCZOS)
    mask = Image.new('L', (size * 4, size * 4), 0)
    ImageDraw.Draw(mask).ellipse((0, 0, size * 4 - 1, size * 4 - 1), fill=255)
    mask = mask.resize((size, size), Image.LANCZOS)
    out = Image.new('RGBA', (size, size), (0, 0, 0, 0))
    out.paste(im, (0, 0), mask)
    return out

launcher = {'mdpi': 48, 'hdpi': 72, 'xhdpi': 96, 'xxhdpi': 144, 'xxxhdpi': 192}
foreground = {'mdpi': 108, 'hdpi': 162, 'xhdpi': 216, 'xxhdpi': 324, 'xxxhdpi': 432}
for d, s in launcher.items():
    base = os.path.join(RES, 'mipmap-' + d)
    save(icon, os.path.join(base, 'ic_launcher.png'), s)
    circle(icon, s).save(os.path.join(base, 'ic_launcher_round.png'))
    save(maskable, os.path.join(base, 'ic_launcher_foreground.png'), foreground[d])

os.makedirs(os.path.join(RES, 'values'), exist_ok=True)
with open(os.path.join(RES, 'values', 'ic_launcher_background.xml'), 'w') as f:
    f.write('<?xml version="1.0" encoding="utf-8"?>\n<resources>\n    <color name="ic_launcher_background">#0B0D10</color>\n</resources>\n')

# الأيقونة التكيّفية تشير صراحةً إلى صور mipmap التي كتبناها
os.makedirs(os.path.join(RES, 'mipmap-anydpi-v26'), exist_ok=True)
for n in ('ic_launcher', 'ic_launcher_round'):
    with open(os.path.join(RES, 'mipmap-anydpi-v26', n + '.xml'), 'w') as f:
        f.write('<?xml version="1.0" encoding="utf-8"?>\n<adaptive-icon xmlns:android="http://schemas.android.com/apk/res/android">\n    <background android:drawable="@color/ic_launcher_background"/>\n    <foreground android:drawable="@mipmap/ic_launcher_foreground"/>\n</adaptive-icon>\n')
# حذف نسخة الأيقونة المتجهة الافتراضية كي لا يحدث تعارض بالأسماء
import glob
for p in glob.glob(os.path.join(RES, 'drawable*', 'ic_launcher_foreground.xml')):
    os.remove(p)

# أيقونة الإشعار: يجب أن تكون بيضاء على شفاف (أندرويد يلوّنها بـ iconColor)
# الهلال بقناع: قرص كبير ناقص قرص أصغر (بلا أي نجمة)
def crescent(size):
    S = 768
    mask = Image.new('L', (S, S), 0)
    md = ImageDraw.Draw(mask)
    md.ellipse((90, 120, 90 + 540, 120 + 540), fill=255)
    cut = Image.new('L', (S, S), 0)
    ImageDraw.Draw(cut).ellipse((230, 60, 230 + 500, 60 + 500), fill=255)
    from PIL import ImageChops
    mask = ImageChops.subtract(mask, cut)
    white = Image.new('RGBA', (S, S), (255, 255, 255, 255))
    out = Image.new('RGBA', (S, S), (0, 0, 0, 0))
    out.paste(white, (0, 0), mask)
    return out.resize((size, size), Image.LANCZOS)

for d, s in {'mdpi': 24, 'hdpi': 36, 'xhdpi': 48, 'xxhdpi': 72, 'xxxhdpi': 96}.items():
    p = os.path.join(RES, 'drawable-' + d, 'ic_stat_icon.png')
    os.makedirs(os.path.dirname(p), exist_ok=True)
    crescent(s).save(p)

# صلاحيات
perms = [
    'android.permission.POST_NOTIFICATIONS',
    'android.permission.SCHEDULE_EXACT_ALARM',
    'android.permission.USE_EXACT_ALARM',
    'android.permission.RECEIVE_BOOT_COMPLETED',
    'android.permission.VIBRATE',
    'android.permission.WAKE_LOCK',
    'android.permission.REQUEST_IGNORE_BATTERY_OPTIMIZATIONS',
    'android.permission.ACCESS_COARSE_LOCATION',
    'android.permission.ACCESS_FINE_LOCATION',
]
m = open(MANIFEST, encoding='utf-8').read()
add = ''.join('    <uses-permission android:name="%s" />\n' % p for p in perms if p not in m)
if add:
    m = re.sub(r'(\s*<application)', '\n' + add.rstrip('\n') + r'\n\1', m, count=1)
open(MANIFEST, 'w', encoding='utf-8').write(m)
print('prepared icons, notification icon and permissions')

# ---------- رقم الإصدار ----------
run = os.environ.get('GITHUB_RUN_NUMBER', '1')
if not run.isdigit():
    run = '1'
GRADLE = 'android/app/build.gradle'
g = open(GRADLE, encoding='utf-8').read()
g, n1 = re.subn(r'versionCode\s+\d+', 'versionCode ' + run, g, count=1)
g, n2 = re.subn(r'versionName\s+"[^"]*"', 'versionName "1.0.' + run + '"', g, count=1)
if not (n1 and n2):
    sys.exit('versionCode/versionName not found in build.gradle')

# ---------- التوقيع بمفتاح ثابت ----------
if os.environ.get('KS_PATH') and 'signingConfigs {' not in g:
    signing = (
        '    signingConfigs {\n'
        '        release {\n'
        '            storeFile file(System.getenv("KS_PATH"))\n'
        '            storePassword System.getenv("KS_PASS")\n'
        '            keyAlias System.getenv("KS_ALIAS")\n'
        '            keyPassword System.getenv("KS_PASS")\n'
        '        }\n'
        '    }\n'
    )
    g, n3 = re.subn(r'(\n\s*buildTypes\s*\{)', '\n' + signing + r'\1', g, count=1)
    g, n4 = re.subn(r'(buildTypes\s*\{\s*release\s*\{)', r'\1\n            signingConfig signingConfigs.release', g, count=1)
    if not (n3 and n4):
        sys.exit('could not patch signing config into build.gradle')
open(GRADLE, 'w', encoding='utf-8').write(g)
print('versionCode', run, 'versionName 1.0.' + run)

# ---------- رقم البناء داخل التطبيق ----------
for page in ('www/index.html',):
    if os.path.exists(page):
        t = open(page, encoding='utf-8').read()
        if 'var APP_BUILD = 0;' in t:
            open(page, 'w', encoding='utf-8').write(t.replace('var APP_BUILD = 0;', 'var APP_BUILD = ' + run + ';', 1))
            print('APP_BUILD =', run)


# ---------- مصحف المدينة الأخضر (صور محلية 1..604) ----------
# 1) تنظيف: أي .jpg في جذر المشروع أو في www (صور المصحف الأزرق القديمة) لا تدخل الـAPK أبدًا
import glob, shutil, subprocess, urllib.request, tempfile, json
for _f in glob.glob('*.jpg') + glob.glob('*.JPG') + glob.glob('www/*.jpg') + glob.glob('www/*.JPG'):
    try:
        os.remove(_f); print('removed old image:', _f)
    except OSError as e:
        print('could not remove', _f, e)

# 2) تنزيل PDF مصحف المدينة 1441 (الأخضر) وقت البناء ثم تحويله إلى www/mushaf/N.jpg
MUSHAF_URLS = [
    'https://archive.org/download/MushafMadinaHafsGreen1441/MushafMadinaHafsGreen1441_med.pdf',
    'https://archive.org/download/MushafMadinaHafsGreen1441/MushafMadinaHafsGreen1441.pdf',
]
def build_mushaf():
    out = os.path.join('www', 'mushaf')
    shutil.rmtree(out, ignore_errors=True)
    tmp = tempfile.mkdtemp()
    pdf = os.path.join(tmp, 'mushaf.pdf')
    ok = False
    for url in MUSHAF_URLS:
        try:
            print('downloading', url)
            req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0'})
            with urllib.request.urlopen(req, timeout=600) as r, open(pdf, 'wb') as f:
                shutil.copyfileobj(r, f)
            if os.path.getsize(pdf) > 1000000 and open(pdf, 'rb').read(4) == b'%PDF':
                ok = True; break
            print('file too small or not a PDF, trying next URL')
        except Exception as e:
            print('download failed:', e)
    if not ok:
        print('WARNING: mushaf PDF not downloaded; app will use the embedded text mushaf'); return
    total = 0
    try:
        info = subprocess.run(['pdfinfo', pdf], capture_output=True, text=True).stdout
        total = int(re.search(r'Pages:\s+(\d+)', info).group(1))
    except Exception:
        try:
            import pypdfium2 as pdfium
            total = len(pdfium.PdfDocument(pdf))
        except Exception as e:
            print('WARNING: cannot read page count:', e); return
    # صفحات الغلاف/الفهرس في البداية: الفرق عن 604 (يمكن فرضه بالمتغير MUSHAF_FRONT)
    front = int(os.environ['MUSHAF_FRONT']) if os.environ.get('MUSHAF_FRONT', '').isdigit() else max(0, total - 604)
    print('pdf pages:', total, '| front pages skipped:', front)
    if total - front < 604:
        print('WARNING: PDF has fewer than 604 pages; skipping'); return
    os.makedirs(out, exist_ok=True)
    first, last = front + 1, front + 604
    if shutil.which('pdftoppm'):
        subprocess.run(['pdftoppm', '-jpeg', '-jpegopt', 'quality=86', '-r', '170', '-f', str(first), '-l', str(last), pdf, os.path.join(tmp, 'p')], check=True)
        files = sorted(glob.glob(os.path.join(tmp, 'p-*.jpg')))
        for i, f in enumerate(files[:604], 1):
            shutil.move(f, os.path.join(out, '%d.jpg' % i))
    else:
        import pypdfium2 as pdfium
        doc = pdfium.PdfDocument(pdf)
        for i in range(604):
            doc[front + i].render(scale=170 / 72).to_pil().convert('RGB').save(os.path.join(out, '%d.jpg' % (i + 1)), 'JPEG', quality=86)
    n = len(glob.glob(os.path.join(out, '*.jpg')))
    json.dump({'pages': n, 'front': front, 'total': total}, open(os.path.join(out, 'info.json'), 'w'))
    shutil.rmtree(tmp, ignore_errors=True)
    print('mushaf pages written:', n)
BUILD_MUSHAF_IMAGES = False  # معطّل: صور المصحف تضخّم الـAPK (~365MB). غيّرها إلى True لتفعيلها
try:
    if BUILD_MUSHAF_IMAGES:
        build_mushaf()
except Exception as e:
    print('WARNING: mushaf build failed:', e)


# ---------- مصحف المدينة المتجه (SVG): ٦٠٤ صفحة تُحمَّل وقت البناء وتُضمَّن في الـAPK ----------
MUSHAF_SVG_URL = os.environ.get('MUSHAF_SVG_URL', 'https://github.com/apkhpals-svg/ruh-almuslim/releases/download/mushaf-v1/ligature-basd-svg.zip')
BUILD_MUSHAF_SVG = os.environ.get('BUILD_MUSHAF_SVG', '0') == '1'   # افتراضيًا معطّل: الـAPK ~٦MB بالمصحف النصي المحلي (يعمل بلا إنترنت). اضبط BUILD_MUSHAF_SVG=1 لتضمين صفحات SVG (APK ~٦٠MB وقد يفشل تثبيته/تنزيله على بعض الأجهزة)
import zipfile
NUM=re.compile(r'([a-zA-Z])|(-?(?:\d*\.\d+|\d+\.?))')
def fmt(t):
    neg=t.startswith('-'); t=t.lstrip('-')
    if '.' in t:
        a,b=t.split('.'); b=b.rstrip('0')
        t=(a if a!='0' else '')+('.'+b if b else '')
        if t=='': t='0'
    else: t=t.lstrip('0') or '0'
    return ('-' if neg else '')+t
def path(d):
    out=[];prev=None
    for m in NUM.finditer(d):
        if m.group(1): out.append(m.group(1)); prev=None; continue
        n=fmt(m.group(2))
        if prev is not None and not n.startswith('-') and not (n.startswith('.') and '.' in prev): out.append(' ')
        out.append(n); prev=n
    return ''.join(out)
# ---- تحويل صفحات SVG: تلوين (نص #141210 / زخرفة زمردية #156148 / أرقام الآيات ذهبية) + قصّ الهوامش + تصغير ----
SVG_COL = {'t': '#141210', 'a': '#156148', 'n': '#A8821F'}
SVG_BOX = {0: (72.2, 11.6, 355.8, 524.1), 1: (25.7, 11.6, 309.4, 524.1)}   # حدود المحتوى للصفحات الزوجية/الفردية (٣–٦٠٤) بعد حذف علامات الهامش
SVG_PAD = 1.6
import xml.etree.ElementTree as ET
_NS = '{http://www.w3.org/2000/svg}'
_TOK = re.compile(r'([MmLlHhVvCcSsQqTtAaZz])|(-?(?:\d*\.\d+|\d+\.?)(?:[eE][-+]?\d+)?)')
_NARG = {'M': 2, 'L': 2, 'H': 1, 'V': 1, 'C': 6, 'S': 4, 'Q': 4, 'T': 2, 'A': 7, 'Z': 0}
def _bbox(d):
    toks = _TOK.findall(d); cmd = None; x = y = sx = sy = 0.0
    xs = []; ys = []; args = []; i = 0; n = len(toks)
    def add(px, py): xs.append(px); ys.append(py)
    while i < n:
        c, v = toks[i]
        if c:
            cmd = c; i += 1
            if cmd in 'Zz': x, y = sx, sy; continue
        else:
            if cmd is None: i += 1; continue
        up = cmd.upper(); k = _NARG[up]
        if k == 0: continue
        vals = []
        while len(vals) < k and i < n:
            c2, v2 = toks[i]
            if c2: break
            vals.append(float(v2)); i += 1
        if len(vals) < k: break
        rel = cmd.islower()
        if up == 'M':
            nx, ny = vals; 
            if rel: nx += x; ny += y
            x, y = nx, ny; sx, sy = x, y; add(x, y); cmd = 'l' if rel else 'L'
        elif up == 'L':
            nx, ny = vals
            if rel: nx += x; ny += y
            x, y = nx, ny; add(x, y)
        elif up == 'H':
            nx = vals[0] + (x if rel else 0); x = nx; add(x, y)
        elif up == 'V':
            ny = vals[0] + (y if rel else 0); y = ny; add(x, y)
        elif up == 'C':
            p = vals[:]
            if rel: p = [p[0]+x, p[1]+y, p[2]+x, p[3]+y, p[4]+x, p[5]+y]
            add(p[0], p[1]); add(p[2], p[3]); add(p[4], p[5]); x, y = p[4], p[5]
        elif up in 'SQ':
            p = vals[:]
            if rel: p = [p[0]+x, p[1]+y, p[2]+x, p[3]+y]
            add(p[0], p[1]); add(p[2], p[3]); x, y = p[2], p[3]
        elif up == 'T':
            nx, ny = vals
            if rel: nx += x; ny += y
            x, y = nx, ny; add(x, y)
        elif up == 'A':
            nx, ny = vals[5], vals[6]
            if rel: nx += x; ny += y
            x, y = nx, ny; add(x, y)
    if not xs: return None
    return min(xs), min(ys), max(xs), max(ys)

_FMT = re.compile(r'([a-zA-Z])|(-?(?:\d*\.\d+|\d+\.?))')
def _fmt(t):
    neg = t.startswith('-'); t = t.lstrip('-')
    if '.' in t:
        a, b = t.split('.'); b = b.rstrip('0')
        t = (a if a != '0' else '') + ('.' + b if b else '')
        if t == '': t = '0'
    else: t = t.lstrip('0') or '0'
    return ('-' if neg else '') + t
def _path(d):
    out = []; prev = None
    for m in _FMT.finditer(d):
        if m.group(1): out.append(m.group(1)); prev = None; continue
        n = _fmt(m.group(2))
        if prev is not None and not n.startswith('-') and not (n.startswith('.') and '.' in prev): out.append(' ')
        out.append(n); prev = n
    return ''.join(out)

_ACC = ('md-aya-mark', 'md-juz-star', 'md-non-quranic-header-surah-name', 'md-non-quranic-page-number', 'md-non-quranic-header-juz-name', 'md-non-quranic-margin-juz-hisb')
TXT, ACC, NUM = 't', 'a', 'n'
def _gbox(e):
    xs0 = []; 
    for pa in e.iter(_NS + 'path'):
        d = pa.get('d'); bb = _bbox(d) if d else None
        if bb: xs0.append(bb)
    if not xs0: return None
    return (min(b[0] for b in xs0), min(b[1] for b in xs0), max(b[2] for b in xs0), max(b[3] for b in xs0))
def convert(src, deep=False):
    """returns (runs, bbox): runs = [(cls, dy, [d,...])] in document order. deep=True يحسب الحدود الدقيقة ويصحّح موضع ترويسة السورة (صفحتا ١ و٢)"""
    root = ET.fromstring(src.encode('utf-8') if isinstance(src, str) else src)
    # إزاحة ترويسة السورة الواقعة خطأً في أعلى الصفحة (صفحتا ١ و٢) إلى موضعها فوق أول سطر نصي
    dys = {}
    inner = None
    for g in root.iter(_NS + 'g'):
        if g.get('id') == 'md-page-inner': inner = g; break
    if deep and inner is not None and inner.get('data-rect'):
        top = float(inner.get('data-rect').split(',')[1])
        lines = [g for g in inner if (g.get('id') or '').startswith('md-line')]
        boxes = [_gbox(g) for g in lines]
        for k, g in enumerate(lines):
            if g.get('data-type') == 'surah-name' and boxes[k] and k > 0 and boxes[k][1] < top + 12:
                nxt = next((boxes[q] for q in range(k + 1, len(lines)) if boxes[q]), None)
                if nxt: dys[id(g)] = nxt[1] - 8.2 - boxes[k][3]
    items = []
    def walk(e, acc, num, dy):
        for ch in e:
            tag = ch.tag.replace(_NS, '')
            if tag == 'path':
                d = ch.get('d')
                if d: items.append((NUM if num else (ACC if acc else TXT), dy, d))
            elif tag == 'g':
                gid = ch.get('id') or ''; ty = ch.get('data-type') or ''
                if gid.startswith('md-non-quranic-margin'): continue   # علامات الحزب بالهامش الخارجي: تُحذف لتمتد الآيات بعرض الشاشة
                walk(ch, acc or gid.startswith(_ACC) or ty == 'surah-name', num or gid.startswith('md-number'), dys.get(id(ch), dy))
    walk(root, False, False, 0.0)
    if len(items) < 50: raise ValueError('few paths')
    runs = []; bx = [1e9, 1e9, -1e9, -1e9]
    for cls, dy, d in items:
        bb = _bbox(d) if deep else None
        if bb:
            bx[0] = min(bx[0], bb[0]); bx[1] = min(bx[1], bb[1] + dy); bx[2] = max(bx[2], bb[2]); bx[3] = max(bx[3], bb[3] + dy)
        if runs and runs[-1][0] == cls and runs[-1][1] == dy: runs[-1][2].append(_path(d))
        else: runs.append((cls, dy, [_path(d)]))
    return runs, tuple(bx)

def render(runs, vb, colors):
    out = ['<svg xmlns="http://www.w3.org/2000/svg" viewBox="%s">' % vb]
    for cls, dy, ds in runs:
        out.append('<g fill="%s"%s>%s</g>' % (colors[cls], (' transform="translate(0 %s)"' % ('%.2f' % dy).rstrip('0').rstrip('.')) if dy else '', ''.join('<path d="%s"/>' % d for d in ds)))
    out.append('</svg>')
    return ''.join(out)

def minify_svg_text(s, n=3):
    deep = n <= 2
    runs, bb = convert(s, deep)
    if deep: box = bb
    else:
        box = SVG_BOX[n % 2]
    vb = '%.2f %.2f %.2f %.2f' % (box[0] - SVG_PAD, box[1] - SVG_PAD, box[2] - box[0] + 2 * SVG_PAD, box[3] - box[1] + 2 * SVG_PAD)
    return render(runs, vb, SVG_COL)

def build_mushaf_svg():
    out = os.path.join('www', 'mushaf_svg')
    shutil.rmtree(out, ignore_errors=True)
    tmp = tempfile.mkdtemp()
    zp = os.path.join(tmp, 'mushaf_svg.zip')
    ok = False
    for attempt in range(3):
        try:
            print('downloading', MUSHAF_SVG_URL)
            req = urllib.request.Request(MUSHAF_SVG_URL, headers={'User-Agent': 'Mozilla/5.0'})
            with urllib.request.urlopen(req, timeout=900) as r, open(zp, 'wb') as f:
                shutil.copyfileobj(r, f)
            if zipfile.is_zipfile(zp) and os.path.getsize(zp) > 1000000:
                ok = True; break
            print('not a valid zip, retrying')
        except Exception as e:
            print('download failed:', e)
    if not ok:
        print('WARNING: mushaf SVG zip not downloaded; app will use the text mushaf (mushaf_data.json)'); return
    pages = {}
    with zipfile.ZipFile(zp) as z:
        for info in z.infolist():
            name = info.filename
            base = os.path.basename(name)
            if info.is_dir() or '__MACOSX' in name or base.startswith('._') or info.file_size == 0:
                continue
            m = re.match(r'^(\d{1,3})\.svg$', base)
            if not m or not (1 <= int(m.group(1)) <= 604):
                continue
            pages[int(m.group(1))] = info
        if len(pages) < 604:
            print('WARNING: only', len(pages), 'clean pages found; skipping SVG mushaf'); return
        os.makedirs(out, exist_ok=True)
        total = 0
        for sn in (3, 4, 5, 6, 101, 102, 301, 302, 500, 501, 603, 604):   # فحص حدود القصّ على عيّنة؛ إن خرج محتوى عنها نوسّعها
            try:
                _r, sb = convert(z.read(pages[sn]).decode('utf-8-sig'), True)
            except Exception:
                continue
            cb = SVG_BOX[sn % 2]
            nb = (min(cb[0], sb[0]), min(cb[1], sb[1]), max(cb[2], sb[2]), max(cb[3], sb[3]))
            if nb != tuple(cb):
                print('widening svg box for parity', sn % 2, nb); SVG_BOX[sn % 2] = nb
        for n in range(1, 605):
            txt = z.read(pages[n]).decode('utf-8-sig')
            o = minify_svg_text(txt, n)
            with open(os.path.join(out, '%d.svg' % n), 'w', encoding='utf-8') as f:
                f.write(o)
            total += len(o)
    shutil.rmtree(tmp, ignore_errors=True)
    print('mushaf svg pages written: 604 | %.1f MB (before APK compression)' % (total / 1048576.0))
try:
    if BUILD_MUSHAF_SVG:
        build_mushaf_svg()
except Exception as e:
    print('WARNING: mushaf svg build failed:', e)
    shutil.rmtree(os.path.join('www', 'mushaf_svg'), ignore_errors=True)


# ---------- الخط العثماني v3 (hafs-3.0.zip) وترويسات السور (header-surah-svg.zip) + ملفات المصحف النصي: كلها محلية 100% داخل www ----------
def build_local_quran_assets():
    os.makedirs('www', exist_ok=True)
    # ١) المصحف النصي وخط النسخ
    for f in ('mushaf_data.json', 'kfgqpc_naskh.ttf', 'uthmanic_hafs.ttf'):
        if os.path.exists(f):
            shutil.copyfile(f, os.path.join('www', f)); print('copied', f, '->', 'www/')
        elif not os.path.exists(os.path.join('www', f)):
            print('WARNING: %s not found in repo root' % f)
    # ٢) خط حفص العثماني v3 من hafs-3.0.zip إلى www/uthmanic_hafs_v3.ttf
    zp = 'hafs-3.0.zip'
    if os.path.exists(zp) and zipfile.is_zipfile(zp):
        best = None
        with zipfile.ZipFile(zp) as z:
            for info in z.infolist():
                nm = info.filename; base = os.path.basename(nm)
                if info.is_dir() or '__MACOSX' in nm or base.startswith('._') or info.file_size < 1000:
                    continue
                if not base.lower().endswith(('.ttf', '.otf')):
                    continue
                score = (('hafs' in base.lower()) * 2 + base.lower().endswith('.ttf'), info.file_size)
                if best is None or score > best[0]:
                    best = (score, info)
            if best:
                with z.open(best[1]) as src, open(os.path.join('www', 'uthmanic_hafs_v3.ttf'), 'wb') as dst:
                    shutil.copyfileobj(src, dst)
                print('font v3:', best[1].filename, '->', 'www/uthmanic_hafs_v3.ttf', best[1].file_size, 'bytes')
            else:
                print('WARNING: no .ttf/.otf inside hafs-3.0.zip')
    else:
        print('WARNING: hafs-3.0.zip not found in repo root; app falls back to uthmanic_hafs.ttf')
    # ٣) ترويسات السور من header-surah-svg.zip إلى www/header-surah-svg/ بأسمائها الأصلية (مع تجاهل ملفات ._ و __MACOSX)
    zp = 'header-surah-svg.zip'
    out = os.path.join('www', 'header-surah-svg')
    if os.path.exists(zp) and zipfile.is_zipfile(zp):
        shutil.rmtree(out, ignore_errors=True); os.makedirs(out, exist_ok=True)
        cnt = 0
        with zipfile.ZipFile(zp) as z:
            for info in z.infolist():
                nm = info.filename; base = os.path.basename(nm)
                if info.is_dir() or '__MACOSX' in nm or base.startswith('._') or info.file_size == 0:
                    continue
                if not base.lower().endswith('.svg'):
                    continue
                with z.open(info) as src, open(os.path.join(out, base), 'wb') as dst:
                    shutil.copyfileobj(src, dst)
                cnt += 1
        print('header svgs copied:', cnt)
    else:
        print('WARNING: header-surah-svg.zip not found in repo root; surah names fall back to text')
try:
    build_local_quran_assets()
except Exception as e:
    print('WARNING: local quran assets failed:', e)


# ---------- طبقة الأندرويد الأصلية (Java) ----------
# ١) RuhAlarmReceiver: مستقبِل المنبّهات (يعرض الإشعار بلا إنترنت، ويرفض الفارغ والمتأخر أكثر من دقيقتين، ويعيد الجدولة بعد إعادة التشغيل)
# ٢) BatteryPlugin (RuhBattery): scheduleAlarms / pending / clearAll / notifStatus / requestNotif + إرشاد البطارية
# ٣) MainActivity: إعدادات WebView الأصلية + تسجيل الملحق
PKG = 'com.ruhalmuslim.app'
JDIR = os.path.join('android/app/src/main/java', *PKG.split('.'))
os.makedirs(JDIR, exist_ok=True)

RECEIVER_JAVA = r"""package __PKG__;

import android.app.AlarmManager;
import android.app.Notification;
import android.app.NotificationChannel;
import android.app.NotificationManager;
import android.app.PendingIntent;
import android.content.BroadcastReceiver;
import android.content.Context;
import android.content.Intent;
import android.content.SharedPreferences;
import android.os.Build;
import org.json.JSONArray;
import org.json.JSONObject;

/**
 * مستقبِل منبّهات روح المسلم الأصلي.
 * - يعرض الإشعار عند رنين المنبّه حتى والتطبيق مغلق وبلا إنترنت.
 * - يرفض أي إشعار بلا عنوان أو نص، وأي إشعار فات موعده أكثر من دقيقتين، فلا يتراكم شيء ولا ينطلق متأخر دفعة واحدة.
 * - بعد إعادة تشغيل الهاتف أو تحديث التطبيق يعيد جدولة المنبّهات المحفوظة التي لم يحن موعدها.
 */
public class RuhAlarmReceiver extends BroadcastReceiver {
    public static final String ACTION_ALARM = "__PKG__.RUH_ALARM";
    public static final String CHANNEL_ID = "ruh_native";
    static final String PREFS = "ruh_alarms";
    static final String KEY = "list";
    static final int MAX_ALARMS = 1500;   // المخزَّن في SharedPreferences؛ المسجَّل في النظام منبّه واحد فقط
    static final int CHAIN_CODE = 7001;
    static final int BACKUP_CODE = 7002;   // منبّه احتياطي بعد الأصلي بـ ١٥ ثانية، لا يعرض شيئًا إن كان الأصلي قد عمل
    static final long LATE_LIMIT_MS = 900000L;

    @Override
    public void onReceive(Context context, Intent intent) {
        if (context == null || intent == null) return;
        String action = intent.getAction();
        if (Intent.ACTION_BOOT_COMPLETED.equals(action) || Intent.ACTION_MY_PACKAGE_REPLACED.equals(action)
                || Intent.ACTION_TIME_CHANGED.equals(action) || Intent.ACTION_TIMEZONE_CHANGED.equals(action)) {
            try {
                restore(context);
            } catch (Throwable t) {
            }
            return;
        }
        if (!ACTION_ALARM.equals(action)) return;
        try {
            long at = intent.getLongExtra("at", 0L);
            boolean bk = intent.getBooleanExtra("bk", false);
            if (!bk || hasStored(context, at)) {   // الاحتياطي يعمل فقط إذا لم يعمل الأصلي (الموعد ما زال في القائمة)
                show(context, at, intent.getStringExtra("title"), intent.getStringExtra("body"));
                dropUpTo(context, at);
            }
        } catch (Throwable t) {
        } finally {
            try {
                armNext(context);   // المنبّه المتسلسل: يُضبط التالي دائمًا مهما حدث فلا تنقطع السلسلة
            } catch (Throwable t) {
            }
        }
    }

    private static void show(Context context, long at, String title, String body) {
        // 1) لا إشعار بلا عنوان أو نص
        if (title == null || title.trim().length() == 0 || body == null || body.trim().length() == 0) return;
        // 2) لا إشعار فات موعده أكثر من دقيقتين
        if (System.currentTimeMillis() - at > LATE_LIMIT_MS) return;
        NotificationManager nm = (NotificationManager) context.getSystemService(Context.NOTIFICATION_SERVICE);
        if (nm == null) return;
        ensureChannel(context);
        Notification.Builder b;
        if (Build.VERSION.SDK_INT >= 26) b = new Notification.Builder(context, CHANNEL_ID);
        else b = new Notification.Builder(context);
        int icon = context.getResources().getIdentifier("ic_stat_icon", "drawable", context.getPackageName());
        if (icon == 0) icon = android.R.drawable.ic_popup_reminder;
        b.setSmallIcon(icon);
        b.setContentTitle(title.trim());
        b.setContentText(body.trim());
        b.setStyle(new Notification.BigTextStyle().bigText(body.trim()));
        b.setAutoCancel(true);
        b.setOnlyAlertOnce(true);
        b.setShowWhen(true);
        b.setWhen(at);
        b.setCategory(Notification.CATEGORY_REMINDER);
        b.setColor(0xFFD4AF37);
        if (Build.VERSION.SDK_INT < 26) {
            b.setPriority(Notification.PRIORITY_HIGH);
            b.setDefaults(Notification.DEFAULT_ALL);
        }
        Intent open = context.getPackageManager().getLaunchIntentForPackage(context.getPackageName());
        if (open != null) {
            open.setFlags(Intent.FLAG_ACTIVITY_NEW_TASK | Intent.FLAG_ACTIVITY_SINGLE_TOP);
            b.setContentIntent(PendingIntent.getActivity(context, 0, open, PendingIntent.FLAG_UPDATE_CURRENT | immutable()));
        }
        nm.notify((int) (at / 60000L), b.build());
    }

    static int immutable() {
        return Build.VERSION.SDK_INT >= 23 ? PendingIntent.FLAG_IMMUTABLE : 0;
    }

    public static void ensureChannel(Context context) {
        if (Build.VERSION.SDK_INT < 26) return;
        NotificationManager nm = (NotificationManager) context.getSystemService(Context.NOTIFICATION_SERVICE);
        if (nm == null || nm.getNotificationChannel(CHANNEL_ID) != null) return;
        NotificationChannel ch = new NotificationChannel(CHANNEL_ID, "تذكيرات روح المسلم", NotificationManager.IMPORTANCE_HIGH);
        ch.setDescription("الأذان والأذكار والصيام");
        ch.enableVibration(true);
        ch.enableLights(true);
        ch.setLockscreenVisibility(Notification.VISIBILITY_PUBLIC);
        nm.createNotificationChannel(ch);
    }

    private static Intent baseIntent(Context app) {
        Intent i = new Intent(ACTION_ALARM);
        i.setClass(app, RuhAlarmReceiver.class);
        return i;
    }

    private static int code(long at) {
        return (int) (at / 1000L);
    }

    private static void cancelOne(AlarmManager am, Context app, long at) {
        try {
            PendingIntent pi = PendingIntent.getBroadcast(app, code(at), baseIntent(app), PendingIntent.FLAG_UPDATE_CURRENT | immutable());
            am.cancel(pi);
            pi.cancel();
        } catch (Throwable t) {
        }
    }

    private static JSONArray readStored(Context app) {
        try {
            String s = app.getSharedPreferences(PREFS, Context.MODE_PRIVATE).getString(KEY, "[]");
            return new JSONArray(s);
        } catch (Throwable t) {
            return new JSONArray();
        }
    }

    public static int pendingCount(Context context) {
        Context app = context.getApplicationContext();
        JSONArray a = readStored(app);
        long now = System.currentTimeMillis();
        int n = 0;
        for (int i = 0; i < a.length(); i++) {
            JSONObject o = a.optJSONObject(i);
            if (o != null && o.optLong("at", 0L) > now) n++;
        }
        return n;
    }

    /** يمسح كل المنبّهات المجدولة سابقًا والإشعارات المتراكمة في الشريط. */
    public static void cancelAllAlarms(Context context) {
        Context app = context.getApplicationContext();
        AlarmManager am = (AlarmManager) app.getSystemService(Context.ALARM_SERVICE);
        JSONArray old = readStored(app);
        if (am != null) {
            try {
                am.cancel(PendingIntent.getBroadcast(app, CHAIN_CODE, baseIntent(app), PendingIntent.FLAG_UPDATE_CURRENT | immutable()));
                am.cancel(PendingIntent.getBroadcast(app, BACKUP_CODE, baseIntent(app), PendingIntent.FLAG_UPDATE_CURRENT | immutable()));
            } catch (Throwable t) {
            }
            for (int i = 0; i < old.length(); i++) {
                JSONObject o = old.optJSONObject(i);
                if (o != null) cancelOne(am, app, o.optLong("at", 0L));   // تنظيف منبّهات الإصدارات السابقة
            }
        }
        app.getSharedPreferences(PREFS, Context.MODE_PRIVATE).edit().putString(KEY, "[]").apply();
        NotificationManager nm = (NotificationManager) app.getSystemService(Context.NOTIFICATION_SERVICE);
        if (nm != null) nm.cancelAll();
    }

    private static void writeStored(Context app, JSONArray a) {
        app.getSharedPreferences(PREFS, Context.MODE_PRIVATE).edit().putString(KEY, a.toString()).apply();
    }

    private static boolean hasStored(Context context, long at) {
        JSONArray a = readStored(context.getApplicationContext());
        for (int i = 0; i < a.length(); i++) {
            JSONObject o = a.optJSONObject(i);
            if (o != null && o.optLong("at", 0L) == at) return true;
        }
        return false;
    }

    /** يحذف من القائمة المحفوظة كل ما موعده <= at (ما رنّ وما فات). */
    private static void dropUpTo(Context context, long at) {
        Context app = context.getApplicationContext();
        JSONArray old = readStored(app), keep = new JSONArray();
        for (int i = 0; i < old.length(); i++) {
            JSONObject o = old.optJSONObject(i);
            if (o != null && o.optLong("at", 0L) > at) keep.put(o);
        }
        writeStored(app, keep);
    }

    /**
     * «المنبّه الواحد المتسلسل»: لا يُسجَّل في AlarmManager إلا أقرب موعد قادم (منبّه واحد)،
     * وعندما يرنّ يضبط هذا المنبّه التالي من القائمة المحفوظة. ما فاته وقته بقليل يُعرض فورًا، وما فات كثيرًا يُسقَط.
     */
    static void armNext(Context context) {
        Context app = context.getApplicationContext();
        AlarmManager am = (AlarmManager) app.getSystemService(Context.ALARM_SERVICE);
        if (am == null) return;
        JSONArray list = readStored(app), keep = new JSONArray();
        long now = System.currentTimeMillis();
        JSONObject next = null;
        for (int i = 0; i < list.length(); i++) {
            JSONObject o = list.optJSONObject(i);
            if (o == null) continue;
            long at = o.optLong("at", 0L);
            if (next == null && at <= now + 500L) {
                if (now - at <= LATE_LIMIT_MS) show(app, at, o.optString("title", ""), o.optString("body", ""));
                continue;
            }
            if (next == null) next = o;
            keep.put(o);
        }
        writeStored(app, keep);
        Intent open = app.getPackageManager().getLaunchIntentForPackage(app.getPackageName());
        PendingIntent showPi = null;
        if (open != null) {
            open.setFlags(Intent.FLAG_ACTIVITY_NEW_TASK | Intent.FLAG_ACTIVITY_SINGLE_TOP);
            showPi = PendingIntent.getActivity(app, 0, open, PendingIntent.FLAG_UPDATE_CURRENT | immutable());
        }
        Intent it = baseIntent(app);
        if (next == null) {
            try {
                PendingIntent old = PendingIntent.getBroadcast(app, CHAIN_CODE, it, PendingIntent.FLAG_UPDATE_CURRENT | immutable());
                am.cancel(old);
                Intent bi0 = baseIntent(app);
                am.cancel(PendingIntent.getBroadcast(app, BACKUP_CODE, bi0, PendingIntent.FLAG_UPDATE_CURRENT | immutable()));
            } catch (Throwable t) {
            }
            return;
        }
        long at = next.optLong("at", 0L);
        it.putExtra("at", at);
        it.putExtra("title", next.optString("title", ""));
        it.putExtra("body", next.optString("body", ""));
        PendingIntent op = PendingIntent.getBroadcast(app, CHAIN_CODE, it, PendingIntent.FLAG_UPDATE_CURRENT | immutable());
        try {   // الاحتياطي
            Intent bi = baseIntent(app);
            bi.putExtra("at", at);
            bi.putExtra("title", next.optString("title", ""));
            bi.putExtra("body", next.optString("body", ""));
            bi.putExtra("bk", true);
            PendingIntent bp = PendingIntent.getBroadcast(app, BACKUP_CODE, bi, PendingIntent.FLAG_UPDATE_CURRENT | immutable());
            if (Build.VERSION.SDK_INT >= 23) am.setExactAndAllowWhileIdle(AlarmManager.RTC_WAKEUP, at + 15000L, bp);
            else am.setExact(AlarmManager.RTC_WAKEUP, at + 15000L, bp);
        } catch (Throwable t) {
        }
        try {
            am.setAlarmClock(new AlarmManager.AlarmClockInfo(at, showPi != null ? showPi : op), op);
        } catch (Throwable t) {
            try {   // خطة بديلة إن رفض النظام setAlarmClock
                if (Build.VERSION.SDK_INT >= 23) am.setExactAndAllowWhileIdle(AlarmManager.RTC_WAKEUP, at, op);
                else am.setExact(AlarmManager.RTC_WAKEUP, at, op);
            } catch (Throwable t2) {
                try {
                    am.set(AlarmManager.RTC_WAKEUP, at, op);
                } catch (Throwable t3) {
                }
            }
        }
    }

    /**
     * يحفظ قائمة المواعيد مرتّبة ثم يسجّل منبّهًا واحدًا فقط (الأقرب). يعيد عدد المواعيد المحفوظة.
     * append=false: يمسح كل ما سبق قبل الحفظ. append=true: يضيف فقط (للاختبار).
     */
    public static int scheduleAll(Context context, JSONArray list, boolean append) {
        Context app = context.getApplicationContext();
        AlarmManager am = (AlarmManager) app.getSystemService(Context.ALARM_SERVICE);
        if (am == null) return 0;
        long now = System.currentTimeMillis();
        java.util.ArrayList<JSONObject> all = new java.util.ArrayList<JSONObject>();
        if (append) {
            JSONArray old = readStored(app);
            for (int i = 0; i < old.length(); i++) {
                JSONObject o = old.optJSONObject(i);
                if (o != null && o.optLong("at", 0L) > now) all.add(o);
            }
        } else {
            cancelAllAlarms(app);
        }
        int added = 0;
        for (int i = 0; i < list.length(); i++) {
            JSONObject o = list.optJSONObject(i);
            if (o == null) continue;
            long at = o.optLong("at", 0L);
            String title = o.optString("title", "");
            String body = o.optString("body", "");
            if (at <= now + 1000L) continue;
            if (title.trim().length() == 0 || body.trim().length() == 0) continue;
            try {
                JSONObject keep = new JSONObject();
                keep.put("at", at);
                keep.put("title", title);
                keep.put("body", body);
                all.add(keep);
                added++;
            } catch (Throwable t) {
            }
        }
        java.util.Collections.sort(all, new java.util.Comparator<JSONObject>() {
            public int compare(JSONObject x, JSONObject y) {
                return Long.compare(x.optLong("at", 0L), y.optLong("at", 0L));
            }
        });
        JSONArray store = new JSONArray();
        for (int i = 0; i < all.size() && i < MAX_ALARMS; i++) store.put(all.get(i));
        writeStored(app, store);
        armNext(app);
        return Math.min(added, MAX_ALARMS);
    }

    /** بعد إعادة التشغيل أو تحديث التطبيق: نعيد جدولة المحفوظ الذي لم يحن موعده. */
    static void restore(Context context) {
        Context app = context.getApplicationContext();
        JSONArray old = readStored(app);
        if (old.length() == 0) return;
        ensureChannel(app);
        armNext(app);
    }
}
"""

BATTERY_JAVA = r"""package __PKG__;

import android.app.NotificationManager;
import android.content.Context;
import android.content.Intent;
import android.net.Uri;
import android.os.Build;
import android.os.PowerManager;
import android.provider.Settings;
import com.getcapacitor.JSArray;
import com.getcapacitor.JSObject;
import com.getcapacitor.PermissionState;
import com.getcapacitor.Plugin;
import com.getcapacitor.PluginCall;
import com.getcapacitor.PluginMethod;
import com.getcapacitor.annotation.CapacitorPlugin;
import com.getcapacitor.annotation.Permission;
import com.getcapacitor.annotation.PermissionCallback;

@CapacitorPlugin(
    name = "RuhBattery",
    permissions = {
        @Permission(alias = "notifications", strings = { "android.permission.POST_NOTIFICATIONS" })
    }
)
public class BatteryPlugin extends Plugin {
    private boolean unrestricted() {
        if (Build.VERSION.SDK_INT < 23) return true;
        PowerManager pm = (PowerManager) getContext().getSystemService(Context.POWER_SERVICE);
        return pm != null && pm.isIgnoringBatteryOptimizations(getContext().getPackageName());
    }

    private boolean notifEnabled() {
        NotificationManager nm = (NotificationManager) getContext().getSystemService(Context.NOTIFICATION_SERVICE);
        if (nm == null) return false;
        if (Build.VERSION.SDK_INT >= 24) return nm.areNotificationsEnabled();
        return true;
    }

    @PluginMethod
    public void status(PluginCall call) {
        JSObject r = new JSObject();
        r.put("unrestricted", unrestricted());
        call.resolve(r);
    }

    @PluginMethod
    public void open(PluginCall call) {
        String pkg = getContext().getPackageName();
        try {
            Intent i = new Intent(Settings.ACTION_REQUEST_IGNORE_BATTERY_OPTIMIZATIONS, Uri.parse("package:" + pkg));
            getActivity().startActivity(i);
        } catch (Exception e1) {
            try {
                getActivity().startActivity(new Intent(Settings.ACTION_IGNORE_BATTERY_OPTIMIZATION_SETTINGS));
            } catch (Exception e2) {
                try {
                    getActivity().startActivity(new Intent(Settings.ACTION_APPLICATION_DETAILS_SETTINGS, Uri.parse("package:" + pkg)));
                } catch (Exception e3) {
                    call.reject("no settings");
                    return;
                }
            }
        }
        call.resolve();
    }

    @PluginMethod
    public void appSettings(PluginCall call) {
        try {
            getActivity().startActivity(new Intent(Settings.ACTION_APPLICATION_DETAILS_SETTINGS, Uri.parse("package:" + getContext().getPackageName())));
            call.resolve();
        } catch (Exception e) {
            call.reject("no settings");
        }
    }

    /** حالة إذن الإشعارات. */
    @PluginMethod
    public void notifStatus(PluginCall call) {
        JSObject r = new JSObject();
        r.put("granted", notifEnabled());
        call.resolve(r);
    }

    /** يطلب إذن الإشعارات (أندرويد 13+) أو يعيد حالته الحالية في الإصدارات الأقدم. */
    @PluginMethod
    public void requestNotif(PluginCall call) {
        if (Build.VERSION.SDK_INT >= 33 && getPermissionState("notifications") != PermissionState.GRANTED) {
            requestPermissionForAlias("notifications", call, "notifPermCallback");
            return;
        }
        JSObject r = new JSObject();
        r.put("granted", notifEnabled());
        call.resolve(r);
    }

    @PermissionCallback
    private void notifPermCallback(PluginCall call) {
        JSObject r = new JSObject();
        r.put("granted", notifEnabled());
        call.resolve(r);
    }

    /**
     * يستقبل { alarms: [{ at, title, body }], append?: boolean } ويجدولها عبر AlarmManager.setAlarmClock.
     * بدون append يمسح كل المنبّهات القديمة والإشعارات المتراكمة أولًا.
     */
    @PluginMethod
    public void scheduleAlarms(PluginCall call) {
        try {
            JSArray arr = call.getArray("alarms");
            Boolean ap = call.getBoolean("append", false);
            boolean append = ap != null && ap.booleanValue();
            if (arr == null) {
                call.reject("alarms missing");
                return;
            }
            RuhAlarmReceiver.ensureChannel(getContext());
            int n = RuhAlarmReceiver.scheduleAll(getContext(), arr, append);
            JSObject r = new JSObject();
            r.put("count", n);
            call.resolve(r);
        } catch (Throwable t) {
            call.reject("schedule failed");
        }
    }

    /** عدد المنبّهات المحفوظة التي لم يحن موعدها بعد. */
    @PluginMethod
    public void pending(PluginCall call) {
        JSObject r = new JSObject();
        r.put("count", RuhAlarmReceiver.pendingCount(getContext()));
        call.resolve(r);
    }

    /** يفتح رابطًا (مثل ملف التحديث APK) في متصفح الجهاز ليتولى التنزيل، لأن الـWebView لا ينزّل الملفات. */
    @PluginMethod
    public void openExternal(PluginCall call) {
        try {
            String u = call.getString("url");
            if (u == null || !(u.startsWith("https://") || u.startsWith("http://"))) { call.reject("bad url"); return; }
            Intent i = new Intent(Intent.ACTION_VIEW, Uri.parse(u));
            i.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK);
            getContext().startActivity(i);
            call.resolve();
        } catch (Throwable t) {
            call.reject("open failed");
        }
    }

    /** يمسح الإشعارات المتراكمة في الشريط فقط (دون المساس بالمنبّهات المجدولة). */
    @PluginMethod
    public void clearAll(PluginCall call) {
        try {
            NotificationManager nm = (NotificationManager) getContext().getSystemService(Context.NOTIFICATION_SERVICE);
            if (nm != null) nm.cancelAll();
        } catch (Throwable t) {
        }
        call.resolve();
    }
}
"""

MAIN_JAVA = r"""package __PKG__;

import android.os.Bundle;
import android.view.View;
import android.webkit.RenderProcessGoneDetail;
import android.webkit.WebSettings;
import android.webkit.WebView;
import com.getcapacitor.BridgeActivity;
import com.getcapacitor.WebViewListener;

public class MainActivity extends BridgeActivity {
    @Override
    public void onCreate(Bundle savedInstanceState) {
        registerPlugin(BatteryPlugin.class);
        super.onCreate(savedInstanceState);
        try {
            WebView wv = getBridge().getWebView();
            WebSettings ws = wv.getSettings();
            ws.setDomStorageEnabled(true);
            ws.setCacheMode(WebSettings.LOAD_DEFAULT);
            wv.setOverScrollMode(View.OVER_SCROLL_NEVER);   // بلا سحب للتحديث ولا توهّج الحافة كالمتصفح
            wv.setVerticalScrollBarEnabled(false);
            wv.setHorizontalScrollBarEnabled(false);
        } catch (Throwable t) {
        }
        try {
            getBridge().addWebViewListener(new WebViewListener() {
                @Override
                public boolean onRenderProcessGone(WebView view, RenderProcessGoneDetail detail) {
                    // لا يُغلق التطبيق إن مات مُصيِّر الويب؛ نعيد إنشاء الواجهة
                    runOnUiThread(new Runnable() {
                        public void run() {
                            try {
                                recreate();
                            } catch (Exception e) {
                            }
                        }
                    });
                    return true;
                }
            });
        } catch (Throwable t) {
        }
    }
}
"""

for name, src in (('RuhAlarmReceiver.java', RECEIVER_JAVA), ('BatteryPlugin.java', BATTERY_JAVA), ('MainActivity.java', MAIN_JAVA)):
    with open(os.path.join(JDIR, name), 'w', encoding='utf-8') as f:
        f.write(src.replace('__PKG__', PKG))

# تسجيل المستقبِل في AndroidManifest.xml (داخل <application>)
m = open(MANIFEST, encoding='utf-8').read()
if 'RuhAlarmReceiver' not in m:
    receiver = (
        '\n        <receiver android:name="%s.RuhAlarmReceiver" android:enabled="true" android:exported="false">\n'
        '            <intent-filter>\n'
        '                <action android:name="android.intent.action.BOOT_COMPLETED" />\n'
        '                <action android:name="android.intent.action.MY_PACKAGE_REPLACED" />\n'
        '                <action android:name="android.intent.action.TIME_SET" />\n'
        '                <action android:name="android.intent.action.TIMEZONE_CHANGED" />\n'
        '            </intent-filter>\n'
        '        </receiver>\n    ' % PKG
    )
    if '</application>' not in m:
        sys.exit('</application> not found in AndroidManifest.xml')
    m = m.replace('</application>', receiver + '</application>', 1)
    open(MANIFEST, 'w', encoding='utf-8').write(m)
print('native alarm layer written: RuhAlarmReceiver, BatteryPlugin (RuhBattery), MainActivity, manifest receiver')
