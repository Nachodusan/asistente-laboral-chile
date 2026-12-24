"""Mide si la búsqueda por palabras encuentra el artículo que cita la Dirección del Trabajo.

Acierta si entre los primeros aparece alguno de los artículos citados. No usa modelos ni cuesta nada.
"""

import json

from asistente.base import conectar
from laboral.articulos import clave
from laboral.bajar import DATOS

TABLA = """CREATE TEMP TABLE ley (articulo text, variante text, texto text,
    palabras tsvector GENERATED ALWAYS AS (to_tsvector('spanish', texto)) STORED)"""
BUSQUEDA = """
WITH consulta AS (SELECT replace(plainto_tsquery('spanish', %(p)s)::text, '&', '|')::tsquery AS q)
SELECT articulo FROM consulta, ley WHERE variante = %(v)s AND palabras @@ q
ORDER BY ts_rank(palabras, q, %(largo)s) DESC, md5(articulo)"""
PRUEBAS = {
    "solo el artículo": ("solo", 0),
    "artículo + capítulo": ("capitulo", 0),
    "artículo + capítulo, sin premiar a los largos": ("capitulo", 1),
}


def main() -> None:
    articulos = json.loads((DATOS / "articulos.json").read_text())
    existen = {clave(a["articulo"]) for a in articulos}
    preguntas = [p for p in json.loads((DATOS / "preguntas.json").read_text())
                 if p["articulos"] and all(clave(a) in existen for a in p["articulos"])]
    resultado = {}
    with conectar() as con:
        con.execute(TABLA)
        with con.cursor() as cur:
            cur.executemany("INSERT INTO ley VALUES (%s, %s, %s)", [
                fila for a in articulos for fila in (
                    (a["articulo"], "solo", a["texto"]),
                    (a["articulo"], "capitulo", f"{a['ubicacion']}\n{a['texto']}"))])
        print(f"{len(preguntas)} preguntas, {len(articulos)} artículos")
        for nombre, (variante, largo) in PRUEBAS.items():
            casos = []
            for p in preguntas:
                orden = [clave(f[0]) for f in con.execute(BUSQUEDA, {"p": p["pregunta"], "v": variante, "largo": largo})]
                puestos = [orden.index(clave(a)) + 1 for a in p["articulos"] if clave(a) in orden]
                casos.append({"numero": p["numero"], "puesto": min(puestos, default=None), "primeros": orden[:5]})
            resultado[nombre] = casos
            cuenta = {n: sum(1 for c in casos if c["puesto"] and c["puesto"] <= n) for n in (1, 5, 10, 20)}
            print(f"{nombre:48}", "  ".join(f"top{n}: {x} ({x / len(casos):.0%})" for n, x in cuenta.items()))
    (DATOS / "medicion_palabras.json").write_text(json.dumps(resultado, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
