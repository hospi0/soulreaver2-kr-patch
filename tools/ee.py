# -*- coding: utf-8 -*-
"""SLUS_201.65 EE 역어셈블·참조 찾기(capstone MIPS64 LE, 2026-12-13). 주소 = 파일 오프셋 + 0xFF000(.text·.data·.rodata 공통)."""
import struct, capstone
EXE = 'work/disc/SLUS_201.65'
D = open(EXE, 'rb').read()
OFF = 0xFF000
TEXT = (0x100000, 0x214f28)
md = capstone.Cs(capstone.CS_ARCH_MIPS, capstone.CS_MODE_MIPS64 + capstone.CS_MODE_LITTLE_ENDIAN)
def w(a): return struct.unpack_from('<I', D, a - OFF)[0]
R = ['zero','at','v0','v1','a0','a1','a2','a3','t0','t1','t2','t3','t4','t5','t6','t7','s0','s1','s2','s3','s4','s5','s6','s7','t8','t9','k0','k1','gp','sp','fp','ra']
def dis1(a):
    x = w(a); op = x >> 26; rs, rt = (x >> 21) & 31, (x >> 16) & 31; imm = x & 0xFFFF; simm = imm - 0x10000 if imm & 0x8000 else imm
    if op == 0x1E: return 'lq $%s, %d($%s)' % (R[rt], simm, R[rs])
    if op == 0x1F: return 'sq $%s, %d($%s)' % (R[rt], simm, R[rs])
    if op == 0x1C: return 'mmi .word 0x%08x' % x
    for i in md.disasm(D[a - OFF:a - OFF + 4], a): return '%s %s' % (i.mnemonic, i.op_str)
    return '.word 0x%08x' % x
def dis(a, n=40):
    return ['%08x  %s' % (a + 4 * k, dis1(a + 4 * k)) for k in range(n)]
def refs(target):
    """lui rX,hi + addiu/ori/lw…(rX) lo 짝으로 target 을 만드는 곳."""
    out = []; hi = {}
    for a in range(TEXT[0], TEXT[1], 4):
        x = w(a); op = x >> 26
        if op == 0x0F: hi[(x >> 16) & 31] = ((x & 0xFFFF) << 16, a)
        elif op in (0x09, 0x23, 0x2B, 0x21, 0x25, 0x20, 0x24, 0x0D, 0x37, 0x3F):
            rs = (x >> 21) & 31
            if rs in hi and a - hi[rs][1] < 64:
                imm = x & 0xFFFF
                v = (hi[rs][0] | imm) if op == 0x0D else (hi[rs][0] + (imm - 0x10000 if imm & 0x8000 else imm)) & 0xFFFFFFFF
                if v == target: out.append(a)
    return out
def jals(target):
    return [a for a in range(TEXT[0], TEXT[1], 4) if w(a) == (0x0C000000 | (target >> 2) & 0x3FFFFFF)]
