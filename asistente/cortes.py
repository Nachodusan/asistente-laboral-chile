"""Tres formas de cortar un manual en pedazos. Cada una devuelve una lista de textos."""
import re


def por_parrafo(texto):
    return [p.strip() for p in re.split(r"\n\s*\n", texto) if p.strip()]


def por_seccion(texto):
    """Corta antes de cada subtítulo '## '. El primer pedazo es el encabezado."""
    return [s.strip() for s in re.split(r"(?m)^(?=## )", texto) if s.strip()]


def manual_entero(texto):
    return [texto.strip()]


CORTES = {"parrafo": por_parrafo, "seccion": por_seccion, "entero": manual_entero}
