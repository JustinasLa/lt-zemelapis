#!/usr/bin/env python3
"""Klimato žemėlapiai iš WorldClim 2.1 (1970–2000 m. normos, ~1 km): spalvotos juostos + izolinijos (vektoriai – ryškūs bet kokiu
masteliu) ir reikšmių tinklelis paspaudimui. Įvestis – scripts/klimatas-atsisiusti.py iškarpos (<src>/tavg|prec|srad|wind.tif).
Išvestis: data/klimatas/<id>.json (juostos ir izolinijos), data/klimatas/index.json (pavadinimai, vienetai, lygiai, spalvos),
data/klimatas/tinklelis.json (kas ~0,05° – reikšmė bet kuriame taške).
Naudojimas: python3 scripts/klimatas.py <src katalogas>"""
import json, math, os, sys
import numpy as np, rasterio
from scipy import ndimage
import matplotlib; matplotlib.use('Agg')
import matplotlib.pyplot as plt
from shapely.geometry import shape, mapping, Polygon, MultiPolygon, LineString, MultiLineString
from shapely.ops import unary_union
import shapely

SRC = sys.argv[1]
ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')
OUT = os.path.join(ROOT, 'data', 'klimatas'); os.makedirs(OUT, exist_ok=True)
DAYS = np.array([31, 28.25, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31])

rd = lambda v: rasterio.open(os.path.join(SRC, v + '.tif'))
with rd('tavg') as s:
    T = s.read(); tr = s.transform; H, W = s.height, s.width
P = rd('prec').read(); R = rd('srad').read(); V = rd('wind').read()
for X in (T, P, R, V): X[(X < -1000) | (X >= 65535) | ~np.isfinite(X)] = np.nan  # „nėra duomenų“ (jūra, užribis) – skirtingi kodai skirtingiems kintamiesiems
lon = tr.c + (np.arange(W) + .5) * tr.a; lat = tr.f + (np.arange(H) + .5) * tr.e

# dienos temperatūros – tiesinė interpoliacija tarp mėnesių vidurių (ciklinė), aktyviųjų temperatūrų sumos ir vegetacijos trukmė
mid = np.cumsum(DAYS) - DAYS / 2
doy = np.arange(365) + .5
xp = np.concatenate([mid - 365.25, mid, mid + 365.25])
Tf = np.nan_to_num(T, nan=-99).reshape(12, -1)
daily = np.empty((365, Tf.shape[1]), dtype='float32')
for k in range(0, Tf.shape[1], 20000):
    blk = Tf[:, k:k + 20000]; fp = np.concatenate([blk, blk, blk])
    for j in range(blk.shape[1]): daily[:, k + j] = np.interp(doy, xp, fp[:, j])
gdd10 = np.where(daily > 10, daily, 0).sum(0).reshape(H, W)
veg5 = (daily >= 5).sum(0).reshape(H, W).astype('float32')
bad = np.isnan(T[0])
gdd10[bad] = np.nan; veg5[bad] = np.nan

F = {
    't_metai': ('Vidutinė metinė oro temperatūra', '°C', np.nanmean(T, 0), 'temp'),
    't_sausis': ('Sausio vidutinė temperatūra', '°C', T[0], 'temp'),
    't_liepa': ('Liepos vidutinė temperatūra', '°C', T[6], 'temp'),
    'krituliai': ('Metiniai krituliai', 'mm', P.sum(0), 'prec'),
    'krit_silt': ('Šiltojo laikotarpio (IV–X) krituliai', 'mm', P[3:10].sum(0), 'prec'),
    'spinduliuote': ('Saulės spinduliuotė per metus', 'kWh/m²', (R * DAYS[:, None, None]).sum(0) / 3600, 'sun'),
    'vejas': ('Vidutinis vėjo greitis', 'm/s', np.nanmean(V, 0), 'wind'),
    'akt10': ('Aktyviųjų (> 10 °C) temperatūrų suma', '°C', gdd10, 'heat'),
    'veg5': ('Vegetacijos laikotarpis (vid. temp. ≥ 5 °C)', 'd.', veg5, 'heat'),
}
NSTEP = {'spinduliuote': 27}
SMOOTH = {'spinduliuote': 2.6}  # labiau išlyginta – be smulkių „salelių“  # smulkesnė gradacija (maža reikšmių sklaida – 12 juostų atrodė neaiškiai)
RAMPS = {
    'temp': ['#2c7bb6', '#00a6ca', '#00ccbc', '#90eb9d', '#ffff8c', '#f9d057', '#f29e2e', '#e76818', '#d7191c'],
    'prec': ['#e3eef9', '#d0e2f3', '#c6dbef', '#9ecae1', '#6baed6', '#4292c6', '#2171b5', '#08519c', '#08306b'],
    'sun': ['#fffbd1', '#fde68a', '#fcd34d', '#fbbf24', '#f59e0b', '#ea7a0c', '#dc4f0a', '#b91c1c', '#86198f', '#4c1d95'],
    'wind': ['#f2f0f7', '#dadaeb', '#bcbddc', '#9e9ac8', '#807dba', '#6a51a3', '#4a1486'],
    'heat': ['#1a9850', '#66bd63', '#a6d96a', '#d9ef8b', '#fee08b', '#fdae61', '#f46d43', '#d73027'],
}

# Lietuvos kontūras
LT = unary_union([shape(f['geometry']).buffer(0) for f in json.load(open(os.path.join(ROOT, 'data', 'savivaldybes.json')))['features']])
from rasterio.features import geometry_mask
inLT = ~geometry_mask([mapping(LT.buffer(0.02))], (H, W), tr)
# sausuma, kur WorldClim turi duomenų (mariose ir jūroje – nėra): žemėlapiai apkerpami iki jos
from rasterio.features import shapes as rshapes
land = unary_union([shape(g) for g, v in rshapes((~bad).astype('uint8'), mask=~bad, transform=tr) if v == 1]).buffer(0.004)
CLIP = LT.intersection(land)
# tuščios vietos užpildomos artimiausia reikšme (ne vidurkiu) – be dirbtinių kraštų prie kranto
_, NEAR = ndimage.distance_transform_edt(bad, return_indices=True)


def nice_step(lo, hi, n=12):
    raw = (hi - lo) / n; e = 10 ** math.floor(math.log10(raw))
    for m in (1, 2, 2.5, 5, 10):
        if raw <= m * e: return m * e


def lerp_ramp(ramp, k):
    import matplotlib.colors as mc
    cm = mc.LinearSegmentedColormap.from_list('r', ramp)
    return [mc.to_hex(cm(i / max(1, k - 1))) for i in range(k)]


def rings_to_polys(paths):
    # žiedai be krypties prielaidų: lyginis įdėjimo gylis – išorė, nelyginis – skylė
    rings = []
    for pth in paths:
        for ring in pth.to_polygons(closed_only=True):
            if len(ring) < 4: continue
            p = Polygon(ring).buffer(0)
            if not p.is_empty: rings.append(p)
    rings.sort(key=lambda p: -p.area)
    out = []
    for i, r in enumerate(rings):
        pt = r.representative_point()
        depth = sum(1 for j in range(i) if rings[j].area > r.area and rings[j].contains(pt))
        if depth % 2 == 0:
            holes = [h for h in rings[i + 1:] if r.contains(h.representative_point()) and
                     sum(1 for j in range(len(rings)) if rings[j].area > h.area and rings[j].contains(h.representative_point())) == depth + 1]
            out.append(r.difference(unary_union(holes)) if holes else r)
    return unary_union(out) if out else None


Q = lambda g: shapely.set_precision(g, 1e-4)
meta, grid = {}, {}
UP = 3  # tankinimas prieš izolinijas – glotnesnės linijos
for key, (title, unit, A, ramp) in F.items():
    A = A.astype('float64')
    a = A[NEAR[0], NEAR[1]]
    a = ndimage.gaussian_filter(a, SMOOTH.get(key, 1.2))
    vals = a[inLT & ~bad]; lo, hi = np.percentile(vals, 0.5), np.percentile(vals, 99.5)
    st = nice_step(lo, hi, NSTEP.get(key, 12)); L0 = math.floor(lo / st) * st; L1 = math.ceil(hi / st) * st
    levels = list(np.round(np.arange(L0, L1 + st / 2, st), 6))
    au = ndimage.zoom(a, UP, order=3)
    lonu = np.linspace(lon[0] - tr.a * (UP - 1) / (2 * UP), lon[-1] + tr.a * (UP - 1) / (2 * UP), au.shape[1])
    latu = np.linspace(lat[0] - tr.e * (UP - 1) / (2 * UP), lat[-1] + tr.e * (UP - 1) / (2 * UP), au.shape[0])
    ext = [-1e9] + levels[1:-1] + [1e9]
    fig = plt.figure(); cs = plt.contourf(lonu, latu, au, levels=ext); cl = plt.contour(lonu, latu, au, levels=levels[1:-1]); plt.close(fig)
    cols = lerp_ramp(RAMPS[ramp], len(levels) - 1)
    feats = []
    for i, pth in enumerate(cs.get_paths()):
        g = rings_to_polys([pth])
        if g is None: continue
        g = g.intersection(CLIP).simplify(0.0012)
        if g.is_empty: continue
        feats.append({'type': 'Feature', 'properties': {'b': i, 'v': levels[i], 'v2': levels[i + 1]}, 'geometry': mapping(Q(g))})
    for lv, pth in zip(levels[1:-1], cl.get_paths()):
        segs = [LineString(s) for s in pth.to_polygons(closed_only=False) if len(s) > 2]
        if not segs: continue
        g = MultiLineString(segs).intersection(CLIP).simplify(0.0012)
        if g.is_empty: continue
        feats.append({'type': 'Feature', 'properties': {'l': lv}, 'geometry': mapping(Q(g))})
    json.dump({'type': 'FeatureCollection', 'features': feats}, open(os.path.join(OUT, key + '.json'), 'w'), separators=(',', ':'))
    dec = 0 if st >= 1 else (1 if st >= 0.1 else 2)
    meta[key] = {'t': title, 'u': unit, 'levels': levels, 'colors': cols, 'dec': dec,
                 'min': round(float(np.nanmin(A[inLT])), 2), 'max': round(float(np.nanmax(A[inLT])), 2)}
    # tinklelis paspaudimui: kas 6-as taškas (~0,05°), be glotninimo
    g6 = A[::6, ::6]; m6 = inLT[::6, ::6]
    grid[key] = [None if (not m or np.isnan(x)) else round(float(x), dec + 1) for x, m in zip(g6.ravel(), m6.ravel())]
    print(f'{key}: {len(feats)} objektų, {os.path.getsize(os.path.join(OUT, key + ".json")) // 1024} KB, lygiai {levels[0]}…{levels[-1]} kas {st}')
g6shape = T[0][::6, ::6].shape
json.dump({'lon0': float(lon[0]), 'lat0': float(lat[0]), 'dlon': float(tr.a * 6), 'dlat': float(tr.e * 6), 'nx': g6shape[1], 'ny': g6shape[0], 'v': grid},
          open(os.path.join(OUT, 'tinklelis.json'), 'w'), separators=(',', ':'))
json.dump({'src': 'WorldClim 2.1, 1970–2000 m. normos (Fick & Hijmans, 2017), CC BY 4.0', 'vars': meta},
          open(os.path.join(OUT, 'index.json'), 'w'), ensure_ascii=False, separators=(',', ':'))
print('tinklelis', os.path.getsize(os.path.join(OUT, 'tinklelis.json')) // 1024, 'KB')
