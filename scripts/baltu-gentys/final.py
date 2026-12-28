import pickle, json, numpy as np, shapely
from shapely.geometry import shape, mapping, MultiPolygon, Polygon
from shapely.ops import unary_union
res=pickle.load(open('res.pkl','rb'))
land=shape(json.load(open('land.json'))).buffer(0)
T=['Prūsai','Jotvingiai','Nadruviai','Skalviai','Žemaičiai','Lietuviai','Kuršiai','Žiemgaliai','Sėliai','Latgaliai']
def clean(g, minA):
    g=g.buffer(0.004).buffer(-0.004).intersection(land)
    ps=[p for p in (g.geoms if hasattr(g,'geoms') else [g]) if isinstance(p,Polygon) and p.area>=minA and not (p.centroid.x<20 and p.centroid.y>56.3) and p.centroid.y<57.85 and not (p.centroid.x>28 and p.area<0.05)]
    ps=[Polygon(p.exterior,[i for i in p.interiors if Polygon(i).area>0.004]) for p in ps]
    return MultiPolygon(ps) if len(ps)>1 else (ps[0] if ps else None)
full=[clean(res[t][0],0.012) for t in range(len(T))]
# be persidengimų: kiekvienas plotas be ankstesnių (sritys iš vieno rastro, persidengimai – tik mažytės juostelės)
cov=shapely.coverage_simplify(np.array(full,dtype=object),0.012)
cov=[shapely.make_valid(c) for c in cov]
core=[]
for t in range(len(T)):
    c=res[t][1]
    c=c.intersection(cov[t]); m=cov[t].difference(c).buffer(-0.04).buffer(0.04); c=cov[t].difference(m).buffer(0.01).buffer(-0.01) if c is not None else None
    c=clean(c,0.05) if c is not None and not c.is_empty else None
    c=c.simplify(0.01) if c else None
    core.append(c)
pickle.dump((cov,core),open('fin.pkl','wb'))
for t in range(len(T)):
    m=cov[t].difference(core[t]) if core[t] else cov[t]
    print(T[t], round(cov[t].area,2), round(m.area,2), len(json.dumps(mapping(cov[t]))))
