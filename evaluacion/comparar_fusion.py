"""Mide la búsqueda por palabras, la fusión y dos rerankers, sobre las preguntas de ajuste.

Uso: uv run python -m evaluacion.comparar_fusion
"""
import json
import os
import statistics
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import httpx

from asistente.base import buscar_manuales, buscar_por_palabras, conectar
from asistente.buscar import CORTE, buscar
from asistente.embeddings import crear_embeddings
from asistente.indexar import MANUALES
from evaluacion.medir import cargar, medir

DESTINO = Path(__file__).resolve().parent / "resultados" / "fusion.json"
RERANKERS = ("Qwen/Qwen3-Reranker-0.6B", "Qwen/Qwen3-Reranker-4B")
CANDIDATOS = 10


def reordenar(modelo, candidatos):
    """Le pide al reranker una nota para cada candidato. Devuelve el orden nuevo y la demora mediana."""
    texto = {p.name: p.read_text(encoding="utf-8") for p in MANUALES.glob("*.md")}
    demoras = []
    clave = os.environ["DEEPINFRA_API_KEY"]
    with httpx.Client(headers={"Authorization": f"Bearer {clave}"}, timeout=60) as cliente:
        def uno(pregunta):
            archivos = candidatos[pregunta]
            inicio = time.perf_counter()
            r = cliente.post(f"https://api.deepinfra.com/v1/inference/{modelo}", json={
                "queries": [pregunta] * len(archivos), "documents": [texto[a] for a in archivos]})
            r.raise_for_status()
            demoras.append(time.perf_counter() - inicio)
            notas = dict(zip(archivos, r.json()["scores"], strict=True))
            return pregunta, sorted(archivos, key=notas.get, reverse=True)
        with ThreadPoolExecutor(6) as pool:
            return dict(pool.map(uno, candidatos)), statistics.median(demoras)


def main():
    preguntas = cargar()
    textos = [p["pregunta"] for p in preguntas]
    vector = dict(zip(textos, crear_embeddings(textos), strict=True))
    salida = []

    def anotar(nombre, buscador, demora=None):
        r = medir(buscador, preguntas)
        print(f"{nombre:32} {r}" + (f" | +{demora:.2f} s" if demora else ""))
        salida.append({"nombre": nombre, "total": r.total, "en_primero": r.en_primero,
                       "en_primeros_5": r.en_primeros_5, "demora_extra_s": demora, "fallas": r.fallas})

    with conectar() as con:
        anotar("significado", lambda q, n: buscar_manuales(con, CORTE, vector[q], n, True))
        anotar("palabras", lambda q, n: buscar_por_palabras(con, CORTE, q, n, True))
        anotar("fusión", lambda q, n: buscar(con, q, n, vector[q]))
        candidatos = {q: buscar(con, q, CANDIDATOS, vector[q]) for q in textos}
    for modelo in RERANKERS:
        orden, demora = reordenar(modelo, candidatos)
        anotar(f"fusión + {modelo.split('/')[1]}", lambda q, n: orden[q][:n], demora)
    DESTINO.write_text(json.dumps(salida, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
