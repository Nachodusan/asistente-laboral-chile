"""Busca en los resúmenes de los dictámenes: cómo interpreta la ley la Dirección del Trabajo.

Son menos de cinco mil, así que se comparan todos en memoria, sin base de datos.
Para crear los vectores: uv run --group local python -m laboral.criterios
"""

import json
import re
from functools import cache

import numpy as np

from laboral.bajar import DATOS

VECTORES = DATOS / "vectores_dictamenes.npz"
RESUMEN_MINIMO = 60  # los más cortos dicen cosas como "Atiende presentación que indica"
LARGO = 900  # letras por pedazo: hay resúmenes de casi 7.000
PARA_RERANKER = 15
MAXIMO = 3
RECIENTE = "2014"  # uno de los tres lugares es para un dictamen desde este año: los viejos son cinco veces más
RECIENTES_PARA_RERANKER = 8
NOTA_MINIMA = 0.3

# "Reconsidera", no "deniega reconsideración": solo cuenta cuando el cambio se hizo.
REEMPLAZA = re.compile(r"(?<!no )(?<!no se )\b(?:reconsid[eé]ra(?:se|n)?|d[eé]ja(?:se|n)?\s+sin\s+efecto)\b(.{0,200})", re.I)
CITADO = re.compile(r"(?<![\d./])(\d{1,2}\.\d{3}|\d{1,4})\s*/\s*0*(\d{1,4})(?![\d/])")

ANIO = re.compile(r"(?:\d[./-]\d{1,2}[./-](?:19|20)?|\b(?:19|20))(\d\d)\b")  # 01.02.96, 1/2/1996 o 1996


def numero(titulo: str) -> str:
    """ORD. N°1389/7 -> 1389/7"""
    hallado = re.search(r"\d[\d.]*(?:\s*/\s*\d+)?", titulo)
    return re.sub(r"[\s.]", "", hallado[0]) if hallado else titulo


def reemplazos(todos: list[dict]) -> dict[str, str]:
    """{id del dictamen reemplazado: id del que vale hoy}, según lo que dicen los más nuevos."""
    por_numero: dict[tuple[int, int], list[dict]] = {}  # el mismo número se repite en años distintos
    for d in todos:
        for a, b in CITADO.findall(d["titulo"]):
            por_numero.setdefault((int(a.replace(".", "")), int(b)), []).append(d)
    nuevos: dict[str, str] = {}
    for d in sorted(todos, key=lambda d: d["fecha"]):
        for tramo in REEMPLAZA.findall(f"{d['materias']} {d['resumen']}"):
            for cita in list(CITADO.finditer(tramo))[:1]:
                viejos = [v for v in por_numero.get((int(cita[1].replace(".", "")), int(cita[2])), []) if v["fecha"] < d["fecha"]]
                if len(viejos) > 1:  # se decide por el año que nombra; si no nombra ninguno, no se adivina
                    anio = ANIO.search(tramo[cita.end():cita.end() + 40])
                    viejos = [v for v in viejos if anio and v["fecha"][2:4] == anio[1]]
                if len(viejos) == 1:
                    nuevos[viejos[0]["id"]] = d["id"]

    def vigente(i: str) -> str:
        while i in nuevos:
            i = nuevos[i]
        return i
    return {i: vigente(i) for i in nuevos}


def pedazos(d: dict) -> list[str]:
    """Corta el resumen entre oraciones. Cada pedazo empieza con las materias, para saber de qué habla."""
    grupos = [""]
    for oracion in re.split(r"(?<=[.;])\s+(?=[A-ZÁÉÍÓÚÑ¿\d])", d["resumen"]):
        if grupos[-1] and len(grupos[-1]) + len(oracion) > LARGO:
            grupos.append("")
        grupos[-1] = f"{grupos[-1]} {oracion}".strip()
    return [f"{d['materias'][:200]}\n{g}" for g in grupos]


def sin_repetidos(todos: list[dict]) -> list[dict]:
    """El sitio publica algunos dos veces. Queda el de resumen más largo."""
    unicos: dict[tuple[str, str], dict] = {}
    for d in todos:
        llave = (d["numero"], d["fecha"])
        if llave not in unicos or len(d["resumen"]) > len(unicos[llave]["resumen"]):
            unicos[llave] = d
    return list(unicos.values())


@cache
def dictamenes() -> list[dict]:
    todos = json.loads((DATOS / "dictamenes.json").read_text())
    return sin_repetidos([{**d, "numero": numero(d["titulo"])} for d in todos if len(d["resumen"]) >= RESUMEN_MINIMO])


@cache
def lugar_del_vigente() -> dict[int, int]:
    """{posición del reemplazado: posición del que vale}"""
    lugares = {d["id"]: i for i, d in enumerate(dictamenes())}
    return {lugares[v]: lugares[n] for v, n in reemplazos(dictamenes()).items() if v in lugares and n in lugares}


@cache
def indice() -> list[tuple[int, str]]:
    """(posición del dictamen, pedazo de su resumen)"""
    return [(i, p) for i, d in enumerate(dictamenes()) for p in pedazos(d)]


@cache
def vectores() -> np.ndarray:
    guardado = np.load(VECTORES)
    if guardado["textos"].tolist() != [t for _, t in indice()]:
        raise SystemExit("Los vectores no son de estos dictámenes: volvé a correr laboral.criterios.")
    return guardado["vectores"]


def es_reciente(lugar: int) -> bool:
    return dictamenes()[lugar]["fecha"] >= RECIENTE


def elegir(notas: dict[int, float], minima: float) -> list[int]:
    """Los de mejor nota. Si ninguno es reciente, el último lugar es para el mejor de los recientes."""
    orden = [i for i in sorted(notas, key=notas.get, reverse=True) if notas[i] >= minima]
    recientes = [i for i in orden if es_reciente(i)]
    if recientes and recientes[0] not in orden[:MAXIMO]:
        return orden[:MAXIMO - 1] + recientes[:1]
    return orden[:MAXIMO]


def buscar_dictamenes(pregunta: str, vector, minima: float = NOTA_MINIMA) -> list[dict]:
    """Hasta tres dictámenes, con uno reciente si alguno viene al caso. Ninguno si no vienen al caso."""
    from laboral.significado import LOTE_RERANKER, modelo_reranker

    orden = [indice()[i] for i in np.argsort(-(vectores() @ vector))]
    recientes = [par for par in orden[PARA_RERANKER:] if es_reciente(par[0])]
    cercanos = orden[:PARA_RERANKER] + recientes[:RECIENTES_PARA_RERANKER]
    notas = modelo_reranker().predict([(pregunta, t) for _, t in cercanos], batch_size=LOTE_RERANKER)
    mejores: dict[int, float] = {}
    for (i, _), nota in zip(cercanos, notas):
        i = lugar_del_vigente().get(i, i)
        mejores[i] = max(float(nota), mejores.get(i, 0))
    return [{**dictamenes()[i], "nota": mejores[i]} for i in elegir(mejores, minima)]


def main() -> None:
    from laboral.significado import crear_embeddings

    textos = [t for _, t in indice()]
    creados = crear_embeddings(textos, lote=32).astype("float32")
    np.savez(VECTORES, textos=textos, vectores=creados)
    print(f"{len(dictamenes())} dictámenes en {len(textos)} pedazos, el más largo de {max(map(len, textos))} letras, con NaN: {np.isnan(creados).any()}")


if __name__ == "__main__":
    main()
