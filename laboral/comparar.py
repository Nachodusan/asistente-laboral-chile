"""Compara modelos de Claude con el redactor actual, con las mismas preguntas de ajuste y un tope de gasto.

Todos leen los mismos artículos y dictámenes que había leído Qwen4-Max: así cambia solo el modelo. Por eso no entran
las normas que se sumaron después.
Todas las respuestas las corrige el mismo modelo, sin decirle cuál escribió cada una. También vuelve a corregir las que
Qwen4-Max ya había escrito, porque una nota de otro corrector no se puede comparar.
Guarda cada resultado apenas llega: al repetir el comando sigue donde quedó.
Uso: uv run --group local python -m laboral.comparar [--contar] [--tope=15] [--cantidad=100] [--instruccion=nombre]
"""

import json
import random
import sys
import threading
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from types import SimpleNamespace

from laboral.articulos import clave
from laboral.bajar import DATOS, SEMILLA
from laboral.claude import PRECIOS, Caja, cliente, texto_de
from laboral.criterios import numero, sin_repetidos
from laboral.medir_respuestas import NOTAS, PROMPT, fragmentos_elegidos
from laboral.responder import MODELO, Respuesta, aviso, con_remisiones, pedido_claude, redactar
from laboral.responder import PROMPT as INSTRUCCION
from laboral.separar import SEPARACION

CORRECTOR = "claude-opus-5-6"
ACTUAL = "Qwen4-Max"
MAX_TOKENS = 8000  # incluye lo que el modelo razona
RESULTADOS = DATOS / "comparacion_claude.json"
GASTO = DATOS / "comparacion_claude_gasto.txt"  # lo gastado en total, también en pedidos que fallaron
ESQUEMA = {"type": "object", "properties": {"motivo": {"type": "string"}, "nota": {"type": "string", "enum": list(NOTAS[:3])}},
           "required": ["motivo", "nota"], "additionalProperties": False}


def redactar_en_caja(caja: Caja, modelo: str, pregunta: str, articulos: list[dict], dictamenes: list[dict],
                     maximo: int = MAX_TOKENS) -> tuple[Respuesta, float]:
    p, gasto = pedido_claude(modelo, pregunta, articulos, dictamenes, maximo), []

    def crear(**pedido):
        r, dolares = caja.pedir(modelo, len(p["system"]) + len(p["messages"][0]["content"]), lambda: cliente().messages.create(**pedido), maximo)
        gasto.append(dolares)
        return r
    r = redactar(pregunta, articulos, modelo, dictamenes=dictamenes, cliente=SimpleNamespace(messages=SimpleNamespace(create=crear)), maximo=maximo)
    return r, sum(gasto)


def pedido_corregir(pregunta: dict, articulos: list[dict], dictamenes: list[dict], respuesta: str, guardar: bool = True) -> dict:
    ley = "\n\n".join(f"Artículo {a['articulo']}: {a['texto']}\n{aviso(a)}" for a in articulos)
    ley += "".join(f"\n\nDictamen {d['numero']} de {d['fecha']}: {d['resumen']}" for d in dictamenes)
    comun = f"<ley>\n{ley}\n</ley>\n\n<pregunta>{pregunta['pregunta']}</pregunta>\n\n<oficial>{pregunta['respuesta']}</oficial>"
    # Si se corrigen varias respuestas de una pregunta, lo común se guarda en caché: releerlo cuesta mucho menos.
    return {"model": CORRECTOR, "system": PROMPT, "messages": [{"role": "user", "content": [
        {"type": "text", "text": comun} | ({"cache_control": {"type": "ephemeral"}} if guardar else {}),
        {"type": "text", "text": f"<asistente>{respuesta}</asistente>"}]}]}


def corregir(caja: Caja, pregunta: dict, articulos: list[dict], dictamenes: list[dict], respuesta: str, guardar: bool = True) -> tuple[dict, float]:
    p, total = pedido_corregir(pregunta, articulos, dictamenes, respuesta, guardar), 0.0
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


def sin_salida(pedido: dict) -> dict:
    return {k: v for k, v in pedido.items() if k in ("model", "system", "messages")}


def contar(preguntas: list[dict], leido: dict) -> None:
    """Cuenta los tokens de verdad, que es gratis, y calcula lo que costaría."""
    def uno(tarea):
        p, m = tarea
        a, d = leido[p["numero"]]
        return m, cliente().messages.count_tokens(**(sin_salida(pedido_claude(m, p["pregunta"], a, d)) if m != "corregir" else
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


def medir_instruccion(nombre: str, preguntas: list[dict], leido: dict, tope: float) -> None:
    """El asistente de hoy con una instrucción cambiada, contra lo que respondió en la comparación. Lee lo mismo en cada pregunta."""
    archivo = DATOS / f"instruccion_{nombre}.json"
    estado = json.loads(archivo.read_text()) if archivo.exists() else {"instruccion": INSTRUCCION, "gastado": 0, "filas": {}}
    if estado["instruccion"] != INSTRUCCION:
        sys.exit("La instrucción cambió desde que empezó esta medición: usa otro nombre.")
    caja, guardar = Caja(tope, estado["gastado"]), threading.Lock()

    def una(p: dict) -> None:
        n, (articulos, dictamenes) = p["numero"], leido[p["numero"]]
        if n in estado["filas"]:
            return
        r, _ = redactar_en_caja(caja, MODELO, p["pregunta"], articulos, dictamenes)
        nota = corregir(caja, p, articulos, dictamenes, r.texto, guardar=False)[0] if r.texto else {"nota": "no_responde", "motivo": ""}
        with guardar:
            estado["filas"][n], estado["gastado"] = {"pregunta": p["pregunta"], "respuesta": r.texto, **nota, "segundos": round(r.segundos, 2)}, caja.gastado
            archivo.write_text(json.dumps(estado, ensure_ascii=False, indent=1))

    with ThreadPoolExecutor(8) as pool:
        errores = [e for t in [pool.submit(una, p) for p in preguntas] if (e := t.exception())]
    antes, filas = json.loads(RESULTADOS.read_text()), estado["filas"]
    print(f"Gastado: US${caja.gastado:.2f} de US${tope:.2f}" + (f". Faltan {len(errores)}: {errores[0]!r}" if errores else ""))
    for titulo, notas in (("antes", Counter(antes[f"{n}|{MODELO}"]["nota"] for n in filas)), ("ahora", Counter(f["nota"] for f in filas.values()))):
        print(f"  {titulo}", {n: notas[n] for n in (*NOTAS, "sin_corregir")})
    print("  cambios", Counter((antes[f"{n}|{MODELO}"]["nota"], f["nota"]) for n, f in filas.items() if antes[f"{n}|{MODELO}"]["nota"] != f["nota"]))


def main() -> None:
    opciones = dict(a.lstrip("-").partition("=")[::2] for a in sys.argv[1:])
    preguntas = elegir(int(opciones.get("cantidad", 100)))
    viejas = {f["numero"]: f for f in json.loads((DATOS / f"respuestas_{ACTUAL}_dictamenes.json").read_text())}
    leido = lo_que_leyo(preguntas, viejas)
    if "contar" in opciones:
        return contar(preguntas, leido)

    if "instruccion" in opciones:
        return medir_instruccion(opciones["instruccion"], preguntas, leido, float(opciones.get("tope", 6)))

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
                r, gasto = redactar_en_caja(caja, modelo, p["pregunta"], articulos, dictamenes)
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
