# -*- coding: utf-8 -*-
"""다크 크로니클 원고 초안(2026-12-13): work/dc_script.tsv(OCR 문단) + 음성 번역 → work/tr/dc_src.tsv
대사(say) = 문단 안에 든 음성 줄(낱말 포함 ≥0.8)을 문단 안 위치 순서로 이어 붙인 한국어(같은 영어 줄은 한 번).
화자 = 이름 표 · 제목 = locals 장 제목 · 지문(dir) = 비움(직접 번역) · 단추 = 건너뜀."""
import os, re, sys, difflib, collections
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.stdout.reconfigure(encoding='utf-8')
def norm(s): return re.sub(r'[^a-z0-9 ]', '', s.lower().replace('’', "'").replace('–', ' ').replace('-', ' ')).split()
SPK = {'RAZIEL': '라지엘', 'KAIN': '케인', 'MOEBIUS': '모비어스', 'JANOS': '야노스', 'VORADOR': '보라도어', 'ARIEL': '아리엘',
       'ELDER GOD': '엘더 갓', 'THE ELDER GOD': '엘더 갓', 'ELDER': '엘더 갓', 'SARAFAN': '사라판', 'TUREL': '투렐', 'DUMAH': '듀마',
       'ZEPHON': '제폰', 'MELCHIAH': '멜카이아', 'RAHAB': '라합', 'MALEK': '말렉', 'SERAFAN': '사라판'}
src = [l.split('\t') for l in open(os.path.join(ROOT, 'work', 'tr', 'voice_src.tsv'), encoding='utf-8').read().splitlines()[1:]]
ko = [l.split('\t')[1] for l in open(os.path.join(ROOT, 'data', 'voice_ko_rows.tsv'), encoding='utf-8').read().splitlines()]
V = [(r[4].replace('\ufeff', '').strip(), k, norm(r[4])) for r, k in zip(src, ko)]
# 동영상 대사(SR2INTRO = 프롤로그)
for l in open(os.path.join(ROOT, 'data', 'movie_ko.tsv'), encoding='utf-8').read().splitlines()[1:]:
    a = l.split('\t'); V.append((a[3], a[4], norm(a[3])))
rows0 = [l.split('\t') for l in open(os.path.join(ROOT, 'work', 'dc_script.tsv'), encoding='utf-8').read().splitlines()[1:]]
# OCR 이 끊은 줄바꿈 꼬리를 앞 문단에 다시 붙임: 같은 쪽·같은 종류(say/dir)이고, 앞 문단이 문장 끝으로 안 끝나거나 이 줄이 소문자·'.'로 시작
rows = []
for r in rows0:
    r = r + [''] * (5 - len(r))
    t = r[3].strip()
    if rows and r[1] in ('say', 'dir') and rows[-1][0] == r[0] and rows[-1][1] == r[1] and (
            not re.search(r'[.!?]\s*$', rows[-1][3].strip()) or re.match(r'[a-z.]', t)):
        rows[-1][3] = rows[-1][3].rstrip() + ' ' + t; continue
    rows.append(list(r))
out = ['page\tidx\tkind\tspeaker\ten\tko']; stats = collections.Counter()
for idx, r in enumerate(rows):
    pg, kind, spk, en = r[0], r[1], r[2], r[3]
    if kind == 'nav': continue
    k = ''
    if kind == 'spk':
        t = en.strip().upper().replace('V.O', 'V.O.').replace('V.O..', 'V.O.')
        vo = 'V.O' in t; base = re.sub(r'\s*V\.O\.?', '', t).strip()
        if t.startswith('(IN THE DIST'): k = '(멀리서)'
        elif t.startswith('('): k = '(이어서)'
        elif base == 'SARAFAN RAZIEL': k = '사라판 라지엘'
        else: k = SPK.get(base, ''); k = k + ' (독백)' if (k and vo) else k
    elif kind == 'say':
        nt = norm(en); hits = []
        for e, kk, ne in V:
            if not ne: continue
            m = difflib.SequenceMatcher(None, nt, ne, autojunk=False)
            blocks = [b for b in m.get_matching_blocks() if b.size]
            cov = sum(b.size for b in blocks) / len(ne)
            if len(ne) < 5:                      # 짧은 줄: 문단 안에 낱말이 그대로 이어져 있을 때만
                if not any(b.size == len(ne) for b in blocks): continue
                b = [b for b in blocks if b.size == len(ne)][0]; span = set(range(b.a, b.a + b.size))
            else:
                if cov < 0.8: continue
                span = set(i for b in blocks for i in range(b.a, b.a + b.size))
            hits.append((len(span), min(span), span, e, kk))
        covered = set(); pick = []; seen = set()
        for size, start, span, e, kk in sorted(hits, key=lambda h: -h[0]):
            if e in seen or len(span & covered) > 0.3 * len(span): continue
            pick.append((start, kk)); covered |= span; seen.add(e)
        parts = [kk for _, kk in sorted(pick)] if len(covered) >= 0.7 * max(1, len(nt)) else []
        k = ' '.join(parts); stats['say_ok' if k else 'say_none'] += 1
    stats[kind] += 1
    out.append('\t'.join([pg, str(idx), kind, spk, en, k]))
open(os.path.join(ROOT, 'work', 'tr', 'dc_src.tsv'), 'w', encoding='utf-8').write('\n'.join(out) + '\n')
print(stats)
