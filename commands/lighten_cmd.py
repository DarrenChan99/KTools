"""KTools Lighten: click a flat part, pick material, level and style, get filleted pockets."""
import math
import os
from ..core import savings
import adsk.core
import adsk.fusion
from . import common, icon
from .common import MM, vreal, add_dd, add_len, dd_value

from ..core import lighten  # noqa: E402

ADD, FILL = 'Lighten', 'Delighten'
POCKETING = ('material', 'level', 'mode', 'output', 'depth', 'keys', 'g_tune')     # inputs that only matter when adding pockets
OUTPUTS = ['Sketch + through cut', 'Sketch + depth cut', 'Sketch only']
TUNABLE = (('web', 'Rib width'), ('ring', 'Ring around holes'), ('margin', 'Border width'), ('r', 'Corner radius'))


def _native(ent):
    try:
        return ent.nativeObject or ent
    except Exception:
        return ent


def _plate_face(body):
    """Largest flat face of the body."""
    best = None
    for f in body.faces:
        if f.geometry.surfaceType == adsk.core.SurfaceTypes.PlaneSurfaceType:
            if best is None or f.area > best.area:
                best = f
    return best


def _normal(face):
    ok, n = face.evaluator.getNormalAtPoint(face.pointOnFace)
    return n


def _height(p, face, n):
    """How far point p is above the plane of a flat face with normal n. Negative is into the part."""
    o = face.pointOnFace
    return (p.x - o.x) * n.x + (p.y - o.y) * n.y + (p.z - o.z) * n.z


def _facing(body, point=None, view=None):
    """The flat face the user means when they pick a whole body: the one under the click, else the one they are looking at.
    The largest face alone is often the hidden back: every face of a plain plate ties, and pockets make the front smaller.
    body, point and view (part towards the camera) must be in the same space."""
    best = _plate_face(body)
    if not best:
        return None
    flats = [f for f in body.faces if f.geometry.surfaceType == adsk.core.SurfaceTypes.PlaneSurfaceType]
    main = _normal(best)

    def largest(n):
        return max((f for f in flats if _normal(f).dotProduct(n) > 0.999), key=lambda f: f.area)
    if point:
        for f in flats:
            n = _normal(f)
            if abs(_height(point, f, n)) > 1e-3:
                continue
            ok, uv = f.evaluator.getParameterAtPoint(point)
            if not ok or not f.evaluator.isParameterOnFace(uv):
                continue
            if f.area >= best.area / 4:
                return f
            if abs(n.dotProduct(main)) > 0.999:      # the floor of a pocket: use the side it opens to
                return largest(n)
            break                                    # the thin edge of a plate
    if view:
        towards = [f for f in flats if f.area >= best.area / 4 and abs(_normal(f).dotProduct(main)) > 0.999 and _normal(f).dotProduct(view) > 0]
        if towards:
            return max(towards, key=lambda f: f.area)
    return best


def picked_face(selection):
    """(body, face) of a picked body or flat face, in the space of the body's own component."""
    ent = selection.entity
    occ = getattr(ent, 'assemblyContext', None)
    if occ and occ.isReferencedComponent:
        raise ValueError('This part comes from a linked file. Open that file and change it there.')
    face = adsk.fusion.BRepFace.cast(ent)
    if face:
        face = _native(face)
        return face.body, face
    body = adsk.fusion.BRepBody.cast(ent)
    if not body:
        return None, None
    try:
        point = selection.point
    except Exception:
        point = None
    try:
        cam = common.app().activeViewport.camera
        view = cam.target.vectorTo(cam.eye)
    except Exception:
        view = None
    try:
        face = _facing(body, point, view)
    except Exception as exc:
        common.support.record('KTools', 'Pick', 'Could not tell which side was clicked. Click the face itself.', str(exc))
        face = _plate_face(body)
    return _native(body), (_native(face) if face else None)


def _reach(body, face, points):
    """How deep a through cut must go, in cm: out of this wall at every point, but not into the next wall of a tube or channel.
    None if Fusion cannot say. points: on the face, in component space."""
    n = _normal(face)
    down = adsk.core.Vector3D.create(-n.x, -n.y, -n.z)
    skin = 1e-3                                  # start just inside, so the face itself is not a hit
    exits, entries = [], []
    for p in points:
        at = adsk.core.ObjectCollection.create()
        start = adsk.core.Point3D.create(p.x - n.x * skin, p.y - n.y * skin, p.z - n.z * skin)
        hits = body.parentComponent.findBRepUsingRay(start, down, adsk.fusion.BRepEntityTypes.BRepFaceEntityType, -1.0, False, at)
        ways = set()
        for i in range(hits.count if hits else 0):
            f = adsk.fusion.BRepFace.cast(hits.item(i))
            d = -_height(at.item(i), face, n)
            if f and _native(f.body) == body and d > skin:
                ways.add(round(d, 4))
        ways = sorted(ways)
        if ways:
            exits.append(ways[0])
            entries += ways[1:]
    if not exits:
        return None
    far = max(exits)
    return far + min([0.1] + [(d - far) / 2 for d in entries if d > far + 1e-3])


def _thickness(body, face):
    """Distance from the face through the material to the other side: the nearest large flat face behind it that looks away."""
    n = _normal(face)
    behind = []
    for f in body.faces:
        if f == face or f.geometry.surfaceType != adsk.core.SurfaceTypes.PlaneSurfaceType:
            continue
        m = _normal(f)
        if m.dotProduct(n) > -0.999:
            continue
        d = -_height(f.pointOnFace, face, n)
        if d > 1e-6:
            behind.append((d, f.area))
    if not behind:
        return None
    big = max(a for _, a in behind)
    return min(d for d, a in behind if a >= big / 2) / MM         # a tube has the inside of this wall and the far wall


def _curve_edge(geom, ev, to2d):
    """A Fusion curve -> one KTools edge in sketch millimetres."""
    ok, t0, t1 = ev.getParameterExtents()
    pt = lambda t: to2d(ev.getPointAtParameter(t)[1])
    cls = geom.objectType
    if cls == adsk.core.Line3D.classType():
        return ('L', pt(t0), pt(t1))
    if cls == adsk.core.Circle3D.classType():
        return ('C', to2d(geom.center), geom.radius / MM)
    if cls == adsk.core.Arc3D.classType():
        return ('A', pt(t0), pt((t0 + t1) / 2.0), pt(t1))
    ok, pts = ev.getStrokes(t0, t1, 0.002)
    return ('P', [to2d(p) for p in pts])


def _along(segs):
    """About ten points on a pocket outline."""
    pts = []
    for s in segs:
        pts += [s[1]] if isinstance(s[1][0], (int, float)) else s[1]
    return pts[::max(1, len(pts) // 10)]


def _rank_face(face):
    # Read the BRep directly. Selection changes must not create sketches.
    n = _normal(face)
    origin = face.pointOnFace
    angle = math.atan2(n.y,n.x)
    c,s = math.cos(angle),math.sin(angle)
    def project(pt):
        x,y,z = pt.x-origin.x,pt.y-origin.y,pt.z-origin.z
        return ((-s*x+c*y)/MM, (-n.z*(c*x+s*y)+math.hypot(n.x,n.y)*z)/MM)
    outer,inner=[],[]
    for loop in face.loops:
        edges=lighten.order_loop([_curve_edge(e.geometry,e.evaluator,project) for e in loop.edges])
        if loop.isOuter:
            outer=edges
        else:
            inner.append(edges)
    if not outer:
        raise ValueError('Select a face with a closed outline.')
    return lighten.ranked_modes(lighten.Domain(outer,inner))


SPACED = {'Voronoi': 0.6, 'Honeycomb': 0.32}      # styles whose Spacing scales one cell: cell size / material span

class LightenCommand(common.Command):
    ID, NAME, ICON = 'KToolsLighten', 'Lighten', 'lighten'
    TIP = 'Pocket a flat part automatically around its holes, tuned to your material and strength level. Delighten makes a pocketed plate solid again.'

    DELAY = .30
    EDITABLE = True
    solved = None             # (settings, pockets) of the last layout

    def waiting(self, inputs):
        self.note(inputs, 'Waiting for you to finish editing…')

    def _styles(self, inputs, styles, selected):
        items = inputs.itemById('mode').listItems
        items.clear()
        for style in styles:
            order = lighten.MODES + [lighten.GEAR]          # folder number = place in this list (5 = Gear spokes)
            folder = os.path.join(common.ROOT,'resources','patterns',str(order.index(style) if style in order else 0))
            items.add(style,style==selected,folder)

    def _filling(self, inputs):
        return not self.part and dd_value(inputs.itemById('action')) == FILL

    def build(self, command, inputs):
        from . import delighten                 # it uses the face helpers above
        self.cfg = lighten.load_config()
        d = self.cfg['defaults']
        tip = common.tip
        action = add_dd(inputs, 'action', 'Action', [ADD, FILL], ADD, icons='action')
        try:
            action.toolClipFilename = os.path.join(common.ROOT, 'resources', 'options', 'action', 'delighten.png')
        except Exception:
            pass
        sel = inputs.addSelectionInput('part', 'Part', 'Click the flat side of a plate')
        sel.addSelectionFilter('SolidBodies')
        sel.addSelectionFilter('PlanarFaces')
        sel.setSelectionLimits(1, 1)
        tip(add_dd(inputs, 'material', 'Material', [m['name'] for m in self.cfg['materials']], d['material']),
            'Filled in from the body material. Sets minimum rib, ring and border sizes.')
        tip(add_dd(inputs, 'level', 'Strength', lighten.LEVELS, d['level'], icons='strength'),
            'Higher levels keep more material around holes and between pockets.')
        inputs.addDropDownCommandInput('mode', 'Style', adsk.core.DropDownStyles.LabeledIconDropDownStyle)
        self._styles(inputs,lighten.MODES,d['mode'])
        tip(add_dd(inputs, 'output', 'Result', OUTPUTS, OUTPUTS[2], icons='result'), 'Sketch only lets you check the pockets before cutting.')
        add_len(inputs, 'depth', 'Pocket depth', 1.5)
        keys = inputs.addSelectionInput('keys', 'Key holes', 'Optional: bearing, shaft or main mounting holes')
        keys.addSelectionFilter('CylindricalFaces')
        keys.addSelectionFilter('CircularEdges')
        keys.setSelectionLimits(0, 0)
        tip(keys, 'Optional. Key holes get a thicker ring and direct ribs to other holes.')
        delighten.inputs_for(inputs)
        g = inputs.addGroupCommandInput('g_tune', 'Fine tune')
        g.isExpanded = False
        add_len(g.children, 'span', 'Pattern spacing', 42)
        g.children.addValueInput('angle', 'Pattern angle', 'deg', adsk.core.ValueInput.createByString('0 deg'))
        g.children.addIntegerSpinnerCommandInput('seed', 'Variation', 0, 999, 1, 0)
        for id_, name in TUNABLE:
            add_len(g.children, id_, name, 3.0)
        tip(add_len(g.children, 'min_width', 'Extra cutter clearance', 1.5), 'Added to the narrowest pocket width your cutter can reach.')
        g.children.addIntegerSpinnerCommandInput('min_area', 'Smallest pocket (mm², 0 = auto)', 0, 100000, 1, 0)
        g.children.addIntegerSpinnerCommandInput('key_extra', 'Key rib width (%)', 100, 300, 5, 135)
        g.children.addIntegerSpinnerCommandInput('key_ring', 'Key ring width (%)', 100, 300, 5, 150)
        g.children.addStringValueInput('rho', 'Density (g/cm³)', '2.70')
        common.add_footer(inputs, 'Choose a flat face. Start with Sketch only to check the pockets before cutting.', 3)
        self.thickness = None
        self._defaults(inputs)
        self.changed(inputs, None)

    def reopen(self, inputs):
        extra = self.part.extra
        self.thickness, self.body_rho = extra['thickness'], extra['rho']
        self._sorting = True
        try:
            self._styles(inputs, extra['styles'], self.part.inputs['mode'])
        finally:
            self._sorting = False
        for k in ('part', 'keys'):               # an edit keeps the face and key holes it was made with
            inputs.itemById(k).setSelectionLimits(0, 0)
            inputs.itemById(k).isVisible = False
        inputs.itemById('action').isVisible = False
        super().reopen(inputs)
        self.note(inputs, 'Change any setting. The pockets are laid out again on the same face when you press OK.')

    def _saved_face(self):
        """The face the pockets were cut in. Roll the timeline to before the cut first."""
        found = common.design().findEntityByToken(self.part.extra['face'])
        face = adsk.fusion.BRepFace.cast(found[0]) if found else None
        if not face:
            raise ValueError('The face these pockets were cut in has changed too much. Delete the Lighten icon and run Lighten again.')
        return _native(face)

    def _target(self, inputs):
        sel = inputs.itemById('part')
        if sel.selectionCount < 1:
            return None, None
        return picked_face(sel.selection(0))

    def _defaults(self, inputs):
        P = lighten.make_params(self.cfg, dd_value(inputs.itemById('material')), dd_value(inputs.itemById('level')), self.thickness)
        tune = inputs.itemById('g_tune').children
        for id_, _ in TUNABLE:
            tune.itemById(id_).value = getattr(P, id_) * MM

        mode = dd_value(inputs.itemById('mode'))
        value = P.span_base * P.cell_scale * SPACED[mode] if mode in SPACED else P.span
        tune.itemById('span').value = value * MM
        tune.itemById('key_extra').value = round(P.key_web*100)
        tune.itemById('key_ring').value = round(P.key_ring*100)

    def _issue(self, inputs):
        tune = inputs.itemById('g_tune').children
        material = dd_value(inputs.itemById('material'))
        floor = lighten.make_params(self.cfg, material, 'Default', self.thickness)
        for name, label in TUNABLE:
            minimum = getattr(floor, name)
            if tune.itemById(name).value / MM < minimum - 1e-6:
                return '%s must be at least %.2f mm for this material. Change it under Fine tune.' % (label, minimum)
        if tune.itemById('min_width').value < 0:
            return 'Extra cutter clearance cannot be negative.'
        spacing = tune.itemById('span').value / MM
        if spacing < max(2 * tune.itemById('r').value / MM, tune.itemById('web').value / MM):
            return 'Set spacing at least as wide as the larger of the rib and cutter.'
        if self.part and dd_value(inputs.itemById('output')) == OUTPUTS[2]:
            return 'Choose a cut. Sketch only is for new pockets.'
        if dd_value(inputs.itemById('output')) == OUTPUTS[1]:
            depth=inputs.itemById('depth').value / MM
            if depth <= 0 or (self.thickness and depth>=self.thickness):
                return 'Choose a positive depth below the thickness or select a through cut.'
        return ''


    def changed(self, inputs, ci):
        if getattr(self,'_sorting',False):
            return
        cid = ci.id if ci else ''
        if cid=='info':
            return
        fill = self._filling(inputs)
        if cid == 'action':
            for k in POCKETING:
                inputs.itemById(k).isVisible = not fill
            self.note(inputs, 'Click a plate with pockets.' if fill else 'Choose a flat face. Start with Sketch only to check the pockets before cutting.')
            if not fill and inputs.itemById('part').selectionCount:
                cid = 'part'                     # it may have been picked while filling: read it for pocketing
        for k in ('keep', 'fill'):
            inputs.itemById(k).isVisible = fill
        if fill:
            if cid in ('action', 'part', 'keep', 'fill'):
                body, face = self._target(inputs)
                if body:
                    from . import delighten
                    self.note(inputs, delighten.found(*delighten.read(inputs, body, face)))
                elif cid != 'action':
                    self.note(inputs, 'Click a plate with pockets.')
            return
        extra = ''
        if cid == 'part':
            body, face = self._target(inputs)
            self.thickness = None
            self.body_rho = None
            try:
                choices = _rank_face(face) if face else lighten.MODES
            except Exception as exc:
                common.support.record(self.NAME,'Style order','Could not rank this outline. Check the style before cutting.',str(exc))
                choices = lighten.MODES
            self._sorting = True
            try:
                self._styles(inputs,choices,choices[0])
            finally:
                self._sorting = False
            if body and face:
                self.thickness = _thickness(body, face)
                try:
                    fusion_name = body.material.name
                    guess = lighten.guess_material(self.cfg, fusion_name)
                    for it in inputs.itemById('material').listItems:
                        it.isSelected = it.name == guess
                    if lighten.match_material(self.cfg, fusion_name) is None:
                        extra = '<br>%s is not in the material list, so sizes use %s. Pick the closest material.' % (fusion_name, guess)
                except Exception as exc:
                    common.support.record(self.NAME,'Material','The material was not recognized. Check the material list.',str(exc))
                try:   # the weight saving uses the part's real density from Fusion (g/cm³)
                    pp = body.physicalProperties
                    self.body_rho = pp.mass * 1000.0 / pp.volume if pp.volume > 0 and pp.mass > 0 else None
                except Exception:
                    self.body_rho = None
                t = ('%.2f mm thick' % self.thickness) if self.thickness else 'thickness not detected'
                if choices == [lighten.GEAR]:
                    self.note(inputs, 'Gear found: %s. Gears are pocketed with four wide beams between a solid rim and the hub.' % t)
                else:
                    self.note(inputs, 'Part found: %s. Settings below are filled in for the material and level.' % t)
                if self.thickness:
                    inputs.itemById('depth').value = self.thickness * MM / 2.0
            elif body:
                self.note(inputs, 'This part has no flat face to pocket.')
        if cid in ('part', 'material', 'level'):
            self._defaults(inputs)
        mode = dd_value(inputs.itemById('mode'))
        tune = inputs.itemById('g_tune').children
        if cid in ('','part','material'):
            material = dd_value(inputs.itemById('material'))
            row = next(m for m in self.cfg['materials'] if m['name']==material)
            rho = getattr(self, 'body_rho', None) if cid == 'part' else None
            tune.itemById('rho').value = ('%.2f' % rho) if rho else str(row.get('density_g_cm3',''))
        if cid == 'mode':
            preset = lighten.make_params(self.cfg, dd_value(inputs.itemById('material')), dd_value(inputs.itemById('level')), self.thickness)
            tune.itemById('span').value = (preset.span_base*preset.cell_scale*SPACED[mode] if mode in SPACED else preset.span)*MM
        tune.itemById('span').isVisible = mode != lighten.GEAR
        tune.itemById('angle').isVisible = mode == 'Honeycomb'
        tune.itemById('seed').isVisible = mode == 'Voronoi'
        for name in ('key_extra','key_ring'):
            tune.itemById(name).isVisible = bool(self.part.extra['keys'] if self.part else inputs.itemById('keys').selectionCount)
        if cid and cid != 'info':
            hint = {'Honeycomb':'Spacing sets the hexagon side length. Angle rotates the grid.',
                    'Voronoi':'Spacing sets cell size. Variation 0 selects a layout automatically.',
                    'Truss':'Long arms receive cross braces between the side rails.',
                    'Staggered':'Try 40 or 42 mm spacing on an aluminum arm.',
                    'Bearing anchors':'Large holes receive short supports to nearby walls.',
                    lighten.GEAR:'Gear spokes: four wide beams from the hub to a solid rim.'}[mode]
            if cid=='part' and body and face:
                if choices != [lighten.GEAR]:
                    hint = ('Truss is hidden for L-arms. ' if 'Truss' not in choices else 'Styles are ordered by shape. ') + hint
                hint = t + '<br>' + hint + extra
            if cid!='part' or (body and face):
                self.note(inputs,self._issue(inputs) or hint)
        inputs.itemById('depth').isVisible = dd_value(inputs.itemById('output')) == OUTPUTS[1]


    def valid(self, inputs):
        if self._filling(inputs):
            return inputs.itemById('part').selectionCount == 1
        return bool(self.part or inputs.itemById('part').selectionCount == 1) and not self._issue(inputs)

    def execute(self, inputs, preview):
        if self._filling(inputs):
            from . import delighten
            delighten.run(self, inputs, *self._target(inputs), preview)
            return
        indicator = None
        if preview:
            self.note(inputs,'Preparing the pocket preview…')
            try:
                indicator = common.ui().progressBar
                indicator.showBusy('KTools · Preparing the preview', False)
            except Exception:
                indicator = None
        try:
            self._generate(inputs,preview,indicator)
        finally:
            if indicator:
                try:
                    indicator.hide()
                except Exception as exc:
                    common.support.record(self.NAME,'Preview','Could not hide the progress bar.',str(exc))

    def _generate(self, inputs, preview, indicator):
        steps = None
        if self.part:
            if preview:
                self.part.before()
            else:
                steps = icon.Steps(self.part.comp, self.part)
                steps.at('Pockets')
            face = self._saved_face()
            body = face.body
        else:
            body, face = self._target(inputs)
        if not body or not face:
            raise ValueError('Pick a flat part, or the flat face you want pocketed.')
        # Read and check every pick before the model changes: Fusion can drop the dialog's selections
        # once the sketch below exists (1.4.0 failed on OK with "Select a flat part").
        if not self.valid(inputs):
            raise ValueError(self._issue(inputs) or 'Select a flat part.')
        key_centres = []
        ks = inputs.itemById('keys')
        if self.part:
            key_centres = [adsk.core.Point3D.create(*q) for q in self.part.extra['keys']]
        for i in range(0 if self.part else ks.selectionCount):
            g = _native(ks.selection(i).entity).geometry
            c = getattr(g, 'center', None) or getattr(g, 'origin', None)
            if not c:
                raise ValueError('A key hole could not be read. Select its circular edge on this part instead.')
            key_centres.append(c)
        mode = dd_value(inputs.itemById('mode'))
        comp = body.parentComponent
        extra = self.part.extra if self.part else None if preview else dict(
            face=face.entityToken, keys=[[c.x, c.y, c.z] for c in key_centres], thickness=self.thickness,
            rho=getattr(self, 'body_rho', None), styles=[it.name for it in inputs.itemById('mode').listItems])
        # Never cut all profiles from a sketch that also projects the source face.
        sk = comp.sketches.addWithoutEdges(face)
        if not steps:
            sk.name = 'Pockets sketch'

        def to2d(p):
            q = sk.modelToSketchSpace(p)
            return q.x / MM, q.y / MM
        # The outline must lie on the sketch. If it does not, the pockets would land beside or behind the part.
        off = abs(sk.modelToSketchSpace(face.pointOnFace).z)
        if off > 1e-3:
            raise ValueError('Fusion placed the sketch %.2f mm away from this face. Click the face itself, not the whole part, and try again.' % (off / MM))

        outer, inner = None, []
        for lp in face.loops:
            edges = [_curve_edge(e.geometry, e.evaluator, to2d) for e in lp.edges]
            if lp.isOuter:
                outer = edges
            else:
                inner.append(edges)
        if not outer:
            raise ValueError('Could not read the outline of this face.')

        key_pts = [to2d(c) for c in key_centres]
        P = lighten.make_params(self.cfg, dd_value(inputs.itemById('material')), dd_value(inputs.itemById('level')),
                                self.thickness, int(inputs.itemById('g_tune').children.itemById('seed').value) if mode == 'Voronoi' else 0)
        tune = inputs.itemById('g_tune').children
        for id_, _ in TUNABLE:
            setattr(P, id_, tune.itemById(id_).value / MM)
        spacing = tune.itemById('span').value / MM
        if mode in SPACED:
            P.cell_scale = spacing / (P.span_base*SPACED[mode])
        else:
            P.span = spacing
        P.min_width = tune.itemById('min_width').value / MM
        P.key_web = tune.itemById('key_extra').value / 100
        P.key_ring = tune.itemById('key_ring').value / 100
        P.min_pocket = tune.itemById('min_area').value or None
        P.angle = math.degrees(tune.itemById('angle').value) if mode == 'Honeycomb' else 0

        # No progress dialog or adsk.doEvents() here: this runs inside Fusion's execute event, and letting
        # Fusion process events mid-command is the suspect for the crash on OK (test report 2026-12-21).
        # The pocket layout takes well under a second.
        def say(msg):
            if indicator:
                try:
                    indicator.message = 'KTools · ' + msg
                except Exception:
                    pass
            if preview:
                self.note(inputs,msg+'…')
        # The same part and settings always give the same pockets, so OK after a preview reuses them.
        key = (outer, inner, dict(vars(P)), mode, key_pts)
        if self.solved is None or self.solved[0] != key:
            self.solved = key, lighten.run(outer, inner, P, mode, key_pts, say)
        res = self.solved[1]

        if not res['pockets']:
            common.support.record(self.NAME, mode, 'No usable pockets found. Try Voronoi on Default.', str(res['stats']))
            raise ValueError('No usable pockets were found. Try Voronoi with Default settings or increase the pattern spacing. If the part already has pockets, set Action to Delighten first.')
        if res['stats']['key_holes'] < len({tuple(round(v,3) for v in p) for p in key_pts}):
            raise ValueError('A key hole is outside this face. Choose circular hole edges on the same part.')
        if res['warnings']:
            common.support.record(self.NAME, mode, ' '.join(res['warnings']), str(res['stats']))
        say('Drawing pocket outlines')
        common.draw_loops(sk, res['pockets'])
        st = res['stats']
        out = dd_value(inputs.itemById('output'))
        depth = inputs.itemById('depth').value/MM if out==OUTPUTS[1] else None
        rho = savings.density(tune.itemById('rho').value)
        text = savings.summary(st,self.thickness,depth,rho,out==OUTPUTS[2])
        if 'round' in st:
            rd = st['round']
            text += '<br>%s: %.1f mm solid rim under the %s, hub %.1f mm round the bore.' % (
                'Gear (%d teeth)' % rd['teeth'] if rd['teeth'] else 'Round part', rd['rim'],
                'teeth' if rd['teeth'] else 'edge', rd['hub'])
        if 'alternate' in st:
            text += '<br>Adjusted the pattern to fit the outline.'
        if res['warnings']:
            text += '<br><b>Note:</b> ' + ' '.join(res['warnings'])
        if preview and out != OUTPUTS[2]:
            text += '<br>Preview shows outlines; OK cuts them.'
        self.note(inputs, text)
        if out == OUTPUTS[1] and self.thickness and inputs.itemById('depth').value / MM >= self.thickness:
            raise ValueError('Depth reaches the far face. Choose a through cut or enter a smaller depth.')
        if out != OUTPUTS[2] and st['pockets'] and not preview:   # previews stay a sketch: cuts are slow
            if sk.profiles.count != st['pockets'] or any(
                    sk.profiles.item(i).profileLoops.count != 1 for i in range(sk.profiles.count)):
                raise ValueError('Fusion profiles differ from the traced pockets. Use Sketch only to inspect the loops.')
            op = adsk.fusion.FeatureOperations.CutFeatureOperation
            n_sk = sk.xDirection.crossProduct(sk.yDirection)
            into = adsk.fusion.ExtentDirections.NegativeExtentDirection if n_sk.dotProduct(_normal(face)) > 0 \
                else adsk.fusion.ExtentDirections.PositiveExtentDirection
            # Through is a fixed distance just past this wall, not Through All: that failed with
            # "No target body" on gears and in some multi-part designs.
            if out == OUTPUTS[0]:
                try:
                    far = _reach(body, face, [sk.sketchToModelSpace(common.p3(q)) for segs in res['pockets'] for q in _along(segs)])
                except Exception as exc:
                    common.support.record(self.NAME, 'Through cut', 'Could not measure the wall. The cut goes through the whole part.', str(exc))
                    far = None
                if not far:
                    bb = body.boundingBox
                    far = bb.minPoint.distanceTo(bb.maxPoint) + 0.1
            else:
                far = inputs.itemById('depth').value
            distance = adsk.fusion.DistanceExtentDefinition.create(adsk.core.ValueInput.createByReal(far))
            ext = comp.features.extrudeFeatures

            def make(prof):
                ci = ext.createInput(prof, op)
                ci.participantBodies = [body]
                return ext, ci
            steps = steps or icon.Steps(comp)
            steps.shape('Pockets', lambda: sk, make, lambda f: f.setOneSideExtent(distance, into))
            steps.finish(self, 'Lighten', icon.settings(inputs), extra)
            sk.isLightBulbOn = False
        if res['warnings'] and not preview:
            common.ui().messageBox(text.replace('<br>', '\n').replace('<b>', '').replace('</b>', ''), 'KTools Lighten')


