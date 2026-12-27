"""Compara las respuestas redactadas con las de la Dirección del Trabajo, con modelos de DeepInfra.

Es la medición del primer examen. La de Claude está en laboral.comparar y laboral.examen.

Un segundo modelo, de otra empresa, corrige leyendo la ley y la respuesta oficial. El que redacta nunca ve la oficial.
Solo preguntas revisadas desde 2024, porque las oficiales más viejas pueden estar desactualizadas.
Con --examen usa una muestra al azar de las apartadas, una sola vez. Sin eso, una muestra de las de ajuste.
Usa los artículos que ya encontró laboral.medir_busqueda.
Guarda cada respuesta apenas llega: si se corta (por ejemplo, sin saldo), al repetir el comando sigue donde quedó.
Uso: uv run --group local python -m laboral.medir_respuestas [cantidad] [modelo ...] [--sin-dictamenes] [--examen]
"""

import hashlib
import json
import random
import statistics
import sys
from collections import Counter
from concurrent.futures import ThreadPoolExecutor

from asistente.embeddings import cliente_deepinfra
from evaluacion.medir_respuestas import precios
from laboral.articulos import clave
from laboral.bajar import DATOS, SEMILLA
from laboral.criterios import buscar_dictamenes
from laboral.otras import buscar_otras, sumar
from laboral.partes import agrupar_incisos
from laboral.responder import armar_mensajes, aviso, con_remisiones, redactar
from laboral.separar import SEPARACION

MODELO = "Qwen/Qwen4-Max"
CORRECTOR = "zai-org/GLM-5.3"
A_MEDIAS = DATOS / "respuestas_a_medias"
PREGUNTAS_EXAMEN = 110  # las que alcanzan con el saldo; fijado antes de ver ninguna
NOTAS = ("correcta", "incompleta", "error", "no_responde")
PROMPT = """Corriges respuestas sobre el Código del Trabajo de Chile. Recibes la pregunta, la respuesta oficial de la Dirección del Trabajo, los artículos (y a veces dictámenes) que leyó el asistente y la respuesta del asistente.

Elige una nota:
- "correcta": dice lo mismo que la oficial en lo que se pregunta. Puede tener menos detalles si a la persona no le cambia qué hacer.
- "incompleta": lo que dice es cierto, pero le falta algo de la oficial que le cambia la respuesta a la persona.
- "error": contradice la oficial o la ley, o afirma algo que no está en los artículos, en los dictámenes ni en la oficial.
Si tiene cosas bien y una afirmación falsa, es "error".

Responde solo JSON: {"motivo": "una frase", "nota": "..."}"""


def corregir(pregunta: dict, articulos: list[dict], respuesta: str, dictamenes: list[dict] = []) -> dict:
    ley = "\n\n".join(f"Artículo {a['articulo']}: {a['texto']}\n{aviso(a)}" for a in articulos)
    ley += "".join(f"\n\nDictamen {d['numero']} de {d['fecha']}: {d['resumen']}" for d in dictamenes)
    mensajes = [{"role": "system", "content": PROMPT}, {"role": "user", "content":
                f"<ley>\n{ley}\n</ley>\n\n<pregunta>{pregunta['pregunta']}</pregunta>\n\n"
                f"<oficial>{pregunta['respuesta']}</oficial>\n\n<asistente>{respuesta}</asistente>"}]
    for tokens in (4000, 12000):  # a veces piensa tanto que no llega a escribir la nota
        r = cliente_deepinfra().chat.completions.create(model=CORRECTOR, temperature=0, max_tokens=tokens,
                                                        response_format={"type": "json_object"}, messages=mensajes)
        try:
            nota = json.loads(r.choices[0].message.content)
            if nota["nota"] in NOTAS:
                return {"nota": nota["nota"], "motivo": nota.get("motivo", "")}
        except (TypeError, ValueError, KeyError):
            pass
    return {"nota": "sin_corregir", "motivo": "el corrector no devolvió una nota"}


def fragmentos_elegidos(preguntas: list[dict], primeros: dict, todos: dict) -> dict[str, list[str]]:
    """La parte de cada artículo más parecida a la pregunta, que es la que se usa para sumar los artículos que nombra."""
    from laboral.significado import crear_embeddings  # carga los modelos: solo si se va a medir

    fragmentos = {c: [" ".join(g) for g in agrupar_incisos(todos[c])] for p in preguntas for c in primeros[p["numero"]]}
    llaves = [(c, i) for c, fs in fragmentos.items() for i in range(len(fs))]
    vectores = dict(zip(llaves, crear_embeddings([fragmentos[c][i] for c, i in llaves], lote=32).astype("float32")))
    consultas = crear_embeddings([p["pregunta"] for p in preguntas]).astype("float32")
    return {p["numero"]: [max(fragmentos[c], key=lambda f: float(vectores[c, fragmentos[c].index(f)] @ q)) for c in primeros[p["numero"]]]
            for p, q in zip(preguntas, consultas)}


def lo_que_lee(preguntas: list[dict], primeros: dict, con_dictamenes: bool = True) -> dict[str, tuple[list[dict], list[dict]]]:
    """Los artículos y los dictámenes que recibe el modelo para cada pregunta, por número de pregunta."""
    todos = {clave(a["articulo"]): a for a in json.loads((DATOS / "articulos.json").read_text())}
    elegidos = fragmentos_elegidos(preguntas, primeros, todos)
    from laboral.significado import crear_embeddings

    consultas = crear_embeddings([p["pregunta"] for p in preguntas]).astype("float32")
    salida = {}
    for p, consulta in zip(preguntas, consultas):
        articulos = con_remisiones([todos[c] for c in primeros[p["numero"]]], elegidos[p["numero"]], todos)
        articulos = sumar(articulos, buscar_otras(p["pregunta"], consulta), todos)
        salida[p["numero"]] = articulos, buscar_dictamenes(p["pregunta"], consulta) if con_dictamenes else []
    return salida


def resumir(modelo: str, filas: list[dict]) -> None:
    cuenta = Counter(f["nota"] for f in filas)
    print(f"{modelo}: {len(filas)} preguntas")
    for nota, n in cuenta.most_common():
        print(f"  {nota:13} {n} ({n / len(filas):.0%}), con el artículo citado a la vista: {sum(f['tenia_el_articulo'] for f in filas if f['nota'] == nota)}")
    entrada, salida = precios()[modelo]
    costo = sum(f["entrada"] * entrada + f["salida"] * salida for f in filas) / len(filas) * 1000
    print(f"  mediana {statistics.median(f['segundos'] for f in filas):.1f} s, US${costo:.2f} cada 1.000 respuestas", flush=True)


def main() -> None:
    argumentos = [a for a in sys.argv[1:] if not a.startswith("--")]
    con_dictamenes = "--sin-dictamenes" not in sys.argv
    examen = "--examen" in sys.argv
    cantidad = int(argumentos[0]) if argumentos else 100
    modelos = argumentos[1:] or [MODELO]
    final = f"{'_dictamenes' if con_dictamenes else ''}{'_examen' if examen else ''}.json"
    if examen and (argumentos or not con_dictamenes or list(DATOS.glob("respuestas_*_examen.json"))):
        sys.exit("El examen se corre una sola vez, completo y con el asistente tal como está.")
    grupo = set(json.loads(SEPARACION.read_text())["examen" if examen else "ajuste"])
    preguntas = [p for p in json.loads((DATOS / "preguntas.json").read_text()) if p["numero"] in grupo and p["fecha"] >= "2024"]
    preguntas = random.Random(SEMILLA).sample(sorted(preguntas, key=lambda p: p["numero"]), min(PREGUNTAS_EXAMEN if examen else cantidad, len(preguntas)))
    primeros = {c["numero"]: c["primeros"] for c in json.loads((DATOS / f"medicion_partes{'_examen' if examen else ''}.json").read_text())["juntas + reranker"]}

    leido = lo_que_lee(preguntas, primeros, con_dictamenes)

    def uno(modelo: str, p: dict) -> dict:
        # El nombre depende de todo lo que lee el modelo: si cambia la ley o un dictamen, se vuelve a preguntar.
        # Lleva el número porque hay preguntas repetidas con el mismo texto y la misma respuesta oficial.
        articulos, dictamenes = leido[p["numero"]]
        todo = json.dumps([p["numero"], modelo, PROMPT, armar_mensajes(p["pregunta"], articulos, dictamenes), p["respuesta"]])
        guardada = A_MEDIAS / f"{hashlib.sha256(todo.encode()).hexdigest()[:24]}.json"
        if guardada.exists():
            return json.loads(guardada.read_text())
        r = redactar(p["pregunta"], articulos, modelo, dictamenes=dictamenes)
        nota = corregir(p, articulos, r.texto, dictamenes) if r.texto else {"nota": "no_responde", "motivo": ""}
        citados = {clave(a) for a in p["articulos"]}
        fila = {"numero": p["numero"], "pregunta": p["pregunta"], "respuesta": r.texto, **nota,
                "dictamenes": [d["numero"] for d in dictamenes],
                "tenia_el_articulo": bool(citados & {clave(a["articulo"]) for a in articulos}),
                "segundos": round(r.segundos, 2), "entrada": r.tokens_entrada, "salida": r.tokens_salida}
        guardada.write_text(json.dumps(fila, ensure_ascii=False))
        return fila

    A_MEDIAS.mkdir(exist_ok=True)
    with ThreadPoolExecutor(12 * len(modelos)) as pool:
        tareas = {m: [pool.submit(uno, m, p) for p in preguntas] for m in modelos}
        for modelo, pendientes in tareas.items():
            errores = [e for t in pendientes if (e := t.exception())]
            if errores:
                print(f"{modelo}: faltan {len(errores)} de {len(pendientes)}. Al repetir el comando sigue con esas. {errores[0]}")
                continue
            filas = [t.result() for t in pendientes]
            for f in A_MEDIAS.glob("*.json"):  # ya está completa: la próxima medición empieza de cero
                if json.loads(f.read_text()) in filas:
                    f.unlink()
            (DATOS / f"respuestas_{modelo.split('/')[-1]}{final}").write_text(json.dumps(filas, ensure_ascii=False, indent=1))
            resumir(modelo, filas)


if __name__ == "__main__":
    main()
