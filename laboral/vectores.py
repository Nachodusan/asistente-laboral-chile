"""Convierte los artículos en vectores y los guarda. Uso: uv run --group local python -m laboral.vectores"""

import json
import time

import numpy as np

from laboral.bajar import DATOS
from laboral.significado import crear_embeddings


def texto_completo(articulo: dict) -> str:
    return f"{articulo['ubicacion']}\nArtículo {articulo['articulo']}. {articulo['texto']}"


def main() -> None:
    articulos = json.loads((DATOS / "articulos.json").read_text())
    inicio = time.perf_counter()
    vectores = crear_embeddings([texto_completo(a) for a in articulos])
    np.savez(DATOS / "vectores.npz", articulos=[a["articulo"] for a in articulos], vectores=vectores.astype("float32"))
    print(f"{vectores.shape} en {time.perf_counter() - inicio:.0f} s, con NaN: {np.isnan(vectores).any()}")


if __name__ == "__main__":
    main()
