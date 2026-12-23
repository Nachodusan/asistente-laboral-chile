"""La búsqueda del asistente: por significado y por palabras, solo en manuales vigentes."""
from asistente.base import buscar_manuales, buscar_por_palabras
from asistente.embeddings import crear_embeddings
from asistente.fusion import fusionar

CORTE = "seccion_enc"
CANDIDATOS = 20


def buscar(con, pregunta, cantidad=5, embedding=None):
    if embedding is None:
        embedding = crear_embeddings([pregunta])[0]
    por_significado = buscar_manuales(con, CORTE, embedding, CANDIDATOS, solo_vigentes=True)
    por_palabras = buscar_por_palabras(con, CORTE, pregunta, CANDIDATOS, solo_vigentes=True)
    return fusionar(por_significado, por_palabras)[:cantidad]
