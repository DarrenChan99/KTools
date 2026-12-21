"""Shape-aware support rules for the planar generators (mm)."""
import math
from .domain import as_hole
from .geom import dist,seg_point_dist
from .field import seg
from .patterns import _key_links


def regular(dom,p,mode):
    """Symmetric cases where unconstrained triangulation is a poor fit."""
    R=getattr(dom,'ring',None)
    if R is not None:                      # gears only: one style, thick spokes
        return _gear_spokes(dom,p,R)
    pitch=p.span_base*p.cell_scale if mode=="Voronoi" else p.span
    rim=as_hole(dom.outer_edges)
    if rim and len(dom.holes)==1 and not dom.cutouts:
        x,y,r=rim
        hole=dom.holes[0]
        if math.hypot(hole.x-x,hole.y-y)<0.01 and mode in ('Truss','Bearing anchors','Staggered','Voronoi'):
            n=max(6,round(math.pi*(r+hole.r)/pitch))
            if mode=='Bearing anchors': n+=2
            if mode=='Voronoi':n=2*round((n+4)/2)
            if mode=='Staggered':n=max(4,n//2)
            def polar(i,rad=r):
                a=math.tau*i/n+math.radians(p.angle)
                return x+rad*math.cos(a),y+rad*math.sin(a)
            hw=p.web/2*(p.key_web if hole.key else 1)
            if mode in ('Truss','Bearing anchors'):
                return [seg(x,y,*polar(i),hw) for i in range(n)]
            out=[]
            mid=(r+hole.r)/2
            for i in range(n):
                if mode=='Staggered':
                    j=polar(i,mid)
                    out.extend([seg(x,y,*j,hw),seg(*j,*polar(i-.5),p.web/2),seg(*j,*polar(i+.5),p.web/2)])
                else:
                    a,b=polar(i,mid),polar(i+1,mid)
                    out.append(seg(*a,*b,p.web/2))
                    out.append(seg(*a,*(polar(i) if i%2 else (x,y)),p.web/2))
            return out
    x,y,X,Y=dom.bbox
    vertical=Y-y>X-x
    if vertical:x,y,X,Y=y,x,Y,X
    L,H=X-x,Y-y
    if L < 2.6*H or dom.cutouts or dom.area+sum(math.pi*h.r**2 for h in dom.holes)<.96*L*H:
        return None
    def xy(a,b):
        return (b,a) if vertical else (a,b)
    if not dom.holes and mode in ('Truss','Bearing anchors','Staggered','Voronoi'):
        n=max(4,2*round(L/(2*max(.65*pitch, p.web+4*p.r))))
        if mode=='Voronoi':
            return [seg(*xy(x+L*i/n,y),*xy(x+L*i/n,Y),p.web/2) for i in range(1,n)]
        return [seg(*xy(x+L*i/n,Y if i%2 else y),*xy(x+L*(i+1)/n,y if i%2 else Y),p.web/2) for i in range(1,n-1)]
    if mode=='Truss' and L>2.8*H:
        hs=[(h.y,h.x,h.r) if vertical else (h.x,h.y,h.r) for h in dom.holes]
        if all(a<x+.25*L or a>X-.25*L for a,b,r in hs):
            left=max([x+p.margin]+[a+r+p.ring for a,b,r in hs if a<x+L/2])
            right=min([X-p.margin]+[a-r-p.ring for a,b,r in hs if a>=x+L/2])
            n=max(4,2*round((right-left)/(2*p.span)))
            points=[xy(left+(right-left)*i/n,Y if i%2 else y) for i in range(n+1)]
            out=[seg(*a,*b,p.web/2) for a,b in zip(points,points[1:])]
            for side in (0,1):
                holes=[i for i,(a,b,r) in enumerate(hs) if int(a>x+L/2)==side]
                if holes:
                    i=max(holes,key=lambda i:hs[i][2])
                    a,b,r=hs[i]
                    q=xy(right if side else left,Y)
                    if dom.seg_ok(xy(a,b),q,skip=(i,),clearance=p.ring,end_slack=2*dom.g):
                        out.append(seg(*xy(a,b),*q,p.web/2))
            _key_links(dom,p,out)
            return out
    return None


def _gear_spokes(dom,p,R):
    from . import radial
    n,hw=radial.gear_spokes(R,p)
    lo,hi=max(0.0,R.r_hub-p.web),R.r_in+p.web
    out=[]
    for i in range(n):
        a=R.phase+math.tau*i/n+math.radians(p.angle)
        c,s=math.cos(a),math.sin(a)
        out.append(seg(R.x+lo*c,R.y+lo*s,R.x+hi*c,R.y+hi*s,hw))
    return out


def prune(dom,p,webs,mode):
    """Leave a clear route alongside a key rib; avoid tiny parallel bays."""
    key=[]
    _key_links(dom,p,key)
    def ends(w):return (w.ax,w.ay),(w.bx,w.by)
    def same(w,v):
        a,b=ends(w);c,d=ends(v)
        return min(dist(a,c)+dist(b,d),dist(a,d)+dist(b,c))<.01
    out=[]
    holes=[(h.x,h.y) for h in dom.holes]
    pads=[h.r+p.ring*(p.key_ring if h.key else 1) for h in dom.holes]
    def snap(q):
        if mode!='Voronoi' or not holes:
            return q
        k=min(range(len(holes)),key=lambda k:dist(q,holes[k])-pads[k])
        if dist(q,holes[k])<=pads[k]+p.web*.5+2*p.r and dom.seg_ok(q,holes[k],skip=(k,),end_slack=dom.g*2):
            return holes[k]
        return q
    for w in webs:
        a,b=ends(w)
        if any(same(w,v) for v in key):
            out.append(w)
            continue
        if mode=='Voronoi':
            a,b=snap(a),snap(b)
            if dist(a,b)<.01:
                continue
            w=seg(*a,*b,w.w)
        da=dom.nearest_boundary(a)[0]
        db=dom.nearest_boundary(b)[0]
        mid=((a[0]+b[0])/2,(a[1]+b[1])/2)
        depth=dom.nearest_boundary(mid)[0]
        if mode=='Voronoi':
            # Let the nearest edge support small perimeter holes. A second
            # short rim link traps an isolated, crescent-shaped corner.
            if any(u in holes and dom.nearest_boundary(v)[0]<dom.g*1.5
                   and dist(u,v)<.6*p.span and pads[holes.index(u)]<.25*p.span
                   for u,v in ((a,b),(b,a))):
                continue
        if mode!='Voronoi' and depth<p.margin+p.web/2+2*p.r+3 and max(da,db)<p.margin+p.web+4*p.r+5:
            if max(da,db)<p.margin+3*p.r+3 or dist(a,b)>1.25*max(da,db):
                continue
        redundant=False
        for v in key:
            c,d=ends(v)
            for u,t in ((a,b),(b,a)):
                gap,q=seg_point_dist(c,d,t)
                # A second almost parallel chord can crowd the same protected strip.
                if (u==c or u==d) and dist(u,t)>0 and gap<.46*dist(u,t) and min(dist(u,c),dist(u,d))<.01:
                    redundant=True
                if mode=='Voronoi' and max(gap,seg_point_dist(c,d,u)[0])<p.web+2*p.r:
                    redundant=True
                if min(dist(c,u),dist(d,u))<.01 and gap<1.1*(p.web+2*p.r+p.ring) and dist(t,q)<.7*dist(u,t):
                    redundant=True
        if not redundant:
            out.append(w)
    return out


def shape(dom):
    """Measure in the frame of the longest edge, so rotated L arms still match."""
    from .geom import poly_area
    from . import radial
    if as_hole(dom.outer_edges) or radial.is_gear(dom):
        return 'round'
    lines = [e for e in dom.outer_edges if e[0]=='L']
    if lines:
        _, a, b = max(lines, key=lambda e:dist(*e[1:]))
        angle = math.atan2(b[1]-a[1], b[0]-a[0])
    else:
        angle = 0
    c,s = math.cos(angle),math.sin(angle)
    pts = [(x*c+y*s,y*c-x*s) for x,y in dom.outer]
    u,v = zip(*pts)
    w,h = max(u)-min(u),max(v)-min(v)
    if min(w,h)<=0:
        return 'plate'
    fill = abs(poly_area(pts))/(w*h)
    # An L has one absent corner and two substantially filled legs.
    if fill < .975:
        gaps = sorted(min(max(abs(x-i)/w,abs(y-j)/h) for x,y in pts)
                      for i in (min(u),max(u)) for j in (min(v),max(v)))
        if gaps[-2]<.12 and gaps[-1]>.09:
            # For a rectangular notch, the two deepest offsets occur at
            # its reentrant elbow. A diagonal bracket has no such elbow.
            for i in (min(u),max(u)):
                for j in (min(v),max(v)):
                    q = [(abs(x-i)/w,abs(y-j)/h) for x,y in pts]
                    if min(max(x,y) for x,y in q) < .09:
                        continue
                    dx=min((x for x,y in q if y<.045),default=0)
                    dy=min((y for x,y in q if x<.045),default=0)
                    if dx*dy>0 and .68*dx*dy < 1-fill < 1.6*dx*dy:
                        return 'elbow'
    if max(w/h,h/w)>=2.6 and fill>.94:
        return 'strip' if not dom.holes or max(w/h,h/w)>5 else 'arm'
    return 'motor' if len(dom.holes)>10 else 'plate'


def corner_ties(dom,p):
    """Protect a continuous bridge to convex corners, before pocket tracing."""
    from .geom import poly_area
    sign = 1 if poly_area(dom.outer)>0 else -1
    edges = dom.outer_edges
    ties = []
    for i,e in enumerate(edges):
        if e[0]=='A':
            a,q,b=e[1:]
            # Use the full incident directions for a filleted corner.
            prev,nxt=edges[i-1],edges[(i+1)%len(edges)]
            if prev[0]==nxt[0]=='L':
                a,b=prev[1],nxt[-1]
        elif e[0]=='L' and edges[i-1][0]=='L':
            a,q,b=edges[i-1][1],e[1],e[2]
        else:
            continue
        u=(q[0]-a[0],q[1]-a[1])
        v=(b[0]-q[0],b[1]-q[1])
        if sign*(u[0]*v[1]-u[1]*v[0]) <= .48*dist(a,q)*dist(q,b):
            continue
        for k,h in enumerate(dom.holes):
            center=(h.x,h.y)
            d=dist(center,q)
            if d>h.r+21 or d<=h.r:
                continue
            # Exclude holes in a row along only one of the adjacent sides.
            z=(h.x-q[0],h.y-q[1])
            if min(-(z[0]*u[0]+z[1]*u[1])/dist(a,q),
                   (z[0]*v[0]+z[1]*v[1])/dist(q,b)) < .28*d:
                continue
            if dom.seg_ok(center,q,skip=(k,),end_slack=dom.g*2):
                width=max(p.web/2,min(h.r+p.ring,2*p.web))
                ties.append(seg(*center,*q,width))
    return ties
