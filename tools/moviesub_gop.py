# -*- coding: utf-8 -*-
r"""GOP 하나씩 원본 크기에 맞춰 인코딩(2026-12-17, 소울 리버 2 동영상 끊김 고침).
예전 방식(자막 묶음 전체를 평균 비트율로)은 장면 난이도에 따라 영상 바이트가 원본보다 최대 2.2초 늦게 와서 재생기가 멈칫함
→ GOP 마다 고정 양자화 값을 찾아 원본 GOP 바이트 이하로 맞추고, 남는 자리는 «원본 그림 시작 위치»에 맞춰 0 으로 나눠 넣음."""
import os, re, subprocess
from concurrent.futures import ThreadPoolExecutor
FF = r'C:/claude/utils/ffmpeg-9.0.1-essentials_build/bin/ffmpeg.exe'
PIC = b'\x00\x00\x01\x00'; GOP = b'\x00\x00\x01\xb8'


def starts(es):
    """그림마다 시작(첫 그림은 0 — 시퀀스·GOP 머리 포함)"""
    out = []; i = 0
    while (i := es.find(PIC, i)) >= 0: out.append(i); i += 4
    out[0] = 0
    return out


def enc_q(raw, q, il, n):
    cmd = [FF, '-v', 'error', '-f', 'rawvideo', '-pix_fmt', 'yuv420p', '-s', '640x480', '-r', '30000/1001', '-i', '-',
           '-threads', '1', '-c:v', 'mpeg2video', '-pix_fmt', 'yuv420p', '-q:v', '%.3f' % q, '-maxrate', '9000k', '-bufsize', str(112 * 16384),
           '-g', str(max(n, 15)), '-bf', '2', '-sc_threshold', '1000000000', '-flags', '+cgop+ilme+ildct' if il else '+cgop',
           '-mpv_flags', '+strict_gop', '-qmin', '1', '-intra_vlc', '1', '-dc', '9', '-fps_mode', 'passthrough']
    if il: cmd += ['-vf', 'setfield=bff', '-alternate_scan', '1']
    return subprocess.run(cmd + ['-f', 'mpeg2video', '-'], input=raw, capture_output=True, check=True).stdout


def fit(frames, orig, il, T=None):
    raw = b''.join(f.tobytes() for f in frames); n = len(frames); T = T or len(orig)
    lo, hi = 1.0, 31.0; best = None; bq = None          # 크기는 q 가 클수록 작음
    for _ in range(8):
        q = (lo * hi) ** 0.5; e = enc_q(raw, q, il, n)
        if len(e) <= T:
            if best is None or len(e) > len(best): best, bq = e, q
            hi = q
            if len(e) >= T * 0.985: break
        else: lo = q
    assert best is not None, 'GOP 크기 못 맞춤'
    e = bytearray(best)
    assert e.count(PIC) == n and e.count(GOP) == 1, ('그림·GOP 수', e.count(PIC), n, e.count(GOP))
    a, b = e.find(GOP) + 4, orig.find(GOP) + 4
    tc = int.from_bytes(orig[b:b + 4], 'big') & 0xFFFFFF80; fl = int.from_bytes(e[a:a + 4], 'big') & 0x7F
    e[a:a + 4] = (tc | fl).to_bytes(4, 'big')            # 시간 부호는 원본 것
    e = bytes(e); so, sn = [x * T // len(orig) for x in starts(orig)], starts(e) + [len(e)]
    pad = T - len(e); out = bytearray()
    for k in range(n):
        if k:                                            # 원본보다 이르면 원본 위치까지 0
            z = max(0, min(pad, so[k] - len(out))); out += bytes(z); pad -= z
        out += e[sn[k]:sn[k + 1]]
    out += bytes(pad); assert len(out) == T
    return bytes(out), len(e) / T, bq


QMAX = 6.0


def budget(jobs, il):
    """GOP 마다 바이트 예산. 검은 장면처럼 원본이 너무 작아 양자화 QMAX 로도 안 들어가는 GOP 는 이웃의 남는 자리를 빌린다
    (앞쪽 먼저 — 데이터가 일찍 오는 쪽이라 안전). 모자라면 None."""
    with ThreadPoolExecutor(max(2, (os.cpu_count() or 8) - 4)) as ex:
        need = list(ex.map(lambda j: int(len(enc_q(b''.join(f.tobytes() for f in j[0]), QMAX, il, len(j[0]))) * 1.01) + 64, jobs))
    T = [len(j[1]) for j in jobs]; n = len(T)
    for i in range(n):
        for d in [j for j in range(i - 1, -1, -1)] + [j for j in range(i + 1, min(n, i + 4))]:
            lack = need[i] - T[i]
            if lack <= 0: break
            g = min(lack, max(0, T[d] - need[d])); T[d] -= g; T[i] += g
        if T[i] < need[i]: return None
    return T


def fit_all(jobs, il, T):
    with ThreadPoolExecutor(max(2, (os.cpu_count() or 8) - 4)) as ex:
        return list(ex.map(lambda jt: fit(jt[0][0], jt[0][1], il, jt[1]), zip(jobs, T)))
