# Gimbutienės (1963) baltų geležies amžiaus grupių kontūrai iš Commons failo
# „Baltic cultures 600-200 BC SVG.svg“ (Joostik, CC BY-SA 3.0), pririšti prie EPSG:3035 (LAEA)
import json, numpy as np
from pyproj import Transformer
B='ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/'
aff=np.load('/tmp/bm/aff.npy') if False else None
cx=np.array([6.23394487e-04,-6.24531136e-06,-2.74908823e+03]); cy=np.array([-2.66358463e-06,-6.21704032e-04,2.70752111e+03])
M=np.array([cx[:2],cy[:2]]); t=np.array([cx[2],cy[2]]); Mi=np.linalg.inv(M)
inv=Transformer.from_crs(3035,4326,always_xy=True)
K=1280/589.6875
out={}
for part in open('gimbutiene-enc.txt').read().strip().split(';'):
  if not part: continue
  c,s=part.split(':'); pts=[]
  for i in range(0,len(s),4):
    v=[B.index(s[i+j]) for j in range(4)]; x=(v[0]*64+v[1])/6*K; y=(v[2]*64+v[3])/6*K
    X,Y=Mi@(np.array([x,y])-t); lo,la=inv.transform(X,Y); pts.append([round(lo,4),round(la,4)])
  if pts[0]!=pts[-1]: pts.append(pts[0])
  out[c]=pts
json.dump(out,open('gimbutiene-raw.json','w'))
for c,p in out.items(): print(c,len(p),p[0], min(q[0] for q in p),max(q[0] for q in p),min(q[1] for q in p),max(q[1] for q in p))
