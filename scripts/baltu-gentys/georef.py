import numpy as np, json
# (lon,lat) -> (x,y) pixeliai ekrano nuotraukoje
CP = [((24.03,57.06),(266.3,137.5)),((22.59,57.76),(201.3,78.8)),((22.05,57.91),(178.8,62.5)),
      ((19.95,54.96),(76.3,313.8)),((21.56,57.40),(161.3,101.3)),((27.0,56.78),(396.3,155)),((27.5,56.3),(425,191)),
      ((20,58),(90,48)),((24,56),(262,221)),((26,54),(357,392)),((20,54),(79,395)),((22,54),(171,398)),((24,58),(266,52)),((26,58),(358.5,52)),((28,58),(441,50))]
def feats(lo,la):
    lo=np.asarray(lo)-24; la=np.asarray(la)-56
    return np.stack([np.ones_like(lo),lo,la,lo*lo,lo*la,la*la],-1)
A=feats([c[0][0] for c in CP],[c[0][1] for c in CP]); X=np.array([c[1] for c in CP])
cx,_,_,_=np.linalg.lstsq(A,X[:,0],rcond=None); cy,_,_,_=np.linalg.lstsq(A,X[:,1],rcond=None)
res=np.stack([A@cx-X[:,0],A@cy-X[:,1]],1)
for c,r in zip(CP,res): print(c[0],np.round(r,1))
def fwd(lo,la):
    F=feats(lo,la); return F@cx, F@cy
# atvirkštinis – tinklelis
G=np.mgrid[14:33:0.05,51:60:0.05].reshape(2,-1); px,py=fwd(G[0],G[1])
B=np.stack([np.ones_like(px),px,py,px*px,px*py,py*py,px**3,py**3,px*px*py,px*py*py],-1)
ilo,*_=np.linalg.lstsq(B,G[0],rcond=None); ila,*_=np.linalg.lstsq(B,G[1],rcond=None)
print('inv err', np.abs(B@ilo-G[0]).max(), np.abs(B@ila-G[1]).max())
json.dump({'cx':cx.tolist(),'cy':cy.tolist(),'ilo':ilo.tolist(),'ila':ila.tolist()},open('geo.json','w'))
