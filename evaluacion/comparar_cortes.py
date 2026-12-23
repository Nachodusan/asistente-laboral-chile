"""Mide los tres cortes con las mismas preguntas de ajuste y guarda las fallas para leerlas.

Uso: uv run python -m evaluacion.comparar_cortes
"""
import json
from pathlib import Path

from asistente.base import buscar_manuales, conectar
from asistente.cortes import CORTES
from asistente.embeddings import crear_embeddings
from evaluacion.medir import cargar, medir

RESULTADOS = Path(__file__).resolve().parent / "resultados"


def comparar(con, embeber=crear_embeddings, destino=RESULTADOS):
    preguntas = cargar()
    textos = [p["pregunta"] for p in preguntas]
    vector = dict(zip(textos, embeber(textos), strict=True))
    destino.mkdir(exist_ok=True)
    for corte in CORTES:
        r = medir(lambda q, n: buscar_manuales(con, corte, vector[q], n), preguntas)
        print(f"{corte:8} {r}")
        (destino / f"cortes_{corte}.json").write_text(json.dumps(
            {"total": r.total, "en_primero": r.en_primero, "en_primeros_5": r.en_primeros_5, "fallas": r.fallas},
            ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    with conectar() as con:
        comparar(con)
