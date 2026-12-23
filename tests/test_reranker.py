import httpx

from asistente.reranker import reordenar

MANUALES = {"a": "uno", "b": "dos", "c": "tres"}


def test_ordena_por_nota():
    assert reordenar("?", MANUALES, lambda q, t: [0.1, 0.9, 0.5]) == ["b", "c", "a"]


def test_si_falla_mantiene_el_orden():
    def caido(q, t):
        raise httpx.ConnectTimeout("caído")
    assert reordenar("?", MANUALES, caido) == ["a", "b", "c"]
