#!/usr/bin/env python3
"""Mapillary gatvės nuotraukos fasadams (CC BY-SA 4.0): metaduomenys (padėtis, kryptis, kameros parametrai) ir 2048 px vaizdai
nurodytame plote. Raktas – aplinkos kintamasis MAPILLARY_TOKEN (GitHub Secrets), niekur nespausdinamas.
Naudojimas: python3 scripts/mapillary-atsisiusti.py <katalogas> <vakarai,pietūs,rytai,šiaurė> [daugiausia nuotraukų]"""
import json, os, sys, time, urllib.parse, urllib.request

OUT, BBOX = sys.argv[1], [float(x) for x in sys.argv[2].split(',')]
MAXN = int(sys.argv[3]) if len(sys.argv) > 3 else 1500
TOK = os.environ['MAPILLARY_TOKEN']
F = ('id,captured_at,compass_angle,computed_compass_angle,geometry,computed_geometry,altitude,computed_altitude,camera_type,'
     'camera_parameters,computed_rotation,width,height,is_pano,sequence,creator,thumb_2048_url')
os.makedirs(os.path.join(OUT, 'img'), exist_ok=True)


def get(url, tries=4):
    for i in range(tries):
        try:
            return urllib.request.urlopen(urllib.request.Request(url, headers={'Authorization': 'OAuth ' + TOK}), timeout=60).read()
        except Exception as e:
            if i == tries - 1: raise
            time.sleep(3 * (i + 1))


# plotas dalijamas į ~200 m langelius (API grąžina iki 2000 įrašų vienam užklausimui)
imgs = {}
W, S, E, N = BBOX; step = 0.003
y = S
while y < N:
    x = W
    while x < E:
        b = f'{x:.5f},{y:.5f},{min(x + step, E):.5f},{min(y + step, N):.5f}'
        q = urllib.parse.urlencode({'bbox': b, 'fields': F, 'limit': 2000})
        try:
            d = json.loads(get('https://graph.mapillary.com/images?' + q))
            for im in d.get('data', []): imgs[im['id']] = im
        except Exception as e:
            print('langelis nepavyko', b, type(e).__name__)
        x += step
    y += step
print('rasta nuotraukų', len(imgs))
L = sorted(imgs.values(), key=lambda m: m.get('captured_at', 0), reverse=True)
# naujesnės pirmiau; 360° – visos, plokščios – kas antra tos pačios sekos (kad neišsemtume limito vienai gatvei)
seen = {}; pick = []
for m in L:
    if m.get('is_pano') or seen.get(m.get('sequence'), 0) % 2 == 0: pick.append(m)
    seen[m.get('sequence')] = seen.get(m.get('sequence'), 0) + 1
pick = pick[:MAXN]
ok = 0
for m in pick:
    fn = os.path.join(OUT, 'img', m['id'] + '.jpg')
    u = m.pop('thumb_2048_url', None)
    if not u or os.path.exists(fn): continue
    try:
        open(fn, 'wb').write(urllib.request.urlopen(u, timeout=60).read()); ok += 1
    except Exception as e:
        print('vaizdas nepavyko', m['id'], type(e).__name__)
for m in L: m.pop('thumb_2048_url', None)
json.dump({'bbox': BBOX, 'all': L, 'picked': [m['id'] for m in pick]}, open(os.path.join(OUT, 'mapillary.json'), 'w'))
print('atsisiųsta vaizdų', ok, 'iš', len(pick), '; 360° iš visų:', sum(1 for m in L if m.get('is_pano')))
