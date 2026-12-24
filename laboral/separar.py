"""Reparte las preguntas entre ajuste y examen, una sola vez.

- Las 100 de la primera muestra ya se miraron: van siempre a ajuste.
- Las preguntas con igual texto o igual respuesta van juntas, para que el examen no repita algo de ajuste.
- Solo se guardan los números, así la separación queda en git sin publicar los textos.
"""

import json
import random
import re
from pathlib import Path

from laboral.articulos import clave
from laboral.bajar import DATOS, MUESTRA, SEMILLA

SEPARACION = Path(__file__).parent / "separacion.json"
PARTE_EXAMEN = 0.5


def normalizar(texto: str) -> str:
    return re.sub(r"\W+", " ", texto.lower()).strip()


def agrupar(preguntas: list[dict]) -> list[list[str]]:
    """Junta las preguntas que comparten texto o respuesta, aunque sea a través de una tercera."""
    padre = {p["numero"]: p["numero"] for p in preguntas}

    def raiz(n):
        while padre[n] != n:
            n = padre[n]
        return n

    vistos: dict[tuple, str] = {}
    for p in preguntas:
        for llave in (("p", normalizar(p["pregunta"])), ("r", normalizar(p["respuesta"]))):
            padre[raiz(p["numero"])] = raiz(vistos.setdefault(llave, p["numero"]))
    grupos: dict[str, list[str]] = {}
    for p in preguntas:
        grupos.setdefault(raiz(p["numero"]), []).append(p["numero"])
    return list(grupos.values())


def repartir(preguntas: list[dict], miradas: set[str]) -> dict[str, list[str]]:
    grupos = sorted(sorted(g) for g in agrupar(preguntas))
    ajuste = [n for g in grupos if miradas & set(g) for n in g]
    nuevos = [g for g in grupos if not miradas & set(g)]
    random.Random(SEMILLA).shuffle(nuevos)
    examen: list[str] = []
    for grupo in nuevos:
        destino = examen if len(examen) < PARTE_EXAMEN * len(preguntas) else ajuste
        destino += grupo
    return {"ajuste": sorted(ajuste), "examen": sorted(examen)}


def main() -> None:
    if SEPARACION.exists():
        raise SystemExit("La separación ya está hecha y no se rehace.")
    existen = {clave(a["articulo"]) for a in json.loads((DATOS / "articulos.json").read_text())}
    lista = json.loads((DATOS / "lista.json").read_text())
    miradas = set(random.Random(SEMILLA).sample(sorted(lista), MUESTRA))
    todas = json.loads((DATOS / "preguntas.json").read_text())
    utiles = [p for p in todas if p["articulos"] and all(clave(a) in existen for a in p["articulos"])]
    reparto = repartir(utiles, miradas)
    SEPARACION.write_text(json.dumps(reparto, indent=0) + "\n")
    print(f"{len(todas)} preguntas, {len(utiles)} útiles: {len(reparto['ajuste'])} ajuste, {len(reparto['examen'])} examen")


if __name__ == "__main__":
    main()
