# -*- coding: utf-8 -*-
"""소울 리버 2 (PS2) .str 소리 흐름 풀기(2026-12-13): 머리 0x800(+0 표본율 u32, +0xC 1 = 반복/음악), 뒤는 SPU ADPCM 16 B 덩어리(28 표본).
검증: mobcra01 받아쓰기 = 리마스터 대사와 같음."""
import struct
import numpy as np
F0 = [0, 60, 115, 98, 122]; F1 = [0, 0, -52, -55, -60]


def info(x):
    rate, _, _, loop = struct.unpack_from('<4I', x, 0)
    return rate, loop


def decode(x, start=0x800):
    d = np.frombuffer(x[start:start + (len(x) - start) // 16 * 16], np.uint8).reshape(-1, 16)
    out = np.zeros(len(d) * 28, np.int32); s1 = s2 = 0; k = 0
    for blk in d:
        sh = int(blk[0] & 15); fl = min(4, int(blk[0] >> 4))
        nib = np.empty(28, np.int32); nib[0::2] = blk[2:] & 15; nib[1::2] = blk[2:] >> 4
        nib = np.where(nib >= 8, nib - 16, nib) << 12
        for v in nib:
            v = (int(v) >> sh) + ((s1 * F0[fl] + s2 * F1[fl] + 32) >> 6)
            v = max(-32768, min(32767, v)); s2, s1 = s1, v; out[k] = v; k += 1
    return out.astype(np.int16)
