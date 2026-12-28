"""Vocali: dall'audio al testo e dal testo all'audio."""
import subprocess
import tempfile
from pathlib import Path

import mlx.core as mx
import numpy as np
from mlx_audio.stt import load as carica_ascolto
from mlx_audio.tts.utils import load as carica_voce

from . import Pigro, RichiestaErrata

ASCOLTO = "CohereLabs/cohere-transcribe-2.0"
VOCE = "mlx-community/Voxtral-4B-TTS-2603-mlx-bf16"
PARLANTE = "it_male"
FORMATI = "ogg,mp3,mov,wav,flac,aac,matroska,caf,amr,aiff"   # niente scalette, che possono indicare altri file
MAX_SECONDI = 600
MAX_TESTO = 1500
INATTIVO = 600   # secondi prima di liberare la memoria; ricaricare richiede 3-5 secondi


def ffmpeg(*argomenti, dati):
    r = subprocess.run(["/opt/homebrew/bin/ffmpeg", "-v", "error", "-nostdin", *argomenti],
                       input=dati, capture_output=True, timeout=60)
    if r.returncode:
        raise RichiestaErrata
    return r.stdout


class Voce:
    def __init__(self):
        self.orecchio = Pigro(lambda: carica_ascolto(ASCOLTO), INATTIVO)
        self.bocca = Pigro(lambda: carica_voce(VOCE), INATTIVO)

    def riposa(self):
        self.orecchio.riposa()
        self.bocca.riposa()

    def ascolta(self, audio):
        with tempfile.NamedTemporaryFile() as f:   # alcuni formati non si leggono in sequenza
            Path(f.name).write_bytes(audio)
            pcm = ffmpeg("-protocol_whitelist", "file", "-format_whitelist", FORMATI, "-i", f.name, "-vn", "-t", str(MAX_SECONDI),
                         "-ac", "1", "-ar", "16000", "-f", "f32le", "pipe:1", dati=None)
        onda = np.frombuffer(pcm, dtype=np.float32)
        if onda.size < 1600:
            return {"testo": ""}
        r = self.orecchio().generate(onda, language="it", transcript_mode="clean", sample_rate=16000)
        mx.clear_cache()
        return {"testo": r.text.strip()}

    def parla(self, testo):
        testo = str(testo).strip()[:MAX_TESTO]
        if not testo:
            raise RichiestaErrata
        pezzi = list(self.bocca().generate(text=testo, voice=PARLANTE))
        onda = np.concatenate([np.array(p.audio, dtype=np.float32).reshape(-1) for p in pezzi])
        frequenza = str(pezzi[0].sample_rate)
        mx.clear_cache()
        return ffmpeg("-f", "f32le", "-ar", frequenza, "-ac", "1", "-i", "pipe:0",
                      "-af", "loudnorm=I=-16:TP=-1.5", "-ar", "48000", "-c:a", "libopus", "-b:a", "40k",
                      "-f", "ogg", "pipe:1", dati=onda.tobytes())
