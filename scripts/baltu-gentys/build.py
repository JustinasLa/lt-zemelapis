import numpy as np, cv2, json, rasterio.features as rf, shapely
from shapely.geometry import shape, mapping, Polygon, MultiPolygon, box
from shapely.ops import unary_union, transform
lab=np.load('lab.npy'); g=json.load(open('geo.json'))
T=['Prūsai','Jotvingiai','Nadruviai','Skalviai','Žemaičiai','Lietuviai','Kuršiai','Žiemgaliai','Sėliai','Latgaliai']
NT=len(T); NC=13; S=4
valid=(lab>=0).astype(np.float32)
def blur(x,s): return cv2.GaussianBlur(x,(0,0),s)
nonsea=((lab>=0)&(lab!=10)).astype(np.float32)
bv=blur(nonsea,4.5)+1e-6
P=np.stack([blur((lab==k).astype(np.float32),4.5)/bv for k in range(NC)])
H,W=lab.shape
P4=np.stack([cv2.resize(p,(W*S,H*S),interpolation=cv2.INTER_CUBIC) for p in P])
tr=P4[:NT]; tsum=tr.sum(0); targ=tr.argmax(0); tmax=tr.max(0)
bv4=cv2.resize(bv,(W*S,H*S),interpolation=cv2.INTER_LINEAR)
full=np.where((tsum>=0.33)&(bv4>0.03),targ,-1).astype(np.int32)
# „kietas“ branduolys – vienspalvis plotas (ne brūkšniuotas), šiek tiek mažiau suliejus
Pc=np.stack([blur((lab==k).astype(np.float32),4.0)/(blur(valid,4.0)+1e-6) for k in range(NT)])
Pc4=np.stack([cv2.resize(p,(W*S,H*S),interpolation=cv2.INTER_CUBIC) for p in Pc])
bg=((lab==11)|(lab==12)).astype(np.float32); bgs=cv2.resize(blur(bg,4.0)/(blur(nonsea,4.0)+1e-6),(W*S,H*S),interpolation=cv2.INTER_CUBIC)
core=(bgs<0.2)&(full>=0)
lo_c=np.array(g['ilo']); la_c=np.array(g['ila'])
def inv(x,y):
    x=np.asarray(x)/S; y=np.asarray(y)/S
    B=[np.ones_like(x),x,y,x*x,x*y,y*y,x**3,y**3,x*x*y,x*y*y]
    return sum(c*b for c,b in zip(lo_c,B)), sum(c*b for c,b in zip(la_c,B))
land=shape(json.load(open('land.json')))
def polys(mask):
    out=[shape(geom) for geom,v in rf.shapes(mask.astype(np.uint8),mask=mask)]
    if not out: return None
    p=unary_union(out)
    p=shapely.transform(p, lambda a: np.stack(inv(a[:,0],a[:,1]),1))
    return shapely.make_valid(p)
res={}
for t in range(NT):
    f=polys(full==t); c=polys((full==t)&core)
    res[t]=(f,c)
    print(T[t], round(f.area,3), round(c.area,3) if c else 0)
import pickle; pickle.dump(res,open('res.pkl','wb'))
