# Ju. Koriakovo žemėlapio „Rus-10c-ethn.png“ (CC BY-SA 3.0) baltų plotai: kaukė iš eilučių (6 px langeliai) -> poligonai -> lon/lat (TPS per miestus ir krantą)
import numpy as np, json, rasterio.features as rf
from shapely.geometry import shape, mapping
from shapely.ops import unary_union, transform
import warnings; warnings.filterwarnings('ignore')
from scipy.interpolate import RBFInterpolator
W,H=2241,2731; S=6
M=np.zeros((H//S+2,W//S+2),np.uint8)
def load(fn,x0,y0):
  for row in open(fn).read().strip().split(';'):
    y,runs=row.split(':'); y=int(y)
    for r in runs.split(','):
      v=1 if r.startswith('m') else 2; r=r.lstrip('m'); a,b=(r.split('-')+[r])[:2]
      M[y0//S+y, x0//S+int(a): x0//S+int(b)+1]=np.maximum(M[y0//S+y, x0//S+int(a): x0//S+int(b)+1],v)
load('koriakov-rows.txt',0,300); load('koriakov-rows-r.txt',1500,960)
np.save('/tmp/bm/kmask.npy',M)
load('koriakov-rows-p.txt',0,1560)
import cv2
from shapely.geometry import Polygon, MultiPolygon, box
solid=(M==2).astype(np.float32); anyb=(M>=1).astype(np.float32)
bs=cv2.GaussianBlur(solid,(0,0),1.6); ba=cv2.GaussianBlur(anyb,(0,0),1.6)
# juostuotas (mišrus) plotas: daug „bet kokių“, bet kietas tankis vidutinis ir svyruoja
var=cv2.GaussianBlur(solid*solid,(0,0),1.6)-bs*bs
core=(bs>0.62)&(var<0.12)
mixed=(ba>0.3)&~cv2.dilate(core.astype(np.uint8),np.ones((3,3),np.uint8)).astype(bool)
k=np.ones((5,5),np.uint8); mixed=cv2.morphologyEx(mixed.astype(np.uint8),cv2.MORPH_OPEN,k).astype(bool)
def polys(mask,minA):
  out=[]
  for g,v in rf.shapes(mask.astype(np.uint8),mask=mask):
    p=shape(g)
    if p.area>=minA: out.append(p)
  return unary_union(out) if out else None
# valdymo taškai: (lon,lat,px,py)
cp=np.array([(32.30,60.00,1155,282),(31.27,58.52,1053,565),(28.33,57.82,774,694),(39.42,57.19,1840,797),(40.45,56.42,1936,936),(42.05,55.58,2082,1086),(28.80,55.49,816,1098),(32.04,54.78,1128,1215),(27.73,52.07,709,1653),(31.29,51.49,1054,1742),(23.80,50.67,307,1840),(30.52,50.45,986,1901),(31.45,50.07,1071,1963),(22.77,49.78,240,1996),(28.67,47.27,819,2351),
  (22.59,57.76,217,706),(23.90,56.97,333,839),(21.12,55.71,65,1095),(21.30,55.30,55,1160),(27.75,58.97,667,475)])
rbf=RBFInterpolator(cp[:,2:4],cp[:,0:2],kernel='thin_plate_spline',smoothing=2.0,degree=1)
def px2ll(x,y,z=None):
  P=np.c_[np.asarray(x)*S,np.asarray(y)*S]; r=rbf(P); return r[:,0],r[:,1]
frame=box(0,0,W/S-0.5,H/S)
res={}
for name,mask,minA in [('core',core,25),('mixed',mixed,40)]:
  g=polys(mask,minA)
  g=g.buffer(0.8).buffer(-0.8).simplify(0.6)
  g=transform(lambda x,y,z=None: px2ll(x,y),g)
  res[name]=g
  print(name,g.geom_type,round(g.area,3),g.bounds)
# rezidualai
pr=rbf(cp[:,2:4]); print('resid km', np.round(np.hypot((pr[:,0]-cp[:,0])*63,(pr[:,1]-cp[:,1])*111),0))
json.dump({k:mapping(v) for k,v in res.items()},open('/tmp/bm/koriakov-ll.json','w'))
LAB={'Kuršiai':(111,967),'Žiemgaliai':(333,944),'Sėliai':(511,989),'Latgaliai':(611,856),'Žemaičiai':(239,1072),'Lietuviai':(433,1156),'Prūsai':(144,1278),'Jotvingiai':(244,1380),'Goliadai':(1545,1187)}
LL={k:[float(a) for a in rbf(np.array([[x,y]]))[0]] for k,(x,y) in LAB.items()}
print(LL)
for nm in ('core','mixed'):
  for p in res[nm].geoms:
    c=p.representative_point(); d=sorted((np.hypot((c.x-v[0])*0.6,c.y-v[1]),k) for k,v in LL.items())
    print(nm, round(p.area,3), round(c.x,2), round(c.y,2), d[0][1], round(d[0][0],2), p.contains(__import__('shapely').geometry.Point(LL[d[0][1]])))
