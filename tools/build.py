# -*- coding: utf-8 -*-
r"""소울 리버 2 (PS2) 한글 빌드 파일 — 2026-12-13 PoC. 디스크 쓰기는 안 함(work/build 만).
  locals.bin = 원래 328줄(한글 바꿈) + 칸 328~330 = 모듈 진입(kflush·kchar·kwidth) + 모듈 + 자막 표 + 한글 장(512×512 8비트)
  SLUS_201.65 = 받침 0x1022B8(52 B) · jal 대상 바꿈(비우기 16·글자 1·폭 2) · 표 포인터 0x2EADA4 초기값 = 대체 표 − 4·328 · 대체 표 = 0x2F97A8(원래 함수 3개)
부호: 한글 k → [0xE0 + k//71][0x80 + k%71] (뒤 바이트 0x80~0xC6 — 버튼 0xC7~0xD3·ASCII 와 안 겹침)."""
import os, sys, struct, re, collections
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE); sys.path.insert(0, HERE)
import module2, krfont2, ee
sys.stdout.reconfigure(encoding='utf-8')
N0 = 328
TRAMP = 0x1022B8
FB = 0x2F97A8
FLUSH_SITES = [0x10eb80, 0x10ed20, 0x10eda4, 0x10eee8, 0x10ef1c, 0x10efb8, 0x10f2b4, 0x10f39c, 0x127fd0, 0x12f20c, 0x12f230,
               0x13d9c0, 0x13e568, 0x177418, 0x177474, 0x177840]
CHAR_SITES = [0x12d25c]
WIDTH_SITES = [0x12cf94, 0x12d408]


def unesc(s): return re.sub(r'\\x([0-9a-f]{2})', lambda m: chr(int(m.group(1), 16)), s.replace('\\n', '\n'))


PUNCT = ",.!?:;)]}'\"~"
WIDTH = None
LINE_W = 540          # 줄 폭(표 단위, ×0.8 = 화면 432 px / 512)
MAX_LINES = 2


def squeeze(t):
    """전프로젝트 규칙: 부호 뒤 공백 1칸 삭제(2칸 이상 채움은 둠)"""
    return re.sub('([' + re.escape(PUNCT) + '])[ ](?![ ])', r'\1', t)


def tw(t):
    """화면 폭(표 단위) — 게임 폭 계산과 같은 규칙: 영문 = 글자 표 폭(정수), 한글 = 22"""
    global WIDTH
    if WIDTH is None:
        import json; WIDTH = {int(k): v for k, v in json.load(open(os.path.join(ROOT, 'data', 'ascii_width.json'))).items()}
    base = sum(22 if 0xAC00 <= ord(c) <= 0xD7A3 else WIDTH.get(ord(c), 0) for c in t)
    # ★부호 오른쪽 여백(전프로젝트 12-17, 모듈 KWIDTH·KCHAR 와 같은 규칙): , . ! ? : ; 뒤가 끝·공백·부호·따옴표·괄호가 아니면 표 단위 8
    return base + 8 * sum(1 for i, c in enumerate(t[:-1]) if c in ',.!?:;' and t[i + 1] not in ' \n,.!?:;\'")')


def wrap_lines(t, n):
    """t 를 n 줄로 균형 있게(가장 긴 줄 최소) — 띄어쓰기 자리에서만"""
    words = t.split(' ')
    if n == 1: return [t]
    best = None
    def rec(i, k):
        if k == 1: return [[' '.join(words[i:])]]
        out = []
        for j in range(i + 1, len(words) - k + 2):
            for rest in rec(j, k - 1): out.append([' '.join(words[i:j])] + rest)
        return out
    for cand in rec(0, n):
        m = max(tw(x) for x in cand)
        if best is None or m < best[0]: best = (m, cand)
    return best[1] if best else [t]


def paginate(t):
    """한 음성 줄 → 쪽 목록(쪽 = 줄 목록). 넘치면 쪽 수를 늘리되 고르게."""
    total = tw(t)
    nl = max(1, -(-total // LINE_W))
    while True:
        npg = -(-nl // MAX_LINES)
        per = -(-nl // npg)
        lines = wrap_lines(t, nl) if nl <= len(t.split(' ')) else [t]
        if all(tw(x) <= LINE_W for x in lines) or nl >= len(t.split(' ')): break
        nl += 1
    npg = -(-len(lines) // MAX_LINES); base, extra = divmod(len(lines), npg)
    pages = []; i = 0
    for k in range(npg):
        c = base + (1 if k < extra else 0); pages.append(lines[i:i + c]); i += c
    return pages


def voice_pages():
    """data/voice_ko_rows.tsv + work/tr/voice_src.tsv → {이름: [(시작, 끝, [줄…]), …]}"""
    src = [l.split('\t') for l in open(os.path.join(ROOT, 'work', 'tr', 'voice_src.tsv'), encoding='utf-8').read().splitlines()[1:]]
    ko = [l.split('\t')[1] for l in open(os.path.join(ROOT, 'data', 'voice_ko_rows.tsv'), encoding='utf-8').read().splitlines()]
    assert len(src) == len(ko)
    by = collections.OrderedDict()
    for (name, line, ms, dur, en, ref), k in zip(src, ko):
        by.setdefault(name, []).append([max(0, int(ms)), int(dur), squeeze(k.strip())])
    out = collections.OrderedDict(); warn = []
    for name, L in by.items():
        pages = []
        for i, (st, dur, k) in enumerate(L):
            en_ms = L[i + 1][0] if i + 1 < len(L) else max(dur, st + 1500) + 200
            if en_ms <= st: en_ms = st + 1500
            pg = paginate(k)
            lens = [sum(len(x) for x in p) for p in pg]; tot = sum(lens); t0 = st
            for p, n in zip(pg, lens):
                t1 = t0 + (en_ms - st) * n // tot
                pages.append((t0, t1, p)); t0 = t1
            if len(pg) > 1 and min(lens) < 6: warn.append((name, k))
            for p in pg:
                for x in p:
                    if tw(x) > LINE_W: warn.append(('넘침', name, x))
        out[name] = pages
    # 리마스터 목록 밖 음성(받아쓰기로 찾음): 이름은 12자까지 비교(모듈 lookup)
    for l in open(os.path.join(ROOT, 'data', 'voice_extra_ko.tsv'), encoding='utf-8').read().splitlines()[1:]:
        name, st, en_ms, en, k = l.split('\t')
        pg = paginate(squeeze(k)); lens = [sum(len(x) for x in p) for p in pg]; t0 = int(st); tot = sum(lens); pages = []
        for p, n in zip(pg, lens):
            t1 = t0 + (int(en_ms) - int(st)) * n // tot; pages.append((t0, t1, p)); t0 = t1
        out[name.lower()[:12]] = pages
    return out, warn


def read_tsv(p):
    L = open(os.path.join(ROOT, 'data', p), encoding='utf-8').read().splitlines()
    return [l.split('\t') for l in L[1:] if l.strip()]


def charset(texts):
    c = collections.Counter(ch for t in texts for ch in t if 0xAC00 <= ord(ch) <= 0xD7A3)
    return [ch for ch, _ in c.most_common()]


def encoder(cs):
    pos = {ch: i for i, ch in enumerate(cs)}
    def enc(s):
        out = bytearray()
        for ch in s:
            o = ord(ch)
            if 0xAC00 <= o <= 0xD7A3:
                k = pos[ch]; out += bytes([0xE0 + k // 71, 0x80 + k % 71])
            elif o < 0x80 or 0xC7 <= o <= 0xD3: out.append(o)
            else: raise ValueError('글꼴 밖 글자 %r in %r' % (ch, s))      # 인코딩 누락 = 빌드 에러
        return bytes(out)
    return enc


def build_locals():
    src = open(os.path.join(ROOT, 'work', 'locals_en.bin'), 'rb').read()
    n = struct.unpack_from('<I', src, 4)[0]; assert n == N0
    S = [src[o:src.index(b'\0', o)] for o in struct.unpack_from('<%dI' % n, src, 8)]
    ui = read_tsv('ui_ko.tsv'); vp, warn = voice_pages()
    for w in warn: print('⚠ 자막', w)
    ui = [(i, en, squeeze(unesc(ko))) for i, en, ko in ui]
    for i, en, ko in ui:
        assert S[int(i)] == unesc(en).encode('latin1'), ('원문 다름', i, S[int(i)])
    texts = [ko for _, _, ko in ui] + ['\n'.join(p) for pages in vp.values() for _, _, p in pages]
    cs = charset(texts); enc = encoder(cs)
    for i, en, ko in ui: S[int(i)] = enc(ko)
    npage = (len(cs) + 99) // 100
    # 배치: 머리 + 표(N0+3) + 문자열 + 모듈 + 자막 표·글 + 장
    head = 8 + 4 * (N0 + 3)
    body = bytearray(); offs = []
    for s in S: offs.append(head + len(body)); body += s + b'\0'
    code_off = (head + len(body) + 15) & ~15
    nmod = module2.assemble(code_off, npage)
    data_end = code_off + ((nmod + 15) & ~15) + 32 + 8 * npage
    sub_off = (data_end + 15) & ~15
    # 자막 표
    by = collections.OrderedDict((n, [(a, b, '\n'.join(p)) for a, b, p in pg]) for n, pg in vp.items())
    sub = bytearray(); fix = []
    for name, pages in by.items():
        sub += name.encode().ljust(12, b'\0')[:12] + struct.pack('<I', len(pages))
        for st, en_ms, ko in pages:
            fix.append(len(sub) + 8); sub += struct.pack('<III', st, en_ms, 0)
    sub += bytes(16)
    txt_off = sub_off + len(sub); txt = bytearray()
    for (name, pages) in by.items():
        pass
    k = 0
    for name, pages in by.items():
        for st, en_ms, ko in pages:
            struct.pack_into('<I', sub, fix[k], txt_off + len(txt)); txt += enc(ko) + b'\0'; k += 1
    raw_off = (txt_off + len(txt) + 0x7F) & ~0x7F
    raws = []; previews = []
    for i in range(npage):
        raw, img = krfont2.page_raw(cs[i * 100:(i + 1) * 100]); raws.append(raw); previews.append(img)
    raw_offs = []; p = raw_off
    for r in raws: raw_offs.append(p); p = (p + len(r) + 0x7F) & ~0x7F
    blob, syms, d0 = module2.build(code_off, npage, raw_offs, sub_off)
    out = bytearray(p)
    struct.pack_into('<II', out, 0, 0, N0 + 3)
    struct.pack_into('<%dI' % N0, out, 8, *offs)
    struct.pack_into('<III', out, 8 + 4 * N0, syms['kflush'], syms['kchar'], syms['kwidth'])
    out[head:head + len(body)] = body
    out[code_off:code_off + len(blob)] = blob
    out[sub_off:sub_off + len(sub)] = sub; out[txt_off:txt_off + len(txt)] = txt
    for r, o in zip(raws, raw_offs): out[o:o + len(r)] = r
    info = dict(nvoice=len(by), npages_sub=sum(len(v) for v in by.values()), cs=cs, syms=syms, code_off=code_off, sub_off=sub_off, raw_offs=raw_offs, d0=d0, npage=npage)
    return bytes(out), info, previews


def jal(t): return 0x0C000000 | ((t >> 2) & 0x3FFFFFF)


def build_elf():
    d = bytearray(open(os.path.join(ROOT, 'work', 'disc', 'SLUS_201.65'), 'rb').read())
    def W(a, v, expect=None):
        o = a - ee.OFF; old = struct.unpack_from('<I', d, o)[0]
        if expect is not None: assert old == expect, ('원본 다름', hex(a), hex(old), hex(expect))
        struct.pack_into('<I', d, o, v)
    # 받침 52 B 원본 확인(빈 printf)
    assert d[TRAMP - ee.OFF:TRAMP - ee.OFF + 52] == ee.D[TRAMP - ee.OFF:TRAMP - ee.OFF + 52] and struct.unpack_from('<I', d, TRAMP - ee.OFF + 0x30)[0] == 0x03E00008
    import keystone
    ks = keystone.Ks(keystone.KS_ARCH_MIPS, keystone.KS_MODE_MIPS32 + keystone.KS_MODE_LITTLE_ENDIAN)
    src = '''.set noreorder
 jr $ra
common:
 lui $t9, 0x2f
 lw $t9, -0x525c($t9)
 addu $t9, $t9, $t8
 lw $t9, 0($t9)
 jr $t9
 nop
e0:
 j common
 addiu $t8, $zero, %d
e1:
 j common
 addiu $t8, $zero, %d
e2:
 j common
 addiu $t8, $zero, %d
''' % (4 * N0, 4 * N0 + 4, 4 * N0 + 8)
    code = bytes(ks.asm(src, TRAMP)[0]); assert len(code) == 52, len(code)
    d[TRAMP - ee.OFF:TRAMP - ee.OFF + 52] = code
    E0, E1, E2 = TRAMP + 0x1C, TRAMP + 0x24, TRAMP + 0x2C
    for a in FLUSH_SITES: W(a, jal(E0), jal(0x12D178))
    for a in CHAR_SITES: W(a, jal(E1), jal(0x12D650))
    for a in WIDTH_SITES: W(a, jal(E2), jal(0x12D5B8))
    W(0x2EADA4, FB - 4 * N0, 0)
    assert d[FB - ee.OFF:FB - ee.OFF + 12] == b'SNDSTRM: cre'
    for i, t in enumerate((0x12D178, 0x12D650, 0x12D5B8)): W(FB + 4 * i, t)
    return bytes(d), dict(E0=E0, E1=E1, E2=E2)


def main():
    loc, info, prev = build_locals()
    elf, ent = build_elf()
    out = os.path.join(ROOT, 'work', 'build'); os.makedirs(out, exist_ok=True)
    open(os.path.join(out, 'locals.bin'), 'wb').write(loc)
    open(os.path.join(out, 'SLUS_201.65'), 'wb').write(elf)
    import hashlib
    print('자막 %d개 %d쪽 · UI %d줄' % (info['nvoice'], info['npages_sub'], len(read_tsv('ui_ko.tsv'))))
    print('한글 %d자 · 장 %d · locals %d → %d B · 진입 %s · 받침 %s' % (len(info['cs']), info['npage'], 7192, len(loc),
          {k: hex(v) for k, v in info['syms'].items()}, {k: hex(v) for k, v in ent.items()}))
    print('SLUS md5', hashlib.md5(elf).hexdigest())
    return loc, info, elf


if __name__ == '__main__':
    main()
