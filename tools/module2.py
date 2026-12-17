# -*- coding: utf-8 -*-
r"""소울 리버 2 (PS2) 한글 모듈 — 2026-12-13 PoC. locals.bin 뒤에 실려 게임 힙에 올라감(위치 독립: 기준 = *(0x2EADA0) locals 머리).
진입 3개(locals 문자열 칸 N, N+1, N+2 — 적재기가 오프셋→절대 주소로 바꿔 줌, 받침 0x1022B8 이 표에서 읽어 jr):
  KFLUSH  (FONT_Flush 0x12D178 16곳) : 첫 호출 때 초기화(FlushCache, 한글 장 → 0x171BF0 텍스처 핸들) · CP0 Count 시계 ·
           음성 흐름 칸 0x32AD20×8(+0xD0 사용, +0x50==4 재생, +0 이름) → 자막 표 → 쪽 → 가운데 출력 0x12D438(글, SUB_Y) → j 0x12D178
  KCHAR   (0x12D25C 의 jal 0x12D650) : 앞 바이트 0xE0~0xFF + 뒤 0x80~0xC6(부르는 쪽 s0 = 글자 포인터) → 표 칸 1(0x268D20)에 u,v,KW,24 를 쓰고
           글꼴 핸들 0x268D08 을 한글 장으로 잠깐 바꿔 0x12D650(1) → 되돌림. 뒤 바이트 단독 = 폭 0. 나머지 = 원래 함수로.
  KWIDTH  (0x12CF94·0x12D408 의 jal 0x12D5B8) : 원래 폭 계산(표 0x268D18 폭, cvt.w.s 절삭 누적, ×0.8÷0x6DC63C) + 한글 앞 바이트 KW, 뒤 0.
소리 일시 정지 표시 0x23C180(0x10A590 에서 1·0x10A620 에서 0, 포즈 스테이트로 확인)이 1 이면 자막 시계를 멈춤(하스피 «포즈 때 자막이 혼자 흘러가» 12-13).
s 레지스터는 안 씀(EE 128비트 보존 문제 피함) — 호출 사이 값은 스택."""
import os, sys, struct
import keystone
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)

KW = 22
SUB_Y = 399      # 두 줄 쪽 첫 줄 위(448 기준) — 12-17 하스피 «밑 빈 공간에» (예전 352). 아래 검은 띠 391.6~448, 줄 간격 24, 글자 높이 ≈17
SUB_Y1 = 411     # 한 줄 쪽
PADT = 8         # ★전프로젝트(12-17) 부호 오른쪽 여백: 표 단위 8 = 6.4 px = 공백(11 px)×0.6 — 부호 뒤가 끝·줄바꿈·공백·부호면 없음
PADF = 0x40CCCCCD  # 6.4f
ORIG = dict(FLUSH=0x12D178, CHAR=0x12D650, WIDTH=0x12D5B8)
LBASE = 0x2EADA0            # locals 머리 포인터 전역
FONTH = 0x268D08            # 글꼴 텍스처 핸들 전역
T1 = 0x268D20               # 표 칸 1 (0x268D10 + 16)
TW = 0x268D18               # 표 폭 칸(칸 c = TW + 16c)
SCALEX = 0x6DC63C
SLOTS = 0x32AD20

ASM = r'''
.set noreorder
kflush:
  addiu $sp, $sp, -64
  sw $ra, 60($sp)
  lui $t9, 0x2f
  lw $t9, -0x5260($t9)
  sw $t9, 56($sp)
  lw $t0, D_FLAG($t9)
  bnez $t0, f_inited
  nop
  addiu $v1, $zero, 0x64
  addiu $a0, $zero, 0
  syscall
  addiu $v1, $zero, 0x64
  addiu $a0, $zero, 2
  syscall
  sw $zero, 48($sp)
f_pg:
  lw $t9, 56($sp)
  lw $t0, 48($sp)
  sltiu $t1, $t0, NPAGE
  beqz $t1, f_pgdone
  sll $t1, $t0, 2
  addu $t1, $t1, $t9
  lw $a0, D_RAW($t1)
  addu $a0, $a0, $t9
  jal 0x171bf0
  nop
  lw $t9, 56($sp)
  lw $t0, 48($sp)
  lw $v0, 0x18($v0)
  sll $t1, $t0, 2
  addu $t1, $t1, $t9
  sw $v0, D_OBJ($t1)
  addiu $t0, $t0, 1
  b f_pg
  sw $t0, 48($sp)
f_pgdone:
  lw $t9, 56($sp)
  addiu $t0, $zero, 1
  sw $t0, D_FLAG($t9)
  mfc0 $t0, $9
  sw $t0, D_LAST($t9)
f_inited:
  lw $t9, 56($sp)
  mfc0 $t0, $9
  lw $t1, D_LAST($t9)
  sw $t0, D_LAST($t9)
  subu $t1, $t0, $t1
  lui $t7, 0x24
  lw $t7, -0x3e80($t7)
  bnez $t7, f_clkdone
  nop
  lw $t2, D_ACC($t9)
  addu $t2, $t2, $t1
  lui $t3, 4
  ori $t3, $t3, 0x8000
  divu $zero, $t2, $t3
  mflo $t4
  mfhi $t5
  sw $t5, D_ACC($t9)
  lw $t6, D_MS($t9)
  addu $t6, $t6, $t4
  sw $t6, D_MS($t9)
f_clkdone:
  lui $t0, 0x33
  addiu $t0, $t0, -0x52e0
  addiu $t7, $zero, 8
f_scan:
  lw $t1, 0xd0($t0)
  beqz $t1, f_next
  lw $t1, 0x50($t0)
  addiu $t2, $zero, 4
  bne $t1, $t2, f_next
  nop
  sw $t0, 40($sp)
  sw $t7, 44($sp)
  bal lookup
  move $a0, $t0
  lw $t0, 40($sp)
  bnez $v0, f_found
  lw $t7, 44($sp)
f_next:
  addiu $t7, $t7, -1
  bnez $t7, f_scan
  addiu $t0, $t0, 0xd8
  lw $t9, 56($sp)
  b f_done
  sw $zero, D_CURE($t9)
f_found:
  lw $t9, 56($sp)
  lw $t1, D_CUR($t9)
  lw $t2, D_CURE($t9)
  bne $t1, $t0, f_new
  nop
  beq $t2, $v0, f_old
  nop
f_new:
  sw $t0, D_CUR($t9)
  sw $v0, D_CURE($t9)
  lw $t3, D_MS($t9)
  sw $t3, D_T0($t9)
f_old:
  lw $t3, D_MS($t9)
  lw $t4, D_T0($t9)
  subu $t3, $t3, $t4
  lw $t5, 12($v0)
  addiu $t6, $v0, 16
f_pl:
  beqz $t5, f_done
  lw $t1, 0($t6)
  sltu $t2, $t3, $t1
  bnez $t2, f_pn
  lw $t1, 4($t6)
  sltu $t2, $t3, $t1
  beqz $t2, f_pn
  nop
  lw $a0, 8($t6)
  addu $a0, $a0, $t9
  move $t7, $a0
  addiu $a1, $zero, SUB_Y1
f_nl:
  lbu $t8, 0($t7)
  beqz $t8, f_go
  addiu $t7, $t7, 1
  addiu $t8, $t8, -10
  bnez $t8, f_nl
  nop
  addiu $a1, $zero, SUB_Y
f_go:
  jal 0x12d438
  nop
  b f_done
  nop
f_pn:
  addiu $t5, $t5, -1
  b f_pl
  addiu $t6, $t6, 12
f_done:
  lw $ra, 60($sp)
  j 0x12d178
  addiu $sp, $sp, 64

lookup:
  lui $t9, 0x2f
  lw $t9, -0x5260($t9)
  addiu $t1, $t9, D_SUB
l_ent:
  lbu $t2, 0($t1)
  beqz $t2, l_none
  move $t3, $zero
l_cmp:
  addu $t4, $a0, $t3
  lbu $t4, 0($t4)
  addiu $t5, $t4, -0x41
  sltiu $t5, $t5, 26
  beqz $t5, l_lc
  nop
  ori $t4, $t4, 0x20
l_lc:
  addu $t5, $t1, $t3
  lbu $t5, 0($t5)
  bne $t4, $t5, l_skip
  nop
  beqz $t4, l_hit
  addiu $t3, $t3, 1
  sltiu $t5, $t3, 12
  bnez $t5, l_cmp
  nop
l_hit:
  jr $ra
  move $v0, $t1
l_skip:
  lw $t2, 12($t1)
  sll $t3, $t2, 3
  sll $t2, $t2, 2
  addu $t2, $t2, $t3
  addu $t1, $t1, $t2
  b l_ent
  addiu $t1, $t1, 16
l_none:
  jr $ra
  move $v0, $zero

kchar:
  andi $t0, $a0, 0xff
  sltiu $t1, $t0, 0x80
  bnez $t1, c_orig
  sltiu $t1, $t0, 0xc7
  bnez $t1, c_zero
  sltiu $t1, $t0, 0xe0
  bnez $t1, c_orig
  nop
  lbu $t2, 1($s0)
  addiu $t2, $t2, -0x80
  sltiu $t1, $t2, 0x47
  beqz $t1, c_zero
  addiu $t0, $t0, -0xe0
  sll $t1, $t0, 6
  sll $t3, $t0, 3
  subu $t3, $t3, $t0
  addu $t1, $t1, $t3
  addu $t1, $t1, $t2
  addiu $t3, $zero, 100
  divu $zero, $t1, $t3
  mflo $t4
  mfhi $t5
  sltiu $t1, $t4, NPAGE
  beqz $t1, c_zero
  addiu $t3, $zero, 10
  divu $zero, $t5, $t3
  mflo $t6
  mfhi $t7
  sll $t1, $t7, 4
  sll $t7, $t7, 3
  addu $t7, $t7, $t1
  sll $t1, $t6, 4
  sll $t6, $t6, 3
  addu $t6, $t6, $t1
  lui $t9, 0x27
  mtc1 $t7, $f1
  cvt.s.w $f1, $f1
  swc1 $f1, -0x72e0($t9)
  mtc1 $t6, $f1
  cvt.s.w $f1, $f1
  swc1 $f1, -0x72dc($t9)
  addiu $t1, $zero, KW
  mtc1 $t1, $f1
  cvt.s.w $f1, $f1
  swc1 $f1, -0x72d8($t9)
  addiu $t1, $zero, 24
  mtc1 $t1, $f1
  cvt.s.w $f1, $f1
  swc1 $f1, -0x72d4($t9)
  lui $t8, 0x2f
  lw $t8, -0x5260($t8)
  sll $t4, $t4, 2
  addu $t8, $t8, $t4
  lw $t8, D_OBJ($t8)
  addiu $sp, $sp, -32
  sw $ra, 28($sp)
  lw $t1, -0x72f8($t9)
  sw $t1, 24($sp)
  sw $t8, -0x72f8($t9)
  jal 0x12d650
  addiu $a0, $zero, 1
  lw $t1, 24($sp)
  lui $t9, 0x27
  sw $t1, -0x72f8($t9)
  lw $ra, 28($sp)
  jr $ra
  addiu $sp, $sp, 32
c_zero:
  mtc1 $zero, $f0
  jr $ra
  nop
c_orig:
  addiu $t1, $zero, 0x2c
  beq $t0, $t1, c_p
  addiu $t1, $zero, 0x2e
  beq $t0, $t1, c_p
  addiu $t1, $zero, 0x21
  beq $t0, $t1, c_p
  addiu $t1, $zero, 0x3f
  beq $t0, $t1, c_p
  addiu $t1, $zero, 0x3a
  beq $t0, $t1, c_p
  addiu $t1, $zero, 0x3b
  beq $t0, $t1, c_p
  nop
  j 0x12d650
  nop
c_p:
  lbu $t2, 1($s0)
  addiu $t1, $zero, 0x0
  beq $t2, $t1, c_nopad
  addiu $t1, $zero, 0xa
  beq $t2, $t1, c_nopad
  addiu $t1, $zero, 0x20
  beq $t2, $t1, c_nopad
  addiu $t1, $zero, 0x2c
  beq $t2, $t1, c_nopad
  addiu $t1, $zero, 0x2e
  beq $t2, $t1, c_nopad
  addiu $t1, $zero, 0x21
  beq $t2, $t1, c_nopad
  addiu $t1, $zero, 0x3f
  beq $t2, $t1, c_nopad
  addiu $t1, $zero, 0x3a
  beq $t2, $t1, c_nopad
  addiu $t1, $zero, 0x3b
  beq $t2, $t1, c_nopad
  addiu $t1, $zero, 0x27
  beq $t2, $t1, c_nopad
  addiu $t1, $zero, 0x22
  beq $t2, $t1, c_nopad
  addiu $t1, $zero, 0x29
  beq $t2, $t1, c_nopad
  nop
  addiu $sp, $sp, -16
  sw $ra, 12($sp)
  jal 0x12d650
  nop
  lw $ra, 12($sp)
  addiu $sp, $sp, 16
  lui $at, 0x40cc
  ori $at, $at, 0xcccd
  mtc1 $at, $f1
  lui $t1, 0x6e
  lwc1 $f2, -0x39c4($t1)
  div.s $f1, $f1, $f2
  jr $ra
  add.s $f0, $f0, $f1
c_nopad:
  j 0x12d650
  nop

kwidth:
  blez $a1, w_zero
  move $v1, $zero
  lui $t9, 0x27
  addiu $t9, $t9, -0x72e8
w_loop:
  lbu $t0, 0($a0)
  addiu $a1, $a1, -1
  addiu $t1, $zero, 0xa
  beq $t0, $t1, w_next
  nop
  beqz $t0, w_next
  sltiu $t1, $t0, 0x80
  bnez $t1, w_tab
  sltiu $t1, $t0, 0xc7
  bnez $t1, w_next
  sltiu $t1, $t0, 0xe0
  bnez $t1, w_tab
  nop
  b w_next
  addiu $v1, $v1, KW
w_tab:
  sll $t1, $t0, 4
  addu $t1, $t1, $t9
  lwc1 $f0, 0($t1)
  mtc1 $v1, $f1
  cvt.s.w $f1, $f1
  add.s $f1, $f1, $f0
  cvt.w.s $f0, $f1
  mfc1 $v1, $f0
  addiu $t1, $zero, 0x2c
  beq $t0, $t1, w_p
  addiu $t1, $zero, 0x2e
  beq $t0, $t1, w_p
  addiu $t1, $zero, 0x21
  beq $t0, $t1, w_p
  addiu $t1, $zero, 0x3f
  beq $t0, $t1, w_p
  addiu $t1, $zero, 0x3a
  beq $t0, $t1, w_p
  addiu $t1, $zero, 0x3b
  beq $t0, $t1, w_p
  nop
  b w_next
  nop
w_p:
  blez $a1, w_next
  nop
  lbu $t2, 1($a0)
  addiu $t1, $zero, 0x0
  beq $t2, $t1, w_next
  addiu $t1, $zero, 0xa
  beq $t2, $t1, w_next
  addiu $t1, $zero, 0x20
  beq $t2, $t1, w_next
  addiu $t1, $zero, 0x2c
  beq $t2, $t1, w_next
  addiu $t1, $zero, 0x2e
  beq $t2, $t1, w_next
  addiu $t1, $zero, 0x21
  beq $t2, $t1, w_next
  addiu $t1, $zero, 0x3f
  beq $t2, $t1, w_next
  addiu $t1, $zero, 0x3a
  beq $t2, $t1, w_next
  addiu $t1, $zero, 0x3b
  beq $t2, $t1, w_next
  addiu $t1, $zero, 0x27
  beq $t2, $t1, w_next
  addiu $t1, $zero, 0x22
  beq $t2, $t1, w_next
  addiu $t1, $zero, 0x29
  beq $t2, $t1, w_next
  nop
  addiu $v1, $v1, PADT
w_next:
  bnez $a1, w_loop
  addiu $a0, $a0, 1
  mtc1 $v1, $f0
  cvt.s.w $f0, $f0
  lui $at, 0x3f4c
  ori $at, $at, 0xcccd
  mtc1 $at, $f2
  lui $t1, 0x6e
  lwc1 $f1, -0x39c4($t1)
  mul.s $f0, $f0, $f2
  jr $ra
  div.s $f0, $f0, $f1
w_zero:
  mtc1 $zero, $f0
  jr $ra
  nop
'''
VARS = ['D_FLAG', 'D_LAST', 'D_ACC', 'D_MS', 'D_CUR', 'D_CURE', 'D_T0']


def assemble(code_off, npage):
    """code_off = 파일 안 코드 시작. 자료 = 코드 뒤(변수 7개 · D_OBJ[npage] · D_RAW[npage]) · D_SUB 는 호출자가 정함."""
    ks = keystone.Ks(keystone.KS_ARCH_MIPS, keystone.KS_MODE_MIPS32 + keystone.KS_MODE_LITTLE_ENDIAN)
    def asm(subs):
        src = ASM
        for k, v in sorted(subs.items(), key=lambda kv: -len(kv[0])): src = src.replace(k, str(v))
        enc, _ = ks.asm(src, 0)
        return bytes(enc)
    probe = dict({k: 0 for k in VARS}, D_OBJ=0, D_RAW=0, D_SUB=0, NPAGE=npage, KW=KW, SUB_Y=SUB_Y, SUB_Y1=SUB_Y1, PADT=PADT)
    n = len(asm(probe))
    return n


def build(code_off, npage, raw_offs, sub_off):
    ks = keystone.Ks(keystone.KS_ARCH_MIPS, keystone.KS_MODE_MIPS32 + keystone.KS_MODE_LITTLE_ENDIAN)
    n = assemble(code_off, npage)
    d0 = code_off + ((n + 15) & ~15)
    subs = {k: d0 + 4 * i for i, k in enumerate(VARS)}
    subs.update(D_OBJ=d0 + 32, D_RAW=d0 + 32 + 4 * npage, D_SUB=sub_off, NPAGE=npage, KW=KW, SUB_Y=SUB_Y, SUB_Y1=SUB_Y1, PADT=PADT)
    assert d0 + 32 + 8 * npage < 0x7FFF and sub_off < 0x7FFF, '16비트 변위 넘음'
    src = ASM
    for k, v in sorted(subs.items(), key=lambda kv: -len(kv[0])): src = src.replace(k, str(v))
    enc, _ = ks.asm(src, code_off)   # 주소 = 파일 오프셋(위치 독립: jal 은 절대, bal/b 는 상대)
    code = bytes(enc); assert len(code) == n
    syms = {}
    for name in ('kflush', 'kchar', 'kwidth', 'lookup'):
        e2, _ = ks.asm(src.split(name + ':')[0] + name + ':\n nop', code_off); syms[name] = code_off + len(e2) - 4
    data = bytearray(32 + 8 * npage)
    for i, r in enumerate(raw_offs): struct.pack_into('<I', data, 32 + 4 * npage + 4 * i, r)
    return code + bytes(d0 - code_off - len(code)) + bytes(data), syms, d0
