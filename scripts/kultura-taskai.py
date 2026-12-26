# Kultūros ir atminties taškai iš geoportal.lt WMS (GetFeatureInfo su geometrija) → data/istorija/kultura.json
# muziejai, piliakalniai, religinis paveldas, Holokausto žudynių vietos ir getai. Vektoriai – kad simboliai būtų vienodo dydžio ir paspaudžiami.
import json, urllib.request
from pyproj import Transformer
t = Transformer.from_crs(3857, 4326, always_xy=True).transform
x0, y0, x1, y1 = 2300000, 7020000, 2970000, 7570000
def grab(svc, L):
    got = {}
    for i in range(3):
        for j in range(3):
            bx = (x0 + (x1 - x0) * i / 3, y0 + (y1 - y0) * j / 3, x0 + (x1 - x0) * (i + 1) / 3, y0 + (y1 - y0) * (j + 1) / 3)
            u = (f"https://www.geoportal.lt/mapproxy/{svc}?SERVICE=WMS&VERSION=1.3.0&REQUEST=GetFeatureInfo&LAYERS={L}&QUERY_LAYERS={L}&STYLES=&CRS=EPSG:3857&BBOX={','.join(str(round(v)) for v in bx)}"
                 "&WIDTH=512&HEIGHT=512&I=256&J=256&INFO_FORMAT=application/json&FEATURE_COUNT=5000&WITH_GEOMETRY=true&FI_POINT_TOLERANCE=600")
            for f in json.load(urllib.request.urlopen(urllib.request.Request(u, headers={'User-Agent': 'Mozilla/5.0'}), timeout=180)).get('features', []):
                got[json.dumps(f['geometry']['coordinates']) + json.dumps(f['properties'], ensure_ascii=False)[:200]] = f
    return list(got.values())
def pt(f):
    c = f['geometry']['coordinates']
    while isinstance(c[0], list): c = c[0]
    lon, lat = t(*c[:2]); return [round(lon, 5), round(lat, 5)]
clean = lambda v: (str(v).strip() if v not in (None, 'NULL', ' ') else '') or None
out = []
for f in grab('lietuvos_muziejai', 'muziejai'):
    p = f['properties']
    out.append({'k': 'muz', 'n': clean(p.get('pavadinimas')), 'a': clean(p.get('adresas')), 'w': clean(p.get('svetaine')), 'tel': clean(p.get('telefonas')),
                'd': clean(p.get('teikiamos_paslaugos')), 'c': pt(f)})
for f in grab('lietuvos_piliakalniai', 'piliakalniai'):
    p = f['properties']; out.append({'k': 'pil', 'n': clean(p.get('pavadinimas')), 'd': clean(p.get('rusis')), 'c': pt(f)})
for f in grab('lietuvos_religinis_paveldas', 'religinis_paveldas'):
    p = f['properties']
    out.append({'k': 'rel', 'n': clean(p.get('Pavadinimas')), 'a': clean(p.get('Adresas')), 'd': ' · '.join(x for x in [clean(p.get('Religinė bendruomenė')), clean(p.get('Konstrukcinė medžiaga')), clean(p.get('Valstybinis statusas'))] if x), 'c': pt(f)})
for f in grab('holokausto_zemelapis', 'zudyniu_vietos'):
    p = f['properties']
    out.append({'k': 'hol', 'n': clean(p.get('F7')), 'a': clean(p.get('Address')), 'd': clean(p.get('F8')), 'date': clean(p.get('Date_')), 'v': p.get('Aukų__tiks') or None, 'w': clean(p.get('F9')), 'c': pt(f)})
for f in grab('holokausto_zemelapis', 'getai'):
    p = f['properties']; out.append({'k': 'get', 'n': clean(p.get('F2')), 'a': clean(p.get('Address')), 'd': clean(p.get('F3')), 'w': clean(p.get('F4')), 'c': pt(f)})
feats = [{'type': 'Feature', 'geometry': {'type': 'Point', 'coordinates': o.pop('c')}, 'properties': {k: v for k, v in o.items() if v not in (None, '')}} for o in out]
json.dump({'type': 'FeatureCollection', 'features': feats}, open('data/istorija/kultura.json', 'w'), ensure_ascii=False, separators=(',', ':'))
import collections; print(collections.Counter(f['properties']['k'] for f in feats))
