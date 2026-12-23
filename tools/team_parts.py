"""Turn the part lists made by tools/PartsUsage into config/team_parts.json, which orders the Parts Library.

    python3 tools/team_parts.py            read every list in the KTools user folder (usage/) and write the counts
    python3 tools/team_parts.py FOLDER     the same, from another folder

Names it cannot place are printed. Put them in aliases.json in the same folder, {"name": "part number"}, or
{"name": null} for a part the team made, and run it again. The lists hold design names, so they stay out of the
repo; team_parts.json holds only part numbers and counts."""
import collections
import datetime
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from core import fits, parts  # noqa: E402
NUMBER = re.compile(r'(?<!\d)\d{4}-\d{4}-\d{4}(?!\d)')


def catalog():
    """{part number: full name}"""
    with open(os.path.join(ROOT, 'resources', 'parts_panel', 'catalog.js'), encoding='utf8') as f:
        text = f.read()
    return {p['s']: p['n'] for p in json.loads(text[text.index('['):text.index('\n];') + 2])}


def tidy(name):
    """A component name without Fusion's version and copy numbers, or a file ending."""
    name = re.sub(r'(\s+v\d+|\s*\(\d+\)|:\d+|\.(step|stp|f3d))+$', '', name.strip(), flags=re.I)
    return re.sub(r'\s+', ' ', name).lower()


def count(trees, known, aliases):
    """(counts {part number: [designs, pieces]}, names nobody knows, goBILDA numbers that are not in the list)"""
    names = {tidy(n): s for s, n in known.items()}
    names.update({tidy(n): s for n, s in aliases.items()})
    unknown, gone = collections.Counter(), collections.Counter()

    def walk(item, found):
        name = tidy(item['n'])
        for sku in [names.get(name), item['k'], item['p']] + NUMBER.findall(item['n'] + ' ' + (item['p'] or '')):
            if sku in known:
                found[sku] += 1
                return                   # what is inside a bought part is not counted
        numbered = NUMBER.search(item['n'])
        if numbered:
            gone[numbered[0]] += 1
            return
        if name not in names:
            unknown[name + (' (not loaded)' if item.get('missing') else '')] += 1
        for inside in item.get('c', ()):
            walk(inside, found)
    total = {}
    for tree in trees:
        found = collections.Counter()
        for item in tree['parts']:
            walk(item, found)
        for sku, n in found.items():
            d, m = total.get(sku, (0, 0))
            total[sku] = [d + 1, m + n]
    return total, unknown, gone


def main(folder):
    def read(name):
        with open(os.path.join(folder, name), encoding='utf8') as f:
            return json.load(f)
    files = sorted(f for f in os.listdir(folder) if f.endswith('.json')) if os.path.isdir(folder) else []
    aliases = read('aliases.json') if 'aliases.json' in files else {}
    trees = [read(f) for f in files if f != 'aliases.json']
    known = catalog()
    wrong = [s for s in aliases.values() if s and s not in known]
    if wrong:
        sys.exit('Not in the parts list, fix aliases.json: ' + ', '.join(wrong))
    total, unknown, gone = count(trees, known, aliases)
    if not total:
        sys.exit('No goBILDA parts found in %d lists in %s. Nothing was written.' % (len(trees), folder))
    rows = sorted(total.items(), key=lambda x: (-x[1][0], -x[1][1], x[0]))
    with open(parts.TEAM, 'w', encoding='utf8') as f:
        f.write('{"made": "%s", "designs": %d, "parts": {\n' % (datetime.date.today(), len(trees)))
        f.write(',\n'.join('%s: %s' % (json.dumps(s), json.dumps(n)) for s, n in rows) + '\n}}\n')
    print('%d designs, %d different parts, %d pieces -> %s' % (len(trees), len(rows), sum(n for _, (_, n) in rows), parts.TEAM))
    for title, some in (('Most used (designs, pieces)', ['%d %5d  %s  %s' % (d, n, s, known[s]) for s, (d, n) in rows[:30]]),
                        ('goBILDA numbers that are not in the parts list', ['%5d  %s' % (n, s) for s, n in gone.most_common()]),
                        ('Unknown names: put bought parts in aliases.json, and null for the team\'s own', ['%5d  %s' % (n, s) for s, n in unknown.most_common(60)])):
        print('\n%s\n%s' % (title, '\n'.join(some) or '  none'))


if __name__ == '__main__':
    main(sys.argv[1] if len(sys.argv) > 1 else os.path.join(fits.user_dir(), 'usage'))
