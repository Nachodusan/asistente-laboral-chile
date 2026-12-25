"""Compara palabras, significado, las dos juntas y con reranker, sobre las mismas preguntas.

La nota de un artículo es la de su mejor pedazo.
Uso: uv run --group local python -m laboral.medir_busqueda enteros|partes [rapido] [--examen]

Con "rapido" se saltea el reranker, que es lo que más tarda.
Con --examen usa las preguntas apartadas. Se corre una sola vez: si ya hay resultado, no vuelve a medir.
"""

import json
import sys
from pathlib import Path

import numpy as np

from asistente.base import conectar
from asistente.fusion import fusionar
from laboral.articulos import clave
from laboral.bajar import DATOS
from laboral.buscador import PARA_RERANKER, PEDAZOS_POR_ARTICULO, POR_LISTA
from laboral.medir_palabras import BUSQUEDA, TABLA
from laboral.medir_busqueda_resumen import resumir
from laboral.separar import SEPARACION
from laboral.significado import crear_embeddings, modelo_reranker

RESUMEN = Path(__file__).parent / "resultados.json"


def leer_preguntas(grupo: str) -> list[dict]:
    """El examen se corre una sola vez, al final."""
    numeros = set(json.loads(SEPARACION.read_text())[grupo])
    return [p for p in json.loads((DATOS / "preguntas.json").read_text()) if p["numero"] in numeros]


def anotar(nombre: str, preguntas: list[dict], listas: list[list[str]]) -> list[dict]:
    """Muestra los aciertos y devuelve el puesto del primer artículo citado en cada pregunta."""
    casos = []
    for p, lista in zip(preguntas, listas):
        puestos = [lista.index(clave(a)) + 1 for a in p["articulos"] if clave(a) in lista]
        casos.append({"numero": p["numero"], "puesto": min(puestos, default=None), "primeros": lista[:5]})
    cuenta = {n: sum(1 for c in casos if c["puesto"] and c["puesto"] <= n) for n in (1, 5, 10, 20)}
    print(f"{nombre:20}", "  ".join(f"top{n}: {x} ({x / len(casos):.0%})" for n, x in cuenta.items()), flush=True)
    return casos


def main() -> None:
    corte, examen = sys.argv[1], "--examen" in sys.argv
    destino = DATOS / f"medicion_{corte}{'_rapida' if 'rapido' in sys.argv else ''}{'_examen' if examen else ''}.json"
    if examen and (corte != "partes" or "rapido" in sys.argv or destino.exists()):
        sys.exit("El examen se corre una sola vez, con partes y reranker.")
    guardado = np.load(DATOS / f"vectores_{corte}.npz")
    claves, textos = guardado["claves"].tolist(), guardado["textos"].tolist()
    preguntas = leer_preguntas("examen" if examen else "ajuste")
    parecidos = crear_embeddings([p["pregunta"] for p in preguntas]).astype("float32") @ guardado["vectores"].T

    listas = {"palabras": [], "significado": [], "juntas": []}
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

    print(f"{corte}: {len(preguntas)} preguntas, {len(textos)} pedazos", flush=True)
    resultado = {n: anotar(n, preguntas, l) for n, l in listas.items() if l}
    if "rapido" not in sys.argv:
        puntos: list[dict[str, float]] = [{} for _ in preguntas]
        for (n, c), nota in zip(dueños, modelo_reranker().predict(pares, batch_size=32 if corte == "partes" else 4)):
            puntos[n][c] = max(float(nota), puntos[n].get(c, 0.0))
        nombre = "juntas + reranker"
        resultado[nombre] = anotar(nombre, preguntas, [sorted(p, key=p.get, reverse=True) for p in puntos])
        if corte == "partes":
            (RESUMEN.with_name("resultados_examen.json") if examen else RESUMEN).write_text(json.dumps(resumir(resultado), ensure_ascii=False, indent=1) + "\n")
    destino.write_text(
        json.dumps(resultado, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
