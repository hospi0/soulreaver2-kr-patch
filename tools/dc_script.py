# -*- coding: utf-8 -*-
"""다크 크로니클 OCR(work/dc_ocr.tsv, 2배 그림 좌표) → 문단 + 음성·동영상 대사 짝 → work/dc_script.tsv (2026-12-13)
종류: title(가운데 큰 제목) · spk(가운데 화자) · dir(지문, x≈103 파랑 이탤릭) · say(대사, x≈143) · nav(next/back/쪽 번호).
짝: 리마스터 영어(work/remaster/sr2_ko.tsv) 줄과 낱말 비교(difflib) — 대사 문단 ⊇ 음성 줄 여러 개일 수 있어 줄 단위로 포함 비율."""
import os, re, sys, difflib, collections
import numpy as np
from PIL import Image
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.stdout.reconfigure(encoding='utf-8')


def norm(s): return re.sub(r'[^a-z0-9 ]', '', s.lower().replace('’', "'").replace('–', ' ').replace('-', ' ')).split()


def kind(img, x, y, w, h, t):
    if re.fullmatch(r'(«?\s*back|next\s*»?|\d{1,2}|«|»)', t.strip(), re.I) or y > 780: return 'nav'
    cx = x + w / 2
    if abs(cx - 512) < 60 and (t.isupper() or t.startswith('(')): return 'spk'
    a = np.asarray(img)[y // 2 + 2:(y + h) // 2 - 2, x // 2:(x + w) // 2].reshape(-1, 3).astype(int)
    a = a[a.sum(1) > 300]
    blue = len(a) and (a[:, 2] - a[:, 0]).mean() > 40
    if blue and x < 125: return 'dir'
    return 'say'


def main():
    rows = [l.split('\t') for l in open(os.path.join(ROOT, 'work', 'dc_ocr.tsv'), encoding='utf-8-sig').read().splitlines()]
    pages = collections.OrderedDict()
    for r in rows: pages.setdefault(r[0], []).append((int(r[1]), int(r[2]), int(r[3]), int(r[4]), r[5]))
    rem = []
    for l in open(os.path.join(ROOT, 'work', 'remaster', 'sr2_ko.tsv'), encoding='utf-8').read().splitlines()[1:]:
        a = l.split('\t')
        if len(a) >= 5 and a[3].strip(): rem.append((a[0][:-4], int(a[1]), a[3], a[4], norm(a[3])))
    out = []
    for pg, L in pages.items():
        img = Image.open(os.path.join(ROOT, 'work', 'dc_pages', pg + '.png')).convert('RGB')
        L.sort(key=lambda r: r[1]); paras = []
        for x, y, w, h, t in L:
            k = kind(img, x, y, w, h, t)
            if pg.endswith('_01') and k == 'spk' and h > 30: k = 'title'
            if paras and paras[-1][0] == k == paras[-1][0] and k in ('say', 'dir') and y - paras[-1][2] < 41 and abs(x - paras[-1][3]) < 8:
                paras[-1][1] += ' ' + t; paras[-1][2] = y
            else: paras.append([k, t, y, x])
        spk = ''
        for k, t, _, _ in paras:
            if k == 'spk' and not t.startswith('('): spk = t
            m = ''
            if k == 'say':
                nt = norm(t); best = []
                for f, i, en, ko, ne in rem:
                    if len(ne) < 2: continue
                    r = difflib.SequenceMatcher(None, nt, ne, autojunk=False)
                    hit = sum(b.size for b in r.get_matching_blocks()) / len(ne)
                    if hit >= 0.8: best.append((round(hit, 2), f, i))
                best.sort(key=lambda b: -b[0])
                m = ' '.join('%s:%d' % (f, i) for _, f, i in best[:6])
            out.append('\t'.join([pg, k, spk if k == 'say' else '', t, m]))
    open(os.path.join(ROOT, 'work', 'dc_script.tsv'), 'w', encoding='utf-8').write('page\tkind\tspeaker\ten\tvoice\n' + '\n'.join(out) + '\n')
    c = collections.Counter(o.split('\t')[1] for o in out); print(c)
    say = [o for o in out if o.split('\t')[1] == 'say']
    print('대사 문단', len(say), '음성 짝 있음', sum(1 for o in say if o.split('\t')[4]))


if __name__ == '__main__':
    main()
