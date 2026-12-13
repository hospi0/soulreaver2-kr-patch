# -*- coding: utf-8 -*-
r"""PSS 동영상 소리 꺼내기 (2026-12-13) — 0xBD PES(부스트림 머리 4 B «ff a0 00 00» 다음) 이어 붙임
   → 'SShd'(0x18: 종류 u32, 표본율 u32, 채널 u32, 인터리브 u32 …) + 'SSbd'(크기) + 본문.
   종류 1 = 16비트 PCM(작은 끝) · 채널마다 인터리브 0x200 B 번갈아.

  python tools/pss_audio.py <입력.PSS> <출력.wav> [--mono16k]
"""
import struct, sys, wave
import numpy as np
sys.path.insert(0, 'C:/claude/project/san11-kr-patch/tools')
from pss_remux import packs


def audio_raw(d):
    pes, _ = packs(d)
    out = bytearray()
    for q, sid, L in pes:
        if sid == 0xbd:
            hl = d[q + 8]; body = d[q + 9 + hl:q + 6 + L]
            assert body[1] == 0xa0, body[:4].hex()
            out += body[4:]
    return bytes(out)


def decode(d, be=False):
    a = audio_raw(d)
    assert a[:4] == b'SShd'
    hl = struct.unpack('<I', a[4:8])[0]
    typ, rate, ch, il = struct.unpack('<4I', a[8:24])
    p = 8 + hl
    assert a[p:p + 4] == b'SSbd'
    size = struct.unpack('<I', a[p + 4:p + 8])[0]
    body = a[p + 8:p + 8 + size]
    assert typ == 1, typ
    blk = il * ch
    n = len(body) // blk
    x = np.frombuffer(body[:n * blk], dtype='>i2' if be else '<i2').reshape(n, ch, il // 2)
    x = x.transpose(0, 2, 1).reshape(-1, ch)
    return rate, x


if __name__ == '__main__':
    d = open(sys.argv[1], 'rb').read()
    rate, x = decode(d)
    if '--mono16k' in sys.argv:
        from scipy.signal import resample_poly
        m = x.astype(np.float32).mean(1)
        m = resample_poly(m, 1, rate // 16000)
        x = np.clip(m, -32768, 32767).astype('<i2')[:, None]; rate = 16000
    w = wave.open(sys.argv[2], 'wb'); w.setnchannels(x.shape[1]); w.setsampwidth(2); w.setframerate(rate)
    w.writeframes(x.astype('<i2').tobytes()); w.close()
    print(sys.argv[1], rate, x.shape, '%.1f s' % (len(x) / rate))
