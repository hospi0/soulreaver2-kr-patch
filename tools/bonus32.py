# -*- coding: utf-8 -*-
"""특전 512×448 32비트 '!WAR'(종류 3) 풀기·만들기(2026-12-13): 머리 0x80 · 조각(세로 256·128·64 × 가로 256·256) 행 우선, 조각마다 [GIF 16 B][RGBA w·h·4]."""
import os, sys, struct
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import dcpage, bighash2 as H, bigfile2 as B, lzrw16


def load(f, E, path):
    e = E[H.h(path)]; d = B.raw(f, e)
    return lzrw16.decompress(d, e[1]) if e[3] else d


def decode(x):
    w, h = struct.unpack_from('<II', x, 0x14); img = np.zeros((h, w, 4), np.uint8); p = 0x80
    for y0, th in dcpage.bands(h):
        for x0, tw in dcpage.bands(w):
            img[y0:y0 + th, x0:x0 + tw] = np.frombuffer(x[p + 0x10:p + 0x10 + tw * th * 4], np.uint8).reshape(th, tw, 4); p += tw * th * 4 + 0x10
    assert p == len(x)
    return img


def encode(img, orig):
    """원본 raw 의 머리·GIF 머리를 그대로 두고 화소만 바꿈 → 같은 크기"""
    out = bytearray(orig); h, w = img.shape[:2]; p = 0x80
    for y0, th in dcpage.bands(h):
        for x0, tw in dcpage.bands(w):
            out[p + 0x10:p + 0x10 + tw * th * 4] = np.ascontiguousarray(img[y0:y0 + th, x0:x0 + tw]).tobytes(); p += tw * th * 4 + 0x10
    return bytes(out)
