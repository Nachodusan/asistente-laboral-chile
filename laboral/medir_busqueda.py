"""Compara palabras, significado, las dos juntas y con reranker, sobre las mismas preguntas.

La nota de un artículo es la de su mejor pedazo.
Uso: uv run --group local python -m laboral.medir_busqueda enteros|partes
"""

import json
import sys

import numpy as np

from asistente.base import conectar
from asistente.fusion import fusionar
from laboral.articulos import clave
from laboral.bajar import DATOS
from laboral.medir_palabras import BUSQUEDA, TABLA
from laboral.separar import SEPARACION
from laboral.significado import crear_embeddings, modelo_reranker

POR_LISTA = 30
PARA_RERANKER = 20
PEDAZOS_POR_ARTICULO = 2


def leer_preguntas(grupo: str) -> list[dict]:
    """El examen se corre una sola vez, al final."""
    numeros = set(json.loads(SEPARACION.read_text())[grupo])
    return [p for p in json.loads((DATOS / "preguntas.json").read_text()) if p["numero"] in numeros]


def main() -> None:
    corte = sys.argv[1]
    guardado = np.load(DATOS / f"vectores_{corte}.npz")
    claves, textos = guardado["claves"].tolist(), guardado["textos"].tolist()
    preguntas = leer_preguntas("ajuste")
    parecidos = crear_embeddings([p["pregunta"] for p in preguntas]).astype("float32") @ guardado["vectores"].T

    listas = {"palabras": [], "significado": [], "juntas": [], "juntas + reranker": []}
    pares, dueños = [], []
    with conectar() as con:
        con.execute(TABLA)
        with con.cursor() as cur:
            cur.executemany("INSERT INTO ley VALUES (%s, 'capitulo', %s)", zip(claves, textos))
        for n, (p, notas) in enumerate(zip(preguntas, parecidos)):
            filas = con.execute(BUSQUEDA, {"p": p["pregunta"], "v": "capitulo", "largo": 1})
            palabras = list(dict.fromkeys(f[0] for f in filas))
            mejores: dict[str, list[int]] = {}
            for i in np.argsort(-notas):
                mejores.setdefault(claves[i], []).append(i)
            juntas = fusionar(palabras[:POR_LISTA], list(mejores)[:POR_LISTA])
            for nombre, lista in (("palabras", palabras), ("significado", list(mejores)), ("juntas", juntas)):
                listas[nombre].append(lista)
            for c in juntas[:PARA_RERANKER]:
                for i in mejores[c][:PEDAZOS_POR_ARTICULO]:
                    pares.append((p["pregunta"], textos[i]))
                    dueños.append((n, c))

    puntos: list[dict[str, float]] = [{} for _ in preguntas]
    for (n, c), nota in zip(dueños, modelo_reranker().predict(pares, batch_size=32 if corte == "partes" else 4)):
        puntos[n][c] = max(float(nota), puntos[n].get(c, 0.0))
    listas["juntas + reranker"] = [sorted(p, key=p.get, reverse=True) for p in puntos]

    resultado = {}
    print(f"{corte}: {len(preguntas)} preguntas, {len(textos)} pedazos")
    for nombre, por_pregunta in listas.items():
        casos = []
        for p, lista in zip(preguntas, por_pregunta):
            puestos = [lista.index(clave(a)) + 1 for a in p["articulos"] if clave(a) in lista]
            casos.append({"numero": p["numero"], "puesto": min(puestos, default=None), "primeros": lista[:5]})
        resultado[nombre] = casos
        cuenta = {n: sum(1 for c in casos if c["puesto"] and c["puesto"] <= n) for n in (1, 5, 10, 20)}
        print(f"{nombre:20}", "  ".join(f"top{n}: {x} ({x / len(casos):.0%})" for n, x in cuenta.items()))
    (DATOS / f"medicion_{corte}.json").write_text(json.dumps(resultado, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
