"""La búsqueda del asistente, solo en manuales vigentes:
1. busca por significado y por palabras,
2. une las dos listas,
3. un reranker reordena los mejores candidatos.
"""
from asistente.base import buscar_manuales, buscar_por_palabras, leer_manuales
from asistente.embeddings import crear_embeddings
from asistente.fusion import fusionar
from asistente.reranker import reordenar

CORTE = "seccion_enc"
POR_LISTA = 20
PARA_RERANKER = 10


def buscar_sin_reranker(con, pregunta, cantidad=5, embedding=None):
    if embedding is None:
        embedding = crear_embeddings([pregunta])[0]
    por_significado = buscar_manuales(con, CORTE, embedding, POR_LISTA, solo_vigentes=True)
    por_palabras = buscar_por_palabras(con, CORTE, pregunta, POR_LISTA, solo_vigentes=True)
    return fusionar(por_significado, por_palabras)[:cantidad]


def buscar(con, pregunta, cantidad=5, embedding=None):
    """Devuelve {archivo: texto} con los mejores manuales, del más al menos relevante."""
    manuales = leer_manuales(con, buscar_sin_reranker(con, pregunta, PARA_RERANKER, embedding))
    return {a: manuales[a] for a in reordenar(pregunta, manuales)[:cantidad]}
