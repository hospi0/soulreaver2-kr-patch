# -*- coding: utf-8 -*-
r"""특전 글자 쪽(노스고스의 역사·연표) 한글 그리기 — 2026-12-13.
글자 지우기: OCR 줄 상자(2배 좌표 ÷2, 여유 3 px) 안에서 밝고 채도 낮은 글자 화소만 고름 → 2 px 넓힘(제목은 빛 번짐까지 6 px) → OpenCV TELEA 인페인트.
한글: 원래 문단 자리(첫 줄 x·y, 폭 = 그 문단 OCR 줄 최대 폭)에 나눔고딕 흰 글씨 + 1 px 그림자, 소제목 나눔명조 ExtraBold + 은은한 빛, 큰 제목은 빛 번짐.
  python tools/bonus_render.py [쪽 이름…] → work/bonus_kr/*.png"""
import os, sys, collections
import numpy as np, cv2
from PIL import Image, ImageDraw, ImageFont, ImageFilter
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE); sys.path.insert(0, HERE)
import build
FR = r'C:\claude\utils\font\nanum-gothic\NanumGothic.ttf'
FT = r'C:\claude\utils\font\nanum-myeongjo\NanumMyeongjoExtraBold.ttf'
FB = r'C:\claude\utils\font\nanum-gothic\NanumGothicBold.ttf'
SS = 4
from fontTools.ttLib import TTFont
FT_CMAP = set(TTFont(FT).getBestCmap())


def ocr_lines():
    L = collections.defaultdict(list)
    for l in open(os.path.join(ROOT, 'work', 'bonus_ocr.tsv'), encoding='utf-8-sig').read().splitlines():
        a = l.split('\t'); L[a[0]].append((int(a[1]) / 2, int(a[2]) / 2, int(a[3]) / 2, int(a[4]) / 2, a[5]))
    return L


def paras():
    src = collections.defaultdict(list)
    for l in open(os.path.join(ROOT, 'work', 'tr', 'bonus_src.tsv'), encoding='utf-8').read().splitlines()[1:]:
        a = l.split('\t'); src[a[0]].append((int(a[1]), int(a[2]) / 2, int(a[3]) / 2, a[4]))
    ko = {}
    for l in open(os.path.join(ROOT, 'data', 'bonus_ko.tsv'), encoding='utf-8').read().splitlines()[1:]:
        a = l.split('\t'); ko[(a[0], int(a[1]))] = a[2]
    return src, ko


TL = False
EXTRA = {'cast_5': [(52, 312, 130, 20, 'M*A*S*H')]}    # OCR 이 놓친 글자(기울임 영화 제목)


def erase(img, lines):
    rgb = img[..., :3].copy(); H, W = rgb.shape[:2]
    lum = rgb.astype(int).sum(2) / 3; sat = rgb.max(2).astype(int) - rgb.min(2)
    mask = np.zeros((H, W), np.uint8)
    for x, y, w, h, t in lines:
        tt = t.strip()
        if y > 395 and not TL: continue
        big = h >= 24 or tt.upper() in ('BACK', 'NEXT') or (len(tt) < 40 and not tt.endswith('.') and len(tt.split()) <= 5 and tt[:1].isupper() and h >= 13)
        p = 12 if h >= 24 else (8 if big else 3)
        x0, y0, x1, y1 = int(max(0, x - p)), int(max(0, y - p)), int(min(W, x + w + p)), int(min(H, y + h + p))
        sub = (lum[y0:y1, x0:x1] > (70 if big else 95)) & (sat[y0:y1, x0:x1] < 110)
        if TL: sub |= (lum[y0:y1, x0:x1] > 45) | (sat[y0:y1, x0:x1] > 70)
        mask[y0:y1, x0:x1] |= sub.astype(np.uint8)
        if big: mask[y0:y1, x0:x1] |= (lum[y0:y1, x0:x1] > 22).astype(np.uint8)
    mask = cv2.dilate(mask, np.ones((5, 5), np.uint8))
    out = cv2.inpaint(rgb, mask * 255, 4, cv2.INPAINT_TELEA)
    return out, mask


BARS = {   # 연표 세로 막대: (x, y, w, h, 한글, 글자색, 기울임) — 막대 색 위 어두운 글씨 / 3쪽은 하늘색 글씨(막대 없음)
    'timeline_1': [(49, 53, 34, 123, '노스고스 기록|이전의 역사', (20, 20, 40), False), (49, 180, 18, 224, '노스고스 초기 역사', (20, 20, 40), False),
                   (72, 224, 17, 147, '뱀파이어 숙청', (30, 10, 10), True)],
    'timeline_2': [(46, 45, 18, 232, '블러드 오멘 이전의 역사', (10, 30, 10), False), (72, 166, 16, 236, '기둥의 타락', (20, 20, 40), True),
                   (45, 285, 19, 128, '블러드 오멘의 사건', (30, 10, 10), False)],
    'timeline_3': [(46, 41, 18, 378, '블러드 오멘: 레거시 오브 케인의 사건', (30, 10, 10), False), (64, 40, 14, 176, '바뀐 역사의 흐름', (60, 220, 230), True)],
    'timeline_4': [(46, 20, 18, 146, '블러드 오멘 이후의 시대', (20, 10, 30), False), (46, 172, 18, 214, '소울 리버의 사건', (10, 30, 30), False)],
}


def bars(img, page):
    a = img.copy()
    for x, y, w, h, t, col, ital in BARS.get(page, []):
        reg = a[y:y + h, x:x + w].astype(int); lum = reg.sum(2) / 3
        if col[0] > 50:   # 하늘색 글씨(바탕 검정): 밝은 화소 지움
            m = (lum > 40).astype(np.uint8)
        else:             # 막대 위 어두운 글씨
            med = np.median(lum); m = (lum < med * 0.75).astype(np.uint8)
        m = cv2.dilate(m, np.ones((3, 3), np.uint8))
        a[y:y + h, x:x + w] = cv2.inpaint(np.ascontiguousarray(a[y:y + h, x:x + w]), m * 255, 3, cv2.INPAINT_TELEA)
        cols = t.split('|'); fs = 11 if w < 30 else 11
        f = ImageFont.truetype(FB, fs * SS)
        L = Image.new('L', (h * SS, w * SS), 0); d = ImageDraw.Draw(L)
        for k, c in enumerate(cols):
            tw = d.textlength(c, font=f); cy = (w * SS) * (k + 0.5) / len(cols)
            d.text(((h * SS - tw) / 2, cy), c, font=f, fill=255, anchor='lm')
        if ital: L = L.transform(L.size, Image.AFFINE, (1, 0.2, -0.1 * w * SS, 0, 1, 0), Image.BICUBIC)
        L = L.rotate(-90, expand=True).resize((w, h), Image.LANCZOS)
        mm = np.asarray(L).astype(float)[..., None] / 255
        a[y:y + h, x:x + w] = (a[y:y + h, x:x + w] * (1 - mm) + np.array(col) * mm).astype(np.uint8)
    return a


def wrap(d, t, f, width):
    out, line = [], ''
    words = []
    for w in t.split(' '):                     # 띄어쓰기 없이 폭을 넘는 덩어리는 글자 단위로 쪼갬
        while d.textlength(w, font=f) > width:
            k = len(w)
            while k > 1 and d.textlength(w[:k], font=f) > width: k -= 1
            words.append(w[:k]); w = w[k:]
        words.append(w)
    for w in words:
        c = (line + ' ' + w) if line else w
        if d.textlength(c, font=f) <= width or not line: line = c
        else: out.append(line); line = w
    if line: out.append(line)
    return out


def draw_text(base, items, page):
    H, W = base.shape[:2]
    for size in (13, 12, 11, 10, 9):
        big = Image.new('RGBA', (W * SS, H * SS), (0, 0, 0, 0)); d = ImageDraw.Draw(big)
        ok = True; ops = []; spans_ = []
        for kind, x, y, width, t in items:
            if kind == 'title':
                f = ImageFont.truetype(FT, 20 * SS); w = d.textlength(t, font=f)
                cx = (W * SS - w) / 2 if not page.startswith('cast') else (x + width / 2) * SS - w / 2
                ops.append(('title', (cx, y * SS), t, f)); continue
            hf = FT if all(ord(c) in FT_CMAP for c in t) else FB           # 명조에 없는 글자(á 등)는 고딕 굵게
            f = ImageFont.truetype(hf if kind == 'head' else FR, (size + (1 if kind == 'head' else 0)) * SS)
            if kind == 'note':
                ops.append(('note', (x * SS, y * SS), t, f)); spans_.append((y, 1)); continue
            lines = wrap(d, t, f, width * SS); spans_.append((y, len(lines)))
            for k, ln in enumerate(lines): ops.append((kind, (x * SS, (y + k * size * 1.38) * SS), ln, f))
        img = Image.fromarray(base).convert('RGBA')
        glow = Image.new('L', (W * SS, H * SS), 0); gd = ImageDraw.Draw(glow)
        txt = Image.new('L', (W * SS, H * SS), 0); td = ImageDraw.Draw(txt)
        sh = Image.new('L', (W * SS, H * SS), 0); sd = ImageDraw.Draw(sh)
        nt = Image.new('L', (W * SS, H * SS), 0); nd = ImageDraw.Draw(nt)
        for kind, (x, y), t, f in ops:
            if kind == 'note':
                nd.text((x, y), t, font=f, fill=255); continue
            if kind in ('title', 'head'): gd.text((x, y), t, font=f, fill=255)
            sd.text((x + SS, y + SS), t, font=f, fill=200); td.text((x, y), t, font=f, fill=255)
        nt = nt.transform(nt.size, Image.AFFINE, (1, 0.18, 0, 0, 1, 0), Image.BICUBIC)
        down = lambda m: np.asarray(m.resize((W, H), Image.LANCZOS)).astype(float)[..., None] / 255
        g = np.asarray(glow.resize((W, H), Image.LANCZOS).filter(ImageFilter.GaussianBlur(4))).astype(float)[..., None] / 255
        a = np.asarray(img)[..., :3].astype(float)
        a = np.maximum(a, np.clip(g * 2.0, 0, 1) * np.array([90, 90, 170]))
        s = down(sh); a = a * (1 - s * 0.85)
        m = down(txt); a = a * (1 - m) + np.array([245, 245, 250]) * m
        n = down(nt); a = a * (1 - n) + np.array([150, 160, 255]) * n
        last = max((y / SS + size * 1.38 for kind, (x, y), t, f in ops), default=0)
        overlap = False
        if page.startswith('timeline'):
            spans = sorted((y, n) for y, n in spans_)
            for (y0, n0), (y1, n1) in zip(spans, spans[1:]):
                if y0 + (n0 - 1) * size * 1.38 + size + 1 > y1: overlap = True
        if last <= (440 if page.startswith('timeline') else 395) and not overlap: break
    return a.astype(np.uint8)


ORIG = {}


def bluish(page, x, y, w=200, h=12):
    a = ORIG[page][int(y):int(y + h), int(x):int(x + w)].astype(int)
    p = a.reshape(-1, 3); p = p[p.sum(1) > 240]
    return len(p) > 5 and (p[:, 2] - p[:, 0]).mean() > 45


def page_items(page, src, ko, lines):
    items = []
    P = src[page]
    for k, x, y, en in P:
        t = ko.get((page, k), '')
        if t in ('', '-'): continue
        t = build.squeeze(t)
        # 이 문단에 속한 OCR 줄들의 최대 폭(오른쪽 끝)
        ys = [l for l in lines if abs(l[0] - x) < 15 and l[1] >= y - 2]
        nxt = [p[2] for p in P if p[2] > y]
        ys = [l for l in ys if not nxt or l[1] < min(nxt) - 1]
        right = max((l[0] + l[2] for l in ys), default=x + 300)
        head = len(en) < 40 and not en.rstrip().endswith('.') and len(en.split()) <= 5 and en[:1].isupper()
        kind = 'title' if ((page.endswith('_1') and k == 0 and page.startswith(('history', 'timeline'))) or (page.startswith('cast') and k == 0)) else ('head' if head else 'body')
        if page.startswith('thanks'): kind = 'head' if k % 2 == 0 else 'body'
        if page.startswith('timeline') and kind != 'title':
            kind = 'note' if bluish(page, x, y) else 'body'; right = 472
        items.append((kind, x, y, max(120, right - x + 6), t))
    return items


def navwords(a, lines):
    a = a.copy()
    for x, y, w, h, t in lines:
        tt = t.strip().upper()
        if tt not in ('BACK', 'NEXT'): continue
        word = '이전' if tt == 'BACK' else '다음'
        f = ImageFont.truetype(FT, 11 * SS); L = Image.new('L', (60 * SS, 20 * SS), 0); d = ImageDraw.Draw(L)
        tw = d.textlength(word, font=f) / SS
        d.text((0, 2 * SS), word, font=f, fill=255); L = L.resize((60, 20), Image.LANCZOS)
        m = np.asarray(L).astype(float)[..., None] / 255
        x0 = int(x + w - tw) if tt == 'NEXT' else int(x); y0 = int(y + h / 2 - 9)
        reg = a[y0:y0 + 20, x0:x0 + 60].astype(float); mm = m[:reg.shape[0], :reg.shape[1]]
        a[y0:y0 + 20, x0:x0 + 60] = (reg * (1 - mm) + np.array([150, 150, 195]) * mm).astype(np.uint8)
    return a


def navplates(a):
    """빛나는 단추 판 위 어두운 세리프 «BACK/NEXT» → 판 빛으로 메우고 «이전/다음»(같은 어두운 색)"""
    a = a.copy()
    for word, (x0, y0, x1, y1) in (('이전', (80, 405, 114, 425)), ('다음', (397, 405, 433, 425))):
        reg = a[y0:y1, x0:x1].astype(int); lum = reg.sum(2) / 3
        if lum.mean() < 25: continue                      # 단추 없는 쪽
        bl = cv2.GaussianBlur(lum.astype(np.float32), (0, 0), 3)
        m = ((lum < bl * 0.8) & (lum < 60)).astype(np.uint8)
        m = cv2.dilate(m, np.ones((2, 2), np.uint8))
        a[y0:y1, x0:x1] = cv2.inpaint(np.ascontiguousarray(a[y0:y1, x0:x1]), m * 255, 3, cv2.INPAINT_TELEA)
        f = ImageFont.truetype(FT, 12 * SS); w, h = (x1 - x0), (y1 - y0)
        L = Image.new('L', (w * SS, h * SS), 0); d = ImageDraw.Draw(L)
        d.text((w * SS / 2, h * SS / 2), word, font=f, fill=255, anchor='mm')
        mm = np.asarray(L.resize((w, h), Image.LANCZOS)).astype(float)[..., None] / 255
        a[y0:y1, x0:x1] = (a[y0:y1, x0:x1] * (1 - mm) + np.array([22, 22, 40]) * mm).astype(np.uint8)
    return a


def main(only=None):
    L = ocr_lines(); src, ko = paras()
    out = os.path.join(ROOT, 'work', 'bonus_kr'); os.makedirs(out, exist_ok=True)
    for page in src:
        if only and page not in only: continue
        img = np.asarray(Image.open(os.path.join(ROOT, 'work', 'bonus', page + '.png')).convert('RGB')); ORIG[page] = img
        global TL; TL = page.startswith('timeline')
        clean, mask = erase(img, L[page] + EXTRA.get(page, []))
        Image.fromarray(clean).save(os.path.join(out, page + '_지움.png'))
        clean = bars(clean, page)
        res = draw_text(clean, page_items(page, src, ko, L[page]), page)
        if page.startswith('history'): res = navplates(res)
        Image.fromarray(res).save(os.path.join(out, page + '.png'))
    print('완료')


if __name__ == '__main__':
    main(sys.argv[1:] or None)
