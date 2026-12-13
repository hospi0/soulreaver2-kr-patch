# -*- coding: utf-8 -*-
"""소울 리버 2 (PS2 USA v2.00) BIGFILE.DAT 머리(2026-12-13 실측).
u32 개수 N · u32 해시[N](오름차순) · {u32 풀린 크기, u32 오프셋(BIGFILE 기준 바이트), u32 압축 크기(0 = 무압축)}[N].
※ 1편(DC) BIGFILE 과 다른 형식 — 가설 이식 금지."""
import struct
ISO = r'C:\claude\roms\ps2\Legacy of Kain - Soul Reaver 2 (USA) (v2.00).iso'
BIG_LBA, BIG_SIZE = 1545028, 1411305472


def entries(f):
    f.seek(BIG_LBA * 2048); n, = struct.unpack('<I', f.read(4))
    hs = struct.unpack('<%dI' % n, f.read(4 * n))
    E = [struct.unpack_from('<3I', f.read(12)) for _ in range(n)]
    return [(h, u, o, c) for h, (u, o, c) in zip(hs, E)]


def raw(f, e):
    h, u, o, c = e
    f.seek(BIG_LBA * 2048 + o); return f.read(c or u)
