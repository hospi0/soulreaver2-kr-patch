# -*- coding: utf-8 -*-
r"""PC 리마스터 한글 패치 텍스트 풀기(2026-12-13, 1편 프로젝트에서 옮김 — 2편은 «python tools/remaster_decode.py 2») — 1\TEXT\CN\*.TXT(캐리어 한자) → 한글, 영어 원문(romfs\1\TEXT\EN)과 짝.
  python tools/remaster_decode.py → work/remaster/sr1_ko.tsv (파일, 줄, 시각, en, ko)"""
import os, re, sys
sys.stdout.reconfigure(encoding='utf-8')
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
R = r'C:\claude\utils\한글화 이식\lok-sr-1-2-remastered-korean-2026-09-06'
M = {}
for l in open(os.path.join(ROOT, 'work', 'remaster', 'charmap.tsv'), encoding='utf-8').read().splitlines()[1:]:
    a = l.split('\t'); M[a[0]] = a[2]
PUN = {'、': ',', '。': '.', '《': '«', '》': '»', '！': '!', '（': '(', '）': ')', '，': ',', '：': ':', '；': ';', '？': '?'}


def dec(s):
    return ''.join(PUN.get(c, M.get(c, c)) if ord(c) >= 0x2E80 else c for c in s)


def read(p):
    return open(p, 'rb').read().decode('utf-8', 'replace').replace('\r', '').split('\n')


def main(game='1'):
    out = []
    ko_dir = os.path.join(R, game, 'TEXT', 'CN'); en_dir = os.path.join(R, 'romfs', game, 'TEXT', 'EN')
    for fn in sorted(os.listdir(ko_dir)):
        ko = read(os.path.join(ko_dir, fn)); en = read(os.path.join(en_dir, fn)) if os.path.exists(os.path.join(en_dir, fn)) else []
        for i, k in enumerate(ko):
            e = en[i] if i < len(en) else ''
            tm = re.match(r'\[(\d+:\d+:\d+)\]\s*', k); tk = tm.group(1) if tm else ''
            k2 = dec(k[tm.end():] if tm else k); e2 = re.sub(r'^\[\d+:\d+:\d+\]\s*', '', e)
            if k2.strip() or e2.strip(): out.append('\t'.join([fn, str(i), tk, e2, k2]))
    open(os.path.join(ROOT, 'work', 'remaster', 'sr%s_ko.tsv' % game), 'w', encoding='utf-8').write('file\tline\ttime\ten\tko\n' + '\n'.join(out) + '\n')
    print('sr%s: %d줄' % (game, len(out)))


if __name__ == '__main__':
    main(sys.argv[1] if len(sys.argv) > 1 else '1')
