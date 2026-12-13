# -*- coding: utf-8 -*-
r"""ISO 빌드 — 2026-12-13 PoC. 원본 ISO 복사본에 제자리 수정(원본은 읽기만).
  SLUS_201.65 : 같은 크기 제자리(LBA 337).
  locals.bin  : BIGFILE 끝(0x541ED000, 0x800 정렬)에 무압축으로 덧붙임 → 항목 {풀린 크기, 새 오프셋, 압축 0} · BIGFILE 크기 늘림(ISO9660+UDF).
                덮는 자리 = BIGFILE 뒤 목록 밖 채움 자료(PSS 꼴, 78 MB) 앞부분.
  동영상     : work/build/movie/<이름>.PSS(tools/moviesub.py, 원본과 같은 크기) → ISO PSS/<이름>.PSS 원래 자리 덮어쓰기(2026-12-13).
  python tools/discbuild.py            # 검사만
  python tools/discbuild.py --write <출력 ISO>"""
import os, sys, struct, shutil, hashlib
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE); sys.path.insert(0, HERE)
import bigfile2 as B, bighash2 as H, isofs
sys.stdout.reconfigure(encoding='utf-8')


def replacements():
    """{BIGFILE 경로: 새 바이트} — locals + 다크 크로니클 쪽(work/dc_kr/raw, 원본과 같은 크기 검사)"""
    R = {'PS2English\\locals.bin': open(os.path.join(ROOT, 'work', 'build', 'locals.bin'), 'rb').read()}
    d = os.path.join(ROOT, 'work', 'dc_kr', 'raw')
    if os.path.isdir(d):
        for fn in sorted(os.listdir(d)):
            c, p = map(int, fn[2:-4].split('_')); R['PS2English\\dc%d_%d.raw' % (c, p)] = open(os.path.join(d, fn), 'rb').read()
    d = os.path.join(ROOT, 'work', 'bonus_kr')            # 특전 글자 쪽(32비트, 원본 머리·알파 그대로)
    if os.path.isdir(d):
        import numpy as np, bonus32
        from PIL import Image
        f = open(B.ISO, 'rb'); E = {e[0]: e for e in B.entries(f)}
        for fn in sorted(os.listdir(d)):
            if not fn.endswith('.png') or '_' not in fn or fn.startswith('_') or '지움' in fn: continue
            name = fn[:-4]; path = 'PS2English\\%s.raw' % name
            orig = bonus32.load(f, E, path); o = bonus32.decode(orig)
            rgb = np.asarray(Image.open(os.path.join(d, fn)).convert('RGB'))
            img = np.concatenate([rgb, o[..., 3:4]], 2)
            R[path] = bonus32.encode(img, orig)
    return R


def plan():
    f = open(B.ISO, 'rb'); E = B.entries(f)
    idx = {e[0]: i for i, e in enumerate(E)}
    elf = open(os.path.join(ROOT, 'work', 'build', 'SLUS_201.65'), 'rb').read()
    items = []; off = (B.BIG_SIZE + 0x7FF) & ~0x7FF
    for path, data in replacements().items():
        i = idx[H.h(path)]
        if path.endswith('.raw'): assert len(data) == E[i][1], ('크기 다름', path, len(data), E[i][1])
        items.append((path, i, off, data)); off = (off + len(data) + 0x7FF) & ~0x7FF
    new_size = items[-1][2] + len(items[-1][3])
    assert B.BIG_LBA * 2048 + new_size <= os.path.getsize(B.ISO), 'ISO 끝 넘음'
    n = len(E)
    for k, (path, i, o, data) in enumerate(items): items[k] = (path, i, o, data, B.BIG_LBA * 2048 + 4 + 4 * n + 12 * i)
    return dict(items=items, new_size=new_size, elf=elf, n=len(items))


def movies():
    d = os.path.join(ROOT, 'work', 'build', 'movie')
    if not os.path.isdir(d): return {}
    return {('PSS/EXTRAS/' if fn.startswith('OUTAKES') else 'PSS/') + fn: os.path.join(d, fn)   # 실수 장면은 EXTRAS 아래
            for fn in sorted(os.listdir(d)) if fn.endswith('.PSS')}


def write(out):
    p = plan()
    M = movies()
    shutil.copyfile(B.ISO, out)
    with open(out, 'r+b') as f:
        fs = isofs.IsoFs(f)
        lba, sz, _ = fs.iso['SLUS_201.65']; assert sz == len(p['elf'])
        f.seek(lba * 2048); f.write(p['elf'])
        for path, i, o, data, ep in p['items']:
            f.seek(B.BIG_LBA * 2048 + o); f.write(data)
            f.seek(ep); f.write(struct.pack('<3I', len(data), o, 0))
        fs.set_file('BIGFILE.DAT', B.BIG_LBA, p['new_size'])
        big0, big1 = B.BIG_LBA * 2048, B.BIG_LBA * 2048 + p['new_size']
        for path, fp in M.items():
            lba, sz, _ = fs.iso[path]; data = open(fp, 'rb').read()
            assert len(data) == sz, (path, len(data), sz)
            assert lba * 2048 + sz <= big0 or lba * 2048 >= big1, ('BIGFILE 구역과 겹침', path)
            f.seek(lba * 2048); f.write(data)
    # 되읽기 검산
    with open(out, 'rb') as f:
        fs = isofs.IsoFs(f)
        assert fs.iso['BIGFILE.DAT'][:2] == (B.BIG_LBA, p['new_size']) and fs.udf['BIGFILE.DAT'][:2] == (B.BIG_LBA, p['new_size'])
        for path, i, o0, data, ep in p['items']:
            f.seek(ep); u, o, c = struct.unpack('<3I', f.read(12)); assert (u, o, c) == (len(data), o0, 0), path
            f.seek(B.BIG_LBA * 2048 + o); assert f.read(u) == data, path
        lba, sz, _ = fs.iso['SLUS_201.65']; f.seek(lba * 2048); assert f.read(sz) == p['elf']
        for path, fp in M.items():
            lba, sz, _ = fs.iso[path]; f.seek(lba * 2048); assert f.read(sz) == open(fp, 'rb').read(), path
    print('동영상 %d편 덮어씀' % len(M), ' '.join(k.split('/')[-1][:-4] for k in M))
    h = hashlib.md5()
    with open(out, 'rb') as f:
        for b in iter(lambda: f.read(1 << 24), b''): h.update(b)
    print('✅', out, 'md5', h.hexdigest())


if __name__ == '__main__':
    p = plan()
    print('바꾸는 파일 %d개(BIGFILE 끝에 무압축) · BIGFILE %d → %d B · ISO 여유 %d B' % (p['n'], B.BIG_SIZE, p['new_size'], os.path.getsize(B.ISO) - B.BIG_LBA * 2048 - p['new_size']))
    if '--write' in sys.argv: write(sys.argv[sys.argv.index('--write') + 1])
