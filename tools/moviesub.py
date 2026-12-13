# -*- coding: utf-8 -*-
r"""PSS 동영상 자막 굽기 (2026-12-13) — 자막 걸린 GOP 만 다시 인코딩해 끼워 넣기

원본 PSS(SR2): 640×480 MPEG-2, 29.97, GOP 마다 시퀀스 머리 + 닫힌 GOP(15 그림, 앞 B 2장) → GOP 묶음은 따로 해독 가능.
  ① ES 를 GOP(B3 부터 다음 B3 앞까지)로 나누고, 자막 구간(data/movie_cues.tsv)이 걸린 GOP 들을 이어진 묶음으로.
  ② 묶음마다: 원래 바이트를 ffmpeg 로 yuv420p 해독 → 자막(RGBA)을 Y·U·V 에 바로 얹음(다른 GOP 와 색 차이 없음)
     → 같은 그림 수로 mpeg2video 인코딩(닫힌 GOP 15·B 2, 비월 원본은 ilme/ildct·아래 필드 먼저)
     → 원래 바이트 수 이하가 될 때까지 비트율 낮춤 → 원래 길이까지 0 채움(시작 코드 앞 0 은 허용) ⇒ 뒤 GOP 위치·소리 동기 그대로.
  ③ tools/pss_remux.py 로 원본 PSS 의 영상 PES 에 채움(PTS/DTS 다시 계산 — 원본 왕복 동일 검산됨).
  자막 = 나눔명조 ExtraBold(게임 자막과 같은 글꼴) 흰 글자 + 검은 테두리, 아래 가운데, 최대 2줄(균형 줄바꿈), 넘치면 쪽 나눔.
  시각: 소리 첫 PTS = 영상 첫 PTS(0.044 s) → 자막 시각 t(소리 기준) = 표시 순번 t×29.97.

  python tools/moviesub.py [이름 …]   → work/build/movie/<이름>.PSS · 미리보기 work/movie/preview/<이름>_*.png
  python tools/moviesub.py --mp4 이름  → work/movie/preview/<이름>.mp4 (볼 용도)
"""
import os, re, sys, subprocess, tempfile, functools
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter
sys.stdout.reconfigure(encoding='utf-8')
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import pss_remux as R
J = lambda *a: os.path.join(ROOT, *a)
FF = r'C:/claude/utils/ffmpeg-9.0.1-essentials_build/bin/ffmpeg.exe'
FONT = r'C:\claude\utils\font\nanum-myeongjo\NanumMyeongjoExtraBold.ttf'
W, H = 640, 480
FPS = 30000 / 1001
FS = 26; LINE = 32; STROKE = 3; MAXW = 590; BOTTOM = 458
PUNCT = ',.!?…~:;'
VBV_BITS = 112 * 16384


def cues():
    out = {}
    for l in open(J('data', 'movie_cues.tsv'), encoding='utf-8').read().splitlines()[1:]:
        p = l.split('\t')
        ko = p[5].strip()
        if not ko or ko == '-': continue
        # 부호 뒤 공백은 줄을 나눈 뒤 줄 안에서만 지운다(wrap) — 먼저 지우면 문장 경계에서 못 꺾음(«구나.더»)
        out.setdefault(p[0], []).append([float(p[1]), float(p[2]), ko])
    for mv, cs in out.items():
        cs.sort()
        for i, c in enumerate(cs):                                       # 겹침 자르기·최소 1초(다음 자막 앞까지)
            nxt = cs[i + 1][0] if i + 1 < len(cs) else 1e9
            c[1] = min(max(c[1], c[0] + 1.0), nxt - 0.05)
    return out


@functools.lru_cache(None)
def font():
    return ImageFont.truetype(FONT, FS)


def tw(s):
    return font().getlength(s)


def nosp(line):
    return re.sub('([%s]) +' % re.escape(PUNCT), r'\1', line)        # 부호 뒤 공백 지움(전 프로젝트 규칙)


SENT_END = '.!?…'


def wrap(t):
    """줄바꿈 — 원래 띄어쓰기로 낱말을 나누고, 줄 폭은 부호 뒤 공백 지운 꼴로 잼.
    줄 수가 홀수(>1)면 한 줄 늘려 쪽(2줄)마다 꽉 차게(꼬리 쪽 방지). 같은 줄 수 안에서 «남는 폭²» 합 최소(균형),
    문장 끝 부호 바로 뒤에서 꺾으면 덤(줄·쪽이 문장 경계에서 갈리게)."""
    words = t.split()
    for x in words:
        if tw(x) > MAXW: sys.exit('⛔ 한 낱말이 화면 폭 넘음 %r' % x)
    BONUS = (MAXW * 0.35) ** 2
    n = max(1, -(-int(tw(nosp(t))) // MAXW))
    while True:
        if n > 1 and n % 2: n += 1
        if n <= len(words):
            m = len(words); INF = float('inf')
            dp = [[INF] * (m + 1) for _ in range(n + 1)]; bk = [[0] * (m + 1) for _ in range(n + 1)]; dp[0][0] = 0
            for k in range(1, n + 1):
                for jj in range(1, m + 1):
                    for ii in range(k - 1, jj):
                        if dp[k - 1][ii] == INF: continue
                        w = tw(nosp(' '.join(words[ii:jj])))
                        if w > MAXW: continue
                        v = dp[k - 1][ii] + (MAXW - w) ** 2
                        if jj < m and words[jj - 1][-1] in SENT_END: v -= BONUS
                        if v < dp[k][jj]: dp[k][jj] = v; bk[k][jj] = ii
            if dp[n][m] < INF:
                out, jj = [], m
                for k in range(n, 0, -1):
                    ii = bk[k][jj]; out.append(nosp(' '.join(words[ii:jj]))); jj = ii
                return out[::-1]
        n += 1


def pages(c):
    """자막 하나 → [(t0, t1, [줄…])] — 2줄씩 쪽, 시간은 글자 수 비례"""
    t0, t1, ko = c
    ls = wrap(ko)
    ps = [ls[i:i + 2] for i in range(0, len(ls), 2)]
    tot = sum(len(''.join(p)) for p in ps); out = []; t = t0
    for p in ps:
        d = (t1 - t0) * len(''.join(p)) / tot
        out.append((t, t + d, p)); t += d
    return out


def render(lines):
    """RGBA 640×480 (가운데·아래 정렬) — 비월 깜빡임 줄이려 알파 세로 1-2-1 흐림"""
    im = Image.new('RGBA', (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    top = BOTTOM - LINE * len(lines)
    for k, s in enumerate(lines):
        x = (W - tw(s)) / 2; y = top + k * LINE
        d.text((x, y), s, font=font(), fill=(255, 255, 255, 255), stroke_width=STROKE, stroke_fill=(0, 0, 0, 255))
    a = np.asarray(im).astype(np.float32)
    al = a[..., 3]
    al = np.concatenate([al[:1], al, al[-1:]])
    a[..., 3] = 0.25 * al[:-2] + 0.5 * al[1:-1] + 0.25 * al[2:]
    return a


def rgb2yuv(rgb):
    r, g, b = rgb[..., 0], rgb[..., 1], rgb[..., 2]
    y = 16 + 0.257 * r + 0.504 * g + 0.098 * b
    u = 128 - 0.148 * r - 0.291 * g + 0.439 * b
    v = 128 + 0.439 * r - 0.368 * g - 0.071 * b
    return y, u, v


@functools.lru_cache(None)
def overlay_planes(key):
    a = render(list(key))
    al = a[..., 3] / 255
    y, u, v = rgb2yuv(a[..., :3])
    al2 = al.reshape(H // 2, 2, W // 2, 2).mean((1, 3))
    u2 = u.reshape(H // 2, 2, W // 2, 2).mean((1, 3)); v2 = v.reshape(H // 2, 2, W // 2, 2).mean((1, 3))
    ys = np.nonzero(al.max(1) > 0)[0]
    return al, y, al2, u2, v2, (ys.min(), ys.max() + 1)


def apply(frame, key):
    al, y, al2, u2, v2, (r0, r1) = overlay_planes(key)
    Y = frame[:H * W].reshape(H, W).astype(np.float32)
    U = frame[H * W:H * W + H * W // 4].reshape(H // 2, W // 2).astype(np.float32)
    V = frame[H * W + H * W // 4:].reshape(H // 2, W // 2).astype(np.float32)
    s = slice(r0, r1); s2 = slice(r0 // 2, (r1 + 1) // 2)
    Y[s] = Y[s] * (1 - al[s]) + y[s] * al[s]
    U[s2] = U[s2] * (1 - al2[s2]) + u2[s2] * al2[s2]
    V[s2] = V[s2] * (1 - al2[s2]) + v2[s2] * al2[s2]
    return np.concatenate([Y.ravel(), U.ravel(), V.ravel()]).clip(0, 255).round().astype(np.uint8)


def gops(es):
    """[(바이트 시작, 끝, 표시 시작 순번, 그림 수)] — GOP = B3(없으면 B8) 부터"""
    starts = []; i = 0
    while True:
        i = es.find(b'\x00\x00\x01\xb8', i)
        if i < 0: break
        j = es.rfind(b'\x00\x00\x01\xb3', max(0, i - 200), i)
        starts.append(j if j >= 0 and es.find(b'\x00\x00\x01\x00', j, i) < 0 else i); i += 4
    starts[0] = 0
    out = []; d = 0
    for k, a in enumerate(starts):
        b = starts[k + 1] if k + 1 < len(starts) else len(es)
        n = es.count(b'\x00\x00\x01\x00', a, b)
        out.append((a, b, d, n)); d += n
    return out


def interlaced(es):
    k = 0
    while True:
        k = es.find(b'\x00\x00\x01\xb5', k + 1)
        if es[k + 4] >> 4 == 8: return not ((es[k + 8] >> 7) & 1)


def decode(m2v_bytes, n, tmp):
    p = os.path.join(tmp, 'in.m2v'); open(p, 'wb').write(m2v_bytes)
    r = subprocess.run([FF, '-v', 'error', '-f', 'mpegvideo', '-i', p, '-fps_mode', 'passthrough', '-f', 'rawvideo', '-pix_fmt', 'yuv420p', '-'],
                       capture_output=True, check=True)
    fs = W * H * 3 // 2
    assert len(r.stdout) == n * fs, ('해독 그림 수', len(r.stdout) // fs, n)
    return [np.frombuffer(r.stdout[i * fs:(i + 1) * fs], np.uint8) for i in range(n)]


def encode(frames, kbps, il, tmp):
    p = os.path.join(tmp, 'out.m2v')
    flags = '+cgop+ilme+ildct' if il else '+cgop'
    cmd = [FF, '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'yuv420p', '-s', '%dx%d' % (W, H), '-r', '30000/1001',
           '-i', '-', '-c:v', 'mpeg2video', '-pix_fmt', 'yuv420p', '-b:v', '%dk' % kbps, '-maxrate', '%dk' % min(9500, kbps * 1.6),
           '-bufsize', str(VBV_BITS), '-g', '15', '-bf', '2', '-sc_threshold', '1000000000', '-flags', flags,
           '-mpv_flags', '+strict_gop', '-qmin', '1', '-intra_vlc', '1', '-dc', '9', '-fps_mode', 'passthrough']
    if il: cmd += ['-vf', 'setfield=bff', '-alternate_scan', '1']
    cmd += ['-f', 'mpeg2video', p]
    pr = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    for f in frames: pr.stdin.write(f.tobytes())
    pr.stdin.close(); assert pr.wait() == 0
    return open(p, 'rb').read()


def build(mv, cs, outdir):
    src = open(J('work', 'movie', 'pss', mv + '.PSS'), 'rb').read()
    es = R.extract_es(src); G = gops(es); il = interlaced(es)
    total = G[-1][2] + G[-1][3]
    # 표시 순번 → 쪽(줄 튜플)
    show = {}
    for c in cs:
        for t0, t1, ls in pages(c):
            for d in range(int(round(t0 * FPS)), min(total, int(round(t1 * FPS)))):
                show[d] = tuple(ls)
    mark = [any(d in show for d in range(g[2], g[2] + g[3])) for g in G]
    segs = []; k = 0
    while k < len(G):
        if mark[k]:
            j = k
            while j + 1 < len(G) and mark[j + 1]: j += 1
            segs.append((k, j)); k = j + 1
        else: k += 1
    new = bytearray(); last = 0; worst = 0
    tmp = tempfile.mkdtemp(prefix='sr2mv_')
    for k, j in segs:
        a, b = G[k][0], G[j][1]; d0 = G[k][2]; n = sum(g[3] for g in G[k:j + 1])
        new += es[last:a]
        fr = decode(es[a:b], n, tmp)
        fr = [apply(f, show[d0 + i]) if (d0 + i) in show else f for i, f in enumerate(fr)]
        kbps = (b - a) * 8 / (n / FPS) / 1000
        for fac in (0.92, 0.8, 0.68, 0.56, 0.45):
            enc = encode(fr, int(kbps * fac), il, tmp)
            assert enc.count(b'\x00\x00\x01\x00') == n, '그림 수 다름'
            if len(enc) <= b - a: break
        else:
            sys.exit('⛔ %s GOP %d~%d 크기 못 맞춤' % (mv, k, j))
        worst = min(worst or 1, fac)
        new += enc + b'\x00' * (b - a - len(enc)); last = b
    new += es[last:]
    assert len(new) == len(es)
    out, cap, ln = R.remux(src, bytes(new))
    os.makedirs(outdir, exist_ok=True)
    open(os.path.join(outdir, mv + '.PSS'), 'wb').write(out)
    nf = sum(G[j][2] + G[j][3] - G[k][2] for k, j in segs)
    print('%-9s 자막 %3d · GOP %d/%d 다시 인코딩(%d 그림) · 최저 비율 %.2f · 크기 같음 %s' %
          (mv, len(cs), sum(mark), len(G), nf, worst, len(out) == len(src)))
    return out


def preview(mv, cs):
    """자막 쪽마다 가운데 프레임 한 장(결과 PSS 에서) → work/movie/preview/<이름>_<초>.png"""
    od = J('work', 'movie', 'preview'); os.makedirs(od, exist_ok=True)
    p = J('work', 'build', 'movie', mv + '.PSS')
    for c in cs[:4] + cs[-2:]:
        for t0, t1, ls in pages(c)[:1]:
            t = (t0 + t1) / 2
            subprocess.run([FF, '-v', 'error', '-y', '-ss', '%.2f' % t, '-i', p, '-frames:v', '1',
                            os.path.join(od, '%s_%06.1f.png' % (mv, t))], check=True)


def mp4(mv):
    od = J('work', 'movie', 'preview'); os.makedirs(od, exist_ok=True)
    subprocess.run([FF, '-v', 'error', '-y', '-i', J('work', 'build', 'movie', mv + '.PSS'), '-vf', 'yadif',
                    '-c:v', 'libx264', '-crf', '20', '-c:a', 'aac', os.path.join(od, mv + '.mp4')], check=True)


def main():
    if sys.argv[1:2] == ['--mp4']:
        for mv in sys.argv[2:]: mp4(mv)
        return
    C = cues()
    names = sys.argv[1:] or sorted(C)
    for mv in names:
        build(mv, C[mv], J('work', 'build', 'movie'))
        preview(mv, C[mv])


if __name__ == '__main__':
    main()
