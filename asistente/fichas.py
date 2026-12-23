"""Lee los datos del encabezado de un manual y el formato de tienda de una pregunta."""
import re

FORMATOS = ("Carretera", "Urbana", "Express", "Aeropuerto")


def leer_ficha(archivo, texto):
    """Devuelve (archivo, titulo, formato, version, vigente) a partir del texto del manual."""
    titulo, formato = re.search(r"(?m)^# (.+) - formato (\w+)$", texto).groups()
    version = int(re.search(r"(?m)^Versión: (\d+)$", texto).group(1))
    estado = re.search(r"(?m)^Estado: (\w+)$", texto).group(1)
    if formato not in FORMATOS or estado not in ("VIGENTE", "REEMPLAZADO"):
        raise ValueError(f"Encabezado inesperado en {archivo}")
    return archivo, titulo, formato, version, estado == "VIGENTE"


def formato_en(pregunta):
    """El formato que nombra la pregunta, o None si no nombra ninguno o nombra varios."""
    nombrados = [f for f in FORMATOS if re.search(rf"\b{f}\b", pregunta, re.IGNORECASE)]
    return nombrados[0] if len(nombrados) == 1 else None
