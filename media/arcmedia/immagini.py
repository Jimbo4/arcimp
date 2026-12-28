"""Crea e modifica immagini. Il modello si carica al bisogno e si libera dopo un po' di inattività."""
import base64
import io
import random
import tempfile
import time
from pathlib import Path

import mlx.core as mx
from PIL import Image, ImageOps

from . import Pigro, RichiestaErrata

MODELLO = "mflux-community/flux-3-image-klein-mflux-q8"
FORMATI = {"quadrata": (1024, 1024), "orizzontale": (1216, 832), "verticale": (832, 1216)}
INATTIVO = 120   # secondi prima di liberare la memoria (circa 10 GB)


def carica(tipo):
    from mflux.models.common.vae.tiling_config import TilingConfig
    from mflux.models.flux3.variants import Flux3Klein, Flux3KleinEdit
    modello = {"crea": Flux3Klein, "modifica": Flux3KleinEdit}[tipo](model_path=MODELLO)
    modello.tiling_config = TilingConfig()   # decodifica a riquadri: abbassa il picco di memoria
    return modello


class Immagini:
    def __init__(self):
        self.modello = Pigro(carica, INATTIVO)

    def riposa(self):
        self.modello.riposa()

    def disegna(self, descrizione, formato="quadrata", foto=None):
        descrizione = str(descrizione).strip()[:3000]
        if not descrizione:
            raise RichiestaErrata
        seme = random.randrange(2**31)
        try:
            if foto:
                with tempfile.NamedTemporaryFile(suffix=".png") as f:
                    self._foto(foto).save(f.name)
                    esito = self.modello("modifica").generate_image(
                        seed=seme, prompt=descrizione, image_paths=[Path(f.name)])
            else:
                larghezza, altezza = FORMATI.get(formato, FORMATI["quadrata"])
                esito = self.modello("crea").generate_image(
                    seed=seme, prompt=descrizione, width=larghezza, height=altezza)
        finally:
            self.modello.ultimo_uso = time.time()
            mx.clear_cache()
        uscita = io.BytesIO()
        esito.image.convert("RGB").save(uscita, "JPEG", quality=92)   # senza metadati
        return uscita.getvalue()

    @staticmethod
    def _foto(codificata):
        try:
            immagine = Image.open(io.BytesIO(base64.b64decode(codificata)), formats=("JPEG", "PNG"))
            if immagine.width * immagine.height > 40_000_000:
                raise RichiestaErrata
            immagine = ImageOps.exif_transpose(immagine).convert("RGB")
        except (OSError, ValueError) as e:
            raise RichiestaErrata from e
        immagine.thumbnail((1024, 1024))
        return immagine
