"""Mide las mejoras de búsqueda una por una, sobre las mismas preguntas de ajuste.

Uso: uv run python -m evaluacion.comparar_mejoras
"""
import json
from pathlib import Path

from asistente.base import buscar_manuales, conectar
from asistente.embeddings import crear_embeddings
from asistente.fichas import formato_en
from evaluacion.medir import cargar, medir

DESTINO = Path(__file__).resolve().parent / "resultados" / "mejoras.json"
CORTES = ("parrafo", "parrafo_enc", "seccion", "seccion_enc", "entero")
# (nombre, filtra vigentes, filtra por el formato que nombra la pregunta)
FILTROS = (("sin filtros", False, False), ("vigentes", True, False), ("vigentes+formato", True, True))


def main():
    preguntas = cargar()
    textos = [p["pregunta"] for p in preguntas]
    vector = dict(zip(textos, crear_embeddings(textos), strict=True))
    salida = []
    with conectar() as con:
        for corte in CORTES:
            for nombre, vigentes, por_formato in FILTROS:
                r = medir(lambda q, n: buscar_manuales(
                    con, corte, vector[q], n, vigentes, formato_en(q) if por_formato else None), preguntas)
                print(f"{corte:12} {nombre:17} {r}")
                salida.append({"corte": corte, "filtros": nombre, "total": r.total, "en_primero": r.en_primero,
                               "en_primeros_5": r.en_primeros_5, "fallas": r.fallas})
    DESTINO.write_text(json.dumps(salida, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
