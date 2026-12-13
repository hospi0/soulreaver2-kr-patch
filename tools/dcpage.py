# -*- coding: utf-8 -*-
"""다크 크로니클 대본 쪽 그림(PS2English\\dc<장>_<쪽>.raw, 21장 153쪽) 풀기 — 2026-12-13 확정.
'!WAR' 머리 0x80 · +0x80 소머리 0x10 · 팔레트 256×u16(1555, CSM1 순서) @0x90 · 화소 @0x290:
 조각(2의 거듭제곱, 최대 256: 세로 256·128·64 × 가로 256·256) 행 우선, 조각마다 [GIF 머리 16 B][w×h B].
 조각 화소 = PSMCT32 (w/2 × h/2) 선형으로 올려 PSMT8 (w × h) 로 읽는 배치(EE 0x171BF0 업로드 고리, 포인터 += w·h + 0x10).
 검증: dc2_2 풀기 = 하스피 스샷 2쪽과 같은 글."""
import os, sys, struct
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import gsmem, bighash2 as H, bigfile2 as B, lzrw16

CS = np.array([(i & 0xE7) | ((i & 0x08) << 1) | ((i & 0x10) >> 1) for i in range(256)])
NAMES = [(c, p) for c, n in [(1, 7), (2, 11), (3, 11), (4, 2), (5, 12), (6, 8), (7, 7), (8, 2), (9, 14), (10, 7), (11, 5), (12, 7),
                              (13, 4), (14, 9), (15, 14), (16, 7), (17, 2), (18, 7), (19, 5), (20, 3), (21, 9)] for p in range(1, n + 1)]


def bands(n):
    out = []; s = 0; step = 256
    while s < n:
        while step > n - s: step //= 2
        out.append((s, step)); s += step
    return out


def decode(x):
    w, h = struct.unpack_from('<II', x, 0x14)
    pal = np.array([(((p & 31) * 255) // 31, (((p >> 5) & 31) * 255) // 31, (((p >> 10) & 31) * 255) // 31, 255 if p & 0x8000 else 0)
                    for p in struct.unpack_from('<256H', x, 0x90)], np.uint8)[CS]
    img = np.zeros((h, w), np.uint8); p = 0x290
    for y0, th in bands(h):
        for x0, tw in bands(w):
            raw = x[p + 0x10:p + 0x10 + tw * th]; p += tw * th + 0x10
            m = gsmem.ct32_write(raw, 0, max(1, (tw // 2) // 64), tw // 2, th // 2, size=1 << 20)
            img[y0:y0 + th, x0:x0 + tw] = gsmem.psmt8(m, 0, max(2, tw // 64), tw, th)
    assert p == len(x), (hex(p), hex(len(x)))
    return img, pal


def load(f, E, c, p):
    e = E[H.h('PS2English\\dc%d_%d.raw' % (c, p))]
    d = B.raw(f, e)
    return lzrw16.decompress(d, e[1]) if e[3] else d


if __name__ == '__main__':
    from PIL import Image
    out = os.path.join(os.path.dirname(HERE), 'work', 'dc_pages'); os.makedirs(out, exist_ok=True)
    f = open(B.ISO, 'rb'); E = {e[0]: e for e in B.entries(f)}
    for c, p in NAMES:
        img, pal = decode(load(f, E, c, p))
        Image.fromarray(pal[img][:, :, :3]).save(os.path.join(out, 'dc%02d_%02d.png' % (c, p)))
    print('%d쪽 →' % len(NAMES), out)
