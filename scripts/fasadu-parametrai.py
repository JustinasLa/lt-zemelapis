#!/usr/bin/env python3
"""Fasadų parametrai iš ištiesintų Mapillary sienų nuotraukų (scripts/fasadai.py su FAS_TILES): nuotraukos naudojamos tik kaip
pavyzdys – fasadas piešiamas švariai naršyklėje. Kiekvienai sienai: tikra spalva, plytos ar tinkas, langų stulpelių ir aukštų
skaičius, langų plotis ir aukštis, arkiniai ar stačiakampiai, pirmo aukšto tipas (vitrinos), karnizas, puošybos lygis.
Naudojimas: python3 scripts/fasadu-parametrai.py <tiles katalogas> <sienos.json> <išvesties json> [LKS94 centras x,y]"""
import json, os, sys, glob
import numpy as np, cv2

TD, WJ, OUT = sys.argv[1:4]
CX, CY = 492600.0, 6084650.0
PXM = 10
walls = json.load(open(WJ))


def period(profile, lo, hi):
    """Pasikartojimo periodas (px) pagal autokoreliaciją intervale [lo, hi]."""
    p = profile - profile.mean()
    if np.allclose(p, 0) or hi <= lo: return None, 0
    ac = np.correlate(p, p, 'full')[len(p) - 1:]; ac /= ac[0] + 1e-9
    k = lo + int(np.argmax(ac[lo:hi])); return k, float(ac[k])


res = []
for fn in sorted(glob.glob(os.path.join(TD, '*.png')), key=lambda f: int(os.path.basename(f)[:-4])):
    wi = int(os.path.basename(fn)[:-4]); wl = walls[wi]
    im = cv2.imread(fn, cv2.IMREAD_UNCHANGED); bgr, m = im[..., :3], im[..., 3] > 0
    h, w = m.shape
    if m.mean() < 0.3 or w < 30: continue
    hsv = cv2.cvtColor(bgr, cv2.COLOR_BGR2HSV).astype(int)
    H_, S_, V_ = hsv[..., 0], hsv[..., 1], hsv[..., 2]
    sky = ((H_ >= 90) & (H_ <= 130) & (S_ > 25) & (V_ > 110)) | ((V_ > 220) & (S_ < 25))
    green = (H_ >= 35) & (H_ <= 85) & (S_ > 60)
    valid = m & ~sky & ~green
    # apatiniai 2,2 m – automobiliai, žmonės: spalvai neimama
    body = valid.copy(); body[h - int(2.2 * PXM):] = False
    if body.sum() < 200: continue
    vmed = np.median(V_[body])
    wallpx = body & (V_ > vmed * 0.72)                      # be langų (tamsūs) – sienos paviršius
    rgb = np.median(bgr[wallpx][:, ::-1], axis=0) if wallpx.sum() > 100 else np.median(bgr[body][:, ::-1], axis=0)
    hs = np.median(H_[wallpx]); ss = np.median(S_[wallpx]); vv = np.median(V_[wallpx])
    # plytos: raudonai ruda, sodri, ir smulki horizontali tekstūra
    gray = cv2.cvtColor(bgr, cv2.COLOR_BGR2GRAY).astype(np.float32)
    gy = np.abs(cv2.Sobel(gray, cv2.CV_32F, 0, 1, ksize=3)); gx = np.abs(cv2.Sobel(gray, cv2.CV_32F, 1, 0, ksize=3))
    brick = bool((hs <= 18 or hs >= 170) and ss > 70 and 60 < vv < 190)
    # langai: tamsūs taškai sienoje (be dangaus ir apatinio aukšto)
    dark = valid & (V_ < vmed * 0.62)
    up = slice(int(0.05 * h), max(int(0.05 * h) + 5, h - int(3.2 * PXM)))
    colp = dark[up].mean(0).astype(float); rowp = dark[:, :].mean(1).astype(float)
    per_c, q_c = period(colp, int(2.0 * PXM), min(int(6.0 * PXM), len(colp) - 1))
    ncols = int(round(w / per_c)) if per_c and q_c > 0.15 else None
    # langų plotis – tamsios dalies dalis viename periode; aukštis – tamsios dalies dalis aukšte
    win_w = float(np.clip(colp.mean() / max(1e-3, colp.max()) * 1.1, 0.25, 0.7)) if ncols else 0.38
    zt = max(wl['zp']); hgt = zt - wl['z0']
    fh = hgt / max(1, round(hgt / (3.9 if wl['st'] == 1 else 3.6)))
    per_r, q_r = period(rowp, int(2.6 * PXM), min(int(6.0 * PXM), len(rowp) - 1))
    if per_r and q_r > 0.2 and 2.6 <= per_r / PXM <= 6.0: fh = hgt / max(1, round(hgt / (per_r / PXM)))
    floors = max(1, int(round(hgt / fh)))
    # arkiniai langai: tamsių dėmių viršutiniai kampai šviesesni nei viršaus vidurys
    n_, lab, st, _ = cv2.connectedComponentsWithStats(dark.astype(np.uint8), 8)
    arch_votes = []; ws = []; hs_ = []
    for k in range(1, n_):
        x, y, bw, bh, ar = st[k]
        if not (0.5 * PXM < bw < 3.5 * PXM and 0.8 * PXM < bh < 4.5 * PXM and ar > 0.35 * bw * bh): continue
        ws.append(bw); hs_.append(bh)
        top = lab[y:y + max(2, bh // 5), x:x + bw] == k
        if top.shape[1] >= 6:
            c3 = top.shape[1] // 3
            corners = (top[:, :c3].mean() + top[:, -c3:].mean()) / 2; mid = top[:, c3:-c3].mean()
            arch_votes.append(mid - corners > 0.25)
    arched = bool(len(arch_votes) >= 3 and np.mean(arch_votes) > 0.5)
    win_h = float(np.clip(np.median(hs_) / PXM / fh, 0.35, 0.75)) if len(hs_) >= 3 else 0.45
    if len(ws) >= 3 and ncols: win_w = float(np.clip(np.median(ws) / (w / ncols), 0.22, 0.7))
    # pirmas aukštas: vitrinos – didelė tamsi dalis 0,6–3 m aukštyje
    g0 = valid[h - int(3.0 * PXM):h - int(0.6 * PXM)]
    shop = bool(g0.sum() > 50 and (dark[h - int(3.0 * PXM):h - int(0.6 * PXM)] & g0).sum() / g0.sum() > 0.35)
    # karnizas: stipri horizontali riba viršutiniame 15 % (ten, kur ne dangus)
    tb = slice(0, max(3, int(0.15 * h)))
    cornice = bool((gy[tb] * valid[tb]).mean() > 1.6 * (gy * valid).mean() + 1e-3)
    # puošyba: briaunų tankis sienos paviršiuje (be langų)
    e = cv2.Canny(cv2.GaussianBlur(bgr, (3, 3), 0), 60, 140) > 0
    deco = float((e & wallpx).sum() / max(1, wallpx.sum()))
    decor = 2 if deco > 0.10 else (1 if deco > 0.05 else 0)
    res.append({'w': wi, 'a': [wl['a'][0] - CX, wl['a'][1] - CY], 'b': [wl['b'][0] - CX, wl['b'][1] - CY], 'n': wl['n'],
                'z0': wl['z0'], 'zp': [wl['zp'][int(round(i))] for i in np.linspace(0, len(wl['zp']) - 1, min(len(wl['zp']), 16))],
                'rgb': [int(v) for v in rgb], 'brick': brick, 'cols': ncols, 'floors': floors, 'fh': round(fh, 2),
                'ww': round(win_w, 2), 'wh': round(win_h, 2), 'arch': arched, 'shop': shop, 'cornice': cornice, 'decor': decor,
                'cov': round(float(m.mean()), 2), '_deco': deco})
# ---- patikimumo taisymai ----
import colorsys
if res:
    dq = np.array([r.pop('_deco', 0) for r in res])
for r in res:
    # spalva: nuotraukos dažnai pavėsyje – ryškumas pakeliamas iki tipiško fasado, atspalvis ir sodrumas išlaikomi
    # pavėsyje nufotografuoti fasadai melsvi (dangaus šviesa) – mėlyna nekeliama virš raudonos ir žalios vidurkio
    rr, gg, bb_ = r['rgb']; bb_ = min(bb_, (rr + gg) / 2); r['rgb'] = [rr, gg, int(bb_)]
    hh, ll, sat = colorsys.rgb_to_hls(*[v / 255 for v in r['rgb']])
    ll = float(np.clip(max(ll, 0.62 if not r['brick'] else 0.42), 0, 0.88)); sat = float(np.clip(sat * 1.15, 0, 0.55))
    r['rgb'] = [int(v * 255) for v in colorsys.hls_to_rgb(hh, ll, sat)]
    L = float(np.hypot(r['b'][0] - r['a'][0], r['b'][1] - r['a'][1]))
    if not r['cols'] or not (2.4 <= L / r['cols'] <= 5.0): r['cols'] = max(1, int(round(L / 3.4)))
if res:
    q1, q2 = np.percentile(dq, [40, 75])
    for r, d in zip(res, dq): r['decor'] = int(2 if d >= q2 else (1 if d >= q1 else 0)); r['cornice'] = r['cornice'] or r['decor'] >= 1
json.dump({'walls': res, 'src': 'Parametrai iš Mapillary gatvės nuotraukų (CC BY-SA 4.0); fasadai piešiami apibendrintai'},
          open(OUT, 'w'), ensure_ascii=False)
print('sienų su parametrais', len(res))
for r in res[:60]:
    print(r['w'], r['rgb'], 'plytos' if r['brick'] else 'tinkas', 'langų', r['cols'], 'aukštų', r['floors'], 'arkos' if r['arch'] else '', 'vitrinos' if r['shop'] else '', 'karnizas' if r['cornice'] else '', 'puošyba', r['decor'])
