# 레거시 오브 케인: 소울 리버 2 (PS2 북미판 v2.00) 한글 패치

Legacy of Kain: Soul Reaver 2 (USA) (v2.00) PS2판의 한글 패치(v0.91)입니다. 배포 묶음(xdelta)은 릴리즈에 있습니다.

## 바뀌는 것

- 메뉴·일시 정지·옵션·조작 안내 (`locals.bin` 문구 + 한글 2바이트 부호, 글자 그리기 훅)
- 음성 대사 자막 (음성 흐름 칸을 보고 글자 비우기 함수 입구에서 자막 줄 추가, 포즈 중 시계 멈춤)
- 다크 크로니클 대본 153쪽 (그림 쪽을 같은 형식으로 다시 그림)
- 특전: 노스고스의 역사·역사 연표·배우 소개·감사의 말 (글자 지우고 한글 얹기)

## 폴더

- `tools/` — BIGFILE·LZRW1 풀기, 경로 해시, 한글 글자 장(`krfont2.py`), 훅 모듈(`module2.py`), 빌드(`build.py`), 디스크 빌드(`discbuild.py`),
  대본 쪽(`dcpage.py`·`dc_render.py`), 특전 쪽(`bonus32.py`·`bonus_render.py`), 소리 풀기(`stradpcm.py`), 동영상 자막(`moviesub.py`·`moviesub_gop.py`), 배포(`make_dist.py`)
- `docs/` — 조사·작업 기록, 용어·말투

원본 게임 데이터(ROM·그림·음성·영상·대사 원문)는 들어 있지 않습니다.
