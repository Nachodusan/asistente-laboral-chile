"""Guarda los pedazos en Postgres y busca los manuales más parecidos.

La conexión sale de DATABASE_URL: cambiar de la base local a la de AWS no toca el código.
"""
import os

import psycopg
from dotenv import load_dotenv
from pgvector import Vector
from pgvector.psycopg import register_vector

from asistente.embeddings import DIMENSIONES

load_dotenv()

TABLA = f"""
CREATE TABLE IF NOT EXISTS pedazos (
    id        bigserial PRIMARY KEY,
    corte     text NOT NULL,
    archivo   text NOT NULL,
    posicion  int  NOT NULL,
    texto     text NOT NULL,
    embedding vector({DIMENSIONES}) NOT NULL,
    palabras  tsvector GENERATED ALWAYS AS (to_tsvector('spanish', texto)) STORED,
    UNIQUE (corte, archivo, posicion)
)"""

TABLA_MANUALES = """
CREATE TABLE IF NOT EXISTS manuales (
    archivo text PRIMARY KEY,
    titulo  text NOT NULL,
    formato text NOT NULL,
    version int  NOT NULL,
    vigente boolean NOT NULL,
    texto   text NOT NULL
)"""

# La nota de un manual es la de su pedazo más parecido a la pregunta (<=> es distancia coseno).
# Los empates se rompen con md5 para no favorecer siempre al mismo archivo.
BUSQUEDA = """
SELECT archivo FROM pedazos JOIN manuales USING (archivo)
WHERE corte = %(corte)s
  AND (vigente OR NOT %(solo_vigentes)s)
  AND (%(formato)s::text IS NULL OR formato = %(formato)s)
GROUP BY archivo ORDER BY min(embedding <=> %(embedding)s), md5(archivo) LIMIT %(cantidad)s"""


# Busca pedazos que compartan alguna palabra con la pregunta (OR), sin importar
# plurales ni conjugaciones.
BUSQUEDA_PALABRAS = """
WITH consulta AS (
    SELECT replace(plainto_tsquery('spanish', %(pregunta)s)::text, '&', '|')::tsquery AS q)
SELECT archivo FROM consulta, pedazos JOIN manuales USING (archivo)
WHERE corte = %(corte)s
  AND (vigente OR NOT %(solo_vigentes)s)
  AND palabras @@ q
GROUP BY archivo ORDER BY max(ts_rank(palabras, q)) DESC, md5(archivo) LIMIT %(cantidad)s"""


def conectar():
    con = psycopg.connect(os.environ["DATABASE_URL"], connect_timeout=10)
    register_vector(con)
    return con


def preparar():
    """Crea la extensión y las tablas si faltan. Solo lo usa el indexado."""
    with psycopg.connect(os.environ["DATABASE_URL"], connect_timeout=10) as con:
        for orden in ("CREATE EXTENSION IF NOT EXISTS vector", TABLA, TABLA_MANUALES):
            con.execute(orden)


def guardar(con, corte, filas):
    """Reemplaza todos los pedazos de un corte. Cada fila: (archivo, posicion, texto, embedding)."""
    with con.transaction(), con.cursor() as cur:
        cur.execute("DELETE FROM pedazos WHERE corte = %s", (corte,))
        cur.executemany(
            "INSERT INTO pedazos (corte, archivo, posicion, texto, embedding) VALUES (%s, %s, %s, %s, %s)",
            [(corte, a, p, t, Vector(e)) for a, p, t, e in filas])


def guardar_manuales(con, filas):
    """Cada fila: (archivo, titulo, formato, version, vigente, texto)."""
    with con.transaction(), con.cursor() as cur:
        cur.execute("DELETE FROM manuales")
        cur.executemany("INSERT INTO manuales VALUES (%s, %s, %s, %s, %s, %s)", filas)


def leer_manuales(con, archivos):
    """Devuelve {archivo: texto} en el mismo orden pedido."""
    textos = dict(con.execute("SELECT archivo, texto FROM manuales WHERE archivo = ANY(%s)", (archivos,)))
    return {a: textos[a] for a in archivos}


def buscar_manuales(con, corte, embedding, cantidad, solo_vigentes=False, formato=None):
    return [f[0] for f in con.execute(BUSQUEDA, {
        "corte": corte, "embedding": Vector(embedding), "cantidad": cantidad,
        "solo_vigentes": solo_vigentes, "formato": formato})]


def buscar_por_palabras(con, corte, pregunta, cantidad, solo_vigentes=False):
    return [f[0] for f in con.execute(BUSQUEDA_PALABRAS, {
        "corte": corte, "pregunta": pregunta, "cantidad": cantidad, "solo_vigentes": solo_vigentes})]


def manuales_del_tema(con, archivo):
    """Los manuales vigentes del mismo tema que `archivo`, uno por formato de tienda."""
    return dict(con.execute(
        "SELECT archivo, texto FROM manuales WHERE vigente AND titulo = "
        "(SELECT titulo FROM manuales WHERE archivo = %s) ORDER BY archivo", (archivo,)))
