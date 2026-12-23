"""Reordena los manuales candidatos con un modelo que lee cada uno junto a la pregunta."""
import os
from functools import cache

import httpx
from dotenv import load_dotenv

MODELO = "Qwen/Qwen3-Reranker-0.6B"

load_dotenv()


@cache
def cliente_http():
    return httpx.Client(timeout=10, headers={"Authorization": f"Bearer {os.environ['DEEPINFRA_API_KEY']}"})


def puntuar(pregunta, textos, modelo=MODELO):
    r = cliente_http().post(f"https://api.deepinfra.com/v1/inference/{modelo}",
                            json={"queries": [pregunta] * len(textos), "documents": textos})
    r.raise_for_status()
    return r.json()["scores"]


def reordenar(pregunta, manuales, puntuar=puntuar):
    """Recibe {archivo: texto} y devuelve los archivos ordenados.

    Si el reranker falla o tarda demasiado, se queda con el orden que traían:
    la búsqueda sigue funcionando sin él.
    """
    archivos = list(manuales)
    try:
        notas = dict(zip(archivos, puntuar(pregunta, list(manuales.values())), strict=True))
    except (httpx.HTTPError, KeyError, ValueError) as error:
        print(f"Aviso: reranker no disponible ({type(error).__name__}); sigo sin él")
        return archivos
    return sorted(archivos, key=notas.get, reverse=True)
