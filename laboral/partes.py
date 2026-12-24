"""Separa cada artículo en partes chicas: un inciso, un número o una letra.

Cada parte lleva el capítulo y el comienzo del artículo, para que se entienda sola.
"""

import re

LARGO_MINIMO = 200
COMIENZO = 160
MARCA = re.compile(r"^(\d{1,2}\s*[.)°º]|[a-zñ]\)|N[°º]\s*\d)")


def incisos(texto: str) -> list[str]:
    """Une los renglones cortados por el PDF. Un inciso nuevo empieza después de un punto o con una marca."""
    salida: list[str] = []
    for linea in filter(None, (x.strip() for x in texto.split("\n"))):
        termino = not salida or salida[-1][-1] in ".:;"
        if not salida or MARCA.match(linea) and termino or salida[-1][-1] in ".:" and linea[0].isupper():
            salida.append(linea)
        else:
            salida[-1] += " " + linea
    return salida


def agrupar_incisos(articulo: dict) -> list[list[str]]:
    """Junta los incisos muy cortos con el siguiente. Cada grupo es una parte del artículo."""
    grupos: list[list[str]] = []
    for inciso in incisos(articulo["texto"]):
        if grupos and len(" ".join(grupos[-1])) < LARGO_MINIMO and not MARCA.match(inciso):
            grupos[-1].append(inciso)
        else:
            grupos.append([inciso])
    return grupos or [[""]]


def partes(articulo: dict) -> list[str]:
    grupos = [" ".join(g) for g in agrupar_incisos(articulo)]
    capitulo = articulo["ubicacion"].split(" > ")[-1]
    cabeza = f"{capitulo}. Artículo {articulo['articulo']}."
    comienzo = grupos[0][:COMIENZO].rsplit(" ", 1)[0] if len(grupos[0]) > COMIENZO else grupos[0]
    return [f"{cabeza} {g}" if i == 0 else f"{cabeza} {comienzo} [...] {g}" for i, g in enumerate(grupos)]
