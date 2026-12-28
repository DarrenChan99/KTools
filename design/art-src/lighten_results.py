"""Draws design/readme/lighten-results.png with the real Lighten dialog on real solids: python3 design/art-src/lighten_results.py
(needs cadquery-ocp, numpy, pillow)."""
import os
import sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', '..', 'tools'))
import check_delighten as c  # noqa: E402
import smooth_pictures as sp  # noqa: E402
from occ_fusion import Body, box, cut, rod  # noqa: E402
from PIL import Image, ImageDraw, ImageFont  # noqa: E402


def plane(f):
    """Tells pocket walls and floors from the faces the part already had."""
    p = f.pointOnFace
    n = f.getNormalAtPoint(p)[1]
    if f.geometry.surfaceType == 0:
        return tuple(round(v, 2) + 0.0 for v in (n.x, n.y, n.z, p.dotProduct(n)))
    g = f.geometry
    return tuple(round(v, 2) + 0.0 for v in (g.origin.x, g.origin.y, f.ad.Cylinder().Radius()))


def main():
    sp.kind = plane
    w, h, top = 400, 270, 40
    plate, tube = Body('Plate', c.plate(5)), Body('Tube', cut(box(0, 0, 0, 160, 50, 50), box(-1, 3, 3, 161, 47, 47)))
    light = Body('Plate', plate.shape)
    c.lighten(light, at=(80, 20, 5))
    full = Body('Plate', light.shape)
    c.delighten(full, at=(5, 40, 5))
    wall = Body('Tube', tube.shape)
    c.lighten(wall, at=(80, 25, 50))
    imported = cut(c.plate(5), box(22, 12, 2, 66, 32, 9), box(94, 12, 2, 138, 32, 9), box(22, 58, -1, 66, 78, 9), box(94, 58, -1, 138, 78, 9))
    other = Body('Other', imported)
    c.delighten(other, at=(5, 40, 5))
    cells = [[('A plate', plate, None), ('Lighten', light, plate), ('Delighten', full, plate)],
             [('A tube: only the wall you click is cut', wall, tube), ('Pocketed by hand or imported', Body('Other', imported), plate), ('Delighten', other, plate)]]
    k = sp.SS
    im = Image.new('RGB', (3 * w + 40, 2 * (h + top) + 30), '#eef2f7')
    d = ImageDraw.Draw(im)
    font = ImageFont.truetype('/System/Library/Fonts/Helvetica.ttc', 19)
    for r, row in enumerate(cells):
        for q, (name, body, old) in enumerate(row):
            x, y = 20 + q * w, 15 + r * (h + top)
            pic = sp.picture(body, w, h, old)
            im.paste(pic, (x, y + top), pic if pic.mode == 'RGBA' else None)
            d.text((x + w / 2, y + 22), name, font=font, fill='#2b3642', anchor='mm')
    im.save(os.path.join(HERE, '..', 'readme', 'lighten-results.png'), optimize=True)


if __name__ == '__main__':
    main()
