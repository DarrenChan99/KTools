"""Lighten: turn a flat part (outline + holes) into pocket outlines. Pure Python; uses standard library geometry."""
import json
from copy import copy
import math
import os
from .geom import arc_from_3pts, TAU, dist
from .field import KeepField, seg, arc, disc
from .domain import Domain, order_loop
from . import patterns, delaunay_styles, adaptive, radial

MODES = ['Truss', 'Bearing anchors', 'Staggered', 'Voronoi', 'Honeycomb']
LEVELS = ['Default', 'Reinforced', 'Competition']
GEAR = 'Gear spokes'          # the only style for toothed parts (gears, sprockets, pulleys)


class LightenError(ValueError):
    pass


def ranked_modes(dom):
    if radial.is_gear(dom):
        return [GEAR]
    # Hand-ranked from the review parts, with the same order at every level.
    order = {'elbow': (3,4,1,2), 'strip': (1,3,4,2,0),
             'arm': (2,3,0,1,4), 'motor': (3,1,2,0,4),
             'round': (1,3,0,4,2), 'plate': (1,2,3,0,4)}
    return [MODES[i] for i in order[adaptive.shape(dom)]]


class Params(object):
    def __init__(self, **kw):
        self.web = 3.75
        self.ring = 4.0
        self.margin = 4.5
        self.r = 1.8
        self.span = 42.0
        self.density = 1
        self.volume = 0.42
        self.key_ring = 1.5
        self.key_web = 1.35
        self.seed = 0
        self.min_pocket = None
        self.min_width = 1.5
        self.span_base = 42.0
        self.cell_scale = 1.0
        self.angle = 0.0
        self.__dict__.update(kw)


def load_config(path=None):
    path = path or os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'config', 'materials.json')
    with open(path, 'r') as f:
        return json.load(f)


def match_material(cfg, fusion_material_name):
    """The KTools material whose keywords match a Fusion material name, or None."""
    import re
    name = (fusion_material_name or '').lower()
    words = set(re.split(r'[^a-z0-9]+', name))
    for m in cfg['materials']:
        if any((k in words) if len(k) <= 3 else (k in name) for k in m['match']):
            return m['name']
    return None


def guess_material(cfg, fusion_material_name):
    return match_material(cfg, fusion_material_name) or cfg['defaults']['material']


def make_params(cfg, material, level, thickness=None, seed=0):
    if level not in LEVELS:
        raise LightenError('Select Default, Reinforced or Competition.')
    m = next(x for x in cfg['materials'] if x['name'] == material)
    lv = cfg['levels'][level]
    t = thickness or cfg['ref_thickness']
    thin = min(1.5, max(1.0, math.sqrt(cfg['ref_thickness'] / t)))     # thinner stock gets wider ribs
    return Params(web=round(m['web'] * lv['web'] * thin, 2), ring=round(m['ring'] * lv['ring'] * thin, 2),
                  margin=round(m['margin'] * lv['margin'] * thin, 2), r=round(m['corner'] * lv['corner'], 2),
                  span=m['span'] * lv['span'], span_base=m['span'], cell_scale=lv.get('cell', 1.0), density=lv['density'], volume=lv['volume'],
                  key_ring=cfg['key_hole']['ring'], key_web=cfg['key_hole']['web'], seed=seed)


def _edge_prims(edges, w):
    out = []
    for e in edges:
        if e[0] == 'L':
            out.append(seg(e[1][0], e[1][1], e[2][0], e[2][1], w))
        elif e[0] == 'A':
            a = arc_from_3pts(e[1], e[2], e[3])
            if a is None:
                out.append(seg(e[1][0], e[1][1], e[3][0], e[3][1], w))
            else:
                out.append(arc(a[0], a[1], a[2], a[3], a[4], w))
        elif e[0] == 'C':
            out.append(arc(e[1][0], e[1][1], e[2], 0.0, TAU, w))
        else:
            p = e[1]
            for i in range(len(p) - 1):
                out.append(seg(p[i][0], p[i][1], p[i + 1][0], p[i + 1][1], w, True))
    return out


def _generate(outer_edges, inner_loops, params, mode='Truss', key_points=(), progress=None, beams=(), shared=None):
    """shared: a dict kept between retries on the same part and sizes, so the part is mapped once.
    Returns dict(pockets=[closed segs], warnings=[...], stats={...}, domain=Domain, webs=[prims])."""
    P = params
    if not outer_edges:
        raise LightenError('No outer edge was found. Select a flat face on a solid part.')
    if not all(math.isfinite(x) and x>0 for x in (P.margin,P.web,P.ring,P.r,P.span)):
        raise LightenError('Use positive values for border, ribs, hole rings, corner radius and spacing.')
    say = progress or (lambda msg: None)
    shared = {} if shared is None else shared
    if 'dom' not in shared:
        shared['dom'] = Domain(order_loop(outer_edges), [order_loop(lp) for lp in inner_loops], key_points)
    dom = shared['dom']
    if dom.area <= 0:
        raise LightenError('The selected face has no usable area.')
    w, hgt = dom.bbox[2] - dom.bbox[0], dom.bbox[3] - dom.bbox[1]
    dom.ring = radial.ring(dom, P)
    if dom.ring is not None and dom.ring.r_in - dom.ring.r_hub < 2 * P.r + 3.0:
        R = dom.ring
        raise LightenError('Not enough room to pocket this %s: the rim under the %s (%.1f mm) and the hub around the bore '
                           '(%.1f mm) leave a %.1f mm band. Use Default strength, a smaller border or rib in Fine tune, or a larger part.'
                           % ('gear', 'teeth',
                              R.r_root - R.r_in, R.r_hub, max(0.0, R.r_in - R.r_hub)))
    if min(w, hgt) < 2 * P.margin + 2 * P.r + 4:
        raise LightenError('This part is too narrow to pocket with these settings.')
    if max(P.margin,P.r,P.ring,P.web) >= min(w,hgt)/2:
        raise LightenError('The border, hole ring, rib or corner radius is too large for this part. Check the units in Fine tune.')

    warnings = []
    h = min(0.7, max(0.25, min(P.r, P.web / 2.0) / 3.5))
    cells = (w / h) * (hgt / h)
    if cells > 350000:
        h *= math.sqrt(cells / 350000.0)
        if h > P.r / 1.2:
            warnings.append('Large part: pocket corners are computed on a coarse grid and small pockets may be skipped.')
    h *= getattr(P, '_resolution', 1.0)
    say('Mapping the part')
    R = dom.ring
    if h not in shared:                          # the border, rings and holes: the same for every retry
        if R is None:
            base = _edge_prims(dom.outer_edges, P.margin)
        else:
            # keep a clean round rim under the teeth and a round hub around the bore
            base = [arc(R.x, R.y, (R.r_in + R.r_tip) / 2.0 + 0.5, 0.0, TAU, (R.r_tip - R.r_in) / 2.0 + 0.5),
                    disc(R.x, R.y, R.r_hub)]
        for lp in dom.cutout_edges:
            base += _edge_prims(lp, P.ring)
        for hl in dom.holes:
            base.append(disc(hl.x, hl.y, hl.r + P.ring * (P.key_ring if hl.key else 1.0)))
        shared[h] = KeepField(dom.loops, dom.bbox, P.r, h, P.min_width)
        shared[h].add(base)
    kf = shared[h].copy()
    say('Generating the %s pattern' % mode.lower())
    if dom.ring is not None and dom.ring.lobes:
        mode = GEAR                         # gears always get four wide beams
    if mode not in MODES and mode != GEAR:
        raise LightenError('Choose a supported style from the Lighten list.')
    if mode=='Truss' and adaptive.shape(dom)=='elbow':
        raise LightenError('Truss is disabled on L-arms. Choose Voronoi or Honeycomb.')
    webs = adaptive.regular(dom, P, mode)
    if webs is None:
        if mode == 'Truss':
            webs = patterns.truss(dom, P)
        elif mode in delaunay_styles.STYLES:
            webs = delaunay_styles.ribs(dom, P, mode)
        elif mode == 'Voronoi':
            webs = patterns.voronoi(dom, P)
        else:
            webs = patterns.honeycomb(dom, P)
        if mode != 'Honeycomb':
            webs = adaptive.prune(dom,P,webs,mode)
    if R is None:
        webs.extend(adaptive.corner_ties(dom,P))
    kf.add(webs)
    bridges = kf.connect_islands(P.web)
    say('Tracing pockets')
    min_area = P.min_pocket if P.min_pocket else max(20.0, 8.0 * P.r * P.r)
    if mode in delaunay_styles.STYLES and P.min_pocket is None:
        min_area = max(min_area, 0.06 * P.span**2)
    pockets, dropped = kf.pockets(min_area)
    if not pockets:
        warnings.append('No usable pockets were found. Try a different style or check the border and rib sizes in Fine tune.')
    if dropped:
        warnings.append('Skipped %d pocket(s) because their outlines could not be verified. Those areas stayed solid. Inspect the sketch or change the spacing.' % dropped)
    removed = sum(p['area'] for p in pockets)
    stats = dict(pockets=len(pockets), removed_area=removed, part_area=dom.area,
                 removed_pct=100.0 * removed / dom.area, holes=len(dom.holes),
                 key_holes=sum(1 for hl in dom.holes if hl.key), bridges=bridges, grid=h)
    stats["skipped"] = dropped
    if R is not None:
        stats['round'] = dict(teeth=R.lobes, rim=R.r_root - R.r_in, hub=R.r_hub, ribs=len(webs))
    return dict(pockets=[p['segs'] for p in pockets], warnings=warnings, stats=stats, domain=dom, webs=webs, field=kf)


def run(outer_edges, inner_loops, params, mode='Truss', key_points=(), progress=None, beams=()):
    # Retry only automatic arrangements. Never relax a ring, web, cutter or area limit.
    shared = {}
    result = _generate(outer_edges, inner_loops, params, mode, key_points, progress, beams, shared)
    def score(res):
        st=res['stats']
        return (bool(st['pockets']), -st['skipped'], st['removed_area'])
    # Fit a honeycomb around slots by choosing the best of three origins.
    fit = mode == 'Honeycomb' and result['domain'].cutouts and not params.angle
    if mode in ('Honeycomb','Voronoi') and not params.seed and (fit or result['stats']['skipped']):
        for i in (1,2,3):
            trial=copy(params)
            if mode=='Voronoi':
                trial.seed=i
            else:
                trial.phase=(.18,-.12,.24)[i-1]
            candidate=_generate(outer_edges, inner_loops, trial, mode, key_points, progress, beams, shared)
            if score(candidate)>score(result):
                result=candidate
                result['stats']['alternate']=i
            if not result['stats']['skipped'] and (not fit or i>=2):
                break
    # Ambiguous corner at the raster seam. Repeat the entire component
    # on a finer grid without changing design limits or mixing contours.
    if result['stats']['skipped'] and result['field'].nx*result['field'].ny < 110000:
        fine=copy(params)
        fine._resolution=.45
        retry=_generate(outer_edges,inner_loops,fine,mode,key_points,progress,beams,shared)
        if score(retry)>score(result):
            result=retry
    return result
