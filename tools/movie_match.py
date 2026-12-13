# -*- coding: utf-8 -*-
r"""동영상 받아쓰기(낱말 시각) ↔ 게임 대사 맞추기 (2026-12-13)

녹음 현장 특전(KAIN1·JANOS1·…)·FMA1 은 성우가 게임 대사를 읽는 영상이라 받아쓴 문장 = 음성·동영상 대사.
  사전 = work/tr/voice_src.tsv(영어, 줄 i) + data/voice_ko_rows.tsv(한국어, 줄 i)
       + data/movie_ko.tsv(SR2INTRO) + data/voice_extra_ko.tsv.
  방법: work/asr/movie_words.json 낱말 줄기에서 3낱말 묶음으로 후보(대사, 대각선)를 모아 정렬(SequenceMatcher),
  일치 낱말 수가 큰 것부터 겹치지 않게 차지 → 빈틈은 «같은 영상에서 이미 맞은 음성 파일»의 짧은 줄 정확 일치 →
  남은 낱말 = 미일치(잡담·인터뷰, 1초 쉼으로 끊음).

  python tools/movie_match.py [영상…]  → work/movie/match.tsv (movie, t0, t1, score, key, en, ko, asr)
"""
import os, re, sys, json
from difflib import SequenceMatcher
from collections import defaultdict
sys.stdout.reconfigure(encoding='utf-8')
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
J = lambda *a: os.path.join(ROOT, *a)
REP = {'cain': 'kain', "cain's": "kain's", 'mobius': 'moebius', "mobius's": "moebius'", 'sarephan': 'sarafan',
       'seraphim': 'sarafan', 'serafan': 'sarafan', 'janus': 'janos', 'vorodor': 'vorador', 'arial': 'ariel'}


def words(s):
    s = s.lower().replace('’', "'")
    s = re.sub(r"[^a-z0-9' ]+", ' ', s)
    return [REP.get(w, w) for w in (w.strip("'") for w in s.split()) if w]


def load_dict():
    src = open(J('work', 'tr', 'voice_src.tsv'), encoding='utf-8').read().splitlines()[1:]
    ko = [l.split('\t', 1)[1] for l in open(J('data', 'voice_ko_rows.tsv'), encoding='utf-8').read().splitlines()]
    assert len(src) == len(ko), (len(src), len(ko))
    out = []
    for l, k in zip(src, ko):
        p = l.split('\t'); out.append(('%s:%s' % (p[0], p[1]), p[4], k))
    for l in open(J('data', 'movie_ko.tsv'), encoding='utf-8').read().splitlines()[1:]:
        p = l.split('\t'); out.append(('%s:%s' % (p[0].lower(), p[1]), p[3], p[4]))
    pe = J('data', 'voice_extra_ko.tsv')
    if os.path.exists(pe):
        for i, l in enumerate(open(pe, encoding='utf-8').read().splitlines()[1:]):
            p = l.split('\t')
            if len(p) >= 5: out.append(('%s:x%d' % (p[0], i), p[3], p[4]))
    return [(k, en, ko, words(en)) for k, en, ko in out if words(en)]


def match_movie(W, cands):
    sw = [w[2] for w in W]; n = len(sw)
    idx = defaultdict(list)
    for ci, c in enumerate(cands):
        cw = c[3]
        for j in range(len(cw) - 2): idx[tuple(cw[j:j + 3])].append((ci, j))
    votes = defaultdict(int)
    for i in range(n - 2):
        for ci, j in idx.get(tuple(sw[i:i + 3]), ()):
            votes[(ci, (i - j) // 4)] += 1
    found = []
    seen = set()
    for (ci, dq), v in votes.items():
        cw = cands[ci][3]
        a0 = max(0, dq * 4 - 3); b0 = min(n, dq * 4 + 4 + len(cw) + 3)
        key = (ci, a0)
        if key in seen: continue
        seen.add(key)
        sm = SequenceMatcher(None, sw[a0:b0], cw, autojunk=False)
        bl = [b for b in sm.get_matching_blocks() if b.size]
        m = sum(b.size for b in bl)
        if m < max(3, 0.6 * len(cw)): continue
        found.append((m, m / len(cw), ci, a0 + bl[0].a, a0 + bl[-1].a + bl[-1].size))
    found.sort(key=lambda r: (-r[0], -r[1]))
    taken = [None] * n; spans = []
    for m, cov, ci, a, b in found:
        if sum(1 for k in range(a, b) if taken[k] is not None) > 1: continue
        if any(s[0] < b and a < s[1] and s[2] == ci for s in spans): continue
        for k in range(a, b): taken[k] = len(spans)
        spans.append([a, b, ci, cov])
    # 빈틈: 이미 맞은 파일의 짧은 줄 정확 일치
    files = {cands[s[2]][0].split(':')[0] for s in spans}
    short = [ci for ci, c in enumerate(cands) if c[0].split(':')[0] in files and len(c[3]) <= 4]
    for ci in sorted(short, key=lambda ci: -len(cands[ci][3])):
        cw = cands[ci][3]; L = len(cw)
        for i in range(n - L + 1):
            if sw[i:i + L] == cw and all(taken[k] is None for k in range(i, i + L)):
                for k in range(i, i + L): taken[k] = len(spans)
                spans.append([i, i + L, ci, 1.0])
    # 미일치 덩어리
    i = 0
    while i < n:
        if taken[i] is None:
            j = i + 1
            while j < n and taken[j] is None and W[j][0] - W[j - 1][1] < 1.0: j += 1
            spans.append([i, j, None, 0.0]); i = j
        else:
            i += 1
    spans.sort()
    out = []
    for a, b, ci, cov in spans:
        out.append((W[a][0], W[b - 1][1], cov, cands[ci] if ci is not None else None,
                    ' '.join(w[3] for w in W[a:b])))
    return out


def main():
    cands = load_dict()
    allw = json.load(open(J('work', 'asr', 'movie_words.json'), encoding='utf-8'))
    names = sys.argv[1:] or sorted(allw)
    fo = open(J('work', 'movie', 'match.tsv'), 'w', encoding='utf-8')
    fo.write('movie\tt0\tt1\tscore\tkey\ten\tko\tasr\n')
    for nm in names:
        W = []
        for t0, t1, w in allw[nm]:
            for x in words(w): W.append((t0, t1, x, w.strip()))
        res = match_movie(W, cands)
        hit = [r for r in res if r[3]]; miss = [r for r in res if not r[3]]
        print('%-9s 대사 %3d줄 · 미일치 %3d 덩어리(%d 낱말)' % (nm, len(hit), len(miss), sum(len(r[4].split()) for r in miss)))
        for s0, s1, cov, c, asr in res:
            fo.write('%s\t%.2f\t%.2f\t%.2f\t%s\t%s\t%s\t%s\n' % (nm, s0, s1, cov, c[0] if c else '', c[1] if c else '',
                                                             c[2] if c else '', asr))


if __name__ == '__main__':
    main()
