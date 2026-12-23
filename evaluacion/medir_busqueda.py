"""Mide la búsqueda completa, tal como la usa el asistente: aciertos y segundos por pregunta.

Uso: uv run python -m evaluacion.medir_busqueda
"""
import statistics
import time
from concurrent.futures import ThreadPoolExecutor

from asistente.base import conectar
from asistente.buscar import buscar
from evaluacion.medir import cargar, medir


def main():
    preguntas = cargar()

    def uno(pregunta):
        with conectar() as con:
            inicio = time.perf_counter()
            return pregunta, list(buscar(con, pregunta)), time.perf_counter() - inicio

    with ThreadPoolExecutor(4) as pool:
        filas = list(pool.map(uno, [p["pregunta"] for p in preguntas]))
    encontrados = {q: archivos for q, archivos, _ in filas}
    demoras = sorted(d for *_, d in filas)
    print(medir(lambda q, n: encontrados[q][:n], preguntas))
    print(f"tiempo por pregunta: mediana {statistics.median(demoras):.2f} s"
          f" | 95 de cada 100 en menos de {demoras[int(len(demoras) * .95)]:.2f} s")


if __name__ == "__main__":
    main()
