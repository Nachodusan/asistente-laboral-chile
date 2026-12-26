"""Busca artículos del Código: por palabras y por significado, y ordena con el reranker.

Es la misma búsqueda que mide laboral.medir_busqueda.
Para cargar la ley en la base: uv run --group local python -m laboral.buscador
"""

import json
from dataclasses import dataclass

import numpy as np
from pgvector import Vector

from asistente.base import conectar
from asistente.fusion import fusionar
from laboral.articulos import clave
from laboral.bajar import DATOS

POR_LISTA = 30
PARA_RERANKER = 20
PEDAZOS_POR_ARTICULO = 2

TABLA = """
CREATE TABLE IF NOT EXISTS ley_partes (
    articulo  text NOT NULL,
    parte     int  NOT NULL,
    texto     text NOT NULL,
    embedding vector(1024) NOT NULL,
    palabras  tsvector GENERATED ALWAYS AS (to_tsvector('spanish', texto)) STORED,
    PRIMARY KEY (articulo, parte)
)"""
PALABRAS = """
WITH consulta AS (SELECT replace(plainto_tsquery('spanish', %s)::text, '&', '|')::tsquery AS q)
SELECT articulo FROM consulta, ley_partes WHERE palabras @@ q
GROUP BY articulo ORDER BY max(ts_rank(palabras, q, 1)) DESC, md5(articulo) LIMIT %s"""
SIGNIFICADO = "SELECT articulo FROM ley_partes GROUP BY articulo ORDER BY min(embedding <=> %s) LIMIT %s"
MEJORES_PARTES = """
SELECT articulo, parte, texto FROM (
    SELECT *, row_number() OVER (PARTITION BY articulo ORDER BY embedding <=> %s) AS puesto
    FROM ley_partes WHERE articulo = ANY(%s)) AS p
WHERE puesto <= %s"""


@dataclass(frozen=True)
class Hallazgo:
    articulo: str
    parte: int
    nota: float


def candidatos(con, pregunta: str, vector) -> list[str]:
    palabras = [f[0] for f in con.execute(PALABRAS, (pregunta, POR_LISTA))]
    significado = [f[0] for f in con.execute(SIGNIFICADO, (Vector(vector), POR_LISTA))]
    return fusionar(palabras, significado)[:PARA_RERANKER]


def buscar(con, pregunta: str, cantidad: int = 5) -> list[Hallazgo]:
    from laboral.significado import LOTE_RERANKER, crear_embeddings, modelo_reranker  # los modelos solo se cargan si se busca

    vector = crear_embeddings([pregunta])[0].astype("float32")
    filas = con.execute(MEJORES_PARTES, (Vector(vector), candidatos(con, pregunta, vector), PEDAZOS_POR_ARTICULO)).fetchall()
    notas = modelo_reranker().predict([(pregunta, texto) for _, _, texto in filas], batch_size=LOTE_RERANKER)
    mejores: dict[str, Hallazgo] = {}
    for (articulo, parte, _), nota in zip(filas, notas):
        if articulo not in mejores or nota > mejores[articulo].nota:
            mejores[articulo] = Hallazgo(articulo, parte, float(nota))
    return sorted(mejores.values(), key=lambda h: h.nota, reverse=True)[:cantidad]


def cargar() -> int:
    from laboral.partes import partes

    guardado = np.load(DATOS / "vectores_partes.npz")
    textos = [(clave(a["articulo"]), i, t) for a in json.loads((DATOS / "articulos.json").read_text())
              for i, t in enumerate(partes(a))]
    if [t for _, _, t in textos] != guardado["textos"].tolist():
        raise SystemExit("Los vectores no son de estos artículos: volvé a correr laboral.vectores partes.")
    with conectar() as con, con.cursor() as cur:
        cur.execute(TABLA)
        cur.execute("DELETE FROM ley_partes")
        cur.executemany("INSERT INTO ley_partes (articulo, parte, texto, embedding) VALUES (%s, %s, %s, %s)",
                        [(*t, Vector(v)) for t, v in zip(textos, guardado["vectores"])])
    return len(textos)


if __name__ == "__main__":
    print(cargar(), "partes guardadas")
