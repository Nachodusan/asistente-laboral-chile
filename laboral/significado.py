"""Embeddings y reranker que corren gratis en la Mac, sin DeepInfra.

bge-m3 es el mismo modelo que usamos por la API. Necesita: uv run --group local ...
"""

from functools import cache

import torch
from sentence_transformers import CrossEncoder, SentenceTransformer

EQUIPO = "mps" if torch.backends.mps.is_available() else "cpu"
# Los textos de un lote se rellenan hasta el más largo: sin placa de video, un lote grande gasta el tiempo en relleno.
LOTE_RERANKER = 32 if EQUIPO == "mps" else 4


@cache
def modelo_embeddings():
    return SentenceTransformer("BAAI/bge-m3", revision="5617a9f61b028005a4858fdac845db406aefb181", device=EQUIPO,
                               model_kwargs={"torch_dtype": torch.float16 if EQUIPO == "mps" else torch.float32})


@cache
def modelo_reranker():
    return CrossEncoder("BAAI/bge-reranker-v2-m3", device=EQUIPO, max_length=1024)


def crear_embeddings(textos: list[str], lote: int = 8):
    modelo = modelo_embeddings()
    modelo.max_seq_length = 2048
    return modelo.encode(textos, batch_size=lote, normalize_embeddings=True, show_progress_bar=False)
