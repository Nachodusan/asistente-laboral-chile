"""Corta los manuales, crea los embeddings y los guarda. Solo lee la carpeta manuales/.

Uso: uv run python -m asistente.indexar
"""
from pathlib import Path

from asistente.base import conectar, guardar
from asistente.cortes import CORTES
from asistente.embeddings import crear_embeddings

MANUALES = Path(__file__).resolve().parent.parent / "datos_ruta_sur" / "manuales"


def indexar(con, embeber=crear_embeddings):
    manuales = {p.name: p.read_text(encoding="utf-8") for p in sorted(MANUALES.glob("*.md"))}
    for corte, cortar in CORTES.items():
        pedazos = [(a, i, t) for a, texto in manuales.items() for i, t in enumerate(cortar(texto))]
        vectores = embeber([t for _, _, t in pedazos])
        guardar(con, corte, [(*p, v) for p, v in zip(pedazos, vectores, strict=True)])
        print(f"{corte}: {len(pedazos)} pedazos de {len(manuales)} manuales")


if __name__ == "__main__":
    with conectar() as con:
        indexar(con)
