"""Busca en los dictámenes: cómo interpreta la ley la Dirección del Trabajo.

Usa el resumen oficial. Si el resumen solo anuncia el tema, usa también el texto completo.

Son menos de cinco mil, así que se comparan todos en memoria, sin base de datos.
Para crear los vectores: uv run --group local python -m laboral.criterios
"""

import json
import re
from collections import Counter
from functools import cache

import numpy as np

from laboral.bajar import DATOS

VECTORES = DATOS / "vectores_dictamenes.npz"
RESUMEN_MINIMO = 60  # los más cortos dicen cosas como "Atiende presentación que indica"
LARGO = 900  # letras por pedazo: hay resúmenes de casi 7.000
PARA_RERANKER = 15
MAXIMO = 3
FRAGMENTOS = 3  # pedazos del texto completo que se leen de un mismo dictamen
RECIENTE = "2014"  # uno de los tres lugares es para un dictamen desde este año: los viejos son cinco veces más
RECIENTES_PARA_RERANKER = 8
NOTA_MINIMA = 0.3
# La Ley 20.940 cambió por completo la negociación colectiva. Lo anterior a su publicación explica reglas que ya no rigen.
REFORMA = "2016-09-08"
TEMA_REFORMADO = re.compile(r"negociaci[óo]n colectiva|(?:contrato|instrumento|convenio)s? colectiv|extensi[óo]n de beneficio|"
                            r"(?:aporte|cuota|cotizaci[óo]n)(?:es|s)? sindical|huelga|grupo negociador|comisi[óo]n negociadora|"
                            r"servicios? m[íi]nimos?|pr[áa]cticas? desleal", re.I)
AVISO_REFORMA = "Es anterior a la Ley 20.940, que cambió la negociación colectiva desde el 1 de abril de 2017."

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


def cortar(texto: str) -> list[str]:
    """Corta entre oraciones, en grupos de hasta LARGO letras."""
    grupos = [""]
    for oracion in re.split(r"(?<=[.;])\s+(?=[A-ZÁÉÍÓÚÑ¿\d])", texto):
        if grupos[-1] and len(grupos[-1]) + len(oracion) > LARGO:
            grupos.append("")
        grupos[-1] = f"{grupos[-1]} {oracion}".strip()
    return grupos


def pedazos(d: dict) -> list[str]:
    """Los del resumen y, si lo hay, los del texto. Cada uno empieza diciendo de qué habla el dictamen."""
    del_texto = cortar(d["texto"]) if d.get("texto") else []
    return ([f"{d['materias'][:200]}\n{g}" for g in cortar(d["resumen"])]
            + [f"{d['resumen'][:200]}\n{g}" for g in del_texto])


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


def antes_de_la_reforma(d: dict) -> bool | None:
    """None si el dictamen trata de otro tema."""
    return d["fecha"] < REFORMA if TEMA_REFORMADO.search(d["materias"]) else None


def es_anterior(lugar: int) -> bool | None:
    return antes_de_la_reforma(dictamenes()[lugar])


def elegir(notas: dict[int, float], minima: float) -> list[int]:
    """Los de mejor nota. Si ninguno es reciente, el último lugar es para el mejor de los recientes.

    Si alguno explica la negociación colectiva de antes de la reforma, se suma el mejor de los posteriores.
    """
    orden = [i for i in sorted(notas, key=notas.get, reverse=True) if notas[i] >= minima]
    recientes = [i for i in orden if es_reciente(i)]
    if recientes and recientes[0] not in orden[:MAXIMO]:
        elegidos = orden[:MAXIMO - 1] + recientes[:1]
    else:
        elegidos = orden[:MAXIMO]
    if any(es_anterior(i) for i in elegidos):
        elegidos += [i for i in orden if i not in elegidos and es_anterior(i) is False][:1]
    return elegidos


def candidatos(vector) -> list[int]:
    """Los pedazos más parecidos, con un tope por dictamen para que uno largo no ocupe todos los lugares."""
    cuantos: Counter[int] = Counter()
    primeros, recientes = [], []
    for i in map(int, np.argsort(-(vectores() @ vector))):
        lugar = indice()[i][0]
        cuantos[lugar] += 1
        if cuantos[lugar] > FRAGMENTOS:
            continue
        if len(primeros) < PARA_RERANKER:
            primeros.append(i)
        elif es_reciente(lugar):
            recientes.append(i)
        if len(recientes) == RECIENTES_PARA_RERANKER:
            break
    return primeros + recientes


def para_leer(lugar: int, encontrados: list[int]) -> str:
    """El resumen y, si solo anuncia, los fragmentos encontrados en el orden del texto."""
    d = dictamenes()[lugar]
    if not d.get("texto"):
        return d["resumen"]
    fragmentos = [indice()[i][1].split("\n", 1)[1] for i in sorted(encontrados) if indice()[i][0] == lugar]
    return "\n[...]\n".join(dict.fromkeys([d["resumen"], *fragmentos]))


def buscar_dictamenes(pregunta: str, vector, minima: float = NOTA_MINIMA) -> list[dict]:
    """Hasta tres dictámenes, o cuatro si uno es anterior a la reforma. Ninguno si no vienen al caso."""
    from laboral.significado import LOTE_RERANKER, modelo_reranker

    cercanos = candidatos(vector)
    notas = modelo_reranker().predict([(pregunta, indice()[i][1]) for i in cercanos], batch_size=LOTE_RERANKER)
    mejores: dict[int, float] = {}
    for i, nota in zip(cercanos, notas):
        lugar = indice()[i][0]
        lugar = lugar_del_vigente().get(lugar, lugar)
        mejores[lugar] = max(float(nota), mejores.get(lugar, 0))
    return [{**dictamenes()[i], "resumen": para_leer(i, cercanos), "nota": mejores[i],
             "aviso": AVISO_REFORMA if es_anterior(i) else ""} for i in elegir(mejores, minima)]


def main() -> None:
    from laboral.significado import crear_embeddings

    textos = [t for _, t in indice()]
    listos = {}
    if VECTORES.exists():  # lo que no cambió no se vuelve a calcular
        antes = np.load(VECTORES)
        listos = dict(zip(antes["textos"].tolist(), antes["vectores"]))
    nuevos = [t for t in dict.fromkeys(textos) if t not in listos]
    print(f"{len(nuevos)} pedazos nuevos", flush=True)
    if nuevos:
        listos |= zip(nuevos, crear_embeddings(nuevos, lote=32).astype("float32"))
    creados = np.stack([listos[t] for t in textos])
    np.savez(VECTORES, textos=textos, vectores=creados)
    print(f"{len(dictamenes())} dictámenes en {len(textos)} pedazos, el más largo de {max(map(len, textos))} letras, con NaN: {np.isnan(creados).any()}")


if __name__ == "__main__":
    main()
