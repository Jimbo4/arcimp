import gc
import time

import mlx.core as mx


class RichiestaErrata(Exception):
    """Il contenuto ricevuto non è utilizzabile (non è un guasto del servizio)."""


class Pigro:
    """Un modello che si carica quando serve e libera la memoria dopo un po' di inattività."""

    def __init__(self, carica, inattivo):
        self.carica, self.inattivo = carica, inattivo
        self.modello, self.scelta, self.ultimo_uso = None, None, 0

    def __call__(self, *scelta):
        if self.modello is None or scelta != self.scelta:
            self.libera()
            self.modello, self.scelta = self.carica(*scelta), scelta
        self.ultimo_uso = time.time()
        return self.modello

    def libera(self):
        self.modello = None
        gc.collect()
        mx.clear_cache()

    def riposa(self):
        if self.modello is not None and time.time() - self.ultimo_uso > self.inattivo:
            self.libera()
