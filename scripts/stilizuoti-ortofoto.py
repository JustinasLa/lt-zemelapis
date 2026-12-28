#!/usr/bin/env python3
"""Stilizuotas žemės paviršius 3D senamiesčiui (Aesthetic City tipo išvaizda): iš ortofoto paimamas tik švelnus šviesumas
(šešėliai užpildomi morfologiniu uždarymu), jis paverčiamas tarp asfalto pilkos ir šviesaus grindinio; žalia – kur LiDAR
augmenijos aukštis > 1 m (parkai, skverai). Naudojimas: python3 scripts/stilizuoti-ortofoto.py <ortofoto.jpg> <išvestis.jpg> [chm.tif bbox x0,y0,x1,y1]"""
import sys, cv2, numpy as np
src, dst = sys.argv[1:3]
im = cv2.imread(src); h, w = im.shape[:2]
g = cv2.cvtColor(im, cv2.COLOR_BGR2GRAY).astype(np.float32)
k = max(5, int(w / 260)) | 1
L = cv2.morphologyEx(g, cv2.MORPH_CLOSE, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (k, k)))   # šešėliai užpildomi
L = cv2.GaussianBlur(L, (0, 0), k / 2)
t = np.clip((L - np.percentile(L, 10)) / (np.percentile(L, 90) - np.percentile(L, 10) + 1e-6), 0, 1)
t = np.round(t * 3) / 3                                                                           # 4 lygiai – lygios plokštumos
t = cv2.GaussianBlur(t, (0, 0), 2)
A = np.array([150, 152, 156], np.float32); B = np.array([232, 224, 208], np.float32)              # asfaltas → grindinys (RGB)
out = A + (B - A) * t[..., None]
green = np.zeros((h, w), np.float32)
if len(sys.argv) > 4:
    import rasterio
    from rasterio.merge import merge
    from rasterio.enums import Resampling
    x0, y0, x1, y1 = map(float, sys.argv[4].split(','))
    srcs = [rasterio.open(p) for p in sys.argv[3].split(':')]
    chm, _ = merge(srcs, bounds=(x0, y0, x1, y1), res=((x1 - x0) / w, (y1 - y0) / h), nodata=0, resampling=Resampling.bilinear)
    c = np.nan_to_num(chm[0])[:h, :w]
    if c.shape != (h, w): c = cv2.resize(c, (w, h))
    green = (cv2.GaussianBlur((c > 1.0).astype(np.float32), (0, 0), 3) > 0.45).astype(np.float32)
hsv = cv2.cvtColor(cv2.medianBlur(im, 7), cv2.COLOR_BGR2HSV).astype(int)
green = np.maximum(green, ((hsv[..., 0] >= 32) & (hsv[..., 0] <= 90) & (hsv[..., 1] > 50) & (hsv[..., 2] > 50)).astype(np.float32))
green = cv2.GaussianBlur(cv2.medianBlur((green * 255).astype(np.uint8), 7).astype(np.float32) / 255, (0, 0), 1.5)
G = np.array([150, 186, 112], np.float32)
out = out * (1 - green[..., None]) + G * green[..., None]
cv2.imwrite(dst, np.clip(out[..., ::-1], 0, 255).astype(np.uint8), [cv2.IMWRITE_JPEG_QUALITY, 88])
print(dst, 'žalia dalis', round(float((green > .5).mean()), 3))
