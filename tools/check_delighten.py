"""Run the real Lighten dialog, adding and filling pockets, on real solids, outside Fusion: python3 tools/check_delighten.py

Needs `pip install cadquery-ocp`. See tools/occ_fusion.py for what is imitated.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import check_dialogs as cd  # noqa: E402  (also puts the adsk stand-in in place)
import occ_fusion as occ  # noqa: E402
from occ_fusion import Body, P, box, cut, fuse, prism, rod  # noqa: E402
from types import SimpleNamespace as NS  # noqa: E402
from KTools.commands import common, icon, lighten_cmd  # noqa: E402

UP, DOWN = P(0, 0, 1), P(0, 0, -1)


def start(cmd, body, entity=None, at=None, view=None, action=lighten_cmd.ADD, **picks):
    """Open the dialog and pick a face, or a body with a click at `at` (mm) and the camera along `view`."""
    design = occ.install([body])
    common.design, common.marker = lambda: design, lambda: None
    icon.definitions.clear()
    common.app = lambda: NS(activeViewport=NS(camera=NS(eye=view, target=NS(vectorTo=lambda eye: eye))))
    common.draw_loops = lambda sk, loops: sk.draw(loops)
    inputs = cd.Inputs()
    cmd.part = None
    cmd.build(None, inputs)
    common.dd_select(inputs['action'], action)
    cmd.changed(inputs, inputs['action'])
    where = P(*(v / 10 for v in at)) if at else None
    for k, items in dict(picks, part=[entity or body]).items():
        s = inputs[k]
        s.selectionCount = len(items)
        s.selection = lambda i, items=items: NS(entity=items[i], point=where)
        cmd.changed(inputs, s)
    return inputs


def lighten(body, depth=None, **kw):
    cmd = lighten_cmd.LightenCommand()
    inputs = start(cmd, body, **kw)
    common.dd_select(inputs['output'], lighten_cmd.OUTPUTS[0 if depth is None else 1])
    if depth is not None:
        inputs['depth'].value = depth / 10
    assert cmd.valid(inputs), inputs['info'].text
    cmd.execute(inputs, False)
    return cmd


def delighten(body, preview=False, **kw):
    cmd = lighten_cmd.LightenCommand()
    inputs = start(cmd, body, action=lighten_cmd.FILL, **kw)
    assert cmd.valid(inputs) and 'to fill' in inputs['info'].text, inputs['info'].text
    cmd.execute(inputs, preview)
    return inputs['info'].text


def flat(body, z, n=1):
    """The largest flat face at height z mm that looks up (1) or down (-1)."""
    return max((f for f in body.faces if f.geometry.surfaceType == 0 and abs(f.pointOnFace.z * 10 - z) < 1e-6
                and f.getNormalAtPoint(f.pointOnFace)[1].z * n > .9), key=lambda f: f.area)


def plate(t=3.175):
    return cut(box(0, 0, 0, 160, 90, t), *[rod(x, y, r, -1, t + 1) for x, y, r in ((10, 10, 2.1), (150, 10, 2.1), (10, 80, 2.1), (150, 80, 2.1), (80, 45, 7))])


def same(a, b):
    return abs(a - b) < 1e-4 * b


def picks():
    """A click on the part means the side that was clicked, or the side in view."""
    def side(body, **kw):
        cmd = lighten_cmd.LightenCommand()
        body_, f = cmd._target(start(cmd, body, **kw))
        n = f.getNormalAtPoint(f.pointOnFace)[1]
        return round(f.pointOnFace.dotProduct(n) * 10, 3), tuple(round(getattr(n, k)) for k in 'xyz'), round(cmd.thickness, 3)
    flat_plate = Body('Plate', plate())
    assert side(flat_plate, at=(40, 40, 3.175)) == (3.175, (0, 0, 1), 3.175)
    assert side(flat_plate, at=(40, 40, 0)) == (0, (0, 0, -1), 3.175)
    assert side(flat_plate, at=(40, 0, 1), view=UP) == (3.175, (0, 0, 1), 3.175)          # its thin edge
    assert side(flat_plate, view=UP)[1] == (0, 0, 1) and side(flat_plate, view=DOWN)[1] == (0, 0, -1)     # from the browser
    pocketed = Body('Pocketed', cut(box(0, 0, 0, 100, 60, 6), box(10, 10, 2, 45, 50, 9), box(55, 10, 2, 90, 50, 9)))
    assert side(pocketed, at=(5, 30, 6))[:2] == (6, (0, 0, 1))
    assert side(pocketed, at=(20, 30, 2))[:2] == (6, (0, 0, 1))                          # clicked on a pocket floor
    assert side(pocketed, view=UP)[:2] == (6, (0, 0, 1))
    tube = Body('Tube', cut(box(0, 0, 0, 100, 40, 40), box(-1, 2, 2, 101, 38, 38)))
    assert side(tube, at=(50, 20, 40)) == (40, (0, 0, 1), 2) and side(tube, at=(50, 0, 20)) == (0, (0, -1, 0), 2)
    stepped = Body('Step', fuse(box(0, 0, 0, 100, 60, 3), box(0, 0, 3, 40, 60, 8)))
    assert side(stepped, at=(20, 20, 8)) == (8, (0, 0, 1), 8) and side(stepped, at=(70, 20, 3)) == (3, (0, 0, 1), 3)


def cuts():
    """Through cuts leave the wall they start on, and nothing behind it."""
    b = Body('Tube', cut(box(0, 0, 0, 160, 60, 60), box(-1, 3, 3, 161, 57, 57)))
    far = flat(b, 0, -1).area
    was = flat(b, 60).area
    lighten(b, at=(80, 30, 60))
    assert same(flat(b, 0, -1).area, far) and flat(b, 60).area < .9 * was, 'the far wall of the tube was cut'
    b = Body('Plate', plate())
    lighten(b, at=(80, 20, 3.175))
    assert same(flat(b, 0, -1).area, flat(b, 3.175).area), 'the plate was not cut through'
    steps = Body('Step', fuse(box(0, 0, -5, 60, 90, 0), box(0, 0, 0, 160, 90, 3)))
    lighten(steps, entity=flat(steps, 3))
    assert steps.parentComponent.features.extrudeFeatures.depths[0] > .8, 'not through the thick end'
    # every flat side, at any angle: the pockets land on the face that was picked
    block = prism([(0, 0), (100, 0), (140, 60), (40, 100)], 0, 60)
    for i in range(6):
        b = Body('Block', block)
        f = b.faces[i]
        was, plane = f.area, f.entityToken
        lighten(b, entity=f, depth=2)
        now = occ.install([b]).findEntityByToken(plane)[0]
        assert now.area < .9 * was, 'nothing was cut into side %d' % i
    # the sketch is not where the face is: say so, do not cut
    occ.Sketch.skew = .5
    b = Body('Plate', plate())
    try:
        lighten(b, at=(80, 20, 3.175))
        raise AssertionError('cut from a misplaced sketch')
    except ValueError as e:
        assert '5.00 mm away' in str(e)
    finally:
        occ.Sketch.skew = 0.0


def fills():
    """Lighten, then Delighten: the same plate again."""
    whole = Body('Plate', plate()).volume
    for style, kw in (('through', {}), ('blind', dict(depth=1.5))):
        for click in ((5, 40, 3.175), (5, 40, 0)):
            b = Body('Plate', plate())
            lighten(b, at=(80, 20, 3.175), **kw)
            thin = b.volume
            assert thin < .9 * whole
            text = delighten(b, at=click)
            assert same(b.volume, whole) and len(b.faces) == 11 and b.parentComponent.features.deleteFaceFeatures.made == 1, (style, b.volume, whole, text)
            print('%-8s %s' % (style, text.replace('<br>', ' | ')))
    # both sides pocketed, and a plate made elsewhere with square pockets, a slot, a hex bore and a stepped bearing seat
    other = cut(plate(6), box(20, 15, 3, 60, 30, 9), box(100, 15, -1, 140, 30, 3), box(20, 60, -1, 60, 75, 9))
    b = Body('Other', other)
    text = delighten(b, at=(5, 40, 6))
    assert same(b.volume, Body('Plate', plate(6)).volume) and '3 pockets filled' in text and '5 openings left open' in text, text
    import math
    hexa = [(35 + 4.6 * math.cos(math.radians(60 * k)), 45 + 4.6 * math.sin(math.radians(60 * k))) for k in range(6)]
    works = cut(plate(6), prism(hexa, -1, 9), fuse(box(110, 40, -1, 130, 46, 9), rod(110, 43, 3, -1, 9), rod(130, 43, 3, -1, 9)), rod(80, 45, 11, 3, 9))
    kept = Body('Works', works).volume
    b = Body('Works', cut(works, box(20, 60, -1, 60, 75, 9)))
    delighten(b, at=(5, 40, 6))
    assert same(b.volume, kept), 'a hole that does a job was filled'
    # a screw hole in a pocket floor stays, and reaches the surface again
    b = Body('Floor', cut(plate(6), box(20, 15, 3, 60, 30, 9), rod(40, 22, 2, -1, 9)))
    delighten(b, at=(5, 40, 6))
    assert same(b.volume, Body('Plate', cut(plate(6), rod(40, 22, 2, -1, 9))).volume)
    # Keep open and Also fill
    b = Body('Other', other)
    wall = next(f for f in b.faces if f.geometry.surfaceType == 0 and abs(f.pointOnFace.x - 2) < 1e-6 and f.pointOnFace.y > 6)
    bore = next(f for f in b.faces if f.geometry.surfaceType == 1 and abs(f.ad.Cylinder().Radius() - .7) < 1e-6)
    text = delighten(b, at=(5, 40, 6), keep=[wall], fill=[bore])
    assert '3 pockets filled' in text and same(b.volume, Body('x', cut(box(0, 0, 0, 160, 90, 6), box(20, 60, -1, 60, 75, 9),
        *[rod(x, y, 2.1, -1, 9) for x in (10, 150) for y in (10, 80)])).volume), text
    # Fusion refuses one pocket: the others are still filled and the user is told
    b = Body('Other', other)
    bad = lambda faces: any(abs(f.pointOnFace.x - 10) < 1e-6 and f.pointOnFace.y < 3.1 and f.geometry.surfaceType == 0 for f in faces)
    b.parentComponent.features.deleteFaceFeatures.refuse = bad
    text = delighten(b, preview=True, at=(5, 40, 6))
    assert '2 pockets filled' in text and '1 pocket could not be filled' in text and same(b.volume, Body('x', cut(plate(6), box(100, 15, -1, 140, 30, 3))).volume), text
    # nothing to do
    for shape in (plate(), box(0, 0, 0, 50, 50, 3)):
        try:
            delighten(Body('Plain', shape), at=(5, 40, 3))
            raise AssertionError('filled something on a plain plate')
        except ValueError as e:
            assert 'No pockets to fill' in str(e)
    # a boss is not a pocket
    b = Body('Boss', cut(fuse(plate(), rod(40, 45, 8, 3.175, 12)), box(100, 20, -1, 130, 35, 9)))
    delighten(b, at=(5, 40, 3.175))
    assert same(b.volume, Body('x', fuse(plate(), rod(40, 45, 8, 3.175, 12))).volume)


if __name__ == '__main__':
    picks()
    cuts()
    fills()
    print('Lighten and Delighten ok')
