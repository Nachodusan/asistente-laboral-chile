"""Tres formas de cortar un manual en pedazos. Cada una devuelve una lista de textos."""
import re


def por_parrafo(texto):
    return [p.strip() for p in re.split(r"\n\s*\n", texto) if p.strip()]


def por_seccion(texto):
    """Corta antes de cada subtítulo '## '. El primer pedazo es el encabezado."""
    return [s.strip() for s in re.split(r"(?m)^(?=## )", texto) if s.strip()]


def manual_entero(texto):
    return [texto.strip()]


def con_encabezado(cortar):
    """Le agrega a cada pedazo el encabezado del manual: título, formato, versión y estado."""
    def cortar_con_encabezado(texto):
        encabezado = por_seccion(texto)[0]
        return [encabezado] + [f"{encabezado}\n\n{p}" for p in cortar(texto) if p not in encabezado]
    return cortar_con_encabezado


CORTES = {"parrafo": por_parrafo, "seccion": por_seccion, "entero": manual_entero}
CORTES_CON_ENCABEZADO = {"parrafo_enc": con_encabezado(por_parrafo), "seccion_enc": con_encabezado(por_seccion)}
