# -*- coding: utf-8 -*-
r"""배포 묶음 — dist/SoulReaver2_PS2_KR_<버전>/ : xdelta + xdelta.exe + readme.txt(CP949) + 한글패치_적용.bat(CP949) (2026-12-13, Giants·1편 make_dist 옮김)
  python tools/make_dist.py  → work/out ISO 를 원본에서 만드는 xdelta, 되짚어 적용해 md5 대조, F: 설치본과도 대조.
readme 머리 = 하스피 양식(«N개의 트랙으로 이루어진 <파일> 의 트랙 1번에 패치하시면 됩니다.» + 원본md5·패치md5(결과 ISO md5) + «입니다»)."""
import hashlib, os, shutil, subprocess, sys, zipfile
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
VER = 'v0.9'
NAME = 'Legacy of Kain - Soul Reaver 2 (USA) (v2.00).iso'
SRC = os.path.join(r'C:\claude\roms\ps2', NAME)
OUT = os.path.join(ROOT, 'work', 'out', NAME)
INST = os.path.join(r'F:\hospi\roms\ps2 roms', NAME)
PKG = 'SoulReaver2_PS2_KR_' + VER
PATCH = PKG + '.xdelta'
XDELTA = r'C:\claude\utils\xdelta.exe'


def md5(p):
    h = hashlib.md5()
    with open(p, 'rb') as f:
        for b in iter(lambda: f.read(1 << 24), b''): h.update(b)
    return h.hexdigest().upper()


README = """1개의 트랙으로 이루어진 {name} 의 트랙 1번에 패치하시면 됩니다.

원본md5 : {src}
패치md5 : {dst}

입니다


레거시 오브 케인: 소울 리버 2 (PS2 북미판 v2.00) 한글 패치 {ver}
============================================================

[ 적용 방법 ]

  1) 원본 {name} 와 같은 폴더에 이 묶음을 통째로 풉니다.
  2) 한글패치_적용.bat 을 실행합니다. 원본 md5 를 먼저 확인하고, 끝난 뒤 결과 md5 까지 검사합니다.
     원본은 .bak 으로 남겨 둡니다.
  3) 바뀐 자료를 디스크 이미지 끝쪽에 덧붙이므로 이미지 크기는 그대로입니다.

  직접 적용:
    xdelta.exe -d -s "원본 iso" "{patch}" "결과 iso"
  (Delta Patcher 같은 xdelta3 GUI 도구로 적용해도 됩니다. 원본이 다르면 xdelta 가 적용을 거부합니다.)


[ 바뀌는 것 ]

  - 메뉴·일시 정지·옵션·메모리 카드 안내·튜토리얼 조작 안내·지역 이름
  - 음성 대사 자막(케인·모비어스·엘더 갓·야노스·보라도어·아리엘·라지엘 독백·적 외침 등 482개)
  - 다크 크로니클(대본) 153쪽 전체
  - 특전: 노스고스의 역사·역사 연표·배우 소개·감사의 말
  - 동영상 자막: 오프닝(프롤로그)·전작 줄거리 오프닝, 특전 녹음 현장 영상 9편·실수 장면 모음 3편


[ 알려진 점 ]

  - 시험 단계 패치입니다. 전체 플레이 검증을 마치지 않았습니다. 잘못된 곳을 알려 주시면 고치겠습니다.
  - 음성은 원본 영어 그대로입니다. 비명·웃음처럼 말이 아닌 소리는 자막이 없습니다.
  - 동영상 자막은 화면에 구워 넣었습니다. 실수 장면 모음 중 알아듣기 어려운 몇 마디(테이크 번호 등)는 자막이 없습니다.
  - 엔딩 스태프 롤은 원문 그대로입니다.
  - 예전 세이브스테이트는 글자·자막 자료가 옛것이라 제대로 안 나올 수 있습니다. 새로 부팅하거나 메모리 카드 세이브로 불러오세요.
"""

BAT = r"""@echo off
chcp 949 >nul
setlocal
set NAME={name}
set PATCH={patch}
set SRCMD5={src}
set DSTMD5={dst}
if not exist "%NAME%" ( echo  [!] "%NAME%" 파일이 이 폴더에 없습니다. & goto END )
echo  [1/3] 원본 검사 중...
set HASH=
for /f "skip=1 tokens=* delims=" %%H in ('certutil -hashfile "%NAME%" MD5') do ( if not defined HASH set HASH=%%H )
set HASH=%HASH: =%
if /I "%HASH%"=="%DSTMD5%" ( echo  [!] 이미 이 버전의 한글 패치가 적용된 파일입니다. & goto END )
if /I not "%HASH%"=="%SRCMD5%" ( echo  [!] 원본 MD5 가 다릅니다. 필요 %SRCMD5% / 현재 %HASH% & goto END )
echo  [2/3] 패치 적용 중...
"%~dp0xdelta.exe" -d -f -s "%NAME%" "%~dp0%PATCH%" "%NAME%.kr"
if errorlevel 1 ( echo  [!] 패치에 실패했습니다. & if exist "%NAME%.kr" del "%NAME%.kr" & goto END )
echo  [3/3] 결과 검사 중...
set HASH2=
for /f "skip=1 tokens=* delims=" %%H in ('certutil -hashfile "%NAME%.kr" MD5') do ( if not defined HASH2 set HASH2=%%H )
set HASH2=%HASH2: =%
if /I not "%HASH2%"=="%DSTMD5%" ( echo  [!] 결과 MD5 가 다릅니다. & del "%NAME%.kr" & goto END )
move /y "%NAME%" "%NAME%.bak" >nul
move /y "%NAME%.kr" "%NAME%" >nul
echo  [OK] 한글 패치 완료. 원본은 "%NAME%.bak" 으로 남겨 두었습니다.
:END
pause
endlocal
"""


def cp949(path, text):
    data = text.replace('\r\n', '\n').replace('\n', '\r\n').encode('cp949')
    open(path, 'wb').write(data)


def main():
    sys.stdout.reconfigure(encoding='utf-8')
    src, dst = md5(SRC), md5(OUT)
    assert md5(INST) == dst, 'F: 설치본과 빌드본이 다름'
    d = os.path.join(ROOT, 'dist', PKG)
    if os.path.isdir(d): shutil.rmtree(d)
    os.makedirs(d)
    patch = os.path.join(d, PATCH)
    subprocess.run([XDELTA, '-e', '-9', '-B', '1073741824', '-f', '-s', SRC, OUT, patch], check=True)
    chk = os.path.join(ROOT, 'work', 'dist_check.iso')
    subprocess.run([XDELTA, '-d', '-f', '-B', '1073741824', '-s', SRC, patch, chk], check=True)
    ok = md5(chk) == dst; os.remove(chk)
    assert ok, 'xdelta 되짚기 결과가 빌드본과 다름'
    shutil.copy2(XDELTA, os.path.join(d, 'xdelta.exe'))
    v = dict(ver=VER, name=NAME, patch=PATCH, src=src, dst=dst)
    readme = README.format(**v)
    assert ('패치md5 : ' + dst) in readme and md5(patch) not in readme
    cp949(os.path.join(d, 'readme.txt'), readme)
    cp949(os.path.join(d, '한글패치_적용.bat'), BAT.format(**v))
    z = os.path.join(ROOT, 'dist', PKG + '.zip')
    with zipfile.ZipFile(z, 'w', zipfile.ZIP_DEFLATED) as zf:
        for fn in sorted(os.listdir(d)): zf.write(os.path.join(d, fn), PKG + '/' + fn)
    print('✅ 원본md5 %s → 패치md5 %s · xdelta %d B · 되짚기 일치 · F: 일치' % (src, dst, os.path.getsize(patch)))
    print('   zip %s %d B · md5 %s' % (os.path.basename(z), os.path.getsize(z), md5(z)))


if __name__ == '__main__':
    main()
