"""Transcreve um áudio com o faster-whisper e salva os trechos com minutagem em JSON.

Uso: <python-com-faster-whisper> transcrever.py <audio.wav> <saida.json> [modelo] [idioma]

O áudio é o WAV mono 16 kHz que o baixar.py gera com o ffmpeg. idioma: auto (padrão, detecta
trecho a trecho: bom para vídeo que mistura português e espanhol), pt ou es. Tudo local.
"""

import inspect
import json
import sys
import wave
from pathlib import Path

import numpy as np
from faster_whisper import WhisperModel


def ler_wav(caminho):
    """Lê o WAV direto, sem passar pelo decodificador do faster-whisper (evita conflito de versão do PyAV)."""
    with wave.open(str(caminho), "rb") as w:
        if w.getsampwidth() != 2 or w.getnchannels() != 1 or w.getframerate() != 16000:
            sys.exit("O áudio precisa ser WAV mono 16 kHz de 16 bits (o baixar.py gera assim).")
        dados = w.readframes(w.getnframes())
    return np.frombuffer(dados, dtype=np.int16).astype(np.float32) / 32768.0


def main():
    if len(sys.argv) < 3:
        sys.exit(__doc__)
    audio, saida = ler_wav(sys.argv[1]), Path(sys.argv[2])
    modelo = sys.argv[3] if len(sys.argv) > 3 else "medium"
    idioma = sys.argv[4] if len(sys.argv) > 4 else "auto"
    whisper = WhisperModel(modelo, device="cpu", compute_type="int8")
    opcoes = {"vad_filter": True}
    if idioma != "auto":
        opcoes["language"] = idioma
    elif "multilingual" in inspect.signature(whisper.transcribe).parameters:
        opcoes["multilingual"] = True  # versões novas detectam o idioma trecho a trecho
    segmentos, _ = whisper.transcribe(audio, **opcoes)
    trechos = [{"inicio": round(s.start, 1), "fim": round(s.end, 1), "texto": s.text.strip()} for s in segmentos]
    saida.write_text(json.dumps(trechos, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"{len(trechos)} trechos transcritos", file=sys.stderr)


if __name__ == "__main__":
    main()
