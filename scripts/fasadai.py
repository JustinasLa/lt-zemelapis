#!/usr/bin/env python3
"""Tikri fasadai iš Mapillary gatvės nuotraukų (CC BY-SA 4.0) Kauno senamiesčio 3D bandymui.
Kiekvienai išorinei sienai (scripts/senamiestis3d.py → sienos.json) ieškoma nuotraukų, kuriose ji matosi: kameros padėtis ir
pasukimas – Mapillary SfM (computed_geometry, computed_rotation), kameros aukštis – LiDAR žemė + 2 m, uždengimas tikrinamas
LiDAR paviršiumi (DSM: kiti pastatai, medžiai). Sienos taškai projektuojami į nuotrauką (perspektyvinė / 360° kamera),
renkama tiesiausiai ir arčiausiai mačiusi nuotrauka; kur nematyti – sienos tikra vidutinė spalva iš matytų vietų.
Išvestis: <katalogas>/fasadai-<n>.jpg (atlasai) ir fasadai.json (sienų keturkampiai, atlaso koordinatės, spalvos, autoriai).
Naudojimas: python3 scripts/fasadai.py <mapillary katalogas> <s3d katalogas (sienos.json)> <išvestis>"""
import json, math, os, sys, glob
import numpy as np, cv2, rasterio
from rasterio.merge import merge
from rasterio.transform import rowcol
from scipy import ndimage
from pyproj import Transformer

MLY, S3D, OUT = sys.argv[1:4]; os.makedirs(OUT, exist_ok=True)
WORK = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), '..', 'lt-zemelapis-lidar')
X0, Y0, X1, Y1 = 491950, 6084250, 493250, 6085050
CX, CY = (X0 + X1) / 2, (Y0 + Y1) / 2
SHEETS = ['58_36_02', '58_36_03', '58_36_04', '58_37_22', '58_37_23', '58_37_24']
PXM = 10                 # tekselių metre
MAXD = 60                # kamera ne toliau nei 45 m nuo sienos
CAMH = 2.0               # kameros aukštis virš žemės


def mosaic(name):
    srcs = [rasterio.open(os.path.join(WORK, 'lapai', s, name)) for s in SHEETS]
    a, tr = merge(srcs, bounds=(X0 - 60, Y0 - 60, X1 + 60, Y1 + 60), nodata=np.nan)
    return a[0].astype('float32'), tr


DTM, TR = mosaic('dtm.tif'); DSM, _ = mosaic('dsm.tif')
DTM = np.where(np.isnan(DTM), np.nanmedian(DTM), DTM); DSM = np.where(np.isnan(DSM), DTM, DSM)
CHM, _ = mosaic('chm.tif'); CHM = np.nan_to_num(CHM)
# uždengimui – tik pastatai ir statiniai (medžiai nuotraukose dažnai permatomi, o be jų liktų mažai fasadų)
DSMB = np.where(ndimage.maximum_filter(CHM, 3) > 1.5, DTM, DSM)
H, W = DTM.shape


def samp(a, x, y):
    r, c = rowcol(TR, np.asarray(x), np.asarray(y), op=float)
    return ndimage.map_coordinates(a, [np.clip(np.asarray(r) - .5, 0, H - 1), np.clip(np.asarray(c) - .5, 0, W - 1)], order=1, mode='nearest')


def rodrigues(r):
    r = np.asarray(r, float); th = np.linalg.norm(r)
    if th < 1e-12: return np.eye(3)
    k = r / th; K = np.array([[0, -k[2], k[1]], [k[2], 0, -k[0]], [-k[1], k[0], 0]])
    return np.eye(3) + math.sin(th) * K + (1 - math.cos(th)) * K @ K


# ---- kameros ----
meta = json.load(open(os.path.join(MLY, 'mapillary.json')))
byid = {m['id']: m for m in meta['all']}
tf = Transformer.from_crs(4326, 3346, always_xy=True)
cams = []
for iid in meta['picked']:
    m = byid[iid]; fn = os.path.join(MLY, 'img', iid + '.jpg')
    if not os.path.exists(fn) or not m.get('computed_rotation'): continue
    lon, lat = (m.get('computed_geometry') or m['geometry'])['coordinates']
    x, y = tf.transform(lon, lat)
    if not (X0 - 50 < x < X1 + 50 and Y0 - 50 < y < Y1 + 50): continue
    R = rodrigues(m['computed_rotation'])
    fwd = R.T @ np.array([0, 0, 1.0])            # kameros kryptis pasaulyje (rytai, šiaurė, aukštyn)
    heading = (math.degrees(math.atan2(fwd[0], fwd[1])) + 360) % 360
    ca = m.get('computed_compass_angle', m.get('compass_angle'))
    cams.append({'id': iid, 'x': x, 'y': y, 'z': float(samp(DTM, [x], [y])[0]) + CAMH, 'R': R, 'type': m.get('camera_type', 'perspective'),
                 'f': (m.get('camera_parameters') or [0.8])[0], 'k': (m.get('camera_parameters') or [0, 0, 0])[1:3], 'w': m.get('width'), 'h': m.get('height'),
                 'fn': fn, 'dh': (heading - ca + 540) % 360 - 180 if ca is not None else None, 'who': (m.get('creator') or {}).get('username'),
                 't': m.get('captured_at', 0)})
dh = [c['dh'] for c in cams if c['dh'] is not None]
print('kamerų', len(cams), '; SfM krypties ir kompaso skirtumas (mediana, °):', round(float(np.median(np.abs(dh))), 1) if dh else '-')
cxy = np.array([[c['x'], c['y']] for c in cams])
_imgcache = {}


def image(c):
    if c['id'] not in _imgcache:
        if len(_imgcache) > 40: _imgcache.pop(next(iter(_imgcache)))
        _imgcache[c['id']] = cv2.imread(c['fn'], cv2.IMREAD_COLOR)
    return _imgcache[c['id']]


CAL = {}


def project(c, P):
    """P – N×3 taškai (LKS94 x, y, aukštis) → (u, v pikseliais, tinkamumas)."""
    if c['id'] not in CAL:
        dp, dy, sc = calibrate(c); CAL[c['id']] = (round(math.degrees(dp), 1), round(math.degrees(dy), 1), sc)
        c['R'] = rotx(dp) @ c['R0'] @ rotz(dy)
    img = image(c); h, w = img.shape[:2]
    d = np.stack([P[:, 0] - c['x'], P[:, 1] - c['y'], P[:, 2] - c['z']], 1)
    Xc = d @ c['R'].T
    if c['type'] in ('spherical', 'equirectangular'):
        lon = np.arctan2(Xc[:, 0], Xc[:, 2]); lat = np.arctan2(-Xc[:, 1], np.hypot(Xc[:, 0], Xc[:, 2]))
        u = (lon / (2 * np.pi) + 0.5) * w; v = (-lat / np.pi + 0.5) * h
        ok = np.ones(len(P), bool)
    else:
        z = Xc[:, 2]; ok = z > 0.5
        xn, yn = Xc[:, 0] / np.where(ok, z, 1), Xc[:, 1] / np.where(ok, z, 1)
        r2 = xn ** 2 + yn ** 2; k1, k2 = (list(c['k']) + [0, 0])[:2]
        dist = 1 + k1 * r2 + k2 * r2 ** 2
        if c['type'] == 'fisheye':
            th = np.arctan(np.sqrt(r2)); rr = np.sqrt(r2) + 1e-9; dist = th * (1 + k1 * th ** 2 + k2 * th ** 4) / rr
        s = c['f'] * max(w, h)
        u = w / 2 + s * xn * dist; v = h / 2 + s * yn * dist
        ok &= (u >= 0) & (u < w - 1) & (v >= 0) & (v < h - 1) & (np.abs(xn) < 1.5) & (np.abs(yn) < 1.5)
    return u.astype('float32'), v.astype('float32'), ok


def occluded(c, P, wall_n):
    """Ar tarp kameros ir taško yra LiDAR paviršius (kitas pastatas, medis) aukščiau spindulio."""
    occ = np.zeros(len(P), bool)
    for f in (0.12, 0.25, 0.4, 0.55, 0.7, 0.82, 0.9):
        q = np.array([c['x'], c['y'], c['z']]) + (P - [c['x'], c['y'], c['z']]) * f
        # paskutinės atkarpos prie pat sienos netikrinamos (pati siena, karnizai)
        far = np.hypot(P[:, 0] - q[:, 0], P[:, 1] - q[:, 1]) > 1.5
        occ |= far & (samp(DSMB, q[:, 0], q[:, 1]) > q[:, 2] + 0.8)
    return occ


# ---- kiekvienos nuotraukos kalibravimas pagal LiDAR: dangaus ir stogų riba nuotraukoje turi sutapti su apskaičiuota iš DSM ----
AZ = np.radians(np.arange(0, 360, 0.5)); DD = np.arange(3, 260, 1.0)


def skyline(c):
    xs = c['x'] + np.outer(np.sin(AZ), DD); ys = c['y'] + np.outer(np.cos(AZ), DD)
    zs = samp(DSM, xs.ravel(), ys.ravel()).reshape(xs.shape)
    return np.max(np.arctan2(zs - c['z'], DD[None, :]), axis=1)      # aukščiausias kampas kiekvienai krypčiai


def pixel_rays(c, gw, gh):
    img = image(c); h, w = img.shape[:2]
    uu, vv = np.meshgrid((np.arange(gw) + .5) / gw * w, (np.arange(gh) + .5) / gh * h)
    if c['type'] in ('spherical', 'equirectangular'):
        lon = (uu / w - 0.5) * 2 * np.pi; lat = -(vv / h - 0.5) * np.pi
        d = np.stack([np.cos(lat) * np.sin(lon), -np.sin(lat), np.cos(lat) * np.cos(lon)], -1)
    else:
        s_ = c['f'] * max(w, h); xn = (uu - w / 2) / s_; yn = (vv - h / 2) / s_
        if c['type'] == 'fisheye':
            th = np.hypot(xn, yn); ph = np.arctan2(yn, xn)
            d = np.stack([np.sin(th) * np.cos(ph), np.sin(th) * np.sin(ph), np.cos(th)], -1)
        else:
            d = np.stack([xn, yn, np.ones_like(xn)], -1)
    d = d.reshape(-1, 3); return d / np.linalg.norm(d, axis=1, keepdims=True)


def observed_sky(c, gw, gh):
    sm = cv2.resize(image(c), (gw, gh), interpolation=cv2.INTER_AREA)
    hsv = cv2.cvtColor(sm, cv2.COLOR_BGR2HSV).reshape(-1, 3).astype(int)
    hh, ss, vv = hsv[:, 0], hsv[:, 1], hsv[:, 2]
    return ((hh >= 90) & (hh <= 130) & (ss > 25) & (vv > 110)) | ((vv > 215) & (ss < 30))


def rotx(a): ca, sa = math.cos(a), math.sin(a); return np.array([[1, 0, 0], [0, ca, -sa], [0, sa, ca]])
def rotz(a): ca, sa = math.cos(a), math.sin(a); return np.array([[ca, -sa, 0], [sa, ca, 0], [0, 0, 1]])


def calibrate(c):
    gw, gh = (128, 64) if c['type'] in ('spherical', 'equirectangular') else (64, 48)
    sky = observed_sky(c, gw, gh)
    if sky.mean() < 0.03 or sky.mean() > 0.9: return 0, 0, None
    sk = skyline(c); rays = pixel_rays(c, gw, gh)
    best = (-1, 0, 0)
    for dy in np.radians(np.arange(-4, 4.1, 1.0)):
        for dp in np.radians(np.arange(-8, 8.1, 0.5)):
            Rn = rotx(dp) @ c['R0'] @ rotz(dy)
            wd = rays @ Rn                                   # pasaulio kryptys (Rn^T · d)
            az = (np.arctan2(wd[:, 0], wd[:, 1]) + 2 * np.pi) % (2 * np.pi)
            el = np.arctan2(wd[:, 2], np.hypot(wd[:, 0], wd[:, 1]))
            pred = el > sk[(az / np.radians(0.5)).astype(int) % len(sk)]
            if pred.mean() < 0.02: continue
            sc = ((pred & sky).sum() + (~pred & ~sky).sum()) / len(sky)
            if sc > best[0]: best = (sc, dp, dy)
    return best[1], best[2], best[0]


for c in cams: c['R0'] = c['R']

walls = json.load(open(os.path.join(S3D, 'sienos.json')))
# pavyzdžiui – tik sienos nurodytame apskritime (FAS_CENTER="x,y,r" LKS94); FAS_TILES – kiekvienos sienos nuotrauka su kauke (analizei)
_fc = os.environ.get('FAS_CENTER'); TILES = os.environ.get('FAS_TILES')
if _fc:
    fx, fy, fr = map(float, _fc.split(','))
    for wl in walls:
        if np.hypot((wl['a'][0] + wl['b'][0]) / 2 - fx, (wl['a'][1] + wl['b'][1]) / 2 - fy) > fr: wl['skip'] = 1
if TILES: os.makedirs(TILES, exist_ok=True)
print('sienų', len(walls))
tiles = []   # (siena, tekstūra uint8 h×w×3, padengta dalis)
used = {}
for wi, wl in enumerate(walls):
    if wl.get('skip'): continue
    A, B, nrm = np.array(wl['a']), np.array(wl['b']), np.array(wl['n'])
    L = float(np.hypot(*(B - A))); Hh = wl['zt'] - wl['z0']
    if Hh < 2: continue
    nw, nh = max(4, int(L * PXM)), max(4, int(Hh * PXM))
    mid = (A + B) / 2
    dist = np.hypot(*(cxy - mid).T)
    cand = [cams[i] for i in np.where(dist < MAXD)[0] if np.dot(cxy[i] - mid, nrm) > 1.0]
    if not cand: continue
    ss, tt = np.meshgrid((np.arange(nw) + .5) / nw, 1 - (np.arange(nh) + .5) / nh)
    xy = A + np.outer(ss.ravel(), B - A); zz = wl['z0'] + tt.ravel() * Hh
    P = np.stack([xy[:, 0], xy[:, 1], zz], 1)
    best = np.full(len(P), -1.0); tex = np.zeros((len(P), 3), np.float32)
    # pirmiausia geriausia viena nuotrauka (mažiau siūlių), po to užpildoma kitomis
    scored = []
    for c in cand:
        u, v, ok = project(c, P)
        if ok.sum() < len(P) * 0.15: continue
        ray = P - [c['x'], c['y'], c['z']]; rl = np.linalg.norm(ray, axis=1)
        cosang = -(ray[:, 0] * nrm[0] + ray[:, 1] * nrm[1]) / rl
        ok &= cosang > 0.25
        ok &= ~occluded(c, P, nrm)
        if ok.sum() < len(P) * 0.08: continue
        sc = np.where(ok, cosang / (1 + rl / 12), -1)
        scored.append((float(sc[ok].mean() * ok.mean()), c, u, v, ok, sc))
    if not scored: continue
    scored.sort(key=lambda r: -r[0])
    for k, (_, c, u, v, ok, sc) in enumerate(scored[:4]):
        sc = sc * (1.6 if k == 0 else 1.0)      # pirmoji nuotrauka pirmenybinė
        take = ok & (sc > best)
        if not take.any(): continue
        img = image(c)
        col = cv2.remap(img, u.reshape(nh, nw), v.reshape(nh, nw), cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE).reshape(-1, 3).astype(np.float32)
        tex[take] = col[take]; best[take] = sc[take]
        used[c['id']] = c['who']
    cov = float((best > 0).mean())
    if cov < 0.15: continue
    T = tex.reshape(nh, nw, 3); M = (best > 0).reshape(nh, nw)
    if TILES:
        cv2.imwrite(os.path.join(TILES, f'{wi}.png'), np.dstack([np.clip(T, 0, 255).astype(np.uint8), (M * 255).astype(np.uint8)]))
    # neužpildytos vietos – sienos vidutinė spalva (tikra), su švelniu perėjimu
    mean = np.median(T[M], axis=0)
    T[~M] = mean
    T = np.clip(T, 0, 255).astype(np.uint8)
    tiles.append((wi, T, cov, [int(x) for x in mean[::-1]]))
cv = [v for v in CAL.values() if v[2] is not None]
print('kalibruota', len(cv), 'nuotraukų; pakreipimo pataisa (mediana |°|):', float(np.median([abs(v[0]) for v in cv])) if cv else '-', '; atitikimas (mediana):', round(float(np.median([v[2] for v in cv])), 3) if cv else '-')
print('sienų su nuotraukomis', len(tiles), 'iš', len(walls), '; naudota nuotraukų', len(used))

# ---- atlasai (lentynų pakavimas) ----
PAGE = 4096; pages = []; quads = []
tiles.sort(key=lambda t: -t[1].shape[0])
cur = np.zeros((PAGE, PAGE, 3), np.uint8); x = y = rowh = 0
def flush():
    global cur
    pages.append(cur); cur = np.zeros((PAGE, PAGE, 3), np.uint8)
for wi, T, cov, rgb in tiles:
    h, w = T.shape[:2]
    if w > PAGE: T = cv2.resize(T, (PAGE, h)); w = PAGE
    if x + w > PAGE: x = 0; y += rowh + 2; rowh = 0
    if y + h > PAGE: flush(); x = y = rowh = 0
    cur[y:y + h, x:x + w] = T
    wl = walls[wi]
    quads.append({'a': [wl['a'][0] - CX, wl['a'][1] - CY], 'b': [wl['b'][0] - CX, wl['b'][1] - CY], 'n': wl['n'], 'z0': wl['z0'], 'zt': wl['zt'],
                  'p': len(pages), 'uv': [x / PAGE, 1 - (y + h) / PAGE, (x + w) / PAGE, 1 - y / PAGE], 'c': rgb, 'cov': round(cov, 2),
                  'zp': (lambda z: [z[int(round(i))] for i in np.linspace(0, len(z) - 1, min(len(z), 16))])(wl.get('zp') or [wl['zt'], wl['zt']])})
    x += w + 2; rowh = max(rowh, h)
flush()
for i, pg in enumerate(pages):
    used_h = max([q['uv'] for q in quads if q['p'] == i], key=lambda r: 1 - r[1])
    cv2.imwrite(os.path.join(OUT, f'fasadai-{i}.jpg'), pg, [cv2.IMWRITE_JPEG_QUALITY, 82])
json.dump({'quads': quads, 'pages': len(pages), 'authors': sorted({a for a in used.values() if a}),
           'attr': 'Fasadai – Mapillary gatvės nuotraukos (CC BY-SA 4.0), autoriai išvardinti; geometrija – NŽT LiDAR'},
          open(os.path.join(OUT, 'fasadai.json'), 'w'), ensure_ascii=False)
print('atlasų', len(pages), [os.path.getsize(os.path.join(OUT, f'fasadai-{i}.jpg')) // 1024 for i in range(len(pages))], 'KB')
