"""El segundo examen: las 106 preguntas apartadas que no entraron en el primero. Se corre una sola vez.

Mide el asistente tal como está en la página: la misma búsqueda, las mismas fuentes y el mismo redactor.
Corrige Claude Opus 5.6 comparando con la respuesta oficial, que el redactor nunca ve.
Guarda cada resultado apenas llega: si se corta, sigue con las que faltan y no repite ninguna.
Uso: uv run --group local python -m laboral.examen preparar    (qué lee en cada pregunta: gratis)
     uv run --group local python -m laboral.examen --tope=10
"""

import json
import random
import subprocess
import sys
import threading
from collections import Counter
from concurrent.futures import ThreadPoolExecutor

from laboral.bajar import DATOS, SEMILLA
from laboral.claude import Caja
from laboral.comparar import CORRECTOR, corregir, redactar_en_caja
from laboral.medir_respuestas import NOTAS, PREGUNTAS_EXAMEN, lo_que_lee
from laboral.responder import MAX_SALIDA, MODELO
from laboral.separar import SEPARACION

LECTURA = DATOS / "examen_2_lectura.json"
RESULTADOS = DATOS / "examen_2.json"


def preguntas_sin_usar() -> list[dict]:
    apartadas = set(json.loads(SEPARACION.read_text())["examen"])
    todas = sorted((p for p in json.loads((DATOS / "preguntas.json").read_text()) if p["numero"] in apartadas and p["fecha"] >= "2024"),
                   key=lambda p: p["numero"])
    usadas = {p["numero"] for p in random.Random(SEMILLA).sample(todas, PREGUNTAS_EXAMEN)}
    anotadas = {f["numero"] for f in json.loads((DATOS / "respuestas_Qwen4-Max_dictamenes_examen.json").read_text())}
    if usadas != anotadas:
        sys.exit("Las preguntas del primer examen no son las esperadas.")
    return [p for p in todas if p["numero"] not in usadas]


def version() -> str:
    if subprocess.run(["git", "status", "--porcelain", "laboral"], capture_output=True, text=True).stdout:
        sys.exit("Hay cambios sin guardar en git: el examen tiene que medir una versión fija.")
    return subprocess.run(["git", "rev-parse", "--short", "HEAD"], capture_output=True, text=True).stdout.strip()


def preparar(preguntas: list[dict]) -> None:
    from laboral.significado import modelo_reranker

    modelo_reranker()
    primeros = {c["numero"]: c["primeros"] for c in json.loads((DATOS / "medicion_partes_examen.json").read_text())["juntas + reranker"]}
    leido = lo_que_lee(preguntas, primeros)
    LECTURA.write_text(json.dumps({"version": version(), "leido": leido}, ensure_ascii=False))
    print(f"{len(leido)} preguntas; con dictámenes {sum(bool(d) for _, d in leido.values())}, con otras normas {sum(any('norma' in a for a in x) for x, _ in leido.values())}")


def main() -> None:
    preguntas, actual = preguntas_sin_usar(), version()
    if "preparar" in sys.argv:
        return preparar(preguntas)
    lectura = json.loads(LECTURA.read_text())
    estado = json.loads(RESULTADOS.read_text()) if RESULTADOS.exists() else {"version": actual, "gastado": 0, "filas": {}}
    if not lectura["version"] == estado["version"] == actual:
        sys.exit("El asistente cambió desde que se preparó o empezó el examen.")
    if len(estado["filas"]) == len(preguntas):
        sys.exit("El examen ya se corrió.")
    tope = next((float(a.split("=")[1]) for a in sys.argv if a.startswith("--tope=")), 10)
    caja, guardar = Caja(tope, estado["gastado"]), threading.Lock()

    def una(p: dict) -> None:
        n = p["numero"]
        fila = estado["filas"].get(n, {})
        articulos, dictamenes = lectura["leido"][n]
        if not fila:
            r, _ = redactar_en_caja(caja, MODELO, p["pregunta"], articulos, dictamenes, MAX_SALIDA)
            fila = {"pregunta": p["pregunta"], "respuesta": r.texto, "segundos": round(r.segundos, 2), "entrada": r.tokens_entrada, "salida": r.tokens_salida}
            anotar(n, fila | ({} if r.texto else {"nota": "no_responde", "motivo": ""}))
        if fila["respuesta"] and "nota" not in fila:
            nota, _ = corregir(caja, p, articulos, dictamenes, fila["respuesta"], guardar=False)
            anotar(n, fila | nota)

    def anotar(n: str, fila: dict) -> None:
        with guardar:
            estado["filas"][n], estado["gastado"] = fila, caja.gastado
            RESULTADOS.write_text(json.dumps(estado, ensure_ascii=False, indent=1))

    with ThreadPoolExecutor(8) as pool:
        errores = [e for t in [pool.submit(una, p) for p in preguntas] if (e := t.exception())]
    estado["gastado"] = caja.gastado
    RESULTADOS.write_text(json.dumps(estado, ensure_ascii=False, indent=1))
    print(f"Versión {actual}. Redacta {MODELO}, corrige {CORRECTOR}. Gastado: US${caja.gastado:.2f} de US${tope:.2f}")
    if errores:
        print(f"Faltan {len(errores)}. Al repetir el comando sigue con esas. {errores[0]!r}")
    notas = Counter(f.get("nota", "pendiente") for f in estado["filas"].values())
    print({n: notas[n] for n in (*NOTAS, "sin_corregir", "pendiente")})


if __name__ == "__main__":
    main()
