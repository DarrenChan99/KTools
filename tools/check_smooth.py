"""Run the real Smooth command on real solids, outside Fusion: python3 tools/check_smooth.py [picture folder]

Needs `pip install cadquery-ocp`. See tools/occ_fusion.py for what is imitated.
"""
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import check_dialogs as cd  # noqa: E402  (also puts the adsk stand-in in place)
import occ_fusion as occ  # noqa: E402
from occ_fusion import Body, box, cut, fuse, prism, rod  # noqa: E402
from types import SimpleNamespace as NS  # noqa: E402
from KTools.commands import common  # noqa: E402
from KTools.commands.smooth_cmd import SmoothCommand  # noqa: E402

RESULTS = []


def run(name, bodies, others=(), strong=(), sharp=(), bed=(), preview=False, **set_):
    design = occ.install(list(bodies) + list(others))
    common.design = lambda: design
    common.marker = lambda: None
    cmd, inputs = SmoothCommand(), cd.Inputs()
    cmd.build(None, inputs)

    def pick(k, items):
        s = common.find_input(inputs, k)
        s.selectionCount = len(items)
        s.selection = lambda i: NS(entity=items[i])
    before = [b.shape for b in bodies]
    pick('parts', [occ.Placed(b) if b.occ else b for b in bodies])
    cmd.changed(inputs, inputs['parts'])
    for k, v in (('strong', strong), ('sharp', sharp), ('bed', bed)):
        pick(k, list(v))
    for k, v in set_.items():
        inp = common.find_input(inputs, k)
        if len(inp.listItems):
            common.dd_select(inp, v)
        else:
            inp.value = v
        cmd.changed(inputs, inp)
    assert cmd.valid(inputs), inputs['info'].text
    cmd.execute(inputs, preview)
    text = inputs['info'].text
    print('%-22s %s' % (name, text.replace('<br>', ' | ').replace('<b>', '').replace('</b>', '')))
    RESULTS.append((name, bodies[0], before[0], text))
    sizes = sorted((round(s.r * 10, 2), s.continuity) for b in bodies for f in b.parentComponent.features.filletFeatures.made for s in f.sets for _ in s.edges)
    return sizes, text, inputs


def edges(body, x, y):
    """Upright edges at (x, y) mm."""
    return [e for e in body.edges if e.geometry.objectType == 'line' and all(abs(getattr(e.getPointAtParameter(t)[1], k) * 10 - v) < 1e-6
            for t in e.getParameterExtents()[1:] for k, v in (('x', x), ('y', y)))]


def ell(material='Aluminum 6061', at=None, name='Bracket'):
    s = cut(prism([(0, 0), (60, 0), (60, 15), (15, 15), (15, 60), (0, 60)], 0, 3.175),
            *[rod(x, y, 2.05, -1, 5) for x, y in ((7.5, 7.5), (52, 7.5), (7.5, 52), (30, 7.5))])
    return Body(name, s, material, at=at)


def post():
    s = fuse(box(0, 0, 0, 50, 34, 5), box(20, 10, 5, 32, 24, 30))
    return Body('Post', cut(s, rod(8, 8, 2.1, -1, 9), rod(42, 26, 2.1, -1, 9)), 'PLA', 1.24)


def main():
    # a plate: one inside corner sized from its arm, five outside corners, nothing on the rims
    b = ell()
    one, text, inputs = run('L bracket', [b])
    assert common.dd_value(inputs['made']) == 'Plate' and len(one) == 6 and [r for r, _ in one].count(3.0) >= 5, one
    assert all(c == 2 for _, c in one)
    assert min(one)[0] == 2.5, one                   # 8.55 mm to the hole wants 1.5 mm; a G2 curve needs 2.5 mm for the bit
    # stronger levels and strong spots grow the inside corner (a laser, so the cutter does not hide it)
    b = ell()
    hole = next(f for f in b.faces if f.geometry.surfaceType == 1 and abs(f.geometry.origin.x - .75) < 1e-6 and abs(f.geometry.origin.y - .75) < 1e-6)
    grown = [run('L bracket ' + n, [part], outside=False, cutter=0.0, **kw)[0] for n, part, kw in (
        ('Default', ell(), {}), ('Reinforced', ell(), dict(level='Reinforced')), ('Competition', ell(), dict(level='Competition')),
        ('strong spot', b, dict(strong=[hole])))]
    assert grown == [[(1.5, 2)], [(2.0, 2)], [(2.5, 2)], [(2.5, 2)]], grown
    # keep square, and no outside corners
    b = ell()
    sizes, text, _ = run('L bracket kept square', [b], sharp=edges(b, 15, 15))
    assert len(sizes) == 5 and 'kept square by you' in text
    assert len(run('L bracket inside only', [ell()], outside=False)[0]) == 1
    # another part in the corner of a moved copy: found through the occurrence's position
    sizes, text, _ = run('Bar in the corner', [ell(at=(10, 0, 0))], others=[Body('Bar', box(115, 15, 0, 130, 30, 3))])
    assert len(sizes) == 5 and 'another part' in text, (sizes, text)

    # a thin window: the cutter sets the size, G2 where it fits and a plain arc where it does not
    frame = cut(box(0, 0, 0, 60, 30, 3.175), box(6, 6, -1, 54, 24, 5))
    sizes, text, _ = run('Thin frame', [Body('Frame', frame)])
    assert len(sizes) == 8 and [r for r, _ in sizes].count(3.0) == 4 and all(c == 2 and r / occ.G2_TIGHT >= 1.6875 for r, c in sizes), sizes
    # an outline edge keeps the two corners at its ends, a side wall does the same, the top face keeps all
    b = Body('Frame', frame)
    line = next(e for e in b.edges if all(abs(q.y) < 1e-9 and abs(q.z) < 1e-9 for q in (e.getPointAtParameter(t)[1] for t in e.getParameterExtents()[1:])))
    sizes, text, _ = run('Frame, one side square', [b], sharp=[line])
    assert len(sizes) == 6 and '2 left sharp: kept square by you' in text, (sizes, text)
    b = Body('Frame', frame)
    sizes, text, _ = run('Frame, wall square', [b], sharp=[next(f for f in b.faces if f.geometry.surfaceType == 0 and abs(f.pointOnFace.y) < 1e-9)])
    assert len(sizes) == 6, sizes
    b = Body('Frame', frame)
    try:
        run('Frame, all square', [b], sharp=[next(f for f in b.faces if f.geometry.surfaceType == 0 and abs(f.pointOnFace.z) < 1e-9)])
        raise AssertionError('the kept face was rounded')
    except ValueError as e:
        assert '8 left sharp: kept square by you' in str(e), e
    slim = cut(box(0, 0, 0, 60, 30, 3.175), box(20, 13, -1, 40, 17.4, 5))
    sizes, text, _ = run('Narrow slot', [Body('Slot', slim)], outside=False)
    assert sizes == [(1.69, 1)] * 4 and 'plain arcs' in text, (sizes, text)
    assert run('Narrow slot, laser', [Body('Slot', slim, 'Delrin')], outside=False, cutter=0.0)[0][0][1] == 2

    # shaft holes and gear teeth keep their shape
    hexa = [(20 + 4.62 * math.cos(math.radians(60 * k)), 15 + 4.62 * math.sin(math.radians(60 * k))) for k in range(6)]
    for made in ('Plate', '3D print'):
        sizes, text, _ = run('Hex bore, ' + made, [Body('Hub', cut(box(0, 0, 0, 40, 30, 6), prism(hexa, -1, 9)))], made=made)
        assert '6 left sharp: shaft hole' in text and len(sizes) == (4 if made == 'Plate' else 8), (sizes, text)
    teeth = []
    for k in range(20):
        for f, r in ((0, 20), (.25, 25), (.5, 25), (.75, 20)):
            a = 2 * math.pi * (k + f) / 20
            teeth.append((r * math.cos(a), r * math.sin(a)))
    gear = Body('Gear', prism(teeth, 0, 5))
    try:
        run('Gear', [gear])
        raise AssertionError('gear teeth were rounded')
    except ValueError as e:
        assert 'gear teeth' in str(e)

    # a print: the post grows into the base, rims get about 1 mm, the bed side and holes stay as they are
    b = post()
    sizes, text, inputs = run('Printed post', [b])
    assert common.dd_value(inputs['made']) == '3D print' and inputs['bed'].isVisible and not common.find_input(inputs, 'cutter').isVisible
    floor = [f for f in b.faces if f.geometry.surfaceType == 0 and abs(f.pointOnFace.z) < 1e-9]
    assert len(floor) == 1 and abs(floor[0].area - (17 - 2 * math.pi * .21 ** 2 - (4 - math.pi) * .01)) < 1e-3, floor[0].area
    made = b.parentComponent.features.filletFeatures.made
    assert len(made) == 1 and max(sizes)[0] >= 1.5, sizes
    # Fusion refuses one corner: the rest is still built, in one feature, and the user is told
    b = post()
    bad = edges(b, 0, 0)[0].tempId
    b.refuse = lambda e, r: e.tempId == bad
    less, text, _ = run('One refused', [b])
    assert len(less) == len(sizes) - 1 and '1 left sharp: Fusion could not build them' in text, (len(less), len(sizes), text)
    assert len(b.parentComponent.features.filletFeatures.made) == 1
    # a round boss on a plate, and two parts at once
    boss = Body('Boss', cut(fuse(box(0, 0, 0, 40, 40, 5), rod(20, 20, 8, 5, 20)), rod(20, 20, 2.5, -1, 25)), 'PETG', 1.27)
    sizes, text, _ = run('Round boss', [boss])
    assert len(sizes) == 10, sizes
    assert len(run('Two parts', [ell(), ell(name='Other')])[0]) == 12
    print('Smooth ok')


if __name__ == '__main__':
    main()
    if len(sys.argv) > 1:
        import smooth_pictures
        smooth_pictures.draw(RESULTS, sys.argv[1])
