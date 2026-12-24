"""Separa el Código del Trabajo en artículos, sin las notas al pie de la Dirección del Trabajo."""

import json
import re

from laboral.bajar import DATOS

SALTO = 12  # la numeración de las notas se saltea algunos números
RENGLON_DE_NOTA = 135
LATIN = "bis|ter|qu[aá]ter|quinquies|sexies|septies|octies"
INICIO = re.compile(rf"^\s*Art(?:\.|ículo)\s*(\d+)\s*[°º]?((?:[ -]+(?:{LATIN}))?)((?:[ -]+[A-Z](?:\s(?:bis|ter))?(?=[.\s]))?)\s*[°º]?\s*\.\s*(.*)")
DIVISION = re.compile(r"^\s*(LIBRO|T[íÍ]tulo|T[ÍI]TULO|Cap[íi]tulo|P[áa]rrafo)\s+(?:[IVXL]+|\d+|Final)\s*[°º]?\s*(?:FINAL)?\s*$")
NIVELES = {"LIBRO": 0, "TÍTULO": 1, "CAPÍTULO": 2, "PÁRRAFO": 3}


def clave(articulo: str) -> str:
    """'183-J', '183 J' y '183-j' son el mismo artículo."""
    return re.sub(r"[\s°º.-]+", "", articulo).lower().replace("á", "a")


def sacar_notas(pagina: str, siguiente: int) -> tuple[list[str], int]:
    """Las notas van numeradas de corrido al final de cada página: corta en la primera."""
    lineas = pagina.split("\n")
    corte, primera = len(lineas), siguiente
    for i, linea in enumerate(lineas):
        nota = re.match(r"\s*(\d{1,4})\s+[^\W\d_a-z]", linea)
        if nota and siguiente <= int(nota[1]) < siguiente + SALTO:
            corte = min(corte, i)
            siguiente = int(nota[1]) + 1
    # Una nota larga puede seguir en la página siguiente, sin número: se nota por el renglón más largo.
    seguidas = [i for i in range(max(0, corte - 40), corte) if len(lineas[i].strip()) > RENGLON_DE_NOTA]
    corte = min(seguidas, default=corte)
    llamadas = {str(n) for n in range(primera, siguiente)}
    cuerpo = []
    for linea in lineas[:corte]:
        palabras = linea.split()
        while palabras and (palabras[-1] in llamadas or palabras[-1].isdigit() and len(palabras) > 1 and palabras[-2][-1] in ".;:,"):
            palabras.pop()
        if palabras:
            palabras[-1] = re.sub(r"(?<=[^\W\d]|[.;:,)])(\d+)$", lambda m: "" if m[1] in llamadas else m[1], palabras[-1])
        cuerpo.append(re.sub(r"(?<=[.;:,])(?: \d{2,4}){2,}$", "", " ".join(palabras)))
    return cuerpo, siguiente


def es_encabezado_de_pagina(linea: str) -> bool:
    return bool(re.fullmatch(r"[\d\s]*", linea) or re.fullmatch(r"\d*\s*direcci[óo]n del trabajo\s*\d*", linea, re.I)
                or re.match(r"LIBRO [IVX]+ \S", linea) or re.match(r"Título (?:[IVX]+|Final): ", linea)
                or re.match(r"Título [IVX]+ [A-ZÁÉÍÓÚ]{2}", linea)
                or linea.strip() == "TÍTULO PRELIMINAR")


def separar(texto: str) -> list[dict]:
    lineas, siguiente = [], 1
    paginas = texto.split("\f")
    primera = next(i for i, x in enumerate(paginas) if re.search(r"Art\. 1°?\. Las relaciones", x))
    for pagina in paginas[primera:]:  # antes está el índice, que también empieza sus líneas con números
        cuerpo, siguiente = sacar_notas(pagina, siguiente)
        lineas += [x for x in cuerpo if not es_encabezado_de_pagina(x)]
    desde = next(i for i, x in enumerate(lineas) if re.match(r"Art\. 1°?\. Las relaciones", x))
    hasta = next(i for i, x in enumerate(lineas) if i > desde and x.strip() == "ARTÍCULOS TRANSITORIOS")
    ruta, articulos, en_titulo = ["", "TÍTULO PRELIMINAR", "", ""], [], False
    for linea in lineas[desde:hasta]:
        if division := DIVISION.match(linea):
            nivel = NIVELES[division[1].upper()]
            ruta[nivel:] = [""] * (4 - nivel)
            en_titulo = True
        elif inicio := INICIO.match(linea):
            numero = " ".join((inicio[1] + inicio[2] + inicio[3]).split())
            articulos.append({"articulo": numero, "ubicacion": " > ".join(x for x in ruta if x), "texto": inicio[4]})
            en_titulo = False
        elif en_titulo:
            ruta[nivel] = f"{ruta[nivel]} {linea}".strip()
        else:
            articulos[-1]["texto"] += "\n" + linea
    return articulos


def main() -> None:
    articulos = separar((DATOS / "codigo.txt").read_text())
    (DATOS / "articulos.json").write_text(json.dumps(articulos, ensure_ascii=False, indent=1))
    largos = sorted(len(a["texto"]) for a in articulos)
    print(f"{len(articulos)} artículos, {len({clave(a['articulo']) for a in articulos})} distintos")
    print(f"letras: mediana {largos[len(largos) // 2]}, mayor {largos[-1]}")


if __name__ == "__main__":
    main()
