"""Two small DXF files for checking how LightBurn imports Laser Sheet's output (design/laser-sheet-plan.md, Task 1).

    python3 tools/laser_sample.py [FOLDER]      # default: Downloads
"""
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from core import laser  # noqa: E402

SHEET = (501.65, 279.4)


def lines(*p):
    return [('L', p[i], p[(i + 1) % len(p)]) for i in range(len(p))]


def sample():
    k = 5 * math.sqrt(0.5)
    plate = laser.part('Plate', [
        [('L', (0, 0), (60, 0)), ('L', (60, 0), (60, 35)), ('A', (60, 35), (55 + k, 35 + k), (55, 40)), ('L', (55, 40), (0, 40)), ('L', (0, 40), (0, 0))],
        lines((5, 10), (35, 10), (35, 30), (5, 30)), [('C', (50, 10), 2)]])
    washer = laser.part('Washer', [[('C', (0, 0), 5)], [('C', (0, 0), 2)]])
    ell = laser.part('Ell', [lines((0, 0), (30, 0), (30, 6), (8, 6), (8, 20), (0, 20))])
    return [plate, washer, ell], dict(sheet=SHEET, gap=2.0, used=[], poses=[(0, 50, 30, 0), (1, 65, 45, 0), (2, 460, 250, 0)])


if __name__ == '__main__':
    folder = sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.expanduser('~'), 'Downloads')
    parts, layout = sample()
    for name, guide in (('KTools laser test.dxf', False), ('KTools laser test with sheet.dxf', True)):
        with open(os.path.join(folder, name), 'w', newline='') as f:
            f.write(laser.dxf(parts, layout, guide))
        print(os.path.join(folder, name))
    for prt, pose in zip(parts, layout['poses']):
        x0, y0, x1, y1 = laser.poly_bbox(laser.polygon(laser.place(prt, pose)[0]))
        print('%s: %.1f x %.1f mm, lower left corner at X %.1f, Y %.1f' % (prt['name'], x1 - x0, y1 - y0, x0, SHEET[1] - y1))
