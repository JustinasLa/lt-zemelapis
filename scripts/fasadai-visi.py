#!/usr/bin/env python3
"""Visų senamiesčio sienų fasadų parametrai (stilizuotai, Aesthetic City tipo): kur yra Mapillary analizė
(fasadai-param.json) – iš jos, kitur – pagal pastato paskirtį ir aukštį. Rotušė – balta.
Naudojimas: python3 scripts/fasadai-visi.py <sienos.json> <fasadai-param.json> <išvestis.json>"""
import json, sys, math, random
import numpy as np
WJ, PJ, OUT = sys.argv[1:4]
CX, CY = 492600.0, 6084650.0
walls = json.load(open(WJ)); par = {p['w']: p for p in json.load(open(PJ))['walls']}
# tipinės senamiesčio spalvos (Aesthetic City paletė): tinkas – šilti pasteliniai, plytos – raudonai rudos
PLASTER = [(235, 214, 170), (226, 196, 150), (238, 228, 210), (219, 176, 140), (200, 120, 90), (176, 92, 70), (232, 205, 120),
           (205, 190, 170), (220, 160, 120), (196, 206, 190), (240, 232, 220), (150, 100, 80)]
BRICK = [(160, 74, 52), (140, 64, 46), (176, 90, 62)]
ROT = (492668, 6084586)
out = []
for i, w in enumerate(walls):
    L = math.hypot(w['b'][0] - w['a'][0], w['b'][1] - w['a'][1]); zt = max(w['zp']); hgt = zt - w['z0']
    if hgt < 2.2 or L < 2: continue
    rnd = random.Random(hash((round(w['a'][0]), round(w['a'][1]))) & 0xffffffff)
    st = w.get('st', 0)
    p = par.get(i)
    if p:
        rgb, brick, cols, floors = p['rgb'], p['brick'], p['cols'], p['floors']
        ww, wh, arch, shop, decor, corn = p['ww'], p['wh'], p['arch'], p['shop'], p['decor'], p['cornice']
    else:
        brick = st == 2 or (st == 3 and rnd.random() < .5)
        rgb = list(rnd.choice(BRICK if brick else PLASTER))
        fh = 6.0 if st == 2 else (3.9 if st == 1 else 3.4)
        floors = max(1, round(hgt / fh)); cols = max(1, round(L / (4.5 if st == 2 else 3.2)))
        ww, wh = (0.34, 0.7) if st == 2 else ((0.4, 0.5) if st == 1 else (0.36, 0.48))
        arch = st == 2; shop = st == 1 and rnd.random() < .5; decor = 1 if st in (1, 2) else rnd.choice([0, 1, 1, 2]); corn = True
    mid = ((w['a'][0] + w['b'][0]) / 2, (w['a'][1] + w['b'][1]) / 2)
    if math.hypot(mid[0] - ROT[0], mid[1] - ROT[1]) < 20 and st != 2: rgb, brick, decor = [242, 240, 234], False, 2   # Rotušė – balta
    zp = w['zp']; zp = [zp[int(round(k))] for k in np.linspace(0, len(zp) - 1, min(len(zp), 12))]
    out.append([round(w['a'][0] - CX, 2), round(w['a'][1] - CY, 2), round(w['b'][0] - CX, 2), round(w['b'][1] - CY, 2),
                w['n'][0], w['n'][1], round(w['z0'], 2), [round(z, 2) for z in zp],
                [int(c) for c in rgb], int(bool(brick)), int(cols), int(floors), round(ww, 2), round(wh, 2), int(bool(arch)), int(bool(shop)), int(decor), int(bool(corn))])
json.dump({'f': ['ax', 'ay', 'bx', 'by', 'nx', 'ny', 'z0', 'zp', 'rgb', 'plytos', 'langu', 'aukstu', 'ww', 'wh', 'arka', 'vitrinos', 'puosyba', 'karnizas'], 'w': out},
          open(OUT, 'w'), separators=(',', ':'))
print('sienų', len(out), 'iš jų pagal nuotraukas', sum(1 for i in par if i < len(walls)))
