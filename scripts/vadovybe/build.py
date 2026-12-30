#!/usr/bin/env python3
"""Savivaldybių vadovybė → data/vadovybe.json.
Šaltinis: lrvalstybe.lt savivaldybių kontaktai (žr. lrvalstybe-*.txt; renkama naršyklėje, nes svetainė saugoma Cloudflare).
Partija – VRK 2023 m. tarybų rinkimų sąrašas, kuriame asmuo kandidatavo (kandidatai2023.json – visi sąrašų, gavusių
mandatų, kandidatai iš VRK pirmumo balsų puslapių; išrinktieji – data/tarybos.json). Nuo 2023 m. vicemerus skiria meras ir jie
neprivalo būti tarybos nariai. Dauguma – mero ir vicemerų sąrašai (įvertis).
Naudojimas: python3 scripts/vadovybe/build.py scripts/vadovybe/lrvalstybe-2026-12-30.txt 2026-12-30"""
import json, re, sys, unicodedata
src, checked = sys.argv[1], sys.argv[2]
tar = json.load(open('data/tarybos.json'))['councils']
val = json.load(open('data/valdzia.json'))['mayors']
cand = json.load(open('scripts/vadovybe/kandidatai2023.json'))
fold = lambda s: unicodedata.normalize('NFD', s).encode('ascii', 'ignore').decode().lower()
def key(n):  # vardas + pavardės pradžia (linksniai, dvigubos pavardės)
    p = fold(n).replace('-', ' ').split()
    return p[0][:4], [x[:5] for x in p[1:]]
def same(a, b):
    a0, as_ = key(a); b0, bs = key(b)
    return a0 == b0 and any(x == y for x in as_ for y in bs)
def find(name, c):
    for l in c['lists']:
        for m in l.get('members', []):
            if same(name, m): return l['name']
    return None
def ran(name, sav):
    return next((ln for n, ln in cand.get(sav, []) if same(name, n)), None)
SITES = json.load(open('scripts/vadovybe/svetaines.json'))
out, warn = {}, []
for line in open(src):
    line = line.split('#')[0].strip()
    if not line or '|V:' not in line or line.startswith('savivaldybė'): continue
    parts = dict(x.split(':', 1) for x in line.split('|')[1:]); sav = line.split('|')[0] + ' savivaldybė'
    if sav not in tar: warn.append('nėra tarybos: ' + sav); continue
    c = tar[sav]
    def person(n, vice=False):
        n = n.strip(); l = find(n, c)
        if l: return {'name': n, 'list': l, 'elected': True}
        r = ran(n, sav)
        if r: return {'name': n, 'list': r}
        if vice: warn.append(f'{sav}: {n} – 2023 m. sąrašuose nerastas')
        return {'name': n}
    v = {'vice': [person(n, True) for n in parts.get('V', '').split(';') if n.strip()]}
    if parts.get('D', '').strip(): v['dir'] = person(parts['D'])
    deps = [person(n) for n in parts.get('P', '').split(';') if n.strip()]
    if deps: v['deps'] = deps
    # valdančioji dauguma: mero ir vicemerų sąrašai
    ml = None; m = val.get(sav)
    if m and m.get('party'):
        ml = find(m['name'], c) or next((l['name'] for l in c['lists'] if fold(m['party'])[:18] in fold(l['name']) or fold(l['name'])[:18] in fold(m['party'])), None)
    ruling = [x for x in dict.fromkeys([ml] + [p.get('list') for p in v['vice']]) if x and x != 'Išsikėlė pats']
    if ruling: v['ruling'] = ruling
    if sav in SITES: v['url'] = SITES[sav]
    out[sav] = v
json.dump({'checked': checked, 'source': 'lrvalstybe.lt – savivaldybių kontaktai; partijos – VRK 2023 m. tarybų rinkimai', 'sav': out},
          open('data/vadovybe.json', 'w'), ensure_ascii=False, separators=(',', ':'))
print(len(out), 'savivaldybių'); print('\n'.join(warn))
