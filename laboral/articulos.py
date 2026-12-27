"""Separa en artículos el PDF del Código que se baja de Ley Chile (Biblioteca del Congreso Nacional).

El sitio bloquea las descargas automáticas: el PDF se baja a mano y se deja en laboral/datos/codigo_leychile.pdf.
Uso: uv run --with pypdf python -m laboral.articulos
"""

import json
import re

from laboral.bajar import DATOS

PDF = DATOS / "codigo_leychile.pdf"
ANCHO = 64  # desde ahí van las notas al margen, con la ley que cambió cada parte
ENCABEZADO = 3  # renglones que se repiten arriba de cada página
LATIN = "bis|ter|qu[aá]ter|quinquies|sexies|septies|octies"
NIVELES = {"LIBRO": 0, "TÍTULO": 1, "CAPÍTULO": 2, "PÁRRAFO": 3}
INICIO = re.compile(rf"^\s+Art(?:[íi]culo|\.)\s*(\d+)(?:\s*\.?[°ºo](?![a-z]))?((?:[ °º.-]+(?i:{LATIN})\b)?)"
                    r"((?:[ -]+(?:Ñ|A?[A-Z])(?:\s(?:bis|ter)\b)?(?=\s?[.°º-]|$))?)[\s.°º-]*(.*)$")
DIVISION = re.compile(r"^\s*(LIBRO|T[ÍI]TULO|CAP[ÍI]TULO|P[ÁA]RRAFO)\s+(?:[IVXL]+|\d+|PRELIMINAR|FINAL)\s*[°ºo]?\.?\s*$", re.I)

# Aclaraciones de los editores. No son ley y van al final de cada artículo; a una le falta el rótulo NOTA.
NOTA = re.compile(r"\s*(?:NOTAS?(?:\s*\d+)?\s*:?\s*$|La modificación introducida por la ley 21561,$)")
FILA = re.compile(r"\s*(\d+)\s{3,}(\d+)$")  # las tablas de descanso de los tripulantes


def clave(articulo: str) -> str:
    """'183-J', '183 J' y '183-j' son el mismo artículo. También '8 del DFL 44' y '8 DFL N° 44'."""
    return re.sub(r"[\s°º.-]+", "", re.sub(r"(?i)\b(?:del|de la)\b|\bn[°º]", "", articulo)).lower().replace("á", "a")


def renglones(paginas: list[str]) -> list[str]:
    return [linea[:ANCHO].rstrip() for p in paginas for linea in p.strip("\n").split("\n")[ENCABEZADO:]]


def separar(lineas: list[str]) -> list[dict]:
    """Un párrafo por renglón. En el PDF, cada párrafo nuevo empieza con sangría."""
    desde = next(i for i, x in enumerate(lineas) if INICIO.match(x))
    hasta = next(i for i, x in enumerate(lineas) if re.fullmatch(r"\s*ART[ÍI]CULOS TRANSITORIOS\s*", x))
    ruta, articulos, nivel, en_nota = ["", "TÍTULO PRELIMINAR", "", ""], [], None, False
    notas: list[str] = []  # una por artículo
    for linea in lineas[desde:hasta]:
        if not linea.strip():
            continue
        en_nota = bool(NOTA.match(linea)) or en_nota and not (DIVISION.match(linea) or INICIO.match(linea))
        if en_nota:
            notas[-1] += " " + linea.strip()
            continue
        if division := DIVISION.match(linea):
            nombre = division[1].upper()
            nivel = NIVELES[{"TITULO": "TÍTULO", "CAPITULO": "CAPÍTULO", "PARRAFO": "PÁRRAFO"}.get(nombre, nombre)]
            ruta[nivel:] = [""] * (4 - nivel)
        elif inicio := INICIO.match(linea):
            numero = " ".join(re.sub(r"[°º.]", " ", inicio[1] + inicio[2] + inicio[3]).split()).replace(" Bis", " bis")
            articulos.append({"articulo": numero, "ubicacion": " > ".join(x for x in ruta if x), "texto": inicio[4].strip()})
            notas.append("")
            nivel = None
        elif nivel is not None:
            ruta[nivel] = f"{ruta[nivel]} {linea.strip()}".strip()
        elif fila := FILA.match(linea):
            articulos[-1]["texto"] += f" {fila[1]} → {fila[2]}."
        else:
            union = "\n" if re.match(r"\s{2,}", linea) else " "
            articulos[-1]["texto"] += union + " ".join(linea.split())
    # A dos artículos les repite el número adentro: "Art. 347.- Art. 347.- Convocatoria".
    return [{**a, "texto": re.sub(r"^Art\. \d+\.- ", "", a["texto"].strip()), **gradual(n, a["texto"])} for a, n in zip(articulos, notas)]


def gradual(nota: str, texto: str) -> dict:
    """La única nota que cambia la respuesta: el tope de horas que baja de a poco (ver laboral.vigencia)."""
    tipo, final = ("mensuales", "setenta y dos") if "180 horas" in nota else ("semanales", "cuarenta")
    # La nota del artículo 31 no corresponde: ese texto no nombra el tope.
    if "21561" not in nota or "forma gradual" not in nota or not re.search(rf"{final} (?:horas|semanales)", texto):
        return {}
    return {"gradual": tipo}


def main() -> None:
    from pypdf import PdfReader

    paginas = [p.extract_text() for p in PdfReader(PDF).pages]
    version = re.search(r"Inicio Vigencia: (\S+)", paginas[0])[1]
    articulos = separar(renglones(paginas))
    (DATOS / "articulos.json").write_text(json.dumps(articulos, ensure_ascii=False, indent=1))
    print(f"Versión vigente desde {version}: {len(articulos)} artículos, {len({clave(a['articulo']) for a in articulos})} distintos")


if __name__ == "__main__":
    main()
