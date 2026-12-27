#!/usr/bin/env python3
"""Herbai savo serveryje: pagal data/herbai.json (Wikidata QID → Wikimedia miniatiūros kelias) atsisiunčia kiekvieną herbą
(240 px), nuima baltą foną, liečiantį paveikslėlio kraštus (balta herbo viduje lieka), ir išsaugo data/herbai/<QID>.png.
Sąrašas data/herbai/index.json – kurie herbai turimi (svetainė juos krauna iš savo domeno, kitus – iš Wikimedia).
Paleidžia GitHub Actions (.github/workflows/herbai.yml), nes darbo aplinkoje Wikimedia nepasiekiama.
Naudojimas: python3 scripts/herbai.py [--visi]   (be --visi – tik dar neatsisiųsti)
"""
import io, json, os, sys, time, urllib.request
import numpy as np
from PIL import Image
from scipy import ndimage

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')
OUT = os.path.join(ROOT, 'data', 'herbai')
UA = {'User-Agent': 'lt-zemelapis.lt herbu atsisiuntimas (lt.zemelapis@gmail.com)'}


def clear_white(im):
    a = np.array(im.convert('RGBA'))
    white = (a[..., 3] > 200) & (a[..., :3].min(axis=2) > 232)
    lab, n = ndimage.label(white)
    edge = set(np.unique(np.concatenate([lab[0], lab[-1], lab[:, 0], lab[:, -1]]))) - {0}
    bg = np.isin(lab, list(edge))
    if bg.sum() < a.shape[0] * a.shape[1] * 0.03:
        return im.convert('RGBA'), False
    a[bg, 3] = 0
    # švelnūs kraštai: šviesūs taškai šalia pašalinto fono – pusiau permatomi
    near = ndimage.binary_dilation(bg) & ~bg
    lum = a[..., :3].min(axis=2).astype(float)
    soft = near & (lum > 205)
    a[soft, 3] = (a[soft, 3] * np.clip((255 - lum[soft]) / 50, 0, 1)).astype(np.uint8)
    return Image.fromarray(a), True


def main():
    os.makedirs(OUT, exist_ok=True)
    src = json.load(open(os.path.join(ROOT, 'data', 'herbai.json')))
    force = '--visi' in sys.argv
    have, cleared, fail = [], 0, []
    for qid, path in sorted(src.items()):
        fn = os.path.join(OUT, qid + '.png')
        if os.path.exists(fn) and not force:
            have.append(qid); continue
        url = 'https://upload.wikimedia.org/wikipedia/commons/thumb/' + path.replace('/120px-', '/240px-')
        data = None
        for u in (url, 'https://upload.wikimedia.org/wikipedia/commons/thumb/' + path):
            try:
                data = urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=30).read(); break
            except Exception as e:
                err = e; time.sleep(1)
        if data is None:
            fail.append(f'{qid}: {err}'); continue
        im = Image.open(io.BytesIO(data))
        im.thumbnail((240, 240))
        im, c = clear_white(im)
        cleared += c
        im.save(fn, optimize=True)
        have.append(qid)
        time.sleep(0.2)
    json.dump(sorted(have), open(os.path.join(OUT, 'index.json'), 'w'), separators=(',', ':'))
    print(f'Turima {len(have)}/{len(src)}, nuimtas fonas {cleared}, nepavyko {len(fail)}')
    for f in fail[:20]: print('  ', f)


main()
