import pickle, json
from shapely.geometry import mapping, Point
cov,core=pickle.load(open('fin.pkl','rb'))
T=[('Prūsai','#7f9fbf','Sembos, Notangos, Varmės, Pagudės, Pamedės, Bartos, Galindos, Sasnos ir Kulmo žemės tarp Vyslos ir Prieglaus. XIII a. užkariauti Kryžiuočių ordino.'),
 ('Jotvingiai (sūduviai, dainaviai)','#b9b56a','Sūduva, Dainava ir Jotva – nuo Nemuno vidurupio iki Narevo. Ilgiausiai kovoję su lenkais ir rusais; XIII a. pabaigoje dalis jų pasitraukė į Lietuvą.'),
 ('Nadruviai','#9db8dc','Nadruva – tarp Nemuno ir Prieglaus, Įsruties ir Gumbinės kraštas.'),
 ('Skalviai','#a9cdd6','Skalva – žemutinis Nemunas abipus upės: Ragainė, Tilžė, Rambynas.'),
 ('Žemaičiai','#6f9f2c','Žemaitija – Karšuva, Knituva, Šiauliai, Medininkai. Saulės (1236) ir Durbės (1260) mūšių nugalėtojai.'),
 ('Lietuviai','#f2b705','Lietuvos žemė (tarp Neries ir Nemuno), Deltuva, Upytė, Nalšia – būsimos valstybės branduolys. Lietuva pirmą kartą paminėta 1009 m. Šviesiau – mišriai gyvenami plotai.'),
 ('Kuršiai','#a79fd0','Pajūris nuo Klaipėdos iki Kuršo pusiasalio: Pilsotas, Megava, Duvzarė, Ceklis, Piemarė, Bandava, Ventava, Vanema. Garsūs jūreiviai ir „vikingai“.'),
 ('Žiemgaliai','#c9cf2a','Lielupės baseinas: Tervetė, Dobė, Silenė, Žagarė, Upmalė, Sparnenė, Duobelė. Kartu su žemaičiais kovojo Saulės mūšyje.'),
 ('Sėliai','#e3d66a','Sėla – kairysis Dauguvos krantas: dabartinis Rokiškio, Zarasų kraštas ir Latvijos Sėla.'),
 ('Latgaliai','#a99a1e','Rytų Latvija: Jersika, Talava, Atzelė, Koknesė. Vėliau – latvių tautos dalis.')]
LANDS=[('Ventava',6,21.75,57.25),('Vanema',6,22.5,57.15),('Bandava',6,21.95,56.75),('Piemarė',6,21.3,56.75),('Duvzarė',6,21.4,56.35),('Ceklis',6,21.85,56.15),('Megava',6,21.2,56.0),('Pilsotas',6,21.25,55.8),
 ('Dobė',7,22.75,56.55),('Tervetė',7,23.35,56.6),('Silenė',7,23.7,56.45),('Žagarė',7,23.3,56.3),('Upmalė',7,24.3,56.4),
 ('Karšuva',4,22.35,55.3),('Knituva',4,22.75,55.75),('Šiauliai',4,23.3,55.9),
 ('Upytė',5,24.2,55.65),('Deltuva',5,24.9,55.3),('Lietuva',5,24.6,54.85),('Nalšia',5,25.9,55.05),
 ('Sėla',8,25.6,56.15),('Talava',9,26.0,57.35),('Jersika',9,26.3,56.6),('Atzelė',9,27.4,57.2),('Koknesė',9,25.45,56.62),
 ('Skalva',3,22.0,55.12),('Nadruva',2,21.9,54.65),
 ('Semba',0,20.3,54.85),('Notanga',0,20.9,54.45),('Varmė',0,20.25,54.3),('Barta',0,21.15,54.15),('Pagudė',0,19.9,54.05),('Pamedė',0,19.35,53.85),('Galinda',0,21.4,53.65),('Sasna',0,20.0,53.45),('Kulmas',0,19.0,53.4),
 ('Sūduva',1,22.75,54.35),('Jotva',1,23.3,53.7),('Dainava',1,24.3,54.05)]
def r(o):
    if isinstance(o,float): return round(o,3)
    if isinstance(o,(list,tuple)): return [r(x) for x in o]
    if isinstance(o,dict): return {k:r(v) for k,v in o.items()}
    return o
feats=[]
for t,(n,c,d) in enumerate(T):
    feats.append({'type':'Feature','properties':{'n':n,'lt':6,'c':c,'d':d},'geometry':r(mapping(cov[t].simplify(0.004)))})
for t,(n,c,d) in enumerate(T):
    m=cov[t].difference(core[t]) if core[t] else None
    if m is not None and not m.is_empty and m.area>0.02:
        m=m.simplify(0.004)
        feats.append({'type':'Feature','properties':{'n':n+' – mišriai gyvenami plotai','lt':8},'geometry':r(mapping(m))})
for n,t,x,y in LANDS:
    ok=cov[t].contains(Point(x,y))
    if not ok: print('NE VIDUJE',n,T[t][0], round(cov[t].distance(Point(x,y)),3))
    feats.append({'type':'Feature','properties':{'n':n,'lt':9},'geometry':{'type':'Point','coordinates':[x,y]}})
json.dump(feats,open('g1200.json','w'),ensure_ascii=False,separators=(',',':'))
print(len(json.dumps(feats,ensure_ascii=False)))
