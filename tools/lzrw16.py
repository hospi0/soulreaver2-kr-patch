# -*- coding: utf-8 -*-
"""소울 리버 2 (PS2) BIGFILE 압축 풀기 — CDLOADER.IRX 심볼 lzrw1_decompress16b(0xB4) 그대로 옮김(2026-12-13).
압축 항목 = {u32 덩어리 길이 n, 덩어리 n B}… (4바이트 정렬 — 표본 40개로 확정, 2·1 정렬은 30/40), 덩어리 = 출력 최대 64 KB.
덩어리: u16 L(머리 포함 제어 끝) · 제어 바이트 [2, L) · 리터럴 2바이트 흐름 [짝수 올림(L), …).
 제어 b<0x80: 리터럴 b+1 개(2 B 단위) 복사.
 b≥0x80: v = b<<8 | 다음 바이트; v&0x4000 → 길이 (v&0x3FFF)>>4, 거리 v&0xF ; 아니면 길이 (v&0x3FFF)>>11, 거리 v&0x7FF
   → 출력 − 거리×2 에서 (길이+2) 개(2 B 단위) 복사(겹침 허용)."""
import struct


def chunk(c):
    L, = struct.unpack_from('<H', c, 0)
    p, end = 2, L
    lit = (L + 1) & ~1
    out = bytearray()
    while p < end:
        b = c[p]; p += 1
        if b & 0x80:
            v = (b << 8) | c[p]; p += 1
            if v & 0x4000: n, d = (v & 0x3FFF) >> 4, v & 0xF
            else: n, d = (v & 0x3FFF) >> 11, v & 0x7FF
            s = len(out) - 2 * d
            for _ in range(n + 2):
                out += out[s:s + 2]; s += 2
        else:
            out += c[lit:lit + 2 * (b + 1)]; lit += 2 * (b + 1)
    return bytes(out)


def decompress(d, usize):
    out = bytearray(); p = 0
    while len(out) < usize:
        n, = struct.unpack_from('<I', d, p); p += 4
        out += chunk(d[p:p + n]); p += n
        p += -p % 4
    assert len(out) >= usize, (len(out), usize)
    return bytes(out[:usize])
