# -*- coding: utf-8 -*-
"""소울 리버 2 (PS2) BIGFILE 경로 해시 — 실행 파일 0x173458 그대로(2026-12-13).
확장자(마지막 '.' 뒤)가 표 0x2E8A58 {drm vrm raw mus sam smf snf str} 에 있으면 번호 e, 끝 4자(.xxx) 떼고; 없으면 전체, e=0.
끝 글자부터 앞으로: 소문자 → 대문자, v = (부호 바이트 − 0x1A) << (7k+3), h ^= v, k = (k+1) % 4.  해시 = h | e."""
EXTS = ['drm', 'vrm', 'raw', 'mus', 'sam', 'smf', 'snf', 'str']


def h(path):
    b = path.encode('latin1')
    n = len(b) - 1; e = 0
    if b'.' in b:
        x = b[b.index(b'.') + 1:].decode('latin1').lower()
        for i, s in enumerate(EXTS):
            if x == s: e = i; n = len(b) - 5; break
    v = k = 0
    for i in range(n, -1, -1):
        c = b[i]
        if 0 <= c - 0x61 <= 25: c &= 0xDF
        c = c - 256 if c >= 128 else c
        v ^= ((c - 0x1A) << (7 * k + 3)) & 0xFFFFFFFF
        k = (k + 1) % 4
    return (v | e) & 0xFFFFFFFF


if __name__ == '__main__':
    import sys
    for p in sys.argv[1:]: print(hex(h(p)), p)
