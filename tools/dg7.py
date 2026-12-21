"""Draws DG7, the Standoff diagram in design/SETTINGS.md, in the style of the other DG pictures.

    python3 tools/dg7.py      # writes the SVGs in design/art-src and the PNGs in design/img (needs Chrome on a Mac,
                              # and internet for the Inter font)
"""
import os, subprocess, tempfile
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
NAVY, GREY, BLUE, PALE, STEEL, GUIDE = '#263b50', '#4d5965', '#1a62a0', '#94d0f6', '#dfe4e9', '#7890a6'
out = []


def rect(x, y, w, h, fill, line='none', sw=1, r=0):
    out.append('<rect x="%g" y="%g" width="%g" height="%g" rx="%g" fill="%s" stroke="%s" stroke-width="%g"/>' % (x, y, w, h, r, fill, line, sw))


def path(d, line=GREY, sw=1.2, fill='none', dash=''):
    out.append('<path d="%s" fill="%s" stroke="%s" stroke-width="%g" stroke-linejoin="round" stroke-linecap="round"%s/>' % (
        d, fill, line, sw, ' stroke-dasharray="%s"' % dash if dash else ''))


def text(x, y, s, size=15, fill=GREY, anchor='middle'):
    out.append('<text x="%g" y="%g" font-family="Inter, sans-serif" font-size="%g" fill="%s" text-anchor="%s" font-weight="700">%s</text>' % (x, y, size, fill, anchor, s))


def dim(x0, x1, y, s, colour=GREY, below=False):
    path('M%g %gL%g %g' % (x0, y, x1, y), colour)
    path('M%g %gl7 -3v6Z M%g %gl-7 -3v6Z' % (x0, y, x1, y), 'none', 0, colour)
    text((x0 + x1) / 2, y + (17 if below else -7), s, 15, colour)


def leader(pts, s, anchor):
    path('M' + 'L'.join('%g %g' % p for p in pts), GREY, 1.3)
    out.append('<circle cx="%g" cy="%g" r="3" fill="%s"/>' % (*pts[0], BLUE))
    text(pts[-1][0] + (6 if anchor == 'start' else -6), pts[-1][1] + 5, s, 15, GREY, anchor)


def guide(x, y0, y1):
    path('M%g %gL%g %g' % (x, y0, x, y1), GUIDE, 1, dash='5 4')


def plate(x, w, cy, h, hole):
    for y in (cy - h / 2, cy + hole / 2):
        rect(x, y, w, (h - hole) / 2, STEEL, GREY)
    for y in (cy - hole / 2, cy + hole / 2):
        path('M%g %gL%g %g' % (x, y, x + w, y), GREY, 1)


def standoff(x, mm, s, cy):
    """goBILDA 1501 cut in half: 5.95 mm round, 3.3 mm bore 10.1 mm deep in each end, 8 mm of thread."""
    n, od, b, deep, tip = mm * s, 5.95 * s, 3.3 * s, 10.1 * s, .99 * s
    rect(x, cy - od / 2, n, od, PALE, BLUE, 1.8, 1)
    for x0, d in ((x, 1), (x + n, -1)):
        path('M%g %gH%gL%g %gL%g %gH%g' % (x0, cy - b / 2, x0 + d * deep, x0 + d * (deep + tip), cy, x0 + d * deep, cy + b / 2, x0), BLUE, 1.4, '#ffffff')
        for k in range(1, 12):
            t = x0 + d * k * .7 * s
            path('M%g %gL%g %g' % (t - .15 * s, cy - b / 2, t + .15 * s, cy + b / 2), '#9fb3c4', 1.2)


def draw():
    rect(0, 0, 900, 600, '#f2f5f8')
    rect(26, 24, 56, 32, BLUE, r=6); text(54, 46, 'DG7', 16, '#ffffff')
    text(98, 49, 'Standoff', 27, NAVY, 'start'); text(872, 46, '1501   /   1106', 15, GREY, 'end')
    for x, y, w, h, s in ((24, 80, 852, 228, 'Between two plates'), (24, 322, 530, 253, 'Allow two parts'), (566, 322, 310, 253, 'Part')):
        rect(x, y, w, h, '#ffffff', '#d5dfe8', 1, 12); text(x + 17, y + 29, s, 17, NAVY, 'start')
    text(850, 109, 'longest part that fits the gap', 17, BLUE, 'end')

    s, cy, a = 14.4, 212, 218                              # px per mm, centre line, face of the plate you pick
    e, b, t = a + 30 * s, a + 31.5 * s, 3.175 * s
    plate(a - t, t, cy, 118, 4.5 * s); plate(b, t, cy, 118, 4.5 * s); standoff(a, 30, s, cy)
    guide(a, 138, cy - 59); guide(b, 138, cy - 59); guide(a, cy + 59, 284); guide(e, cy + 43, 284)
    dim(a, b, 138, 'gap 31.5 mm'); dim(a, e, 284, '1501-0006-0300, 30 mm long', below=True)
    dim(a, a + 8 * s, 164, '8 mm thread', BLUE); dim(e - 8 * s, e, 164, '8 mm thread', BLUE)
    leader([(a - t / 2, 168), (a - 50, 146), (a - 62, 146)], 'Plate you pick', 'end')
    leader([(a, 248), (a - 50, 286), (a - 62, 286)], 'Rigid joint', 'end')
    leader([(b + t / 2, 168), (b + 50, 146), (b + 62, 146)], 'Facing plate', 'start')
    leader([((e + b) / 2, 252), (b + 50, 286), (b + 62, 286)], '1.5 mm left over', 'start')

    s, cy, a = 6.4, 450, 97                                # two parts end to end
    m, e, t = a + 30 * s, a + 60 * s, 3.175 * s
    plate(a - t, t, cy, 84, 4.5 * s); plate(e, t, cy, 84, 4.5 * s); standoff(a, 30, s, cy); standoff(m, 30, s, cy)
    rect(m - 40, cy - 3.3 * s / 2, 80, 3.3 * s, '#4b5a6b', GREY, 1, 2)
    for k in range(10):
        path('M%g %gl3 %g' % (m - 37 + k * 8, cy - 3.3 * s / 2 + 1, 3.3 * s - 2), '#bcc5ce', 1.2)
    leader([(m, cy - 5), (m + 30, 392), (m + 62, 392)], 'M4 set screw (you add it)', 'start')
    for x in (a, m, e):
        guide(x, cy + 21, 518)
    dim(a, m, 518, '30 mm', BLUE, True); dim(m, e, 518, '30 mm', BLUE, True)

    s, cy = 11.5, 440                                      # the two stock shapes, end view
    out.append('<circle cx="648" cy="%g" r="%g" fill="%s" stroke="%s" stroke-width="1.6"/>' % (cy, 5.95 / 2 * s, PALE, BLUE))
    rect(798 - 4 * s, cy - 4 * s, 8 * s, 8 * s, STEEL, GREY, 1.6, 2)
    for x in (648, 798):
        out.append('<circle cx="%g" cy="%g" r="%g" fill="#ffffff" stroke="%s" stroke-width="1.3"/>' % (x, cy, 1.65 * s, GREY))
    text(648, 521, '1501'); text(648, 542, 'Ø6 mm', 15, BLUE)
    text(798, 521, '1106'); text(798, 542, '8 mm', 15, BLUE)
    return ''.join(out)


def main():
    body = draw()
    svg = lambda k: '<svg xmlns="http://www.w3.org/2000/svg" width="%d" height="%d" viewBox="0 0 900 600">%s</svg>' % (900 * k, 600 * k, body)
    for k, tail in ((1, ''), (2, '@2x')):
        with open(os.path.join(ROOT, 'design', 'art-src', 'docs', 'img', 'dg7%s.svg' % tail), 'w') as f:
            f.write(svg(k))
        with tempfile.TemporaryDirectory() as tmp:
            page = os.path.join(tmp, 'p.html')
            with open(page, 'w') as f:
                f.write('<meta charset="utf8"><link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Inter:wght@700&display=block">'
                        '<style>*{margin:0}svg{display:block}</style>' + svg(1))
            subprocess.run(['/Applications/Google Chrome.app/Contents/MacOS/Google Chrome', '--headless', '--disable-gpu', '--hide-scrollbars',
                            '--virtual-time-budget=5000', '--force-device-scale-factor=%d' % k, '--window-size=900,600',
                            '--screenshot=' + os.path.join(ROOT, 'design', 'img', 'dg7%s.png' % tail), 'file://' + page], check=True, capture_output=True)


if __name__ == '__main__':
    main()
