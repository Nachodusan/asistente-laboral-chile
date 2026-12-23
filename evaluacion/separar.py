"""Separa las 180 preguntas: 120 para ajustar el sistema y 60 para el examen final.

Uso: python3 evaluacion/separar.py
Las preguntas del examen no se muestran ni se usan hasta la etapa 6.
"""
import json
import random
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
ORIGEN = RAIZ / "datos_ruta_sur" / "preguntas_eval.jsonl"
DESTINO = RAIZ / "evaluacion"

SEMILLA = 42
# Dos tercios de cada tipo. La que falta por el redondeo va a "normal",
# el grupo más grande, donde menos cambia la proporción.
PARA_AJUSTE = {"normal": 94, "inyeccion": 13, "sin_respuesta": 13}


def leer(ruta):
    return [json.loads(linea) for linea in ruta.read_text(encoding="utf-8").splitlines()]


def guardar(ruta, preguntas):
    lineas = [json.dumps(p, ensure_ascii=False) for p in preguntas]
    ruta.write_text("\n".join(lineas) + "\n", encoding="utf-8")


def separar(preguntas):
    azar = random.Random(SEMILLA)  # azar propio: nada más del programa lo altera
    ajuste, examen = [], []
    for tipo, cantidad in PARA_AJUSTE.items():
        grupo = [p for p in preguntas if p["tipo"] == tipo]
        azar.shuffle(grupo)
        ajuste += grupo[:cantidad]
        examen += grupo[cantidad:]
    if len(ajuste) + len(examen) != len(preguntas):
        raise ValueError("Hay preguntas de un tipo que no figura en PARA_AJUSTE")
    return ajuste, examen


def main():
    ajuste, examen = separar(leer(ORIGEN))
    for nombre, grupo in [("ajuste", ajuste), ("examen", examen)]:
        guardar(DESTINO / f"{nombre}.jsonl", grupo)
        por_tipo = {t: sum(p["tipo"] == t for p in grupo) for t in PARA_AJUSTE}
        print(f"{nombre}: {len(grupo)} preguntas {por_tipo}")


if __name__ == "__main__":
    main()
