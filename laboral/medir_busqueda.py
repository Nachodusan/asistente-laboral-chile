"""Compara palabras, significado, las dos juntas y con reranker, sobre las mismas preguntas.

Uso: uv run --group local python -m laboral.medir_busqueda
"""

import json

import numpy as np

from asistente.base import conectar
from asistente.fusion import fusionar
from laboral.articulos import clave
from laboral.bajar import DATOS
from laboral.medir_palabras import BUSQUEDA, TABLA
from laboral.significado import crear_embeddings, modelo_reranker
from laboral.vectores import texto_completo

POR_LISTA = 30
PARA_RERANKER = 20


def main() -> None:
    articulos = {clave(a["articulo"]): a for a in json.loads((DATOS / "articulos.json").read_text())}
    preguntas = [p for p in json.loads((DATOS / "preguntas.json").read_text())
                 if p["articulos"] and all(clave(a) in articulos for a in p["articulos"])]
    guardado = np.load(DATOS / "vectores.npz")
    claves = [clave(a) for a in guardado["articulos"]]
    parecidos = crear_embeddings([p["pregunta"] for p in preguntas]).astype("float32") @ guardado["vectores"].T

    listas = {"palabras": [], "significado": [], "juntas": [], "juntas + reranker": []}
    with conectar() as con:
        con.execute(TABLA)
        with con.cursor() as cur:
            cur.executemany("INSERT INTO ley VALUES (%s, 'capitulo', %s)",
                            [(c, f"{a['ubicacion']}\n{a['texto']}") for c, a in articulos.items()])
        for p, notas in zip(preguntas, parecidos):
            palabras = [f[0] for f in con.execute(BUSQUEDA, {"p": p["pregunta"], "v": "capitulo", "largo": 1})]
            significado = [claves[i] for i in np.argsort(-notas)]
            juntas = fusionar(palabras[:POR_LISTA], significado[:POR_LISTA])
            candidatos = juntas[:PARA_RERANKER]
            puntos = modelo_reranker().predict([(p["pregunta"], texto_completo(articulos[c])) for c in candidatos], batch_size=4)
            for nombre, lista in zip(listas, (palabras, significado, juntas, [candidatos[i] for i in np.argsort(-puntos)])):
                listas[nombre].append(lista)

    resultado = {}
    print(f"{len(preguntas)} preguntas, {len(articulos)} artículos")
    for nombre, por_pregunta in listas.items():
        casos = []
        for p, lista in zip(preguntas, por_pregunta):
            puestos = [lista.index(clave(a)) + 1 for a in p["articulos"] if clave(a) in lista]
            casos.append({"numero": p["numero"], "puesto": min(puestos, default=None), "primeros": lista[:5]})
        resultado[nombre] = casos
        cuenta = {n: sum(1 for c in casos if c["puesto"] and c["puesto"] <= n) for n in (1, 5, 10, 20)}
        print(f"{nombre:20}", "  ".join(f"top{n}: {x} ({x / len(casos):.0%})" for n, x in cuenta.items()))
    (DATOS / "medicion_busqueda.json").write_text(json.dumps(resultado, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
