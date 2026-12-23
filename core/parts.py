"""Parts Library without Fusion: STEP downloads and their cache, part colors, and saved favorites."""
import io
import json
import os
import re
import ssl
import subprocess
import tempfile
import urllib.error
import urllib.request
import zipfile
from . import fits

SKU = re.compile(r'^[A-Za-z0-9][A-Za-z0-9._-]{2,40}$')
SITES = {'g': 'https://www.gobilda.com', 'r': 'https://www.revrobotics.com'}
VENDORS = {'g': 'goBILDA', 'r': 'REV'}
LIMIT = 200 * 1024 * 1024            # bytes: the largest real part is about 60 MB unzipped
AGENT = 'Mozilla/5.0 (compatible; CAD parts library)'


class PartsError(ValueError):
    pass


# ---- downloads ----

def step_urls(vendor, sku):
    """Where the vendor keeps a part's STEP file, best guess first."""
    if vendor not in SITES or not SKU.match(sku or ''):
        raise PartsError('This part has no part number to download.')
    if vendor == 'g':
        return ['https://www.gobilda.com/content/step_files/%s.zip' % sku]
    base = re.sub(r'-PK\d+$', '', sku)          # packs share the single part's file
    return ['https://www.revrobotics.com/content/cad/%s.STEP' % s for s in dict.fromkeys((sku, base))]


def page_links(vendor, html):
    """STEP links on a product page."""
    out = []
    for link in re.findall(r'href="([^"]+?\.(?:zip|step|stp))"', html, re.I):
        if '/content/' in link:
            url = SITES[vendor] + link if link.startswith('/') else link
            if re.match(r'https://(www\.)?(gobilda|revrobotics)\.com/', url) and url not in out:
                out.append(url)
    return out


def _curl(url):
    """Fusion's Python can lack certificates (macOS); curl, on both macOS and Windows, uses the system's."""
    flags = 0x08000000 if os.name == 'nt' else 0        # no console window
    done = subprocess.run(['curl', '-sSfL', '--proto', '=https', '--proto-redir', '=https', '-m', '120',
                           '--max-filesize', str(LIMIT), '-A', AGENT, url],
                          stdout=subprocess.PIPE, stderr=subprocess.PIPE, creationflags=flags)
    if done.returncode:
        why = done.stderr.decode('utf8', 'replace').strip()
        if re.search(r'error: (404|410)\b', why):       # the exit code differs between HTTP/1 and HTTP/2
            raise FileNotFoundError(url)
        raise OSError(why or 'curl failed')
    return done.stdout


def get(url):
    """Bytes at url. FileNotFoundError if the site has no such file."""
    try:
        req = urllib.request.Request(url, headers={'User-Agent': AGENT})
        with urllib.request.urlopen(req, timeout=60) as r:
            data = r.read(LIMIT + 1)
        if len(data) > LIMIT:
            raise PartsError('That file is too large to be a part.')
        return data
    except urllib.error.HTTPError as e:
        if e.code in (404, 410):
            raise FileNotFoundError(url)
        raise
    except urllib.error.URLError as e:
        if isinstance(e.reason, ssl.SSLError):
            return _curl(url)
        raise


def step_text(data):
    """The STEP file in a download: either the file itself or the largest one in a zip. None if there is none."""
    if data[:2] == b'PK':
        try:
            z = zipfile.ZipFile(io.BytesIO(data))
            names = [i for i in z.infolist() if i.filename.lower().endswith(('.step', '.stp')) and i.file_size <= LIMIT
                     and not i.filename.startswith('__MACOSX')]
            if not names:
                return None
            data = z.read(max(names, key=lambda i: i.file_size))
        except (zipfile.BadZipFile, RuntimeError):
            return None
    return data if b'ISO-10303-21' in data[:2000] else None


def cache_dir():
    return os.path.join(fits.user_dir(), 'parts')


def cached(sku):
    return os.path.join(cache_dir(), sku + '.step')


def fetch(vendor, sku, page='', get=get):
    """Path of the part's STEP file, downloaded once and then kept."""
    urls = step_urls(vendor, sku)
    path = cached(sku)
    if os.path.isfile(path):
        return path
    data = None
    try:
        for url in urls:
            try:
                data = step_text(get(url))
            except FileNotFoundError:
                continue
            if data:
                break
        if not data and page:                    # not at the usual address: look on the product page
            try:
                links = page_links(vendor, get(SITES[vendor] + '/' + page.lstrip('/')).decode('utf8', 'replace'))
            except FileNotFoundError:
                links = []
            for url in links:
                if url not in urls:
                    try:
                        data = step_text(get(url))
                    except FileNotFoundError:
                        continue
                    if data:
                        break
    except PartsError:
        raise
    except Exception as e:
        raise PartsError('Could not download %s. Check the internet connection. (%s)' % (sku, e))
    if not data:
        raise PartsError('%s has no STEP file for %s.' % (VENDORS[vendor], sku))
    os.makedirs(cache_dir(), exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=cache_dir(), suffix='.part')
    with os.fdopen(fd, 'wb') as f:
        f.write(data)
    os.replace(tmp, path)
    return path


# ---- colors ----

# name: (red, green, blue, roughness, metal). Aluminum, black and yellow are the ones in goBILDA's own motor file.
COLORS = dict(aluminum=(211, 212, 214, 0.35, True), steel=(150, 153, 157, 0.3, True), brass=(190, 150, 70, 0.3, True),
              black=(45, 45, 45, 0.6, False), gray=(105, 105, 105, 0.6, False), yellow=(255, 221, 0, 0.45, False))
# First match wins: PIECES on the name of one piece of an assembly, then PRODUCTS on the name in the shop.
PIECES = [(r'motor shield', 'yellow'), (r'gearbox (barrel|snap)|encoder|end ?cap|tire|roller|sideplate|seal|wire', 'black'),
          (r'(top|mid|bot)case', 'gray'), (r'screw|shaft|\bpin\b|bearing|spring|spline|^(28\d\d|16\d\d)-', 'steel'),
          (r'motor|gearbox (base|face)|^5000-.* body', 'aluminum')]
PRODUCTS = [(r'clear polycarbonate', None), (r'series aluminum|pattern adaptor', 'aluminum'), (r'^steel ', 'steel'), (r'lead screw.* nut', 'brass'),
            (r'^(?!.*(steel|plastic|acetal)).*((?<!hub )(?<!hub-)\bmount\b(?! gear)|pillow block)', 'aluminum'),
            (r'controller|commander|programmer|receiver|camera|battery|charger|headlight|sensor|regulator|led driver|light$|'
             r'light \(|mixer|tuner|joystick|monitor|recorder|reverser|connector|\blead( \(|$)', 'black'),
            (r'acetal|plastic|rubber|polycarbonate|wheel|tubing|grommet|belt \(|idler pulley|^3415|slide-block|drop-center|shock \(|'
             r'cable|wire|harness|adapt[oe]r|extension \(|switch|board|injector', 'black'),
            (r'^(?!.*(mount|plate|frame|stand(?!ard)|block|bracket|horn|hub|gear|\barm|shaft|coupler)).*servo', 'gray'),
            (r'steel|stainless|bearing|head screw|shaft(?! coupler)|shim|spring|lead screw|\bnut\b|worm gear|bevel gear|chain', 'steel'), (r'', 'aluminum')]


def paint(piece, product):
    """The COLORS name for one piece of a part, or None to leave it alone."""
    for rules, text in ((PIECES, piece), (PRODUCTS, product)):
        for pattern, name in rules:
            if re.search(pattern, text, re.I):
                return name


def has_colors(path):
    """True if the STEP file brings its own colors, as a few goBILDA files do."""
    with open(path, 'rb') as f:
        return b'COLOUR_RGB' in f.read()


def tidy_name(text, sku):
    """A component name from the panel, without characters that file names cannot have."""
    return re.sub(r'\s+', ' ', re.sub(r'[\\/:*?"<>|]', ' ', str(text or ''))).strip()[:80] or sku


# ---- favorites and how often each part is used ----

TEAM = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'config', 'team_parts.json')


def load_team(path=None):
    """{part number: [designs it is in, pieces]} for the whole team, made by tools/team_parts.py. Empty if there is none."""
    try:
        with open(path or TEAM, encoding='utf8') as f:
            return {str(k): [int(d), int(n)] for k, (d, n) in json.load(f)['parts'].items()}
    except (OSError, ValueError, KeyError, AttributeError, TypeError):
        return {}


def _mine():
    return os.path.join(fits.user_dir(), 'my_parts.json')


def load_mine():
    try:
        with open(_mine(), encoding='utf8') as f:
            d = json.load(f)
        return dict(favorites=[str(k) for k in d.get('favorites', [])], sizes=[str(k) for k in d.get('sizes', [])],
                    used={str(k): int(v) for k, v in d.get('used', {}).items()},
                    recent=[str(k) for k in d.get('recent', [])], color=bool(d.get('color', True)))
    except (OSError, ValueError, AttributeError, TypeError):
        return dict(favorites=[], sizes=[], used={}, recent=[], color=True)


def save_mine(d):
    os.makedirs(fits.user_dir(), exist_ok=True)
    tmp = _mine() + '.tmp'
    with open(tmp, 'w', encoding='utf8') as f:
        json.dump(d, f, indent=1)
    os.replace(tmp, _mine())


def favorite(key, on):
    d = load_mine()
    d['favorites'] = [k for k in d['favorites'] if k != key] + ([key] if on else [])
    save_mine(d)
    return d


def star(sku, on):
    """Star one size of a part."""
    if not SKU.match(sku):
        raise PartsError('This size has no part number.')
    d = load_mine()
    d['sizes'] = [k for k in d['sizes'] if k != sku] + ([sku] if on else [])
    save_mine(d)
    return d


def color(on):
    d = load_mine()
    d['color'] = on
    save_mine(d)


def used(sku):
    d = load_mine()
    d['used'][sku] = d['used'].get(sku, 0) + 1
    d['recent'] = ([sku] + [k for k in d['recent'] if k != sku])[:12]
    save_mine(d)
    return d
