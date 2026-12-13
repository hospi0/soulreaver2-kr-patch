# -*- coding: utf-8 -*-
r"""다크 크로니클 한글 쪽 그리기(2026-12-13) — 원본 쪽(512×448 8비트)과 같은 크기·형식.
원본 배치를 따름: 화자 = 가운데 흰색 · 대사 = x 71 흰색 · 지문 = x 51 파란 기울임 · 줄 간격 19 · 문단 사이 +3 · 본문 y 47~388.
장 첫 쪽(dcNN_01) = 빛 번짐 제목(«프롤로그» / «제N장 - 제목», UI 장 제목). 단추 줄은 원본 그대로 두고 «back/next» 낱말 자리만 «이전/다음».
넘치면 글자 크기를 한 단계씩 줄임(14 → 13 → 12). 입력: work/tr/dc_src.tsv + data/dc_dir_ko_*.tsv + data/dc_ko_override.tsv + data/ui_ko.tsv.
  python tools/dc_render.py [쪽 이름…]  → work/dc_kr/*.png(미리보기) · work/dc_kr/raw/*.raw"""
import os, sys, re, struct, collections
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE); sys.path.insert(0, HERE)
import dcpage, gsmem, krfont2, build
FONT_R = r'C:\claude\utils\font\nanum-gothic\NanumGothic.ttf'
FONT_B = r'C:\claude\utils\font\nanum-gothic\NanumGothicBold.ttf'
FONT_T = r'C:\claude\utils\font\nanum-myeongjo\NanumMyeongjoExtraBold.ttf'
WHITE, BLUE, NAVBLUE = (245, 245, 255), (150, 165, 255), (130, 140, 225)
X_SAY, X_DIR, RIGHT, TOP, BOTTOM = 71, 51, 468, 47, 388
SS = 4


def load_text():
    rows = [l.split('\t') for l in open(os.path.join(ROOT, 'work', 'tr', 'dc_src.tsv'), encoding='utf-8').read().splitlines()[1:]]
    dirs = {}
    for fn in sorted(os.listdir(os.path.join(ROOT, 'data'))):
        if fn.startswith('dc_dir_ko_'):
            for l in open(os.path.join(ROOT, 'data', fn), encoding='utf-8').read().splitlines():
                a = l.split('\t'); dirs[int(a[0])] = a[1]
    ov = {int(l.split('\t')[0]): l.split('\t')[1] for l in open(os.path.join(ROOT, 'data', 'dc_ko_override.tsv'), encoding='utf-8').read().splitlines()[1:]}
    ui = {int(l.split('\t')[0]): l.split('\t')[2] for l in open(os.path.join(ROOT, 'data', 'ui_ko.tsv'), encoding='utf-8').read().splitlines()[1:]}
    pages = collections.OrderedDict((('dc%02d_%02d' % (c, p)), []) for c, p in dcpage.NAMES)
    for pg, idx, kind, spk, en, ko in rows:
        idx = int(idx)
        if kind == 'title': continue
        if idx in ov: ko = ov[idx]
        if kind == 'dir': ko = dirs[idx]
        if ko == '-' or not ko.strip(): continue
        pages[pg].append((kind, build.squeeze(ko)))
    titles = {}
    for c in range(1, 22):
        t = ui[190 + c - 1]
        titles['dc%02d_01' % c] = '프롤로그' if c == 1 else '제%s장 - %s' % tuple(t.split(' - ', 1))
    return pages, titles


def wrap(draw, text, font, width):
    out, line = [], ''
    for w in text.split(' '):
        t = (line + ' ' + w) if line else w
        if draw.textlength(t, font=font) <= width or not line: line = t
        else: out.append(line); line = w
    if line: out.append(line)
    return out


def layout(items, size, has_title):
    fr = ImageFont.truetype(FONT_R, size * SS); fb = ImageFont.truetype(FONT_B, size * SS)
    d = ImageDraw.Draw(Image.new('L', (1, 1)))
    pitch = round(size * 1.36); y = 82 if has_title else TOP; ops = []
    for kind, t in items:
        if kind == 'spk':
            ops.append(('spk', t, y, fb)); y += pitch
        elif kind == 'say':
            for ln in wrap(d, t, fr, (RIGHT - X_SAY) * SS): ops.append(('say', ln, y, fr)); y += pitch
            y += 3
        elif kind == 'dir':
            for ln in wrap(d, t, fr, (RIGHT - X_DIR - 4) * SS): ops.append(('dir', ln, y, fr)); y += pitch
            y += 5
    return ops, y


def render(name, items, title, orig):
    for size in (14, 13, 12, 11):
        ops, yend = layout(items, size, bool(title))
        if yend <= BOTTOM + 3: break
    H, W = 448, 512
    big = Image.new('RGB', (W * SS, H * SS), (0, 0, 0)); dr = ImageDraw.Draw(big)
    for kind, t, y, f in ops:
        if kind == 'spk':
            w = dr.textlength(t, font=f); dr.text(((W * SS - w) / 2, y * SS), t, font=f, fill=WHITE)
        elif kind == 'say':
            dr.text((X_SAY * SS, y * SS), t, font=f, fill=WHITE)
        else:
            lay = Image.new('L', (W * SS, (size_px := int(f.size * 1.6))), 0)
            ImageDraw.Draw(lay).text((X_DIR * SS + 10 * SS, 0), t, font=f, fill=255)
            lay = lay.transform(lay.size, Image.AFFINE, (1, 0.18, -0.18 * size_px * 0.8, 0, 1, 0), Image.BICUBIC)
            big.paste(Image.new('RGB', lay.size, BLUE), (-10 * SS, y * SS), lay)
    img = big.resize((W, H), Image.LANCZOS)
    a = np.asarray(img).copy()
    if title:   # 빛 번짐 제목
        ft = ImageFont.truetype(FONT_T, 19 * SS)
        tl = Image.new('L', (W * SS, 40 * SS), 0); td = ImageDraw.Draw(tl)
        w = td.textlength(title, font=ft); td.text(((W * SS - w) / 2, 6 * SS), title, font=ft, fill=255)
        tl = tl.resize((W, 40), Image.LANCZOS); m = np.asarray(tl).astype(float) / 255
        glow = np.asarray(tl.filter(ImageFilter.GaussianBlur(7))).astype(float) / 255 * 2.2
        glow = np.clip(glow, 0, 1)[..., None] * np.array([70, 70, 150])
        reg = a[36:76].astype(float); reg = np.maximum(reg, glow); reg = reg * (1 - m[..., None]) + np.array([235, 235, 250]) * m[..., None]
        a[36:76] = reg.astype(np.uint8)
    a[389:448] = 0                                           # 단추 줄: 화살표·쪽 번호 상자 자리만 원본에서(본문 꼬리 섞임 방지)
    has_back = (orig[400:430, 50:80].astype(int).sum(2) > 200).sum() > 60     # 화살표 모양 잉크로 판정
    has_next = (orig[400:430, 432:462].astype(int).sum(2) > 200).sum() > 60
    a[396:436, 236:276] = orig[396:436, 236:276]
    if has_back:
        a[396:436, 46:82] = orig[396:436, 46:82]; _navword(a, '이전', 84, 'left')
    if has_next:
        a[396:436, 430:466] = orig[396:436, 430:466]; _navword(a, '다음', 428, 'right')
    return a, size, yend


def _navword(a, t, x, align):
    f = ImageFont.truetype(FONT_R, 14 * SS)
    lay = Image.new('L', (60 * SS, 24 * SS), 0); d = ImageDraw.Draw(lay)
    w = d.textlength(t, font=f); d.text((6 * SS, 2 * SS), t, font=f, fill=255)
    lay = lay.transform(lay.size, Image.AFFINE, (1, 0.18, -0.18 * 20 * SS, 0, 1, 0), Image.BICUBIC).resize((60, 24), Image.LANCZOS)
    m = np.asarray(lay).astype(float)[..., None] / 255
    x0 = x - 6 if align == 'left' else int(x - w / SS - 6)
    reg = a[402:426, x0:x0 + 60].astype(float); a[402:426, x0:x0 + 60] = (reg * (1 - m) + np.array(NAVBLUE) * m).astype(np.uint8)


def to_raw(rgb):
    im = Image.fromarray(rgb).quantize(256, method=Image.MEDIANCUT, dither=Image.NONE)
    idx = np.asarray(im); pal = im.getpalette()[:768]; pal += [0] * (768 - len(pal))
    P = [(pal[3 * i], pal[3 * i + 1], pal[3 * i + 2], 255) for i in range(256)]
    old = krfont2.PAL; krfont2.PAL = P
    try: return krfont2.encode(idx)
    finally: krfont2.PAL = old


def main(only=None):
    pages, titles = load_text()
    out = os.path.join(ROOT, 'work', 'dc_kr'); os.makedirs(os.path.join(out, 'raw'), exist_ok=True)
    rep = []
    for name, items in pages.items():
        if only and name not in only: continue
        orig = np.asarray(Image.open(os.path.join(ROOT, 'work', 'dc_pages', name + '.png')).convert('RGB'))
        rgb, size, yend = render(name, items, titles.get(name), orig)
        Image.fromarray(rgb).save(os.path.join(out, name + '.png'))
        open(os.path.join(out, 'raw', name + '.raw'), 'wb').write(to_raw(rgb))
        rep.append((name, size, yend))
    over = [r for r in rep if r[2] > BOTTOM + 3]
    small = collections.Counter(r[1] for r in rep)
    print('쪽 %d · 글자 크기 %s · 넘침 %s' % (len(rep), dict(small), over))


if __name__ == '__main__':
    main(sys.argv[1:] or None)
