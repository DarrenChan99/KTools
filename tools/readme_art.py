"""Pictures for README.md, made from KTools' own geometry code (core/), into design/readme/.

    python3 tools/readme_art.py patterns    # Lighten gallery SVGs, plain Python
    python3 tools/readme_art.py scenes      # 3D render; needs `pip install vtk` (not used by the add-in)
    python3 tools/readme_art.py banner      # banner-*.png from scene.png; needs Google Chrome on a Mac
"""
import base64, math, os, subprocess, sys, tempfile
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
sys.path.insert(0, ROOT)
from core import belt, fits, gear, lighten, pulley, standoff
from core.geom import fillet_polygon, segs_to_poly
OUT = os.path.join(ROOT, 'design', 'readme')
THICK = 3.175


def circle(x, y, r, n=72):
    return [(x + r * math.cos(math.tau * k / n), y + r * math.sin(math.tau * k / n)) for k in range(n)]


def open_loop(pts):
    return pts[:-1] if math.dist(pts[0], pts[-1]) < 1e-6 else pts


def lightened(w, h, holes, keys, mode, level='Default', corner=8):
    outer = fillet_polygon([(0, 0), (w, 0), (w, h), (0, h)], [corner] * 4)
    P = lighten.make_params(lighten.load_config(), 'Aluminum', level, THICK)
    res = lighten.run(outer, [[('C', (x, y), r)] for x, y, r in holes], P, mode, keys)
    loops = [open_loop(segs_to_poly(outer, .3))] + [circle(*c) for c in holes]
    return loops + [open_loop(segs_to_poly(p, .3)) for p in res['pockets']], res['stats']


# ---- Lighten gallery -------------------------------------------------------------------------------------------------

def patterns():
    from render import gear_plate
    w, h = 120, 80
    holes = [(60, 40, 11)] + [(x, y, 2.15) for x in (9, w - 9) for y in (9, h - 9)]
    for mode in [m for m in lighten.MODES if m != lighten.GEAR] + [lighten.GEAR]:
        if mode == lighten.GEAR:
            outer, inner, _ = gear_plate(1.0, 60, bolts=0)                # 'P' segments are plain points; Lighten accepts them
            P = lighten.make_params(lighten.load_config(), 'PLA (3D print)', 'Default', THICK)
            res = lighten.run(outer, inner, P, mode)
            loops = [open_loop(segs_to_poly(s, .1)) for s in [gear.outline(gear.params(1.0, 60))] + inner + res['pockets']]
            stats = res['stats']
        else:
            loops, stats = lightened(w, h, holes, [(60, 40)], mode)
        xs, ys = [p[0] for p in loops[0]], [p[1] for p in loops[0]]
        cx, cy = (min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2
        d = ' '.join('M' + 'L'.join('%.2f %.2f' % (p[0] - cx + 62, cy - p[1] + 42) for p in L) + 'Z' for L in loops)
        with open(os.path.join(OUT, 'pattern-%s.svg' % mode.lower().replace(' ', '-')), 'w') as f:
            f.write('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 124 84"><path fill="#2b8be0" fill-rule="evenodd" d="%s"/></svg>\n' % d)
        print('%-16s %2d pockets, %.0f%% removed' % (mode, stats['pockets'], stats['removed_pct']))


# ---- 3D scenes -------------------------------------------------------------------------------------------------------

def solid(slices):
    """Closed mesh through slices [(z, loops)]; every slice has the same loops and point counts."""
    import vtk
    pts, polys = vtk.vtkPoints(), vtk.vtkCellArray()
    base = [[pts.InsertNextPoint(x, y, z) for L in loops for x, y in L] for z, loops in slices]
    for a, b in zip(base, base[1:]):
        s = 0
        for L in slices[0][1]:
            n = len(L)
            for k in range(n):
                i, j = s + k, s + (k + 1) % n
                polys.InsertNextCell(4)
                for v in (a[i], a[j], b[j], b[i]):
                    polys.InsertCellPoint(v)
            s += n
    side = vtk.vtkPolyData(); side.SetPoints(pts); side.SetPolys(polys)
    both = vtk.vtkAppendPolyData(); both.AddInputData(side)
    for z, loops in (slices[0], slices[-1]):
        cp, lines = vtk.vtkPoints(), vtk.vtkCellArray()
        for L in loops:
            ids = [cp.InsertNextPoint(x, y, z) for x, y in L]
            lines.InsertNextCell(len(ids) + 1)
            for v in ids + ids[:1]:
                lines.InsertCellPoint(v)
        flat = vtk.vtkPolyData(); flat.SetPoints(cp); flat.SetLines(lines)
        tri = vtk.vtkContourTriangulator(); tri.SetInputData(flat); tri.Update(); both.AddInputData(tri.GetOutput())
    nm = vtk.vtkPolyDataNormals(); nm.SetInputConnection(both.GetOutputPort())
    nm.SetFeatureAngle(35); nm.SplittingOn(); nm.ConsistencyOn(); nm.AutoOrientNormalsOn(); nm.Update()
    return nm.GetOutput()


def prism(loops, z0, z1):
    return solid([(z0, loops), (z1, loops)])


def at(loop, x, y, a=0.0):
    c, s = math.cos(a), math.sin(a)
    return [(x + p[0] * c - p[1] * s, y + p[0] * s + p[1] * c) for p in loop]


def hexagon(x, y, af):
    return [(x + af / math.sqrt(3) * math.cos(math.pi / 3 * k), y + af / math.sqrt(3) * math.sin(math.pi / 3 * k)) for k in range(6)]


def herringbone(p, x, y, z, width, turn, hand):
    loop, tw, n = open_loop(segs_to_poly(gear.outline(p), .15)), math.radians(gear.twist(p, width / 2.0)), 12
    out = []
    for k in range(2 * n + 1):
        t = 1 - abs(k - n) / n                                   # 0 on both faces, 1 on the middle plane
        out.append((z + width * k / (2 * n), [at(loop, x, y, turn + hand * tw * t), hexagon(x, y, 8.2)]))
    return solid(out)


def drive_pulley(teeth, x, y, z, width):
    segs, info = pulley.outline('HTD 5mm', teeth)
    holes = [circle(x, y, 7)] + [circle(x + 11.31 * math.cos(a), y + 11.31 * math.sin(a), 2.15) for a in
                                 (math.pi / 4 + k * math.pi / 2 for k in range(4))]
    r0, r1 = pulley.flange_radii(info['od'], .5, 1.0, 55)
    rings = lambda r: [circle(x, y, r, 144)] + holes
    return [prism([at(open_loop(segs_to_poly(segs, .1)), x, y)] + holes, z, z + width),
            solid([(z - 1.5, rings(r1)), (z - 1, rings(r1)), (z, rings(r0))]),
            solid([(z + width, rings(r0)), (z + width + 1, rings(r1)), (z + width + 1.5, rings(r1))])]


def hardware(kind):
    return next(v for k, v in fits.load()['standoffs'].items() if k.startswith(kind))


def posts(where, z, length):
    p = hardware('1501')
    standoff.sku(p, length)                                      # raises if goBILDA does not sell this length
    r, c, b = p['od'] / 2, p['edge_chamfer'], p['bore'] / 2
    ring = lambda x, y, q: [circle(x, y, q), circle(x, y, b)]
    return [solid([(z, ring(x, y, r - c)), (z + c, ring(x, y, r)), (z + length - c, ring(x, y, r)), (z + length, ring(x, y, r - c))])
            for x, y in where]


BLUE, PALE, METAL, DARK = (.10, .40, .80), (.42, .68, .93), (.72, .75, .79), (.27, .33, .41)


def render(name, parts, size, view, up=(0, 0, 1), zoom=1.0):
    import vtk
    ren = vtk.vtkRenderer()
    for data, colour, metal in parts:
        m = vtk.vtkPolyDataMapper(); m.SetInputData(data); m.ScalarVisibilityOff()
        a = vtk.vtkActor(); a.SetMapper(m); q = a.GetProperty()
        q.SetColor(*colour); q.SetAmbient(.30); q.SetDiffuse(.72); q.SetSpecular(.35 if metal else .18); q.SetSpecularPower(28)
        ren.AddActor(a)
    ren.RemoveAllLights()
    for pos, power in (((-.5, -.6, 1.4), .85), ((1, -.8, .5), .35), ((0, 1, .4), .25)):
        l = vtk.vtkLight(); l.SetLightTypeToSceneLight(); l.SetPosition(*(1000 * v for v in pos)); l.SetIntensity(power); ren.AddLight(l)
    win = vtk.vtkRenderWindow(); win.SetOffScreenRendering(1); win.SetSize(*size); win.SetMultiSamples(0)
    win.SetAlphaBitPlanes(1); win.AddRenderer(ren)
    b = ren.ComputeVisiblePropBounds(); mid = [(b[k] + b[k + 1]) / 2 for k in (0, 2, 4)]
    cam = ren.GetActiveCamera(); cam.SetFocalPoint(*mid); cam.SetPosition(*(mid[k] + 700 * view[k] for k in range(3)))
    cam.SetViewUp(*up); cam.SetViewAngle(18); ren.ResetCamera(); cam.Zoom(zoom); ren.ResetCameraClippingRange()
    steps, ssao = vtk.vtkRenderStepsPass(), vtk.vtkSSAOPass()
    ssao.SetRadius(12); ssao.SetBias(.3); ssao.SetKernelSize(192); ssao.BlurOn(); ssao.SetDelegatePass(steps)
    aa = vtk.vtkSSAAPass(); aa.SetDelegatePass(ssao); ren.SetPass(aa)
    win.Render()
    g = vtk.vtkWindowToImageFilter(); g.SetInput(win); g.ReadFrontBufferOff()
    g.SetInputBufferTypeToRGBA()
    w = vtk.vtkPNGWriter(); w.SetFileName(os.path.join(OUT, name)); w.SetInputConnection(g.GetOutputPort()); w.Write()


def scenes():
    # Gearbox: pulley 16T > stock belt > pulley 36T, its shaft turns a 24T gear meshed with a 48T gear.
    t1, t2, tb = 16, 36, 90
    c2c = belt.fit_c2c('HTD 5mm', lambda c: belt.layout('2 Pulleys', False, c, t1, t2), tb, 60, 400)
    g1, g2 = gear.params(1.25, 24), gear.params(1.25, 48)
    A, B = (30.0, 52.0), (30.0 + c2c, 52.0)
    C = (B[0] + gear.centre_distance(1.25, 24, 48), 52.0)
    W, H = C[0] + 46, 104.0
    corners = [(x, y) for x in (9, W - 9) for y in (9, H - 9)]
    holes = [(*A, 7), (*B, 11), (*C, 11)] + [(x, y, 2.15) for x, y in corners + [(W / 2, 9), (W / 2, H - 9)]]
    plate, _ = lightened(W, H, holes, [A, B, C], 'Bearing anchors')
    parts = [(prism(plate, 0, THICK), METAL, True)]
    wheels = belt.layout('2 Pulleys', False, c2c, t1, t2)
    r = belt.build('HTD 5mm', wheels)
    ox, oy = A[0] - wheels[0][1], A[1] - wheels[0][2]
    z = THICK + 3
    move = lambda segs: at(open_loop(segs_to_poly(segs, .1)), ox, oy)
    parts.append((prism([move(r['back']), move(r['land'])], z + .5, z + 9.5), DARK, False))
    parts += [(prism([move(t)], z + .5, z + 9.5), DARK, False) for t in r['teeth']]
    for t, (x, y) in ((t1, A), (t2, B)):
        parts += [(d, BLUE, False) for d in drive_pulley(t, x, y, z, 10)]
    zg = z + 13.5
    parts.append((herringbone(g1, *B, zg, 12, 0, 1), PALE, False))
    parts.append((herringbone(g2, *C, zg, 12, math.radians(gear.mate_phase(48)), -1), BLUE, False))
    for (x, y), top in ((B, zg + 16), (C, zg + 16), (A, z + 15)):
        parts.append((prism([hexagon(x, y, 8)] if (x, y) != A else [circle(x, y, 4)], -4, top), METAL, True))
    parts += [(d, METAL, True) for d in posts(corners, THICK, 36)]
    render('scene.png', parts, (1700, 1000), (-.42, -1, .95), zoom=1.45)


# ---- Banner ----------------------------------------------------------------------------------------------------------

def banner():
    img = base64.b64encode(open(os.path.join(OUT, 'scene.png'), 'rb').read()).decode()
    for theme, bg, ink, soft in (('dark', '#12181f', '#f4f7fa', '#a9b7c6'), ('light', '#eef3f8', '#14202c', '#4b5b6b')):
        html = '''<style>*{margin:0}body{width:1280px;height:480px;background:%s;font-family:Inter,"Helvetica Neue",Arial,sans-serif;position:relative;overflow:hidden}
        h1{position:absolute;left:64px;top:126px;font-size:104px;letter-spacing:-4px;line-height:1;font-weight:700;color:%s}
        p{position:absolute;left:68px;top:250px;width:400px;font-size:29px;line-height:1.35;color:%s}
        img{position:absolute;right:-20px;top:0;height:480px}</style><h1>KTools</h1>
        <p>Robot parts for Autodesk Fusion, without the busywork.</p><img src="data:image/png;base64,%s">''' % (bg, ink, soft, img)
        with tempfile.TemporaryDirectory() as tmp:
            page = os.path.join(tmp, 'b.html')
            open(page, 'w').write(html)
            subprocess.run(['/Applications/Google Chrome.app/Contents/MacOS/Google Chrome', '--headless', '--disable-gpu', '--hide-scrollbars',
                            '--force-device-scale-factor=2', '--window-size=1280,480', '--screenshot=' + os.path.join(OUT, 'banner-%s.png' % theme),
                            'file://' + page], check=True, capture_output=True)


if __name__ == '__main__':
    os.makedirs(OUT, exist_ok=True)
    for step in sys.argv[1:] or ('patterns', 'scenes', 'banner'):
        {'patterns': patterns, 'scenes': scenes, 'banner': banner}[step]()
