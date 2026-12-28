#!/usr/bin/env python3
"""Bandomasis realistinis 3D: Kauno senamiestis iš LiDAR (NŽT Lidar_DR_LT) + ORT10LT ortofoto.
Pastatų stogai – tikras LiDAR paviršius (DSM) kiekvieno GRPK kontūro viduje (ne spėjamos formos), sienos – nuo žemės iki stogo krašto,
reljefas – DTM, medžiai – LiDAR augmenijos viršūnės (aukštis, lajos spindulys), spalvos iš viršaus – ortofoto.
Įvestis: ../lt-zemelapis-lidar/lapai/<lapas>/{dtm,dsm}.tif, grpk.geojson, pastatai.json, medziai.json (scripts/lidar.py apdoroti).
Išvestis: <katalogas>/{reljefas.bin, pastatai.bin, medziai.bin, ortofoto.jpg, meta.json} – vietinės koordinatės metrais
(x į rytus, y aukštyn, z į pietus; pradžia – ploto centras, aukštis nuo jūros lygio).
Naudojimas: python3 scripts/senamiestis3d.py <išvesties katalogas>"""
import json, os, sys, glob, urllib.request
import numpy as np, rasterio
from rasterio.merge import merge
from rasterio.transform import rowcol
from scipy import ndimage
from scipy.spatial import Delaunay
from shapely.geometry import shape, Polygon, MultiPolygon, Point
from shapely import prepared

OUT = sys.argv[1]; os.makedirs(OUT, exist_ok=True)
WORK = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), '..', 'lt-zemelapis-lidar')
X0, Y0, X1, Y1 = 491950, 6084250, 493250, 6085050          # Santaka – Laisvės al. pradžia (LKS94)
CX, CY = (X0 + X1) / 2, (Y0 + Y1) / 2
SHEETS = ['58_36_02', '58_36_03', '58_36_04', '58_37_22', '58_37_23', '58_37_24']
L = lambda s: os.path.join(WORK, 'lapai', s)


def mosaic(name):
    srcs = [rasterio.open(os.path.join(L(s), name)) for s in SHEETS]
    a, tr = merge(srcs, bounds=(X0, Y0, X1, Y1), nodata=np.nan)
    return a[0].astype('float32'), tr


DTM, TR = mosaic('dtm.tif'); DSM, _ = mosaic('dsm.tif')
DTM = np.where(np.isnan(DTM), np.nanmedian(DTM), DTM)
DSM = np.where(np.isnan(DSM), DTM, DSM)
DSMs = ndimage.median_filter(DSM, 5)          # be pavienių triukšmo taškų ir medžių šakų virš stogų, kraigai lieka
H, W = DTM.shape
print('rastras', W, H)


def sample(a, x, y):
    r, c = rowcol(TR, x, y, op=float)
    r = np.clip(np.asarray(r) - .5, 0, H - 1); c = np.clip(np.asarray(c) - .5, 0, W - 1)
    return ndimage.map_coordinates(a, [r, c], order=1, mode='nearest')


loc = lambda x, y, z: np.stack([np.asarray(x) - CX, np.asarray(z), -(np.asarray(y) - CY)], -1).astype('float32')

# ---------- reljefas (2 m tinklelis) ----------
STEP = 2.0
gx = np.arange(X0, X1 + .01, STEP); gy = np.arange(Y1, Y0 - .01, -STEP)
XX, YY = np.meshgrid(gx, gy)
Dg = ndimage.gaussian_filter(DTM, 1.0)
ZZ = sample(Dg, XX.ravel(), YY.ravel())
nx, ny = len(gx), len(gy)
idx = np.arange(nx * ny).reshape(ny, nx)
a, b, c, d = idx[:-1, :-1].ravel(), idx[:-1, 1:].ravel(), idx[1:, :-1].ravel(), idx[1:, 1:].ravel()
tri = np.stack([np.stack([a, c, b], 1), np.stack([b, c, d], 1)], 1).reshape(-1, 3).astype('uint32')
# saugomas tik aukščių tinklelis (eilutės iš šiaurės į pietus) – trikampius ir UV susikuria naršyklė
ZZ.astype('float32').tofile(os.path.join(OUT, 'reljefas.bin'))
terrain = {'nx': nx, 'ny': ny, 'x0': float(X0 - CX), 'z0': float(-(Y1 - CY)), 'step': STEP}
print('reljefas', terrain)

# ---------- pastatai: sienos + stogas iš DSM ----------
info = {}
for s in SHEETS:
    for p in json.load(open(os.path.join(L(s), 'pastatai.json'))): info[p['id']] = p
feats = {}
for s in SHEETS:
    for f in json.load(open(os.path.join(L(s), 'grpk.geojson')))['features']:
        feats.setdefault(f['properties']['localid'], f)
box = Polygon([(X0, Y0), (X1, Y0), (X1, Y1), (X0, Y1)])
P, N, C, I = [], [], [], []   # pozicijos, normalės nustatomos naršyklėje; C – [pastato atsitiktinis sk., dalis: 0 siena / 1 stogas, sienos u, aukštis virš žemės]
nv = 0; nb = 0
rng = np.random.default_rng(7)
GRID = 1.5


def add(pts, attrs, tris):
    global nv
    P.append(pts); C.append(attrs); I.append(tris + nv); nv += len(pts)


for lid, f in feats.items():
    g = shape(f['geometry']).buffer(0)
    if not g.intersects(box) or g.area < 12: continue
    g = g.intersection(box)
    polys = list(g.geoms) if isinstance(g, MultiPolygon) else [g]
    pi = info.get(lid, {})
    seed = rng.random()
    for poly in polys:
        if poly.area < 8 or not isinstance(poly, Polygon): continue
        poly = poly.simplify(0.25)
        z0 = pi.get('z0min') or float(np.percentile(sample(DTM, *np.array(poly.exterior.coords).T), 10))
        inner = poly.buffer(-0.7)
        if inner.is_empty: inner = poly.buffer(-0.3)
        if inner.is_empty: continue
        # stogo taškai: kontūras (tankinamas kas 1 m) + vidinis tinklelis
        rings = [poly.exterior] + list(poly.interiors)
        bpts = []
        for ring in rings:
            ring = ring.segmentize(1.0); bpts.extend(list(ring.coords)[:-1])
        bpts = np.array(bpts)
        mx, my, Mx, My = poly.bounds
        gxs, gys = np.meshgrid(np.arange(mx + GRID / 2, Mx, GRID), np.arange(my + GRID / 2, My, GRID))
        ipts = np.stack([gxs.ravel(), gys.ravel()], 1)
        pp = prepared.prep(poly.buffer(-0.4))
        ipts = ipts[[pp.contains(Point(p)) for p in ipts]] if len(ipts) else ipts.reshape(0, 2)
        allp = np.vstack([bpts, ipts]) if len(ipts) else bpts
        # aukštis: vidiniai taškai – DSM; kraštas – DSM šiek tiek į vidų (kad nekristų į žemę)
        zi = sample(DSMs, allp[:, 0], allp[:, 1])
        ctr = np.array(inner.representative_point().coords[0])
        vec = ctr - bpts; vec /= np.maximum(np.linalg.norm(vec, axis=1, keepdims=True), 1e-6)
        q = bpts + vec * 0.8
        top = pi.get('zt') or float(np.nanpercentile(zi, 99))
        # karnizas: žemiausia stogo dalis (15-as procentilis viduje), ne žemiau 2,5 m – sienos ištisinės iki jo,
        # stogas niekur nenusileidžia žemiau karnizo (taip nebelieka skylių tarp sienų ir stogo)
        zin = zi[len(bpts):] if len(allp) > len(bpts) + 3 else sample(DSMs, q[:, 0], q[:, 1])
        eave = max(z0 + 2.5, min(float(np.percentile(zin, 15)), top - 0.5))
        zi = np.clip(zi, eave, top + 0.5)
        zi[:len(bpts)] = eave
        if len(allp) < 3: continue
        try:
            dl = Delaunay(allp)
        except Exception:
            continue
        t = dl.simplices
        cen = allp[t].mean(1)
        keep = np.array([pp.contains(Point(c)) or poly.contains(Point(c)) for c in cen])
        t = t[keep]
        if not len(t): continue
        # orientacija – normalė aukštyn (y aukštyn, z į pietus => xy plokštumoje laikrodžio rodyklės kryptis atvirkščiai)
        v = allp[t]
        cr = (v[:, 1, 0] - v[:, 0, 0]) * (v[:, 2, 1] - v[:, 0, 1]) - (v[:, 1, 1] - v[:, 0, 1]) * (v[:, 2, 0] - v[:, 0, 0])
        t[cr < 0] = t[cr < 0][:, [0, 2, 1]]
        rp = loc(allp[:, 0], allp[:, 1], zi)
        add(rp, np.stack([np.full(len(rp), seed), np.ones(len(rp)), np.zeros(len(rp)), zi - z0], 1).astype('float32'), t.astype('uint32'))
        # sienos: kiekvienai kontūro atkarpai – keturkampis nuo z0 iki stogo krašto
        k = 0
        for ring in rings:
            rc = np.array(ring.segmentize(1.0).coords)[:-1]; n = len(rc)
            zz = zi[k:k + n]; k += n
            u = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(np.vstack([rc, rc[:1]]), axis=0), axis=1))])
            j = np.arange(n); j2 = (j + 1) % n
            bx = np.vstack([rc, rc[:1]])
            top_p = loc(bx[:, 0], bx[:, 1], np.concatenate([zz, zz[:1]]))
            bot_p = loc(bx[:, 0], bx[:, 1], np.full(n + 1, z0 - 1.0))
            pts = np.vstack([bot_p, top_p])
            hh = np.concatenate([np.full(n + 1, -1.0), np.concatenate([zz, zz[:1]]) - z0])
            at = np.stack([np.full(2 * (n + 1), seed), np.zeros(2 * (n + 1)), np.concatenate([u, u]), hh], 1).astype('float32')
            ring_ccw = Polygon(rc).exterior.is_ccw
            m = n + 1
            tt = []
            for a in range(n):
                b2, c2, d2 = a + 1, a + m, a + 1 + m
                tt += ([a, b2, d2], [a, d2, c2]) if not ring_ccw else ([a, d2, b2], [a, c2, d2])
            add(pts, at, np.array(tt, dtype='uint32'))
        nb += 1

Pa = np.vstack(P); Ca = np.vstack(C); Ia = np.vstack(I).astype('uint32')
# suspausta: padėtis Int16 (x, z – 5 cm, y – 2 cm), atsitiktinis sk. ir dalis Uint8, sienos u ir aukštis Int16; indeksai Uint32
qp = np.stack([np.round(Pa[:, 0] * 20), np.round(Pa[:, 1] * 50), np.round(Pa[:, 2] * 20)], 1).astype('int16')
q8 = np.stack([np.round(Ca[:, 0] * 255), Ca[:, 1]], 1).astype('uint8')
q16 = np.stack([np.clip(np.round(Ca[:, 2] * 20), -32767, 32767), np.clip(np.round(Ca[:, 3] * 50), -32767, 32767)], 1).astype('int16')
pad = lambda b: b + b'\0' * (-len(b) % 4)
with open(os.path.join(OUT, 'pastatai.bin'), 'wb') as f:
    f.write(pad(qp.tobytes())); f.write(pad(q8.tobytes())); f.write(pad(q16.tobytes())); f.write(Ia.tobytes())
bld = {'v': len(Pa), 'i': Ia.size, 'n': nb}
print('pastatai', bld)

# ---------- medžiai ----------
T = []
for s in SHEETS:
    for t in json.load(open(os.path.join(L(s), 'medziai.json'))):
        if X0 <= t['x'] <= X1 and Y0 <= t['y'] <= Y1 and t['h'] >= 3: T.append(t)
T = np.array([[t['x'], t['y'], t['h'], t['rl']] for t in T], dtype='float64')
gz = sample(DTM, T[:, 0], T[:, 1])
tr = np.hstack([loc(T[:, 0], T[:, 1], gz), T[:, 2:4].astype('float32')]).astype('float32')
tr.tofile(os.path.join(OUT, 'medziai.bin'))
print('medžiai', len(tr))

# ---------- ortofoto ----------
OW, OH = 4096, int(round(4096 * (Y1 - Y0) / (X1 - X0)))
url = (f'https://www.geoportal.lt/arcgis/rest/services/NZT/ORT10LT_2024_2026/MapServer/export?bbox={X0},{Y0},{X1},{Y1}'
       f'&bboxSR=3346&imageSR=3346&size={OW},{OH}&format=jpg&f=image')
if not os.path.exists(os.path.join(OUT, 'ortofoto.jpg')):
    data = urllib.request.urlopen(urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0 (lt-zemelapis.lt)'}), timeout=180).read()
    open(os.path.join(OUT, 'ortofoto.jpg'), 'wb').write(data)

# ---------- aplinka: visas Kaunas iki ~4 km (20 m reljefas iš visų LiDAR lapų + ortofoto 4 m) ----------
AX0, AY0, AX1, AY1 = 488600, 6081650, 496600, 6087650
WATER = 19.45
allsrc = []
for d in glob.glob(os.path.join(WORK, 'lapai', '*', 'dtm.tif')):
    r = rasterio.open(d); b = r.bounds
    if b.right > AX0 and b.left < AX1 and b.top > AY0 and b.bottom < AY1: allsrc.append(r)
AS = 20.0
A, atr = merge(allsrc, bounds=(AX0, AY0, AX1, AY1), res=AS, nodata=np.nan, resampling=rasterio.enums.Resampling.average)
A = A[0]
miss = np.isnan(A)
if miss.any():
    _, nn = ndimage.distance_transform_edt(miss, return_indices=True); A = A[nn[0], nn[1]]
A = ndimage.gaussian_filter(A, 0.7)
ny2, nx2 = A.shape
ax = AX0 + (np.arange(nx2) + .5) * AS; ay = AY1 - (np.arange(ny2) + .5) * AS
AXX, AYY = np.meshgrid(ax, ay)
inside = (AXX > X0 + 2) & (AXX < X1 - 2) & (AYY > Y0 + 2) & (AYY < Y1 - 2)
A = np.where(inside, A - 1.5, A)                      # po pagrindiniu plotu – žemiau, kad nesikirstų
A.astype('float32').tofile(os.path.join(OUT, 'aplinka.bin'))
if not os.path.exists(os.path.join(OUT, 'aplinka.jpg')):
    u2 = (f'https://www.geoportal.lt/arcgis/rest/services/NZT/ORT10LT_2024_2026/MapServer/export?bbox={AX0},{AY0},{AX1},{AY1}'
          f'&bboxSR=3346&imageSR=3346&size=2048,1536&format=jpg&f=image')
    open(os.path.join(OUT, 'aplinka.jpg'), 'wb').write(urllib.request.urlopen(urllib.request.Request(u2, headers={'User-Agent': 'Mozilla/5.0 (lt-zemelapis.lt)'}), timeout=180).read())
around = {'nx': nx2, 'ny': ny2, 'x0': float(AX0 + AS / 2 - CX), 'z0': float(-(AY1 - AS / 2 - CY)), 'step': AS, 'bbox': [AX0, AY0, AX1, AY1]}
print('aplinka', around, len(allsrc), 'lapų')

json.dump({'around': around, 'water': WATER, 'bbox': [X0, Y0, X1, Y1], 'center': [CX, CY], 'terrain': terrain, 'buildings': bld, 'trees': len(tr),
           'zmin': float(np.nanmin(DTM)), 'zmax': float(np.nanmax(DSM)),
           'attr': 'Lidar_DR_LT ir ORT10LT © Nacionalinė žemės tarnyba (CC BY 4.0); pastatų kontūrai – GRPK, Registrų centras (CC BY 4.0)'},
          open(os.path.join(OUT, 'meta.json'), 'w'), ensure_ascii=False)
