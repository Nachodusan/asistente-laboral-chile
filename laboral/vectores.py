"""Convierte los artículos en vectores y los guarda. Uso: uv run --group local python -m laboral.vectores enteros|partes"""

import json
import sys
import time

import numpy as np

from laboral.articulos import clave
from laboral.bajar import DATOS
from laboral.partes import partes
from laboral.significado import crear_embeddings


def texto_completo(articulo: dict) -> str:
    return f"{articulo['ubicacion']}\nArtículo {articulo['articulo']}. {articulo['texto']}"


def pedazos(articulos: list[dict], corte: str) -> list[tuple[str, str]]:
    """Devuelve (clave del artículo, texto). Con "enteros" hay un pedazo por artículo."""
    if corte == "enteros":
        return [(clave(a["articulo"]), texto_completo(a)) for a in articulos]
    return [(clave(a["articulo"]), parte) for a in articulos for parte in partes(a)]


def main() -> None:
    corte = sys.argv[1]
    claves, textos = zip(*pedazos(json.loads((DATOS / "articulos.json").read_text()), corte))
    inicio = time.perf_counter()
    vectores = crear_embeddings(list(textos), lote=32 if corte == "partes" else 8)
    np.savez(DATOS / f"vectores_{corte}.npz", claves=claves, textos=textos, vectores=vectores.astype("float32"))
    print(f"{corte}: {vectores.shape} en {time.perf_counter() - inicio:.0f} s, con NaN: {np.isnan(vectores).any()}")


if __name__ == "__main__":
    main()
