# -*- coding: utf-8 -*-
r"""한글 글자 장 — 2026-12-13 PoC. 하스피: «원래 해상도 한계 안에서 예쁘게 — 텍스처 크기 넘기지 말 것»
→ 원래 font.raw 와 같은 256×256 장 · 24 텍셀 칸(표 1 단위 = 1 텍셀), 장당 10×10=100자. 품질 = 초과 표본 AA·회색 단계·테두리.
(512 장으로 키웠던 판은 게임이 256 초과 텍스처를 조각 4개로 나눠 첫 조각만 그려져 글자가 조각났음 — 폐기)
형식 = 대본 쪽(dc*.raw)과 같은 '!WAR' 8비트 팔레트(종류 4): 머리 0x80 · 팔레트 머리 0x10 · 팔레트 256×u16(CSM1) · 조각 256×256 ×4(각 GIF 머리 16 B + CT32→T8 배치).
글자 꼴: 4배 초과 표본 덮음 → 흰 몸통·회색 AA 단계 · 검은 테두리 2 텍셀(화면 1 px) · 1555 알파 1비트.
  page_raw(글자들) → (raw 바이트, RGBA 미리보기 512×512)"""
import os, struct
import numpy as np
from PIL import Image, ImageDraw, ImageFont
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
import sys; sys.path.insert(0, HERE)
import gsmem, dcpage
FONT = r'C:\claude\utils\font\nanum-myeongjo\NanumMyeongjoExtraBold.ttf'
CELL, KW, SS = 24, 22, 8          # 칸 24 텍셀, 전진 폭 22 텍셀
_f = {}
INK_H = 19.0


def _font(path=None):
    path = path or FONT
    if path not in _f:
        f = ImageFont.truetype(path, 200); x0, y0, x1, y1 = f.getbbox('흙')
        s = min(INK_H / (y1 - y0), (KW - 2.5) / (x1 - x0))
        _f[path] = ImageFont.truetype(path, round(200 * s * SS))
    return _f[path]


def glyph(ch, path=None):
    """→ (48, 48) 팔레트 색인: 0 투명 · 1 테두리 · 2..255 몸통(어두움→밝음)"""
    im = Image.new('L', (CELL * SS, CELL * SS), 0)
    ImageDraw.Draw(im).text((KW * SS / 2, CELL * SS / 2), ch, font=_font(path), fill=255, anchor='mm')
    a = np.asarray(im, np.float32).reshape(CELL, SS, CELL, SS).mean((1, 3)) / 255
    ink = a > 0.04
    ring = ink.copy()
    for dy in (-1, 0, 1):
        for dx in (-1, 0, 1):
            ring |= np.roll(np.roll(ink, dy, 0), dx, 1)
    idx = np.zeros((CELL, CELL), np.uint8)
    idx[ring] = 1
    idx[ink] = (2 + np.clip(a[ink], 0, 1) * 253).astype(np.uint8)
    return idx


PAL = [(0, 0, 0, 0), (0, 0, 0, 255)] + [(int(v), int(v), int(v), 255) for v in np.linspace(24, 248, 254)]


def _perm(tw, th):
    """CT32→T8 배치: 조각 화면 [y,x] = 자료 바이트 M[y,x]"""
    n = tw * th; pos = np.arange(n, dtype=np.uint32)
    out = []
    for plane in (pos & 0xFF, (pos >> 8) & 0xFF, (pos >> 16) & 0xFF):
        m = gsmem.ct32_write(plane.astype(np.uint8).tobytes(), 0, max(1, (tw // 2) // 64), tw // 2, th // 2, size=1 << 20)
        out.append(gsmem.psmt8(m, 0, max(2, tw // 64), tw, th).astype(np.uint32))
    return out[0] | (out[1] << 8) | (out[2] << 16)


def encode(idx):
    """(256, 256) 색인 → raw (조각 1개)"""
    h, w = idx.shape
    hdr = bytearray(open(os.path.join(ROOT, 'work', 'dc2_2.raw'), 'rb').read()[:0x90])
    struct.pack_into('<I', hdr, 0x08, w * h + 0x220)
    struct.pack_into('<II', hdr, 0x14, w, h)
    struct.pack_into('<II', hdr, 0x4C, w.bit_length() - 1, h.bit_length() - 1)
    inv = np.argsort(dcpage.CS)
    pal16 = [((r >> 3) | ((g >> 3) << 5) | ((b >> 3) << 10) | ((1 if al else 0) << 15)) for r, g, b, al in PAL]
    pal = struct.pack('<256H', *[pal16[inv[i]] for i in range(256)])
    out = bytes(hdr) + pal
    tag = open(os.path.join(ROOT, 'work', 'dc2_2.raw'), 'rb').read()[0x290:0x2A0]
    for y0, th in dcpage.bands(h):
        for x0, tw in dcpage.bands(w):
            M = _perm(tw, th); t = idx[y0:y0 + th, x0:x0 + tw]
            data = np.zeros(tw * th, np.uint8); data[M.ravel()] = t.ravel()
            tg = bytearray(tag); struct.pack_into('<H', tg, 0, tw * th // 16)
            out += bytes(tg) + data.tobytes()
    return out


def page_raw(chars):
    idx = np.zeros((256, 256), np.uint8)
    for i, ch in enumerate(chars):
        r, c = divmod(i, 10); idx[r * CELL:(r + 1) * CELL, c * CELL:(c + 1) * CELL] = glyph(ch)
    raw = encode(idx)
    return raw, np.array(PAL, np.uint8)[idx]
