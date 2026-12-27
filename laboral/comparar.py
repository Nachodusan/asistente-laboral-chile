"""Compara modelos de Claude con el redactor actual, con las mismas preguntas de ajuste y un tope de gasto.

Todos leen los mismos artículos y dictámenes que había leído Qwen4-Max: así cambia solo el modelo. Por eso no entran
las normas que se sumaron después.
Todas las respuestas las corrige el mismo modelo, sin decirle cuál escribió cada una. También vuelve a corregir las que
Qwen4-Max ya había escrito, porque una nota de otro corrector no se puede comparar.
Guarda cada resultado apenas llega: al repetir el comando sigue donde quedó.
Uso: uv run --group local --group comparar python -m laboral.comparar [--contar] [--tope=15] [--cantidad=100]
"""

import json
import random
import sys
import threading
import time
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from functools import cache

from laboral.articulos import clave
from laboral.bajar import DATOS, SEMILLA
from laboral.criterios import numero, sin_repetidos
from laboral.medir_respuestas import NOTAS, PROMPT, fragmentos_elegidos
from laboral.responder import Respuesta, armar_mensajes, aviso, con_remisiones, revisar
from laboral.separar import SEPARACION

# Dólares por token de entrada y de salida. Precios de Anthropic, diciembre de 2026.
PRECIOS = {"claude-haiku-5-5": (0.10e-6, 0.50e-6), "claude-sonnet-5-6": (2e-6, 10e-6), "claude-opus-5-6": (4e-6, 20e-6)}
CORRECTOR = "claude-opus-5-6"
ACTUAL = "Qwen4-Max"
MAX_TOKENS = 8000  # incluye lo que el modelo razona
RESULTADOS = DATOS / "comparacion_claude.json"
GASTO = DATOS / "comparacion_claude_gasto.txt"  # lo gastado en total, también en pedidos que fallaron
ESQUEMA = {"type": "object", "properties": {"motivo": {"type": "string"}, "nota": {"type": "string", "enum": list(NOTAS[:3])}},
           "required": ["motivo", "nota"], "additionalProperties": False}


class SinPresupuesto(Exception):
    pass


class Caja:
    """Aparta lo máximo que puede costar un pedido antes de hacerlo, y después anota lo real."""

    def __init__(self, tope: float, gastado: float = 0):
        self.tope, self.gastado, self.apartado, self.llave = tope, gastado, 0.0, threading.Lock()

    def pedir(self, modelo: str, letras: int, llamar):
        entrada, salida = PRECIOS[modelo]
        maximo = letras / 2 * entrada * 1.25 + MAX_TOKENS * salida  # el español usa más de dos letras por token
        with self.llave:
            if self.gastado + self.apartado + maximo > self.tope:
                raise SinPresupuesto
            self.apartado += maximo
        real = maximo  # si falla sin decir cuánto usó, se cuenta lo máximo
        try:
            r = llamar()
            real = costo(modelo, r.usage)
            return r, real
        finally:
            with self.llave:
                self.apartado -= maximo
                self.gastado += real


def costo(modelo: str, uso) -> float:
    entrada, salida = PRECIOS[modelo]
    leido = (uso.cache_read_input_tokens or 0) * entrada * 0.1  # de más: en Opus y Sonnet cuesta la mitad de esto
    return (uso.input_tokens + (uso.cache_creation_input_tokens or 0) * 1.25) * entrada + leido + uso.output_tokens * salida


@cache
def cliente():
    import anthropic

    return anthropic.Anthropic()  # usa la sesión de `ant auth login`


def texto_de(r) -> str:
    return "".join(b.text for b in r.content if b.type == "text")


def pedido(modelo: str, pregunta: str, articulos: list[dict], dictamenes: list[dict]) -> dict:
    sistema, usuario = armar_mensajes(pregunta, articulos, dictamenes)
    return {"model": modelo, "system": sistema["content"], "messages": [usuario]}


def redactar(caja: Caja, modelo: str, pregunta: str, articulos: list[dict], dictamenes: list[dict]) -> tuple[Respuesta, float]:
    p, inicio = pedido(modelo, pregunta, articulos, dictamenes), time.perf_counter()
    r, dolares = caja.pedir(modelo, len(p["system"]) + len(p["messages"][0]["content"]), lambda: cliente().messages.create(
        **p, max_tokens=MAX_TOKENS, output_config={"effort": "low"}))  # el mismo esfuerzo que usa Qwen
    texto = revisar(texto_de(r), articulos, dictamenes) if r.stop_reason == "end_turn" else None
    return Respuesta(texto, time.perf_counter() - inicio, r.usage.input_tokens, r.usage.output_tokens), dolares


def pedido_corregir(pregunta: dict, articulos: list[dict], dictamenes: list[dict], respuesta: str) -> dict:
    ley = "\n\n".join(f"Artículo {a['articulo']}: {a['texto']}\n{aviso(a)}" for a in articulos)
    ley += "".join(f"\n\nDictamen {d['numero']} de {d['fecha']}: {d['resumen']}" for d in dictamenes)
    comun = f"<ley>\n{ley}\n</ley>\n\n<pregunta>{pregunta['pregunta']}</pregunta>\n\n<oficial>{pregunta['respuesta']}</oficial>"
    # Lo común a las respuestas de una pregunta se guarda en caché: releerlo cuesta mucho menos.
    return {"model": CORRECTOR, "system": PROMPT, "messages": [{"role": "user", "content": [
        {"type": "text", "text": comun, "cache_control": {"type": "ephemeral"}},
        {"type": "text", "text": f"<asistente>{respuesta}</asistente>"}]}]}


def corregir(caja: Caja, pregunta: dict, articulos: list[dict], dictamenes: list[dict], respuesta: str) -> tuple[dict, float]:
    p, total = pedido_corregir(pregunta, articulos, dictamenes, respuesta), 0.0
    letras = len(p["system"]) + sum(len(b["text"]) for b in p["messages"][0]["content"])
    for _ in range(2):
        r, dolares = caja.pedir(CORRECTOR, letras, lambda: cliente().messages.create(
            **p, max_tokens=MAX_TOKENS, output_config={"effort": "medium", "format": {"type": "json_schema", "schema": ESQUEMA}}))
        total += dolares
        if r.stop_reason == "end_turn":
            return json.loads(texto_de(r)), total
    return {"nota": "sin_corregir", "motivo": r.stop_reason}, total


def elegir(cantidad: int) -> list[dict]:
    """Las mismas preguntas de ajuste que las mediciones anteriores."""
    grupo = set(json.loads(SEPARACION.read_text())["ajuste"])
    preguntas = [p for p in json.loads((DATOS / "preguntas.json").read_text()) if p["numero"] in grupo and p["fecha"] >= "2024"]
    return random.Random(SEMILLA).sample(sorted(preguntas, key=lambda p: p["numero"]), 100)[:cantidad]


def lo_que_leyo(preguntas: list[dict], viejas: dict[str, dict]) -> dict[str, tuple[list[dict], list[dict]]]:
    """Los mismos cinco artículos, sus remisiones y los dictámenes que quedaron anotados en cada respuesta de Qwen4-Max."""
    primeros = {c["numero"]: c["primeros"] for c in json.loads((DATOS / "medicion_partes.json").read_text())["juntas + reranker"]}
    todos = {clave(a["articulo"]): a for a in json.loads((DATOS / "articulos.json").read_text())}
    # Entonces solo había dictámenes desde 2014, y de cada uno se leía el resumen.
    de_2014 = [{**d, "numero": numero(d["titulo"])} for d in json.loads((DATOS / "dictamenes_2014.json").read_text())]
    dictamenes = {d["numero"]: d for d in sin_repetidos(de_2014)}
    elegidos = fragmentos_elegidos(preguntas, primeros, todos)
    return {n: (con_remisiones([todos[c] for c in primeros[n]], elegidos[n], todos), [dictamenes[d] for d in viejas[n]["dictamenes"]])
            for n in (p["numero"] for p in preguntas)}


def contar(preguntas: list[dict], leido: dict) -> None:
    """Cuenta los tokens de verdad, que es gratis, y calcula lo que costaría."""
    def uno(tarea):
        p, m = tarea
        a, d = leido[p["numero"]]
        return m, cliente().messages.count_tokens(**(pedido(m, p["pregunta"], a, d) if m != "corregir" else
                                                     pedido_corregir(p, a, d, "x" * 600))).input_tokens
    muestra = preguntas[:20]
    with ThreadPoolExecutor(8) as pool:
        cuentas = list(pool.map(uno, [(p, m) for p in muestra for m in (*PRECIOS, "corregir")]))
    for m in (*PRECIOS, "corregir"):
        print(f"{m}: {sum(n for q, n in cuentas if q == m) / len(muestra):.0f} tokens de entrada por pregunta")


def resumir(filas: dict[str, dict]) -> None:
    modelos = [ACTUAL, *PRECIOS]
    completas = [n for n in {k.split("|")[0] for k in filas} if all(f"{n}|{m}" in filas for m in modelos)]
    print(f"{len(completas)} preguntas respondidas por todos")
    for m in modelos if completas else []:
        grupo = [filas[f"{n}|{m}"] for n in completas]
        notas = Counter(f["nota"] for f in grupo)
        print(f"  {m:18}", {n: notas[n] for n in (*NOTAS, "sin_corregir")}, f"US${sum(f['costo_respuesta'] for f in grupo) / len(grupo) * 1000:.2f} cada 1.000,",
              f"mediana {sorted(f['segundos'] for f in grupo)[len(grupo) // 2]:.1f} s")


def main() -> None:
    opciones = dict(a.lstrip("-").partition("=")[::2] for a in sys.argv[1:])
    preguntas = elegir(int(opciones.get("cantidad", 100)))
    viejas = {f["numero"]: f for f in json.loads((DATOS / f"respuestas_{ACTUAL}_dictamenes.json").read_text())}
    leido = lo_que_leyo(preguntas, viejas)
    if "contar" in opciones:
        return contar(preguntas, leido)

    filas = json.loads(RESULTADOS.read_text()) if RESULTADOS.exists() else {}
    caja = Caja(float(opciones.get("tope", 15)), float(GASTO.read_text()) if GASTO.exists() else 0)
    guardar = threading.Lock()

    def una(p: dict) -> None:
        n, (articulos, dictamenes) = p["numero"], leido[p["numero"]]
        for modelo in (ACTUAL, *PRECIOS):
            if f"{n}|{modelo}" in filas:
                continue
            if modelo == ACTUAL:
                r, gasto = Respuesta(viejas[n]["respuesta"], viejas[n]["segundos"], viejas[n]["entrada"], viejas[n]["salida"]), 0.0
                propio = viejas[n]["entrada"] * 1.413e-6 + viejas[n]["salida"] * 4.24e-6
            else:
                r, gasto = redactar(caja, modelo, p["pregunta"], articulos, dictamenes)
                propio = gasto
            nota, corregido = corregir(caja, p, articulos, dictamenes, r.texto) if r.texto else ({"nota": "no_responde", "motivo": ""}, 0.0)
            with guardar:
                filas[f"{n}|{modelo}"] = {"pregunta": p["pregunta"], "respuesta": r.texto, **nota, "segundos": round(r.segundos, 2), "entrada": r.tokens_entrada,
                                          "salida": r.tokens_salida, "costo_respuesta": propio, "costo": gasto + corregido}
                RESULTADOS.write_text(json.dumps(filas, ensure_ascii=False, indent=1))
                GASTO.write_text(str(caja.gastado))

    with ThreadPoolExecutor(8) as pool:
        errores = [e for t in [pool.submit(una, p) for p in preguntas] if (e := t.exception())]
    GASTO.write_text(str(caja.gastado))
    if errores:
        print(f"Quedaron {len(errores)} preguntas a medias. Al repetir el comando sigue con esas. {errores[0]!r}")
    print(f"Gastado: US${caja.gastado:.2f} de US${caja.tope:.2f}")
    resumir(filas)


if __name__ == "__main__":
    main()
