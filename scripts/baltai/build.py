# Baltų senovės žemėlapiai istorijos režimui -> data/istorija/baltai-senove.json
#  1) Geležies amžiaus baltų grupės (VI–IV a. pr. Kr. ir vėliau) pagal M. Gimbutienę (1963) –
#     perbraižyta iš Commons „Baltic cultures 600-200 BC SVG.svg“ (Joostik, CC BY-SA 3.0), pririšta prie EPSG:3035.
#  2) Baltai ir kaimynai IX a. pab. – X a. pr. pagal Ju. Koriakovą – perbraižyta iš Commons „Rus-10c-ethn.png“
#     (Koryakov Yuri, CC BY-SA 3.0), pririšta per miestus ir krantą (TPS). Abu – apytiksliai, CC BY-SA 3.0.
import json, runpy, numpy as np, warnings, rasterio.features as rf, cv2
warnings.filterwarnings('ignore')
from shapely.geometry import shape, mapping, box, Point
from shapely.ops import unary_union, transform
land=unary_union([shape(f['geometry']) for f in json.load(open('/tmp/bm/ne10lakes.json'))['features'] if shape(f['geometry']).intersects(box(10,44,46,62))]).intersection(box(10,44,46,62))
def rnd(g,n=3):
  return json.loads(json.dumps(mapping(g)), parse_float=lambda s: round(float(s),n))
F=lambda n,lt,g,**p: {'type':'Feature','properties':{'n':n,'lt':lt,**p},'geometry':rnd(g) if not isinstance(g,dict) else g}
out={}
# ---------- 1. Gimbutienė ----------
raw=json.load(open('gimbutiene-raw.json'))
from shapely.geometry import Polygon
G=[('4e9a06','Sembos–Notangos grupė','#4e9a06','Pilkapių kultūra Sembos pusiasalyje ir Notangoje – vėlesnių prūsų sembų ir notangų protėviai. Pagal M. Gimbutienę, ankstyvasis geležies amžius (VI–IV a. pr. Kr. ir vėliau).'),
 ('73d216','Vakarų Mozūrų grupė','#73d216','Vakarų Mozūrija – tikėtina vėlesnių prūsų galindų protėvių sritis.'),
 ('8ae234','Rytų Mozūrų (sūduvių) grupė','#8ae234','Rytų Mozūrija ir Suvalkų kraštas – vėlesnių jotvingių (sūduvių, dainavių) protėviai.'),
 ('729fcf','Nemuno žemupio ir Vakarų Latvijos grupė','#729fcf','Pajūris nuo Nemuno žemupio iki Kuršo – siejama su ankstyvaisiais kuršiais.'),
 ('fcaf3e','Brūkšniuotosios keramikos kultūra','#fcaf3e','Rytų Lietuva, Šiaurės Baltarusija ir Pietų Latvija – lietuvių, sėlių, latgalių ir žiemgalių protėviai. Pavadinta pagal brūkšniuotu paviršiumi puoštus puodus; gyventa piliakalniuose.'),
 ('f57900','Milogrado kultūra','#f57900','Pripetės ir Dniepro aukštupio sritis VII–VI a. pr. Kr. Kai kurie tyrėjai ją sieja su Herodoto minimais neurais.'),
 ('ce5c00','Dniepro–Dauguvos kultūra','#ce5c00','Lygiosios keramikos kultūra Dniepro ir Dauguvos aukštupiuose iki dabartinės Maskvos – rytiniai baltai, vėliau suslavėję; jų likučiai – goliadai.'),
 ('edd400','Veidinių urnų (Pamario) kultūra','#edd400','Pamarys ir Vyslos žemupys – laidota urnose su žmogaus veido atvaizdu. Dalis tyrėjų laiko vakariniais baltais.'),
 ('fce94f','Kloštinių (varpo formos) kapų kultūra','#fce94f','Veidinių urnų kultūros tęsinys IV–III a. pr. Kr., išplitęs į pietus iki Vyslos vidurupio.')]
feats=[]
PRI=['4e9a06','729fcf','73d216','8ae234','edd400','f57900','fcaf3e','ce5c00','fce94f']  # viršuje – smulkesnės grupės
done=[]
geo={}
for key in PRI:
  p=Polygon(raw[key]).buffer(0)
  if done: p=p.difference(unary_union(done))
  done.append(Polygon(raw[key]).buffer(0)); geo[key]=p
for key,n,c,d in G:
  p=geo[key].intersection(land).simplify(0.01)
  feats.append(F(n,6,p,c=c,d=d))
# užrašai kaimynams ir upėms – kontekstui
for n,ll in [('Skitai',(32.0,48.2)),('Germanai',(13.2,53.6)),('Finai (Pabaltijo finai)',(25.5,58.9)),('Finougrai (Volgos)',(41.5,57.6))]:
  feats.append(F(n,9,Point(ll)))
out['gelezies']=feats
# ---------- 2. Koriakovas ----------
g=runpy.run_path('koriakov.py')
rbf=g['rbf']; S=6; W,H=2241,2731
TR={'K':('Kuršiai','#a79fd0','Kuršiai IX–X a. – pajūris nuo Klaipėdos iki Ventos ir Abavos. Šiaurėje, Kurše, gyveno ir finų kilmės lyviai.'),
 'Z':('Žiemgaliai','#c9cf2a','Žiemgaliai – Lielupės baseinas.'),
 'S':('Sėliai','#e3d66a','Sėliai – kairysis Dauguvos krantas.'),
 'L':('Latgaliai','#a99a1e','Latgaliai – Rytų Latvija, ribojosi su Pskovo krivičiais.'),
 'E':('Žemaičiai','#6f9f2c','Žemaičiai – Vakarų Lietuva tarp Ventos, Dubysos ir Nemuno.'),
 'T':('Lietuviai','#f2b705','Lietuva – Neries ir Nemuno vidurupio kraštas. Rytuose jau ribojosi su slavais krivičiais ir dregovičiais.'),
 'P':('Prūsai','#7f9fbf','Prūsai – žemėlapio rėmas siekia tik rytinę jų dalį (iki Vyslos jie tęsėsi toliau į vakarus).'),
 'J':('Jotvingiai','#b9b56a','Jotvingiai (sūduviai, dainaviai) – Nemuno vidurupis ir Narevo, Bugo aukštupiai. Pietinėje dalyje gyveno kartu su slavais.'),
 'G':('Goliadai','#ce5c00','Goliadai – rytinių baltų likutis Protvos upės baseine (prie dabartinės Maskvos). Paminėti metraščiuose 1058 ir 1147 m.; vėliau suslavėjo.')}
def runs(txt):
  M=np.zeros((H//S+2,W//S+2),np.uint8)
  for row in txt.split(';'):
    y,rr=row.split(':')
    for r in rr.split(','):
      a,b=(r.split('-')+[r])[:2]; M[int(y),int(a):int(b)+1]=1
  return M
def toll(mask,minA=6,sm=0.7):
  ps=[shape(gg) for gg,v in rf.shapes(mask.astype(np.uint8),mask=mask.astype(bool))]
  ps=[p for p in ps if p.area>=minA]
  if not ps: return None
  u=unary_union(ps).buffer(sm).buffer(-sm).simplify(0.5)
  return transform(lambda x,y,z=None: tuple(np.array(rbf(np.c_[np.asarray(x)*S,np.asarray(y)*S])).T),u)
feats=[]; allT=[]
# tarpai tarp genčių (Koriakovo baltos dėmės – menkai gyventi miškai) užpildomi: kiekviena gentis „auginama“ į tuščius
# langelius, kol užpildo bendrą baltų plotą (bendras kontūras = genčių sąjunga, uždaryta ~50 km); goliadai – atskirai
parts=[p.split(' > ') for p in open('koriakov-gentys.txt').read().strip().split(' / ')]
LBL=np.zeros((H//S+2,W//S+2),np.int16)
for i,(k,txt) in enumerate(parts): LBL[(runs(txt)>0)&(LBL==0)]=i+1
anyT=(LBL>0).astype(np.uint8)
ker=cv2.getStructuringElement(cv2.MORPH_ELLIPSE,(15,15))
hull=cv2.morphologyEx(anyT,cv2.MORPH_CLOSE,ker)
from scipy import ndimage
hull=ndimage.binary_fill_holes(hull).astype(np.uint8)
mixM=np.zeros_like(anyT)  # mišrūs plotai neužpildomi
_,idx=ndimage.distance_transform_edt(LBL==0,return_indices=True)
FILL=np.where(hull>0,LBL[idx[0],idx[1]],0)
for i,(k,txt) in enumerate(parts):
  n,c,d=TR[k]
  gg=toll(FILL==i+1,sm=0.9).intersection(land).simplify(0.01); allT.append(gg)
  feats.append(F(n,6,gg,c=c,d=d))
# mišrūs (juostuoti) plotai – baltai kartu su slavais / finais
mixed=g['res']['mixed'].difference(unary_union(allT).buffer(0.02)).intersection(land)
mixed=unary_union([p for p in getattr(mixed,'geoms',[mixed]) if p.area>0.03]).simplify(0.01)
feats.append(F('Jotvingiai kartu su slavais',7,mixed,c='#c98a4a',d='Juostuoti plotai Ju. Koriakovo žemėlapyje: čia baltai (jotvingiai) gyveno kartu su slavais – dregovičiais, voluiniečiais ir mazovais. Slavų kolonizacija stūmėsi iš pietų ir rytų.'))
NB=[('Lyviai',(23.2,57.45)),('Estai',(25.8,58.75)),('Vodai',(28.6,59.3)),('Vesai',(36.5,60.3)),('Meria',(39.5,57.4)),('Muroma',(42.0,55.4)),
    ('Pskovo krivičiai',(29.0,57.3)),('Ilmenio slovėnai',(32.0,58.4)),('Krivičiai',(30.5,55.4)),('Dregovičiai',(27.8,53.3)),('Radimičiai',(31.0,53.0)),
    ('Viatičiai',(36.0,53.8)),('Šiauriečiai',(33.5,51.6)),('Drevlianai',(28.6,51.0)),('Polianai',(30.6,50.0)),('Voluiniečiai',(25.4,50.9)),('Mazovai (mazovšanai)',(20.8,52.6)),
    ('Kijevas',(30.52,50.45)),('Polockas',(28.80,55.49)),('Smolenskas',(32.04,54.78)),('Pskovas',(28.33,57.82)),('Naugardas',(31.27,58.52))]
for n,ll in NB: feats.append(F(n,9,Point(ll)))
out['ix']=feats
json.dump(out,open('../../data/istorija/baltai-senove.json','w'),ensure_ascii=False,separators=(',',':'))
import os; print(os.path.getsize('../../data/istorija/baltai-senove.json'))
for k,v in out.items(): print(k,[ (f['properties']['n'][:20], f['geometry']['type']) for f in v if f['properties']['lt']!=9])
