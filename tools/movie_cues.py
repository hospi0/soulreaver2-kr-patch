# -*- coding: utf-8 -*-
r"""동영상 자막 원고 만들기 (2026-12-13)

  ① 본편·녹음 특전(SR2INTRO·FMA1·KAIN1·KAIN3·JANOS1·MOEBIUS1·MOEBIUS3·ELDER3·ELDER_G·V1)
     = work/movie/match.tsv(tools/movie_match.py)의 맞은 대사 → 번역은 음성·동영상 번역 그대로.
     3낱말 이하 미일치 조각은 1초 안에 붙은 대사 구간에 합침. 남는 미일치 = data/movie_extra_ko.tsv(직접 번역, 시각 지정).
  ② SR1INTRO = 1편 인트로와 같은 영상(낱말 시각 차 0.3초 안) → 1편 work/asr/movie_cues.tsv INTRO 32줄 그대로.
  ③' 특전 실수 장면(OUTAKES1·2·4) = data/movie_outtakes_ko.tsv(직접 번역, 시각 지정) 그대로.
  ③ data/movie_extra_ko.tsv (movie, start, end, en, ko) — 덧붙이거나(ko 있음) 지움(ko = '-': 그 구간에 걸린 자막 삭제).

  python tools/movie_cues.py → data/movie_cues.tsv (movie, start, end, key, en, ko) · 남은 미일치 목록 출력
"""
import os, sys
sys.stdout.reconfigure(encoding='utf-8')
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
J = lambda *a: os.path.join(ROOT, *a)
MATCHED = ['SR2INTRO', 'FMA1', 'KAIN1', 'KAIN3', 'JANOS1', 'MOEBIUS1', 'MOEBIUS3', 'ELDER3', 'ELDER_G', 'V1']
SR1_CUES = os.path.join(os.path.dirname(ROOT), 'soulreaver-kr-patch', 'work', 'asr', 'movie_cues.tsv')


def sr2intro_cues(matched):
    """SR2INTRO = 음악이 커서 받아쓰기가 뒤 9줄을 놓침 → data/movie_ko.tsv 리마스터 시각(PS2 받아쓰기와 0.5초 안)으로.
    끝 = 받아쓰기 맞은 끝(있으면) 아니면 글 길이 어림, 다음 줄 시작 0.1초 앞까지."""
    endof = {c['key']: c['t1'] for c in matched}
    ls = [l.split('\t') for l in open(J('data', 'movie_ko.tsv'), encoding='utf-8').read().splitlines()[1:]]
    ls = [p for p in ls if p[0] == 'SR2INTRO']
    cues = []
    for i, p in enumerate(ls):
        t0 = int(p[2]) / 1000; key = 'sr2intro:' + p[1]
        nxt = int(ls[i + 1][2]) / 1000 if i + 1 < len(ls) else 244.0
        t1 = endof.get(key, 0)
        if not (t0 < t1 <= nxt + 0.5): t1 = t0 + 1.0 + 0.075 * len(p[3])
        cues.append(dict(t0=t0, t1=min(t1, nxt - 0.1), key=key, en=p[3], ko=p[4]))
    return cues


def main():
    rows = {}
    for l in open(J('work', 'movie', 'match.tsv'), encoding='utf-8').read().splitlines()[1:]:
        p = l.split('\t')
        rows.setdefault(p[0], []).append(dict(t0=float(p[1]), t1=float(p[2]), key=p[4], en=p[5], ko=p[6], asr=p[7]))
    extra = {}
    pe = J('data', 'movie_extra_ko.tsv')
    if os.path.exists(pe):
        for l in open(pe, encoding='utf-8').read().splitlines()[1:]:
            if not l.strip() or l.startswith('#'): continue
            p = l.split('\t')
            extra.setdefault(p[0], []).append(dict(t0=float(p[1]), t1=float(p[2]), key='extra', en=p[3], ko=p[4]))
    out = []; left = []
    for mv in MATCHED:
        rs = rows[mv]
        # 짧은 미일치 → 이웃 대사에 합침
        for i, r in enumerate(rs):
            if r['key'] or len(r['asr'].split()) > 3: continue
            prv = next((rs[j] for j in range(i - 1, -1, -1) if rs[j]['key']), None)
            nxt = next((rs[j] for j in range(i + 1, len(rs)) if rs[j]['key']), None)
            dp = r['t0'] - prv['t1'] if prv else 99; dn = nxt['t0'] - r['t1'] if nxt else 99
            if min(dp, dn) > 1.0: continue
            if dp <= dn: prv['t1'] = max(prv['t1'], r['t1'])
            else: nxt['t0'] = min(nxt['t0'], r['t0'])
            r['absorbed'] = True
        cues = [r for r in rs if r['key']]
        for r in rs:
            if not r['key'] and not r.get('absorbed'): left.append((mv, r))
        for e in extra.get(mv, []):
            if e['ko'] == '-':
                cues = [c for c in cues if not (c['t0'] < e['t1'] and e['t0'] < c['t1'])]
            else:
                cues.append(e)
        cues.sort(key=lambda c: c['t0'])
        if mv == 'SR2INTRO':
            cues = sr2intro_cues(cues)
        out += [(mv, c) for c in cues]
    for l in open(SR1_CUES, encoding='utf-8').read().splitlines()[1:]:
        p = l.split('\t')
        if p[1] == 'INTRO':
            out.append(('SR1INTRO', dict(t0=float(p[2]), t1=float(p[3]), key='sr1:INTRO:' + p[0], en='', ko=p[4])))
    for l in open(J('data', 'movie_outtakes_ko.tsv'), encoding='utf-8').read().splitlines()[1:]:
        if not l.strip() or l.startswith('#'): continue
        p = l.split('\t')
        out.append((p[0], dict(t0=float(p[1]), t1=float(p[2]), key='outtakes', en=p[3], ko=p[4])))
    fo = open(J('data', 'movie_cues.tsv'), 'w', encoding='utf-8')
    fo.write('movie\tstart\tend\tkey\ten\tko\n')
    cnt = {}
    for mv, c in out:
        fo.write('%s\t%.2f\t%.2f\t%s\t%s\t%s\n' % (mv, c['t0'], c['t1'], c['key'], c['en'], c['ko']))
        cnt[mv] = cnt.get(mv, 0) + 1
    print('자막', len(out), '줄', cnt)
    print('남은 미일치', len(left))
    for mv, r in left:
        print('  %s\t%.2f\t%.2f\t%s' % (mv, r['t0'], r['t1'], r['asr']))


if __name__ == '__main__':
    main()
