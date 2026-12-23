"""Corta los manuales, crea los embeddings y los guarda. Solo lee la carpeta manuales/.

Uso: uv run python -m asistente.indexar [corte ...]   (sin nombres, indexa todos)
"""
import sys
from pathlib import Path

from asistente.base import conectar, guardar, guardar_manuales, preparar
from asistente.cortes import CORTES, CORTES_CON_ENCABEZADO
from asistente.embeddings import crear_embeddings
from asistente.fichas import leer_ficha

MANUALES = Path(__file__).resolve().parent.parent / "datos_ruta_sur" / "manuales"
TODOS = CORTES | CORTES_CON_ENCABEZADO


def indexar(con, cortes=tuple(TODOS), embeber=crear_embeddings):
    manuales = {p.name: p.read_text(encoding="utf-8") for p in sorted(MANUALES.glob("*.md"))}
    guardar_manuales(con, [(*leer_ficha(a, t), t) for a, t in manuales.items()])
    for corte in cortes:
        pedazos = [(a, i, t) for a, texto in manuales.items() for i, t in enumerate(TODOS[corte](texto))]
        vectores = embeber([t for _, _, t in pedazos])
        guardar(con, corte, [(*p, v) for p, v in zip(pedazos, vectores, strict=True)])
        print(f"{corte}: {len(pedazos)} pedazos de {len(manuales)} manuales")


if __name__ == "__main__":
    preparar()
    with conectar() as con:
        indexar(con, sys.argv[1:] or tuple(TODOS))
