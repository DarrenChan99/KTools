"""Render the same bracket and arm with KTools' actual Lighten geometry."""
import os,sys
sys.path.insert(0,os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from core import lighten
from core.delaunay_styles import STYLES
from core.geom import fillet_polygon, segs_to_poly

def example(bracket):
    if bracket:
        outline=[(0,0),(180,0),(180,56),(97,116),(0,116)]
        holes=[(17,16,4),(17,100,4),(45,59,15),(99,88,9),(155,29,12),(90,18,4)]
    else:
        outline=[(0,0),(300,0),(300,72),(0,72)]
        holes=[(24,36,12),(276,36,12),(17,12,3),(17,60,3),(283,12,3),(283,60,3)]
    return fillet_polygon(outline,[10]*len(outline)),[[('C',(x,y),r)] for x,y,r in holes]

def draw(result):
    from PIL import Image,ImageDraw
    dom=result['domain']
    x0,y0,x1,y1=dom.bbox
    im=Image.new('RGB',(round((x1-x0+12)*8),round((y1-y0+12)*8)),'#f7f7f2')
    d=ImageDraw.Draw(im)
    def xy(p):return (round((p[0]-x0+6)*8),round((y1-p[1]+6)*8))
    d.polygon(list(map(xy,dom.outer)),'#173749')
    for h in dom.holes:
        d.ellipse([xy((h.x-h.r,h.y+h.r)),xy((h.x+h.r,h.y-h.r))],'#f7f7f2')
    for pocket in result['pockets']:
        d.polygon(list(map(xy,segs_to_poly(pocket,0.15))),'#8ddaca')
    return im.resize((im.width//2,im.height//2),Image.Resampling.LANCZOS)

if __name__=='__main__':
    for b in [1,0]:
        for mode in STYLES:
            p=lighten.make_params(lighten.load_config(),'Aluminum','Default',3.175)
            result=lighten.run(*example(b),p,mode)
            print(mode,b,result['stats'],result['warnings'])
            draw(result).save('kt%d_%s.png'%(b,mode[:2]))
