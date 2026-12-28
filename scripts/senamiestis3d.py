#!/usr/bin/env python3
"""Bandomasis realistinis 3D: Kauno senamiestis iš LiDAR (NŽT Lidar_DR_LT) + ORT10LT ortofoto.
Pastatų stogai – tikras LiDAR paviršius (DSM) kiekvieno GRPK kontūro viduje (ne spėjamos formos), sienos – nuo žemės iki stogo krašto,
reljefas – DTM, medžiai – LiDAR augmenijos viršūnės (aukštis, lajos spindulys), spalvos iš viršaus – ortofoto.
Įvestis: ../lt-zemelapis-lidar/lapai/<lapas>/{dtm,dsm}.tif, grpk.geojson, pastatai.json, medziai.json (scripts/lidar.py apdoroti).
Išvestis: <katalogas>/{reljefas.bin, pastatai.bin, medziai.bin, ortofoto.jpg, meta.json} – vietinės koordinatės metrais
(x į rytus, y aukštyn, z į pietus; pradžia – ploto centras, aukštis nuo jūros lygio).
Naudojimas: python3 scripts/senamiestis3d.py <išvesties katalogas> [RC pastatų taškai (bu:BU.Building_point) GeoJSON, LKS94]"""
import json, math, os, sys, glob, urllib.request
import numpy as np, rasterio
from rasterio.merge import merge
from rasterio.transform import rowcol
from scipy import ndimage
from scipy.spatial import Delaunay
from shapely.geometry import shape, Polygon, MultiPolygon, Point
from shapely import prepared
import shapely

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
WALLS = []   # fasadams (scripts/fasadai.py): išorinės sienos – atkarpos su žemės ir karnizo aukščiu
P, C, I = [], [], []   # C – [atsitiktinis sk., dalis (0 siena, 1 stogas, 2 smailė), sienos u, aukštis virš žemės, stilius, aukšto aukštis]
nv = 0; nb = 0; ntow = 0
rng = np.random.default_rng(7)
GRID = 1.5
# stiliai: 0 gyvenamasis, 1 visuomeninis (didesni langai), 2 bažnyčia (aukšti arkiniai langai), 3 ūkinis/pramoninis, 4 bokštas
USE = {'Religious': 2, 'Administrative': 1, 'Science': 1, 'Culture': 1, 'Medical treatment': 1, 'Hotels': 1, 'Trade': 1,
       'Catering': 1, 'Services': 1, 'Various social groups': 1, 'Production, industry': 3, 'Warehousing': 3, 'Garages': 3,
       'Other auxiliary': 3, 'Auxiliary farm': 3}
BPT = [(f['geometry']['coordinates'], f['properties'].get('currentuse_title')) for f in json.load(open(sys.argv[2]))['features']] if len(sys.argv) > 2 else []
DSMr = ndimage.maximum_filter(DSM, 3)   # bokštų viršūnėms – be glotninimo


def add(pts, attrs, tris):
    global nv
    P.append(pts); C.append(attrs); I.append(tris + nv); nv += len(pts)


RGB = [150, 90, 70]
def attrs(n, seed, part, u, h, style, fh):
    return np.stack([np.full(n, seed), np.full(n, part), u, h, np.full(n, style), np.full(n, fh), np.full(n, RGB[0]), np.full(n, RGB[1]), np.full(n, RGB[2])], 1).astype('float32')


def walls(rc, zb, zt, seed, style, fh, z0):
    """Sienų juosta palei žiedą rc (n×2) nuo zb iki zt (n reikšmių arba viena)."""
    n = len(rc); zt = np.broadcast_to(np.asarray(zt, dtype='float64'), (n,))
    bx = np.vstack([rc, rc[:1]]); zz = np.concatenate([zt, zt[:1]])
    u = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(bx, axis=0), axis=1))])
    pts = np.vstack([loc(bx[:, 0], bx[:, 1], np.full(n + 1, zb)), loc(bx[:, 0], bx[:, 1], zz)])
    hh = np.concatenate([np.full(n + 1, zb - z0), zz - z0])
    m = n + 1; ccw = Polygon(rc).exterior.is_ccw; tt = []
    for a in range(n):
        b2, c2, d2 = a + 1, a + m, a + 1 + m
        tt += ([a, b2, d2], [a, d2, c2]) if not ccw else ([a, d2, b2], [a, c2, d2])
    add(pts, attrs(2 * m, seed, 0, np.concatenate([u, u]), hh, style, fh), np.array(tt, dtype='uint32'))


def floors(hgt, style):
    if style == 2: return max(4.0, min(12.7, hgt))          # bažnyčia – viena aukšta langų eilė
    if style == 3: return max(3.0, min(6.0, hgt))
    n = max(1, round(hgt / (3.9 if style == 1 else 3.5)))
    return max(2.6, min(6.0, hgt / n))


from rasterio.features import rasterize
# švarūs stogai: forma iš LiDAR stogo tipo (lidar.py: r – 0 plokščias, 1 vienšlaitis, 2 dvišlaitis, 3 keturšlaitis, 4 sudėtingas),
# nuolydžio (rs) ir kraigo krypties (rk); aukštis = karnizas + atstumas iki kraštų × nuolydis, ne daugiau nei kraigas
def seg_dist(pts, a, b):
    d = b - a; t = np.clip(((pts - a) @ d) / max(1e-9, d @ d), 0, 1)
    return np.hypot(*(pts - (a + np.outer(t, d))).T)


def roof_z(pts, poly, kind, slope, ridge, eave, top):
    if kind == 0 or top - eave < 0.6: return np.full(len(pts), top if kind == 0 else eave + max(0.3, top - eave))
    ex = np.array(poly.exterior.coords)
    edges = list(zip(ex[:-1], ex[1:]))
    if kind == 2 and ridge is not None:
        rv = np.array([math.sin(math.radians(ridge)), math.cos(math.radians(ridge))])
        sel = [(a, b) for a, b in edges if np.hypot(*(b - a)) > 0.5 and abs(np.dot((b - a) / np.hypot(*(b - a)), rv)) > 0.8]
        if sel: edges = sel
    edges += [(np.array(r.coords)[i], np.array(r.coords)[i + 1]) for r in poly.interiors for i in range(len(r.coords) - 1)]
    dist = np.min([seg_dist(pts, a, b) for a, b in edges], axis=0)
    t = math.tan(math.radians(float(np.clip(slope or 35, 12, 55))))
    return eave + np.minimum(dist * t, top - eave)


ORT = None
def ortho_rgb(poly):
    global ORT
    if ORT is None:
        import cv2
        ORT = cv2.imread(os.path.join(OUT, 'ortofoto.jpg'))[:, :, ::-1]
    oh, ow = ORT.shape[:2]
    inner = poly.buffer(-1.0)
    if inner.is_empty: inner = poly
    mx, my, Mx, My = inner.bounds
    xs, ys = np.meshgrid(np.arange(mx, Mx, 0.6), np.arange(my, My, 0.6))
    pts = [(x, y) for x, y in zip(xs.ravel(), ys.ravel()) if inner.contains(Point(x, y))][:4000]
    if not pts: return [150, 90, 70]
    P_ = np.array(pts); c = ((P_[:, 0] - X0) / (X1 - X0) * ow).astype(int).clip(0, ow - 1); r = ((Y1 - P_[:, 1]) / (Y1 - Y0) * oh).astype(int).clip(0, oh - 1)
    px = ORT[r, c].astype(float); lum = px.mean(1)
    px = px[(lum > np.percentile(lum, 25)) & (lum < np.percentile(lum, 95))] if len(px) > 20 else px   # be šešėlių ir blizgesio
    return [int(v) for v in np.median(px, axis=0)]


for lid, f in feats.items():
    g = shape(f['geometry']).buffer(0)
    if not g.intersects(box) or g.area < 12: continue
    g = g.intersection(box)
    polys = list(g.geoms) if isinstance(g, MultiPolygon) else [g]
    pi = info.get(lid, {})
    seed = rng.random()
    style = 0
    for (x, y), use in BPT:
        if g.contains(Point(x, y)): style = USE.get(use, 0); break
    for poly in polys:
        if poly.area < 8 or not isinstance(poly, Polygon): continue
        poly = poly.simplify(0.25)
        z0 = pi.get('z0min') or float(np.percentile(sample(DTM, *np.array(poly.exterior.coords).T), 10))
        inner = poly.buffer(-0.7)
        if inner.is_empty: inner = poly.buffer(-0.3)
        if inner.is_empty: continue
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
        zi = sample(DSMs, allp[:, 0], allp[:, 1])
        ctr = np.array(inner.representative_point().coords[0])
        vec = ctr - bpts; vec /= np.maximum(np.linalg.norm(vec, axis=1, keepdims=True), 1e-6)
        q = bpts + vec * 0.8
        zin = zi[len(bpts):] if len(allp) > len(bpts) + 3 else sample(DSMs, q[:, 0], q[:, 1])
        top = float(np.percentile(zin, 99.5)) if len(zin) else (pi.get('zt') or z0 + 6)
        eave = max(z0 + 2.5, min(float(np.percentile(zin, 15)), top - 0.5))
        # ---- bokštai: aukštos siauros vietos pastato viduje → atskira prizmė su smaile ----
        towers = []
        r0, c0 = rowcol(TR, mx, My); r1, c1 = rowcol(TR, Mx, my)
        r0, c0 = max(0, r0 - 1), max(0, c0 - 1); r1, c1 = min(H - 1, r1 + 1), min(W - 1, c1 + 1)
        if r1 > r0 + 2 and c1 > c0 + 2:
            sub = DSMr[r0:r1 + 1, c0:c1 + 1]
            wtr = rasterio.windows.transform(rasterio.windows.Window(c0, r0, c1 - c0 + 1, r1 - r0 + 1), TR)
            msk = rasterize([poly.buffer(-0.3)], out_shape=sub.shape, transform=wtr).astype(bool)
            body = np.percentile(sub[msk], 80) if msk.sum() > 20 else top
            hi = msk & (sub > max(eave + 9, body + 7))
            lab, nl = ndimage.label(hi)
            for k in range(1, nl + 1):
                cells = np.argwhere(lab == k); area = len(cells) * 0.25
                if area < 5 or area > 420 or area > 0.45 * poly.area: continue
                xs = wtr.c + (cells[:, 1] + .5) * wtr.a; ys = wtr.f + (cells[:, 0] + .5) * wtr.e
                hull = shapely.MultiPoint(np.stack([xs, ys], 1)).convex_hull.buffer(0.6, join_style=2)
                rect = hull.minimum_rotated_rectangle
                fp = (rect if rect.area < hull.area * 1.35 else hull.simplify(0.4)).intersection(poly)
                if fp.is_empty or not isinstance(fp, Polygon): continue
                ttop = float(sub[lab == k].max())
                spire = float(np.clip(1.3 * np.sqrt(fp.area), 3, 0.45 * (ttop - z0)))
                towers.append((fp, ttop - spire, ttop))
        if towers:
            # stogas be bokštų: viršus ribojamas aukščiausia ne bokšto dalimi
            tmask = np.zeros(len(allp), bool)
            for fp, _, _ in towers:
                tp = prepared.prep(fp.buffer(1.0)); tmask |= np.array([tp.contains(Point(p)) for p in allp])
            rest = zi[~tmask][len(bpts):] if (~tmask).sum() > len(bpts) else zin
            cap = float(np.percentile(rest, 99)) + 0.3 if len(rest) else top
            zi = np.minimum(zi, cap); top = cap
        # švarus stogas pagal LiDAR stogo tipą
        kind = pi.get('r'); kind = 3 if kind is None else (3 if kind in (1, 4) else kind)
        if towers: kind = 3 if kind != 0 else 0
        eave_c = max(z0 + 2.5, z0 + pi['he']) if pi.get('he') and kind != 0 else eave
        top_c = min(top, z0 + pi['h']) if pi.get('h') else top
        if kind == 0: top_c = max(eave_c, float(np.percentile(zin, 60)) if len(zin) else top_c)
        zi = roof_z(allp, poly, kind, pi.get('rs'), pi.get('rk'), eave_c, top_c)
        bz = zi[:len(bpts)].copy()
        eave = eave_c
        rgb = ortho_rgb(poly); RGB[:] = rgb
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
        v = allp[t]
        cr = (v[:, 1, 0] - v[:, 0, 0]) * (v[:, 2, 1] - v[:, 0, 1]) - (v[:, 1, 1] - v[:, 0, 1]) * (v[:, 2, 0] - v[:, 0, 0])
        t[cr < 0] = t[cr < 0][:, [0, 2, 1]]
        fh = floors(eave - z0, style)
        add(loc(allp[:, 0], allp[:, 1], zi), attrs(len(allp), seed, 1, np.zeros(len(allp)), zi - z0, style, fh), t.astype('uint32'))
        k0 = 0
        for ring in rings:
            rc = np.array(ring.segmentize(1.0).coords)[:-1]
            walls(rc, z0 - 1.0, bz[k0:k0 + len(rc)], seed, style, fh, z0); k0 += len(rc)
        ex = np.array(poly.exterior.coords); ccw = poly.exterior.is_ccw
        for a_, b_ in zip(ex[:-1], ex[1:]):
            d = b_ - a_; ln = float(np.hypot(*d))
            if ln < 2.0: continue
            nrm = (np.array([d[1], -d[0]]) if ccw else np.array([-d[1], d[0]])) / ln     # išorinė normalė
            # sienos viršaus profilis (kas ~1 m), tas pats metodas kaip sienoms
            m_ = max(2, int(np.ceil(ln)) + 1); fr = np.linspace(0, 1, m_)
            ep = a_ + np.outer(fr, d) - nrm * 0.8
            zp = roof_z(a_ + np.outer(fr, d), poly, kind, pi.get('rs'), pi.get('rk'), eave_c, top_c)
            WALLS.append({'a': [round(float(a_[0]), 2), round(float(a_[1]), 2)], 'b': [round(float(b_[0]), 2), round(float(b_[1]), 2)],
                          'n': [round(float(nrm[0]), 4), round(float(nrm[1]), 4)], 'z0': round(z0, 2), 'zt': round(float(zp.max()), 2),
                          'zp': [round(float(v), 2) for v in zp], 'st': style})
        # bokštai: sienos iki smailės pradžios + piramidinė smailė
        for fp, shaft, ttop in towers:
            rc = np.array(fp.exterior.coords)[:-1]
            walls(rc, z0 - 1.0, shaft, seed, 4, 4.0 if style != 2 else 6.0, z0)
            cx, cy = fp.centroid.x, fp.centroid.y; n = len(rc)
            pts = np.vstack([loc(rc[:, 0], rc[:, 1], np.full(n, shaft)), loc([cx], [cy], [ttop])])
            ccw = Polygon(rc).exterior.is_ccw
            tt = np.array([[a, (a + 1) % n, n] if ccw else [a, n, (a + 1) % n] for a in range(n)], dtype='uint32')
            # stogelis ant prizmės (kad nebūtų skylės, jei smailė siauresnė)
            add(pts, attrs(n + 1, seed, 2, np.zeros(n + 1), np.r_[np.full(n, shaft), ttop] - z0, 4, 4.0), tt)
            ntow += 1
        nb += 1

Pa = np.vstack(P); Ca = np.vstack(C); Ia = np.vstack(I).astype('uint32')
# suspausta: padėtis Int16 (x, z – 5 cm, y – 2 cm); Uint8: atsitiktinis sk., dalis, stilius, aukšto aukštis (×20); Int16: sienos u, aukštis
qp = np.stack([np.round(Pa[:, 0] * 20), np.round(Pa[:, 1] * 50), np.round(Pa[:, 2] * 20)], 1).astype('int16')
q8 = np.stack([np.round(Ca[:, 0] * 255), Ca[:, 1], Ca[:, 4], np.clip(np.round(Ca[:, 5] * 20), 0, 255), Ca[:, 6], Ca[:, 7], Ca[:, 8], np.zeros(len(Ca))], 1).astype('uint8')
q16 = np.stack([np.clip(np.round(Ca[:, 2] * 20), -32767, 32767), np.clip(np.round(Ca[:, 3] * 50), -32767, 32767)], 1).astype('int16')
pad = lambda b: b + b'\0' * (-len(b) % 4)
with open(os.path.join(OUT, 'pastatai.bin'), 'wb') as f:
    f.write(pad(qp.tobytes())); f.write(pad(q8.tobytes())); f.write(pad(q16.tobytes())); f.write(Ia.tobytes())
print('bokštų', ntow, 'sienų fasadams', len(WALLS))
json.dump(WALLS, open(os.path.join(OUT, 'sienos.json'), 'w'))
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
