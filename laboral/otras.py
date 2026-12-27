"""Artículos de otras normas que completan el Código: subsidio por licencia, permiso postnatal y seguro de cesantía.

Se buscan aparte y se suman a los artículos del Código. En la misma lista les quitaban el lugar: ver DECISIONES.md.
Cada artículo lleva el nombre de su norma en el número ("8 bis del DFL 44"), para no confundirlo con el del Código.
Los PDF se bajan a mano de Ley Chile, igual que el del Código.
Uso: uv run --with pypdf --group local python -m laboral.otras
"""

import json
import re
from functools import cache

import numpy as np

from laboral.articulos import clave, renglones, separar
from laboral.bajar import DATOS
from laboral.buscador import Hallazgo
from laboral.en_simple import CESANTIA as EN_SIMPLE
from laboral.partes import agrupar_incisos, partes
from laboral.responder import con_remisiones

ARTICULOS = DATOS / "otras_normas.json"
VECTORES = DATOS / "vectores_otras.npz"
PARA_RERANKER = 10
# La ley del seguro nombra las causales de despido y se colaba en preguntas que no son sobre el seguro.
CESANTIA = re.compile(r"cesant[íi]a|cesante|desempleo|\bAFC\b|sin (?:trabajo|empleo|pega)\b|fondo solidario", re.I)
NOTA_MINIMA = 0.3  # la misma que los dictámenes
NOTA_CESANTIA = 0.15  # si preguntan por el seguro ya se sabe que el tema es ese
MAXIMO = 3
DESCRIPCION = -1  # en lugar del número de parte: es la descripción en palabras simples, no el texto de la ley

# Se dejan afuera los artículos que solo cambian otra ley (ya están, al día, en el Código o en el DFL 44), los derogados,
# los que reparten fondos entre instituciones y los transitorios. De la Ley 19.728 tampoco entran la administración de los fondos
# ni las reglas para catástrofes (66 a 74), que piden menos requisitos y se confundirían con las de siempre.
NORMAS = {
    "del DFL 44": {
        "pdf": "dfl44.pdf", "titulo": "SUBSIDIO POR LICENCIA MÉDICA Y POR MATERNIDAD",
        "articulos": ["1", "2", "3", "4", "5", "6", "7", "8", "8 bis", "10", "11", "12", "13", "14", "15", "16", "17", "18",
                      "19", "20", "22", "25", "26"]},
    "de la Ley 20.545": {
        "pdf": "ley20545.pdf", "titulo": "PERMISO POSTNATAL PARENTAL Y SUBSIDIO MATERNAL", "articulos": ["3", "4", "5", "6", "7"]},
    "de la Ley 19.728": {
        "pdf": "ley19728.pdf", "titulo": "SEGURO DE CESANTÍA",
        "articulos": ["1", "2", "4", "5", "6", "7", "8", "9", "10", "11", "12", "13", "14", "15", "16", "17", "18", "19", "20",
                      "23", "24", "25", "27", "28", "29", "47", "48", "49", "50", "51", "52", "54"]},
}
# Cómo habla la gente y cómo lo dice la ley: el modelo no une "jubilarse" con "pensionarse".
PALABRAS = [(r"\bjubilaci[óo]n\b", "pensión"), (r"\bjubilad([oa]s?)\b", r"pensionad\1"), (r"\bjubil", "pension"),
            (r"\b(?:de la|del) AFC\b", "del seguro de cesantía"), (r"\b(?:la )?AFC\b", "el seguro de cesantía")]
# En el PDF son imágenes y al leerlo queda solo un punto. Se copiaron a mano, sin los topes en pesos porque se reajustan cada año.
TOPES = "La ley fija además un monto máximo y uno mínimo en pesos para cada mes, que se reajustan el 1º de marzo de cada año."
TABLAS = {
    ("de la Ley 19.728", "15"): ["Tabla: primer mes, 70%; segundo, 60%; tercero, 45%; cuarto, 40%; quinto, 35%; sexto o superior, 30%."],
    ("de la Ley 19.728", "25"): [
        f"Tabla: primer mes, 70%; segundo, 60%; tercero, 45%; cuarto, 40%; quinto, 35%. {TOPES}",
        f"Tabla para contratos a plazo fijo o por obra, trabajo o servicio: primer mes, 60%; segundo, 40%; tercero, 35%; cuarto, 30%; quinto, 30%. {TOPES}",
        f"Tabla de los giros adicionales: sexto mes, 30%; séptimo, 30%. {TOPES}"],
}


def revisar_version(portada: str, pdf: str) -> None:
    """Ley Chile también ofrece textos antiguos: uno de ellos daría respuestas con reglas que ya no rigen."""
    if not re.search(r"Versión:\s*Última Versión", portada):
        raise SystemExit(f"{pdf} no es la última versión de la norma.")


def con_tablas(texto: str, tablas: list[str]) -> str:
    trozos = re.split(r"\n\.(?=\n|$)", texto)
    if len(trozos) != len(tablas) + 1:
        raise SystemExit(f"Se esperaban {len(tablas)} tablas y hay {len(trozos) - 1}: la ley cambió, hay que volver a mirarlas.")
    return "".join(t + (f"\n{tabla}" if tabla else "") for t, tabla in zip(trozos, [*tablas, ""]))


def limpiar(linea: str) -> str:
    """Escribe los rótulos como en el Código: "NOTA:  1" y "NOTA 1.1:" son aclaraciones de los editores."""
    if re.fullmatch(r"\s*Disposiciones Transitorias\s*", linea):
        return "ARTICULOS TRANSITORIOS"
    return re.sub(r"^\s*NOTA\b[\s:\d.]*$", "NOTA", re.sub(r"^\s*P[áa]rrafo \d+º Derogado\s*$", "Párrafo 4º", linea))


def tomar(articulos: list[dict], nombre: str) -> list[dict]:
    norma = NORMAS[nombre]
    por_numero = {a["articulo"]: a for a in articulos}
    return [{"articulo": f"{n} {nombre}", "ubicacion": norma["titulo"], "norma": nombre,
             "texto": con_tablas(re.sub(r"\s*INCISOS SUPRIMIDOS\.", "", por_numero[n]["texto"]), TABLAS.get((nombre, n), []))}
            for n in norma["articulos"]]


def leer() -> list[dict]:
    from pypdf import PdfReader

    salida = []
    for nombre, norma in NORMAS.items():
        paginas = [p.extract_text() for p in PdfReader(DATOS / norma["pdf"]).pages]
        revisar_version(paginas[0], norma["pdf"])
        lineas = [limpiar(x) for x in renglones(paginas)]
        salida += tomar(separar(lineas), nombre)
    return salida


@cache
def otros_articulos() -> dict[str, dict]:
    return {clave(a["articulo"]): a for a in json.loads(ARTICULOS.read_text())}


@cache
def indice() -> list[tuple[str, int, str]]:
    """(clave del artículo, número de parte, texto)"""
    ley = [(c, i, t) for c, a in otros_articulos().items() for i, t in enumerate(partes(a))]
    return ley + [(clave(f"{n} de la Ley 19.728"), DESCRIPCION, f"SEGURO DE CESANTÍA. {t}") for n, t in EN_SIMPLE.items()]


@cache
def vectores() -> np.ndarray:
    guardado = np.load(VECTORES)
    if guardado["textos"].tolist() != [t for _, _, t in indice()]:
        raise SystemExit("Los vectores no son de estos artículos: volvé a correr laboral.otras.")
    return guardado["vectores"]


def elegir_mejores(hallazgos: list[Hallazgo], minima: float = NOTA_MINIMA) -> list[Hallazgo]:
    """La mejor nota de cada artículo, si viene al caso, con la parte de la ley más parecida."""
    mejores: dict[str, Hallazgo] = {}
    for h in sorted(hallazgos, key=lambda h: h.nota, reverse=True):
        if h.nota >= minima:
            mejores.setdefault(h.articulo, h)
    de_la_ley: dict[str, Hallazgo] = {}
    for h in sorted(hallazgos, key=lambda h: h.nota, reverse=True):
        if h.parte != DESCRIPCION:
            de_la_ley.setdefault(h.articulo, h)
    return [Hallazgo(c, de_la_ley[c].parte if c in de_la_ley else 0, h.nota) for c, h in mejores.items()][:MAXIMO]


def como_la_ley(pregunta: str) -> str:
    for dicho, legal in PALABRAS:
        pregunta = re.sub(dicho, legal, pregunta, flags=re.I)
    return pregunta


def viene_al_caso(clave_articulo: str, pregunta: str) -> bool:
    return otros_articulos()[clave_articulo]["norma"] != "de la Ley 19.728" or bool(CESANTIA.search(pregunta))


def buscar_otras(pregunta: str, vector) -> list[Hallazgo]:
    """Hasta tres artículos de otras normas. Ninguno si no vienen al caso, que es lo más común."""
    from laboral.significado import LOTE_RERANKER, crear_embeddings, modelo_reranker

    if (legal := como_la_ley(pregunta)) != pregunta:
        pregunta, vector = legal, crear_embeddings([legal])[0].astype("float32")
    sirven = [i for i in np.argsort(-(vectores() @ vector)) if viene_al_caso(indice()[i][0], pregunta)]
    cercanos = [indice()[i] for i in sirven[:PARA_RERANKER]]
    notas = modelo_reranker().predict([(pregunta, t) for _, _, t in cercanos], batch_size=LOTE_RERANKER)
    return elegir_mejores([Hallazgo(c, i, float(n)) for (c, i, _), n in zip(cercanos, notas)],
                          NOTA_CESANTIA if CESANTIA.search(pregunta) else NOTA_MINIMA)


def sumar(leidos: list[dict], hallazgos: list[Hallazgo], codigo: dict[str, dict]) -> list[dict]:
    """Los artículos del Código y después los de otras normas, con los que ellos nombran. No reemplazan a ninguno."""
    todos = codigo | otros_articulos()
    ajenos = [todos[h.articulo] for h in hallazgos]
    fragmentos = [" ".join(agrupar_incisos(a)[h.parte]) for a, h in zip(ajenos, hallazgos)]
    ya = {a["articulo"] for a in leidos}
    return leidos + [a for a in con_remisiones(ajenos, fragmentos, todos) if a["articulo"] not in ya]


def main() -> None:
    from laboral.significado import crear_embeddings

    ARTICULOS.write_text(json.dumps(leer(), ensure_ascii=False, indent=1))
    textos = [t for _, _, t in indice()]
    np.savez(VECTORES, textos=textos, vectores=crear_embeddings(textos).astype("float32"))
    print(f"{len(otros_articulos())} artículos de otras normas en {len(textos)} textos para buscar")


if __name__ == "__main__":
    main()
