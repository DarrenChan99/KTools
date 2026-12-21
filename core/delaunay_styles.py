"""Automatic Delaunay webs for Lighten. All dimensions in mm."""
import math
from .domain import delaunay, tri_edges
from .field import seg
from .geom import dist, seg_point_dist
from .patterns import _hw, _key_links

STYLES = ('Bearing anchors', 'Staggered')


def ribs(dom, P, style):
    lo, bottom, hi, top = dom.bbox
    swap = top-bottom > hi-lo
    if swap:
        lo, bottom, hi, top = bottom, lo, top, hi
    def xy(x, y):
        return (y, x) if swap else (x, y)
    L, H = hi-lo, top-bottom
    pitch = max(P.span, 2*(P.margin + P.web + P.r))
    pts = [(h.x,h.y) for h in dom.holes]
    nh = len(pts)
    radii = [h.r + P.ring*(P.key_ring if h.key else 1) for h in dom.holes]
    def add_node(q):
        # A heavily drilled patch already has junctions. Do not add a
        # staggered hub where the neighbouring hole rings would crowd it.
        if sum(dist(q,pts[i]) < .78*pitch for i in range(nh)) >= 3:
            return
        if not dom.in_material_area(*q) or dom.nearest_boundary(q)[0] < P.margin+P.web+2*P.r:
            return
        if all(dist(q,p) > max(0.48*pitch, (radii[i] if i<nh else 0)+P.web+2*P.r)
               for i,p in enumerate(pts)):
            pts.append(q)

    if style==STYLES[1]:
        n=max(3,round(L/pitch))
        rows=max(1,round(H/pitch)-1)
        if rows==1:
            for i in range(1,n):
                add_node(xy(lo+i*L/n,bottom+H*(0.34 if i%2 else 0.66)))
        else:
            for j in range(rows+1):
                for i in range(n):
                    add_node(xy(lo+(i+(0.75 if j%2 else 0.32))*L/n,
                                bottom+H*(0.22+0.56*j/rows)))
    # Crowded faces can reject every nominal site. Search the free space
    # for a hub before falling back to the holes alone.
    if style != STYLES[0] and len(pts)==nh and nh<10:
        candidates=[]
        for u in range(1,12):
            for v in range(1,10):
                q=xy(lo+L*u/12,bottom+H*v/10)
                if not dom.in_material_area(*q):
                    continue
                gap=dom.nearest_boundary(q)[0]-P.margin
                for i,p in enumerate(pts):
                    gap=min(gap,dist(q,p)-radii[i])
                if gap>P.web+2*P.r:
                    candidates.append((gap,q))
        if candidates:
            pts.append(max(candidates)[1])
    start=len(pts)
    # Project larger bearings to the nearest wall. Preserve this rib even if
    # the Delaunay triangulation would route around it.
    forced=set()
    for i,h in enumerate(dom.holes):
        if not (h.key or h.r>=max(1.5*P.web, 1.5*P.r)):
            continue
        d,q=dom.nearest_boundary(pts[i])
        if radii[i]+P.margin+2*P.r < d < 1.6*pitch:
            forced.add((i,len(pts)))
            pts.append(q)
        if style==STYLES[1]:
            center=xy(lo+L/2,bottom+H/2)
            toward=[j for j in range(nh,start) if dist(pts[j],center)<dist(pts[i],center)
                    and dist(pts[j],pts[i])<1.65*pitch and
                    dom.seg_ok(pts[i],pts[j],skip=(i,),clearance=P.ring)]
            if toward:
                j=min(toward,key=lambda j:dist(pts[i],pts[j])+0.55*dist(pts[j],center))
                forced.add((i,j))
    if L > H*2.4:
        count=max(3,round((L-pitch)/(.77*pitch)))
        anchors=[xy(lo+pitch/2+(L-pitch)*k/count,top if k%2 else bottom) for k in range(count+1)]
        anchors=[q for q in anchors if dom.nearest_boundary(q)[0]<dom.g]
        if len(anchors)<count/2:
            anchors=dom.boundary_anchors(pitch*0.84)
    else:
        anchors=dom.boundary_anchors(pitch*0.84)
    for q in anchors:
        if all(dist(q,p)>max(0.43*pitch, (radii[i] if i<nh else 0)+P.margin+P.r)
               for i,p in enumerate(pts)):
            pts.append(q)
    if style == STYLES[0]:
        # Include unobstructed bearing pairs even where a rim site splits the triangulation.
        for i,h in enumerate(dom.holes):
            for j in range(i):
                if min(h.r,dom.holes[j].r)>=1.5*P.web and dist(pts[i],pts[j])<2*pitch:
                    forced.add((j,i))
    edges=tri_edges(delaunay(pts)) | forced
    depth=[dom.nearest_boundary(q)[0] for q in pts]
    keep=[]
    for i,j in sorted(edges,key=lambda e:(e not in forced,e[1]>=nh,dist(pts[e[0]],pts[e[1]]),e)):
        a,b=pts[i],pts[j]
        length=dist(a,b)
        if length<1e-6 or not dom.seg_ok(a,b,skip=(i,j),clearance=P.ring*0.5,
                                          end_slack=2.5*dom.g if j>=start else 0):
            continue
        if (i,j) not in forced:
            if i<nh and j>=start and dom.holes[i].r<=P.web and depth[i]<=radii[i]+P.margin:
                continue
            mid=((a[0]+b[0])/2,(a[1]+b[1])/2)
            # Reject chords that leave only a sliver along the border.
            if L <= 2.4*H and i<nh and j>=start and length > depth[i]*1.6 and depth[i]-radii[i]<P.margin+3*P.r:
                continue
            if i>=start and dom.nearest_boundary(mid)[0] < min(0.62*pitch, 0.42*H):
                continue
            if j<start and dom.nearest_boundary(mid)[0] < P.margin + P.web/2 + 2*P.r + 0.12*pitch:
                continue
            if i<nh and j>=start and depth[i]-radii[i]<P.margin+2*P.r and length<0.85*pitch:
                continue
            if i<nh and j<nh and length<radii[i]+radii[j]:
                continue
            if any(seg_point_dist(a,b,pts[k])[0] < P.web+2*P.r
                   for k in range(len(pts)) if k not in (i,j)):
                continue
            if any(_acute(pts,i,j,u,v) for u,v in keep if u in (i,j) or v in (i,j)):
                continue
        keep.append((i,j))
    out=[seg(*pts[i],*pts[j],_hw(P,dom,i,j)) for i,j in keep]
    _key_links(dom,P,out,set(keep))
    if style == STYLES[1]:
        out.extend(_bearing_stubs(dom, P, out, radii))
    return out


def _acute(pts,i,j,u,v):
    k=i if i in (u,v) else j
    p=pts[k]
    a,b=pts[j if i==k else i],pts[v if u==k else u]
    dot=(a[0]-p[0])*(b[0]-p[0])+(a[1]-p[1])*(b[1]-p[1])
    return dot>0.88*dist(p,a)*dist(p,b)


def _bearing_stubs(dom, P, webs, radii):
    """Use full rib width for short connections, independent of triangulation."""
    extra = []
    for i, h in enumerate(dom.holes):
        if not (h.key or h.r >= max(1.5*P.web, 1.5*P.r)):
            continue
        c = (h.x, h.y)
        width = _hw(P, dom, i)
        d, wall = dom.nearest_boundary(c)
        gap = d - radii[i] - P.margin
        # A narrow strip between the ring and rim should have a real spoke.
        if 0 < gap <= max(2*P.r, P.web) and dom.seg_ok(
                c, wall, skip=(i,), clearance=width, end_slack=2.5*dom.g):
            extra.append(seg(*c, *wall, width))
        # When a corner bearing has only one spoke, tie it to a second
        # mount across the open bay. Keep the two directions well separated.
        linked = []
        for w in webs:
            a, b = (w.ax, w.ay), (w.bx, w.by)
            if c in (a, b):
                linked.append(b if a == c else a)
        if len(linked) == 1 and 0 < gap <= max(2*P.r, P.web):
            a = linked[0]
            candidates = []
            for j, mount in enumerate(dom.holes):
                q = (mount.x, mount.y)
                length = dist(c, q)
                if i == j or length > 1.6*P.span or length <= radii[i]+radii[j]:
                    continue
                cosine = ((a[0]-c[0])*(q[0]-c[0])+(a[1]-c[1])*(q[1]-c[1])) / (length*dist(c,a))
                if cosine < 0.65 and dom.seg_ok(c, q, skip=(i,j), clearance=P.ring):
                    candidates.append((length, j, q))
            if candidates:
                _, j, q = min(candidates)
                extra.append(seg(*c, *q, _hw(P,dom,i,j)))
        # A cutter pinching between the ring and a passing web otherwise
        # leaves a pointed cusp. Meet that web squarely at its nearest point.
        for w in webs:
            a, b = (w.ax, w.ay), (w.bx, w.by)
            d, q = seg_point_dist(a, b, c)
            gap = d - radii[i] - w.w
            if -width < gap <= 2*P.r and dom.seg_ok(c, q, skip=(i,), clearance=width):
                extra.append(seg(*c, *q, width))
    return extra
