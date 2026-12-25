"""Busca en los resúmenes de los dictámenes: cómo interpreta la ley la Dirección del Trabajo.

Son pocos, así que se comparan todos en memoria, sin base de datos.
Para crear los vectores: uv run --group local python -m laboral.criterios
"""

import json
import re
from functools import cache

import numpy as np

from laboral.bajar import DATOS

VECTORES = DATOS / "vectores_dictamenes.npz"
RESUMEN_MINIMO = 60  # los más cortos dicen cosas como "Atiende presentación que indica"
LARGO = 900  # letras por pedazo: hay resúmenes de casi 7.000
PARA_RERANKER = 15
MAXIMO = 3
NOTA_MINIMA = 0.3

# "Reconsidera", no "deniega reconsideración": solo cuenta cuando el cambio se hizo.
REEMPLAZA = re.compile(r"(?<!no )(?<!no se )\b(?:reconsid[eé]ra(?:se|n)?|d[eé]ja(?:se|n)?\s+sin\s+efecto)\b(.{0,200})", re.I)
CITADO = re.compile(r"(?<![\d./])(\d{1,2}\.\d{3}|\d{1,4})\s*/\s*0*(\d{1,4})(?![\d/])")


def numero(titulo: str) -> str:
    """ORD. N°1389/7 -> 1389/7"""
    hallado = re.search(r"\d[\d.]*(?:\s*/\s*\d+)?", titulo)
    return re.sub(r"[\s.]", "", hallado[0]) if hallado else titulo


def reemplazos(todos: list[dict]) -> dict[str, str]:
    """{id del dictamen reemplazado: id del que vale hoy}, según lo que dicen los más nuevos."""
    por_numero = {(int(a.replace(".", "")), int(b)): d for d in todos for a, b in CITADO.findall(d["titulo"])}
    nuevos: dict[str, str] = {}
    for d in sorted(todos, key=lambda d: d["fecha"]):
        for tramo in REEMPLAZA.findall(f"{d['materias']} {d['resumen']}"):
            for a, b in CITADO.findall(tramo)[:1]:
                viejo = por_numero.get((int(a.replace(".", "")), int(b)))
                if viejo and viejo["fecha"] < d["fecha"]:
                    nuevos[viejo["id"]] = d["id"]

    def vigente(i: str) -> str:
        while i in nuevos:
            i = nuevos[i]
        return i
    return {i: vigente(i) for i in nuevos}


def pedazos(d: dict) -> list[str]:
    """Corta el resumen entre oraciones. Cada pedazo empieza con las materias, para saber de qué habla."""
    grupos = [""]
    for oracion in re.split(r"(?<=[.;])\s+(?=[A-ZÁÉÍÓÚÑ¿\d])", d["resumen"]):
        if grupos[-1] and len(grupos[-1]) + len(oracion) > LARGO:
            grupos.append("")
        grupos[-1] = f"{grupos[-1]} {oracion}".strip()
    return [f"{d['materias'][:200]}\n{g}" for g in grupos]


@cache
def dictamenes() -> list[dict]:
    todos = json.loads((DATOS / "dictamenes.json").read_text())
    return [{**d, "numero": numero(d["titulo"])} for d in todos if len(d["resumen"]) >= RESUMEN_MINIMO]


@cache
def lugar_del_vigente() -> dict[int, int]:
    """{posición del reemplazado: posición del que vale}"""
    lugares = {d["id"]: i for i, d in enumerate(dictamenes())}
    return {lugares[v]: lugares[n] for v, n in reemplazos(dictamenes()).items() if v in lugares and n in lugares}


@cache
def indice() -> list[tuple[int, str]]:
    """(posición del dictamen, pedazo de su resumen)"""
    return [(i, p) for i, d in enumerate(dictamenes()) for p in pedazos(d)]


@cache
def vectores() -> np.ndarray:
    guardado = np.load(VECTORES)
    if guardado["textos"].tolist() != [t for _, t in indice()]:
        raise SystemExit("Los vectores no son de estos dictámenes: volvé a correr laboral.criterios.")
    return guardado["vectores"]


def buscar_dictamenes(pregunta: str, vector, minima: float = NOTA_MINIMA) -> list[dict]:
    """Hasta tres dictámenes, del más al menos parecido. Ninguno si no vienen al caso."""
    from laboral.significado import modelo_reranker

    cercanos = [indice()[i] for i in np.argsort(-(vectores() @ vector))[:PARA_RERANKER]]
    notas = modelo_reranker().predict([(pregunta, t) for _, t in cercanos], batch_size=32)
    mejores: dict[int, float] = {}
    for (i, _), nota in zip(cercanos, notas):
        i = lugar_del_vigente().get(i, i)
        mejores[i] = max(float(nota), mejores.get(i, 0))
    ordenados = sorted(mejores.items(), key=lambda par: par[1], reverse=True)
    return [{**dictamenes()[i], "nota": n} for i, n in ordenados[:MAXIMO] if n >= minima]


def main() -> None:
    from laboral.significado import crear_embeddings

    textos = [t for _, t in indice()]
    creados = crear_embeddings(textos, lote=32).astype("float32")
    np.savez(VECTORES, textos=textos, vectores=creados)
    print(f"{len(dictamenes())} dictámenes en {len(textos)} pedazos, el más largo de {max(map(len, textos))} letras, con NaN: {np.isnan(creados).any()}")


if __name__ == "__main__":
    main()
