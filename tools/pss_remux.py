# -*- coding: utf-8 -*-
r"""PSS 영상만 갈아 끼우기 (삼국지11 tools/pss_remux.py 2026-11-21 에서 옮김, 2026-12-13 소울 리버 2:
  GOP 소속은 그림 시작 코드 위치로 판정 — SR2 는 B8 앞에 B3 가 있어 «머리 포함 시작»으로 재면 I 가 앞 GOP 로 세어짐. 원본 왕복 동일 검산).

원본 구조(m04 실측): 16 KB 팩(0x000001BA) 안에 4 KB PES — 영상 0xE0, 소리 0xBD(그대로 둠), 패딩 0xBE.
  영상 PES 머리 = 83 xx 0a + 10 B(PTS/DTS 또는 0xFF 채움) → 본문 4077 B 고정.
방법: 원래 팩·PES 배치를 그대로 두고 **영상 PES 본문 자리에 새 ES 를 차례로 채운다**.
  PTS/DTS 는 새 ES 의 그림 시작 위치 기준으로 다시 쓴다(그 PES 본문에서 처음 시작하는 그림의 것, 없으면 플래그 0 + 0xFF).
  새 ES 가 짧으면 남는 영상 PES 는 패딩(0xBE)로. 길면 실패(원래 크기 넘김 금지).
  PTS 시작값·프레임 간격은 원본 첫 영상 PTS·DTS 에서.

  python tools/pss_remux.py <원본.pss> <새.m2v> <출력.pss>
"""
import struct, sys

FRAME = 3003            # 29.97 fps 의 90 kHz 틱


def packs(d):
    """[(pes 시작, stream id, 길이)]"""
    out = []; p = 0
    while p < len(d) - 4 and d[p:p + 4] == b'\x00\x00\x01\xba':
        q = p + 14 + (d[p + 13] & 7)
        while q < len(d) - 4 and d[q:q + 3] == b'\x00\x00\x01' and d[q + 3] != 0xba:
            sid = d[q + 3]; L = struct.unpack('>H', d[q + 4:q + 6])[0]
            out.append((q, sid, L)); q += 6 + L
        p = q
    return out, p


def rd_ts(b):
    return ((b[0] >> 1) & 7) << 30 | (b[1] << 22) | ((b[2] >> 1) << 15) | (b[3] << 7) | (b[4] >> 1)


def wr_ts(v, pre):
    return bytes([(pre << 4) | (((v >> 30) & 7) << 1) | 1, (v >> 22) & 0xff, (((v >> 15) & 0x7f) << 1) | 1,
                  (v >> 7) & 0xff, ((v & 0x7f) << 1) | 1])


def pictures(es):
    """그림 시작 위치(시퀀스·GOP 머리가 앞에 있으면 그 위치), 디코드 순번, temporal_reference"""
    pics = []; i = 0; n = 0
    while True:
        i = es.find(b'\x00\x00\x01\x00', i)
        if i < 0: break
        tr = (es[i + 4] << 2) | (es[i + 5] >> 6)
        st = i
        # 바로 앞 GOP(B8)·시퀀스(B3) 머리부터 그림 덩어리로 본다
        for code in (b'\x00\x00\x01\xb8', b'\x00\x00\x01\xb3'):
            j = es.rfind(code, max(0, st - 200), st)
            if j >= 0 and es.find(b'\x00\x00\x01\x00', j, st) < 0: st = min(st, j)
        pics.append((st, n, tr, i)); n += 1; i += 4
    return pics


def remux(src, es, dst=None):
    d = bytearray(src)
    pes, end = packs(d)
    vids = [(q, L) for q, sid, L in pes if sid == 0xe0]
    # 원본 PTS/DTS 기준
    base_pts = base_dts = None
    for q, L in vids:
        flg = d[q + 7] >> 6
        if flg == 3:
            base_pts = rd_ts(d[q + 9:q + 14]); base_dts = rd_ts(d[q + 14:q + 19]); break
    assert base_pts is not None
    cap = sum(L - 3 - d[q + 8] for q, L in vids)
    if len(es) > cap:
        raise SystemExit('새 영상 %d B > 자리 %d B' % (len(es), cap))
    # 그림 → 표시 순번(GOP 마다 temporal_reference 기준)
    pics = pictures(es)
    gop_first = 0; disp = {}
    starts = sorted(set(i for i, c in enumerate(es) if False))
    # GOP 시작 = I 그림 앞 B8
    gop_base = 0; last_gop_pos = -1
    gops = []; i = 0
    while True:
        i = es.find(b'\x00\x00\x01\xb8', i)
        if i < 0: break
        gops.append(i); i += 4
    gi = 0; base = 0; cnt_in_gop = 0
    for st, n, tr, pp in pics:
        while gi + 1 < len(gops) and gops[gi + 1] <= pp:
            gi += 1; base += cnt_in_gop; cnt_in_gop = 0
        disp[n] = base + tr; cnt_in_gop += 1
    # 각 그림의 PTS/DTS
    first_disp_off = base_pts - base_dts        # 원본의 PTS-DTS 차이(보통 1프레임)
    pic_at = [(pp, n) for st, n, tr, pp in pics]   # 원본: PTS 는 «그림 시작 코드(00 00 01 00)»가 든 PES 에
    k = 0; pos = 0; pi = 0
    for q, L in vids:
        hl = d[q + 8]; body = L - 3 - hl
        chunk = es[pos:pos + body]
        if not chunk:                           # 남는 자리 → 패딩 PES
            d[q + 3] = 0xbe
            d[q + 6:q + 6 + L] = b'\xff' * L
            continue
        # 이 본문 안에서 처음 시작하는 그림
        while pi < len(pic_at) and pic_at[pi][0] < pos: pi += 1
        # 머리: PTS/DTS 칸만 다시 쓰고, 확장 필드(첫 PES 의 flags 0xc1 등)는 원래 바이트 그대로 뒤에 둔다.
        #   원본처럼 PTS == DTS(B 그림)면 PTS 만(0x80, 접두 2), 다르면 PTS+DTS(0xc0, 접두 3·1).
        ext = d[q + 7] & 0x3f
        old_ts_len = {2: 5, 3: 10}.get(d[q + 7] >> 6, 0)
        ext_bytes = bytes(d[q + 9 + old_ts_len:q + 9 + hl]) if ext else b''
        if ext:                                 # 확장 바이트 = 채움(ff) 앞까지만
            ext_bytes = ext_bytes.rstrip(b'\xff')
        if pi < len(pic_at) and pic_at[pi][0] < pos + body:
            n = pic_at[pi][1]
            dts = base_dts + n * FRAME
            pts = base_dts + first_disp_off + disp[n] * FRAME
            if pts == dts: ts, flags = wr_ts(pts, 2), 2
            else: ts, flags = wr_ts(pts, 3) + wr_ts(dts, 1), 3
        else:
            ts, flags = b'', 0
        hdr = ts + ext_bytes
        assert len(hdr) <= hl, ('PES 머리 넘침', hex(q))
        hdr += b'\xff' * (hl - len(hdr))
        d[q + 7] = (flags << 6) | ext
        d[q + 9:q + 9 + hl] = hdr
        if len(chunk) < body:                   # 마지막 조각: 본문 뒤를 0 으로(ES 끝 뒤 0 은 디코더가 무시)
            chunk = chunk + b'\x00' * (body - len(chunk))
        d[q + 9 + hl:q + 6 + L] = chunk
        pos += body
    out = bytes(d)
    assert len(out) == len(src)
    if dst: open(dst, 'wb').write(out)
    return out, cap, len(es)


def extract_es(d):
    pes, _ = packs(d)
    es = bytearray()
    for q, sid, L in pes:
        if sid == 0xe0:
            hl = d[q + 8]; es += d[q + 9 + hl:q + 6 + L]
    return bytes(es)


if __name__ == '__main__':
    src = open(sys.argv[1], 'rb').read(); es = open(sys.argv[2], 'rb').read()
    _, cap, n = remux(src, es, sys.argv[3])
    print('영상 %d / 자리 %d B (%.1f%%)' % (n, cap, 100 * n / cap))
