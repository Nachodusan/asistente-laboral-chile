"""Convierte las páginas bajadas en preguntas con respuesta, artículos citados y fecha."""

import json
import re
from collections import Counter
from pathlib import Path

from laboral.bajar import DATOS, limpiar

ARTICULO = r"\d+(?:(?:-\s*)?(?-i:[A-Z])\b)?(?:\s?(?:bis|ter|qu[aá]ter|quinquies|sexies|septies|octies))?(?:\s(?-i:[A-Z])\b(?!\s?°))?"
CITA = re.compile(rf"(?:art[íi]culos?|arts?\.)\s*((?:{ARTICULO})(?:(?:\s*,\s*|\s+y\s+|\s+e\s+)(?:{ARTICULO}))*)", re.I)


# "(Ver: Código del Trabajo, artículos 67 y 73; Dirección del Trabajo, Dictamen...)"
CITA_AL_REVES = re.compile(rf"c[óo]digo del trabajo\s*,?\s*\(?{CITA.pattern}", re.I)


def citados(texto: str) -> list[str]:
    """Artículos que la respuesta atribuye al Código del Trabajo, no a otra ley."""
    encontrados = []
    for cita in CITA.finditer(texto):
        despues = texto[cita.end() : cita.end() + 90]
        codigo = re.search(r"c[óo]digo del trabajo", despues, re.I)
        otra = re.search(r"\bley\b|\bD\.?F\.?L|decreto|reglamento|c[óo]digo (?!del trabajo)|constituci", despues, re.I)
        if codigo and (not otra or codigo.start() < otra.start()):
            encontrados += re.findall(ARTICULO, cita.group(1), re.I)
    for cita in CITA_AL_REVES.finditer(texto):
        encontrados += re.findall(ARTICULO, cita.group(1), re.I)
    return sorted({re.sub(r"\s+", " ", re.sub(r"-\s+", "-", a)).strip() for a in encontrados})


def leer_pagina(pagina: str, pregunta: str) -> dict:
    inicio = pagina.find('id="wrap_portada"')
    texto = limpiar(pagina[inicio:])
    fecha = re.search(r"Última modificación:\s*(\d\d)/(\d\d)/(\d{4})", texto)
    cuerpo = texto[: fecha.start()] if fecha else texto
    lineas = [x for x in cuerpo.split("\n") if x.strip()]
    vistas = list(dict.fromkeys(lineas))
    corte = next((i for i, x in enumerate(vistas) if x[:40] == pregunta[:40]), -1)
    fin = next((i for i, x in enumerate(vistas) if x.startswith("Consultas:")), len(vistas))
    respuesta = "\n".join(vistas[corte + 1 : fin])
    return {
        "pregunta": pregunta,
        "respuesta": respuesta,
        "articulos": citados(respuesta),
        "fecha": "-".join(reversed(fecha.groups())) if fecha else None,
    }


def main() -> None:
    lista = json.loads((DATOS / "lista.json").read_text())
    casos = []
    for archivo in sorted((DATOS / "paginas").glob("*.html")):
        casos.append({"numero": archivo.stem, **leer_pagina(archivo.read_text(), lista[archivo.stem])})
    Path(DATOS / "preguntas.json").write_text(json.dumps(casos, ensure_ascii=False, indent=1))
    con = [c for c in casos if c["articulos"]]
    print(f"{len(casos)} preguntas, {len(con)} citan el Código del Trabajo")
    print("cuántos artículos citan:", sorted(Counter(len(c["articulos"]) for c in con).items()))
    print("por año:", sorted(Counter((c["fecha"] or "sin")[:4] for c in casos).items()))
    print("citan, por año:", sorted(Counter((c["fecha"] or "sin")[:4] for c in con).items()))


if __name__ == "__main__":
    main()
