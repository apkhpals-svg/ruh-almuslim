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
import time
# versionCode يتصاعد دائمًا (عدد الدقائق منذ 1970، أو رقم التشغيل إن كان أكبر) فلا يرفض النظام التحديث مهما تغيّر ترقيم البناء سابقًا
vcode = str(max(int(run), int(time.time() // 60)))
g, n1 = re.subn(r'versionCode\s+\d+', 'versionCode ' + vcode, g, count=1)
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
print('versionCode', vcode, 'versionName 1.0.' + run)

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


# ---------- مصحف المدينة المصوّر الملوّن: ٦٠٤ صفحة تُحمَّل وقت البناء وتُحوَّل WebP داخل www/mushaf_pages ----------
# المصدر ١: صور quran-android. المصدر ٢ (احتياطي): PDF مصحف المدينة الأخضر ١٤٤١ من archive.org. يُختار الأول إن كانت صفحاته ملوّنة (زخرفة خضراء/وردية)، وإلا الثاني.
import zipfile, io, time
from concurrent.futures import ThreadPoolExecutor
MUSHAF_PAGES_URL = os.environ.get('MUSHAF_PAGES_URL', 'https://android.quran.com/data/width_1024/page%03d.png')
BUILD_MUSHAF_PAGES = os.environ.get('BUILD_MUSHAF_PAGES', '1') != '0'
WEBP_QUALITY = int(os.environ.get('MUSHAF_WEBP_QUALITY', '82'))
MUSHAF_MAX_MB = float(os.environ.get('MUSHAF_MAX_MB', '45'))   # سقف حجم الصفحات: إن تجاوزه نعيد الترميز بجودة أقل كي يبقى الـAPK قابلًا للتنزيل والتثبيت
MUSHAF_PDF_URLS = [u for u in os.environ.get('MUSHAF_PDF_URLS', '').split(',') if u] or [
    'https://archive.org/download/MushafMadinaHafsGreen1441/MushafMadinaHafsGreen1441_med.pdf',
    'https://archive.org/download/MushafMadinaHafsGreen1441/MushafMadinaHafsGreen1441.pdf',
]

def _fetch_page(n):
    last = None
    for attempt in range(5):
        try:
            req = urllib.request.Request(MUSHAF_PAGES_URL % n, headers={'User-Agent': 'Mozilla/5.0 (ruh-almuslim build)'})
            with urllib.request.urlopen(req, timeout=60) as r:
                data = r.read()
            im = Image.open(io.BytesIO(data)); im.load()
            return im
        except Exception as e:
            last = e; time.sleep(1.5 * (attempt + 1))
    raise RuntimeError('page %d: %s' % (n, last))

def _colorful(im):
    """هل الصفحة ملوّنة (زخرفة خضراء/وردية)؟ نحسب نسبة البكسلات ذات التشبّع العالي"""
    s = im.convert('RGB'); s.thumbnail((256, 256))
    hsv = s.convert('HSV'); px = list(hsv.getdata())
    return sum(1 for h, sa, v in px if sa > 70 and v > 90) / max(1, len(px))

_GET = _fetch_page

def _make_webp(n, out, q):
    im = _GET(n)
    if im.mode in ('P', 'PA', 'LA'):
        im = im.convert('RGBA')
    elif im.mode not in ('RGB', 'RGBA'):
        im = im.convert('RGB')
    if im.width != 1024:
        im = im.resize((1024, round(im.height * 1024 / im.width)), Image.LANCZOS)
    if im.mode == 'RGBA' and im.getchannel('A').getextrema()[0] == 255:   # لا شفافية فعلية: RGB أخف
        im = im.convert('RGB')
    dst = os.path.join(out, '%d.webp' % n)
    im.save(dst, 'WEBP', quality=q, method=4, **({'alpha_quality': 90} if im.mode == 'RGBA' else {}))
    return os.path.getsize(dst)

def _pdf_source():
    """يحمّل PDF المصحف الأخضر ويحوّل صفحاته الـ٦٠٤ إلى PNG بعرض ١٠٢٤؛ يرجع دالة تعيد صورة الصفحة n أو None"""
    tmp = tempfile.mkdtemp(); pdf = os.path.join(tmp, 'mushaf.pdf'); ok = False
    for url in MUSHAF_PDF_URLS:
        try:
            print('downloading', url)
            req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0'})
            with urllib.request.urlopen(req, timeout=900) as r, open(pdf, 'wb') as f:
                shutil.copyfileobj(r, f)
            if os.path.getsize(pdf) > 1000000 and open(pdf, 'rb').read(4) == b'%PDF':
                ok = True; break
        except Exception as e:
            print('pdf download failed:', e)
    if not ok or not shutil.which('pdftoppm'):
        print('pdf source unavailable (downloaded=%s, pdftoppm=%s)' % (ok, bool(shutil.which('pdftoppm')))); return None
    info = subprocess.run(['pdfinfo', pdf], capture_output=True, text=True).stdout
    total = int(re.search(r'Pages:\s+(\d+)', info).group(1))
    front = int(os.environ['MUSHAF_FRONT']) if os.environ.get('MUSHAF_FRONT', '').isdigit() else max(0, total - 604)
    print('pdf pages:', total, '| front pages skipped:', front)
    if total - front < 604:
        print('pdf has fewer than 604 pages'); return None
    def run(a, b):
        subprocess.run(['pdftoppm', '-png', '-scale-to-x', '1024', '-scale-to-y', '-1', '-f', str(front + a), '-l', str(front + b), pdf, os.path.join(tmp, 'q%03d' % a)], check=True)
    ranges = [(a, min(604, a + 75)) for a in range(1, 605, 76)]
    with ThreadPoolExecutor(max_workers=6) as ex:
        list(ex.map(lambda r: run(*r), ranges))
    files = {}
    for f in glob.glob(os.path.join(tmp, 'q*-*.png')):
        files[int(re.search(r'-(\d+)\.png$', f).group(1)) - front] = f
    if len(files) < 604:
        print('pdf render produced only', len(files), 'pages'); return None
    return lambda n: Image.open(files[n])

def build_mushaf_pages():
    global _GET
    out = os.path.join('www', 'mushaf_pages')
    t0 = time.time(); src = 'url'
    try:
        c = _colorful(_fetch_page(50)); print('quran-android page 50 colorfulness: %.4f' % c)
    except Exception as e:
        c = None; print('quran-android source unavailable:', e)
    if c is None or c < 0.003:
        print('url source %s -> trying the green 1441 PDF' % ('unavailable' if c is None else 'is not colorful'))
        g = None
        try: g = _pdf_source()
        except Exception as e: print('pdf source failed:', e)
        if g: _GET = g; src = 'pdf'
        elif c is None:
            print('::warning::mushaf pages NOT bundled: neither source is available'); return
        else: print('::warning::pdf source unavailable; bundling the uncolored quran-android pages')
    print('mushaf pages source:', src)
    quals = [WEBP_QUALITY] + [q for q in (72, 62, 52) if q < WEBP_QUALITY]
    for q in quals:
        shutil.rmtree(out, ignore_errors=True); os.makedirs(out, exist_ok=True)
        total = 0; errs = []
        with ThreadPoolExecutor(max_workers=16) as ex:
            futs = {n: ex.submit(_make_webp, n, out, q) for n in range(1, 605)}
            for n, f in futs.items():
                try: total += f.result()
                except Exception as e: errs.append(str(e))
        if errs:   # أي نقص يعني لا مصحف مصوّر: نحذف المجلد كي يعود التطبيق للمصحف النصي بدل صفحات ناقصة
            shutil.rmtree(out, ignore_errors=True)
            print('::warning::mushaf pages NOT bundled: %d of 604 failed. first errors: %s' % (len(errs), errs[:3]))
            return
        mb = total / 1048576.0
        print('mushaf pages: 604 webp, quality %d, %.1f MB, %.0fs' % (q, mb, time.time() - t0))
        if mb <= MUSHAF_MAX_MB:
            return
    print('::warning::mushaf pages are %.1f MB (> %.0f MB) even at the lowest quality; the full APK will be large. Use the light APK if install/download fails.' % (mb, MUSHAF_MAX_MB))

shutil.rmtree(os.path.join('www', 'mushaf_svg'), ignore_errors=True)
try:
    if BUILD_MUSHAF_PAGES:
        build_mushaf_pages()
    else:
        shutil.rmtree(os.path.join('www', 'mushaf_pages'), ignore_errors=True); print('mushaf pages skipped (BUILD_MUSHAF_PAGES=0)')
except Exception as e:
    shutil.rmtree(os.path.join('www', 'mushaf_pages'), ignore_errors=True)
    print('::warning::mushaf pages failed:', e)

# ---------- الخط العثماني v3 (hafs-3.0.zip) + ملفات المصحف النصي الاحتياطي: محلية 100% داخل www ----------
def build_local_quran_assets():
    os.makedirs('www', exist_ok=True)
    # ١) المصحف النصي وخط النسخ
    for f in ('mushaf_data.json', 'kfgqpc_naskh.ttf', 'uthmanic_hafs.ttf', 'surah_banner.webp', 'surah_banner2.webp'):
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
    # ٣) ترويسات السور الجاهزة من header-surah-svg.zip → www/header-surah-svg/N.svg (تجاهل ._ و__MACOSX)
    hz = 'header-surah-svg.zip'
    if os.path.exists(hz) and zipfile.is_zipfile(hz):
        import re as _re
        out = os.path.join('www', 'header-surah-svg'); os.makedirs(out, exist_ok=True); cnt = 0
        with zipfile.ZipFile(hz) as z:
            for info in z.infolist():
                nm = info.filename; base = os.path.basename(nm)
                if info.is_dir() or '__MACOSX' in nm or base.startswith('._') or not base.lower().endswith('.svg'):
                    continue
                m = _re.search(r'(\d+)', base)
                if not m or not (1 <= int(m.group(1)) <= 114):
                    continue
                with z.open(info) as src, open(os.path.join(out, '%d.svg' % int(m.group(1))), 'wb') as dst:
                    shutil.copyfileobj(src, dst)
                cnt += 1
        print('surah header svgs:', cnt, '-> www/header-surah-svg/')
    else:
        print('WARNING: header-surah-svg.zip not found in repo root')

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
    static final int MAX_ALARMS = 6000;   // المخزَّن في SharedPreferences؛ المسجَّل في النظام منبّه واحد فقط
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
        try {
            BootAndMidnightReceiver.armMidnight(app);   // منبّه الصيانة اليومي ٠٠:٠١ يُجدَّد مع كل ضبط للسلسلة
        } catch (Throwable t) {
        }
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
        ensureChannel(app);
        try {
            BootAndMidnightReceiver.armMidnight(app);
        } catch (Throwable t) {
        }
        JSONArray old = readStored(app);
        if (old.length() == 0) return;
        armNext(app);
    }
}
"""

BOOT_JAVA = r"""package __PKG__;

import android.app.AlarmManager;
import android.app.PendingIntent;
import android.content.BroadcastReceiver;
import android.content.Context;
import android.content.Intent;
import android.os.Build;
import java.util.Calendar;

/**
 * يستجيب لإعادة تشغيل الهاتف/تحديث التطبيق/تغيير الوقت والمنطقة الزمنية، ولمنبّه منتصف الليل (٠٠:٠١):
 * يعيد قناة الإشعارات ويُسقط ما فات من القائمة المحفوظة ويُعيد ضبط منبّه الإشعار التالي ومنبّه منتصف الليل التالي،
 * كل ذلك في الخلفية دون فتح التطبيق. (المواعيد نفسها محسوبة سلفًا لمدة سنة وتُحفظ في SharedPreferences.)
 */
public class BootAndMidnightReceiver extends BroadcastReceiver {
    public static final String ACTION_MIDNIGHT = "__PKG__.RUH_MIDNIGHT";
    static final int MIDNIGHT_CODE = 7003;

    @Override
    public void onReceive(Context context, Intent intent) {
        if (context == null || intent == null) return;
        String a = intent.getAction();
        try {
            if (Intent.ACTION_BOOT_COMPLETED.equals(a) || Intent.ACTION_MY_PACKAGE_REPLACED.equals(a)
                    || Intent.ACTION_TIME_CHANGED.equals(a) || Intent.ACTION_TIMEZONE_CHANGED.equals(a)
                    || ACTION_MIDNIGHT.equals(a)) {
                RuhAlarmReceiver.restore(context);
            }
        } catch (Throwable t) {
        } finally {
            try {
                armMidnight(context.getApplicationContext());
            } catch (Throwable t) {
            }
        }
    }

    /** يضبط منبّه الصيانة القادم عند ٠٠:٠١ بالتوقيت المحلي. */
    static void armMidnight(Context app) {
        AlarmManager am = (AlarmManager) app.getSystemService(Context.ALARM_SERVICE);
        if (am == null) return;
        Calendar c = Calendar.getInstance();
        c.set(Calendar.HOUR_OF_DAY, 0);
        c.set(Calendar.MINUTE, 1);
        c.set(Calendar.SECOND, 0);
        c.set(Calendar.MILLISECOND, 0);
        if (c.getTimeInMillis() <= System.currentTimeMillis() + 1000L) c.add(Calendar.DAY_OF_YEAR, 1);
        Intent i = new Intent(ACTION_MIDNIGHT);
        i.setClass(app, BootAndMidnightReceiver.class);
        PendingIntent pi = PendingIntent.getBroadcast(app, MIDNIGHT_CODE, i, PendingIntent.FLAG_UPDATE_CURRENT | RuhAlarmReceiver.immutable());
        try {
            if (Build.VERSION.SDK_INT >= 23) am.setExactAndAllowWhileIdle(AlarmManager.RTC_WAKEUP, c.getTimeInMillis(), pi);
            else am.setExact(AlarmManager.RTC_WAKEUP, c.getTimeInMillis(), pi);
        } catch (Throwable t) {
            try {
                am.set(AlarmManager.RTC_WAKEUP, c.getTimeInMillis(), pi);
            } catch (Throwable t2) {
            }
        }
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

for name, src in (('RuhAlarmReceiver.java', RECEIVER_JAVA), ('BootAndMidnightReceiver.java', BOOT_JAVA), ('BatteryPlugin.java', BATTERY_JAVA), ('MainActivity.java', MAIN_JAVA)):
    with open(os.path.join(JDIR, name), 'w', encoding='utf-8') as f:
        f.write(src.replace('__PKG__', PKG))

# تسجيل المستقبِل في AndroidManifest.xml (داخل <application>)
m = open(MANIFEST, encoding='utf-8').read()
if 'RuhAlarmReceiver' not in m:
    receiver = (
        '\n        <receiver android:name="%s.RuhAlarmReceiver" android:enabled="true" android:exported="false" />\n'
        '        <receiver android:name="%s.BootAndMidnightReceiver" android:enabled="true" android:exported="true">\n'
        '            <intent-filter>\n'
        '                <action android:name="android.intent.action.BOOT_COMPLETED" />\n'
        '                <action android:name="android.intent.action.MY_PACKAGE_REPLACED" />\n'
        '                <action android:name="android.intent.action.TIME_SET" />\n'
        '                <action android:name="android.intent.action.TIMEZONE_CHANGED" />\n'
        '            </intent-filter>\n'
        '        </receiver>\n    ' % (PKG, PKG)
    )
    if '</application>' not in m:
        sys.exit('</application> not found in AndroidManifest.xml')
    m = m.replace('</application>', receiver + '</application>', 1)
    open(MANIFEST, 'w', encoding='utf-8').write(m)
print('native alarm layer written: RuhAlarmReceiver, BatteryPlugin (RuhBattery), MainActivity, manifest receiver')
