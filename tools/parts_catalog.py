"""Rebuild the Parts Library list, resources/parts_panel/catalog.js, from the goBILDA shop pages.

    python3 tools/parts_catalog.py fetch PAGES    save the category pages (best sellers first) in the folder PAGES
    python3 tools/parts_catalog.py pictures PAGES then one product page for each family still without a picture
    python3 tools/parts_catalog.py build PAGES    write catalog.js from them

fetch takes about an hour: both shops ask crawlers in robots.txt for 10 seconds between requests. It carries on
where it stopped. Run it when the shops have new parts; the add-in itself never crawls."""
import collections
import html
import json
import os
import re
import sys
import threading
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from core import parts  # noqa: E402
OUT = os.path.join(ROOT, 'resources', 'parts_panel', 'catalog.js')
SITES = {'g': 'https://www.gobilda.com', 'r': 'https://www.revrobotics.com'}
SHOPS = 'g'          # 'gr' adds REV again (left out since 2026-12-21, team decision)
WAIT = 10
SKIP = re.compile(r'merch|see-also|gift|clearance|curriculum|education|starter-bot|/(brand|new-products)', re.I)
# Not something to put in a CAD model.
JUNK = re.compile(r'shirt|hoodie|sticker|\bhat\b|beanie|poster|lanyard|decal|drill bit|hex key|wrench|driver set|gift|repair|'
                  r'curriculum|service|threadlocker|grease|\bbundle\b|sample|zip tie|screwdriver|field kit|wera tools|pliers|nut driver|starting tap|cinch-strap', re.I)
# goBILDA lists best sellers per category only. These series are the ones FTC robots are mostly built from (our choice).
COMMON = {'1120', '1121', '1106', '1102', '1309', '1310', '5203', '5204', '2000', '2302', '1611', '3213', '3606', '1201',
          '1205', '1501', '2800', '3407', '3412', '1908', '3209'}


def get(url):
    return parts.get(url).decode('utf8', 'replace')


def fetch(pages):
    def one(v):
        cats = re.findall('<loc>([^<]*)', get(SITES[v] + '/xmlsitemap.php?type=categories&page=1'))
        os.makedirs(os.path.join(pages, v), exist_ok=True)
        for url in cats:
            name = re.sub(r'https://[^/]+/', '', url).strip('/').replace('/', '_')
            path = os.path.join(pages, v, name + '.html')
            if SKIP.search(url) or os.path.exists(path):
                continue
            text = ''
            try:
                for n in range(1, 10):
                    time.sleep(WAIT)
                    more = get(url + '?sort=bestselling&limit=100&page=%d' % n)
                    text += more
                    if 'page=%d' % (n + 1) not in more:
                        break
            except OSError as err:
                print(url, err)
                continue
            with open(path, 'w', encoding='utf8') as f:
                f.write(text)
            moved = re.search(r'http-equiv="refresh" content="0;url=(/[^"#?]+)', text)
            if moved and SITES[v] + moved[1] not in cats:      # renamed categories the site's own list leaves out
                cats.append(SITES[v] + moved[1])
    jobs = [threading.Thread(target=one, args=(v,)) for v in SHOPS]
    [t.start() for t in jobs]
    [t.join() for t in jobs]


def clean(s):
    s = html.unescape(re.sub('<[^>]*>', ' ', s))
    return re.sub(r'\s+', ' ', re.sub(r'\s*[®™]', '', s)).strip()


def picture(block):
    m = re.search(r'https://cdn11\.bigcommerce\.com/([^/" ]+)/images/stencil/[^/]+/products/([^"? ]+)', block)
    return 'https://cdn11.bigcommerce.com/%s/images/stencil/160w/products/%s' % m.groups() if m else ''


def cards(v, text):
    """(part number, name, page, picture) of each product on a category page, in page order."""
    if v == 'g':
        for b in re.split(r'<li class="product"', text)[1:]:
            m = re.search(r'href="https://www\.gobilda\.com/([^"]+)"[^>]*?data-sku="([^"]+)"\s+title="([^"]*)"', b)
            if m:
                yield m[2], clean(m[3]), m[1], picture(b)
        # screws, spacers and such are listed in tables, without pictures
        for a in re.findall(r'<a ([^>]*class="tableSKU"[^>]*)>\s*([^<\s]+)\s*</a>', text):
            m = re.search(r'href="https://www\.gobilda\.com/([^"]+)"', a[0])
            n = re.search(r'title="([^"]*)"', a[0])
            if m and n:
                yield a[1], clean(n[1]), m[1], ''
    else:
        for b in re.split(r'<article', text)[1:]:
            m = re.search(r'aria-label="[^"]*"\s+href="https://www\.revrobotics\.com/([^"]+)"[^>]*>([^<]+)</a>', b)
            k = re.search(r'card-text--sku"[^>]*>\s*([^<]+?)\s*<', b)
            if m and k:
                yield k[1], clean(m[2]), m[1], picture(b)


def split(name):
    """'1120 Series U-Channel (5 Hole, 144mm Length)' -> ('1120 Series U-Channel', '5 Hole, 144mm Length')."""
    inside = r'\(((?:[^()]|\([^()]*\))*)\)'
    size = ', '.join(re.findall(inside, name))
    fam = re.sub(r'^\d{4}-\d{4}-\d{4} - ', '', re.sub(inside, '', name))      # some names repeat the part number
    m = re.search(r'\s-\s*(\d+)\s*Pack\b', fam, re.I)
    if m:
        fam = fam.replace(m[0], '')
        size = ', '.join(x for x in (size, m[1] + ' pack') if x)
    m = re.match(r'(\d+) Tooth (?=\D)', fam)          # "80 Tooth Hub-Mount Gear": the teeth are the size
    if m:
        fam = fam[m.end():]
        size = ', '.join(x for x in (m[0].strip(), size) if x)
    return re.sub(r'\s+', ' ', fam).strip(' -,'), size


def labels(items):
    """Size labels without the parts every size of the family has."""
    lists = [re.split(r',\s*', i['z']) for i in items]
    for i, mine in zip(items, lists):
        own = [p for p in mine if not all(p in other for other in lists)]
        i['l'] = ', '.join(own) or i['z']
    if len(items) > 1:                           # what all sizes share, such as a motor's shaft
        items[0]['d'] = ', '.join(p for p in lists[0] if all(p in other for other in lists))


def pictures(pages):
    """One product page for each family that has no picture in the lists."""
    os.makedirs(os.path.join(pages, 'pictures'), exist_ok=True)
    for v, sku, page in sorted(build(pages)):
        path = os.path.join(pages, 'pictures', sku + '.html')
        if not os.path.exists(path):
            time.sleep(WAIT)
            try:
                text = get(SITES[v] + '/' + page)
            except OSError as err:
                print(page, err)
                continue
            with open(path, 'w', encoding='utf8') as f:
                f.write(text)
    build(pages)


def build(pages):
    """Returns (vendor, part number, page) of one part from each family without a picture."""
    found, cats, rank = {}, collections.defaultdict(list), collections.defaultdict(list)
    for v in SHOPS:
        folder = os.path.join(pages, v)
        for f in sorted(os.listdir(folder)):
            with open(os.path.join(folder, f), encoding='utf8', errors='replace') as h:
                got = list(cards(v, h.read()))
            for k, (sku, name, page, pic) in enumerate(got):
                if not re.match(r'^[A-Za-z0-9][A-Za-z0-9._-]{2,40}$', sku) or JUNK.search(name):
                    continue
                found.setdefault((v, sku), dict(v=v, s=sku, n=name, u=page, i=pic))
                found[v, sku]['i'] = found[v, sku]['i'] or pic
                cats[v, sku].append(f[:-5].replace('_', ' ').replace('-', ' '))
                rank[v, sku].append((len(got), 1 - k / len(got)))
    fams = collections.defaultdict(list)
    for key, it in found.items():
        it['f'], it['z'] = split(it['n'])
        it['c'] = ' '.join(dict.fromkeys(' '.join(cats[key]).split()))
        p = max(rank[key])[1]                    # its place in the longest list it is in
        if it['v'] == 'g':
            p = 0.6 * p + (0.4 if it['s'].split('-')[0] in COMMON else 0)
        it['p'] = round(p, 2)
        fams[it['v'], it['f']].append(it)
    bare = []
    for items in fams.values():
        labels(items)
        if not any(i['i'] for i in items):
            for i in items:
                path = os.path.join(pages, 'pictures', i['s'] + '.html')
                if os.path.exists(path):
                    with open(path, encoding='utf8', errors='replace') as h:
                        m = re.search(r'og:image" content="([^"]+)"', h.read())
                    items[0]['i'] = re.sub(r'/products/(\d+)/images/(\d+)/([^?]+?)\.\d+\.\d+(\.\w+)(\?.*)?$', r'/images/stencil/160w/products/\1/\2/\3\4', m[1]) if m else ''
                    break
            else:
                bare.append((items[0]['v'], items[0]['s'], items[0]['u']))
    out = sorted(found.values(), key=lambda i: (i['v'], i['f'], i['s']))
    rows = [{k: i[k] for k in 'vsnfldiucp' if i.get(k, '') not in ('', 0)} for i in out]
    with open(OUT, 'w', encoding='utf8') as f:
        f.write('// Made by tools/parts_catalog.py. Do not edit.\nvar PARTS=[\n')
        f.write(',\n'.join(json.dumps(r, ensure_ascii=False, separators=(',', ':')) for r in rows))
        f.write('\n];\nPARTS.forEach(function(p){p.l=p.l||"";p.i=p.i||""});\nif(typeof module!="undefined")module.exports=PARTS;\n')
    print('%d parts (%s), %d without a picture, %d kB' % (len(rows), ', '.join('%s %d' % (v, sum(r['v'] == v for r in rows)) for v in SHOPS),
                                                       sum('i' not in r for r in rows), os.path.getsize(OUT) // 1024))
    return bare


if __name__ == '__main__':
    if len(sys.argv) != 3 or sys.argv[1] not in ('fetch', 'pictures', 'build'):
        sys.exit(__doc__)
    globals()[sys.argv[1]](sys.argv[2])
