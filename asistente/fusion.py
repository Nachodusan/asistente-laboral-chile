"""Une varias listas de resultados en una sola (reciprocal rank fusion)."""


def fusionar(*listas, k=60):
    """Cada lista le suma 1 / (k + puesto) a cada manual. Ganan los que aparecen arriba en varias."""
    puntos = {}
    for lista in listas:
        for puesto, archivo in enumerate(lista, 1):
            puntos[archivo] = puntos.get(archivo, 0) + 1 / (k + puesto)
    return sorted(puntos, key=puntos.get, reverse=True)
