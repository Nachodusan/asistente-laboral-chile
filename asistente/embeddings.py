"""Convierte textos en embeddings con bge-m3, por la API de DeepInfra."""
import os
from concurrent.futures import ThreadPoolExecutor
from functools import cache

from dotenv import load_dotenv
from openai import OpenAI

MODELO = "BAAI/bge-m3"
DIMENSIONES = 1024
LOTE = 64
EN_PARALELO = 6

load_dotenv()


@cache
def cliente_deepinfra():
    """Un solo cliente para todo el programa: reusar la conexión ahorra tiempo en cada pregunta."""
    clave = os.environ.get("DEEPINFRA_API_KEY")
    if not clave:
        raise RuntimeError("Falta DEEPINFRA_API_KEY en el archivo .env")
    return OpenAI(api_key=clave, base_url="https://api.deepinfra.com/v1/openai")


def crear_embeddings(textos):
    cliente = cliente_deepinfra()

    def pedir(lote):
        r = cliente.embeddings.create(model=MODELO, input=lote, encoding_format="float")
        return [d.embedding for d in sorted(r.data, key=lambda d: d.index)]

    lotes = [textos[i:i + LOTE] for i in range(0, len(textos), LOTE)]
    with ThreadPoolExecutor(EN_PARALELO) as pool:
        return [vector for vectores in pool.map(pedir, lotes) for vector in vectores]
