"""Hover picture for Smooth, from the tool's own result: python3 design/art-src/smooth_toolclip.py (needs cadquery-ocp)."""
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, 'tools'))
import check_smooth as check  # noqa: E402
import smooth_pictures as pictures  # noqa: E402
from occ_fusion import Body, cut, prism, rod  # noqa: E402
from PIL import Image, ImageDraw  # noqa: E402

outline = [(0, 0), (18, 0), (18, 30), (62, 30), (62, 48), (0, 48)]
part = Body('Bracket', cut(prism(outline, 0, 9), *[rod(x, y, 2.6, -1, 12) for x, y in ((9, 9), (9, 39), (53, 39))]))
before = Body('Before', part.shape)
check.run('Hover picture', [part], level='Competition', outside_r=0.5)

W, H = 600, 400
sheet = Image.new('RGB', (W, H))
d = ImageDraw.Draw(sheet)
for y in range(H):
    k = y / H
    d.line([(0, y), (W, y)], fill=tuple(int(a + (b - a) * k) for a, b in zip((237, 242, 250), (216, 225, 237))))
for body, old, x, y in ((before, None, 8, 2), (part, before, 266, 164)):
    im = pictures.picture(body, 330, 234, old)
    sheet.paste(im, (x, y), im)
arrow = Image.new('L', (W * 4, H * 4))
ImageDraw.Draw(arrow).polygon([(x * 4, y * 4) for x, y in ((196, 249), (218, 249), (218, 238), (238, 255), (218, 272), (218, 261), (196, 261))], fill=255)
sheet.paste('#2b8ee0', (0, 0), arrow.resize((W, H), Image.LANCZOS))
out = os.path.join(ROOT, 'resources', 'smooth')
sheet.save(os.path.join(out, 'toolclip@2x.png'), optimize=True)
sheet.resize((W // 2, H // 2), Image.LANCZOS).save(os.path.join(out, 'toolclip.png'), optimize=True)
