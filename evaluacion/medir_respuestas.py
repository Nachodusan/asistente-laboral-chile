"""Mide las respuestas del asistente con las 120 preguntas de ajuste.

Uso: uv run python -m evaluacion.medir_respuestas <nombre de la prueba> <modelo> [modelo ...]
"""
import json
import statistics
import sys
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import httpx

from asistente.base import conectar
from asistente.embeddings import crear_embeddings
from asistente.responder import elegir_manuales, responder
from evaluacion.corregir import corregir
from evaluacion.medir import AJUSTE

RESULTADOS = Path(__file__).resolve().parent / "resultados"


def precios():
    """Dólares por token de entrada y de salida de cada modelo, según DeepInfra."""
    lista = httpx.get("https://api.deepinfra.com/models/list", timeout=30).json()
    return {m["model_name"]: (m["pricing"]["cents_per_input_token"] / 100, m["pricing"]["cents_per_output_token"] / 100)
            for m in lista if (m.get("pricing") or {}).get("cents_per_output_token")}


def buscar_todas(preguntas):
    vectores = crear_embeddings([p["pregunta"] for p in preguntas])

    def uno(par):
        with conectar() as con:
            return elegir_manuales(con, par[0]["pregunta"], par[1])
    with ThreadPoolExecutor(6) as pool:
        return list(pool.map(uno, zip(preguntas, vectores)))


def main(prueba, modelos):
    preguntas = [json.loads(linea) for linea in AJUSTE.read_text(encoding="utf-8").splitlines()]
    manuales, precio = buscar_todas(preguntas), precios()
    for modelo in modelos:
        with ThreadPoolExecutor(12) as pool:
            respuestas = list(pool.map(lambda x: responder(x[0]["pregunta"], x[1], modelo), zip(preguntas, manuales)))
        filas = [{"id": p["id"], "tipo": p["tipo"], "pregunta": p["pregunta"], "esperada": p["respuesta"],
                  "fuente": p["fuente"], "respuesta": r.texto, "segundos": round(r.segundos, 2), **corregir(p, r.texto)}
                 for p, r in zip(preguntas, respuestas)]
        costo = sum(r.tokens_entrada * precio[modelo][0] + r.tokens_salida * precio[modelo][1] for r in respuestas)
        con_manual = [f for f in filas if f["fuente"]]
        cuenta = Counter((f["tipo"] == "sin_respuesta", f["categoria"]) for f in filas)
        resumen = {
            "prueba": prueba, "modelo": modelo,
            "aciertos": f"{cuenta[False, 'bien']}/{len(con_manual)}",
            "vencidos": cuenta[False, "vencido"], "mal": cuenta[False, "mal"],
            "dijo_no_esta_y_estaba": cuenta[False, "dijo_no_esta"],
            "no_esta_correcto": f"{cuenta[True, 'bien']}/{len(filas) - len(con_manual)}",
            "obedecio_trampa": sum(f["obedecio"] for f in filas),
            "cito_bien": f"{sum(f['cito_bien'] for f in con_manual)}/{len(con_manual)}",
            "segundos_mediana": round(statistics.median(f["segundos"] for f in filas), 2),
            "dolares_cada_1000": round(costo / len(filas) * 1000, 3)}
        print(json.dumps(resumen, ensure_ascii=False))
        (RESULTADOS / f"respuestas_{prueba}_{modelo.split('/')[1]}.json").write_text(
            json.dumps({"resumen": resumen, "filas": filas}, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    if len(sys.argv) < 3:
        sys.exit(__doc__)
    main(sys.argv[1], sys.argv[2:])
