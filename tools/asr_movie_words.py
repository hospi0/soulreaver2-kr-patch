# -*- coding: utf-8 -*-
r"""동영상 원음 받아쓰기(낱말 시각) — 2026-12-13, 1편에서 옮김(이미 한 편은 건너뜀·편마다 저장). 분리본은 시각이 어긋나(길이 초과) 원음만. 프롬프트 없음.
  whisper-venv python tools/asr_movie_words.py INTRO VERSE CHRONO3 … → work/asr/movie_words.json {이름: [[시작,끝,낱말],…]}"""
import os, sys, json, wave
import numpy as np
from faster_whisper import WhisperModel
sys.stdout.reconfigure(encoding='utf-8')
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
def wav16(n):
    w = wave.open(os.path.join(ROOT, 'work', 'movie_wav', n + '.wav')); sr = w.getframerate(); ch = w.getnchannels()
    a = np.frombuffer(w.readframes(w.getnframes()), '<i2').astype(np.float32) / 32768
    if ch > 1: a = a.reshape(-1, ch).mean(1)
    return np.interp(np.arange(0, len(a), sr / 16000), np.arange(len(a)), a).astype(np.float32)
m = WhisperModel('large-v3', device='cuda', compute_type='float16')
P = os.path.join(ROOT, 'work', 'asr', 'movie_words.json')
out = json.load(open(P, encoding='utf-8')) if os.path.exists(P) else {}
for n in sys.argv[1:]:
    if n in out: continue
    seg, _ = m.transcribe(wav16(n), language='en', beam_size=5, vad_filter=True, word_timestamps=True, condition_on_previous_text=False)
    out[n] = [[w.start, w.end, w.word] for s in seg for w in (s.words or [])]
    print(n, len(out[n]), '낱말', flush=True)
    json.dump(out, open(P, 'w', encoding='utf-8'), ensure_ascii=False)
