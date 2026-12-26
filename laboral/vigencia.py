"""Topes de jornada que bajan de a poco (Ley 21.561, publicada el 26 de abril de 2023).

El Código ya muestra el número final, pero no es el que rige hoy. Las fechas salen de las notas de Ley Chile.
"""

from datetime import date

CAMBIOS = [date(2024, 4, 26), date(2026, 4, 26), date(2028, 4, 26)]
TOPES = {"semanales": (45, 44, 42, 40), "mensuales": (180, 176, 174, 172)}
MESES = "enero febrero marzo abril mayo junio julio agosto septiembre octubre noviembre diciembre".split()


def vigencia(articulo: dict, hoy: date | None = None) -> str | None:
    """Qué tope rige hoy en este artículo. None si no cambia de a poco o si ya rige el número final."""
    if "gradual" not in articulo:
        return None
    paso = sum((hoy or date.today()) >= f for f in CAMBIOS)
    if paso == len(CAMBIOS):
        return None
    horas, final = TOPES[articulo["gradual"]][paso], TOPES[articulo["gradual"]][-1]
    futuros = [f"{h} desde el {f.day} de {MESES[f.month - 1]} de {f.year}" for h, f in zip(TOPES[articulo["gradual"]][paso + 1:], CAMBIOS[paso:])]
    return (f"Hoy rigen {horas} horas {articulo['gradual']}, no {final}: la Ley 21.561 baja este número de a poco. "
            f"Serán {' y '.join(futuros)}.")
